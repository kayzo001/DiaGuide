import json
import unittest
from unittest.mock import patch

from diaguide import config, evidence, llm, rag


QUESTION = "How can diabetes damage the kidneys and why might early kidney disease go unnoticed?"
FIRST = "A distinct phrase in the first paragraph"
SECOND = "A separate phrase in the other paragraph"


class ReasoningTests(unittest.TestCase):
    def setUp(self):
        self.docs = [{"texte": text + ". Full original.", "metadata": {
            "organisme": "Publisher", "annee": 2025, "titre": "Title"}}
                     for text in (FIRST, SECOND)]
        self.pairs = [(p, dict(p, texte=p["texte"].split(".")[0])) for p in self.docs]
        self.state = dict(lang="en", question=QUESTION, mode="hybrid_guard",
                          retrieved={"passages": self.docs, "facts": []})

    def test_threads(self):
        with patch.object(config, "CPU_THREADS", 6):
            self.assertEqual(llm._compute_options(0), {"num_gpu": 0, "num_thread": 6})
            self.assertEqual(llm._compute_options(1), {"num_gpu": 1})
            self.assertEqual(llm._compute_options(-1), {})
        with patch.object(config, "CPU_THREADS", 0):
            self.assertEqual(llm._compute_options(0), {"num_gpu": 0})

    def test_sensitive_questions_keep_standard_prompt(self):
        for suffix in (" during pregnancy", " with metformin", " except in children",
                       " if symptoms change", " after 2 years", " without dialysis"):
            with self.subTest(suffix=suffix), patch.object(evidence, "concepts") as concepts:
                self.assertIsNone(evidence.reasoning_pairs(self.docs, QUESTION + suffix, self.pairs))
                concepts.assert_not_called()

    @patch.object(config, "LLM_NUM_GPU", 0)
    def test_quote_selects_original_source(self):
        response = {"first": {"quote": SECOND, "sentence": "Second source."},
                    "second": {"quote": FIRST, "sentence": "First source."}}
        with patch.object(evidence, "reasoning_pairs", return_value=self.pairs), \
             patch.object(llm, "chat", return_value=json.dumps(response)) as chat:
            result = rag.n_generate(self.state)
            chat.assert_called_once()
            self.assertEqual(result["raw_answer"], "Second source [2].\nFirst source [1].")
            self.assertEqual(result["retrieved"]["passages"], self.docs)

    @patch.object(config, "LLM_NUM_GPU", 0)
    def test_bad_anchor_retries_standard_prompt(self):
        for quote in (None, "Too short", "An invented quotation unrelated to the sources", FIRST):
            bad = {"first": {"quote": quote, "sentence": "Unsupported."},
                   "second": {"quote": SECOND, "sentence": "Other."}}
            with patch.object(evidence, "reasoning_pairs", return_value=self.pairs * 2), \
                 patch.object(evidence, "prompt_passages", return_value=[(p, p) for p in self.docs]), \
                 patch.object(llm, "chat", side_effect=[json.dumps(bad), '{"claims":[]}']) as chat:
                self.assertEqual(rag.n_generate(self.state)["raw_answer"], "NO_ANSWER")
                self.assertEqual(chat.call_count, 2)
                self.assertIn("Full original", chat.call_args.args[0][1]["content"])

    @patch.object(config, "LLM_NUM_GPU", 0)
    def test_graph_facts_preserved(self):
        self.state["retrieved"]["facts"] = ["Validated relation"]
        with patch.object(evidence, "reasoning_pairs") as focus, \
             patch.object(llm, "chat", return_value='{"claims":[]}') as chat:
            rag.n_generate(self.state)
            focus.assert_not_called()
            self.assertIn("Validated relation", chat.call_args.args[0][1]["content"])

    def test_selection_preserves_qualifiers_and_requires_savings(self):
        text = "Diabetes can damage the kidneys. Early kidney disease may go unnoticed."
        docs = [{"texte": text + "\n\n" + "Unrelated content. " * 50},
                {"texte": text + "\n\nHowever, this explanation has exceptions."}]
        pairs = evidence.reasoning_pairs(docs, QUESTION, [(p, p) for p in docs])
        self.assertIsNotNone(pairs)
        excerpts = [excerpt["texte"] for _, excerpt in pairs]
        self.assertIn(text, excerpts)
        self.assertIn(docs[1]["texte"], excerpts)
        self.assertIsNone(evidence.reasoning_pairs(docs, QUESTION, pairs))

    def test_lost_possibility_uses_only_intact_same_language_sentence(self):
        quote = "An event can change the result."
        payload = {"first": {"quote": quote, "sentence": "An event changes the result."},
                   "second": {"quote": SECOND, "sentence": "Other."}}
        excerpts = [{"texte": quote}, {"texte": SECOND}]
        with patch.object(llm, "chat", return_value=json.dumps(payload)):
            answer = rag.cited_answer([], None, 2, excerpts=excerpts, language="en")
            self.assertTrue(answer.startswith(quote[:-1] + " [1]."))
            self.assertEqual(rag.cited_answer([], None, 2, excerpts=excerpts, language="fr"), "NO_ANSWER")
            excerpts[0]["texte"] = "Only in one group. " + quote
            self.assertEqual(rag.cited_answer([], None, 2, excerpts=excerpts, language="en"), "NO_ANSWER")
