import os
import unittest
from unittest.mock import patch
from uuid import uuid4
from diaguide import config, conflicts, graph, medical


class Projection(unittest.TestCase):
    def test_consolidation(self):
        cases,trace=medical.projection(list(medical.registry().values()))
        self.assertEqual(len(trace),1012)
        self.assertEqual(len(cases),223)
        self.assertEqual(len(set(v for x in cases for v in x["members"])),236)
        self.assertEqual(sum(len(x["variants"]) for x in cases),85)
        self.assertEqual(sum(len(x["related"]) for x in cases),29)
        by={x["id"]:x for x in cases}
        self.assertEqual(len(by["DG-0016"]["sources"]),2)
        self.assertIn("DG-0050",by["DG-0016"]["members"])
        self.assertIn("DG-0004",by)
        self.assertIn("DG-0003",by)
        self.assertEqual(by["DG-0442"]["predicate"],"CONTRE_INDICATION_DANS_SOURCE")

    def test_evidence(self):
        def extract(s,t,q):
            item=dict(source=s,cible=t,relation="FACTEUR_RISQUE_DE",sl="FacteurRisque",tl="Maladie",preuve=q)
            return medical.extract_candidates(dict(chunk_id="fixture",metadata={"doc_id":"local"},texte=q),
                {"relations":[item,item]})
        self.assertTrue(len(extract("Alpha","Beta","Alpha increases the risk of Beta."))==1)
        for sentence in ("Alpha does not increase the risk of Beta.","Alpha increases the risk of Beta compared to Gamma.",
                         "Alpha and Beta are listed here.","Alpha increases risk. Beta is a separate topic."):
            self.assertFalse(extract("Alpha","Beta",sentence))
        self.assertFalse(extract("surpoids","diabète de type 2","Le surpoids est un facteur de risque de diabète de type 2."))

    def test_requires_session(self):
        from fastapi.testclient import TestClient
        from diaguide.api import app
        client=TestClient(app)
        for path in ("medical","medical-history","medical/DG-0016"):
            self.assertEqual(client.get("/admin/"+path).status_code,401)


@unittest.skipUnless(os.getenv("DG_TEST_GRAPH")=="temporary","isolated Neo4j only")
class LiveMedical(unittest.TestCase):
    def test_queue(self):
        rows=medical.queue()
        self.assertEqual(len([r for r in rows if not r["id"].startswith(("EXT-","CTX-"))]),232)
        self.assertEqual(sum(r["category"]=="Contexte clinique" for r in rows),15)
        self.assertEqual(len({r["context_id"] for r in rows if "context_id" in r}),19)
        self.assertEqual(len([r for r in rows if r["category"]=="Urgence"]),9)
        self.assertTrue(all(r["available"] for r in rows))
        self.assertEqual(len(medical.detail("DG-0016")["passages"]),2)

    def test_context_review(self):
        from diaguide import publication
        for key,note in medical.context_register().items():
            case=medical.detail(key)
            self.assertEqual(case["context_note"]["id"],note["id"])
            self.assertEqual(len(case["context_note"]["passages"]),len(note["sources"]))
            if key.startswith("CTX-"):
                with self.assertRaises(ValueError):
                    publication.change(key,{"action":"Publier"})
            else:
                self.assertNotIn(note["sources"][0],case["sources"])
        case=medical.detail("CTX-019")
        with patch.object(medical.store,"removed_docs",return_value={"ADA_SOC26_S9"}):
            self.assertFalse(medical.detail("CTX-019")["passages"])
        body=dict(seq=case["seq"],version=case["hash"],source=case["sources"][0],
                  name="Fixture",qualification="Simulation",state="À préciser",
                  statement=case["statement"],reference="Section 9.34",reason="Simulation only")
        try:
            medical.decide("CTX-019",body)
            with self.assertRaises(ValueError):
                medical.decide("CTX-019",body)
        finally:
            graph.run("""MATCH (v:VersionRevue {hash:$hash})-[:AVIS]->(a {name:'Fixture'})
                DETACH DELETE a SET v.seq=$seq,v.state=$state""",hash=case["hash"],seq=case["seq"],state=case["state"])

    def test_decision(self):
        from fastapi.testclient import TestClient
        from diaguide.api import app
        client=TestClient(app)
        case=medical.detail("DG-0442")
        body=dict(name="Fixture",qualification="Test",statement=case["statement"],seq=case["seq"],
            version=case["hash"],source=case["sources"][0],state="À préciser",reason="Test de révision",
            reference="Test page",confirmed=True)
        def vote():
            return client.post("/admin/medical/DG-0442",json=body,headers={"Authorization":"Bearer temporary"})
        try:
            with patch("diaguide.api.admin.check",return_value=True):
                body["statement"]="Reformulation fictive"
                body["state"]="Approuvé"
                self.assertEqual(vote().status_code,409)
                body["state"]="À préciser"
                self.assertEqual(vote().status_code,200)
                self.assertEqual(vote().status_code,409)
                body["seq"]+=1
                body["state"]="Approuvé"
                self.assertEqual(vote().status_code,200)
                self.assertEqual(medical.history(case["id"])[0]["formulation"],"Reformulation fictive")
                self.assertFalse(graph.run("MATCH ()-[r]->() WHERE r.audit_id='DG-0442' RETURN r.valide AS v")[0]["v"])
        finally:
            graph.run("""MATCH (d:DossierRevue {id:'DG-0442'})-[:VERSION]->(v)-[:AVIS]->(a)
                      WHERE d.current=v.hash AND a.name='Fixture' DETACH DELETE a SET v.seq=$seq,v.state=$state""",
                      seq=case["seq"],state=case["state"])

    def test_extraction_lifecycle(self):
        uid=uuid4().hex[:10]
        sentence=f"Alpha{uid} increases the risk of Beta{uid}."
        chunk=dict(chunk_id=uid,metadata={"doc_id":uid,"section":"test"},texte=sentence)
        item=dict(source="Alpha"+uid,cible="Beta"+uid,sl="FacteurRisque",tl="Maladie",
                  relation="FACTEUR_RISQUE_DE",preuve=sentence)
        payload={"relations":[item]}
        key=medical.extract_candidates(chunk,payload)[0]["id"]
        graph.run("CREATE (:Chunk {chunk_id:$cid})",cid=uid)
        try:
            with patch.object(medical.store,"load_chunks",return_value=[chunk]):
                self.assertEqual(graph.save_extraction(uid,payload),(2,1))
                self.assertEqual(graph.save_extraction(uid,payload),(0,0))
                case=medical.detail(key)
                self.assertEqual(case["category"],"Extraction")
                medical.decide(key,dict(name="Fixture",qualification="Test",state="Rejeté",statement=case["statement"],
                    reference="section test",reason="Exemple fictif",seq=0,version=case["hash"],source=uid))
                item["preuve"]=sentence.replace("increases","also increases")
                chunk["texte"]=item["preuve"]
                self.assertEqual(graph.save_extraction(uid,payload),(0,0))
        finally:
            graph.run("""MATCH (d:DossierRevue {id:$key})-[:VERSION]->(v)
                OPTIONAL MATCH (v)-[:AVIS]->(a) DETACH DELETE d,v,a""",key=key)
            graph.run("MATCH (c:Chunk {chunk_id:$cid}) DETACH DELETE c",cid=uid)
            graph.run("MATCH (n:ConceptRevue) WHERE n.key ENDS WITH $cid DETACH DELETE n",cid=uid)

    def test_review_identifiers(self):
        rows=medical.queue()
        self.assertIn("DG-0050",next(r for r in rows if r["id"]=="DG-0016")["search"])
        for context,case in (("CTX-019","CTX-019"),("CTX-173","DG-0620")):
            self.assertEqual(next(r for r in rows if r.get("context_id")==context)["id"],case)
            self.assertTrue(medical.detail(case)["context_note"]["passages"])

