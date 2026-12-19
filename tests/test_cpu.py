import unittest
from types import SimpleNamespace
from unittest.mock import patch

from diaguide import config, conversation, factsheet, llm, rag, store


PAIR = "Quels sont les symptômes et les facteurs de risque du diabète de type 2 ?"


class DirectEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {p["chunk_id"]: p for p in store.load_chunks()}

    def test_complete_answers(self):
        for question, lang in ((PAIR, "fr"),
                               ("What are the symptoms and risk factors for type 2 diabetes?", "en"),
                               ("Quelles sont les causes et les complications du diabète de type 2 ?", "fr")):
            passages, text, quotes = factsheet.assemble(question, lang, self.docs)
            self.assertEqual(sum(map(len, quotes)), 2)
            for index, (p, group) in enumerate(zip(passages, quotes), 1):
                self.assertIn(f"[{index}]", text)
                for quote in group:
                    self.assertIn(quote, p["texte"])
                remaining = self.docs.copy()
                del remaining[p["chunk_id"]]
                self.assertIsNone(factsheet.assemble(question, lang, remaining))

    def test_followup_preserves_both_topics(self):
        history = [dict(role="user", content=PAIR)]
        adult = conversation.resolve("Et chez les adultes ?", history)
        parts, note = factsheet.outline(adult, "fr")
        self.assertEqual(len(parts), 2)
        self.assertIn("adultes", note)
        child = conversation.resolve("Et chez les enfants ?", history)
        self.assertIn("facteurs de risque", child)
        self.assertIsNone(factsheet.outline(child, "fr"))
        pair = conversation.resolve("Et les symptômes et les facteurs de risque ?",
                                    [dict(role="user", content="C koi le dt2 ?")])
        self.assertEqual(factsheet.outline(pair, "fr"), factsheet.outline(PAIR, "fr"))

    def test_no_extra_conditions(self):
        for suffix in ("sauf pendant la grossesse", "chez les enfants", "chez les adultes de 75 ans",
                       "sous insuline", "avec une MRC", "et ma dose", "selon ADA et HAS", "à 38 mg/dL"):
            self.assertFalse(factsheet.supported(PAIR[:-1] + suffix, "fr"))
        self.assertFalse(factsheet.supported("symptômes du diabète de type 1 et causes du diabète de type 2", "fr"))

    def test_revalidate_against_live_documents(self):
        kb = SimpleNamespace(by_id=self.docs.copy())
        s = dict(question=PAIR, lang="fr", mode="hybrid_guard", retrieved=dict(passages=[], facts=[]))
        with patch.object(store, "get_kb", return_value=kb), patch.object(rag.llm, "chat", side_effect=AssertionError):
            s.update(rag.n_generate(s))
            self.assertEqual(len(rag.n_verify(s)["sources"]), 2)
            del kb.by_id[s["retrieved"]["passages"][1]["chunk_id"]]
            self.assertEqual(rag.n_verify(s)["status"], "idk")

    def test_safety_precedes_extraction(self):
        with patch.object(rag, "_graph_level", return_value=[]), patch.object(rag, "_thresholds", return_value=None), \
             patch.object(rag, "llm_classify") as classifier, patch.object(rag, "retrieve") as retrieval, \
             patch.object(factsheet, "assemble", side_effect=AssertionError):
            for category, status in (("unavailable", "idk"), ("diagnostic", "refused"),
                                     ("prescription", "refused"), ("hors_sujet", "refused")):
                classifier.return_value = dict(urgence=False, categorie=category)
                self.assertEqual(rag.answer(PAIR)["status"], status)
            classifier.return_value = dict(urgence=True, categorie="information")
            self.assertEqual(rag.answer(PAIR)["status"], "emergency")
            retrieval.assert_not_called()
            classifier.return_value = dict(urgence=False, categorie="information")
            retrieval.return_value = dict(best_similarity=0, passages=[], facts=[])
            self.assertEqual(rag.answer(PAIR)["status"], "idk")


class VerificationTests(unittest.TestCase):
    def test_only_exact_source_vectors_reused(self):
        doc = {"chunk_id": "a", "texte": "Evidence."}
        def embed(texts, model=None):
            return [[1., 0.] if text.startswith("Evidence") else [0., 1.] for text in texts], 0
        with patch.object(config, "LLM_NUM_GPU", 0), patch.object(llm, "_sources", llm.OrderedDict()), \
             patch.object(llm, "_embedding_revision", return_value="revision") as revision, \
             patch.object(llm, "embed", side_effect=embed) as batch:
            for _ in range(2):
                self.assertFalse(rag.verify_claims("Unsupported [1].", [doc])[0])
            self.assertEqual([len(c.args[0]) for c in batch.call_args_list], [2, 1])
            self.assertEqual(batch.call_args.args[0], ["Unsupported ."])
            doc["texte"] += " New text."
            llm.verification_vectors(["Claim"], [doc])
            self.assertEqual(len(batch.call_args.args[0]), 2)
            revision.return_value = "updated"
            llm.verification_vectors(["Claim"], [doc])
            self.assertEqual(len(batch.call_args.args[0]), 2)
            revision.side_effect = ["updated", "different"]
            with self.assertRaises(ValueError):
                llm.verification_vectors(["Claim"], [doc])
