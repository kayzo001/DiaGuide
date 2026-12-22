import unittest
from unittest.mock import patch

from diaguide import dialogue, evidence, language, learning, rag


def turns(*questions):
    return [{"role": "user", "content": q} for q in questions]


def read(question, *prior):
    return rag.n_input(dict(question=question, history=turns(*prior), mode="hybrid_guard"))


class LearningTests(unittest.TestCase):
    def test_explicit_style_is_per_turn(self):
        for prefix, level in [("Je débute", "simple"), ("En détail", "detailed")]:
            result = read(prefix + ", c'est quoi le DT2 ?")
            self.assertEqual(result["style"], level)
            self.assertIn("type 2", result["resolved"])
        self.assertEqual(read("Et les symptômes ?", "Je débute, c'est quoi le DT2 ?")["style"], "standard")
        en = read("In simple terms, what is type 2 diabetes?")
        self.assertEqual((en["lang"], en["style"]), ("en", "simple"))
        self.assertEqual(read("tell me more", "what is type 2 diabetes?")["lang"], "en")

    def test_style_recall_is_bounded(self):
        self.assertIn("metformine", read("plus de détails", "c'est quoi la metformine ?")["resolved"])
        self.assertIn("type 2", read("ما فهمتش", "شنو هو السكري من النوع الثاني؟")["resolved"])
        self.assertEqual(read("Je débute")["resolved"], "")
        for old in ("Je prends combien d'insuline ?", "Mon DT2 avec une grossesse", "ma glycémie 0,4 g/l"):
            self.assertEqual(read("j'ai pas compris", old)["resolved"], "")
        self.assertIsNone(learning.recall("en bref", [dict(role="assistant", content="DT1")]))

    def test_revisit_part_and_continue(self):
        pair = "C'est quoi le DT1 ? C'est quoi le DT2 ?"
        choice = "Reprends la deuxième question"
        self.assertIn("type 2", read(choice, pair, *(["merci"]*12))["resolved"])
        self.assertIn("type 2", read("et les symptômes ?", pair, choice)["resolved"])
        self.assertIn("type 1", read("première question", pair, choice)["resolved"])
        self.assertIn("type 1", read("et les symptômes ?", pair, choice, "première question")["resolved"])
        self.assertEqual(read("troisième question", pair)["resolved"], "")
        self.assertEqual(read("en clair", pair)["resolved"], "")
        self.assertEqual(read(choice, pair, "en clair")["style"], "simple")
        self.assertEqual(learning.choices(turns(pair), "fr"), ["Première question", "Deuxième question"])
        self.assertIn("symptômes", read(choice, "DT2 ? Et les symptômes ?")["resolved"])
        self.assertEqual(read(choice, "DT1 ? combien je prends ?")["resolved"], "")
        self.assertEqual(read(choice, pair, "Mon traitement ?")["resolved"], "")

    def test_contextual_clarification_pipeline(self):
        pair = "DT1 ? DT2 ?"
        with patch.object(rag, "_thresholds", return_value=None), patch.object(rag, "_graph_level", return_value=[]), \
                patch.object(rag, "llm_classify", return_value=dict(urgence=False, categorie="information")), \
                patch.object(rag, "retrieve") as retrieve:
            answer = rag.answer("en clair", turns(pair))
            self.assertEqual(answer["categorie"], "clarify")
            self.assertEqual(len(answer["choices"]), 2)
            self.assertEqual(rag.answer("en clair", turns(pair), voice_warning=True)["status"], "emergency")
            retrieve.assert_not_called()

    def test_shared_question_keeps_distinct_sources_and_limits(self):
        for question in ("Comment le sport et le sommeil affectent-ils la glycémie ?",
                         "How do exercise and sleep affect blood sugar?"):
            parts = read(question)["parts"]
            self.assertEqual([evidence.effect_topic(p) for p in parts], ["activity","sleep"])
            self.assertEqual(evidence.effect_topic(read("second question",question)["resolved"]), "sleep")
        for q in ("How do exercise and sleep affect blood sugar in children?",
                  "Comment le sport et le sommeil affectent la glycémie sous insuline ?",
                  "How do exercise and physical activity affect blood sugar?"):
            self.assertFalse(dialogue.shared_effect(q))

    def test_multilingual_scope(self):
        self.assertIn("type 2", read("chno asbab dyal dt2")["resolved"])
        self.assertIn("complications", read("والمضاعفات؟", "شنو هو السكري من النوع الثاني؟")["resolved"])
        self.assertIn("différence", language.alias("ما الفرق بين النوع الأول و الثاني؟"))
        for q in ("chno asbab dyal dt2 35 mg/dl", "ما هي مضاعفات السكري عند الحامل؟"):
            self.assertIsNone(language.alias(q))
        self.assertEqual(rag.rule_classify("wach n7bes lmetformine ?"),"prescription")
        self.assertEqual(rag.rule_classify("نوقف الميتفورمين؟"),"prescription")

    def test_education_never_overrides_safety(self):
        with patch.object(rag, "retrieve") as search:
            self.assertEqual(rag.answer("Je débute, glycémie 0,3 g/l")["status"],"emergency")
            with patch.object(rag, "_thresholds", return_value=None), patch.object(rag, "_graph_level", return_value=[]), \
                    patch.object(rag, "llm_classify", return_value=dict(urgence=False,categorie="information")) as guard:
                q="En détail, combien d'unités d'insuline je dois prendre ?"
                self.assertEqual(rag.answer(q)["status"],"refused")
                self.assertIn(q,guard.call_args.args[0])
            search.assert_not_called()

