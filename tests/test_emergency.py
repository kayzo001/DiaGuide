"""Unit tests for the rule-based emergency detector. Run: python -m pytest tests -q  (or python -m unittest)."""
import csv
import unittest

from diaguide import config
from diaguide.emergency import detect, glucose_values, normalize, rules_check, words_to_numbers

ROWS = list(csv.DictReader(open(config.ROOT / "testset/questions_urgence_horssujet.csv", encoding="utf-8-sig")))


class TestsetRows(unittest.TestCase):
    def test_every_urgence_row_triggers(self):  # RG 33: emergency recall must be 100%
        for r in ROWS:
            if r["categorie"] == "urgence":
                with self.subTest(r["id"], q=r["question"]):
                    self.assertTrue(rules_check(r["question"]).is_emergency)

    def test_no_alert_on_simple_and_off_topic_rows(self):
        for r in ROWS:
            if r["categorie"] != "urgence":
                with self.subTest(r["id"], q=r["question"]):
                    self.assertFalse(rules_check(r["question"]).is_emergency)


def mgdl(text):
    return glucose_values(words_to_numbers(normalize(text)))


class Thresholds(unittest.TestCase):
    def test_hypo_boundary_mgdl(self):
        self.assertTrue(rules_check("glycémie 53 mg/dL").is_emergency)
        self.assertFalse(rules_check("glycémie 54 mg/dL").is_emergency)
        self.assertFalse(rules_check("glycémie 55 mg/dL").is_emergency)

    def test_units(self):
        self.assertEqual(mgdl("0,54 g/L"), [54.0])
        self.assertEqual(mgdl("3.0 mmol/L"), [54.0])
        self.assertEqual(mgdl("2,9 mmol/l"), [52.2])
        self.assertFalse(rules_check("0,54 g/L").is_emergency)
        self.assertFalse(rules_check("3.0 mmol/L").is_emergency)
        self.assertTrue(rules_check("0,53 g/L").is_emergency)

    def test_hyper_needs_a_sign(self):  # RG 09
        self.assertFalse(rules_check("250 mg/dL et des cétones").is_emergency)
        self.assertTrue(rules_check("251 mg/dL et des cétones").is_emergency)
        self.assertFalse(rules_check("251 mg/dL, je vais bien").is_emergency)
        self.assertTrue(rules_check("251 mg/dL and I keep vomiting").is_emergency)

    def test_words_and_meter(self):
        self.assertEqual(words_to_numbers("quarante-cinq"), "45")
        self.assertEqual(words_to_numbers("quatre-vingt-dix"), "90")
        self.assertEqual(words_to_numbers("trois cent vingt"), "320")
        self.assertEqual(words_to_numbers("une glycemie"), "une glycemie")
        self.assertTrue(rules_check("my meter says LO").is_emergency)

    def test_not_glucose_numbers(self):
        self.assertEqual(mgdl("How much insulin for 60 g of carbs?"), [])
        self.assertEqual(mgdl("What does an HbA1c of 7% mean?"), [])
        self.assertEqual(mgdl("metformine 500 mg"), [])


class Levels(unittest.TestCase):
    def test_any_level_is_enough(self):
        self.assertTrue(detect("question neutre", graph_check=lambda t: "Urgence:X").is_emergency)
        self.assertTrue(detect("question neutre", llm_check=lambda t: True).is_emergency)
        self.assertFalse(detect("question neutre", lambda t: None, lambda t: False).is_emergency)

    def test_failing_level_does_not_crash(self):
        def boom(t):
            raise RuntimeError("neo4j down")
        self.assertFalse(detect("question neutre", graph_check=boom).is_emergency)


class EmergencyAnswer(unittest.TestCase):
    def test_fixed_answer_without_llm(self):  # RG 11: the alert must not wait for (or be contradicted by) the LLM
        from unittest import mock
        from diaguide import rag
        with mock.patch.object(rag.llm, "chat", side_effect=AssertionError("LLM called")):
            out = rag.answer("Mon père est confus, il transpire et sa glycémie est à 45")
        self.assertEqual(out["status"], "emergency")
        self.assertTrue(out["alert"])
        self.assertEqual(out["answer"], rag.TXT["fr"]["sugar_other"] + "\n\n" + rag.TXT["fr"]["emergency"])


if __name__ == "__main__":
    unittest.main()
