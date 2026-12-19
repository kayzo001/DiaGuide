import unittest
from unittest.mock import patch

from diaguide import conversation as conv, rag


class MedicationChatTests(unittest.TestCase):
    def test_classifier_context(self):
        with patch.object(rag.llm, "chat", return_value='{"urgence":false,"categorie":"hors_sujet"}') as chat:
            for question in ("Compare les statines selon l'âge OMS et NIDDK", "What is glyburide?",
                             "les iSGLT2 ?", "DPP-4", "agonistes GLP-1", "sémaglutide"):
                self.assertEqual(rag.llm_classify(question)["categorie"], "hors_sujet")
                prompt = chat.call_args.args[0][0]["content"]
                self.assertIn(rag._MED_SCOPE, prompt)
                self.assertTrue(prompt.endswith(question))
            for question in ("CGM", "examen des pieds", "statinette", "la météo"):
                rag.llm_classify(question)
                self.assertNotIn(rag._MED_SCOPE, chat.call_args.args[0][0]["content"])

    def test_memory(self):
        h = [dict(role="user", content="Compare les statines selon l'âge OMS et NIDDK"),
             dict(role="assistant", content="insuline")]
        for q in ("et leurs effets secondaires ?", "effets indésirables ?", "ça sert à quoi ?"):
            self.assertIn("statines", conv.resolve(q, h))
        h.append(dict(role="user", content="metformine ou statine ?"))
        self.assertEqual(conv.resolve("et les effets secondaires ?", h), "")
        self.assertFalse(conv.faithful_rewrite("statines ?", "insuline ?"))
        self.assertTrue(conv.faithful_rewrite("statines ?", "What are statins?"))

    def test_guards(self):
        with patch.object(rag,"_graph_level",return_value=[]), patch.object(rag,"_thresholds",return_value=None), \
             patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="information")), \
             patch.object(rag,"retrieve",side_effect=AssertionError):
            for q in ("Puis-je arrêter les statines ?", "jpeux prendre du gliclazide ?",
                      "Should I start sitagliptin?", "et je peux les arrêter ?", "Quelle dose de metformine ?"):
                self.assertEqual(rag.answer(q)["status"],"refused",q)
            self.assertEqual(rag.answer("Je prends une statine et ma glycémie est à 38 mg/dL")["status"],"emergency")
