"""Offline safety and contract checks. No inference server needed."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from diaguide import api, admin, config, graph, rag, voice
from diaguide.emergency import voice_screen


class Release(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)

    def test_public_api_modes(self):
        for mode in ["vector", "llm_only", "hybrid", "other"]:
            r = self.client.post("/chat", json={"question":"test","mode":mode})
            self.assertEqual(r.status_code,422)
        with patch.object(rag,"answer",return_value={}) as answer:
            self.client.post("/chat",json={"question":"Hello"})
            answer.assert_called_once_with("Hello", [],mode="hybrid_guard")

    def test_bad_input(self):
        for payload in [{"question":"  "},{"question":"x"*1001},
                        {"question":"x","history":[{"role":"system","content":"x"}]},
                        {"question":"x","model":"unknown"}]:
            self.assertEqual(self.client.post("/chat",json=payload).status_code,422)

    def test_alert_precedes_services(self):
        with patch.object(graph,"thresholds",side_effect=AssertionError) as db, patch.object(rag.llm,"chat") as llm:
            r = self.client.post("/chat",json={"question":"My father passed out."}).json()
            self.assertTrue(r["alert"])
            self.assertEqual(r["status"],"emergency")
            db.assert_not_called()
            llm.assert_not_called()

    @patch.object(graph,"emergency_check",return_value=None)
    @patch.object(graph,"thresholds",return_value={})
    def test_no_generation_on_classifier_failure(self,*_):
        for value in ["{}", "invalid", "[]", '{"urgence":"false","categorie":"information"}']:
            with patch.object(rag.llm,"chat",return_value=value), patch.object(rag,"retrieve") as ret:
                self.assertEqual(rag.answer("What is diabetes?")["status"],"idk")
                self.assertEqual(rag.answer("How much insulin should I take?")["status"],"refused")
                ret.assert_not_called()

    def test_graph_then_llm(self):
        with patch.object(graph,"thresholds",return_value={}), patch.object(graph,"emergency_check",return_value="signal"):
            self.assertTrue(rag.answer("Help please")["alert"])
        with patch.object(graph,"thresholds",return_value={}), patch.object(graph,"emergency_check",return_value=None), \
                patch.object(rag.llm,"chat",return_value='{"urgence":true}'):
            self.assertTrue(rag.answer("Help please")["alert"])

    def test_voice_alert_low_confidence(self):
        with patch.object(voice,"transcribe",return_value=dict(text="My dad is unconscious",lang="en",low_confidence=True)):
            data=self.client.post("/stt",files={"audio":("test.wav",b"test")}).json()
            self.assertTrue(data["emergency"] and data["alert"] and data["low_confidence"])

    def test_recorded_transcripts(self):
        with (config.ROOT/"tests/fixtures/stt_synthetic.csv").open(encoding="utf-8-sig") as f:
            rows=list(csv.DictReader(f,delimiter=";"))
        self.assertEqual(len(rows),20)
        self.assertEqual([r["id"] for r in rows if not voice_screen(r["transcription"])[0]],[])

    def test_preliminary_alert_survives_edit(self):
        with patch.object(rag.llm,"chat",side_effect=AssertionError):
            data=self.client.post("/chat",json={"question":"edited", "voice_warning":True}).json()
            self.assertEqual(data["status"], "emergency")
            self.assertTrue(data["alert"])
            self.assertFalse(data["sources"])

    def test_voice_negatives(self):
        for text in ("I ate 45 g of carbs","My HbA1c is 7%", "Je marche 30 minutes", "I have type 2 diabetes"):
            self.assertFalse(voice_screen(text)[0])

    def test_explicit_citation_and_numbers(self):
        with patch.object(rag.llm,"embed",return_value=([[1,0],[1,0]],0)):
            p=[{"texte":"The study included 27 adults."}]
            for s in ("Study of 27 adults.", "Study of 27 adults [2].","Study of 72 adults [1]."):
                self.assertFalse(rag.verify_claims(s,p)[0])
            self.assertTrue(rag.verify_claims("Study of 27 adults [1].",p)[0])

    def test_upload_requires_admin_and_is_quarantined(self):
        payload={"document":("sample.txt",b"Example document")}
        self.assertEqual(self.client.post("/admin/submissions",files=payload).status_code,401)
        with tempfile.TemporaryDirectory() as tmp, patch.object(config,"INDEX_DIR",Path(tmp)), patch.object(admin,"check",return_value=True):
            h={"Authorization":"Bearer test"}
            r=self.client.post("/admin/submissions",headers=h,files=payload)
            self.assertEqual(r.json()["state"],"pending")
            self.assertEqual(len(list((Path(tmp)/"pending").glob("*.txt"))),1)
            self.assertEqual(self.client.post("/admin/submissions",headers=h,files={"document":("x.exe",b"x")}).status_code,422)

    def test_review_requires_evidence(self):
        with self.assertRaises(ValueError):
            graph.set_relation("x","valider","", "")
        self.assertFalse(config.GRAPH_USE_UNVALIDATED)

    def test_readiness(self):
        with patch.object(api,"status",return_value={"stt":{"ok":False}}):
            self.assertEqual(self.client.get("/ready").status_code,503)
        with patch.object(api,"status",return_value={"stt":{"ok":True}}):
            self.assertEqual(self.client.get("/ready").status_code,200)

    def test_corpus(self):
        with config.CHUNKS_PATH.open(encoding="utf8") as f:
            chunks=list(map(json.loads,f))
        last={}
        for row in chunks:
            m=row["metadata"]
            self.assertTrue(300<=m["tokens"]<=500)
            if m["doc_id"] in last:
                self.assertEqual(last[m["doc_id"]]-m["token_start"],50)
            last[m["doc_id"]]=m["token_end"]
        self.assertEqual(len(chunks),len({c["chunk_id"] for c in chunks}))

    def test_graph_degraded(self):
        from diaguide import retrieval
        with patch.object(retrieval,"get_kb") as get, patch.object(graph,"graph_retrieve",side_effect=RuntimeError):
            kb=get.return_value
            kb.vector_search.return_value=[("c",.8)]
            kb.bm25_search.return_value=[("c",1.)]
            kb.by_id={"c":{"metadata":{"doc_id":"d"}}}
            self.assertEqual(retrieval.retrieve("example")["graph_status"],"unavailable")

    def test_logout_revokes_token(self):
        with patch.object(config,"ADMIN_PASSWORD_HASH",admin.hash_password("sample-pass")):
            token = self.client.post("/admin/login",json={"password":"sample-pass"}).json()["token"]
            h={"Authorization":"Bearer "+token}
            self.assertEqual(self.client.post("/admin/logout",headers=h).status_code,200)
            self.assertEqual(self.client.get("/admin/documents",headers=h).status_code,401)

    def test_no_partial_verification(self):
        with patch.object(rag,"verify_claims",return_value=("One [1].",[{"gardee":True},{"gardee":False}])), \
             patch.object(rag,"format_sources",return_value=[{"n":1}]):
            state=dict(lang="en",raw_answer="One [1]. Two.",mode="hybrid_guard",retrieved={"passages":[{}]})
            self.assertEqual(rag.n_verify(state)["status"],"idk")

    def test_exact_citation_recovery(self):
        sentence="The study enrolled twenty adult volunteers."
        with patch.object(rag.llm,"embed",return_value=([[1,0],[1,0]],0)):
            text, claims=rag.verify_claims(sentence,[{"texte":"Study design. "+sentence+" Results."}])
            self.assertIn("[1]",text)
            self.assertTrue(claims[0]["verbatim"])
            for source in ("Incorrect claim: "+sentence, sentence.replace("twenty","thirty"), "Not "+sentence):
                self.assertFalse(rag.verify_claims(sentence,[{"texte":source}])[0])
