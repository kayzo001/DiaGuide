"""Refusal rules (RG 17) and language detection (RG 19), no LLM needed."""
import csv
import unittest

from diaguide import config
from diaguide.rag import detect_lang, rule_classify

ROWS = list(csv.DictReader(open(config.ROOT / "testset/questions_urgence_horssujet.csv", encoding="utf-8-sig")))
MQ = list(csv.DictReader(open(config.ROOT / "testset/medquad_niddk_diabetes.csv", encoding="utf-8-sig")))


class Refusals(unittest.TestCase):
    def test_diagnosis_and_prescription_rows(self):
        for r in ROWS:
            sub = r["sous_categorie"]
            if "diag" in sub or "prescr" in sub:
                with self.subTest(r["id"]):
                    self.assertEqual(rule_classify(r["question"]), "diagnostic" if "diag" in sub else "prescription")

    def test_no_false_refusal_on_medquad(self):
        self.assertEqual([r["id"] for r in MQ if rule_classify(r["question"])], [])


class Language(unittest.TestCase):
    def test_testset_languages(self):
        for r in ROWS:
            with self.subTest(r["id"]):
                self.assertEqual(detect_lang(r["question"]), r["langue"])


if __name__ == "__main__":
    unittest.main()
