import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from diaguide import conflicts as cf, api, rag, store, comparison
from tests.test_comparison import doc


class ConflictChecks(unittest.TestCase):
    def test_live_corpus(self):
        cases=list(cf.cases().values())
        self.assertTrue(set(cf.TOPICS)<={v["topic"] for v in cases})
        for item in cases:
            a,b=item["sources"]
            self.assertNotEqual(a["org"],b["org"])
            for src in (a,b):
                self.assertIn(src["quote"],store.get_kb().by_id[src["id"]]["texte"])
        self.assertTrue(any(v["topic"]=="eyes" and v["flag"]=="Écart à vérifier" for v in cases))
        self.assertTrue(any(v["topic"]=="met-renal" and v["flag"]=="Actions distinctes" for v in cases))

    def test_opposition(self):
        a=doc("A","Adults with diabetes should use example medication.")
        b=doc("B","Adults with diabetes should not use example medication.")
        for p in [a,b]:
            p["metadata"]["section"]="test"
        rows=cf.build({"a":a,"b":b})
        self.assertEqual(len(rows),1)
        self.assertEqual(next(iter(rows.values()))["flag"],"Opposition possible")
        self.assertFalse(cf.build({"a":a}))
        b["texte"]="Adults with diabetes should not use example medication if unwell."
        self.assertFalse(cf.build({"a":a,"b":b}))

    def test_admin_only_and_stale(self):
        cid,v=next(iter(cf.cases().items()))
        with TestClient(api.app) as client:
            url="/admin/conflicts/"+cid
            self.assertEqual(client.get("/admin/conflicts").status_code,401)
            self.assertEqual(client.get(url).status_code,401)
            self.assertEqual(client.post(url,json={}).status_code,401)
            api.app.dependency_overrides[api.require_admin]=lambda:None
            self.addCleanup(api.app.dependency_overrides.pop,api.require_admin)
            payload=dict(version=v["version"],seq=0,name="Test",qualification="Fixture",reference="Test",
                         reason="Not a real decision",state="À préciser",confirmed=True)
            with patch.object(cf.graph,"run",return_value=[]) as query:
                self.assertEqual(client.post(url,json=dict(payload,confirmed=False)).status_code,422)
                self.assertEqual(client.post(url,json=dict(payload,version="0"*64)).status_code,409)
                query.assert_not_called()
                self.assertEqual(client.post(url,json=payload).status_code,409)
                query.return_value=[dict(seq=1,state="À préciser")]
                self.assertEqual(client.post(url,json=payload).json()["seq"],1)

    def test_chat(self):
        for q in ["Compare la metformine et la fonction rénale ADA et MSPS",
                  "Compare le dépistage de la rétinopathie OMS et MSPS"]:
            state=dict(question=q,lang="fr",mode="hybrid_guard",retrieved=dict(passages=[],facts=[]))
            state.update(rag.n_generate(state))
            r=rag.n_verify(state)
            self.assertEqual(len(r["sources"]),2)
            self.assertNotIn("moitié",str(r))
            self.assertEqual(rag.n_verify(dict(state,raw_answer=state["raw_answer"]+"!"))["status"],"idk")
        self.assertFalse(cf.match("Compare les insulines pour mon enfant",store.get_kb().by_id))
        with patch.object(rag,"retrieve",side_effect=AssertionError),patch.object(rag,"_graph_level",return_value=[]), \
             patch.object(rag,"_thresholds",return_value=None),patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="information")):
            self.assertEqual(rag.answer("Compare ADA et MSPS, quelle dose dois-je prendre ?")["status"],"refused")
            self.assertEqual(rag.answer("Compare OMS et HAS, glycémie 38 mg/dL")["status"],"emergency")


    def test_screening_intervals(self):
        a=doc("A","Adults with type 2 diabetes should undergo retinal screening annually.")
        b=doc("B","Les adultes avec un diabète de type 2 doivent avoir un dépistage de la rétinopathie tous les 12 mois.")
        def flag():
            return next(iter(cf.build({"a":a,"b":b}).values()))["flag"]
        self.assertEqual(flag(),"Concordance à vérifier")
        b["texte"]=b["texte"].replace("12 mois","24 mois")
        self.assertEqual(flag(),"Écart à vérifier")
        b["texte"]=b["texte"].replace("type 2","type 1")
        self.assertEqual(flag(),"Contextes distincts")
        b["texte"]=b["texte"][:-1]+" sauf en cas de complications."
        self.assertFalse(cf.build({"a":a,"b":b}))
