"""The emergency messages speak to the person in danger, or to the one helping them."""
import time
import unittest

from diaguide import emergency, rag, voice

SELF = [
    'Ma glycémie est à 45 et je tremble',
    'Glycémie 38 mg/dL',
    'Je me sens très mal, je suis à 0,45 g/L',
    "j'ai du mal à respirer et mon haleine sent la pomme",
    'Je transpire et je suis confus, 48 mg/dL',
    "Je crois que je vais m'évanouir, je suis à 50",
    "J'ai trop de sucre, 4,5 g/L, et je vomis",
    "My blood sugar is 42 and I'm shaking",
    "I feel like I'm going to pass out, sugar 45",
    'I think I took too much insulin',
    'Il faut que je fasse quoi, je suis à 40 mg/dL',
    'Mon lecteur indique 35, il y a un problème ?',
    "Je suis seul et j'ai très mal à la poitrine",
    '45 mg/dL que faire ?',
    "I'm alone and my chest hurts",
    "Je n'arrive pas à parler correctement et mon bras est faible",
    "J'ai fait une erreur, j'ai injecté trop d'insuline",
    "Je viens de m'injecter 10 fois trop d'insuline",
    "J'ai envie de mourir, je veux prendre toute mon insuline",
]
OTHER = [
    'Ma femme est inconsciente',
    'Mon enfant est à 40 mg/dL et il tremble',
    'Il ne se réveille pas',
    'Elle vomit et respire vite',
    "J'ai donné trop d'insuline à ma fille",
    "J'ai trouvé mon père par terre, il ne répond pas",
    'Une personne diabétique est inconsciente, que faire ?',
    "Mon ami fait une crise d'hypoglycémie",
    "Quelqu'un convulse à côté de moi",
    "Je n'arrive pas à le réveiller",
    'Ma grand-mère a 45 mg/dL et elle est confuse',
    'Mon voisin diabétique est tombé',
    "My daughter's sugar is 40 and she is shaking",
    "I can't wake my wife",
    'I gave my son too much insulin',
    'He is unconscious',
    'A diabetic man is unconscious, what should I do?',
    'My friend is having a seizure',
    'Mon élève diabétique ne répond plus',
    'My grandmother is confused and sweating',
    'inconscient que faire',
    'Mon fils veut se tuer avec son insuline',
    'My diabetic son is breathing fast and his breath smells fruity',
    'Her speech is slurred and her arm is weak',
]
BOTH = [
    'Ma femme dit que je suis confus, je suis à 45',
    "Mon mari est absent et j'ai mal à la poitrine",
    'Je suis avec ma fille et je me sens partir',
    'My wife says I look pale, my sugar is 40',
    "J'ai mal à la poitrine et mon fils est avec moi",
    "I'm with my husband and my chest hurts",
]


def reply(question, lang="fr"):
    return emergency.alert(question, lang) + rag.n_emergency_answer({"lang": lang, "question": question})["answer"]


class Addressee(unittest.TestCase):
    def test_who(self):
        for expected, questions in (("self", SELF), ("other", OTHER)):
            for q in questions:
                with self.subTest(q):
                    self.assertEqual(emergency.who(q), expected)

    def test_doubt_keeps_the_advice_for_a_helper(self):
        for q in BOTH:
            with self.subTest(q):
                self.assertNotEqual(emergency.who(q), "other")
        self.assertIn(rag.TXT["fr"]["for_other"], reply("Ma femme dit que je suis confus, je suis à 45"))
        self.assertEqual(emergency.who("السكر عندي 45"), "unknown")

    def test_direct_message_has_no_third_person(self):
        for lang, q, words in (("fr", "Je suis à 45 mg/dL et je tremble", ("la personne", "inconsciente", "ses médicaments", "donnez-lui")),
                               ("en", "My sugar is 45 and I'm shaking", ("the person", "unconscious", "their"))):
            text = reply(q, lang)
            self.assertIn("141", text)
            for word in words:
                self.assertNotIn(word, text)

    def test_self_harm(self):
        self.assertIn("loin d’elle", reply("Mon fils veut se tuer avec son insuline"))
        self.assertIn("loin de vous", reply("Je veux me tuer"))
        self.assertIn("loin de vous", reply("Je veux me tuer, je suis à 45 mg/dL"))
        self.assertIn("away from them", reply("My daughter wants to kill herself", "en"))
        for q in ("Mon fils veut se tuer avec son insuline", "Ma sœur veut mourir", "My daughter wants to kill herself"):
            self.assertEqual(emergency.rules_check(q).kind, "self-harm", q)

    def test_sugar_only_for_a_low_reading(self):
        for q in ("Ma glycémie est à 45 et je tremble", "Je suis à 60 mg/dL et je tremble", "Mon lecteur affiche LO"):
            self.assertIn(rag.TXT["fr"]["sugar_self"], reply(q), q)
        self.assertIn(rag.TXT["fr"]["sugar_other"], reply("Mon enfant est à 40 mg/dL et il tremble"))
        for q in ("Ma glycémie est à 28 mmol/L", "Mon lecteur affiche HI", "Je veux me tuer, je suis à 45 mg/dL", "Mon mari est inconscient"):
            self.assertNotIn("morceaux de sucre", reply(q), q)

    def test_very_high_reading_alone(self):
        for q in ("Ma glycémie est à 600 mg/dL", "J'ai 6,2 g/L de sucre", "My sugar is 34 mmol/L", "J'ai du mal à respirer et 300 mg/dL", "My sugar is 320 mg/dL and I have trouble breathing"):
            self.assertTrue(emergency.rules_check(q).is_emergency, q)
        for q in ("Ma glycémie est à 590 mg/dL", "J'ai du mal à respirer", "Que signifie une glycémie de 300 mg/dL ?", "Ma glycémie est à 180 mg/dL"):
            self.assertFalse(emergency.rules_check(q).is_emergency, q)

    def test_voice_alert(self):
        result = voice.screen({"text": "Ma glycémie est à 45 et je tremble", "lang": "fr", "low_confidence": []}, lambda text: False)
        self.assertEqual(result["alert"], emergency.ALERT["self"]["fr"])

    def test_long_message_stays_fast(self):
        start = time.perf_counter()
        for text in ("je " * 1700, "mon mari il " * 420, "i can't " * 600, "mon x " * 800):
            emergency.who(text)
        self.assertLess(time.perf_counter() - start, 2)


if __name__ == "__main__":
    unittest.main()
