import unittest
from unittest.mock import patch

from diaguide import terminology as t, conflicts, comparison, evidence, rag, store
from tests.test_comparison import doc


def sources(a,b):
    return {p["chunk_id"]:p for p in (doc("A",a),doc("B",b))}


class ExceptionsTest(unittest.TestCase):
    def test_multilingual_context(self):
        a="Adults with T2DM and CKD should use a DPP-4 inhibitor unless pregnancy or dehydration."
        b="Les adultes avec un DT2 avec maladie rénale chronique ne doivent pas prendre de gliptine en l’absence de déshydratation ou de grossesse."
        data=sources(a,b)
        rows=list(comparison.opposition_pairs(data.values()))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][0].quote,a)
        self.assertEqual(rows[0][1].quote,b)
        self.assertIn("MRC",rows[0][0].scope)
        self.assertEqual(next(iter(conflicts.build(data).values()))["category"],"Médicaments")
        self.assertFalse(list(comparison.opposition_pairs(sources(a,b.replace("en l’absence de déshydratation ou de grossesse","pendant la grossesse")).values())))

    def test_bounds(self):
        a="Adults with T2D should take metformin unless eGFR is ≥30 mL/min/1.73 m²."
        b="Les adultes avec un DT2 ne doivent pas utiliser la metformine si le DFGe est inférieur à 30 mL/min/1,73 m²."
        data=sources(a,b)
        self.assertEqual(len(list(comparison.opposition_pairs(data.values()))),1)
        for replacement,flag in [("≤","Chevauchement à vérifier"),("≥",None),(">",None)]:
            d=sources(a,b.replace("inférieur à",replacement))
            self.assertFalse(list(comparison.opposition_pairs(d.values())))
            self.assertEqual([v["flag"] for v in conflicts.build(d).values()],[flag] if flag else [])
        for changed in [b.replace("DFGe","DFG"),b.replace("/1,73 m²",""),b.replace("mL/min","mg/dL")]:
            self.assertIsNone(t.parse(changed))

    def test_reject_ambiguous(self):
        for suffix in ["if CKD or heart failure", "unless pregnancy and dehydration","if unwell",
                       "only if CKD", "unless contraindicated by a specialist","if CKD and not pregnant",
                       "if CKD unless CKD", "if eGFR is below 40","if aged under 50"]:
            self.assertIsNone(t.parse("Adults with diabetes should start insulin "+suffix+"."),suffix)
        self.assertNotEqual(t.parse("Adults with diabetes should use insulin.")[2],
                            t.parse("Adults with diabetes should use basal insulin.")[2])

    def test_age_and_qualification(self):
        a="Adults with diabetes should take aspirin if aged at least 40 years."
        b="Les adultes diabétiques ne doivent pas prendre d’aspirine si âge ≥40 ans."
        data=sources(a,b)
        self.assertEqual(len(list(comparison.opposition_pairs(data.values()))),1)
        self.assertEqual(t.parse(a),t.parse(a.replace("at least 40 years","40 years or older")))
        self.assertFalse(conflicts.build(sources(a,b.replace("≥40","<40"))))
        self.assertFalse(conflicts.build(sources(a,b.replace("prendre","initier"))))

    def test_corpus_and_search(self):
        self.assertIn("ckd",evidence.expanded(evidence.concepts("maladie rénale chronique")))
        self.assertIn("empagliflozin",evidence.expanded(evidence.concepts("empagliflozine")))
        for org,topic in [("Compare les iSGLT2 et la MRC ADA et HAS","sglt-renal"),
                          ("Compare les statines selon l'âge OMS et NIDDK","statin-age")]:
            rows=comparison.review(org,store.get_kb().by_id,[])
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0].metric,topic)
            for lang in ("fr","en"):
                self.assertIn("[2]",comparison.render(rows,lang))

    def test_chat_withholds_opposed_instructions(self):
        a="Adults with diabetes should take aspirin if aged at least 40 years."
        b="Les adultes diabétiques ne doivent pas prendre d’aspirine si âge ≥40 ans."
        data=sources(a,b)
        with patch.object(store,"get_kb") as get:
            get.return_value.by_id=data
            state=dict(question="Should adults with diabetes take aspirin?",lang="en",mode="hybrid_guard",
                       retrieved=dict(passages=list(data.values()),facts=[]))
            state.update(rag.n_generate(state))
            result=rag.n_verify(state)
            self.assertTrue(state["retrieved"]["private_quote"])
            self.assertEqual(state["retrieved"]["comparison"],"possible_conflict")
            self.assertNotIn(a,str(result))
            self.assertNotIn(b,str(result))

