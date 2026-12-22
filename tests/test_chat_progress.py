import json
import unittest
from concurrent.futures import CancelledError
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from diaguide import api, conversation, dialogue, evidence, llm, progress, rag


def history(*questions):
    return [dict(role="user",content=q) for q in questions]


class ChatProgress(unittest.TestCase):
    def test_independent_only(self):
        self.assertEqual(len(dialogue.questions("1. Comment prévenir le diabète ?\n2. Quels sont les symptômes ?")),2)
        self.assertFalse(dialogue.questions("Quels sont les symptômes ? Et chez les enfants ?"))

    def test_corrections(self):
        h=history("symptomes du dt2")
        self.assertIn("type 1",conversation.resolve("pas le type 2, le type 1",h))
        self.assertIsNone(conversation.english("causes ?",h))
        h=history("What are the symptoms of type 2 diabetes?")
        h.append(dict(role="assistant",content="type 2"))
        self.assertEqual(conversation.english("I meant type 1",h),"What are the symptoms of type 1 diabetes?")
        self.assertEqual(conversation.english("And symptoms?",history("type 2 diabetes in children")),"")

    def test_long_memory_and_style(self):
        h=history("c koi le dt2",*(["merci"]*32))
        self.assertIn("type 2",conversation.resolve("et les symptômes ?",h))
        state=rag.n_input(dict(question="plus de détails ?",mode="hybrid_guard",history=h))
        self.assertEqual(state["style"],"detailed")

    def test_scope(self):
        self.assertEqual(evidence.mechanism("Pourquoi le diabète abîme les reins ?"),"kidney")
        self.assertIsNone(evidence.mechanism("Pourquoi le diabète abîme les reins chez les enfants ?"))
        self.assertEqual(evidence.organ_scope("les reins et la vision"),{"kidney","eye"})

    def test_reject_mixed_organ_claim(self):
        state=dict(mode="hybrid_guard",lang="fr",question="Comment le diabète affecte les reins ?",
                   raw_answer="Les reins et la vision [1].",retrieved={"passages":[{"texte":"Les reins."}]})
        with patch.object(rag,"verify_claims") as verify:
            self.assertEqual(rag.n_verify(state)["status"],"idk")
            verify.assert_not_called()

    def test_cancel_is_not_a_service_failure(self):
        with patch.object(rag,"answer",side_effect=CancelledError),patch.object(api.logging,"error") as log:
            with self.assertRaises(CancelledError):
                api.chat(api.ChatIn(question="DT2 ?"))
            log.assert_not_called()

    def test_events(self):
        def simulate(*args,**kw):
            self.assertEqual(kw["mode"],"hybrid_guard")
            self.assertTrue(kw["voice_warning"])
            self.assertEqual(kw["style"],"simple")
            progress.stage("verify")
            return {"answer":"checked"}
        client=TestClient(api.app)
        with patch.object(rag,"answer",simulate):
            response=client.post("/chat-stream",json=dict(question="DT2 ?",style="simple",voice_warning=True))
            self.assertEqual([json.loads(line) for line in response.iter_lines()],
                             [{"stage":"verify"},{"result":{"answer":"checked"}}])
            self.assertEqual(client.post("/chat-stream",json=dict(question="DT2 ?",style="unsafe")).status_code,422)

    def test_cancel_closes_model(self):
        response=MagicMock(status_code=200,ok=True)
        response.iter_lines.return_value=iter([b'{"message":{"content":"private"}}'])
        token=progress.listener.set(MagicMock(side_effect=[True,False]))
        try:
            with patch.object(llm.requests,"post",return_value=response):
                with self.assertRaises(CancelledError):
                    llm.chat([])
            response.__exit__.assert_called_once()
        finally:
            progress.listener.reset(token)

