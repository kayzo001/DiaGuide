import os
import unittest
from collections import Counter
from diaguide import graph, config


class Audit(unittest.TestCase):
    def test_projection(self):
        corpus = config.CHUNKS_PATH
        rows = graph.audited_candidates(corpus.with_name("candidates.json"), corpus)
        self.assertEqual(Counter(x["hold"] for x in rows), {True:950, False:62})
        self.assertEqual(len({x["audit_id"] for x in rows}),1012)
        for i in (98,168,190,214,215,216,217,377,700,728):
            self.assertTrue(rows[i-1]["hold"])
        self.assertEqual([rows[i-1]["sl"] for i in (56,259,260)], ["Symptome","Complication","Complication"])
        self.assertTrue(all(len(x["chunks"])==1 for x in rows if not x["hold"]))
        with self.assertRaises(ValueError):
            graph.audited_candidates(corpus.with_name("candidates.json"),corpus.with_name("candidates.json"))

    def test_second_pass(self):
        import json
        rows = json.loads(config.CHUNKS_PATH.with_name("review.json").read_text(encoding="utf8"))["rows"]
        batch = [x for x in rows if "initial" in x]
        self.assertEqual(Counter(x["initial"] for x in batch), {"ECART":420,"CONTEXTE":369})
        self.assertEqual(Counter(x["action"] for x in batch), {"AVIS":22,"ECARTER":184,"REFORMULER":50,"CONTEXTE":303,"ECART":230})
        for row in batch:
            self.assertEqual([z[0] for z in row["checks"]],row["all_old"]+row["all_new"])
            self.assertEqual(row["eligible"], row["action"]=="AVIS")
            self.assertFalse(row["approved"])
        for i in (69,179,843,1012):
            self.assertEqual(rows[i-1]["status"], "ECARTER")

    def test_corrections(self):
        import json
        path=config.CHUNKS_PATH
        rows=json.loads(path.with_name("review.json").read_text(encoding="utf8"))["rows"]
        batch=[x for x in rows if "revision" in x and "batch4" not in x]
        self.assertEqual(Counter(x["prior_status"] for x in batch), {"SCHEMA":59,"REFORMULER":50})
        self.assertEqual(Counter(x["status"] for x in batch), {"RETIRE":39,"PROPOSITION":70})
        for x in batch:
            rev=x["revision"]
            self.assertTrue(rev["paired"] and rev["anchor"] and rev["sl"] and rev["tl"])
            self.assertTrue(rev["reference"].startswith(x["doc"]+"_chunk"))
            self.assertFalse(x["eligible"] or x["approved"])
            self.assertEqual(bool(rev["target"]), x["status"]=="PROPOSITION")
        self.assertEqual(rows[260]["revision"]["relation"], "FACTEUR_RISQUE_DE")
        self.assertEqual(rows[376]["revision"]["target"], "hypoglycémie")
        self.assertEqual(rows[603]["status"],"RETIRE")

    def test_final_batch(self):
        import json
        corpus = config.CHUNKS_PATH
        rows = json.loads(corpus.with_name("review.json").read_text(encoding="utf8"))["rows"]
        projected = graph.audited_candidates(corpus.with_name("candidates.json"), corpus)
        by_id = {x["id"]:x for x in rows}
        batch = [x for x in rows if "batch4" in x]
        self.assertEqual(Counter(x["prior_status"] for x in batch), {"SOURCE":120,"ECART":230,"CONTEXTE":303})
        self.assertEqual(Counter(x["status"] for x in batch), {"ECARTER":249,"SANS_PREUVE":190,"RENVOI":114,"PROPOSITION":100})
        for x in batch:
            self.assertTrue(projected[int(x["id"][3:])-1]["hold"])
            self.assertFalse(x["approved"] or x["eligible"])
            if x["status"] == "RENVOI":
                self.assertIn(by_id[x["batch4"]["link"]]["status"], ("PROPOSITION","MEDECIN"))
            if x["status"] == "PROPOSITION":
                self.assertTrue(x["revision"]["anchor"] and x["revision"]["target"])
                self.assertEqual(x["revision"]["source"],x["chunk"])
        self.assertNotEqual(rows[441]["revision"]["relation"],"TRAITE")

    @unittest.skipUnless(os.getenv("DG_TEST_GRAPH")=="temporary","disposable database only")
    def test_hold(self):
        row = graph.run("MATCH ()-[r]->() WHERE r.audit_id IS NOT NULL RETURN count(r) AS n, "
                        "count(DISTINCT r.audit_id) AS ids, count(CASE WHEN r.valide=true THEN 1 END) AS approved, "
                        "count(CASE WHEN r.audit_hold AND size(r.sources)=0 THEN 1 END) AS held")[0]
        self.assertEqual(row, dict(n=1012,ids=1012,approved=0,held=950))
        self.assertEqual(len(graph.pending_relations(1100)),62)
        corrected = graph.run("MATCH ()-[r]->() WHERE r.review_chunk IS NOT NULL AND r.audit_hold "
                              "RETURN r.audit_status AS status,count(r) AS n")
        self.assertEqual({x["status"]:x["n"] for x in corrected},{"PROPOSITION":170,"RETIRE":39})
        self.assertEqual(graph.run("MATCH ()-[r]->() WHERE r.review_link IS NOT NULL AND r.audit_hold RETURN count(r) AS n")[0]["n"], 114)
        changed=graph.run("MATCH ()-[r]->() WHERE r.audit_id='DG-0442' RETURN elementId(r) AS id, r.review_chunk AS cid")[0]
        with self.assertRaises(ValueError):
            graph.set_relation(changed["id"],"valider","test fixture",changed["cid"])
        label=graph.run("MATCH (s:Entite)-[r]->() WHERE r.audit_id='DG-0261' "
                        "RETURN labels(s) AS labels, r.review_relation AS proposed, elementId(r) AS id, r.review_chunk AS cid")[0]
        self.assertIn("FacteurRisque",label["labels"])
        self.assertNotIn("TypeDiabete",label["labels"])
        self.assertEqual(label["proposed"],"FACTEUR_RISQUE_DE")
        with self.assertRaises(ValueError):
            graph.set_relation(label["id"],"valider","test fixture",label["cid"])
        key = graph.run("MATCH ()-[r]->() WHERE r.audit_id='DG-0168' RETURN elementId(r) AS id")[0]["id"]
        with self.assertRaises(ValueError):
            graph.set_relation(key,"valider","test fixture",graph.pending_relations(1)[0]["chunks"][0])

