"""Prepared answers to seven questions the small model gets wrong. Pending clinical review (docs/dossier_medecin.docx).

Each sentence is tied to exact source quotes. If one quote leaves the active corpus, the whole answer is withdrawn.
Only complete questions match: any added symptom or detail goes through the normal pipeline.
"""
import re

from .emergency import normalize

_GLI_FR = r"(?:gliflozines?|inhibiteurs? (?:de la |de |du )?sglt-?2|i-?sglt-?2|dapagliflozine|empagliflozine|canagliflozine)"
_GLI_EN = r"(?:gliflozins?|sglt-?2 inhibitors?|sglt-?2i|dapagliflozin|empagliflozin|canagliflozin)"
_SUL_FR = r"(?:sulfamides? hypoglycemiants?|sulfonylurees?|gliclazide|glimepiride|glibenclamide)"
_SUL_EN = r"(?:sulfonylureas?|sulphonylureas?|gliclazide|glimepiride|glibenclamide|glyburide)"
_OF = r"(?:des |de la |de l'|d'une? |du |de )"
_EFFECTS_FR = r"(?:quels? (?:sont|est) )?(?:les |l'|des )?effets? (?:indesirables?|secondaires?) " + _OF
_EFFECTS_EN = r"(?:what are )?(?:the )?(?:side|adverse) effects? of (?:an? |the )?"
_SUGAR = r"(?:blood sugar|blood glucose|glucose)(?: level)?"

_QUESTIONS = {
    "gliflozin_kidney": {
        "fr": rf"(?:est-ce que )?(?:les? |la |l')?{_GLI_FR} (?:protegent?|protege)(?:-t)?(?:-(?:elles?|ils?))? (?:les |mes )?reins"
              rf"|quels? (?:est|sont) (?:l'effet|les effets) {_OF}{_GLI_FR} sur les reins",
        "en": rf"(?:do|does|can) {_GLI_EN} protect (?:the |my )?kidneys?"},
    "gliflozin_effects": {"fr": _EFFECTS_FR + _GLI_FR, "en": _EFFECTS_EN + _GLI_EN},
    "gliflozin_urine": {
        "fr": rf"je prends (?:une |des |de la |de l'|un )?{_GLI_FR} et j'ai (?:tres )?(?:souvent )?(?:envie|besoin) d'uriner(?: souvent)?"
              r"(?: (?:est-ce|c'est) (?:normal|lie))?",
        "en": rf"i take (?:an? )?{_GLI_EN} and i (?:often )?(?:need to |have to )?(?:urinate|pee)(?: often| a lot| more)?"
              r"(?: is (?:that|this|it) normal)?"},
    "sulfonylurea_effects": {"fr": _EFFECTS_FR + _SUL_FR, "en": _EFFECTS_EN + _SUL_EN},
    "illness": {
        "fr": r"(?:j'ai (?:un rhume|la grippe)|je suis (?:malade|enrhumee?)) et ma glycemie (?:monte|augmente)(?: pourquoi)?"
              r"|pourquoi (?:ma|la) glycemie (?:monte|augmente)(?:-t-elle)? (?:quand (?:je suis|on est) malade|(?:avec|pendant) un rhume)",
        "en": rf"i have (?:a cold|the flu) and my {_SUGAR} (?:is (?:high|rising|going up)|goes up|rises)(?: why)?"
              rf"|why does my {_SUGAR} (?:go up|rise|increase) when i(?:'m| am) (?:sick|ill)"},
    "after_meal_180": {
        "fr": r"ma glycemie est (?:a|de) (?:180(?: mg/dl)?|1,80? g/l) apres (?:le|un|mon) repas(?: est-ce (?:trop )?(?:eleve|haut|normal))?",
        "en": rf"my {_SUGAR} is 180(?: mg/dl)? after (?:a meal|my meal|meals|eating)(?: is (?:that|this|it) (?:too )?(?:high|normal))?"},
    "pregnancy": {
        "fr": r"je suis (?:enceinte et diabetique|diabetique et enceinte|enceinte et j'ai (?:le |du |un )?diabete)"
              r" (?:que dois-je|que faut-il|qu'est-ce que je dois|qu'est-ce qu'il faut) surveiller"
              r"|que (?:dois-je |faut-il )?surveiller (?:pendant (?:la|ma) grossesse|enceinte) (?:avec (?:le |un |du )?diabete|(?:quand|si) (?:on est|je suis) diabetique)",
        "en": r"i(?:'m| am) (?:pregnant and (?:i )?(?:have diabetes|(?:am )?diabetic)|diabetic and pregnant) what should i (?:monitor|check|watch(?: for| out for)?)"
              r"|what should i (?:monitor|check|watch(?: for)?) during pregnancy (?:with|if i have) diabetes"},
}

_TRIALS = ("ADA_SOC26_S9", "Dedicated kidney outcomes trials in people with CKD and type 2 diabetes have shown that the SGLT2 inhibitors "
           "empagliflozin, canagliflozin, and dapagliflozin have beneficial effects on slowing progression of CKD and CV outcomes in this population")
_LESS_GLUCOSE = ("ADA_SOC26_S9", "their ability to lower glucose levels declines when the eGFR falls below 45 mL/min/1.73 m2")
_INFECTIONS = ("HAS_DT2_SYNTHESE", "|**Effets indésirables**|**Digestifs**|**Infections urinaires**<br>**Infections génitales**|")
_DKA = ("HAS_PARCOURS_DT2_2025", "Les iSGLT2 (gliflozine) exposent à un risque accru d’acidocétose. Si cet évènement indésirable est rare")
_NORMAL_GLUCOSE_DKA = ("ADA_SOC26_S9", "be aware of predisposing risk factors and clinical presentations (including euglycemic DKA)")
_DKA_SIGNS = ("ADA_DKA", "Nausea and vomiting\n\nAbdominal pain\n\nRapid or heavy breathing")
_EXCRETION = ("IDF_RAMADAN_2021", "they increase the excretion of glucose by the kidneys")

# Each row: French sentence, English sentence, supporting quotes. The last row of an answer may have no quote (advice to ask).
_ASK = ("Demandez à votre médecin ou à votre pharmacien ce qui s’applique à votre cas.",
        "Ask your doctor or pharmacist what applies to you.", ())
_WARNING = ("Vomissements, mal de ventre ou respiration rapide pendant ce traitement : cherchez une aide médicale en urgence, "
            "même si votre glycémie n’est pas très élevée",
            "Vomiting, stomach pain or fast breathing while taking them: get emergency medical help, "
            "even if your blood glucose is not very high", (_NORMAL_GLUCOSE_DKA, _DKA_SIGNS))

ANSWERS = {
    "gliflozin_kidney": (
        ("Oui, chez certaines personnes. Des essais chez des personnes ayant un diabète de type 2 et une maladie rénale chronique ont montré que "
         "l’empagliflozine, la canagliflozine et la dapagliflozine ralentissent l’aggravation de la maladie rénale",
         "Yes, for some people. Trials in people with type 2 diabetes and chronic kidney disease showed that empagliflozin, canagliflozin and "
         "dapagliflozin slow the worsening of kidney disease", (_TRIALS,)),
        ("Leur effet sur la glycémie diminue quand les reins fonctionnent moins bien",
         "They lower blood glucose less when the kidneys work less well", (_LESS_GLUCOSE,)),
        _ASK),
    "gliflozin_effects": (
        ("Les gliflozines peuvent provoquer des infections urinaires et des infections génitales",
         "Gliflozins (SGLT2 inhibitors) can cause urinary and genital infections", (_INFECTIONS,)),
        ("Elles augmentent aussi le risque d’acidocétose, une complication rare",
         "They also increase the risk of ketoacidosis, a rare complication", (_DKA,)),
        _WARNING,
        ("Cette liste n’est pas complète. " + _ASK[0], "This list is not complete. " + _ASK[1], ())),
    "gliflozin_urine": (
        ("Les gliflozines font éliminer davantage de glucose par les reins",
         "Gliflozins (SGLT2 inhibitors) make the kidneys remove more glucose", (_EXCRETION,)),
        ("Une envie fréquente d’uriner peut aussi avoir d’autres causes : les infections urinaires font partie des effets indésirables de ces médicaments",
         "Needing to urinate often can also have other causes: urinary infections are a side effect of these medicines", (_INFECTIONS,)),
        ("Uriner plus souvent est aussi un symptôme du diabète", "Urinating more often is also a symptom of diabetes",
         {"fr": (("OMS_DIABETE_FR", "le besoin d’uriner plus souvent que d’habitude"),),
          "en": (("OMS_DIABETES_EN", "needing to urinate more often than usual"),)}),
        ("Je ne peux pas dire quelle est la cause chez vous. Parlez-en à votre médecin, surtout en cas de brûlure, de douleur ou de fièvre.",
         "I cannot tell which one applies to you. Talk to your doctor, especially if you have burning, pain or fever.", ())),
    "sulfonylurea_effects": (
        ("L’hypoglycémie est l’effet indésirable le plus sérieux des sulfamides hypoglycémiants",
         "Low blood glucose (hypoglycemia) is the most serious side effect of sulfonylureas",
         (("MSPS_RBP_DT2_2013", "L’hypoglycémie est l’effet secondaire le plus sérieux associé à l’utilisation des sulfamides hypoglycémiants."),)),
        ("Les personnes âgées et celles qui ont une insuffisance rénale y sont les plus exposées",
         "Older people and people with reduced kidney function are most at risk",
         (("MSPS_RBP_DT2_2013", "Les sujets âgés et les patients ayant une insuffisance rénale sont les plus exposés aux accidents hypoglycémiques."),)),
        ("Ils peuvent aussi faire prendre du poids", "They can also cause weight gain",
         (("ADA_SOC26_S9", "sulfonylureas and meglitinides increase risk of hypoglycemia and weight gain"),)),
        ("Cette liste n’est pas complète. " + _ASK[0], "This list is not complete. " + _ASK[1], ())),
    "illness": (
        ("Une maladie est un stress pour le corps. Chez une personne diabétique, elle peut faire monter la glycémie, ou parfois la faire baisser",
         "Illness puts stress on the body. In people with diabetes it can raise blood glucose, or sometimes lower it",
         (("ADA_SOC26_S6", "Stressful events (e.g., illness, trauma, and surgery) increase the risk for both hyperglycemia and hypoglycemia among individuals with diabetes"),)),
        ("Il peut être nécessaire de mesurer la glycémie plus souvent pendant la maladie. Demandez conseil à votre équipe soignante",
         "You may need to check your blood glucose more often while you are ill. Ask your care team",
         (("ADA_SOC26_S6", "should be assessed for the need for more frequent monitoring of glucose"),)),
        ("Dans les cas graves, la hausse peut devenir une urgence médicale",
         "In severe cases, the rise can become a medical emergency",
         (("ADA_SOC26_S6", "In severe cases, they may precipitate hyperglycemic crises, which are life-threatening and require immediate medical care."),))),
    "after_meal_180": (
        ("Beaucoup de personnes diabétiques visent moins de 180 mg/dL (1,8 g/L) environ 2 heures après le début du repas. 180 mg/dL se situe donc à la limite de cet objectif",
         "Many people with diabetes aim for less than 180 mg/dL about 2 hours after a meal starts. 180 mg/dL is therefore right at that limit",
         (("NIDDK_MANAGING", "About 2 hours after a meal starts: less than 180 mg/dL"),)),
        ("Votre objectif peut être différent selon votre âge et vos autres problèmes de santé",
         "Your own goal may be different depending on your age and other health problems",
         (("NIDDK_MANAGING", "Your blood glucose goals may also be different if you have other health problems"),)),
        ("Une seule mesure ne suffit pas pour conclure. Demandez à votre médecin quel est votre objectif.",
         "One reading is not enough to draw a conclusion. Ask your doctor what your goal is.", ())),
    "pregnancy": (
        ("Votre glycémie : il est recommandé de la mesurer plusieurs fois par jour, avant et après les repas",
         "Your blood glucose: checking it several times a day, before and after meals, is recommended",
         (("MSPS_RBP_DT2_2013", "L’autosurveillance de la glycémie est essentielle pendant la grossesse. La mesure de la glycémie préprandiale et postprandiale est recommandée"),
          ("HAS_DT2_RECO", "Durant la grossesse, l’équilibre glycémique doit être évalué par des glycémies<br>capillaires pluriquotidiennes"))),
        ("Les hypoglycémies : elles sont fréquentes au premier trimestre",
         "Low blood glucose: it is common in the first trimester",
         (("MSPS_RBP_DT2_2013", "Les hypoglycémies sont fréquentes au cours du 1er trimestre"),)),
        ("Vos yeux, si vous aviez déjà un diabète avant la grossesse : des problèmes peuvent apparaître ou s’aggraver vite, d’où des examens réguliers",
         "Your eyes, if you already had diabetes before pregnancy: problems can appear or get worse quickly, so regular eye exams are needed",
         (("NIDDK_EYES", "If you have diabetes and become pregnant, you can develop eye problems very quickly during your pregnancy. If you already have some diabetic retinopathy, it can get worse during pregnancy."),
          ("NIDDK_EYES", "Your health care team will suggest regular eye exams during pregnancy"))),
        ("Votre poids, votre tension et vos urines : ils sont contrôlés à chaque consultation prénatale",
         "Your weight, blood pressure and urine: they are checked at each prenatal visit",
         (("MSPS_RBP_DT2_2013", "A chaque consultation : mesure du poids et de la tension artérielle, ECBU, uricémie, recherche de protéinurie."),)),
        ("Contactez rapidement votre médecin pour organiser ce suivi, fixer vos objectifs de glycémie et vérifier vos médicaments. Cette liste n’est pas complète.",
         "Contact your doctor soon to plan this follow-up, set your glucose goals and review your medicines. This list is not complete.", ())),
}


def topic(question, lang):
    q = " ".join(re.sub(r"(?<!\d),|,(?!\d)|[?.!]+\s*$", " ", normalize(question)).split())
    return next((key for key, forms in _QUESTIONS.items() if lang in forms and re.fullmatch(forms[lang], q)), None)


def assemble(question, lang, by_id):
    """Same shape as factsheet.assemble: passages, text, exact quotes per passage. None if any quote is missing."""
    key = topic(question, lang)
    if not key:
        return None
    passages, quotes, lines = [], [], []
    for french, english, support in ANSWERS[key]:
        cited = []
        for doc, quote in (support[lang] if isinstance(support, dict) else support):
            hit = next((p for p in by_id.values() if p["metadata"].get("doc_id") == doc and quote in p["texte"]), None)
            if hit is None:
                return None
            if hit not in passages:
                passages.append(hit)
                quotes.append([])
            n = passages.index(hit)
            if quote not in quotes[n]:
                quotes[n].append(quote)
            if f"[{n+1}]" not in cited:
                cited.append(f"[{n+1}]")
        text = french if lang == "fr" else english
        lines.append(f"{text} {''.join(cited)}." if cited else text)
    return passages, "\n".join(lines), quotes
