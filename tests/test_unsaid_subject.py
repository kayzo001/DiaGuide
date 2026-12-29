"""Follow-ups that leave the subject unsaid, and the same answers on CPU and GPU."""
import unittest
from unittest.mock import patch

from diaguide import comparison, config, conversation, prepared


def chat(*questions):
    return [m for q in questions for m in ({"role": "user", "content": q}, {"role": "assistant", "content": "Réponse."})]


START = "C'est quoi le diabète de type 2 ?"


class UnsaidSubject(unittest.TestCase):
    def test_follow_ups_keep_their_subject(self):
        for history, question, topic in (
                ((START,), "Et la différence avec le type 1 ?", "diabetes_types"),
                ((START, "Quelles sont les causes ?"), "Comment on le surveille ?", "monitoring"),
                ((START, "C'est quoi l'HbA1c ?"), "Quels aliments faut-il limiter ?", "eating"),
                ((START, "Quels aliments faut-il limiter ?"), "Et les fruits, je peux en manger ?", "fruit"),
                ((START,), "Est-ce que le sport aide ?", "exercise"),
                ((), "Je marche 20 minutes par jour. Quels sont les bienfaits ?", "exercise"),
                ((), "Quels aliments faut-il éviter ?", "eating")):
            with self.subTest(question):
                full = conversation.resolve(conversation.clean(question), chat(*history))
                self.assertEqual(prepared.topic(full, "fr"), topic, full)

    def test_a1c_frequency_reaches_the_source_comparison(self):
        full = conversation.resolve("Et tous les combien faut-il la contrôler ?", chat(START, "C'est quoi l'HbA1c ?"))
        self.assertTrue(comparison.topic(full), full)

    def test_protecting_the_organ_just_discussed(self):
        for organ, topic in (("reins", "kidney_care"), ("pieds", "foot_care")):
            full = conversation.resolve("Et comment les protéger ?", chat(f"Comment le diabète affecte les {organ} ?"))
            self.assertEqual(prepared.topic(full, "fr"), topic)
        full = conversation.resolve("Et comment les protéger ?", chat("J'ai une maladie des reins"))
        self.assertFalse(full and prepared.topic(full, "fr"), full)

    def test_organ_after_complications(self):
        history = chat(START, "Quels sont les signes d'une hypoglycémie ?", "Quelles complications peut-on avoir avec le temps ?")
        self.assertEqual(conversation.resolve("Et pour les yeux ?", history), "Comment le diabète affecte les yeux ?")

    def test_preventing_another_low(self):
        for said in ("Ma glycémie est à 0,45 g/L et je tremble", "J'ai fait une hypoglycémie hier"):
            for question in ("Ça va mieux maintenant, merci. Comment éviter que ça recommence ?", "Comment éviter que ça se reproduise ?"):
                for thanks in ((), ("Merci",)):
                    with self.subTest(said=said, question=question):
                        full = conversation.resolve(conversation.clean(question), chat(said, *thanks))
                        self.assertEqual(prepared.topic(full, "fr"), "low_glucose_prevention", full)
        for said in (("Mon bébé a une glycémie à 0,45 g/L",), ("Je suis enceinte", "Ma glycémie est à 0,45 g/L"),
                     ("Ma glycémie est à 3,5 g/L",), ("Mon orteil est devenu noir",), ("Ma glycémie est à 0,45 g/L", "J'ai mal au genou"), ()):
            with self.subTest(said=said):
                full = conversation.resolve("Comment éviter que ça recommence ?", chat(*said))
                self.assertFalse(full and prepared.topic(full, "fr"), full)

    def test_special_situations_never_get_the_general_answer(self):
        for said in ("Je suis enceinte", "Mon fils a un diabète de type 1", "J'ai une insuffisance rénale", "J'ai mal au cœur",
                     "J'ai un diabète gestationnel", "Je suis allergique aux noix", "Il a 6 ans"):
            for question in ("Quels aliments faut-il limiter ?", "Et les fruits, je peux en manger ?", "Est-ce que le sport aide ?"):
                with self.subTest(said=said, question=question):
                    full = conversation.resolve(conversation.clean(question), chat(said))
                    self.assertFalse(full and prepared.topic(full, "fr"), full)

    def test_other_subjects_are_not_replaced(self):
        for history, question in (((START, "C'est quoi la metformine ?"), "Comment on le surveille ?"),
                                  ((START,), "Et tous les combien faut-il la contrôler ?"),
                                  ((START,), "Et la différence avec le type 2 ?"),
                                  ((START,), "Est-ce que le sport aide mon genou ?"),
                                  ((), "Et la différence avec le type 1 ?")):
            with self.subTest(question):
                full = conversation.resolve(conversation.clean(question), chat(*history))
                self.assertFalse(full and prepared.topic(full, "fr"), full)


class SameStepsOnGpu(unittest.TestCase):
    def test_compact(self):
        for gpu, forced, expected in ((0, False, True), (-1, False, False), (-1, True, True)):
            with patch.object(config, "LLM_NUM_GPU", gpu), patch.object(config, "COMPACT", forced):
                self.assertEqual(config.compact(), expected)


if __name__ == "__main__":
    unittest.main()
