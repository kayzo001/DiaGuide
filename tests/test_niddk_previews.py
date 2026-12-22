import json
import re
import unittest
from pathlib import Path

from scripts.preview_pages import reviewed_body


class ReviewedExcerpts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "data/v3/chunks.jsonl"
        with path.open(encoding="utf8") as rows:
            cls.chunks = [c for c in map(json.loads, rows)
                          if c["metadata"]["organisme"] == "NIDDK"
                          and re.search(r"[\ue000-\uf8ff]", c["texte"])]

    def test_exact_passages_only(self):
        self.assertEqual(len(self.chunks), 16)
        for c in self.chunks:
            with self.subTest(chunk=c["chunk_id"]):
                body = reviewed_body(c)
                self.assertIsNotNone(body)
                self.assertNotRegex(body, r"[\ue000-\uf8ff]|Previous:|Next:")
                self.assertIsNone(reviewed_body(dict(c, texte=c["texte"] + " revised")))
                self.assertIsNone(reviewed_body(dict(c, metadata=dict(c["metadata"], url=""))))
                self.assertIsNone(reviewed_body(dict(c, chunk_id="unknown")))

    def test_table_context(self):
        bodies = {c["metadata"]["doc_id"]: reviewed_body(c)
                  for c in self.chunks if "|" in c["texte"]}
        symptoms = bodies["NIDDK_HYPO_EN"]
        self.assertLess(symptoms.index("speak clearly"), symptoms.index("\nSevere\n"))
        self.assertIn("needs to be treated right away.", symptoms)
        table = bodies["NIDDK_TESTS_EN"]
        self.assertIn("Random Plasma Glucose Test‡", table)
        self.assertIn("* 2 hours after glucose intake", table)
        self.assertIn("‡ Used when there are symptoms", table)
        self.assertIn("confirmation with a second measurement", bodies["NIDDK_A1C_EN"])

