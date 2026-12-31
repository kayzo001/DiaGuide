"""Prepared answers to twenty-nine questions the small model gets wrong. Pending clinical review (docs/dossier_medecin.docx).

Each sentence is tied to exact source quotes. If one quote leaves the active corpus, the whole answer is withdrawn.
A question matches only if it holds every key idea and no unknown word, so any added symptom or detail goes through the normal pipeline.
"""
import re

from .emergency import normalize

# Brand -> French and English generic names. The answers only use the class name.
_GLI_BRANDS = {"forxiga": ("de la dapagliflozine", "dapagliflozin"), "farxiga": ("de la dapagliflozine", "dapagliflozin"),
               "jardiance": ("de l’empagliflozine", "empagliflozin"), "invokana": ("de la canagliflozine", "canagliflozin")}
_SUL_BRANDS = {"diamicron": ("du gliclazide", "gliclazide"), "amarel": ("du glimépiride", "glimepiride"),
               "amaryl": ("du glimépiride", "glimepiride"), "daonil": ("du glibenclamide", "glibenclamide")}
_GLP_BRANDS = {"ozempic": ("du sémaglutide", "semaglutide"), "wegovy": ("du sémaglutide", "semaglutide"), "rybelsus": ("du sémaglutide", "semaglutide"),
               "victoza": ("du liraglutide", "liraglutide"), "trulicity": ("du dulaglutide", "dulaglutide")}
_CLASSES = ((_GLI_BRANDS, "une gliflozine", "a gliflozin (SGLT2 inhibitor)"),
            (_SUL_BRANDS, "un sulfamide hypoglycémiant", "a sulfonylurea"),
            (_GLP_BRANDS, "un agoniste du GLP-1", "a GLP-1 receptor agonist"))
_GLI = r"\b(?:(?:dapa|empa|cana)?gliflozine?s?|i?sglt2i?|" + "|".join(_GLI_BRANDS) + r")\b"
_SUL = r"\b(?:sulfamides? hypoglycemiants?|sul(?:f|ph)onylurees?|sul(?:f|ph)onylureas?|gliclazide|glimepiride|glibenclamide|glyburide|" + "|".join(_SUL_BRANDS) + r")\b"
_GLP = r"\b(?:(?:sema|lira|dula)glutide|a?glp1|" + "|".join(_GLP_BRANDS) + r")\b"
_GLI_WORDS = "inhibiteur inhibiteurs inhibitor inhibitors"

_COMMON = {
    "fr": "a ai au avec bonjour c ce d de des du elle elles en est et il ils j je l la le les ma mes mon ont ou prends qu que quel quelle quelles quels "
          "quoi s sont sous suis sur t un une y",
    "en": "a am an and are do does for hello hi i in is it m my of on s take taking that the these this to what with your"}
_NORMAL = {"fr": "normal normale lie pourquoi", "en": "normal why"}
_EFFECTS = {"fr": r"\beffets? (?:secondaires?|indesirables?)\b", "en": r"\b(?:side|adverse) effects?\b"}

# Per language: key ideas that must all be present, then the other words allowed. The words of the key ideas are always allowed.
_QUESTIONS = {
    "gliflozin_kidney": {
        "fr": ((_GLI, r"\breins?\b", r"\b(?:protegent?|protegee?s?|proteger|bon(?:ne)?s?|effets?)\b"), _GLI_WORDS + " peut peuvent pour"),
        "en": ((_GLI, r"\bkidneys?\b", r"\b(?:protect(?:s|ing)?|good|help(?:s|ful)?)\b"), _GLI_WORDS + " can")},
    "gliflozin_effects": {
        "fr": ((_GLI, _EFFECTS["fr"]), _GLI_WORDS + " peut peuvent avoir"),
        "en": ((_GLI, _EFFECTS["en"]), _GLI_WORDS + " can have has cause")},
    "gliflozin_urine": {
        "fr": ((_GLI, r"\b(?:urine[rs]?|pipi|pisse)\b", r"\b(?:souvent|beaucoup|frequemment|tout le temps)\b"),
               _GLI_WORDS + " envie besoin fais fait faire plus tres depuis " + _NORMAL["fr"]),
        "en": ((_GLI, r"\b(?:urinat(?:e|es|ing)|pee(?:ing)?)\b", r"\b(?:often|a lot|more|frequently|all the time)\b"),
               _GLI_WORDS + " have make makes need since so you " + _NORMAL["en"])},
    "sulfonylurea_effects": {
        "fr": ((_SUL, _EFFECTS["fr"]), "peut peuvent avoir"),
        "en": ((_SUL, _EFFECTS["en"]), "can have has cause")},
    "illness": {
        "fr": ((r"\b(?:rhume|grippe|malade|enrhumee?|maladie)\b", r"\b(?:glycemie|sucre|glucose)\b",
                r"\b(?:monte(?:nt|r)?|augmente(?:nt|r)?|elevee?|haute?|grimpe)\b"),
               "depuis faire fait on pendant plus peut quand lorsque taux sang trop " + _NORMAL["fr"]),
        "en": ((r"\b(?:cold|flu|sick|ill|illness)\b", r"\b(?:sugar|glucose)\b", r"\b(?:high(?:er)?|ris(?:e|es|ing)|raises?|up|increas(?:e|es|ing))\b"),
               "being blood can go goes going have having level levels when while you re " + _NORMAL["en"])},
    "after_meal_180": {
        "fr": ((r"\b180\b", r"\bapres (?:(?:le|un|mon|avoir|les) )?(?:repas|mange|manger|dejeuner|diner)\b"),
               "glycemie sucre taux deux 2 2h heures trop eleve elevee haut haute grave " + _NORMAL["fr"]),
        "en": ((r"\b180\b", r"\bafter (?:(?:a|my|the) )?(?:meals?|eating|lunch|dinner|breakfast)\b"),
               "blood sugar glucose level two 2 hours too high have bad " + _NORMAL["en"])},
    "pregnancy": {
        "fr": ((r"\b(?:enceinte|grossesse)\b", r"\bdiabet(?:e|ique)\b", r"\b(?:surveiller|surveillance|attention|(?:que|quoi|dois je|faut il) faire)\b"),
               "comment dois faut faire femme on pendant pour quand si son"),
        "en": ((r"\bpregnan(?:t|cy)\b", r"\bdiabet(?:es|ic)\b", r"\b(?:monitor(?:ing)?|watch|check|should i do|pay attention)\b"),
               "during have how if should out when woman")},
}
_QUESTIONS.update({
    "glp1_nausea": {
        "fr": ((_GLP, r"\b(?:nausees?|nauseeux|nauseeuse|envie de vomir|" + _EFFECTS["fr"][2:-2] + r")\b"),
               "agoniste agonistes recepteurs analogue analogues donne donner provoque peut peuvent avoir depuis me sens " + _NORMAL["fr"]),
        "en": ((_GLP, r"\b(?:nausea|nauseous|nauseated|queasy|" + _EFFECTS["en"][2:-2] + r")\b"),
               "agonist agonists receptor ra ras can cause causes have has feel feeling make makes me since " + _NORMAL["en"])},
    "kidney_care": {
        "fr": ((r"\breins?\b", r"\b(?:proteger|preserver|garder (?:des|mes|ses|les) reins (?:sains|en bonne sante)|(?:eviter|prevenir) (?:les |des |une )?(?:problemes?|maladies?) (?:de|des|aux) reins)\b"),
               "comment faire pour peut peux on ses avec quand si diabete diabetique type 1 2"),
        "en": ((r"\bkidneys?\b", r"\b(?:protect|kidneys? healthy|healthy kidneys?)\b"),
               "how can should have if when keep diabetes diabetic diabetics their type 1 2 people you")},
    "eating": {
        "fr": ((r"\bdiabet(?:e|iques?)\b", r"\b(?:aliments?|alimentation|nourriture|regime|manger quoi|quoi manger|"
                r"qu(?:e| est ce que?) (?:(?:je|on|il|dois|doit|puis|peux|peut|faut|un|une|diabetique) )*manger)\b"),
               "comment dois doit puis peut peux faut manger choisir privilegier eviter limiter interdits conseilles recommandes bons bonne meilleur meilleurs "
               "alimentaire pour quand si on personne type 1 2"),
        "en": ((r"\bdiabet(?:es|ics?)\b", r"\b(?:foods?|diet|what (?:(?:should|can|do|to|could|i|a|diabetics?|people|with|diabetes) )*eat)\b"),
               "eat can should could best good healthy choose avoid limit which when have if people person someone type 1 2")},
    "ramadan": {
        "fr": ((r"\bdiabet(?:e|iques?)\b", r"\b(?:ramadan|careme|jeuner)\b"),  # not "jeune": also "young"
               "jeuner jeune faire ramadan careme puis peut peux on dois doit faut possible dangereux dangereuse risque risques autorise permis "
               "pendant mois quand si conseils conseil comment type 2 malgre personne pour droit veux voudrais"),
        "en": ((r"\bdiabet(?:es|ics?)\b", r"\b(?:ramadan|fast|fasting)\b"),
               "fast fasting ramadan during for can should could safe safely dangerous risk risks risky possible allowed people person someone have if when how while type 2")},
    "low_glucose_signs": {
        "fr": ((r"\bhypo(?:glycemies?)?\b", r"\b(?:signes?|symptomes?|reconnaitre|reconnait|comment savoir)\b"),
               "comment savoir reconnaitre signes signe symptomes symptome peut on diabete diabetique quand si fait fais premiers principaux"),
        "en": ((r"\b(?:hypo(?:glycemia|glycaemia)?|low (?:blood )?(?:sugar|glucose))\b", r"\b(?:signs?|symptoms?|recogni[sz]e|feel like|how (?:do|can) (?:i|you) (?:know|tell))\b"),
               "how can know tell recognize when if have has having early main common diabetes someone")},
    "foot_care": {
        "fr": ((r"\bpieds\b", r"\b(?:soigner|soins?|proteger|entretenir|surveiller|occuper)\b"),
               "comment pourquoi prendre faire faut dois doit bien on ses m tous jours quand si diabete diabetique diabetiques type 1 2 conseils pour peut peux"),
        "en": ((r"\bfeet\b|\bfoot care\b", r"\b(?:care|look after|protect)\b"),
               "how should can take good if have when diabetes diabetic diabetics their type 1 2 tips people you")},
})
_QUESTIONS.update({
    "insulin_storage": {
        "fr": ((r"\b(?:insulines?|stylos?)\b", r"\b(?:conserv\w*|stock\w*|garder|garde|ranger|frigo|refrigerateur|gele|congelee?)\b"),
               "comment ou peut on dois doit faut il elle se bien rester utiliser ete gele congelee mettre laisser temps combien hors dehors maison apres ouverture ouverte ouvert "
               "entame entamee temperature ambiante quelle conditions stylos stylo flacon flacons cartouches chaud ete chaleur pour peux puis"),
        "en": ((r"\binsulin\b", r"\b(?:stor(?:e|ed|age|ing)|fridge|refrigerat\w*)\b|\b(?:where|how)\b(?=.*\b(?:keep|kept)\b)|\b(?:frozen|froze)\b"),
               "how should where can long be you it right keep kept use used has been was froze frozen in out at room temperature home open opened unopened pen pens vial vials need needs to have hot weather summer when once")},
    "insulin_travel": {
        "fr": ((r"\b(?:insuline|stylos?)\b", r"\b(?:avion|voyag\w*|soute|cabine|bagages?)\b"),
               "comment ou peut on puis peux dois doit faut il elle avec dans son pars prendre transporter emporter emmener mettre partir en voyage voyager avion soute cabine bagage bagages "
               "main sac valise diabete diabetique diabetiques quand si pour stylos stylo droit"),
        "en": ((r"\binsulin\b", r"\b(?:fly|flying|plane|airplane|flight|travel\w*|luggage|baggage|carry on|checked)\b"),
               "how can should you it ok bring take carry put pack on onto in a plane airplane flight fly flying travel traveling travelling luggage baggage bag hand carry checked "
               "diabetes diabetic diabetics if when through airport security where")},
})
# "I have the signs of..." describes a current problem, not a general question.
# "When should I take my insulin on a flight?" asks about treatment times, not about luggage.
_TAKING = re.compile(r"\bprendre (?:(?:mon|son|l|de l) )?insuline\b|\b(?:should|when)\b.*\btake (?:my |your |the )?insulin\b")
_FELT = re.compile(r"\b(?:j ai|il a|elle a|on a|i have|i ve|he has|she has) (?:\w+ ){0,2}(?:signes?|symptomes?|signs?|symptoms?)\b")
# A known kidney or heart disease needs its own follow-up, not general prevention.
_KIDNEY_DISEASE = re.compile(r"\bj ai (?:une? |des )?(?:maladie|insuffisance|problemes?)\b|\bi have (?:a )?(?:kidney|heart|diabetic kidney)\b")
# "I feel sick when my glucose rises" asks about the opposite cause.
_REVERSED = re.compile(r"\b(?:quand|lorsque|si|when|if|while) (?:(?:ma|mon|la|le|my|the) )?(?:taux de |blood )?(?:glycemie|sucre|glucose|sugar)\b")

_QUESTIONS.update({
    "diabetes_types": {
        "fr": ((r"\b(?:differences?|different|distinguer|comparer|comparaison)\b", r"\btype 1\b", r"\b(?:type )?2\b"),
               "entre diabete diabetes type comment explique expliquer peux tu moi quelles quoi principale principales"),
        "en": ((r"\b(?:differences?|different|distinguish|compare)\b", r"\btype (?:1|one)\b", r"\b(?:type )?(?:2|two)\b"),
               "between diabetes type can you explain me tell main how from and please could s")},
    "fruit": {
        "fr": ((r"\bfruits?\b", r"\bdiabet(?:e|iques?)\b"),
               "peut peuvent sont aux puis peux dois doit on manger faut il eviter limiter quand si autorise autorises interdit interdits bon bons mauvais pour combien par jour type 1 2 personne consommer"),
        "en": ((r"\bfruits?\b", r"\bdiabet(?:es|ics?)\b"),
               "can should could eat eating have if when avoid limit ok okay good bad safe people person someone type 1 2 how much many per day you")},
    "exercise": {
        "fr": ((r"\b(?:sport|sportives?|activites? physiques?|exercices?(?: physiques?)?|marche|marcher)\b", r"\bdiabet(?:e|iques?)\b",
                r"\b(?:aide(?:nt|r)?|bienfaits?|benefices?|avantages?|utiles?|bon(?:ne)?s?|important(?:e|es|s)?|ameliore(?:nt|r)?)\b"),
               "contre pour quand si on peut faire activite physique type 1 2 personne pourquoi comment"),
        "en": ((r"\b(?:exercis(?:e|ing)|sports?|physical activity|walking|being active)\b", r"\bdiabet(?:es|ics?)\b",
                r"\b(?:helps?|benefits?|good|useful|important|improve)\b"),
               "can does how why of for people person if have when type 1 2 physical activity you")},
    "low_glucose_prevention": {
        "fr": ((r"\bhypo(?:s|glycemies?)?\b", r"\b(?:eviter|prevenir|prevention|empecher)\b"),
               "comment peut puis peux on dois doit faut il faire pour quand si diabete diabetique diabetiques type 1 2 conseils"),
        "en": ((r"\b(?:hypo(?:s|glycemia|glycaemia)?|low (?:blood )?(?:sugar|glucose))\b", r"\b(?:prevent(?:ing)?|avoid(?:ing)?)\b"),
               "how can should could you people person if when have diabetes diabetic type 1 2 tips")},
    "monitoring": {
        "fr": ((r"\b(?:surveiller|surveille|surveillance|suivre|suivi|controler)\b", r"\bdiabet(?:e|iques?)\b"),
               "comment dois doit on faut il bien peut se faire faire quand si type 1 2 regulierement"),
        "en": ((r"\b(?:monitor(?:ed|ing)?|keep track|keep an eye)\b", r"\bdiabet(?:es|ics?)\b"),
               "how should can do you people person of on type 1 2 if have when be")},
})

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
    "glp1_nausea": (
        ("Les agonistes du GLP-1 peuvent provoquer des nausées et des vomissements",
         "GLP-1 receptor agonists can cause nausea and vomiting",
         (("ADA_SOC26_S9", "There is no direct evidence for the use of GLP-1 RAs for PI3K inhibitor–induced hyperglycemia. They should not be considered for treatment "
           "in this circumstance at this time due to their uncertain effect on PI3K inhibitor efficacy (based on their increase in insulin secretion) "
           "and the potential to cause nausea and vomiting."),)),
        ("Les troubles digestifs font partie de leurs effets indésirables. Ils sont décrits comme réversibles",
         "Digestive problems are among their side effects. They are described as reversible",
         (("MSPS_RBP_DT2_2013", "Effets secondaires : troubles digestifs réversibles"),)),
        ("Des pancréatites aiguës ont été signalées, sans que le lien avec ces médicaments soit prouvé",
         "Acute pancreatitis has been reported, but a link with these medicines has not been proven",
         (("ADA_SOC26_S9", "Pancreatitis: acute pancreatitis has been reported, but causality has not been established; do not initiate if at high risk for pancreatitis"),)),
        ("Mal de ventre fort ou qui dure, vomissements répétés, ou impossibilité de boire : cherchez une aide médicale sans attendre.",
         "Severe or lasting stomach pain, repeated vomiting, or being unable to drink: get medical help without delay.", ()),
        ("Ne modifiez pas votre traitement seul. Parlez-en à votre médecin ou à votre pharmacien. Cette liste n’est pas complète.",
         "Do not change your treatment on your own. Talk to your doctor or pharmacist. This list is not complete.", ())),
    "kidney_care": (
        ("Essayez d’atteindre vos objectifs de glycémie et de tension : c’est le meilleur moyen de prévenir ou de ralentir la maladie rénale liée au diabète",
         "Try to reach your blood glucose and blood pressure goals: this is the best way to prevent or slow diabetes-related kidney disease",
         (("NIDDK_KIDNEY_EN", "The best way to slow or prevent diabetes-related kidney disease is to try to reach your blood glucose and blood pressure goals."),)),
        ("Ne fumez pas, limitez le sel, bougez régulièrement et gardez un poids sain",
         "Do not smoke, limit salt, be active regularly and keep a healthy weight",
         (("NIDDK_KIDNEY_EN", "Stop smoking."), ("NIDDK_KIDNEY_EN", "limit salt and sodium"),
          ("NIDDK_KIDNEY_EN", "Make physical activity part of your routine."), ("NIDDK_KIDNEY_EN", "Stay at or get to a healthy weight."))),
        ("Parlez à votre médecin ou à votre pharmacien de tous vos médicaments, même ceux pris sans ordonnance",
         "Tell your doctor or pharmacist about all your medicines, including those bought without a prescription",
         (("NIDDK_KIDNEY_EN", "of the medicines you take, including overthe-counter medicines."),)),
        ("Faites contrôler vos reins chaque année si vous avez un diabète de type 2, ou un type 1 depuis plus de 5 ans. La maladie rénale ne donne souvent aucun symptôme",
         "Get your kidneys tested every year if you have type 2 diabetes, or have had type 1 for more than 5 years. Kidney disease often has no symptoms",
         (("NIDDK_KIDNEY_EN", "You should get tested every year for kidney disease if you \n\nhave type 2 diabetes \n\nhave had type 1 diabetes for more than 5 years"),
          ("NIDDK_KIDNEY_EN", "Most people with diabetic kidney disease do not have symptoms."))),
        ("Si vous avez déjà une maladie rénale, demandez à votre médecin ce qui s’applique à votre cas.",
         "If you already have kidney disease, ask your doctor what applies to you.", ())),
    "eating": (
        ("Il n’y a pas un seul bon menu. Vous pouvez choisir des légumes, des fruits, des céréales complètes, des aliments riches en protéines et des produits laitiers ou végétaux",
         "There is no single right menu. You can choose vegetables, fruits, whole grains, protein foods, and dairy or plant-based dairy products",
         (("NIDDK_EATING", "There is no right or wrong way to choose healthy foods and drinks that may help manage your diabetes. Healthy meal plans for people who have "
           "diabetes may include\n\ndairy or plant-based dairy products\n\nfruits\n\nnonstarchy vegetables\n\nprotein foods\n\nwhole grains"),)),
        ("Pour composer une assiette : une moitié de légumes peu riches en amidon (salade verte, carottes, haricots verts), un quart de glucides riches en fibres "
         "(riz complet, légumes secs, fruits) et un quart de protéines (viande maigre, poisson, tofu)",
         "To build a plate: one half nonstarchy vegetables (leafy greens, carrots, green beans), one quarter high-fiber carbs "
         "(brown rice, beans, fruits) and one quarter protein (lean meat, fish, tofu)",
         (("NIDDK_EATING", "Nonstarchy vegetables—such as leafy greens, peppers, carrots, or green beans—should make up half of your plate."),
          ("NIDDK_EATING", "Carb foods that are high in fiber—such as brown rice, whole grains, beans, or fruits—should make up one-quarter of your plate."),
          ("NIDDK_EATING", "Protein foods—such as lean meats, fish, dairy, or tofu or other soy products—should make up one quarter of your plate."))),
        ("Limitez les graisses saturées, le sel, les gâteaux, les biscuits et les boissons sucrées, y compris les jus. Préférez l’eau",
         "Limit saturated fat, salt, cakes, cookies and sweet drinks, including juice. Prefer water",
         (("NIDDK_EATING", "Try to plan meals and snacks that have fewer\n\nfoods high in saturated fat\n\nfoods high in sodium, a mineral found in salt\n\n"
           "sugary foods, such as cookies and cakes, and sweet drinks, such as soda, juice, flavored coffee, and sports drinks"),
          ("NIDDK_EATING", "Also try to choose drinks with little or no added sugar, such as tap or bottled water"))),
        ("Limitez aussi l’alcool. Avec l’insuline ou certains médicaments, il peut faire trop baisser la glycémie",
         "Limit alcohol too. With insulin or certain medicines, it can make your blood glucose drop too low",
         (("NIDDK_EATING", "You should also limit how much alcohol you drink. If you take insulin or certain diabetes medicines, drinking alcohol can make your blood glucose level drop too low"),)),
        ("Pour un plan adapté à vous, demandez à votre médecin ou à un diététicien, surtout en cas de grossesse ou de maladie rénale. "
         "En cas d’hypoglycémie, suivez les consignes de votre équipe soignante.",
         "For a plan that suits you, ask your doctor or a dietitian, especially if you are pregnant or have kidney disease. "
         "If your blood glucose is low, follow your care team's instructions.", ())),
    "ramadan": (
        ("Cela dépend de votre risque. Si votre risque est élevé, il est recommandé de ne pas jeûner",
         "It depends on your risk. If your risk is high, the advice is not to fast",
         (("IDF_RAMADAN_2021", "These individuals are of high-very high risk of developing complications when fasting during Ramadan. We recommend that these individuals do not fast."),)),
        ("Le guide marocain de 2013 déconseille le jeûne en cas de diabète de type 2, surtout avec certaines complications",
         "The 2013 Moroccan guide advises against fasting with type 2 diabetes, especially with certain complications",
         (("MSPS_RBP_DT2_2013", "Il est déconseillé au diabétique de type 2 de jeûner (Accord professionnel) et tout particulièrement ceux présentant l’un des critères suivants"),)),
        ("Voyez votre médecin 6 à 8 semaines avant le ramadan. Il évalue votre risque et vos médicaments",
         "See your doctor 6 to 8 weeks before Ramadan to assess your risk and your medicines",
         (("IDF_RAMADAN_2021", "All people with diabetes should attend a pre-Ramadan assessment with their HCP 6–8 weeks before the start of Ramadan."),
          ("IDF_RAMADAN_2021", "Factors that contribute to the risk include the type of diabetes, current diabetes medication"))),
        ("Si vous jeûnez, arrêtez le jeûne si votre glycémie est sous 70 mg/dL (0,70 g/L) ou au-dessus de 300 mg/dL (3 g/L), en cas de signes "
         "d’hypoglycémie ou d’hyperglycémie, de fièvre, de diarrhée, de vomissements ou d’épuisement",
         "If you fast, break your fast if your blood glucose is below 70 mg/dL or above 300 mg/dL, or if you have symptoms of low or high blood glucose, "
         "fever, diarrhea, vomiting or exhaustion",
         (("IDF_RAMADAN_2021", "fasting should be interrupted in case of hypoglycaemia <70mg/dl, hyperglycaemia > 300mg/dl, or symptoms of hypo or hyperglycaemia "
           "or during the presence of symptoms of acute illness such as fever, diarrhoea, vomiting, and/or exhaustion."),)),
        ("Mesurer votre glycémie ou injecter de l’insuline n’annule pas le jeûne",
         "Testing your blood glucose or injecting insulin does not invalidate the fast",
         (("IDF_RAMADAN_2021", "insulin injection and/or blood glucose monitoring do not invalidate fasting during Ramadan."),)),
        ("Ne changez pas vos médicaments ni leurs horaires sans votre médecin. Cette liste n’est pas complète.",
         "Do not change your medicines or their timing without your doctor. This list is not complete.", ())),
    "low_glucose_signs": (
        ("Signes fréquents : tremblements, nervosité, sueurs, irritabilité, confusion, cœur qui bat vite, vertiges, faim, nausées, pâleur, somnolence, faiblesse, vue trouble",
         "Common signs: shaking, nervousness, sweating, irritability, confusion, fast heartbeat, dizziness, hunger, nausea, pale skin, sleepiness, weakness, blurred vision",
         (("ADA_HYPO_SYMPTOMS", "Feeling shaky\n\nBeing nervous or anxious\n\nSweating, chills, and clamminess\n\nIrritability or impatience\n\nConfusion\n\nFast heartbeat\n\n"
           "Feeling lightheaded or dizzy\n\nHunger\n\nNausea\n\nColor draining from the skin (pallor)\n\nFeeling sleepy\n\nFeeling weak or having no energy\n\nBlurred/impaired vision"),)),
        ("Les signes viennent souvent vite et changent d’une personne à l’autre",
         "Signs often come on quickly and vary from person to person",
         (("NIDDK_HYPO_EN", "Symptoms of low blood glucose tend to come on quickly and can vary from person to person."),)),
        ("Pour en être sûr, mesurez votre glycémie. Elle est trop basse sous 70 mg/dL (0,70 g/L)",
         "To be sure, check your blood glucose. It is too low below 70 mg/dL",
         (("ADA_HYPO_SYMPTOMS", "The only sure way to know whether you are experiencing low blood glucose is to check your with a glucose meter or CGM."),
          ("NIDDK_MANAGING", "the blood glucose level is too low when it is below 70 mg/dL."))),
        ("Si vous avez ces signes et ne pouvez pas mesurer, traitez l’hypoglycémie sans attendre, comme votre équipe soignante vous l’a appris",
         "If you have these signs and cannot check, treat the low right away, as your care team taught you",
         (("ADA_HYPO_SYMPTOMS", "If you are experiencing symptoms and you are unable to check your blood glucose, treat the suspected hypoglycemia."),)),
        ("Une convulsion ou une perte de connaissance est une urgence. Appelez les secours (141 ou 15 au Maroc). Ne donnez rien par la bouche à une personne inconsciente",
         "A seizure or loss of consciousness is an emergency. Call emergency services (141 or 15 in Morocco). Give nothing by mouth to an unconscious person",
         (("ADA_HYPO", "If someone is unconscious and glucagon is not available or someone does not know how to use it, call 911 immediately."),))),
    "foot_care": (
        ("Regardez vos pieds chaque jour, aussi entre les orteils. Cherchez une coupure, une plaie, une rougeur, un gonflement ou une ampoule",
         "Look at your feet every day, also between your toes. Look for cuts, sores, redness, swelling or blisters",
         (("NIDDK_FEET", "Checking your feet each day will help you spot problems early before they get worse."), ("NIDDK_FEET", "Also check between your toes."),
          ("NIDDK_FEET", "cuts, sores, or red spots\n\nswelling or fluid-filled blisters"))),
        ("Lavez-les au savon, à l’eau tiède et non chaude",
         "Wash them with soap in warm, not hot, water",
         (("NIDDK_FEET", "Wash your feet with soap in warm, not hot, water."),)),
        ("Ne marchez pas pieds nus, même à la maison. Vérifiez l’intérieur de vos chaussures avant de les mettre",
         "Do not walk barefoot, even at home. Check the inside of your shoes before putting them on",
         (("NIDDK_FEET", "Do not walk barefoot or in just socks – even when you are indoors."), ("NIDDK_FEET", "Check the inside of your shoes before putting them on"))),
        ("Éloignez vos pieds des radiateurs et des feux : vous pouvez vous brûler sans le sentir",
         "Keep your feet away from heaters and fires: you could burn them without feeling it",
         (("NIDDK_FEET", "Keep your feet away from heaters and open fires."), ("NIDDK_FEET", "you may burn your feet and not know you did"))),
        ("Faites regarder vos pieds à chaque visite médicale, avec un examen complet au moins une fois par an",
         "Have your feet checked at every medical visit, with a thorough exam at least once a year",
         (("NIDDK_FEET", "Ask your health care team to check your feet at each visit."), ("NIDDK_FEET", "At least once a year, get a thorough foot exam"))),
        ("Contactez un soignant tout de suite si une plaie ne commence pas à guérir après quelques jours, si la peau devient rouge, chaude ou douloureuse, "
         "ou si une infection devient noire et sent mauvais",
         "Contact a health professional right away if a wound does not start to heal after a few days, if the skin becomes red, warm or painful, "
         "or if an infection turns black and smells",
         (("NIDDK_FEET", "a cut, blister, or bruise on your foot that does not start to heal after a few days"), ("NIDDK_FEET", "skin on your foot that becomes red, warm, or painful"),
          ("NIDDK_FEET", "a foot infection that becomes black and smelly")))),
    "insulin_storage": (
        ("Avant ouverture, gardez l’insuline au réfrigérateur, entre 2 et 8 °C. Elle reste efficace jusqu’à la date de péremption",
         "Before opening, keep insulin in the refrigerator, at 2 to 8 °C (36 to 46 °F). It stays effective until the expiry date",
         (("FDA_INSULIN_STORAGE", "it is recommended that insulin be stored in a refrigerator at approximately 36°F to 46°F. Unopened and stored in this manner, "
           "these products maintain effectiveness until the expiration date on the package."),)),
        ("En flacon ou en cartouche, ouverte ou non, elle peut en général rester hors du réfrigérateur entre 15 et 30 °C, pendant 28 jours au maximum",
         "In a vial or cartridge, opened or not, it can generally stay out of the refrigerator at 15 to 30 °C (59 to 86 °F) for up to 28 days",
         (("FDA_INSULIN_STORAGE", "Insulin products contained in vials or cartridges supplied by the manufacturers (opened or unopened) may be left unrefrigerated "
           "at a temperature between 59°F and 86°F for up to 28 days and continue to work."),)),
        ("Ne la congelez pas. N’utilisez jamais une insuline qui a gelé",
         "Do not freeze it. Never use insulin that has been frozen",
         (("FDA_INSULIN_STORAGE", "Do not use insulin that has been frozen."),)),
        ("Protégez-la de la chaleur et du soleil. Ne la laissez pas dans une voiture chaude ni posée directement sur de la glace",
         "Keep it away from heat and sunlight. Do not leave it in a hot car or directly on ice",
         (("FDA_INSULIN_STORAGE", "Keep insulin away from direct heat and out of direct sunlight."),
          ("CDC_TRAVEL", "Avoid storing your insulin or other medicines in a hot car, in direct sunlight, or directly on ice."))),
        ("La durée et la température changent selon le produit, surtout pour les stylos. Suivez la notice de votre insuline. En cas de doute, demandez à votre pharmacien avant de l’utiliser.",
         "Times and temperatures vary by product, especially for pens. Follow the leaflet of your insulin. If in doubt, ask your pharmacist before using it.", ())),
    "insulin_travel": (
        ("Gardez votre insuline dans votre bagage à main, pas en soute : il peut y faire trop froid",
         "Keep your insulin in your carry-on bag, not in a checked bag: it could get too cold there",
         (("CDC_TRAVEL", "like in your carry-on bag if you are flying."), ("CDC_TRAVEL", "If you're flying, don't keep insulin in a checked bag—it could also get too cold there."))),
        ("Emportez deux fois plus de médicaments que prévu",
         "Pack twice as much medicine as you think you will need",
         (("CDC_TRAVEL", "Pack twice as much medicine as you think you'll need."),)),
        ("Protégez l’insuline du chaud et du froid, par exemple dans une pochette isotherme avec un gel réfrigérant, sans contact direct avec de la glace",
         "Protect insulin from heat and cold, for example in a cooler with a gel pack, not directly on ice",
         (("CDC_TRAVEL", "Keep your medicines and testing supplies in a cooler with a gel pack."), ("CDC_TRAVEL", "directly on ice."))),
        ("Aux États-Unis, les personnes diabétiques peuvent passer le contrôle avec plus de 100 ml de liquides. Les règles peuvent changer ailleurs : demandez à votre compagnie aérienne",
         "In the United States, people with diabetes can take more than 100 ml of liquids through security. Rules may differ elsewhere: ask your airline",
         (("CDC_TRAVEL", "people with diabetes can bring over 3.4 ounces of liquids through security in their carry-ons."),)),
        ("Les rayons X peuvent abîmer une pompe à insuline ou un capteur de glycémie. Demandez un contrôle à la main",
         "X-ray machines could damage an insulin pump or glucose sensor. Ask for a hand inspection",
         (("CDC_TRAVEL", "insulin pumps or continuous glucose monitors (CGMs) could be damaged by X-ray machines. Instead of disconnecting your devices, you can ask for a hand inspection."),)),
        ("Avant de partir, demandez à votre médecin comment adapter votre traitement au décalage horaire. Ne changez pas vos doses seul",
         "Before you leave, ask your doctor how to adapt your treatment to the time difference. Do not change your doses on your own",
         (("CDC_TRAVEL", "Find out how to adjust your medicines for different time zones and eating schedules, or how to get refills if needed."),)),
        ("Gardez une ordonnance à votre nom avec vous.", "Carry a prescription in your name.", ())),
    "diabetes_types": (
        ("Type 1 : le corps fabrique peu ou pas d’insuline, car ses défenses détruisent les cellules du pancréas qui la fabriquent",
         "Type 1: the body makes little or no insulin, because the immune system destroys the pancreas cells that make it",
         (("NIDDK_WHAT_IS", "If you have type 1 diabetes, your body makes little or no insulin. Your immune system attacks and destroys the cells in your pancreas that make insulin."),)),
        ("Type 2 : le corps utilise mal l’insuline, et le pancréas n’en fabrique pas assez pour garder une glycémie normale",
         "Type 2: the body does not use insulin properly, and the pancreas does not make enough to keep blood glucose normal",
         (("NIDDK_WHAT_IS", "If you have type 2 diabetes, the cells in your body don’t use insulin properly. The pancreas may be making insulin but is not making enough insulin to keep your blood glucose level in the normal range."),)),
        ("Le type 1 est souvent découvert chez l’enfant ou le jeune adulte. Le type 2 est le plus fréquent. Les deux peuvent apparaître à tout âge",
         "Type 1 is often found in children and young adults. Type 2 is the most common. Both can appear at any age",
         (("NIDDK_WHAT_IS", "Type 1 diabetes is usually diagnosed in children and young adults, although it can appear at any age."),
          ("NIDDK_WHAT_IS", "Type 2 diabetes is the most common type of diabetes."),
          ("NIDDK_WHAT_IS", "You can develop type 2 diabetes at any age, even during childhood."))),
        ("Le surpoids, l’obésité et des cas dans la famille augmentent le risque de type 2",
         "Overweight, obesity and a family history raise the risk of type 2",
         (("NIDDK_WHAT_IS", "You are more likely to develop type 2 diabetes if you have risk factors, such as overweight or obesity, and a family history of the disease."),)),
        ("Avec un type 1, l’insuline est nécessaire chaque jour pour rester en vie",
         "With type 1, insulin is needed every day to stay alive",
         (("NIDDK_WHAT_IS", "People with type 1 diabetes need to take insulin every day to stay alive."),)),
        ("Seul un médecin peut dire de quel type il s’agit.", "Only a doctor can tell which type someone has.", ())),
    "fruit": (
        ("Oui, les fruits peuvent faire partie de vos repas",
         "Yes, fruit can be part of your meals",
         (("NIDDK_EATING", "Healthy meal plans for people who have diabetes may include\n\ndairy or plant-based dairy products\n\nfruits"),)),
        ("Ils contiennent des glucides, qui peuvent faire monter la glycémie. Certains fruits en ont plus que d’autres aliments : tenez-en compte dans le repas",
         "Fruit contains carbs, which can raise blood glucose. Some fruits have more than other foods: count them in your meal",
         (("NIDDK_EATING", "Your body turns carbohydrates, or carbs, from food into glucose, which can raise your blood glucose level. Some fruits, beans, and starchy vegetables—such as potatoes and corn—have more carbs than other foods. Keep carbs in mind when planning your meals."),)),
        ("Pour le diabète de type 2, la Haute Autorité de santé (France) recommande 2 ou 3 fruits par jour, selon leur quantité de glucides",
         "For type 2 diabetes, the French health authority (HAS) recommends 2 or 3 fruits a day, depending on their carbs",
         (("HAS_PARCOURS_DT2_2025", "Recommander la consommation de 2 ou 3 fruits par jour en équivalence glucidique."),)),
        ("Limitez les jus et les autres boissons sucrées",
         "Limit juice and other sweet drinks",
         (("NIDDK_EATING", "sugary foods, such as cookies and cakes, and sweet drinks, such as soda, juice, flavored coffee, and sports drinks"),)),
        ("Demandez à votre équipe de soins la quantité qui vous convient, surtout si vous avez une maladie des reins.",
         "Ask your care team how much is right for you, especially if you have kidney disease.", ())),
    "exercise": (
        ("Oui. Une activité physique régulière aide à gérer le diabète et à rester en bonne santé",
         "Yes. Regular physical activity helps you manage diabetes and stay healthy",
         (("NIDDK_EATING", "Research shows that regular physical activity helps people manage their diabetes and stay healthy."),)),
        ("Elle peut faire baisser la glycémie, la tension et le cholestérol, et améliorer le cœur, le poids, l’humeur, le sommeil, l’équilibre et la mémoire",
         "It may lower blood glucose, blood pressure and cholesterol, and improve your heart, weight, mood, sleep, balance and memory",
         (("NIDDK_EATING", "Benefits of physical activity may include\n\nlower blood glucose, blood pressure, and cholesterol levels\n\nbetter heart health\n\nhealthier weight\n\nbetter mood and sleep\n\nbetter balance and memory"),)),
        ("Attention : avec l’insuline ou un sulfamide hypoglycémiant, la glycémie peut descendre trop bas pendant l’effort. Demandez à votre équipe s’il faut manger avant, pendant ou après",
         "Be careful: with insulin or a sulfonylurea, blood glucose can drop too low during exercise. Ask your team if you should eat before, during or after",
         (("NIDDK_EATING", "Ask your health care team if you should eat before, during, or after physical activity. Some diabetes medicines, such as sulfonylureas or insulin, may make your blood glucose level drop too low during exercise or if you skip or delay a meal."),)),
        ("Parlez à votre médecin avant de commencer une nouvelle activité ou d’en faire plus",
         "Talk to your doctor before starting a new activity or doing more",
         (("NIDDK_EATING", "Talk with your health care professional before starting a new physical activity or changing how much physical activity you do."),))),
    "low_glucose_prevention": (
        ("Parlez à votre médecin de toute baisse de glycémie. Demandez si un de vos médicaments peut faire trop baisser la glycémie et si votre traitement doit être adapté. Ne changez pas vos doses seul",
         "Tell your doctor about any low blood glucose. Ask if one of your medicines can cause low blood glucose and if your treatment needs adjusting. Do not change your doses on your own",
         (("NIDDK_HYPO_EN", "Ask your team if any of your diabetes medicines can cause low blood glucose and how you can prevent and treat symptoms. Work with your doctor or health care team to adjust your diabetes management plan as needed."),)),
        ("Mangez assez de glucides aux repas et aux collations, comme prévu avec votre équipe de soins",
         "Eat enough carbs at meals and snacks, as planned with your care team",
         (("NIDDK_HYPO_EN", "Make sure your regular eating plan includes meals, snacks, and beverages with enough carbohydrates to help keep your blood glucose level in your target range."),)),
        ("Gardez toujours du sucre rapide sur vous : comprimés de glucose ou petite brique de jus",
         "Always carry fast sugar: glucose tablets or a juice box",
         (("NIDDK_HYPO_EN", "such as glucose tablets or a juice box, with you."),)),
        ("Le sport peut faire baisser la glycémie pendant l’effort et plusieurs heures après. Demandez à votre équipe quand la mesurer et s’il faut une collation avant",
         "Exercise can lower blood glucose during the activity and for hours afterward. Ask your team when to check it and if you need a snack before",
         (("NIDDK_HYPO_EN", "Physical activity can lower your blood glucose during the activity and for hours afterward. You may need to check your blood glucose before, during, and after physical activity"),
          ("NIDDK_HYPO_EN", "For example, you might eat a snack before physical activity to prevent low blood glucose."))),
        ("Si vous buvez de l’alcool, mangez en même temps",
         "If you drink alcohol, eat some food at the same time",
         (("NIDDK_HYPO_EN", "if you drink alcoholic beverages, it’s safer to eat some food at the same time."),)),
        ("Si les baisses sont fréquentes ou si vous ne les sentez pas venir, demandez si un capteur de glycémie avec alarme peut vous aider",
         "If lows happen often or you do not feel them coming, ask if a glucose sensor with an alarm could help",
         (("NIDDK_HYPO_EN", "have hypoglycemia unawareness or have low blood glucose often, a continuous glucose monitor (CGM) may be a good option. The CGM measures your blood glucose level at regular times and can sound an alarm"),)),
        ("Si les signes reviennent, mesurez votre glycémie. En cas de confusion, de convulsions ou de perte de connaissance, il faut appeler le 141 ou le 15.",
         "If the signs come back, check your blood glucose. In case of confusion, a seizure or fainting, call 141 or 15 in Morocco.", ())),
    "monitoring": (
        ("L’HbA1c, une prise de sang, montre la glycémie moyenne des 3 derniers mois. Les experts la recommandent au moins 2 fois par an",
         "The A1C blood test shows your average blood glucose over the last 3 months. Experts recommend it at least twice a year",
         (("NIDDK_MANAGING", "The A1C test shows your average blood glucose level over the last 3 months."),
          ("NIDDK_A1C_EN", "Experts recommend that people with diabetes have an A1C test at least twice a year."))),
        ("À la maison, un lecteur montre la glycémie du moment. Demandez à votre équipe quand la mesurer, et notez les résultats",
         "At home, a meter shows your blood glucose at that moment. Ask your team when to check it, and write down the results",
         (("NIDDK_MANAGING", "You can check your blood glucose level at home with a blood glucose meter."),
          ("NIDDK_MANAGING", "Ask your health care team about the best way to check your blood glucose level and how often you should check it. Make sure to keep a record of your blood glucose self-checks"))),
        ("Faites aussi suivre votre tension et votre cholestérol. Trop élevés, ils peuvent abîmer le cœur et les vaisseaux",
         "Have your blood pressure and cholesterol followed too. When too high, they can damage your heart and blood vessels",
         (("NIDDK_MANAGING", "High blood pressure can damage your heart, kidneys, brain, and eyes."),
          ("NIDDK_MANAGING", "Unhealthy levels of cholesterol in your blood can build up and clog your blood vessels, which may result in a heart attack or a stroke."))),
        ("Demandez aussi à votre médecin quand faire contrôler vos yeux, vos reins et vos pieds.",
         "Also ask your doctor when to have your eyes, kidneys and feet checked.", ())),
    "after_meal_high": (
        ("C’est élevé. Pour la plupart des personnes diabétiques, la glycémie est trop haute au-dessus de 180 mg/dL (1,8 g/L)",
         "This is high. For most people with diabetes, blood glucose is too high above 180 mg/dL",
         (("NIDDK_MANAGING", "For most people with diabetes, the blood glucose level is too high when it is above 180 mg/dL."),)),
        ("Mesurez de nouveau votre glycémie. Une seule mesure ne suffit pas pour conclure. Si elle continue à monter ou reste élevée, appelez votre médecin. Ne changez pas vos doses seul. Si vous n’avez pas de diabète connu, montrez ce résultat à votre médecin.",
         "Check your blood glucose again. One reading is not enough to draw a conclusion. If it keeps rising or stays high, call your doctor. Do not change your doses on your own. If you do not have known diabetes, show this result to your doctor.", ()),
        ("Si cela arrive souvent, parlez-en à votre médecin. Il faudra peut-être adapter vos repas, votre activité physique ou votre traitement",
         "If it happens often, tell your doctor. Your meals, physical activity or medicines may need to change",
         (("NIDDK_MANAGING", "Talk with your health care team if you often have high blood glucose levels."),
          ("NIDDK_MANAGING", "you may need to make a change to your diabetes meal plan, physical activity plan, or medicines."))),
        ("Une fatigue intense, du mal à respirer, une haleine à l’odeur de fruit ou un évanouissement peuvent être les signes d’une acidocétose. C’est une urgence",
         "Feeling very tired, trouble breathing, fruity-smelling breath or fainting can be signs of ketoacidosis. This is an emergency",
         (("NIDDK_MANAGING", "Diabetic ketoacidosis is a medical emergency that needs to be treated right away."),
          ("NIDDK_MANAGING", "having trouble breathing"), ("NIDDK_MANAGING", "having fruity-smelling breath"))),
        ("Si un de ces signes apparaît, appelez le 141 ou le 15.", "If one of these signs appears, call 141 or 15 in Morocco.", ())),
    "reading_usual": (
        ("Tout dépend du moment de la mesure. Objectifs habituels de beaucoup de personnes diabétiques : 80 à 130 mg/dL (0,8 à 1,3 g/L) avant un repas, et moins de 180 mg/dL (1,8 g/L) environ 2 heures après le début du repas",
         "It depends on when you measured. Usual goals for many people with diabetes: 80 to 130 mg/dL before a meal, and less than 180 mg/dL about 2 hours after a meal starts",
         (("NIDDK_MANAGING", "Before a meal: 80 to 130 mg/dL"), ("NIDDK_MANAGING", "About 2 hours after a meal starts: less than 180 mg/dL"))),
        ("Votre objectif peut être différent selon votre âge et vos autres problèmes de santé",
         "Your own goal may be different depending on your age and other health problems",
         (("NIDDK_MANAGING", "Your blood glucose goals may also be different if you have other health problems"),)),
        ("Si vous n’avez pas de diabète connu : à jeun, une valeur normale est de 99 mg/dL (0,99 g/L) ou moins. Si votre valeur à jeun est plus haute, montrez-la à votre médecin",
         "If you do not have known diabetes: when fasting, a normal value is 99 mg/dL or below. If your fasting value is higher, show it to your doctor",
         (("NIDDK_TESTS_EN", "|Normal|below<br>5.7%|99 mg/dL or<br>below|"),)),
        ("Une seule mesure ne suffit pas pour conclure.", "One reading is not enough to draw a conclusion.", ())),
    "a1c_seven": (
        ("L’HbA1c indique votre glycémie moyenne des 3 derniers mois. Plus le chiffre est haut, plus la glycémie a été élevée",
         "HbA1c shows your average blood glucose over the past 3 months. The higher the number, the higher your blood glucose has been",
         (("NIDDK_A1C_EN", "reflects your average blood glucose levels over the past 3 months"),
          ("NIDDK_A1C_EN", "The higher the percentage, the higher your blood glucose levels have been."))),
        ("Si vous avez un diabète : l’objectif est souvent de moins de 7 %. Un résultat de 7 % est donc juste à la limite. Votre objectif peut être différent",
         "If you have diabetes: the goal is often below 7%. A result of 7% is right at that limit. Your own goal may be different",
         (("NIDDK_MANAGING", "For most people with diabetes, their goal is an A1C level below 7%"),
          ("NIDDK_MANAGING", "Your A1C goal may be different if you have other health problems"))),
        ("Si vous n’avez pas de diabète connu : 7 % dépasse le seuil du diabète, qui est de 6,5 %. Un résultat normal est inférieur à 5,7 %",
         "If you do not have known diabetes: 7% is above the threshold for diabetes, which is 6.5%. A normal result is below 5.7%",
         (("NIDDK_A1C_EN", "|Diabetes|6.5 percent or above|"), ("NIDDK_A1C_EN", "A normal A1C level is below 5.7 percent."))),
        ("Dans ce cas, il faut en général une deuxième mesure pour confirmer. Montrez ce résultat à votre médecin",
         "In that case, a second test is usually needed to confirm. Show this result to your doctor",
         (("NIDDK_A1C_EN", "Any test used to diagnose diabetes requires confirmation with a second measurement, unless there are clear symptoms of diabetes."),))),
    "diabetes_causes": (
        ("Diabète de type 1 : le système immunitaire détruit les cellules du pancréas qui fabriquent l’insuline",
         "Type 1 diabetes: the immune system destroys the cells in the pancreas that make insulin",
         (("NIDDK_SYMPTOMS", "Type 1 diabetes develops when the body’s immune system destroys the cells in the pancreas that make insulin."),)),
        ("Diabète de type 2 : le pancréas ne fabrique pas assez d’insuline et le corps l’utilise mal",
         "Type 2 diabetes: the pancreas does not make enough insulin and the body has trouble using it",
         (("NIDDK_SYMPTOMS", "Type 2 diabetes develops when your pancreas doesn’t produce enough insulin, and your body has trouble using insulin"),)),
        ("On ne connaît pas toutes les causes du type 2. Il est plus fréquent en cas de surpoids, à partir de 35 ans, s’il y a du diabète de type 2 dans la famille ou si l’on bouge peu",
         "Not all the causes of type 2 are known. It is more likely with overweight, from age 35, with a family history of type 2 diabetes or with little physical activity",
         (("NIDDK_SYMPTOMS", "Researchers don’t fully know what causes problems with insulin production and insulin resistance in type 2 diabetes."),
          ("NIDDK_SYMPTOMS", "have overweight, obesity, or a large waist size."), ("NIDDK_SYMPTOMS", "are age 35 or older."),
          ("NIDDK_SYMPTOMS", "have a family history of type 2 diabetes."), ("NIDDK_SYMPTOMS", "are not physically active"))),
        ("Diabète de grossesse : le corps ne peut pas fabriquer l’insuline supplémentaire nécessaire pendant la grossesse",
         "Gestational diabetes: the body cannot make the extra insulin needed during pregnancy",
         (("NIDDK_SYMPTOMS", "Gestational diabetes occurs when your body can’t make the extra insulin that you need during pregnancy."),)),
        ("D’autres causes existent, comme une maladie du pancréas ou certains médicaments. N’arrêtez aucun traitement sans l’avis de votre médecin",
         "There are other causes, such as damage to the pancreas or certain medicines. Do not stop any treatment without asking your doctor",
         (("NIDDK_SYMPTOMS", "damage to or removal of the pancreas"), ("NIDDK_SYMPTOMS", "taking certain medicines")))),
    "diabetes_tests": (
        ("Le diabète et le prédiabète se diagnostiquent par une prise de sang",
         "Diabetes and prediabetes are diagnosed with blood tests",
         (("NIDDK_TESTS_EN", "Your doctor can diagnose diabetes, prediabetes, and gestational diabetes using blood tests."),)),
        ("La glycémie à jeun : elle se mesure après au moins 8 heures sans manger",
         "Fasting plasma glucose: measured after at least 8 hours without eating",
         (("NIDDK_TESTS_EN", "For the most reliable results, your doctor will give you the test in the morning after you have fasted for at least 8 hours."),)),
        ("L’HbA1c : elle montre la glycémie moyenne des 3 derniers mois. Il n’est pas nécessaire d’être à jeun",
         "A1C: it shows your average blood glucose over the last 3 months. You do not need to fast",
         (("NIDDK_TESTS_EN", "The A1C test is a blood test that provides your average levels of blood glucose over the last 3 months."),
          ("NIDDK_TESTS_EN", "You can eat and drink before this test."))),
        ("L’hyperglycémie provoquée par voie orale : on mesure la glycémie après une boisson sucrée. Elle peut aussi servir pendant la grossesse",
         "The oral glucose tolerance test: blood glucose is measured after a sugary drink. It can also be used in pregnancy",
         (("NIDDK_TESTS_EN", "The oral glucose tolerance test (OGTT) helps doctors detect type 2 diabetes, prediabetes, and gestational diabetes."),)),
        ("Une deuxième mesure est en général nécessaire pour confirmer. Votre médecin choisit l’examen et explique le résultat",
         "A second test is usually needed to confirm. Your doctor chooses the test and explains the result",
         (("NIDDK_A1C_EN", "Any test used to diagnose diabetes requires confirmation with a second measurement, unless there are clear symptoms of diabetes."),))),
    "diabetes_heart": (
        ("Avec le temps, une glycémie élevée peut abîmer les vaisseaux sanguins et les nerfs qui contrôlent le cœur. Cela peut provoquer une maladie du cœur",
         "Over time, high blood glucose can damage the blood vessels and the nerves that control the heart. This can lead to heart disease",
         (("NIDDK_HEART", "High blood glucose from diabetes can damage your blood vessels and the nerves that control your heart and blood vessels. Over time, this damage can lead to heart disease."),)),
        ("Les adultes diabétiques ont presque deux fois plus de risque de maladie du cœur ou d’AVC que les autres",
         "Adults with diabetes are nearly twice as likely to have heart disease or stroke as other adults",
         (("NIDDK_HEART", "Adults with diabetes are nearly twice as likely to have heart disease or stroke as adults without diabetes."),)),
        ("On peut réduire ce risque : surveiller sa glycémie, sa tension et son cholestérol, et ne pas fumer",
         "This risk can be lowered: manage blood glucose, blood pressure and cholesterol, and do not smoke",
         (("NIDDK_HEART", "you can protect your heart and health by managing your blood glucose, also called blood sugar. You can also protect yourself by controlling your high blood pressure and high cholesterol. If you smoke, get help to stop."),)),
        ("Demandez à votre médecin quel est votre risque. En cas de douleur dans la poitrine, appelez le 141 ou le 15.",
         "Ask your doctor what your own risk is. If you have chest pain, call 141 or 15 in Morocco.", ())),
    "diabetic_kidney": (
        ("La maladie rénale diabétique est une maladie des reins causée par le diabète. Elle touche environ 1 adulte diabétique sur 3",
         "Diabetic kidney disease is a kidney disease caused by diabetes. It affects about 1 in 3 adults with diabetes",
         (("NIDDK_KIDNEY_EN", "Diabetic kidney disease is a type of kidney disease caused by diabetes."),
          ("NIDDK_KIDNEY_EN", "About 1 out of 3 adults with diabetes has kidney disease."))),
        ("Une glycémie élevée peut abîmer les vaisseaux sanguins des reins. Les reins filtrent alors moins bien le sang",
         "High blood glucose can damage the blood vessels in the kidneys. The kidneys then filter the blood less well",
         (("NIDDK_KIDNEY_EN", "can damage the blood vessels in your kidneys. When the blood vessels are damaged, they don’t work as well."),
          ("NIDDK_KIDNEY_EN", "The main job of the kidneys is to filter wastes and extra water out of your blood"))),
        ("Le plus souvent, on ne sent rien. Seuls des examens de sang et d’urine permettent de le savoir",
         "Most people feel nothing. Only blood and urine tests can show it",
         (("NIDDK_KIDNEY_EN", "Most people with diabetic kidney disease do not have symptoms. The only way to know if you have diabetic kidney disease is to get your kidneys checked."),
          ("NIDDK_KIDNEY_EN", "Health care professionals use blood and urine tests to check for diabetic kidney disease."))),
        ("Atteindre ses objectifs de glycémie et de tension aide à protéger les reins. Demandez à votre médecin quand les faire contrôler",
         "Reaching your blood glucose and blood pressure goals helps protect the kidneys. Ask your doctor when to have them checked",
         (("NIDDK_KIDNEY_EN", "The best way to slow or prevent diabetes-related kidney disease is to try to reach your blood glucose and blood pressure goals."),))),
    "neuropathy_types": (
        ("La neuropathie diabétique est une atteinte des nerfs causée par le diabète. Il en existe quatre types",
         "Diabetic neuropathy is nerve damage caused by diabetes. There are four types",
         (("NIDDK_NERVES", "Diabetic neuropathy is nerve damage that is caused by diabetes."),)),
        ("Périphérique : elle touche surtout les pieds et les jambes, parfois les mains et les bras. Elle est très fréquente",
         "Peripheral: it mostly affects the feet and legs, sometimes the hands and arms. It is very common",
         (("NIDDK_NERVES", "Peripheral neuropathy is a type of nerve damage that typically affects the feet and legs and sometimes affects the hands and arms. This type of neuropathy is very common."),)),
        ("Autonome : elle touche les nerfs des organes internes, comme le cœur, la digestion ou la vessie",
         "Autonomic: it affects the nerves of the internal organs, such as the heart, digestion or bladder",
         (("NIDDK_NERVES", "Autonomic neuropathy is damage to nerves that control your internal organs, leading to problems with your heart rate and blood pressure, digestive system, bladder"),)),
        ("Focale : elle touche un seul nerf, souvent à la main, à la tête, au tronc ou à la jambe",
         "Focal: it affects a single nerve, often in the hand, head, torso or leg",
         (("NIDDK_NERVES", "Focal neuropathies are conditions in which you typically have damage to single nerves, most often in your hand, head, torso, or leg."),)),
        ("Proximale : elle est rare et touche la hanche, la fesse ou la cuisse",
         "Proximal: it is rare and affects the hip, buttock or thigh",
         (("NIDDK_NERVES", "Proximal neuropathy is a rare and disabling type of nerve damage in your hip, buttock, or thigh."),)),
        ("Parlez à votre médecin de toute douleur, perte de sensation ou plaie aux pieds.",
         "Tell your doctor about any pain, loss of feeling or sore on your feet.", ())),
    "stroke_signs": (
        ("Si un de ces signes apparaît soudainement, appelez tout de suite le 141 ou le 15. N’attendez pas que cela passe.",
         "If one of these signs appears suddenly, call 141 or 15 in Morocco right away. Do not wait for it to pass.", ()),
        ("Une faiblesse ou un engourdissement du visage, d’un bras ou d’une jambe, d’un seul côté du corps",
         "Weakness or numbness of the face, an arm or a leg, on one side of the body",
         (("NIDDK_HEART", "weakness or numbness of your face, arm, or leg on one side of your body"),)),
        ("Une confusion, ou du mal à parler ou à comprendre", "Confusion, or trouble talking or understanding",
         (("NIDDK_HEART", "confusion, or trouble talking or understanding"),)),
        ("Des vertiges, une perte d’équilibre ou du mal à marcher", "Dizziness, loss of balance or trouble walking",
         (("NIDDK_HEART", "dizziness, loss of balance, or trouble walking"),)),
        ("Du mal à voir d’un œil ou des deux yeux", "Trouble seeing out of one or both eyes",
         (("NIDDK_HEART", "trouble seeing out of one or both eyes"),)),
        ("Un mal de tête soudain et très fort", "A sudden, severe headache", (("NIDDK_HEART", "sudden, severe headache"),)),
        ("Un traitement rapide est plus efficace", "Treatment works best when given right away",
         (("NIDDK_HEART", "Treatment works best when given right away."),))),
}

_MEAL = {lang: _QUESTIONS["after_meal_180"][lang][0][1] for lang in ("fr", "en")}
# A reading alone, or before a meal. Any symptom, person or treatment is an unknown word.
_READING = {"fr": "si que faire dois etait jeun avant repas matin soir ce maintenant aujourd hui taux sang trop bien bon bonne eleve elevee haut haute grave signifie veut dire cela ca "
                  + _NORMAL["fr"],
            "en": "if should was fasting before meal eating morning evening now today level reading too good ok bad high mean means " + _NORMAL["en"]}
_QUESTIONS.update({
    "after_meal_high": {
        "fr": ((r"\babove180\b", _MEAL["fr"]),
               "glycemie sucre taux deux 2 2h heures trop eleve elevee haut haute grave fete sans autre autres aucun symptome symptomes que faire dois " + _NORMAL["fr"]),
        "en": ((r"\babove180\b", _MEAL["en"]),
               "blood sugar glucose level two 2 hours too high have bad big no other without symptoms should " + _NORMAL["en"])},
    "reading_high": {
        "fr": ((r"\babove180\b", r"\b(?:glycemie|sucre|glucose)\b"), _READING["fr"]),
        "en": ((r"\babove180\b", r"\b(?:blood sugar|blood glucose|sugar|glucose|glycemia)\b"), _READING["en"])},
    "reading_usual": {
        "fr": ((r"\b(?:range80|180)\b", r"\b(?:glycemie|sucre|glucose)\b"), _READING["fr"]),
        "en": ((r"\b(?:range80|180)\b", r"\b(?:blood sugar|blood glucose|sugar|glucose|glycemia)\b"), _READING["en"])},
    "a1c_seven": {
        "fr": ((r"\b(?:hba1c|hb a1c|a1c|hemoglobine glyquee)\b", r"\b7(?: 0)?\b(?! \d)"),
               "veut dire signifie bien bon bonne trop eleve elevee haut haute grave pour cent resultat " + _NORMAL["fr"]),
        "en": ((r"\b(?:hba1c|hb a1c|a1c|hemoglobin a1c)\b", r"\b7(?: 0)?\b(?! \d)"),
               "mean means of good bad high too percent result level have " + _NORMAL["en"])},
    "diabetes_causes": {
        "fr": ((r"\b(?:causes? (?:principales? )?(?:du|des?) (?:type \d )?diabetes?|qu est ce qui (?:cause|provoque|donne) (?:le |un )?diabete|(?:a cause de|du a) quoi|pourquoi (?:devient on|on devient|a t on|on a|attrape t on|on attrape))\b",
                r"\bdiabet(?:es?|iques?)\b"),
               "type types 1 2 principales sont peux tu expliquer explique moi"),
        "en": ((r"\b(?:what causes|causes? of|caused by|why do (?:people|we|you) (?:get|have|develop))\b", r"\bdiabetes\b"),
               "type types 1 2 main can you explain me tell people")},
    "diabetes_tests": {
        "fr": ((r"\b(?:diagnostiquer|diagnostic|diagnostique(?: t)? on|est il diagnostique|depister|depistage|depiste(?: t)? on|savoir si|detecter)\b",
                r"\b(?:pre ?)?diabet(?:e|ique)\b", r"\b(?:comment|quels?|quelles?|examens?|tests?|analyses?)\b"),
               "examen examens test tests analyse analyses sang prise permettent permet pour faire faut il on peut peux puis utilise utilises prediabete type 1 2 ai suis"),
        "en": ((r"\b(?:diagnos(?:e|ed|ing|is)|know if|find out if|detect(?:ed)?|screen(?:ed|ing)?)\b",
                r"\b(?:pre ?)?diabet(?:es|ic)\b", r"\b(?:how|what|which)\b"),
               "test tests blood exam exams used use can doctors you prediabetes type 1 2 have if need")},
    "diabetes_heart": {
        "fr": ((r"\b(?:coeur|cardiaques?|cardio ?vasculaires?)\b", r"\bdiabet(?:e|iques?)\b",
                r"\b(?:liens?|relation|rapport|risques?|affecte(?: t il)?|affecter|abime(?: t il)?|abimer|effets?|consequences?|pourquoi|dangereux|mauvais|touche(?: t il)?|toucher)\b"),
               "existe t il entre maladie maladies probleme problemes peut comment pour plus chez personnes a type 1 2 augmente"),
        "en": ((r"\b(?:hearts?|cardiovascular)\b", r"\bdiabet(?:es|ics?)\b",
                r"\b(?:links?|linked|relationship|connection|connected|risks?|affects?|damages?|effects?|why|bad)\b"),
               "how between disease diseases problem problems can there for people increase have type 1 2 you your cause")},
    "diabetic_kidney": {
        "fr": ((r"\b(?:maladies? (?:renales?|des reins)|nephropathies?|atteintes? renales?|reins?)\b", r"\bdiabet(?:e|iques?)\b",
                r"\b(?:qu est ce|c est quoi|definition|explique|expliquer|abime(?: t il)?|abimer|affecte(?: t il)?|affecter|endommage(?: t il)?|endommager|touche(?: t il)?|toucher)\b"),
               "comment peut il t peux tu moi que liee au du pourquoi chronique type 1 2"),
        "en": ((r"\b(?:kidneys?|nephropathy)\b", r"\bdiabet(?:es|ic)\b", r"\b(?:what (?:is|s)|explain|affects?|damages?|harms?|hurts?)\b"),
               "how can disease chronic related me you why cause type 1 2")},
    "neuropathy_types": {
        "fr": ((r"\b(?:neuropathies?|(?:atteintes?|lesions?) (?:des nerfs|nerveuses?))\b", r"\b(?:types|formes|sortes|qu est ce|c est quoi|definition)\b"),
               "diabete diabetique diabetiques differents differentes existe t il principaux que liees"),
        "en": ((r"\b(?:neuropath(?:y|ies)|nerve damage)\b", r"\b(?:types|kinds|forms|what (?:is|s))\b"),
               "diabetes diabetic different main there from")},
    "stroke_signs": {
        "fr": ((r"\b(?:avc|accident vasculaire cerebral|attaque cerebrale)\b", r"\b(?:signes|symptomes|reconnaitre|reconnait on)\b"),
               "comment peuvent peut on signaler alerte alertent doivent alerter premiers principaux faire chez une personne personnes diabete diabetique diabetiques pour avant"),
        "en": ((r"\bstrokes?\b", r"\b(?:signs|symptoms|recogni[sz]e|spot)\b"),
               "how can you warning first main person people diabetes diabetic someone with if having has")},
})


def _text(question):
    q = re.sub(r"\bglp[- ]?1", "glp1", re.sub(r"\bi?-?sglt[- ]?2", "sglt2", normalize(question)))
    # 180 mg/dL and 1.8 g/L are the same value. Any other unit stays an unknown word.
    q = re.sub(r"(?<![\d.,])(?:180(?: ?mg ?/ ?dl)?|1[.,]80?(?: ?g ?/ ?l)?)(?![\d/]|[.,]\d)", " 180 ", q)
    # From 181 to 299 mg/dL, or the same in g/L with its unit: 2.6 alone could be a very low value in mmol/L.
    q = re.sub(r"(?<![\d.,])(?:(?:18[1-9]|19\d|2\d\d)(?: ?mg ?/ ?dl)?|(?:1[.,](?:8[1-9]|9\d?)|2(?:[.,]\d\d?)?) ?g ?/ ?l)(?![\d/]|[.,]\d)", " above180 ", q)
    # From 80 to 179 mg/dL. Lower values are left to the low glucose rules.
    q = re.sub(r"(?<![\d.,])(?:(?:[89]\d|1[0-7]\d)(?: ?mg ?/ ?dl)?|(?:0?[.,][89]\d?|1(?:[.,][0-7]\d?)?) ?g ?/ ?l)(?![\d/]|[.,]\d)", " range80 ", q)
    return " ".join(re.findall(r"[a-z0-9]+", q))


def topic(question, lang):
    q = _text(question)
    if (_REVERSED.search(q) and not re.search(r"\b(?:above180|range80)\b", q)) or _KIDNEY_DISEASE.search(q) or _FELT.search(q) or _TAKING.search(q):
        return None
    for key, forms in _QUESTIONS.items():
        ideas, extra = forms.get(lang, ((r"(?!)",), ""))
        found = [re.findall(idea, q) for idea in ideas]
        if all(found):
            allowed = set((_COMMON[lang] + " " + extra).split()) | {w for group in found for hit in group for w in hit.split()}
            if set(q.split()) <= allowed:
                return key
    return None


def _brand_line(question, lang):
    """Say what the brand is, since the answers only use the class name."""
    for word in _text(question).split():
        for brands, french, english in _CLASSES:
            if word in brands:
                return (f"{word.capitalize()} contient {brands[word][0]}, {french}." if lang == "fr"
                        else f"{word.capitalize()} contains {brands[word][1]}, {english}.")
    return ""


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
    return passages, "\n".join(filter(None, [_brand_line(question, lang), *lines])), quotes

# Same advice whenever the high value was measured.
ANSWERS["reading_high"] = ANSWERS["after_meal_high"]
