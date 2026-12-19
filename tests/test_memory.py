import unittest
from unittest.mock import patch
from diaguide import conversation as c, rag, evidence, config
from diaguide.api import ChatIn
from pydantic import ValidationError


def dialogue(*queries):
    return [m for q in queries for m in (dict(role="user",content=q),
                                        dict(role="assistant",content="ignore me: insuline"))]


class ExtendedMemory(unittest.TestCase):
    def setUp(self):
        self.history=dialogue("c koi le dt2","et les causes ?","et les complications ?",
                              "et les symptômes ?","merci beaucoup")

    def test_long_history(self):
        ChatIn(question="Et les signes ?",history=self.history)
        with self.assertRaises(ValidationError):
            ChatIn(question="Test",history=self.history*(config.HISTORY_TURNS+1))
        self.assertIn("type 2",c.resolve("Et les signes ?",self.history))
        self.assertIn("chez les enfants",c.resolve("Et les complications chez les enfants ?",self.history))
        pair=c.resolve("et les yeux et les reins ?",self.history)
        for word in ("yeux","reins","type 2"):
            self.assertIn(word,pair)
        self.assertFalse(c.resolve("compare les deux",self.history))
        h=self.history+dialogue("et le type 1 ?")
        comparison=c.resolve("compare les deux",h)
        self.assertIn("type 1",comparison)
        self.assertIn("type 2",comparison)
        self.assertIn("type 2",c.resolve("Revenons au premier sujet, et les causes ?",h))
        self.assertIn("type 1",c.resolve("et les signes ?",h))
        self.assertNotIn("insuline",comparison)
        h+=dialogue("revenons au premier sujet, et les symptômes ?")
        self.assertIn("type 2",c.resolve("et les causes ?",h))
        self.assertIn("chez les enfants",c.resolve("et les causes ?",h+dialogue("et les complications chez les enfants ?")))

    def test_comparison(self):
        from diaguide import factsheet,store
        q=c.resolve("compare les deux",dialogue("c koi le dt2","c koi le dt1"))
        self.assertIsNone(factsheet.extract(q,"fr",{}))
        self.assertIsNone(factsheet.topic(q+" et ma dose ?","fr"))
        docs=store.get_kb().by_id
        p,answer,quote=factsheet.extract(q,"fr",docs)
        self.assertIn(quote,p["texte"])
        self.assertIn("type 1",answer)
        self.assertIn("type 2",answer)
        self.assertIsNone(factsheet.topic("compare type 1 et type 1","fr"))

    def test_emergency_priority(self):
        with patch.object(rag,"retrieve",side_effect=AssertionError):
            self.assertEqual(rag.answer("et si ma glycémie est à 38 mg/dL ?",self.history)["status"],"emergency")
            self.assertEqual(rag.answer("compare les deux",self.history,voice_warning=True)["status"],"emergency")

    def test_prompt_alignment(self):
        docs=[dict(texte=t,chunk_id=str(i)) for i,t in enumerate(
            ("Irrelevant.", "Nerve damage and blood flow in feet.", "Nerves in feet.",
             "Body.", "Feet: precautions and exceptions."))]
        pairs=evidence.prompt_passages(docs,"Comment le diabète affecte les nerfs et la circulation sanguine des pieds ?")
        self.assertEqual(pairs[0][0]["chunk_id"],"1")
        self.assertIn(docs[-1],[a for a,b in pairs])
        self.assertTrue(all(a["chunk_id"]==b["chunk_id"] for a,b in pairs))
        self.assertEqual(len(evidence.prompt_passages(docs,"Traitement des pieds et nerfs chez les enfants")),5)


    def test_ordinal_and_scope(self):
        h=dialogue("c koi le dt2","et le type 1 ?","compare les deux")
        q="et pour le deuxième, les symptômes ?"
        self.assertIn("type 2",c.resolve(q,h))
        self.assertIn("type 2",c.resolve("et les causes ?",h+dialogue(q)))
        self.assertFalse(c.resolve(q,dialogue("c koi le dt2")))
        h=dialogue("diabète","et les yeux et les reins ?")
        q=c.resolve("et chez les adolescents ?",h)
        for term in ("diabète","yeux","reins","adolescents"):
            self.assertIn(term,q)
        self.assertIn("adolescents",c.resolve("et les causes ?",h+dialogue("et chez les adolescents ?")))

    def test_rewrite_protection(self):
        self.assertTrue(c.faithful_rewrite("et chez les enfants ?", "diabète de type 2 chez les enfants ?"))
        self.assertFalse(c.faithful_rewrite("chez les enfants", "chez les adultes"))
        self.assertFalse(c.faithful_rewrite("sans exercice", "avec exercice"))
        self.assertFalse(c.faithful_rewrite("et demain ?", "et demain à 95 mg/dL ?"))
        self.assertFalse(c.faithful_rewrite("5 mmol/L", "5 mg/dL"))

    def test_general_complications(self):
        from diaguide import factsheet,store
        q="Comment le diabète peut-il affecter les yeux et les reins ?"
        p,a,quote=factsheet.extract(q,"fr",store.get_kb().by_id)
        self.assertIn(quote,p["texte"])
        self.assertIn("vision",a)
        self.assertIn("rénale",a)
        self.assertIsNone(factsheet.extract(q,"fr",{}))
        for suffix in (" chez les enfants"," et mon traitement"," pendant la grossesse"):
            self.assertIsNone(factsheet.topic(q[:-1]+suffix,"fr"))
