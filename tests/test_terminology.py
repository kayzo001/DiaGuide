import unittest
from diaguide import terminology as t, conflicts, comparison, evidence
from tests.test_comparison import doc


class GuidelineLanguage(unittest.TestCase):
    def test_bilingual_opposites(self):
        for positive,negative,query in [
            ("Adults with T2DM should use glyburide.",
             "Chez les adultes ayant un diabète de type 2, le glibenclamide est déconseillé.",
             "Compare glyburide recommendations in type 2 diabetes"),
            ("Les adultes diabétiques doivent prendre de la metformine.",
             "Metformin should not be used in adults with diabetes.",
             "Recommandations metformine"),
            ("Adults with type 2 diabetes should start an SGLT2 inhibitor.",
             "Les adultes avec un diabète de type 2 ne doivent pas initier une gliflozine.",
             "Comparer les recommandations iSGLT2"),
            ("Adults with diabetes should continue insulin.",
             "Les adultes diabétiques doivent arrêter l’insuline.",
             "Should adults continue insulin?"),
            ("Adults with type 2 diabetes should undergo retinal screening annually.",
             "Les adultes ayant un diabète de type 2 ne doivent pas bénéficier d’un dépistage de la rétinopathie tous les 12 mois.",
             "Retinopathy screening guidelines"),
        ]:
            with self.subTest(query=query):
                a,b=doc("A",positive),doc("B",negative)
                by_id={p["chunk_id"]:p for p in [a,b]}
                result=comparison.review(query,by_id,[a])
                self.assertEqual([r.quote for r in result],[positive,negative])
                self.assertEqual(comparison.assessment(result),"possible_conflict")
                cases=conflicts.build(by_id)
                self.assertTrue(any(c["flag"]=="Opposition possible" for c in cases.values()))
                self.assertFalse(comparison.review(query,{a["chunk_id"]:a},[a,b]))

    def test_limits(self):
        a=doc("A","Adults with type 2 diabetes should initiate metformin.")
        for text in [
            "Adults with type 2 diabetes should discontinue metformin.",
            "Adults with type 1 diabetes should not initiate metformin.",
            "Adults with type 2 diabetes should not initiate metformin if unwell.",
            "Adults with T2D should not initiate metformin during pregnancy.",
            "Adults with T2D should not initiate metformin 500 mg.",
            "Adults with T2D may not require metformin.",
            "Adults with T2D should not initiate insulin.",
            "People with T2D should not start metformin.",
            "Les adultes ayant un diabète de type 2 doivent initier la metformine.",
        ]:
            self.assertFalse(list(comparison.opposition_pairs([a,doc("B",text)])),text)
        b=doc("B","Metformin should not be initiated in adults with type 2 diabetes.")
        self.assertTrue(comparison.opposing("Should adults start metformin?",[a,b]))
        self.assertFalse(comparison.opposing("Should children use metformin?",[a,b]))
        self.assertFalse(comparison.opposing("Should adults continue metformin?",[a,b]))
        self.assertFalse(comparison.opposing("Type 1 diabetes and metformin",[a,b]))
        self.assertFalse(comparison.opposing("Should adults use insulin?",[a,b]))
        self.assertFalse(comparison.opposing("Should adults start metformin?",[a,doc("A",b["texte"],"2")]))

    def test_intervals(self):
        a=doc("A","Adults with T2D should undergo retinopathy screening biennially.")
        b=doc("B","Les adultes diabétiques de type 2 doivent avoir un dépistage rétinien tous les 24 mois.")
        self.assertEqual(next(conflicts.intervals(a))[1]["value"],next(conflicts.intervals(b))[1]["value"])
        self.assertNotEqual(t.mentions("dilated eye examination"),t.mentions("retinal screening"))
        self.assertIn("glyburide",evidence.expanded(evidence.concepts("glibenclamide")))
        self.assertNotEqual(t.mentions("glyburide"),t.mentions("sulfonylureas"))

    def test_real_pair_is_context_only(self):
        cases=[v for v in conflicts.cases().values() if v["topic"]=="glyburide"]
        self.assertEqual(len(cases),1)
        self.assertEqual(cases[0]["flag"],"Contextes distincts")

