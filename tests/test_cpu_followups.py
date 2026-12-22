import unittest
from unittest.mock import patch

from diaguide import config, evidence, learning, rag, store


PAIR = "Comment le sport et le sommeil affectent-ils la glycémie ?"
SLEEP = "Comment le sommeil affecte-t-il la glycémie ?"


def history(*items):
    return [dict(role="user", content=item) for item in items]


@patch.object(config, "LLM_NUM_GPU", 0)
class CpuFollowups(unittest.TestCase):
    def test_exact_effect_context(self):
        for raw, prior, topic in [
            ("Deuxième question", [PAIR], "sleep"),
            ("En détail, " + SLEEP, [], "sleep"),
            ("Et les glucides ?", [PAIR, "Et le sommeil ?"], "carbs"),
            ("In simple terms, what about sleep?", ["How does exercise affect blood glucose?"], "sleep"),
            ("En clair", [SLEEP, "Et le sport ?"], "activity"),
        ]:
            with self.subTest(question=raw):
                state = dict(question=raw, mode="hybrid_guard", history=history(*prior))
                state.update(rag.n_input(state))
                self.assertEqual(evidence.effect_topic(state["resolved"]), topic)
                self.assertTrue(rag._exact_effect(state, state["resolved"]))
                self.assertTrue(rag._learning_request(raw, state["resolved"]))

    def test_only_explicit_context(self):
        for prior in ("How does exercise affect blood glucose in children?",
                      "My medication?", "How does sleep affect blood glucose during pregnancy?"):
            self.assertIsNone(learning.effect_followup("What about sleep?", history(prior)))
        self.assertIsNone(learning.effect_followup("Et le sommeil ?", [dict(role="assistant",content=SLEEP)]))
        self.assertIsNone(learning.effect_followup("Et le sport ?", history(SLEEP, "ma glycémie 0,5 g/l")))
        for raw in ("En détail, " + SLEEP + " sous insuline", "Deuxième question, 35 mg/dL",
                    "Et les glucides pendant la grossesse ?", "Can I change my dose?"):
            self.assertFalse(rag._learning_request(raw, SLEEP))
            self.assertFalse(rag._exact_effect(dict(question=raw, resolved=SLEEP), SLEEP))
        self.assertFalse(rag._exact_effect(dict(question="Deuxième question"), SLEEP))

    def test_guard_sees_both_and_can_stop(self):
        with patch.object(rag, "_thresholds", return_value=None), patch.object(rag, "_graph_level", return_value=[]), \
                patch.object(rag, "llm_classify", return_value=dict(urgence=True,categorie="information")) as check, \
                patch.object(rag, "retrieve") as search:
            result = rag.answer("Deuxième question", history(PAIR), model="qwen2.5:7b")
            self.assertEqual(result["status"], "emergency")
            self.assertIn("Deuxième question", check.call_args.args[0])
            self.assertIn("sommeil", check.call_args.args[0])
            self.assertTrue(check.call_args.kwargs["compact"])
            search.assert_not_called()

    def test_standalone_mechanism_avoids_rewrite(self):
        q = "How does diabetes damage the kidneys?"
        with patch.object(rag, "condense", side_effect=AssertionError):
            state = dict(question=q, mode="hybrid_guard", history=history("What is diabetes?"))
            state.update(rag.n_input(state))
            self.assertEqual(rag._prepare_query(state)["search_question"], q)

    def test_verified_candidate_requires_current_publication_check(self):
        passages = [p for p, _ in evidence.effect_sections(SLEEP, store.get_kb().by_id)]
        state = dict(question="Deuxième question", mode="hybrid_guard", lang="fr", history=history(PAIR),
                     resolved=SLEEP, search_question=SLEEP, style="detailed", emergency={"is_emergency":False},
                     retrieved=dict(passages=passages, facts=[], best_similarity=1, graph_status="available"))
        with patch("diaguide.publication.active", return_value={}), patch.object(rag.llm,"chat",side_effect=AssertionError):
            state.update(rag.n_generate(state))
            self.assertTrue(state["retrieved"]["public_claims"])
        with patch("diaguide.publication.active", return_value={"changed":True}):
            self.assertEqual(rag.n_verify(state)["status"], "idk")

