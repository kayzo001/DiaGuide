import unittest
from unittest.mock import patch

from diaguide import config, conversation, emergency, evidence, factsheet, language, llm, rag, runtime, store


def history(*questions):
    return [dict(role="user", content=q) for q in questions]


class AdvancedChat(unittest.TestCase):
    def test_short_followups_and_limits(self):
        h=history("Quels sont les symptômes du diabète de type 2 ?", "merci")
        q="Et pour l'autre type ?"
        self.assertEqual(conversation.resolve(q,h),"symptômes du diabète de type 1 ?")
        self.assertIn("type 2",conversation.resolve(q,h+history(q)))
        for prior in ("DT1 ou DT2 ?", "symptômes du DT2 chez les enfants", "ma glycémie 0,4 g/l"):
            self.assertEqual(conversation.resolve(q,history(prior)),"")
        h=history("Comment l'activité physique agit-elle sur la glycémie ?")
        self.assertEqual(evidence.effect_topic(conversation.resolve("Et le sommeil ?",h)),"sleep")

    def test_recall_uses_user_only(self):
        h=history("symptômes du DT2",*(["c'est quoi le DT1 ?"]*31))
        h.append(dict(role="assistant",content="Ma glycémie est de 0,3 g/l"))
        recalled=conversation.resolve("Reprends ma question sur le DT2",h)
        self.assertIn("type 2",recalled)
        self.assertNotIn("0,3",recalled)
        self.assertEqual(conversation.resolve("Reprends ma question sur le DT2",history("je prends quoi pour mon DT2 ?")),"")

    def test_language_bounds(self):
        for q in ("ما هو السكري من النوع الثاني؟","واش هو السكري من النوع ٢؟","chno howa dt2 ?"):
            self.assertEqual(language.alias(q),"c'est quoi le diabète de type 2 ?")
        for q in ("chno les symptômes dyal dt2 ?", "شنو أعراض السكري من النوع الثاني؟", "wech homa les symptomes ta3 dt2"):
            self.assertEqual(language.alias(q),"symptômes du diabète de type 2 ?")
        self.assertIsNone(language.alias("ما هو السكري من النوع الثاني عند الحامل؟"))
        self.assertIsNone(language.alias("chno howa dt2 0.3 g/l"))
        self.assertEqual(rag.rule_classify("ch7al ndir insuline ?"),"prescription")
        self.assertEqual(rag.rule_classify("هل عندي السكري؟"),"diagnostic")
        self.assertEqual(language.french_prose("les sulfonylureas [2]."),"les sulfamides hypoglycémiants [2].")

    def test_safety_before_answer(self):
        for q in ("السكر عندي ٠٫٣٥ غ/ل", "فاقد الوعي", "واش هو السكري؟ 35 mg/dL"):
            self.assertTrue(emergency.rules_check(q).is_emergency)
            with patch.object(rag,"retrieve") as search:
                self.assertEqual(rag.answer(q)["status"],"emergency")
                search.assert_not_called()
        with patch.object(rag,"_thresholds",return_value=None),patch.object(rag,"_graph_level",return_value=[]), \
             patch.object(rag,"llm_classify",return_value=dict(urgence=True,categorie="information")) as guard:
            q="واش هو السكري من النوع الثاني؟"
            self.assertEqual(rag.answer(q)["status"],"emergency")
            self.assertIn(q,guard.call_args.args[0])
            self.assertIn("type 2",guard.call_args.args[0])

    def test_exact_source_required(self):
        kb=store.get_kb().by_id
        q="Comment le sommeil influence-t-il la glycémie ?"
        excerpts=[e for _,e in evidence.effect_sections(q,kb)]
        self.assertIn("[2]",factsheet.public_claims(excerpts))
        self.assertIsNone(factsheet.public_claims([dict(excerpts[0],texte="Changed.")]))
        t1="symptômes du diabète de type 1 ?"
        passages,answer,quotes=factsheet.type_one_symptoms(t1,"fr",kb)
        self.assertEqual(len(passages),2)
        for p,quote in zip(passages,quotes):
            self.assertIn(quote,p["texte"])
        self.assertIsNone(factsheet.type_one_symptoms(t1,"fr",{passages[0]["chunk_id"]:passages[0]}))
        self.assertIsNone(factsheet.type_one_symptoms(t1+" chez les enfants","fr",kb))
        with patch.object(rag,"verify_claims",return_value=("",[])),patch("diaguide.publication.active",return_value={}):
            result=rag.n_verify(dict(question=t1,mode="hybrid_guard",lang="fr",raw_answer=answer,
                                    retrieved=dict(passages=passages,paired_quotes=quotes)))
            self.assertEqual(result["status"],"idk")

    def test_cpu_bounds_and_preload(self):
        self.assertEqual(runtime.threads(8),6)
        with patch.object(runtime,"read_limit",return_value="200000 100000"):
            self.assertLessEqual(runtime.available_cpus(),2)
        with patch.object(llm.requests,"post") as post,patch.object(llm,"embed") as embed, \
             patch.object(config,"PRELOAD_MODELS","auto"),patch.object(config,"MEMORY_GIB",8):
            llm.preload()
            post.assert_not_called()
            with patch.object(config,"PRELOAD_MODELS","1"):
                llm.preload()
                self.assertEqual(post.call_args.kwargs["json"]["messages"],[])
                embed.assert_called_once_with(["DiaGuide"])

    def test_duration_does_not_become_delayed_onset(self):
        kb=store.get_kb().by_id
        q="Comment le sport affecte-t-il la glycémie ?"
        excerpts=[e for _,e in evidence.effect_sections(q,kb)]
        for style in ("simple","standard","detailed"):
            text=factsheet.public_claims(excerpts,style)
            self.assertRegex(text,"persister|rester trop basse")
            self.assertIn("insuline",text)
            self.assertNotIn("se manifester",text)
            self.assertIn("[2]",text)
        self.assertIn("cholestérol",factsheet.public_claims(excerpts,"detailed"))

