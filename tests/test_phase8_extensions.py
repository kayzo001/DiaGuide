import unittest
from unittest.mock import patch

from diaguide import combined, dialogue, evidence, interaction, rag
from diaguide.store import get_kb

FR = "Comment le diabète endommage les nerfs et comment la circulation affecte les pieds ?"
PAIR = "Quel est le risque d’hypoglycémie avec l’insuline et les sulfamides hypoglycémiants ?"
FAST = "How does alcohol affect blood glucose with insulin on an empty stomach?"


class PhaseEight(unittest.TestCase):
    def test_time_qualifier_not_repeated(self):
        text = "Sur la durée, exemple [1]."
        self.assertEqual(combined.preserve_time(text,[dict(texte="Avec le temps, exemple.")]),text)

    def test_adjacent_context_only(self):
        first, second = dialogue.questions(FR)
        history = [dict(role="user",content=first)]
        self.assertEqual(evidence.organ_question(second,history),"foot")
        self.assertFalse(evidence.circulation_followup(second,[]))
        self.assertFalse(evidence.circulation_followup(second,history+[dict(role="user",content="autre sujet")]))
        self.assertFalse(evidence.circulation_followup(second+" chez un enfant",history))
        self.assertFalse(dialogue.questions(FR[:-1]+" en cas de grossesse ?"))

    def test_classifier_still_decides(self):
        first, second = dialogue.questions(FR)
        with patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="hors_sujet")) as model:
            decision = rag.n_classify(dict(question=second,history=[dict(role="user",content=first)],
                                            emergency=dict(is_emergency=False)))
            self.assertIn(second,model.call_args.args[0])
            self.assertIn("diabetes",model.call_args.args[0])
            self.assertEqual(decision["categorie"],"hors_sujet")

    def test_indexed_sources(self):
        for q,lang,n in [(PAIR,"fr",1),(FAST,"en",2),
                         ("Comment l’alcool affecte-t-il la glycémie sous insuline à jeun ?","fr",2),
                         ("How do diabetes and high cholesterol affect the heart?","en",2),
                         ("Comment le diabète et l’obésité affectent-ils le cœur ?","fr",2)]:
            pairs=combined.select(q,lang,get_kb().by_id)
            self.assertEqual(len(pairs),n)
            self.assertEqual(len({p["metadata"]["doc_id"] for p,_ in pairs}),n)
            for p,excerpt in pairs:
                self.assertIn(excerpt["texte"],p["texte"])
            self.assertIsNone(combined.select(q,lang,{}))

    def test_no_unrecognized_qualifiers(self):
        for q, lang in [(FAST[:-1]+" during pregnancy?", "en"),(PAIR[:-1]+" si je prends 5 mg ?", "fr"),
                        ("How much insulin should I take?", "en"),("Can I stop my insulin?", "en"),
                        ("Quels sont les risques de la metformine avec l’alcool en cas d’insuffisance rénale ?", "fr")]:
            self.assertIsNone(interaction.sources(q,lang))
        self.assertIsNone(combined.select("How do diabetes and obesity affect the kidneys?","en",get_kb().by_id))

    def test_missing_condition_and_reversed_direction(self):
        q="Comment le diabète et l’obésité affectent-ils le cœur ?"
        self.assertFalse(combined.addresses(q,"fr","Alimentation [1].\nDiabète et cœur [2]."))
        self.assertFalse(combined.covers(PAIR,"fr",["L’insuline et les sulfamides hypoglycémiants diminuent le risque d’hypoglycémie [1]."]))
        self.assertFalse(combined.covers(FAST,"en",["Alcohol with insulin can cause hypoglycemia [1]."]))
        self.assertFalse(combined.addresses(FAST,"en","Alcohol can mask symptoms [1]."))

    def test_verified_medication_language_and_conditions(self):
        lines = [f"{p['texte'][:-1]} [{i}]." for i,(_,p) in
                 enumerate(combined.select(FAST,"en",get_kb().by_id),1)]
        self.assertTrue(combined.covers(FAST,"en",lines))
        self.assertFalse(combined.covers(FAST,"en",[lines[0].replace(" [1]"," while fasting [1]"),lines[1]]))
        self.assertFalse(combined.covers(PAIR,"fr",["L’insuline et les sulfamides hypoglycémiants increase hypoglycemia risk [1]."]))
        self.assertFalse(combined.covers(PAIR,"fr",["Le risque d’hypoglycémie augmente avec l’insuline et les sulfamides hypoglycémiants, prenez 2 unités [1]."]))

    def test_foot_excerpt_is_contiguous(self):
        original,excerpt=evidence.organ_passage("foot",get_kb().by_id)
        self.assertIn(excerpt["texte"],original["texte"])
        self.assertEqual(excerpt["texte"].count("."),2)

