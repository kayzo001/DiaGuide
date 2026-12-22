import json
import unittest
from unittest.mock import patch

from diaguide import config, multidoc, rag

EN = "How do sickness and physical activity affect blood glucose?"
FR = "Comment le tabagisme et l’hyperglycémie contribuent-ils aux complications cardiovasculaires du diabète ?"


class MultipleDocuments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(config.CHUNKS_PATH, encoding="utf8") as f:
            cls.active = {p["chunk_id"]: p for p in map(json.loads, f)}

    def test_open_vocabulary(self):
        pairs=multidoc.select(EN,self.active)
        self.assertEqual(len({p["metadata"]["doc_id"] for p,_ in pairs}),2)
        self.assertNotIn("sickness",multidoc._ALIASES)
        self.assertNotIn("activity",multidoc._ALIASES)
        for p,e in pairs:
            self.assertIn(e["texte"],p["texte"])
        self.assertIsNone(multidoc.select(EN,{1:pairs[0][0]}))

    def test_new_subjects_and_unshared_outcome(self):
        def row(n,text):
            return {"metadata":{"doc_id":f"NIDDK_{n}"},"texte":text}
        q="How do alpha and beta affect gamma?"
        a=row(1,"Alpha and gamma can occur in the same illustrative example.")
        b=row(2,"Beta and gamma can occur in another illustrative example.")
        c=row(3,"Alpha and beta can both occur in an unrelated example.")
        self.assertIsNotNone(multidoc.select(q,{1:a,2:b}))
        self.assertIsNone(multidoc.select(q,{1:a,2:c}))

    def test_citation_order_and_modality(self):
        excerpts=[e for _,e in multidoc.select(EN,self.active)]
        lines=[e["texte"][:-1]+f" [{i}]." for i,e in enumerate(excerpts,1)]
        self.assertTrue(multidoc.complete(EN,lines,excerpts,"en"))
        for broken in [lines[:1],lines[::-1],[lines[0],lines[1].replace("[2]","[1]")],
                       [lines[0].replace("can ",""),lines[1]]]:
            self.assertFalse(multidoc.complete(EN,broken,excerpts,"en"))

    def test_french_time_qualifier(self):
        excerpts=[e for _,e in multidoc.select(FR,self.active)]
        lines=["Le tabagisme augmente le risque de développer une maladie cardiaque [1].",
               "L’hyperglycémie peut endommager le cœur sur le long terme [2]."]
        self.assertTrue(multidoc.complete(FR,lines,excerpts,"fr"))
        self.assertFalse(multidoc.complete(FR,[lines[0],lines[1].replace(" sur le long terme","")],excerpts,"fr"))

    def test_sensitive_qualifiers(self):
        for suffix in [" during pregnancy"," except in children"," at 65 mg/dL",
                       " with metformin"," in my case"," with insulin"," without exercise"]:
            self.assertIsNone(multidoc.select(EN[:-1]+suffix,self.active))

    def test_retry_cannot_silently_drop_subject(self):
        self.assertFalse(multidoc.covers_topics(FR,"Le tabagisme augmente le risque de maladie cardiaque [1]."))
        self.assertTrue(multidoc.covers_topics(FR,"Tabagisme et hyperglycémie, effets sur le cœur [1]."))

    def test_followup_keeps_both_subjects(self):
        history=[dict(role="user",content=FR),dict(role="assistant",content="insuline")]
        q=multidoc.followup("Et pour les reins ?",history)
        self.assertEqual(q,"Comment le tabagisme et l’hyperglycémie affectent-ils les reins ?")
        self.assertIsNotNone(multidoc.select(q,self.active))
        history.append(dict(role="user",content="Et les reins ?"))
        self.assertIn("tabagisme et l’hyperglycémie",multidoc.followup("Et au niveau des yeux ?",history))
        history.append(dict(role="user",content="Je voulais dire la metformine."))
        self.assertIsNone(multidoc.followup("Et les yeux ?",history))

    def test_do_not_guess_personal_context(self):
        for extra in [" chez les enfants", " avec insuline", " pendant la grossesse", " à 2 g/L"]:
            history=[dict(role="user",content=FR[:-1]+extra)]
            self.assertIsNone(multidoc.followup("Et les reins ?",history))
            self.assertIsNone(multidoc.followup("Et les reins"+extra+" ?",[dict(role="user",content=FR)]))

    def test_source_order_preserves_citations(self):
        ordered="Première phrase [1].\nDeuxième phrase [2]."
        self.assertEqual(multidoc.source_order("\n".join(ordered.splitlines()[::-1])),ordered)
        for raw in ["Deux [2].\nDeux [2].","Deux [2].\nCela dépend [1].","Un [1][2].","NO_ANSWER"]:
            self.assertEqual(multidoc.source_order(raw),raw)

    def test_order_follows_sources_even_when_user_reverses_subjects(self):
        q="Comment l’hypertension et le diabète affectent-ils les yeux et les reins ?"
        lines=multidoc.french_questions(q,[{},{}]).splitlines()
        self.assertIn("le diabète",lines[0])
        self.assertIn("l’hypertension",lines[1])
        self.assertTrue(all("les yeux et les reins" in line for line in lines))

    @patch.object(config,"LLM_NUM_GPU",0)
    @patch("diaguide.publication.active",return_value={})
    @patch.object(rag,"cited_answer")
    def test_one_generation_then_recheck_publications(self,model,registry):
        q="Et pour les reins ?"
        history=[dict(role="user",content=FR)]
        state=dict(question=q,history=history,mode="hybrid_guard")
        state.update(rag.n_input(state))
        state["search_question"]=state["resolved"]
        docs=multidoc.select(state["resolved"],self.active)
        state["retrieved"]=dict(passages=[p for p,_ in docs],facts=[],graph_status="available",best_similarity=.88)
        model.return_value=("Avec le temps, l’hyperglycémie peut endommager les reins [2].\n"
                            "Le tabagisme augmente le risque de maladie rénale [1].")
        generated=rag.n_generate(state)
        model.assert_called_once()
        self.assertIn("complementary",generated["retrieved"])
        self.assertTrue(generated["raw_answer"].startswith("Le tabagisme"))
        registry.return_value={docs[0][0]["chunk_id"]:["revised"]}
        with patch.object(rag,"verify_claims") as verify:
            self.assertEqual(rag.n_verify({**state,**generated})["status"],"idk")
            verify.assert_not_called()

    @patch.object(config,"LLM_NUM_GPU",0)
    @patch("diaguide.publication.active",return_value={})
    @patch.object(rag,"cited_answer",return_value="NO_ANSWER")
    def test_only_one_broader_retry(self,model,registry):
        pairs=multidoc.select(EN,self.active)
        state=dict(question=EN,lang="en",mode="hybrid_guard",
                   retrieved=dict(passages=[p for p,_ in pairs],facts=[],graph_status="available",best_similarity=.9))
        with patch.object(rag,"_two_part_answer") as redundant:
            result=rag.n_generate(state)
            self.assertEqual(result["raw_answer"],"NO_ANSWER")
            self.assertEqual(model.call_count,2)
            redundant.assert_not_called()

