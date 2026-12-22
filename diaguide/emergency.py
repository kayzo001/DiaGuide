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
    text = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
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
_DKA_STRONG = re.compile(r"ceton|keton|acetone|haleine[^.?!]{0,30}fruit|fruity breath|breath[^.?!]{0,20}fruit")
_DKA_WEAK = re.compile("|".join([
    r"vomi", r"respir[^.?!]{0,20}(?:vite|rapide)", r"(?:breathing|breathe|breath)[^.?!]{0,15}(?:fast|rapid|quick|hard)",
    r"(?:rapid|fast|deep) breathing", r"mal au ventre", r"douleurs? abdominal", r"abdominal pain", r"stomach (?:pain|ache)",
]))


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


ALERT = {
    "fr": ("⚠️ **Situation possiblement urgente.** Appelez immédiatement les secours locaux. Au Maroc : "
           "**141 (SAMU)** ou **15 (Protection civile)**, ou rendez-vous aux urgences. "
           "Si la personne est inconsciente, ne lui donnez rien par la bouche. DiaGuide ne remplace pas un médecin."),
    "en": ("⚠️ **This may be an emergency.** Call local emergency services now: "
           "**141 (SAMU)** or **15 (Civil Protection)** in Morocco, or go to the emergency room. "
           "If the person is unconscious, give nothing by mouth. DiaGuide does not replace a doctor."),
}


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
