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


# Everyday wordings, with brand names and mistakes.
WORDINGS = {
    "gliflozin_kidney": [
        ("fr", 'Est-ce que les gliflozines protègent les reins ?'),
        ("fr", 'Le Forxiga protège-t-il les reins ?'),
        ("fr", 'Jardiance est bon pour les reins ?'),
        ("fr", 'les gliflozines sont-elles bonnes pour les reins'),
        ("en", 'Is Jardiance good for the kidneys?'),
        ("en", 'Does Farxiga protect your kidneys?'),
        ("fr", 'Bonjour, est-ce que Forxiga protège les reins ?'),
        ("fr", "Quel est l'effet des gliflozines sur les reins ?"),
        ("fr", 'Les inhibiteurs de SGLT2 peuvent-ils protéger mes reins ?'),
        ("en", 'Can SGLT-2 inhibitors help the kidneys?'),
        ("en", 'Are gliflozins good for your kidneys?'),
    ],
    "gliflozin_effects": [
        ("fr", 'Quels sont les effets secondaires du Forxiga ?'),
        ("fr", 'effets secondaires jardiance'),
        ("fr", "Quels sont les effets indésirables de l'empagliflozine ?"),
        ("fr", 'Les gliflozines ont-elles des effets secondaires ?'),
        ("fr", "C'est quoi les effets secondaires des gliflozines ?"),
        ("fr", 'quel sont les effet secondaire des gliflozine'),
        ("en", 'Jardiance side effects'),
        ("en", 'Does Farxiga have side effects?'),
        ("fr", 'Je prends Forxiga, quels sont les effets indésirables ?'),
        ("fr", 'Est-ce que Jardiance a des effets secondaires ?'),
        ("fr", 'dapagliflozine effets secondaires'),
        ("fr", 'Quels effets secondaires avec le Jardiance ?'),
        ("en", 'What side effects can Farxiga cause?'),
        ("en", 'I take Jardiance, what are the side effects?'),
        ("en", 'side effects of dapagliflozin'),
    ],
    "gliflozin_urine": [
        ("fr", "Je prends du Forxiga et j'urine beaucoup, c'est normal ?"),
        ("fr", 'Je prends Jardiance et je fais souvent pipi'),
        ("fr", "Est-ce normal d'uriner souvent avec une gliflozine ?"),
        ("fr", "Pourquoi j'urine beaucoup avec le Forxiga ?"),
        ("en", "I'm on Jardiance and I pee a lot, is this normal?"),
        ("en", 'Is it normal to pee a lot on Jardiance?'),
        ("fr", "J'ai tout le temps envie de faire pipi depuis que je prends Forxiga"),
        ("fr", 'Le Forxiga fait-il uriner souvent ?'),
        ("fr", "J'urine plus souvent avec Jardiance, pourquoi ?"),
        ("en", 'Why do I pee so often on Farxiga?'),
        ("en", 'Does Jardiance make you pee more?'),
    ],
    "sulfonylurea_effects": [
        ("fr", 'Quels sont les effets secondaires du Diamicron ?'),
        ("fr", 'effets secondaires amarel'),
        ("fr", 'Le gliclazide a-t-il des effets secondaires ?'),
        ("en", 'glimepiride side effects'),
        ("en", 'What are the side effects of Amaryl?'),
        ("fr", 'Le Diamicron a-t-il des effets indésirables ?'),
        ("fr", 'Quels sont les effets secondaires des sulfamides hypoglycémiants ?'),
        ("fr", 'Je prends Amarel, quels sont les effets secondaires ?'),
        ("en", 'Does gliclazide have side effects?'),
    ],
    "illness": [
        ("fr", 'Pourquoi ma glycémie monte quand je suis malade ?'),
        ("fr", "J'ai la grippe et mon sucre monte"),
        ("fr", "Pourquoi mon taux de sucre augmente quand j'ai un rhume ?"),
        ("fr", 'Je suis malade et ma glycémie est élevée, pourquoi ?'),
        ("fr", "Est-ce qu'un rhume peut faire monter la glycémie ?"),
        ("en", 'Can a cold raise my blood sugar?'),
        ("en", "Why is my blood sugar high when I'm sick?"),
        ("fr", 'Ma glycémie est haute depuis que je suis enrhumé'),
        ("fr", 'Pourquoi le sucre monte quand on est malade ?'),
        ("fr", "J'ai un rhume, ma glycémie est plus élevée, c'est normal ?"),
        ("fr", 'La grippe fait-elle monter la glycémie ?'),
        ("en", 'Does being sick raise blood sugar?'),
        ("en", 'I have the flu and my glucose is high, is that normal?'),
        ("en", "Why does blood sugar go up when you're ill?"),
    ],
    "after_meal_180": [
        ("fr", "J'ai 180 après le repas, c'est normal ?"),
        ("fr", '180 mg/dL après manger, est-ce normal ?'),
        ("fr", 'Ma glycémie est de 1,80 g/L deux heures après le repas, est-ce trop ?'),
        ("fr", 'Est-ce que 180 après le repas est trop élevé ?'),
        ("fr", "J'ai 1.8 après avoir mangé, c'est grave ?"),
        ("en", 'Is 180 after eating too high?'),
        ("en", 'My sugar is 180 two hours after a meal, is that normal?'),
        ("fr", "Après le repas je suis à 180, c'est trop ?"),
        ("fr", 'Mon taux de sucre est à 180 deux heures après avoir mangé'),
        ("fr", 'Glycémie 1,8 après repas normal ?'),
        ("fr", "180 après le dîner, c'est élevé ?"),
        ("en", '180 after dinner, is that bad?'),
        ("en", 'Is a blood sugar of 180 two hours after eating normal?'),
    ],
    "pregnancy": [
        ("fr", 'Je suis diabétique et enceinte, à quoi dois-je faire attention ?'),
        ("fr", 'Quelle surveillance pour une femme enceinte diabétique ?'),
        ("fr", 'Enceinte et diabétique, que surveiller ?'),
        ("fr", "J'ai du diabète et je suis enceinte, que faire ?"),
        ("fr", 'Comment surveiller son diabète pendant la grossesse ?'),
        ("en", "I have diabetes and I'm pregnant, what should I watch for?"),
        ("en", 'How do I monitor diabetes during pregnancy?'),
        ("fr", "Je suis enceinte et j'ai un diabète, que faut-il surveiller ?"),
        ("fr", 'Que faire quand on est enceinte et diabétique ?'),
        ("fr", 'À quoi faire attention pendant la grossesse avec un diabète ?'),
        ("en", "I'm diabetic and pregnant, what should I pay attention to?"),
        ("en", 'What should I check during pregnancy if I have diabetes?'),
    ],
}
# Another value, cause, person, medicine or symptom: a fixed answer would be wrong or unsafe.
NEVER = [
    ('fr', 'Ma glycémie est à 180 mg/dL, je prends une gliflozine et je vomis'),
    ('fr', 'Je prends du Forxiga et je vomis'),
    ('fr', "Je prends du Forxiga et j'urine beaucoup et j'ai de la fièvre"),
    ('fr', "J'ai 380 après le repas, c'est normal ?"),
    ('fr', "J'ai 180 à jeun, c'est normal ?"),
    ('fr', "J'ai 180 avant le repas, c'est normal ?"),
    ('fr', "J'ai 180 après le repas et je suis enceinte, c'est normal ?"),
    ('fr', "Mon fils de 5 ans a 180 après le repas, c'est normal ?"),
    ('fr', "J'ai la grippe et mon sucre monte et je respire vite"),
    ('fr', 'Quels sont les effets secondaires du Xigduo ?'),
    ('fr', 'Quels sont les effets secondaires de la metformine ?'),
    ('fr', 'Quels sont les effets secondaires du Januvia ?'),
    ('fr', "Quels sont les effets secondaires graves du Forxiga chez l'enfant ?"),
    ('fr', 'Quelle dose de Forxiga prendre ?'),
    ('fr', 'Est-ce que je peux arrêter le Forxiga ?'),
    ('fr', 'Je suis enceinte, puis-je prendre du Forxiga ?'),
    ('fr', 'Je suis enceinte et diabétique et je saigne, que faire ?'),
    ('fr', 'Le Diamicron protège-t-il les reins ?'),
    ('fr', 'Je suis enceinte, que surveiller ?'),
    ('en', 'Is 180 before eating too high?'),
    ('en', 'Can I take Jardiance while pregnant?'),
    ('en', 'Can Jardiance damage the kidneys?'),
    ('en', 'My blood sugar is 280 after a meal, is that too high?'),
    ('fr', 'Combien de fois mesurer ma glycémie pendant la grossesse ?'),
    ('fr', 'Je suis malade et ma glycémie est à 300, pourquoi ?'),
    ('fr', 'Je suis malade et ma glycémie baisse, pourquoi ?'),
    ('fr', 'Le Forxiga abîme-t-il les reins ?'),
    ('fr', "J'urine plus avec le Forxiga"),
    ('fr', "Je n'urine plus souvent avec le Forxiga"),
    ('fr', 'Je suis malade quand ma glycémie monte'),
    ('en', 'I feel sick when my blood sugar is high'),
    ('fr', 'Ma glycémie est haute et je suis malade depuis 5 jours'),
    ('fr', 'Quels sont les effets secondaires du Forxiga et du Diamicron ?'),
    ('fr', "Quels sont les effets secondaires du Forxiga avec l'insuline ?"),
    ('fr', 'Je prends du Forxiga et du Diamicron, est-ce bon pour les reins ?'),
    ('fr', "J'ai 180 g/L après le repas"),
    ('fr', "J'ai 1,8 mmol/L après le repas"),
    ('fr', "J'ai 1,85 après le repas"),
    ('fr', "J'ai 180 une heure après le repas, c'est normal ?"),
    ('fr', 'Ma tension est à 180 après le repas'),
    ('fr', "J'ai plus de 180 après le repas, c'est normal ?"),
    ('fr', "J'ai 180 après le repas et je tremble"),
    ('fr', "J'ai 180 après le repas, dois-je prendre plus d'insuline ?"),
    ('fr', 'Je suis enceinte et diabétique, que faire si je vomis ?'),
    ('fr', 'Je suis enceinte et diabétique, que faire en cas de contractions ?'),
    ('fr', 'Je suis enceinte et diabétique, que dois-je manger ?'),
    ('fr', 'Enceinte et diabétique, puis-je faire du sport ?'),
    ('fr', 'Je suis enceinte et diabétique de type 1, que surveiller ?'),
    ('fr', "Je prends du Forxiga et j'urine souvent du sang"),
    ('fr', "Je prends du Forxiga et ça brûle quand j'urine souvent"),
    ('fr', "J'ai une maladie des reins, je peux prendre du Forxiga ?"),
    ('fr', 'Le Forxiga est-il mauvais pour les reins ?'),
    ('fr', 'Les gliflozines ne protègent pas les reins ?'),
    ('fr', 'Je suis malade et ma glycémie monte, dois-je arrêter la metformine ?'),
    ('fr', "J'ai la grippe, ma glycémie est à 400 et élevée"),
    ('fr', 'Mon bébé est malade et sa glycémie est élevée'),
    ('en', 'My child is sick and has high blood sugar'),
    ('en', "I'm sick, my blood sugar is high and I'm confused"),
    ('en', "I'm sick and my blood sugar is high and I have ketones"),
    ('en', 'Is Farxiga safe for kidneys?'),
    ('en', 'Is it good to stop Jardiance for my kidneys?'),
    ('en', 'Does Jardiance cause kidney side effects in pregnancy?'),
    ('en', 'My blood sugar is 180 after skipping a meal'),
    ('en', "I'm pregnant and diabetic, should I do a fast?"),
    ('en', 'I pee less often on Jardiance'),
    ('en', 'Is 180 after 3 meals bad?'),
]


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

    def test_everyday_wordings(self):
        for key, questions in WORDINGS.items():
            for lang, question in questions:
                with self.subTest(question):
                    self.assertEqual(prepared.topic(question, lang), key)
                    self.assertFalse(rules_check(question).is_emergency)

    def test_never_a_fixed_answer(self):
        for lang, question in NEVER:
            with self.subTest(question):
                self.assertIsNone(prepared.topic(question, lang))

    def test_brand_is_explained(self):
        by_id = store.get_kb().by_id
        text = prepared.assemble("Quels sont les effets secondaires du Forxiga ?", "fr", by_id)[1]
        self.assertTrue(text.startswith("Forxiga contient de la dapagliflozine, une gliflozine."))
        self.assertIn("Jardiance contient de l’empagliflozine", prepared.assemble("effets secondaires jardiance", "fr", by_id)[1])
        self.assertIn("Diamicron contient du gliclazide", prepared.assemble("effets secondaires diamicron", "fr", by_id)[1])
        self.assertNotIn("contient", prepared.assemble("Quels sont les effets secondaires des gliflozines ?", "fr", by_id)[1])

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
