"""The seven prepared answers: exact sources, whole questions only, withdrawn when a source changes."""
import unittest
from unittest.mock import patch

from diaguide import factsheet, prepared, rag, store
from diaguide.emergency import rules_check

ASKED = {
    "gliflozin_kidney": [("fr", "Les gliflozines protègent-elles les reins ?"), ("en", "Do SGLT2 inhibitors protect the kidneys?")],
    "gliflozin_effects": [("fr", "Quels sont les effets indésirables des gliflozines ?"), ("fr", "Effets secondaires de la dapagliflozine"),
                          ("en", "What are the side effects of SGLT2 inhibitors?")],
    "gliflozin_urine": [("fr", "Je prends une gliflozine et j'ai souvent envie d'uriner, est-ce normal ?"),
                        ("en", "I take an SGLT2 inhibitor and I pee a lot, is that normal?")],
    "sulfonylurea_effects": [("fr", "Quels sont les effets secondaires des sulfamides hypoglycémiants ?"),
                             ("en", "What are the side effects of sulfonylureas?")],
    "illness": [("fr", "J'ai un rhume et ma glycémie monte, pourquoi ?"), ("en", "Why does my blood sugar rise when I'm sick?")],
    "after_meal_180": [("fr", "Ma glycémie est à 180 mg/dL après le repas, est-ce trop élevé ?"),
                       ("fr", "Ma glycémie est à 1,8 g/L après le repas"), ("en", "My blood sugar is 180 after a meal, is that too high?")],
    "pregnancy": [("fr", "Je suis enceinte et diabétique, que dois-je surveiller ?"),
                  ("fr", "Que faut-il surveiller pendant la grossesse avec un diabète ?"),
                  ("en", "I'm pregnant and have diabetes, what should I monitor?")],
}


class Prepared(unittest.TestCase):
    def test_each_answer_is_sourced(self):
        by_id = store.get_kb().by_id
        self.assertEqual(set(ASKED), set(prepared.ANSWERS))
        for key, questions in ASKED.items():
            for lang, question in questions:
                with self.subTest(question):
                    self.assertEqual(prepared.topic(question, lang), key)
                    self.assertFalse(rules_check(question).is_emergency)
                    passages, text, quotes = factsheet.assemble(question, lang, by_id)
                    for n, (passage, group) in enumerate(zip(passages, quotes), 1):
                        self.assertIn(f"[{n}]", text)
                        self.assertTrue(group and all(q in passage["texte"] for q in group))
                    self.assertIsNone(rag._DOSE.search(rag.normalize(text)))

    def test_added_details_never_match(self):
        for lang, question in (
                ("fr", "Ma glycémie est à 180 mg/dL, je prends une gliflozine et je vomis"),
                ("fr", "Je prends une gliflozine et j'ai souvent envie d'uriner et je vomis"),
                ("fr", "J'ai un rhume et ma glycémie monte et je respire vite"),
                ("fr", "Ma glycémie est à 380 mg/dL après le repas, est-ce trop élevé ?"),
                ("fr", "Ma glycémie est à 180 mg/dL après le repas et je suis enceinte"),
                ("fr", "Quels sont les effets indésirables de la metformine ?"),
                ("fr", "Je suis enceinte et diabétique et je vomis, que dois-je surveiller ?"),
                ("fr", "Je suis enceinte et diabétique, que dois-je surveiller si je saigne ?"),
                ("en", "What are the side effects of sulfonylureas in children?")):
            self.assertIsNone(prepared.topic(question, lang), question)

    def test_withdrawn_when_a_source_changes(self):
        by_id = store.get_kb().by_id
        for questions in ASKED.values():
            lang, question = questions[0]
            passages, _, quotes = prepared.assemble(question, lang, by_id)
            for passage, group in zip(passages, quotes):
                for quote in group:
                    # Passages overlap, so the same quote can sit in two of them.
                    rest = {k: v for k, v in by_id.items()
                            if v["metadata"]["doc_id"] != passage["metadata"]["doc_id"] or quote not in v["texte"]}
                    self.assertIsNone(prepared.assemble(question, lang, rest), quote)

    def test_shown_without_the_model(self):
        for questions in ASKED.values():
            for lang, question in questions:
                state = dict(question=question, lang=lang, mode="hybrid_guard", retrieved=dict(passages=[], facts=[], graph_status="available"))
                with patch.object(rag.llm, "chat", side_effect=AssertionError("model called")):
                    state.update(rag.n_generate(state))
                    result = rag.n_verify(state)
                self.assertEqual(result["status"], "answered", question)
                self.assertTrue(all("**" not in s["extrait"] and "<br>" not in s["extrait"] for s in result["sources"]))


if __name__ == "__main__":
    unittest.main()
