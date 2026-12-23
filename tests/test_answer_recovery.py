"""Correct answers must not be lost to formatting or to a medicine name in the other language."""
import json
import unittest
from unittest.mock import patch

from diaguide import evidence, rag, terminology


class AnswerRecovery(unittest.TestCase):
    def cite(self, sentence):
        with patch.object(rag.llm, "chat", return_value=json.dumps({"claims": [{"source": 1, "sentence": sentence}]})):
            return rag.cited_answer([], None, 1)

    def test_lowercase_quote_is_kept(self):
        self.assertEqual(self.cite("sulfonylureas increase the risk of hypoglycemia."),
                         "Sulfonylureas increase the risk of hypoglycemia [1].")

    def test_unsafe_shapes_stay_rejected(self):
        for text in ("Avoid fasting in these cases:", "Some drugs, e.g. metformin, help.", "Is it safe?", "", "  "):
            self.assertEqual(self.cite(text), "NO_ANSWER")

    def test_medicine_named_in_both_languages(self):
        self.assertIn("sglt2 inhibitor", terminology.bilingual("Les gliflozines protègent-elles les reins ?"))
        for text in ("Quels sont les symptômes du diabète ?", "À quoi sert la metformine ?"):
            self.assertTrue(terminology.bilingual(text).startswith(text))
        self.assertEqual(terminology.bilingual("Comment protéger ses reins ?"), "Comment protéger ses reins ?")

    def test_side_effects_are_searched_in_english(self):
        self.assertIn("side effects", evidence.expanded(evidence.concepts("Quels sont les effets indésirables des gliflozines ?")))

    def test_brand_finds_its_class(self):
        self.assertIn("glp-1 receptor agonist", terminology.bilingual("I take Ozempic and I feel nauseous"))

    def test_same_paragraph_wins_a_tie(self):
        def passage(name, text):
            return {"chunk_id": name, "texte": text, "metadata": {"titre": "", "doc_id": name}}
        apart = passage("apart", "Semaglutide is a medicine.\n\nOther text.\n\nNausea has many causes.")
        together = passage("together", "Semaglutide may cause nausea.")
        rows = [apart, passage("other", "Foot care."), together]
        pairs = evidence.prompt_passages(rows, "Ozempic nausea")
        self.assertEqual(pairs[0][0]["chunk_id"], "together")

    def test_answer_must_mention_the_subject(self):
        kidneys = "Les gliflozines protègent-elles les reins ?"
        self.assertFalse(evidence.on_topic(kidneys, "Sotagliflozin use was associated with an increase in DKA [2]."))
        self.assertTrue(evidence.on_topic(kidneys, "Les gliflozines ralentissent la maladie rénale [1]."))
        self.assertFalse(evidence.on_topic("I take Ozempic and I feel nauseous", "Metformin lowers glucose [1]."))
        for question, answer in (("Quels sont les effets indésirables des gliflozines ?", "Elles exposent à une acidocétose [1]."),
                                 ("À quoi sert la metformine ?", "Elle réduit l’hyperglycémie [1]."),
                                 ("Comment protéger ses reins ?", "Une réponse [1].")):
            self.assertTrue(evidence.on_topic(question, answer))

    def generate(self, *replies, lang="fr", question="Les sulfamides hypoglycémiants font-ils grossir ?"):
        passage = {"chunk_id": "a", "texte": "Sulfonylureas can cause weight gain.",
                   "metadata": {"doc_id": "a", "titre": "T", "organisme": "O", "annee": 2026}}
        state = {"mode": "hybrid_guard", "lang": lang, "question": question,
                 "retrieved": {"passages": [passage], "facts": [], "best_similarity": .8, "graph_status": "unused"}}
        with patch("diaguide.store.get_kb") as kb, patch.object(rag.llm, "chat", side_effect=[json.dumps(r) for r in replies]) as chat:
            kb.return_value.by_id = {"a": passage}
            raw = rag.n_generate(state)["raw_answer"]
        self.assertEqual(chat.call_count, len(replies))
        return raw

    def test_wrong_language_is_translated(self):
        def claim(text): return {"claims": [{"source": 1, "sentence": text}]}
        yes, no = {"answers": True}, {"answers": False}
        english, french = "They are a cause of weight gain in the body.", "Ils peuvent entraîner une prise de poids."
        self.assertEqual(self.generate(claim(english), {"sentence": french}, yes), french[:-1] + " [1].")
        self.assertEqual(self.generate(claim(french), {"sentence": "Weight gain can occur."}, yes, lang="en",
                                       question="Do sulfonylureas cause weight gain?"), "Weight gain can occur [1].")
        # Off the subject: one second attempt, then nothing.
        self.assertEqual(self.generate(claim("Le sommeil compte."), no, claim(french), yes), french[:-1] + " [1].")
        self.assertEqual(self.generate(claim("Le sommeil compte."), no, claim("Le sport compte."), no), "NO_ANSWER")
        self.assertEqual(self.generate(claim("Le sommeil compte."), {"answers": "yes"}, {"claims": []}), "NO_ANSWER")

    def test_medicines_are_not_compared_by_the_model(self):
        with patch.object(rag.llm, "chat", return_value='{"answers": true}') as chat:
            self.assertFalse(rag._answers("Quelle est la différence entre insuline rapide et insuline lente ?", "L'insuline rapide agit vite [1].", None))
            chat.assert_not_called()
            self.assertTrue(rag._answers("À quoi sert la metformine ?", "La metformine réduit la glycémie [1].", None))

    def test_plural_counts_as_the_subject(self):
        self.assertTrue(evidence.on_topic("Je prends de la metformine et j'ai la diarrhée", "La metformine peut causer des diarrhées [1]."))

    def verified(self, sentence, source):
        with patch.object(rag.llm, "verification_vectors", return_value=[[1., 0.], [1., 0.]]):
            return rag.verify_claims(sentence + " [1].", [{"texte": source}])[0]

    def test_a_medicine_amount_is_never_shown(self):
        for text in ("On commence par 4 unités en moyenne", "Start with 10 units a day", "Prendre 500 mg de metformine",
                     "On commence par quatre unités", "Une dose de 0,5 mg/kg"):
            self.assertEqual(self.verified(text, text + "."), "", text)
        for text in ("La glycémie cible est de 130 mg/dL", "Prendre 15 g de glucides", "Le seuil est de 30 mg/g"):
            self.assertTrue(self.verified(text, text + "."), text)

    def test_a_reversed_limit_is_rejected(self):
        source = "About 2 hours after a meal starts: less than 180 mg/dL."
        self.assertEqual(self.verified("La glycémie peut être supérieure à 180 mg/dL", source), "")
        self.assertTrue(self.verified("La glycémie doit être inférieure à 180 mg/dL", source))
        self.assertTrue(self.verified("La cible est 180 mg/dL", source))

    def test_unrelated_passages_are_dropped(self):
        rows = [({"chunk_id": n, "texte": t, "metadata": {"doc_id": n, "titre": ""}},) * 2 for n, t in
                (("cover", "Table of contents."), ("other", "Metformin may cause nausea."), ("right", "Semaglutide may cause nausea."))]
        self.assertEqual([p["chunk_id"] for p, _ in evidence.closest(rows, "Ozempic nausea")], ["right"])
        self.assertEqual([p["chunk_id"] for p, _ in evidence.closest(rows, "nausea")], ["other", "right"])
        self.assertEqual(evidence.closest(rows, "zzz"), rows)


if __name__ == "__main__":
    unittest.main()
