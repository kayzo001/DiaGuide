import unittest
from unittest.mock import patch

from diaguide import clinical_context as cc, config, rag
from diaguide.store import get_kb

FR = "Quels sont les risques de la metformine avec l’alcool en cas d’insuffisance rénale ?"
EN = "What are the risks of alcohol and metformin with impaired kidney function?"
KIDNEY = "Pourquoi l’hypertension et le diabète peuvent-ils endommager les reins ?"
ACTIVITY = "How can physical activity and insulin affect blood sugar during exercise?"


class ContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = get_kb().by_id
        cls.who, cls.block, cls.answer = cc.restriction(FR,"fr",cls.active)
        cls.kidney = next(dict(p,score=.5) for k,p in cls.active.items() if k.startswith("NIDDK_KIDNEY_EN_v3_0001"))

    def state(self,q):
        return dict(question=q,lang="fr",mode="hybrid_guard",
                    retrieved=dict(passages=[self.kidney],facts=[],graph_status="available",best_similarity=.7))

    def test_reordering_and_complete_list(self):
        self.assertEqual(self.answer,cc.restriction("Insuffisance rénale, alcool et metformine : quels risques ?","fr",self.active)[2])
        self.assertIn("abus d’alcool",self.answer)
        self.assertIn("inférieur à 30",self.answer)
        self.assertIn("below 30",cc.restriction(EN,"en",self.active)[2])
        self.assertIn(self.block["texte"],self.who["texte"])
        self.assertEqual(self.block["texte"].count("- people"),6)
        other = cc.restriction("Metformin, respiratory insufficiency and severe liver impairment","en",self.active)
        self.assertNotIn("alcohol",other[2])
        self.assertIn("respiratory",other[2])

    def test_changed_limit(self):
        changed = dict(self.who,texte=self.who["texte"].replace("<30","<31"))
        self.assertIsNone(cc.restriction(FR,"fr",{"changed":changed}))

    def test_quotation_has_whole_statements_and_duration(self):
        p=next(p for k,p in self.active.items() if k.startswith("NIDDK_EATING_v3_0005"))
        block=cc.paragraph(ACTIVITY,[p])[1]["texte"]
        quote=cc.quotation(ACTIVITY,"en",block)
        self.assertIn("hours or days",quote)
        self.assertEqual(len(quote.splitlines()),3)
        for line in quote.splitlines():
            self.assertIn(line.replace(" [1].","."),block)
        self.assertIsNone(cc.quotation(ACTIVITY,"fr",block))
        self.assertIsNone(cc.quotation(ACTIVITY,"en",block+" However, exceptions apply."))

    @patch.object(config,"LLM_NUM_GPU",0)
    @patch("diaguide.publication.active",return_value={})
    def test_ranking_score_not_part_of_source(self,registry):
        state=self.state("How can diabetes and high blood pressure damage the blood vessels in the kidneys?")
        state["lang"]="en"
        generated=rag.n_generate(state)
        self.assertTrue(generated["retrieved"]["quoted_block"])
        with patch.object(rag,"verify_claims",return_value=("",[])) as verify:
            rag.n_verify({**state,**generated})
            verify.assert_called_once()
            verify.reset_mock()
            generated["retrieved"]["passages"][0]=dict(self.kidney,texte="revised")
            rag.n_verify({**state,**generated})
            verify.assert_not_called()

    def test_not_individual_or_additional_qualifiers(self):
        for suffix in (" and pregnancy"," without alcohol"," with eGFR 28"," and my dose",
                       " should I stop"," in children"," after surgery"," except on weekends"," and insulin"):
            self.assertIsNone(cc.restriction(EN[:-1]+suffix,"en",self.active))
        for suffix in (" pendant la grossesse", " chez un enfant"," sauf le soir"," ou les yeux"):
            self.assertIsNone(cc.paragraph(KIDNEY[:-1]+suffix,[self.kidney]))

    def test_paragraph_must_be_unique(self):
        p,block=cc.paragraph(KIDNEY,[self.kidney])
        self.assertIn(block["texte"],p["texte"])
        second=dict(p,texte=block["texte"]+" Another statement.")
        self.assertIsNone(cc.paragraph(KIDNEY,[p,second]))
        self.assertFalse(cc.supported(KIDNEY,"fr","Le diabète peut endommager les reins [1].",block["texte"]))
        self.assertFalse(cc.supported(ACTIVITY,"en","Exercise may affect blood sugar and insulin [1].","hours or days"))

    @patch.object(config,"LLM_NUM_GPU",0)
    @patch("diaguide.publication.active",return_value={})
    def test_publication_change_and_tampering(self,registry):
        state=self.state(FR)
        result=rag.n_generate(state)
        self.assertTrue(result["retrieved"]["restriction"])
        with patch.object(rag,"verify_claims") as verify:
            self.assertEqual(rag.n_verify({**state,**result,"raw_answer":self.answer.replace("30","31")})["status"],"idk")
            registry.return_value={self.kidney["chunk_id"]:["changed"]}
            self.assertEqual(rag.n_verify({**state,**result})["status"],"idk")
            verify.assert_not_called()

    @patch.object(config,"LLM_NUM_GPU",0)
    @patch("diaguide.publication.active",return_value={})
    @patch.object(rag,"cited_answer",return_value="NO_ANSWER")
    def test_regular_route(self,model,registry):
        for changes in (dict(facts=["fact"]),dict(graph_status="unavailable"),dict(best_similarity=0)):
            state=self.state(FR)
            state["retrieved"].update(changes)
            self.assertNotIn("selected_block",rag.n_generate(state)["retrieved"])
        state=self.state(FR)
        registry.return_value={self.who["chunk_id"]:["updated"]}
        self.assertNotIn("selected_block",rag.n_generate(state)["retrieved"])

