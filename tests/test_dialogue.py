import unittest
from unittest.mock import patch
from diaguide import conversation as c, dialogue, evidence, rag


def history(*turns):
    return [dict(role="user",content=t) for t in turns]


class Dialogue(unittest.TestCase):
    def test_correction_and_topic_switch(self):
        h=history("symptomes du dt2")
        fix="non, je voulais dire le type 1, pas le type 2"
        self.assertEqual(c.resolve(fix,h),"symptômes du diabète de type 1 ?")
        h.extend(history(fix))
        self.assertIn("type 1",c.resolve("et les causes ?",h))
        h.extend(history("c koi la metformine"))
        self.assertIn("metformine",c.resolve("et les effets secondaires ?",h))
        self.assertNotIn("type 1",c.resolve("et les effets secondaires ?",h))
        self.assertEqual(c.resolve("correction : le type 2",history("symptomes du dt1 chez les enfants")),
                         "symptômes du diabète de type 2 chez les enfants ?")

    def test_ambiguous_and_plain(self):
        h=history("metformine ou insuline ?")
        self.assertEqual(c.resolve("c'est dangereux ?",h),"")
        prompt=c.clarification("les effets ?",h,"fr")
        for name in ("insuline","metformine"):
            self.assertIn(name,prompt)
        self.assertEqual(c.resolve("en clair ?",h),"")
        self.assertIn("hba1c",c.resolve("en clair ?",history("HbA1c ?")).lower())

    def test_informal_and_split(self):
        self.assertEqual(c.clean("bsr kels st les symptms du dt 2 stp"),"symptômes du diabète de type 2")
        self.assertEqual(dialogue.questions("c kwa le dt2 ? et les symptomes ?"),["c kwa le dt2","les symptomes"])
        self.assertEqual(len(dialogue.questions("What is diabetes and how is it diagnosed?")),2)
        for q in ("chez les enfants, quels signes ? et les causes ?", "symptômes et causes du DT2",
                  "What is diabetes? What if I am pregnant?", "compare les types 1 et 2"):
            self.assertFalse(dialogue.questions(q))
        self.assertIn("1,5 g/l",c.clean("ma glycémie 1,5 g/l"))

    def test_real_fact_checks_and_safety_routing(self):
        with patch.object(rag,"_graph_level",return_value=[]), patch.object(rag,"_thresholds",return_value=None), \
             patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="information")), \
             patch.object(rag,"retrieve",return_value=dict(best_similarity=.99,passages=[],facts=[])) as search:
            out=rag.answer("slt c kwa le dt2 ? et les symptomes ?")
            self.assertEqual(out["status"],"answered")
            self.assertEqual([s["n"] for s in out["sources"]],[1,2])
            self.assertIn("[2]",out["answer"])
            self.assertEqual(out["claims"][-1]["citations"],[2])
            self.assertEqual(search.call_count,2)
            search.reset_mock()
            self.assertEqual(rag.answer("c koi le dt2 ? Ma glycémie est de 35 mg/dl")["status"],"emergency")
            self.assertEqual(rag.answer("c koi le dt2 ? Quelle dose de metformine ?")["status"],"refused")
            self.assertEqual(rag.answer("les effets secondaires ?")["categorie"],"clarify")
            search.assert_not_called()

    def test_partial_and_child_guard(self):
        with patch.object(rag,"_graph_level",return_value=[]), patch.object(rag,"_thresholds",return_value=None), \
             patch.object(rag,"llm_classify",return_value=dict(urgence=False,categorie="information")) as classify, \
             patch.object(rag,"retrieve",side_effect=[dict(best_similarity=.98,passages=[],facts=[]),
                                                      dict(best_similarity=.01,passages=[],facts=[])]):
            q="What is diabetes? What are the symptoms of type 2 diabetes?"
            out=rag.answer(q)
            self.assertEqual(out["status"],"answered")
            self.assertIn("Question 2",out["answer"])
            self.assertEqual(len(out["sources"]),1)
            classify.side_effect=[dict(urgence=False,categorie="information"),dict(urgence=True,categorie="information")]
            out=rag.answer(q)
            self.assertEqual(out["status"],"emergency")
            self.assertTrue(out["alert"])
            self.assertFalse(out["sources"])

    def test_diverse_relevant_documents(self):
        rows=[dict(texte="Diabetes can affect the eyes and kidneys.",metadata=dict(doc_id=d))
              for d in ("one","one","two")]
        with patch.object(evidence,"concepts",return_value=[("eyes",),("kidneys",)]):
            pairs=evidence.prompt_passages(rows,"eyes and kidneys")
        self.assertEqual([p["metadata"]["doc_id"] for p,_ in pairs],["one","two"])

    def test_respond_to_clarification(self):
        h=history("metformine ou insuline ?","et les effets secondaires ?")
        resumed=c.resolve("la metformine",h)
        self.assertIn("effets secondaires",resumed.lower())
        self.assertIn("metformine",resumed)
        self.assertNotIn("insuline",resumed)
        self.assertIn("symptômes",c.resolve("en clair",history("symptômes du dt2")))

    def test_exact_educational_scope(self):
        from diaguide.store import get_kb
        corpus=get_kb().by_id
        for q in ("symptômes du diabète de type 1","c'est quoi l'HbA1c en mots simples ?"):
            p,excerpt=evidence.educational_excerpt(q,corpus)
            self.assertIn(excerpt["texte"],p["texte"])
            self.assertNotIn("Symptoms of DKA",excerpt["texte"])
            self.assertIsNone(evidence.educational_excerpt(q+" chez les enfants",corpus))
            self.assertIsNone(evidence.educational_excerpt(q,{}))

    def test_no_repetition_or_lost_followup(self):
        h=history("c koi le dt2","en clair ?")
        self.assertIn("type 2",c.resolve("et les signes ?",h))
        part=dict(answer="Example [1].",status="answered",retrieved=dict(passages=[dict(texte="Example.")]),
                  sources=[dict(n=1)],claims=[dict(phrase="Example [1].",citations=[1])])
        mixed=dialogue.merge([part,part,dict(status="idk",categorie="clarify",answer="Which medicine?")],"en")
        self.assertEqual(mixed["answer"].count("Example"),1)
        self.assertIn("3. Which medicine?",mixed["answer"])
        self.assertEqual(len(mixed["sources"]),1)

