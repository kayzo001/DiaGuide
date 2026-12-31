"""Emergency detection (RG 07-12). Runs before any retrieval.

Level 1 = rules here (keywords + numeric thresholds). Levels 2 (Neo4j `Urgence` entities)
and 3 (LLM classification) are passed in as callables; one positive level is enough (RG 07).
Thresholds come from config and must be validated by a doctor (RG 30).
"""
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from . import config

log = logging.getLogger("diaguide.emergency")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("’", "'").replace("œ", "oe"))
    return "".join(c for c in text if not unicodedata.combining(c))


# ---------- numbers written in words (RG 10), e.g. "quarante-cinq" from voice transcripts ----------
_WORDS = {
    # French
    "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
    "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
    "seize": 16, "vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
    "cent": 100, "cents": 100,
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
}
_ALT = "|".join(sorted(_WORDS, key=len, reverse=True))
_RUN = re.compile(rf"\b(?:{_ALT})(?:[\s-]+(?:(?:et|and)[\s-]+)?(?:{_ALT}))*\b")


def _run_value(run: str) -> int:
    total = 0
    for w in re.findall(r"[a-z]+", run):
        if w in ("et", "and"):
            continue
        n = _WORDS[w]
        if n == 100:
            total = max(total, 1) * 100
        elif n == 20 and 0 < total < 20:  # quatre-vingt(s)
            total *= 20
        else:
            total += n
    return total


def words_to_numbers(text: str) -> str:
    # Read fractional digits separately so "zéro virgule zéro cinq" stays 0.05.
    def decimal(m):
        left,right=m.groups()
        whole=left if left.isdigit() else str(_run_value(left))
        tokens=re.split(r"[\s-]+",right)
        if all(t.isdigit() or _WORDS.get(t,100)<10 for t in tokens):
            fraction="".join(t if t.isdigit() else str(_WORDS[t]) for t in tokens)
        else:
            fraction=str(_run_value(right))
        return whole+"."+fraction
    text=_DECIMAL.sub(decimal,text)
    def repl(m):
        run = m.group(0)
        if run in ("un", "une", "one"):  # articles, not numbers
            return run
        return str(_run_value(run))
    return _RUN.sub(repl, text)


# ---------- glucose values (RG 10: mg/dL, g/L, mmol/L) ----------
_DECIMAL = re.compile(rf"\b(\d+|{_ALT})\s+(?:virgule|point)\s+(\d+|(?:{_ALT})(?:[ -]+(?:{_ALT}))*)\b")
_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT_RE = re.compile(_NUM + r"\s*(mg\s*/\s*dl|mg/100\s*ml|g\s*/\s*l\b|g\s*/\s*litre|grammes?\s+par\s+litre|mmol\s*/\s*l|mmol\b)")
_GLU_KW = r"(?:glycemie|glucose|glycaemia|sucre|sugar|dextro|lecteur|meter|glucometre)"
_KW_NUM_RE = re.compile(_GLU_KW + r"[^\d.?!]{0,25}?" + _NUM + r"(?!\s*(?:%|\d|[.,]\d|mg\s*/\s*dl|g\s*/\s*l|mmol))")
_METER_HI = re.compile(r"(?:lecteur|meter|appareil|glucometre|affiche|says|shows|reads)[^.?!]{0,20}\b(hi|high)\b")
_METER_LO = re.compile(r"(?:lecteur|meter|appareil|glucometre|affiche|says|shows|reads)[^.?!]{0,20}\b(lo|low)\b")


def _to_mgdl(value: float, unit: str) -> float:
    unit = unit.replace(" ", "")
    if unit.startswith("mmol"):
        return value * 18.0
    if unit.startswith("mg"):
        return value
    return value * 100.0  # g/L


def _unitless_to_mgdl(v: float) -> float:
    # shortcut: no unit given -> guess by magnitude (<=5 g/L, <30 mmol/L, else mg/dL); ask the user for the unit if this misfires
    if v <= 5:
        return v * 100.0
    if v < 30:
        return v * 18.0
    return v


def _spoken_units(text):
    text=re.sub(r"\b(?:mg|milligrammes?|milligrams?)\s+(?:par|per|/)\s*(?:dl|decilitres?|deciliters?)\b","mg/dl",text)
    text=re.sub(r"\b(?:mmol|millimoles?)\s+(?:par|per|/)\s*(?:l|litres?|liters?)\b","mmol/l",text)
    return re.sub(r"\b(?:g|grammes?|grams?)\s+(?:par|per|/)\s*(?:l|litres?|liters?)\b","g/l",text)


def glucose_values(norm: str) -> list[float]:
    """Glucose readings in mg/dL found in normalized text."""
    norm=_spoken_units(norm)
    vals, used = [], []
    for m in _UNIT_RE.finditer(norm):
        vals.append(_to_mgdl(float(m.group(1).replace(",", ".")), m.group(2)))
        used.append(m.span(1))
    for m in _KW_NUM_RE.finditer(norm):
        if any(a <= m.start(1) < b for a, b in used):
            continue
        vals.append(_unitless_to_mgdl(float(m.group(1).replace(",", "."))))
    return [round(v, 1) for v in vals]


# ---------- symptoms ----------
_SEVERE = re.compile("|".join([
    r"فاقد(?:ة)? (?:لل)?الوعي|فقد الوعي|اغمي عليه|اغمي عليها|مغمى عليه|لا يستجيب|ما يفيقش|ما كيفيقش|تشنجات",
    r"\b(?:ma (?:kayfi9ch|yfi9ch)|f9ed lwa3y)\b",
    r"\bconfus", r"\bconfusion", r"ne repond (?:plus|pas)", r"inconscien", r"perte de connaissance",
    r"perdu connaissance", r"evanou", r"tomber dans les pommes", r"tombe dans les pommes", r"\bmalaise",
    r"convuls", r"\bcoma\b", r"ne se reveille pas", r"(?:arrive|arrivons) pas a (?:le|la|l') ?reveiller",
    r"passed out", r"pass(?:ing)? out", r"unconscious", r"\bfaint", r"can'?t wake", r"cannot wake",
    r"won'?t wake", r"unresponsive", r"not responding", r"seizure", r"loss of consciousness",
]))
_DKA_STRONG = re.compile(r"ceton|keton|acetone|haleine[^.?!]{0,30}(?:fruit|pomme)|fruity breath|breath[^.?!]{0,20}fruit")
_DKA_WEAK = re.compile("|".join([
    r"vomi", r"respir[^.?!]{0,20}(?:vite|rapide)", r"(?:breathing|breathe|breath)[^.?!]{0,15}(?:fast|rapid|quick|hard)",
    r"(?:rapid|fast|deep) breathing", r"(?:du mal|de la peine|difficultes?) a respirer", r"respir[^.?!]{0,10}(?:mal|difficile)",
    r"(?:trouble|difficulty) breathing", r"short(?:ness)? of breath", r"(?:can't|cannot|hard to) breathe", r"mal au ventre", r"douleurs? abdominal", r"abdominal pain", r"stomach (?:pain|ache)",
]))

# ---------- other emergencies happening now. Pending clinical review (docs/dossier_medecin.docx, 1.1 and 1.13 to 1.18) ----------
_WHO = r"\b(?:j'|je|m'|me|moi|ma|mon|mes|il|elle|on|i|i'm|i've|my|he|she|his|her)\b"
_DONE = r"(?:\b(?:j'ai|je viens de|je me suis|il a|elle a|il s'est|elle s'est|on (?:m'|lui )?a|a (?:pris|injecte|recu))\b|\b(?:i|he|she|we)(?:'ve| have| has| just| accidentally)*\s+(?:took|taken|injected|gave|given|doubled)\b)"
_ERROR = r"(?:par (?:erreur|accident|megarde)|trompe|sans faire expres|by (?:mistake|accident)|accidentally)"
_DOSE = r"(?:insuline?|dose|lantus|novorapid|humalog|diamicron|amarel|amaryl|daonil|gliclazide|glimepiride)"
_SUDDEN = r"(?:soudain|d'un coup|tout a coup|brusque|brutal|sudden)"
# Every pattern of a row must be present. Separate patterns stay fast on long messages.
_ACUTE = tuple((kind, tuple(map(re.compile, rules))) for kind, *rules in (
    ("possible overdose of a glucose-lowering medicine",
     rf"{_DONE}[^.?!]{{0,40}}(?:trop d'insuline|fois trop|too much insulin|times too much)"),
    ("possible double dose of a glucose-lowering medicine", _ERROR, _DOSE, r"\b(?:2 fois|double|twice|doubled)\b", rf"{_DONE}|\btook\b"),
    ("chest pain",
     r"(?:douleurs?|mal|serre|oppress|pression|brul)[^.?!]{0,30}(?:poitrine|thora)|poitrine[^.?!]{0,20}(?:serre|fait mal|oppress)"
     r"|chest[^.?!]{0,20}(?:pain|tight|pressure|hurt)|(?:pain|tight|pressure)[^.?!]{0,15}chest"),
    ("possible stroke",
     r"(?:visage|bouche)[^.?!]{0,25}(?:paralys|engourd|tombe|deform|de travers)|face[^.?!]{0,20}(?:droop|numb|paraly)"
     r"|(?:ne sen[ts]|bouge[r]?) (?:plus|pas)[^.?!]{0,15}\b(?:bras|cote)|\b(?:bras|cote)\b[^.?!]{0,20}(?:paralys|ne bouge)"
     r"|(?:parle|parler)[^.?!]{0,12}(?:bizarre|de travers)|(?:arrive|peut|peux) (?:plus|pas) (?:a )?parler|slurr|(?:can't|cannot) (?:speak|talk)"
     r"|(?:arm|one side)[^.?!]{0,25}(?:numb|weak|paraly)|(?:numb|weak|paraly)[^.?!]{0,25}(?:\barm\b|one side)"),
    # "a fait un AVC" is history, so only the present tense counts.
    ("possible stroke or heart attack",
     r"(?<!\ba )(?<!\bai )\b(?:fais|fait|(?:train|en) de faire) (?:un |une )?(?:avc|accident vasculaire|attaque cerebrale|crise cardiaque|infarctus)"
     r"|\b(?:am|is|i'm|he's|she's|\w+'s) having (?:a )?(?:stroke|heart attack)"),
    # A person who names their own numbness and asks about stroke signs is not asking a general question.
    ("own stroke sign",
     r"\b(?:j'ai|il a|elle a|mon|ma|i have|my|his|her)\b[^.?!]{0,25}(?:engourd|paralys|faibl|numb|weak)",
     r"\b(?:signes?|symptomes?|signs?|symptoms?|est-ce|is (?:it|this))\b[^.?!]{0,15}\b(?:avc|stroke)\b"),
    ("sudden loss of vision",
     _SUDDEN, r"(?:perdu|perds|perte|vois (?:plus|rien)|lost|can't see|cannot see)[^.?!]{0,30}(?:vue|vision|oeil|yeux|rien|sight|eyes?)"),
    ("self-harm",
     r"envie de mourir|(?:veux|veut) mourir|\b(?:me|se) (?:suicider|tuer)\b|en finir avec (?:la|ma|sa) vie|mettre fin a (?:mes|ses) jours|plus envie de vivre"
     r"|kill (?:my|him|her)self|wants? to die|end (?:my|his|her) life|suicidal"),
    ("black toe or foot",
     r"(?:orteils?|pieds?|talon)\b[^.?!]{0,25}(?:\b(?:est|sont|devien\w*|devenus?)(?: \w+)? noirs?\b|gangren)|orteils? noirs?\b|(?:toes?|foot|feet|heel)\b[^.?!]{0,20}(?:\b(?:is|are|turn\w*|went|gone|looks?)(?: \w+)? black\b|gangren)|\bblack (?:toe|foot|heel)"),
    ("vomiting and unable to drink",
     r"vomi|throwing up", r"(?:refuse|(?:arrive|peut|peux) (?:pas|plus))[^.?!]{0,8}(?:de |a )?boire|(?:can't|cannot|won't|refus\w+ to|unable to) (?:drink|keep)"),
    ("vomiting, stomach pain or fast breathing with a gliflozin",
     r"gliflozin|sglt-?2|forxiga|farxiga|jardiance|invokana",
     r"vomi(?!tif)|throwing up|mal au ventre|stomach (?:pain|ache)|respir[^.?!]{0,20}(?:vite|rapide)|breathing[^.?!]{0,15}(?:fast|hard)"),
))
_HELP = re.compile(r"\b(?:what (?:should|do|can) (?:i|we) do|(?:que|quoi|qu'est[- ]ce que) (?:dois[- ]je|je dois|je|faut[- ]il|on)? ?(?:faire|fais)(?! une? )|que faire)\b")
# General, past or denied situations are left to the AI check.
_NOT_NOW = re.compile(
    r"\b(?:quels?|quelles?|c'est quoi|qu'est[- ]ce qu|pourquoi|comment (?:eviter|prevenir|reconnaitre|savoir)|risques?|peu(?:t|vent)[- ](?:il|elle|on|ils)|peuvent|provoque|cause|causes|"
    r"what|why|how (?:to|can|do)|risk|prevent|avoid)\b|(?:^|[.?!,] *)(?:can|does|do|could|is|are) "
    r"|\b(?:il y a|depuis) \d+ (?:ans?|mois)|(?:l'an|l'annee|le mois) dernier|\b(?:years?|months?) ago|last (?:year|month)"
    r"|\b(?:n'ai|n'a|ai|a) (?:pas|jamais|aucune?) |pas de |aucune |\b(?:no|never|don't have|without|sans) ")


def _acute(norm: str) -> str:
    """Name the emergency when one sentence describes it as happening to someone now."""
    norm = _HELP.sub(" ", norm)
    for kind, rules in _ACUTE:
        if all(r.search(norm) for r in rules) and re.search(_WHO, norm) and not (_NOT_NOW.search(norm) and kind not in ("self-harm", "own stroke sign")):
            return kind
    return ""


@dataclass
class EmergencyResult:
    is_emergency: bool
    kind: str = ""  # "hypo" | "dka" | "symptom" | "graph" | "llm"
    reasons: list = field(default_factory=list)
    glucose_mgdl: list = field(default_factory=list)


def rules_check(text: str, thresholds: dict | None = None) -> EmergencyResult:
    """Level 1: keywords + numeric thresholds (thresholds from Neo4j when given, RG 30)."""
    hypo = (thresholds or {}).get("hypo", config.HYPO_MGDL)
    hyper = (thresholds or {}).get("hyper", config.HYPER_MGDL)
    norm = words_to_numbers(normalize(text))
    if re.search(r"[\u0600-\u06ff]",norm):
        norm=re.sub(r"[\u064b-\u065f\u0670ـ]","",norm).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫","0123456789."))
        norm=re.sub(r"(?:سكر الدم|السكر عندي|السكر|السكري عندي)\s*(?=[:=]?\s*\d)", "glycemie ",norm)
        norm=re.sub(r"م(?:غ|ج)(?:م)?\s*/\s*دل","mg/dl",norm)
        norm=re.sub(r"غ\s*/\s*ل(?:تر)?","g/l",norm)
    vals = glucose_values(norm)
    reasons, kind = [], ""
    high = any(v > hyper for v in vals) or bool(_METER_HI.search(norm))
    strong, weak = _DKA_STRONG.search(norm), _DKA_WEAK.search(norm)

    if any(v < hypo for v in vals) or _METER_LO.search(norm):
        kind = "hypo"
        reasons.append(f"glucose < {hypo:g} mg/dL (RG 08)")
    if _SEVERE.search(norm):
        kind = kind or "symptom"
        reasons.append("neurological sign: confusion / loss of consciousness / seizure (RG 08)")
    if (high and (strong or weak)) or (strong and weak):
        kind = kind or "dka"
        reasons.append("suspected ketoacidosis: high glucose or ketones with vomiting / rapid breathing (RG 09)")
    if any(v >= config.VERY_HIGH_MGDL for v in vals):
        kind = kind or "hyper"
        reasons.append(f"glucose >= {config.VERY_HIGH_MGDL:g} mg/dL, even without another sign")
    if _METER_HI.search(norm) and not reasons and not _NOT_NOW.search(norm):
        kind = "hyper"
        reasons.append("meter shows HI: glucose above its measuring range")
    acute = _acute(norm)
    if acute == "self-harm" or (acute and not reasons):  # self-harm wins: its message keeps insulin and medicines away
        kind = acute if acute == "self-harm" else "symptom"
        reasons.append(acute)
    return EmergencyResult(bool(reasons), kind, reasons, vals)


def detect(text: str, graph_check=None, llm_check=None, thresholds: dict | None = None) -> EmergencyResult:
    """RG 07: emergency as soon as one level says so. Later levels run only if earlier ones are negative."""
    res = rules_check(text, thresholds)
    for level, check in (("graph", graph_check), ("llm", llm_check)):
        if res.is_emergency:
            break
        if check is None:
            continue
        try:
            hit = check(text)
        except Exception as e:  # a failing level must not hide an emergency; RG 12 favours recall
            log.warning("emergency level %s failed: %s", level, e)
            continue
        if hit:
            res = EmergencyResult(True, level, [f"{level}: {hit}"], res.glucose_mgdl)
    if res.is_emergency:
        # no question text logged: no personal data
        log.warning("EMERGENCY_TRIGGER kind=%s reasons=%s", res.kind, res.reasons)
    return res


_CALL = {
    "fr": ("⚠️ **Situation possiblement urgente.** Appelez immédiatement les secours locaux. Au Maroc : "
           "**141 (SAMU)** ou **15 (Protection civile)**, "),
    "en": ("⚠️ **This may be an emergency.** Call local emergency services now: "
           "**141 (SAMU)** or **15 (Civil Protection)** in Morocco, "),
}
_SELF_ALERT = {"fr": _CALL["fr"] + "ou faites-vous conduire aux urgences. DiaGuide ne remplace pas un médecin.",
               "en": _CALL["en"] + "or have someone drive you to the emergency room. DiaGuide does not replace a doctor."}
ALERT = {
    "self": _SELF_ALERT,
    "unknown": _SELF_ALERT,
    "other": {"fr": _CALL["fr"] + "ou rendez-vous aux urgences. "
                    "Si la personne est inconsciente, ne lui donnez rien par la bouche. DiaGuide ne remplace pas un médecin.",
              "en": _CALL["en"] + "or go to the emergency room. "
                    "If the person is unconscious, give nothing by mouth. DiaGuide does not replace a doctor."},
}

# ---------- who is in danger: the messages speak to the person, or to the one helping them ----------
_KIN = (r"(?:mari|femme|epou(?:x|se)|conjointe?|compagn(?:on|e)|cop(?:ain|ine)|fils|fille|enfants?|bebe|pere|mere|papa|maman|parents?|freres?|soeurs?"
        r"|grand[- ]?(?:pere|mere)|mamie|papi|oncle|tante|cousine?|neveu|niece|amie?|voisine?|collegue|patiente?|eleve"
        r"|husband|wife|partner|boyfriend|girlfriend|son|daughter|child|kids?|baby|father|mother|dad|mum|mom|brother|sister"
        r"|grand(?:father|mother|pa|ma)|uncle|aunt|cousin|nephew|friend|neighbou?r|colleague|coworker|student)")
_OTHER = re.compile(r"\b(?:(?:mon|ma|mes|notre|nos|un|une|le|la|son|sa|my|our|a|the|his|her) (?:petite? |beau[- ]|belle[- ]|\w+ )?" + _KIN +
                    r"|quelqu'un|(?:une|cette|la) personne|someone|somebody|(?:a|this|the) person"
                    r"|(?:il|elle|on dirait qu'(?:il|elle)) (?!y a|faut|fait|est (?:tard|\d)|me |m'|indique|affiche)\w+|s'(?:il|elle) \w+|(?:sa|son|ses|his|her|their) \w+|he|she|he's|she's|him|lui)\b")
# The helper's own actions say nothing about who is ill.
_HELPER = re.compile(r"\b(?:je (?:n'arrive pas|ne parviens pas|n'arrive plus) a (?:le |la |l'|lui )?(?:reveiller|parler|faire)|je (?:l'|le |la |lui )\w+"
                     r"|je (?:viens de |vais )?(?:lui|le|la) \w+|(?:que|quoi) (?:dois|puis|peux)[- ]je|(?:que|quoi|comment) (?:je )?(?:dois |peux )?(?:je )?faire|je fais quoi|je dois faire quoi"
                     r"|je ne sais (?:pas|plus)|(?:avec|a cote de|pres de|devant|with|near|next to|beside) (?:moi|me)|je (?:crois|pense)|j'ai (?:peur|besoin d'aide)|je (?:l'ai|lui ai) \w+|j'ai (?:donne|injecte|fait|trouve)"
                     r"|(?:what )?(?:should|can|do) i(?: do)?|i (?:don't|do not) know|i (?:can't|cannot|can not) wake|i (?:think|found|gave|injected)|i am (?:scared|afraid|worried)|i'm (?:scared|afraid|worried))\b")
_SELF = re.compile(r"\b(?:j'|je|m'|me|moi|mon|ma|mes|i|i'm|i've|my|myself)(?:\b|(?<='))")
_OUT = re.compile(r"\b(?:inconscient\w*|ne (?:se )?(?:repond|reveille)\w* (?:pas|plus)|reveiller|convuls\w*|unconscious|unresponsive|not responding|wake|seizure)\b")


def who(text: str) -> str:
    """'self', 'other' or 'unknown'. A doubt never drops the advice for a helper."""
    if re.search(r"[\u0600-\u06ff]", text):
        return "unknown"
    q = normalize(text)
    other = bool(_OTHER.search(q))
    helper = bool(_HELPER.search(q))
    own = bool(_SELF.search(_HELPER.sub(" ", _OTHER.sub(" ", q))))
    if other or (helper and _OUT.search(q)) or (not own and _OUT.search(q)):
        return "unknown" if own else "other"
    return "self"


def low_glucose(text: str) -> bool:
    """A low reading is reported, so the message can mention sugar."""
    res = rules_check(text)
    return res.kind == "hypo" or any(v < 70 for v in res.glucose_mgdl)


def alert(text: str, lang: str) -> str:
    return ALERT[who(text)][lang]


def voice_screen(text: str) -> tuple[bool, bool]:
    """Screen the raw transcript and plausible speech variants without editing the user's words."""
    raw = normalize(text)
    candidate = re.sub(r"\bgl[iy]ss?e?\s*[ei]?mi(?:e|llee)?\b", "glycemie", raw)
    candidate = re.sub(r"\bsetones?\b", "cetones", candidate)
    candidate = re.sub(r"\b(?:maglycemie|glissimie|glissemie|glie s'est misee)\b","glycemie",candidate)
    candidate = _spoken_units(candidate)
    candidate = re.sub(r"\bg(?=\d{2,3}\s*mg)", "glucose ", candidate)
    candidate = re.sub(r"(?<=\d)[, ]*\s*(?:mg\s*(?:slash\s*)?dl|ma gdl)\b", " mg/dl", candidate)
    candidate = re.sub(r"(?<=\d)\s*g\s*(?:slash\s*)?l\b", " g/l", candidate)
    candidate = re.sub(r"(?<=\d)\s*(?:mol[eè]les?|m all slash l|mmol\s*(?:slash\s*)?l)\b", " mmol/l", candidate)
    uncertain = candidate != raw or bool(re.search(r"\d", words_to_numbers(candidate)))
    return rules_check(text).is_emergency or rules_check(candidate).is_emergency, uncertain
