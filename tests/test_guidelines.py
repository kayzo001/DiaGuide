import os
import tempfile
from pathlib import Path
import unittest
from datetime import date
from unittest.mock import patch
from fastapi.testclient import TestClient
from diaguide import watch, rag, config, admin, api, comparison, conflicts, graph, medical, publication, references, store, terminology
from tests.test_comparison import doc


class GuidelineTests(unittest.TestCase):
    def test_dates(self):
        rows = [dict(series="A",active=True,year=y) for y in ("2022","2025","n.d.","2030")]
        rows.append(dict(series="B",active=True,year="2021"))
        self.assertEqual([r["status"] for r in references.assess(rows,date(2026,1,1))],
                         ["Édition plus récente repérée","Surveillance","Date à vérifier",
                          "Date à vérifier","Ancienneté à vérifier"])

    def test_editions(self):
        a = doc("A","Adults with diabetes should use saxagliptin.","1")
        b = doc("A","Adults with diabetes should not use saxagliptine.","2")
        self.assertFalse(conflicts.build({p["chunk_id"]:p for p in (a,b)}))
        b["metadata"]["annee"]="2026"
        case, = conflicts.build({p["chunk_id"]:p for p in (a,b)}).values()
        self.assertEqual(case["flag"],"Opposition possible")
        pair, = list(comparison.opposition_pairs([a,b]))
        self.assertIn("Dates alone",comparison.render(pair,"en"))
        b["metadata"]["titre"]="A distinct work"
        self.assertFalse(conflicts.build({p["chunk_id"]:p for p in (a,b)}))

    def test_separate_regional_editions(self):
        a = doc("A","Example")["metadata"]
        b = dict(a,annee="2026",url=a["url"]+"/europe")
        self.assertFalse(references.distinct_editions(a,b))
        self.assertFalse(references.distinct_editions(dict(a,titre="Communiqué 2025"),
            dict(a,doc_id="A2",titre="Communiqué 2026",annee="2026")))
        self.assertTrue(references.distinct_editions(dict(a,series="Guide"),dict(b,series="Guide")))

    def test_synonyms(self):
        self.assertEqual(medical.concept("DFGe"),medical.concept("eGFR"))
        self.assertEqual(terminology.mentions("Insulin glargine"),{"insuline glargine"})
        self.assertNotEqual(terminology.mentions("gliptines"),terminology.mentions("saxagliptin"))

    def test_extraction_boundary(self):
        for sentence in ("Beta increases risk of Alpha.", "Alpha and Gamma increase risk of Beta.",
                         "Alpha increases risk of Beta only in some groups.", "Alpha risks Beta if unwell.",
                         "Alpha reduces the risk of Beta.", "Alpha lowers risk of Beta."):
            item=dict(source="Alpha",cible="Beta",sl="FacteurRisque",tl="Maladie",
                      relation="FACTEUR_RISQUE_DE",preuve=sentence)
            self.assertFalse(medical.extract_candidates(doc("A",sentence),{"relations":[item]}))

    def test_standalone_title(self):
        claim="Alpha increases the risk of Beta."
        row=dict(source="Alpha",cible="Beta",sl="FacteurRisque",tl="Maladie",
                 relation="FACTEUR_RISQUE_DE",preuve=claim)
        for header in ("Alpha","## **Clinical factors**"):
            p=doc("A",header+"\n\n"+claim)
            self.assertEqual(len(medical.extract_candidates(p,{"relations":[row]})),1)
        for header in ("Only if","Not in this group:","Alpha is not"):
            p=doc("A",header+"\n\n"+claim)
            self.assertFalse(medical.extract_candidates(p,{"relations":[row]}))

    def test_role_not_entity(self):
        claim="FacteurRisque increases the risk of Beta."
        row=dict(source="FacteurRisque",cible="Beta",sl="FacteurRisque",tl="Maladie",
                 relation="FACTEUR_RISQUE_DE",preuve=claim)
        self.assertFalse(medical.extract_candidates(doc("A",claim),{"relations":[row]}))

    def test_nested_source_title(self):
        p=doc("A","###### **_New title_** (95)\n\nA full sentence.")
        self.assertEqual(references.locate(p,"A full sentence.")["section"],"New title (95)")

    def test_pages_bound_to_text(self):
        p=next(c for c in store.load_chunks() if c["metadata"]["doc_id"]=="HAS_DT2_RECO"
               and references.locate(c)["pages"])
        self.assertIn("#page=",references.locate(p)["link"])
        self.assertFalse(references.locate(dict(p,texte="Modified text"))["pages"])
        self.assertFalse(references.locate(doc("A","No page number."))["pages"])

    def test_digest_monitor(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            csv=path/"source.csv"
            csv.write_text("id;url;annee\nA;https://www.who.int/a;2020\n")
            with patch.object(config,"INVENTORY_PATH",csv), patch.object(config,"CHUNKS_PATH",path/"c"), \
                 patch.object(watch,"PATH",path/"log.json"), patch.object(watch,"fetch",
                    side_effect=[("first",[]),("second",[]),ValueError("HTTP 403")]):
                for _ in range(3):
                    watch.scan()
                self.assertEqual([r["status"] for r in watch.read()["A"]],
                    ["Premier relevé","Modification à vérifier","Vérification impossible"])
        with self.assertRaises(ValueError):
            watch.fetch("http://localhost/private")

    def test_two_passwords(self):
        with patch.object(config,"ADMIN_PASSWORD_HASH",admin.hash_password("admin-test")), \
             patch.dict(os.environ,{"PUBLICATION_PASSWORD_HASH":admin.hash_password("publisher-test")}):
            self.assertTrue(publication.authorized("publisher-test"))
            self.assertFalse(publication.authorized("admin-test"))

    def test_withdrawal_during_generation(self):
        p=doc("A","A full supporting statement.")
        state=dict(lang="en",mode="hybrid_guard",question="Why can a lesion heal slowly?",
                   retrieved=dict(passages=[p],facts=[],graph_status="available"))
        with patch.object(publication,"active",side_effect=[{p["chunk_id"]:["Reviewed note"]},{}]), \
             patch.object(rag,"_answers",return_value=True), \
             patch.object(rag,"cited_answer",return_value="A full supporting statement [1].") as chat:
            state.update(rag.n_generate(state))
            self.assertIn("Reviewed note",chat.call_args.args[0][1]["content"])
            self.assertEqual(rag.n_verify(state)["status"],"idk")

    def test_access(self):
        client=TestClient(api.app)
        self.assertEqual(client.get("/admin/editions").status_code,401)
        self.assertEqual(client.post("/admin/releases/DG-0001",json={}).status_code,401)
        with patch.dict(os.environ,{"PUBLICATION_PASSWORD_HASH":""}):
            self.assertFalse(publication.authorized("test"))
        with patch.object(medical,"detail",return_value={"category":"Urgence"}):
            with self.assertRaises(ValueError):
                publication.change("test",{"action":"Publier"})


@unittest.skipUnless(os.getenv("DG_TEST_GRAPH")=="temporary","isolated graph only")
class TestRelease(unittest.TestCase):
    def test_lifecycle(self):
        self.assertEqual(len([r for r in references.register() if r["active"]]),34)
        key=next(r["id"] for r in medical.queue() if r["category"]=="Correction"
                 and r["available"] and r["state"]=="En attente" and r["id"]!="DG-0442")
        case=medical.detail(key)
        src=case["sources"][0]
        p=store.get_kb().by_id[src]
        vote=dict(name="Simulated doctor",qualification="Fixture",reference="Test only",
                  source=src,version=case["hash"],seq=0,statement=case["statement"],
                  reason="Temporary test only",state="Approuvé")
        cmd=dict(action="Publier",seq=1,version=case["hash"],operator="Test publisher",
                 reference="Fictional release",rev=0)
        try:
            with self.assertRaises(ValueError):
                publication.change(key,cmd)
            medical.decide(key,vote)
            self.assertEqual(publication.active([p]),{})
            with self.assertRaises(ValueError):
                publication.change(key,dict(cmd,operator=vote["name"]))
            publication.change(key,cmd)
            self.assertTrue(publication.history(key)[0]["active"])
            self.assertEqual(publication.active([p]),{src:[vote["statement"]]})
            with self.assertRaises(ValueError):
                publication.change(key,cmd)
            with patch.object(references,"fingerprint",return_value="changed"):
                self.assertFalse(publication.active([p]))
            publication.change(key,dict(cmd,action="Retirer",rev=1))
            self.assertFalse(publication.active([p]))
            publication.change(key,dict(cmd,rev=2))
            medical.decide(key,dict(vote,seq=1,state="Rejeté"))
            self.assertFalse(publication.active([p]))
            self.assertEqual(len(publication.history(key)),3)
        finally:
            graph.run("""MATCH (v:VersionRevue {hash:$key})
                OPTIONAL MATCH (v)-[:DIFFUSION|AVIS]->(e)
                DETACH DELETE e SET v.seq=0,v.state='En attente' REMOVE v.published,v.rev""",key=case["hash"])
