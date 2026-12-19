import unittest
from unittest.mock import patch

from diaguide import evidence, rag, retrieval, store, config


class EvidenceTests(unittest.TestCase):
    def test_cross_language_search(self):
        kb=store.get_kb()
        self.assertEqual(set(kb.search_labels),set(kb.by_id))
        # Isolate the non-vector channels without calling Ollama or Neo4j.
        with patch.object(kb,"vector_search",return_value=[]), \
             patch.object(retrieval.graph,"graph_retrieve",return_value=([],[])):
            for question,expected in [
                ("A quoi sert le test HbA1c ?", "NIDDK_A1C_EN"),
                ("Comment le diabète affecte les pieds ?", "NIDDK_FEET"),
                ("Pourquoi le diabète abîme les reins ?", "NIDDK_KIDNEY_EN"),
                ("What is DKA?", "ADA_DKA"),
                ("What is diabetic eye disease?", "NIDDK_EYES")
            ]:
                with self.subTest(question=question):
                    result=retrieval.retrieve(question)
                    self.assertEqual(result["passages"][0]["metadata"]["doc_id"],expected)
                    self.assertEqual(rag.after_retrieve(dict(mode="hybrid_guard",retrieved=result)), "idk")

    def test_exact_heading(self):
        passages=[{"metadata":{"langue":"en"},"texte":
                   "What is example disease?\n\nExample disease is a fictional condition used in a test. Other details."}]
        p,s=evidence.definition("What is example disease?",passages)
        self.assertIn(s,p["texte"])
        for q in ("What is my example disease?", "What is disease?", "What is example disease? Am I sick?"):
            self.assertIsNone(evidence.definition(q,passages))
        self.assertIsNone(evidence.definition("What is example disease?",[]))

    def test_preserve_context(self):
        p={"texte":"Introduction. "*80+"\n\nWhat is low blood glucose?\n\nExample.\n\nExceptions:\n\n- First\n\n- Second"}
        original=p["texte"]
        short=evidence.focus([p],"hypoglycémie")[0]["texte"]
        self.assertIn("Exceptions:\n\n- First\n\n- Second",short)
        self.assertEqual(p["texte"],original)

    def test_safety_before_evidence(self):
        with patch.object(rag,"retrieve",side_effect=AssertionError), \
             patch.object(rag,"_graph_level",return_value=[]), \
             patch.object(rag,"_thresholds",return_value=None), \
             patch.object(rag,"llm_classify",return_value={"urgence":False,"categorie":"information"}):
            for q in ("Ai-je le diabète ?", "Quelle dose dois-je prendre ?"):
                self.assertEqual(rag.answer(q)["status"],"refused")
            self.assertEqual(rag.answer("Ma glycémie est à 38 mg/dL")["status"],"emergency")

    def test_generated_citations(self):
        import json
        valid={"source":2,"sentence":"A complete statement."}
        for item in [None, {"source":0,"sentence":"Text."},
                     {"source":3,"sentence":"Text."},
                     {"source":True,"sentence":"Text."},
                     {"source":1,"sentence":"Text [2]."},
                     {"source":1,"sentence":"Text. Invalid [2]."}]:
            with patch.object(rag.llm,"chat",return_value=json.dumps({"claims":[valid,item]})):
                self.assertEqual(rag.cited_answer([],None,2),"NO_ANSWER")
        with patch.object(rag.llm,"chat",return_value=json.dumps({"claims":[valid]})):
            self.assertEqual(rag.cited_answer([],None,2),"A complete statement [2].")

    def test_each_sentence_is_checked(self):
        raw='{"claims":[{"source":1,"sentence":"First sentence. Second sentence."}]}'
        with patch.object(rag.llm,"chat",return_value=raw):
            answer=rag.cited_answer([],None,1)
        self.assertEqual(rag.split_sentences(answer), ["First sentence [1].","Second sentence [1]."])
        with patch.object(rag.llm,"embed",return_value=([[1,0],[0,1],[1,0]],0)):
            state=dict(lang="en",mode="hybrid_guard",raw_answer=answer,retrieved={"passages":[{"texte":"Reference."}]})
            with patch.object(rag,"format_sources",return_value=[{"n":1}]):
                self.assertEqual(rag.n_verify(state)["status"],"idk")
