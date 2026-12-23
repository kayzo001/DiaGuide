"""Bounded bilingual normalization for guideline review. Never rewrite patient input."""
import re
from .emergency import normalize


def fold(text):
    s=normalize(text).translate(str.maketrans("‑–−‐","----"))
    return " ".join(s.replace("œ","oe").split())


# Keep agents, classes, tests and outcomes distinct. Glyburide synonyms: MeSH D005905.
TERMS={
    "inhibiteurs DPP-4":("dpp-4 inhibitors","dpp-4 inhibitor","dpp4 inhibitors","dpp4 inhibitor","idpp4","idpp-4","gliptines","gliptine","inhibiteurs de la dpp-4","inhibiteur de la dpp-4","inhibiteurs de dpp4"),
    "inhibiteurs de l’enzyme de conversion":("ace inhibitor","ace inhibitors","acei","iec","inhibiteurs de l'enzyme de conversion","inhibiteur de l'enzyme de conversion"),
    "antagonistes des récepteurs de l’angiotensine II":("arb","arbs","angiotensin receptor blockers","angiotensin receptor blocker","angiotensin ii receptor blockers","ara2","ara ii","araii","sartans","sartan"),
    "insuline basale":("basal insulin","insuline basale"),
    "insuline prandiale":("prandial insulin","mealtime insulin","insuline prandiale"),
    "glucagon":("glucagon",),
    "alogliptine":("alogliptine","alogliptin"),
    "saxagliptine":("saxagliptine","saxagliptin"),
    "vildagliptine":("vildagliptine","vildagliptin"),
    "ertugliflozine":("ertugliflozine","ertugliflozin"),
    "exénatide":("exenatide",),
    "insuline glargine":("insulin glargine","insuline glargine","glargine insulin"),
    "insuline lispro":("insulin lispro","insuline lispro","lispro insulin"),
    "sitagliptine":("sitagliptin","sitagliptine"),
    "linagliptine":("linagliptin","linagliptine"),
    "sémaglutide":("semaglutide","ozempic","wegovy","rybelsus"),
    "liraglutide":("liraglutide",),
    "dulaglutide":("dulaglutide",),
    "tirzépatide":("tirzepatide",),
    "dapagliflozine":("dapagliflozin","dapagliflozine"),
    "empagliflozine":("empagliflozin","empagliflozine"),
    "canagliflozine":("canagliflozin","canagliflozine"),
    "gliclazide":("gliclazide",),
    "glimépiride":("glimepiride",),
    "pioglitazone":("pioglitazone",),
    "surveillance continue du glucose":("cgm","continuous glucose monitoring","continuous glucose measurement","surveillance continue du glucose","mesure continue du glucose","mesure du glucose en continu","mcg"),
    "autosurveillance glycémique":("smbg","self-monitoring of blood glucose","autosurveillance glycemique","asg"),
    "mesure du DFGe":("egfr testing","egfr measurement","mesure du dfge","estimation du dfg"),
    "mesure du rapport albumine/créatinine":("uacr testing","urine albumin-to-creatinine ratio testing","mesure du rapport albuminurie/creatininurie","mesure du rac urinaire"),
    "metformine":("metformin","metformine"),
    "insuline":("insulin","insuline"),
    "glibenclamide":("glyburide","glibenclamide","glybenclamide"),
    "inhibiteurs SGLT2":("sglt2 inhibitor","sglt2 inhibitors","sglt-2 inhibitors","sglt-2 inhibitor",
        "sglt2i","sglt-2i","inhibiteurs du sglt-2","isglt2","i-sglt2","gliflozine","gliflozines","inhibiteur de sglt2",
        "inhibiteur du sglt2","inhibiteurs de sglt2","inhibiteurs du sglt2"),
    "agonistes GLP-1":("glp-1 receptor agonist","glp-1 receptor agonists","glp-1 ra","glp-1 ras","glp1 ra","glp1 receptor agonist","glp1 receptor agonists","glp-1ra",
        "agonistes du recepteur du glp-1","agoniste du recepteur du glp-1","aglp1","aglp-1"),
    "sulfamides hypoglycémiants":("sulfonylureas","sulphonylureas","sulfonylurea","sulphonylurea",
        "sulfamides hypoglycemiants","sulfamide hypoglycemiant"),
    "statines":("statin","statins","statines","statine"),
    "aspirine":("aspirin","aspirine","acetylsalicylic acid","acide acetylsalicylique"),
    "dépistage rétinien":("retinal screening","retinopathy screening","diabetic retinopathy screening",
        "screening for retinopathy","screening for diabetic retinopathy","depistage de la retinopathie",
        "depistage de la retinopathie diabetique","depistage retinien"),
    "examen dilaté":("dilated eye exam","dilated eye examination","examen oculaire avec dilatation"),
    "examen des pieds":("foot exam","foot examination","examination of the feet","examen des pieds",
        "examen du pied","examen clinique des pieds"),
    "dépistage rénal":("kidney screening","renal screening","kidney disease screening",
        "screening for kidney disease","depistage renal","depistage de la maladie renale"),
    "dosage de l’HbA1c":("a1c testing","hba1c testing","a1c test","hba1c test","dosage de l'hba1c",
        "dosage d'hba1c","dosage de l'hemoglobine glyquee"),
}
TESTS={"mesure du DFGe":"kidney","mesure du rapport albumine/créatinine":"kidney",
       "surveillance continue du glucose":"frequency","autosurveillance glycémique":"frequency","dépistage rétinien":"eyes","examen dilaté":"eyes","examen des pieds":"feet",
       "dépistage rénal":"kidney","dosage de l’HbA1c":"frequency"}
ALIASES={alias:name for name,terms in TERMS.items() for alias in terms}
_MENTION=re.compile(r"(?<!\w)(?:"+"|".join(map(re.escape,sorted(ALIASES,key=len,reverse=True)))+r")(?!\w)")


def mentions(text):
    return {ALIASES[m[0]] for m in _MENTION.finditer(fold(text))}


_CLASSES = (("gliflozine", "inhibiteurs SGLT2"), ("gliptine", "inhibiteurs DPP-4"), ("glutide", "agonistes GLP-1"))


def bilingual(text):
    """Name each known medicine in both languages for semantic search only."""
    # Sources often describe effects for the class, not for each medicine.
    found = sorted(mentions(text))
    found += [group for m in found for ending, group in _CLASSES if m.endswith(ending)]
    names = [n for m in dict.fromkeys(found) for n in (m, TERMS[m][0]) if fold(n) not in fold(text)]
    return f"{text} ({', '.join(names)})" if names else text


_TYPE=r"(?:type [12] diabetes(?: mellitus)?|diabete de type [12]|dt[12]|t[12]dm?)"
_POP=(r"(?:(?:les |des )?(?:adultes?|adults|people|patients|individuals|personnes) "
      r"(?:with |living with |ayant |vivant avec |atteint(?:s|es) (?:d'|de )|avec )(?:(?:un |le )?)(?:diabetes|diabete|"+_TYPE+r")"
      r"|(?:les |des )?(?:adultes|patients|personnes) diabetiques(?: de type [12])?"
      r"|(?:diabetic adults|adults living with diabetes|people with chronic kidney disease|patients with ckd|les patients atteints de maladie renale chronique))")
_ACTIVE=re.compile(r"("+_POP+r") (should not|must not|should avoid|must avoid|should|must|"
                   r"ne doivent pas|doivent eviter de|doivent eviter|doivent) (.+)")
_PASSIVE=re.compile(r"(.+?) (is|are|est|sont|n'est|ne sont) "
                    r"(not recommended|recommended|contraindicated|discouraged|"
                    r"(?:pas )?(?:recommande|deconseille|contre-indique)e?s?) "
                    r"(?:for|in|chez|pour) ("+_POP+r")")
_FRONT=re.compile(r"(?:for|in|chez|pour) ("+_POP+r"), (.+)")
_VERBS={
    "utiliser":r"use|take|receive|prendre|utiliser|recevoir|prescrire|traiter par",
    "initier":r"start|initiate|begin|commencer|debuter|initier|instaurer|introduire",
    "poursuivre":r"continue|maintain|poursuivre|continuer|maintenir",
    "arrêter":r"stop|discontinue|arreter|interrompre",
    "examiner":r"undergo|have|get|beneficier de|beneficier d'|avoir|realiser|effectuer",
}
_ACTION=re.compile(r"("+"|".join(_VERBS.values())+r")(?:\s+|(?<='))(.+)")
_ARTICLE=re.compile(r"^(?:(?:a|the|an|la|le|les|des|du|un|une|de la|de) |l'|de l'|d')")
_TIME=re.compile(r" (annually|yearly|once a year|every year|biennially|every (?:two|\d{1,2}) (?:months?|years?)|"
                 r"chaque annee|annuellement|une fois par an|tous les ans|tous les (?:deux|\d{1,2}) (?:mois|ans))$")


def schedule(text):
    m=_TIME.search(text)
    if not m:
        return text,None
    token=m[1].replace("deux","2").replace("two","2")
    n=re.search(r"\d+",token)
    months=24 if token=="biennially" else 12
    if n:
        months=int(n[0])*(1 if "month" in token or "mois" in token else 12)
    return text[:m.start()],months


def population(text):
    if "chronic kidney disease" in text or "ckd" in text or "maladie renale chronique" in text:
        return "Maladie rénale chronique"
    kind="Adultes" if "adult" in text else "Personnes"
    number=re.search("[12]",text)
    return kind+(" · DT"+number[0] if number else " · diabète")


def parse_base(line):
    """Return scope, action, concept, polarity and months for a complete assertion."""
    q=fold(line).removeprefix("- ").removeprefix("• ")
    if not q.endswith(".") or len(q)>330:
        return
    q=q[:-1]
    front=_FRONT.fullmatch(q)
    if front:
        q=front[2]+" for "+front[1]
    q=re.sub(r"^(?:it is recommended that )?(.+?) should be (prescribed|given) ",r"\1 should take ",q)
    q=re.sub(r"^(.+?) should not be (prescribed|given) ",r"\1 should not take ",q)
    q=re.sub(r"^(.+?) (should not|should|must not|must) be (?:used|prescribed) (?:in|for) (.+)$",r"\3 \2 use \1",q)
    q=re.sub(r"^(.+?) (?:is advised against|is to be avoided) (?:in|for) (.+)$",r"\2 should not use \1",q)
    q=re.sub(r"^(.+?) (?:should not|must not) be initiated (?:in|for) (.+)$",r"\2 should not initiate \1",q)
    active=_ACTIVE.fullmatch(q)
    if active:
        scope,modal,obj=active.groups()
        negative=modal not in ("should","must","doivent")
    else:
        passive=_PASSIVE.fullmatch(q)
        if not passive:
            return
        obj,verb,modal,scope=passive.groups()
        if (verb in ("n'est","ne sont"))!=modal.startswith("pas "):
            return
        negative=modal.startswith(("not ","pas ","contra","contre","discouraged","deconseille"))
        if modal.startswith(("pas decon","pas contre")):
            return
    obj,months=schedule(obj)
    obj=re.sub(r"^(?:taking|using|la prise de|l'utilisation de) ", "",obj)
    obj=re.sub(r"^(?:starting|initiating) ", "initiate ",obj)
    obj=re.sub(r"^continuing ", "continue ",obj)
    verb=_ACTION.fullmatch(obj)
    stage=None
    if verb:
        stage=next(k for k,v in _VERBS.items() if re.fullmatch(v,verb[1]))
        obj=verb[2]
    concept=ALIASES.get(_ARTICLE.sub("",obj))
    if not concept or months==0:
        return
    if concept in TESTS:
        if stage not in (None,"examiner","utiliser"):
            return
        stage="examiner"
    elif stage=="examiner" or months is not None:
        return
    else:
        stage=stage or "utiliser"
    # Stopping and continuing refer to an existing treatment, never initiation.
    if stage=="arrêter":
        if negative:  # "do not stop" may be a precaution, not an instruction to continue
            return
        stage,negative="poursuivre",True
    return population(scope),stage,concept,negative,months


def parse(line):
    base=parse_base(line)
    if base:
        return base
    from .clinical_scope import qualified
    return qualified(line,parse_base)


def statements(text):
    for part in re.split(r"(?<=[.!?])\s+|\n+",text):
        part=part.strip()
        if part and len(part)<=330:
            yield part,parse(part)

