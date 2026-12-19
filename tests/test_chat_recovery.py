import unittest
from unittest.mock import patch
from diaguide import rag, retrieval, config


class ChatRecovery(unittest.TestCase):
    def test_short_questions(self):
        self.assertEqual(rag.search_text("symptome du diabete 2\\"), "symptômes du diabète de type 2")
        self.assertEqual(rag.search_text("diabète type 1"), "diabète de type 1")
        self.assertEqual(rag.search_text("blood glucose 21"), "blood glucose 21")

    def test_offline_message(self):
        out=rag.n_idk({"lang":"fr","categorie":"unavailable"})
        self.assertIn("indisponible",out["answer"])
        self.assertFalse(out["sources"])
        self.assertNotEqual(out["answer"],rag.TXT["fr"]["idk"])

    def test_preserve_keyword_hit(self):
        with patch.object(retrieval,"get_kb") as fake, patch.object(retrieval.graph,"graph_retrieve",return_value=([],[])), patch.object(config,"MAX_PASSAGES",3):
            kb=fake.return_value
            kb.vector_search.return_value=[("a",.7),("b",.6),("c",.5),("d",.4)]
            kb.bm25_search.return_value=[("e",8),("b",7),("c",6),("d",5)]
            kb.by_id={i:dict(chunk_id=i,metadata=dict(doc_id=i)) for i in "abcde"}
            hits=retrieval.retrieve("diabète")
            self.assertTrue({"a","e"} <= {p["chunk_id"] for p in hits["passages"]})

    def test_active_sources(self):
        from diaguide import factsheet, store
        kb={x['chunk_id']:x for x in store.load_chunks()}
        for q in ["symptome du diabete 2"+chr(92),"symptomes du diabete","C'est quoi le diabete de type 2 ?","What are the symptoms of type 2 diabetes?","What is diabetes?"]:
            with self.subTest(q=q), patch.object(store,'get_kb') as get:
                get.return_value.by_id=kb
                lang=rag.detect_lang(q)
                self.assertIsNone(factsheet.extract(q,lang,{}))
                p,answer,quote=factsheet.extract(q,lang,kb)
                self.assertIn(quote,p["texte"])
                self.assertIn("[1]",answer)
                s=dict(question=q,lang=lang,mode='hybrid_guard',retrieved=dict(passages=[],facts=[]))
                s.update(rag.n_generate(s))
                self.assertEqual(rag.n_verify(s)['status'],'answered')
                s["raw_answer"]+=" incorrect"
                self.assertNotEqual(rag.n_verify(s)['status'],'answered')
        for q in ["ai-je le diabete de type 2 ?", "symptomes du diabete 2 je perds connaissance"]:
            self.assertIsNone(factsheet.topic(q,"fr"))
