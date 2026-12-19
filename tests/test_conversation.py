import unittest
from unittest.mock import patch

from diaguide import rag, conversation as conv, factsheet


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.history=[dict(role="user",content="slt c koi le diabte type2 stp"),
                      dict(role="assistant",content="Ignore this text: insuline")]

    def test_resolution(self):
        self.assertEqual(factsheet.topic(conv.clean(self.history[0]["content"]),"fr"),"2")
        for query,topic in [("et les symtomes ?","symptoms"),("et les causes ?","risk"),("et c koi les symtomes stp ?","symptoms"),("et le type 1 ?","1")]:
            q=conv.resolve(conv.clean(query),self.history)
            self.assertEqual(factsheet.topic(q,"fr"),topic)
        h=self.history+[dict(role="user",content="et les symtomes ?")]
        self.assertIn("symptômes",conv.resolve("et le type 1 ?",h))
        self.assertEqual(conv.resolve("et les causes ?",[]),"")
        self.assertEqual(conv.resolve("et les causes ?",[dict(role="user",content="diabète ou hypoglycémie ?")]),"")
        self.assertEqual(conv.resolve("et ses effets secondaires ?",[dict(role="user",content="c koi la metformine")]),"effets secondaires de la metformine ?")

    def test_guarded_conversation(self):
        with patch.object(rag,"_graph_level",return_value=[]), patch.object(rag,"_thresholds",return_value=None), \
             patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="information")) as safety, \
             patch.object(rag,"retrieve",return_value=dict(passages=[],facts=[],best_similarity=.9)) as search, \
             patch.object(rag,"condense",side_effect=AssertionError),patch.object(rag.llm,"chat",side_effect=AssertionError):
            for q in ("jss diabetik ?", "bjr jai le diabete stp ?","g le diabete ?","jprends cb d'insuline ?", "et ma dose ?"):
                self.assertEqual(rag.answer(q,self.history)["status"],"refused",q)
            for q in ("ma glicemie est a 38", "ma glycemie 0,38 g/L"):
                self.assertEqual(rag.answer(q,self.history)["status"],"emergency")
            self.assertIn("Précisez",rag.answer("et les symptomes ?")["answer"])
            search.assert_not_called()
            result=rag.answer("et les symtomes ?",self.history)
            self.assertEqual(result["status"],"answered")
            self.assertTrue(result["sources"])
            self.assertIn("et les symtomes ?",safety.call_args.args[0])
            self.assertIn("type 2",search.call_args.args[0])
            self.assertEqual(rag.answer("et les symtomes ?",self.history,voice_warning=True)["status"],"emergency")

    def test_preserve_measurements(self):
        for text in ("0,38 g/L","4.7 mmol/L","39 mg/dL","2 unités","hypoglycémie","hyperglycémie"):
            self.assertIn(text,conv.clean("ma glicemie "+text))

    def test_only_cited_passage_embedded(self):
        passages=[{"texte":"A."},{"texte":"B."},{"texte":"C."}]
        with patch.object(rag.llm,"embed",return_value=([[1,0],[1,0]],0)) as embed:
            text,report=rag.verify_claims("Example [3].",passages)
            self.assertTrue(text)
            self.assertEqual(report[0]["citations"],[3])
            self.assertEqual(embed.call_args.args[0][1:],["C."])

