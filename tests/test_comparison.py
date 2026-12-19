import unittest
from unittest.mock import patch
from diaguide import comparison as c, rag, store


def doc(org,text,idx="1"):
    return dict(chunk_id=org+idx,texte=text,metadata=dict(
        doc_id=org+idx,organisme=org,titre="Example",annee="2025",url="https://example.org",section="Study"))


class SourceChecks(unittest.TestCase):
    def setUp(self):
        self.query="Compare les objectifs d'HbA1c de la HAS et de l’ADA"
        self.kb=store.get_kb().by_id

    def test_actual_sources(self):
        for q,expected in [(self.query,"context"),("A quelle fréquence contrôler l'HbA1c ?", "incomparable"),
                           ("Quelle durée d'activité physique recommandée par semaine ?", "context")]:
            with self.subTest(q=q):
                rows=c.compare(q,self.kb)
                self.assertEqual(c.assessment(rows),expected)
                self.assertEqual(len(rows),len({c.publisher(row.passage) for row in rows}))
                for row in rows:
                    self.assertIn(row.quote,row.passage["texte"])
        self.assertFalse(c.compare(self.query+" chez les enfants",self.kb))
        self.assertFalse(c.compare(self.query+" pendant la grossesse",self.kb))
        self.assertFalse(c.compare(self.query+" et NIDDK",self.kb))
        self.assertFalse(c.compare(self.query,{}))

    def test_intervals_and_units(self):
        def row(op,val,unit="%",scope="test"):
            return c.Finding("example",scope,op,val,unit,"",{})
        self.assertEqual(c.relation(row("<","4"),row("≥","4")),"possible_conflict")
        self.assertEqual(c.relation(row("≤","4"),row("≥","4")),"different")
        self.assertEqual(c.relation(row("<","4"),row("≤","4")),"different")
        self.assertEqual(c.relation(row("=","4"),row("=","4")),"aligned")
        self.assertEqual(c.relation(row("=","4"),row("=","7","other")),"incomparable")
        self.assertEqual(c.relation(row("=","4"),row("=","7",scope="other")),"context")

    def test_opposites(self):
        q="Should people with diabetes use example screening?"
        a=doc("A","People with diabetes should use example screening.")
        b=doc("B","People with diabetes should not use example screening.")
        self.assertEqual(c.assessment(c.opposing(q,[a,b])),"possible_conflict")
        for wrong in [doc("A",b["texte"],"2"),doc("B","Adults with diabetes should not use example screening."),
                      doc("B","People with diabetes should not use example screening if unwell.")]:
            self.assertFalse(c.opposing(q,[a,wrong]))
        self.assertFalse(c.opposing("Should I exercise?",[a,b]))
        with patch.object(store,"get_kb") as get:
            get.return_value.by_id={p["chunk_id"]:p for p in (a,b)}
            state=dict(question=q,lang="en",mode="hybrid_guard",retrieved=dict(passages=[a,b],facts=[]))
            state.update(rag.n_generate(state))
            self.assertEqual(state["retrieved"]["comparison"],"possible_conflict")
            self.assertEqual(len(rag.n_verify(state)["sources"]),2)
            get.return_value.by_id.pop(b["chunk_id"])
            self.assertEqual(rag.n_verify(state)["status"],"idk")

    def test_removed_and_modified(self):
        with patch.object(store,"get_kb") as get:
            get.return_value.by_id=dict(self.kb)
            state=dict(question=self.query,lang="fr",mode="hybrid_guard",retrieved=dict(passages=[],facts=[]))
            state.update(rag.n_generate(state))
            result=rag.n_verify(state)
            self.assertEqual(len(result["sources"]),2)
            self.assertEqual(rag.n_verify(dict(state,raw_answer=state["raw_answer"]+" extra"))["status"],"idk")
            get.return_value.by_id={k:p for k,p in self.kb.items() if c.publisher(p)!="HAS"}
            self.assertEqual(rag.n_verify(state)["status"],"idk")

    def test_no_single_source_comparison(self):
        q="Compare ADA and NIDDK diabetes guidance"
        state=dict(mode="hybrid_guard",lang="en",question=q,raw_answer="Example [1]. Another [2].",
                   retrieved=dict(passages=[doc("ADA","Example."),doc("ADA","Another.","2")]))
        self.assertEqual(rag.n_verify(state)["status"],"idk")

    def test_emergency_and_refusal_first(self):
        with patch.object(rag,"retrieve",side_effect=AssertionError), patch.object(rag,"_graph_level",return_value=[]), \
             patch.object(rag,"_thresholds",return_value=None), patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="information")):
            self.assertEqual(rag.answer(self.query+" glycémie 38 mg/dL")["status"],"emergency")
            self.assertEqual(rag.answer(self.query+" quelle dose dois-je prendre ?")["status"],"refused")


    def test_separate_fields(self):
        from diaguide import llm
        excerpts=[doc("A","Example."),doc("B","Different.")]
        with patch.object(llm,"chat",side_effect=['{"source_1":"One complete sentence."}','{"source_2":""}']):
            self.assertEqual(c.synthesize("compare","en",None,excerpts),"NO_ANSWER")
        with patch.object(llm,"chat",side_effect=['{"source_1":"One complete sentence."}','{"source_2":"Another complete sentence."}']):
            self.assertEqual(c.synthesize("compare","en",None,excerpts),"One complete sentence [1].\nAnother complete sentence [2].")
        self.assertEqual(c.subject("Compare les symptômes du diabète selon l'OMS et le NIDDK."),"les symptômes du diabète")

    def test_symptom_attribution(self):
        q="Compare les symptômes du diabète selon l'OMS et le NIDDK."
        rows=c.compare(q,self.kb)
        self.assertEqual(len(rows),2)
        result=c.render(rows,"fr")
        self.assertIn("vision floue",result)
        self.assertIn("forte soif",result.split("NIDDK")[0])
        self.assertNotIn("soif",result.split("NIDDK")[1])
        self.assertFalse(c.compare(q+" chez les enfants",self.kb))
