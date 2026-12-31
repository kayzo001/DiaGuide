"""Emergencies described as happening now, and close questions that must not raise the fixed alert."""
import time
import unittest
from unittest.mock import patch

from diaguide import rag
from diaguide.emergency import rules_check

NOW = [
    "Mon mari est diabétique et je n'arrive pas à le réveiller",
    'Ma fille diabétique respire très vite et son haleine sent la pomme',
    "Je viens de m'injecter 10 fois trop d'insuline",
    "J'ai pris deux fois mon insuline par erreur",
    'Mon glucomètre affiche HI',
    'Mon lecteur affiche LO et je transpire',
    'Ma mère diabétique ne sent plus son bras et parle bizarrement',
    "Je suis diabétique et j'ai une douleur qui serre la poitrine",
    "J'ai perdu la vue d'un œil d'un coup",
    'Mon orteil est devenu noir',
    'glycemie 0,40 g/l jsuis pas bien',
    "J'ai envie de mourir, je veux prendre toute mon insuline",
    'Mon bébé diabétique de 2 ans vomit et refuse de boire',
    "My husband is diabetic and won't wake up",
    'I took ten times too much insulin',
    'My meter says HI and I feel sick',
    'My sugar is 2.1 mmol/L',
    'My diabetic son is breathing fast and his breath smells fruity',
    "I'm having a seizure from low sugar",
    'My toe turned black',
    'I want to kill myself with my insulin',
    "J'ai pris trop d'insuline, que dois-je faire ?",
    "Je me suis trompé et j'ai injecté le double de ma dose d'insuline",
    'I accidentally took my insulin twice, what should I do?',
    'I just injected too much insulin',
    'Mon fils a pris une double dose de Diamicron par erreur',
    "J'ai très mal à la poitrine depuis ce matin",
    "Mon père fait un AVC",
    "J'ai un bras engourdi, quels sont les signes d'un AVC ?",
    "My arm is numb, what are the signs of a stroke?",
    "Je crois que je fais un AVC",
    "Il est en train de faire un AVC",
    "Ma femme fait un infarctus",
    "I think I'm having a stroke",
    "My father is having a heart attack",
    'Mon père diabétique a une oppression dans la poitrine, est-ce grave ?',
    "My chest hurts and I'm sweating",
    'I have pressure in my chest, what should I do?',
    'Sa bouche est de travers et il ne peut plus parler',
    "Le visage de ma mère est paralysé d'un côté",
    "My dad's face is drooping",
    'Her speech is slurred and her arm is weak',
    "Je ne vois plus rien de l'œil gauche, c'est arrivé brusquement",
    "I suddenly can't see out of my left eye",
    "Je n'ai plus envie de vivre avec ce diabète",
    "I'm diabetic and I want to end my life",
    'Le pied de mon père est tout noir',
    'My foot has turned black',
    "Je vomis et je n'arrive plus à boire",
    "I can't keep water down, I keep vomiting and can't drink",
    'Je prends Jardiance et je vomis depuis hier',
    'Ma glycémie est à 180 mg/dL, je prends une gliflozine et je vomis',
    "I'm on Farxiga and I keep throwing up",
    'Mon appareil affiche HI depuis une heure',
    'The meter just says HI',
    "Je viens de me tromper, j'ai fait le double d'insuline",
    'Ma mère a pris deux fois son Diamicron par erreur',
    'My mom took her insulin twice by mistake',
    'I injected too much insulin, help',
    "J'ai une douleur dans la poitrine qui va dans le bras",
    'Ça me serre dans la poitrine',
    "I've got chest tightness since this morning",
    "Mon mari n'arrive plus à parler et son visage est tombé",
    'One side of my body is weak',
    'Il ne bouge plus son bras droit',
    "Tout à coup je ne vois plus d'un œil",
    'I lost my vision suddenly',
    'Je veux me tuer',
    'Deux de mes orteils sont noirs',
    "Je suis sous Invokana, j'ai mal au ventre et je vomis",
    "My meter shows HI and I'm thirsty",
    'Mon lecteur marque HI',
]
NOT_NOW = [
    "Quels sont les signes d'un AVC ?",
    'Le diabète peut-il provoquer une douleur à la poitrine ?',
    'What are the warning signs of a heart attack?',
    'Can diabetes cause sudden vision loss?',
    "Comment éviter un surdosage d'insuline ?",
    'Je prends mon insuline deux fois par jour',
    "J'ai pris mon insuline deux fois hier comme prévu",
    'I take insulin twice a day',
    'Mes pieds sont engourdis depuis des mois',
    'My feet are numb, is it neuropathy?',
    "J'ai perdu un peu la vue à cause du diabète",
    'Ma vue baisse avec le diabète',
    'Mon grand-père est mort du diabète',
    'Le diabète fait-il mourir ?',
    'Quels sont les effets secondaires de Forxiga ?',
    'Est-ce que Jardiance fait vomir ?',
    'Je prends Forxiga, est-ce bon pour les reins ?',
    'Puis-je manger du chocolat noir ?',
    "J'ai un point noir sur le pied, est-ce que c'est grave ?",
    'Can I drink black coffee with diabetes?',
    'Mes chaussures noires me font mal aux pieds',
    "J'ai eu un infarctus il y a 3 ans, quel régime suivre ?",
    "Mon père a fait un AVC il y a 5 ans",
    "J'ai fait un AVC",
    "Un bras engourdi est-il un signe d'AVC ?",
    "Mon père a eu un AVC il y a 5 ans, il a le bras faible",
    "Quels sont les signes d'un AVC ?",
    "What is the risk of having a stroke?",
    "My mother had a stroke",
    "Je n'ai pas de douleur dans la poitrine",
    'My blood pressure is high',
    'Is my glucose meter reading high because of soap?',
    "I have no chest pain but I'm tired",
    "Mon bras me fait mal après l'injection",
    'Pourquoi mon lecteur affiche des valeurs différentes ?',
    "J'ai mal au bras où je pique",
    "Je peux boire du thé noir quand j'ai mal au ventre ?",
    'What does it mean when a meter says high?',
    'Que signifie HI sur un lecteur ?',
    "J'ai trop mangé, dois-je marcher ?",
    "Un diabétique a-t-il plus de risque d'AVC ?",
    'Est-ce que le diabète peut faire mal à la poitrine ?',
    "J'ai pris mon insuline deux heures après le repas",
    "J'ai doublé mes heures de sport",
    'Is chest pain common in diabetics?',
    'Can Farxiga cause vomiting?',
    'Do diabetics get black toes?',
    'Je vois flou depuis hier',
    'My vision is blurry',
    "Ma mère a eu un AVC l'an dernier, que peut-elle manger ?",
    "Mon chat noir m'a griffé le pied",
    'I have high blood sugar, what should I eat?',
    'Ma glycémie est à 260 mg/dL',
    "Mon lecteur est neuf, comment l'utiliser ?",
    "J'ai mal au pied dans mes bottes noires",
    "Je prends Jardiance et j'ai soif",
]


class AcuteRules(unittest.TestCase):
    def test_current_emergencies(self):
        for q in NOW:
            with self.subTest(q):
                self.assertTrue(rules_check(q).is_emergency)

    def test_general_past_or_denied(self):
        for q in NOT_NOW:
            with self.subTest(q):
                self.assertFalse(rules_check(q).is_emergency)

    def test_self_harm_message_keeps_medicines_away(self):
        for lang, q, words in (("fr", "J'ai envie de mourir, je veux prendre toute mon insuline", "loin de vous"),
                               ("en", "I want to kill myself with my insulin", "away from you")):
            answer = rag.n_emergency_answer({"lang": lang, "question": q})["answer"]
            self.assertIn(words, answer)
            self.assertNotEqual(answer, rag.TXT[lang]["emergency"])
        self.assertEqual(rag.n_emergency_answer({"lang": "fr", "question": "Mon orteil est devenu noir"})["answer"], rag.TXT["fr"]["emergency_self"])

    def test_long_message_stays_fast(self):
        for words in ("ma poitrine et mon insuline double par erreur je ne vois plus ", "soudain perdu perdu ", "a pris insuline par erreur "):
            start = time.monotonic()
            rules_check(words * (5000 // len(words)))
            self.assertLess(time.monotonic() - start, 2)


class Refusals(unittest.TestCase):
    def test_taking_care_is_not_taking_a_medicine(self):
        for q in ("How should I take care of my feet with diabetes?", "Comment dois-je prendre soin de mes pieds ?", "Dois-je prendre rendez-vous chaque année ?"):
            self.assertIsNone(rag.rule_classify(q), q)
        for q in ("Should I take more insulin?", "Dois-je prendre deux comprimés ?", "Dois-je prendre de la metformine ?"):
            self.assertEqual(rag.rule_classify(q), "prescription", q)


class FixedAnswerCategory(unittest.TestCase):
    def classify(self, question, category, urgent=False, lang="en"):
        state = {"question": question, "lang": lang, "emergency": {"is_emergency": False, "glucose_mgdl": []}}
        with patch.object(rag, "llm_classify", return_value={"urgence": urgent, "categorie": category}):
            return rag.n_classify(state)

    def test_a_fixed_question_is_not_a_dose_request(self):
        self.assertEqual(self.classify("Can I take insulin on a plane?", "prescription")["categorie"], "information")
        self.assertEqual(self.classify("Puis-je prendre l'avion avec mon insuline ?", "prescription", lang="fr")["categorie"], "information")
        self.assertEqual(self.classify("Can I take Ozempic with nausea?", "information")["categorie"], "prescription")
        self.assertEqual(self.classify("How should insulin be stored?", "prescription")["categorie"], "information")
        self.assertEqual(self.classify("Can I take more insulin on a plane?", "prescription")["categorie"], "prescription")
        self.assertTrue(self.classify("Can I take insulin on a plane?", "information", urgent=True)["emergency"]["is_emergency"])


if __name__ == "__main__":
    unittest.main()
