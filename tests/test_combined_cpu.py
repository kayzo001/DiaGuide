import unittest
from unittest.mock import patch

from diaguide import combined, config, evidence, rag
from diaguide.store import get_kb


Q = "How do diabetes and high blood pressure affect the kidneys and the heart?"
FR = "Comment le diabète et l’hypertension affectent-ils les reins et les yeux ?"
LINES = ["Diabetes can affect the kidneys and heart [1].",
         "High blood pressure can affect the kidneys and heart [2]."]


class CombinedCPU(unittest.TestCase):
    def setUp(self):
        self.active = get_kb().by_id
        self.pairs = combined.select(Q, "en", self.active)
        self.state = dict(mode="hybrid_guard", lang="en", question=Q,
                          retrieved=dict(facts=[], graph_status="available", best_similarity=1,
                                         passages=[p for p, _ in self.pairs]))

    def test_two_live_sources_required(self):
        for q, lang in [(FR,"fr"), (Q,"en")]:
            pairs = combined.select(q, lang, self.active)
            self.assertEqual(len({p["metadata"]["doc_id"] for p, _ in pairs}), 2)
            for p, excerpt in pairs:
                self.assertIn(excerpt["texte"], p["texte"])
            first, second = (p for p, _ in pairs)
            self.assertIsNone(combined.select(q, lang, {1:first}))
            self.assertIsNone(combined.select(q, lang, {1:first, 2:dict(second, texte="updated")}))

    def test_qualified_questions(self):
        for suffix in [" during pregnancy", " in children", " at 8 mmol/L", " and what dose should I take"]:
            self.assertIsNone(combined.scope(Q[:-1]+suffix+"?", "en"))
        self.assertIsNone(combined.scope(Q.replace("the kidneys","my kidneys"), "en"))

    def test_attribution_and_uncertainty(self):
        self.assertTrue(combined.covers(Q,"en",LINES))
        self.assertFalse(combined.covers(Q,"en",LINES[:1]))
        for original, replacement in [("can","will"),("can","cannot"),("heart","eyes"),
                                      ("[2]","[1]"),("High blood pressure","Diabetes")]:
            self.assertFalse(combined.covers(Q,"en",[LINES[0],LINES[1].replace(original,replacement)]))

    @patch.object(config, "LLM_NUM_GPU", 0)
    @patch("diaguide.publication.active", return_value={})
    @patch.object(rag, "_answers", new=lambda *_: True)
    @patch.object(rag, "cited_answer", return_value="\n".join(LINES))
    def test_publication_during_generation(self, model, register):
        generated = rag.n_generate(self.state)
        self.assertIn("combined", generated["retrieved"])
        model.assert_called_once()
        register.return_value = {self.pairs[0][0]["chunk_id"]:["updated"]}
        with patch.object(rag,"verify_claims") as verify:
            self.assertEqual(rag.n_verify({**self.state,**generated})["status"], "idk")
            verify.assert_not_called()
        self.assertNotIn("combined", rag.n_generate(self.state)["retrieved"])

    @patch.object(config, "LLM_NUM_GPU", 0)
    @patch("diaguide.publication.active", return_value={})
    @patch.object(rag, "cited_answer", return_value="NO_ANSWER")
    def test_fallback(self, model, register):
        self.assertNotIn("combined", rag.n_generate(self.state)["retrieved"])
        self.assertEqual(model.call_count,2)
        for changes in [dict(graph_status="unavailable"),dict(facts=["extra"]),dict(best_similarity=0)]:
            state = dict(self.state, retrieved={**self.state["retrieved"], **changes})
            with patch.object(combined,"select") as select:
                rag.n_generate(state)
                select.assert_not_called()

    def test_organ_followup(self):
        q = "Why might early kidney disease go unnoticed?"
        history = [dict(role="user",content="How can diabetes damage the kidneys?")]
        self.assertIsNone(evidence.organ_question(q))
        self.assertIsNone(evidence.organ_question(q.replace("kidney","eye"), history))
        self.assertEqual(evidence.organ_question(q, history),"kidney")
        for topic in ("foot","eye","kidney","nerve"):
            self.assertIsNotNone(evidence.organ_passage(topic,self.active))
        state = dict(self.state, question=q, history=history, raw_answer="The eyes are affected [1].")
        with patch.object(rag,"verify_claims") as verify:
            self.assertEqual(rag.n_verify(state)["status"],"idk")
            verify.assert_not_called()

