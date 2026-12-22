import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from diaguide import api, page_preview as pages


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.source = dict(chunk_id="test", extrait="These are six words from the source.", pages=[1])
        self.answer = dict(status="answered", sources=[self.source])

    def test_protected_answers_do_not_offer_previews(self):
        for flags in (dict(status="emergency"), dict(alert="warning"),
                      dict(comparison="possible_conflict"), dict(status="refused")):
            result = pages.attach_previews({**self.answer, **flags})
            self.assertNotIn("preview_key", result["sources"][0])
        self.source["extrait"] = "Extrait clinique réservé à la revue médicale."
        self.assertNotIn("preview_key", pages.attach_previews(self.answer)["sources"][0])

    def test_preview_requires_unaltered_citation(self):
        with patch.object(pages.store, "get_kb") as kb, patch.object(pages, "available", return_value=True), \
                patch.object(pages, "original_root", return_value=pages.config.CHUNKS_PATH), \
                patch.object(pages.references, "locate", return_value={"pages": [1]}):
            kb.return_value.by_id = {"test": {"texte": self.source["extrait"]}}
            source = pages.attach_previews(self.answer)["sources"][0]
        self.assertNotIn("preview_key", self.source)
        payload = dict(chunk_id="test", excerpt=source["extrait"], page=1,
                       preview_key=source["preview_key"])
        client = TestClient(api.app)
        with patch.object(pages, "preview", return_value={"boxes": []}) as render:
            for change in (dict(chunk_id="other"), dict(excerpt="Some other excerpt"), dict(kind="local")):
                self.assertEqual(client.post("/source-page", json={**payload, **change}).status_code, 404)
            render.assert_not_called()
            response = client.post("/source-page", json=payload)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")

    def test_skip_short_and_ambiguous_highlights(self):
        quote = self.source["extrait"]
        words = [[token, i, 1, 2, 3] for i, token in enumerate(quote.split())]
        self.assertEqual(pages.highlights(words, "These are six"), [])
        self.assertEqual(pages.highlights(words * 2, quote), [])
        self.assertEqual(len(pages.highlights(words, quote)), len(words))

    def test_local_fallback_has_no_publisher_page_number(self):
        source = dict(self.source, pages=[])
        with patch.object(pages.store, "get_kb") as kb, patch.object(pages, "available", return_value=True), \
                patch.object(pages, "local_stem", return_value=pages.config.CHUNKS_PATH):
            kb.return_value.by_id = {"test": {"texte": source["extrait"]}}
            offered = pages.offer(source)
            self.assertTrue(offered["local_preview"])
            self.assertEqual(offered["pages"], [])
            self.assertEqual(offered["preview_key"], pages.signature("test", source["extrait"], "local"))
            self.assertIsNone(pages.preview("test", 2, source["extrait"], "local"))
            kb.return_value.by_id = {}
            self.assertNotIn("preview_key", pages.offer(source))
            self.assertIsNone(pages.preview("test", 1, source["extrait"], "local"))

    def test_separate_quotes_must_all_match(self):
        passage = {"texte": "First matching phrase. Other text. Another matching phrase."}
        self.assertTrue(pages.matches(passage, "First matching phrase.\n\nAnother matching phrase."))
        self.assertFalse(pages.matches(passage, "First matching phrase.\n\nNot in the source."))

    def test_local_files_need_render_verification(self):
        with TemporaryDirectory() as directory:
            stem = Path(directory) / "local" / "example"
            stem.parent.mkdir()
            for suffix in (".jpg", ".json"):
                stem.with_suffix(suffix).touch()
            self.assertFalse(pages.available(stem))
            stem.with_suffix(".verified").touch()
            self.assertTrue(pages.available(stem))

    def test_unindexed_page_rejected(self):
        with patch.object(pages.store, "get_kb") as kb, patch.object(pages.references, "locate", return_value={"pages":[1]}):
            kb.return_value.by_id = {"test": {"texte": self.source["extrait"]}}
            self.assertIsNone(pages.preview("test", 2, self.source["extrait"]))
            self.assertIsNone(pages.preview("unknown", 1, self.source["extrait"]))
