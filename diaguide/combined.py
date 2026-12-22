"""Evidence plans for unqualified, multi-condition organ questions.

Only complete indexed sentences may be used. Neither answer text nor patient
queries are stored here. Every response still needs generation and verification.
"""
import hashlib
import re

from .emergency import normalize
from . import interaction

# Exact sentence fingerprints in the local public information sheets.
_SOURCES = {
    "obesity": ("NIDDK_HEART", "3f87d4c803be44faab9832585d53c16c86da89122d821e60ec4058716ec1c56d"),
    "cholesterol": ("NIDDK_HEART", "edaf4ee777fb23b2d331f39459b0d7d9c41cbd9b635fa42546bdd76b1cf609fc"),
    "diabetes": ("OMS_DIABETES_EN", "7c78a7361addd59ba9c3d9b8de7d18824fb6f54bf968761bd04d916e4bb0f96d"),
    "diabete": ("OMS_DIABETE_FR", "6353c00a446ed77146c004ae930c3fe2a1bbf15ab3881548ccc385c557e01c48"),
    "pressure": ("NIDDK_MANAGING", "6ce90c2f253f1d6cbe35f3a7d4c154e26a97ce2092979572099716c345691c51"),
    "glucose": ("NIDDK_WHAT_IS", "75d5cce450ecad214eca1021cd8d9f83f139983360164a7ad7149e6bc2737cbf"),
}
_CONDITIONS = {
    "obesity": r"obesity|obesite|overweight|surpoids",
    "cholesterol": r"cholesterol",
    "diabetes": r"diabetes", "diabete": r"diabete",
    "pressure": r"high blood pressure|hypertension(?: arterielle)?|pression arterielle elevee",
    "glucose": r"high blood (?:glucose|sugar)|hyperglycemie|glycemie elevee",
}
_ORGANS = {
    "heart": r"heart|coeur|cœur|cardiaques?|cardiovasculaires?|infarctus", "kidney": r"kidneys?|reins?",
    "eye": r"eyes?|yeux|oeil|œil", "foot": r"feet|foot|pieds?", "nerve": r"nerves?|nerfs?",
}
_EN = r"(diabetes|hypertension|high blood pressure|high blood sugar|high blood glucose|obesity|high cholesterol)"
_FR = r"(?:le |la |l')?(diabete|hypertension(?: arterielle)?|glycemie elevee|hyperglycemie|obesite|cholesterol eleve)"
_EN_TARGET = r"(?:the )?(?:heart|kidneys|eyes|feet|nerves)"
_FR_TARGET = r"(?:les |le )?(?:reins|yeux|pieds|nerfs|coeur|cœur)"
_PATTERNS = {
    "en": re.compile(rf"how (?:do|can) {_EN} and {_EN} (?:affect|damage|harm) "
                     rf"({_EN_TARGET}(?:(?:, |,? and ){_EN_TARGET}){{0,2}})"),
    "fr": re.compile(rf"comment {_FR} et {_FR} (?:affectent|touchent|endommagent|abiment)(?:-ils|-elles)? "
                     rf"({_FR_TARGET}(?:(?:, | et ){_FR_TARGET}){{0,2}})"),
}


def _hits(text, patterns):
    return {key for key, pattern in patterns.items()
            if re.search(rf"\b(?:{pattern})\b", normalize(text))}


def scope(question, lang):
    if lang not in _PATTERNS:
        return None
    q = " ".join(normalize(question).strip(" ?.!\n").split())
    match = _PATTERNS[lang].fullmatch(q)
    if not match:
        return None
    topics = sorted(_hits(q, _CONDITIONS), key=list(_SOURCES).index)
    organs = _hits(match[3], _ORGANS)
    if set(topics) & {"obesity","cholesterol"} and not set(topics) & {"diabetes","diabete","glucose"}:
        return None
    if len(topics) == 2 and organs:
        return topics, organs


def select(question, lang, active):
    plan = interaction.sources(question, lang)
    if plan:
        return matched_sentences(plan, active)
    parsed = scope(question, lang)
    if not parsed:
        return None
    topics, organs = parsed
    return matched_sentences((_SOURCES[t] for t in topics), active, organs)


def matched_sentences(sources, active, organs=frozenset()):
    pairs = []
    for doc, fingerprint in sources:
        for passage in active.values():
            if passage["metadata"].get("doc_id") != doc:
                continue
            sentences = re.split(r"(?<=\.)\s+|\n", passage["texte"])
            sentence = next((s.strip() for s in sentences
                             if hashlib.sha256(s.strip().encode()).hexdigest() == fingerprint), None)
            if sentence and organs <= _hits(sentence, _ORGANS):
                pairs.append((passage, dict(passage, texte=sentence)))
                break
        else:
            return None
    return pairs


def preserve_time(answer, excerpts):
    """Restore the source's introductory time qualifier when paraphrased away."""
    lines = answer.splitlines()
    for i, excerpt in enumerate(excerpts):
        prefix = re.match(r"^(Over time|Avec le temps), ", excerpt["texte"])
        if prefix and not re.search(r"\b(over time|avec le temps|au fil du temps|sur une longue période|sur la durée|à long terme)\b", lines[i], re.I):
            lines[i] = prefix[0] + lines[i][0].lower() + lines[i][1:]
    return "\n".join(lines)


def addresses(question, lang, answer):
    """Check the requested subjects even when generation used the full context."""
    parsed = scope(question, lang)
    if parsed:
        topics, organs = parsed
        if lang == "fr" and re.search(r"\b(?:heart|kidneys?|eyes?|high blood|diabetes|obesity|can|may|people)\b", normalize(answer)):
            return False
        return all(any(topic in _hits(line, _CONDITIONS) and organs <= _hits(line, _ORGANS)
                       for line in answer.splitlines()) for topic in topics)
    plan = interaction.sources(question, lang)
    if plan:
        return interaction.covers(plan, lang, answer.splitlines(), ordered=False)
    return True


def covers(question, lang, lines):
    """Reject missing, misattributed, mixed or overconfident statements."""
    plan = interaction.sources(question, lang)
    if plan:
        return interaction.covers(plan, lang, lines)
    parsed = scope(question, lang)
    if not parsed or len(lines) != 2:
        return False
    topics, organs = parsed
    modal = r"\b(can|may|could|might)\b" if lang=="en" else r"\b(peut|peuvent|pourrait|pourraient)\b"
    for n, (topic, line) in enumerate(zip(topics, lines), 1):
        q = normalize(line)
        if topic == "obesity" and not (re.search(r"\b(obesity|obesite)\b",q)
                                       and re.search(r"\b(risks?|chances?|risques?)\b",q)):
            return False
        if topic == "cholesterol" and (not re.search(r"accumul|buildup|build up|exces|eleve|high ",q)
                                       or not re.search(r"infarctus|crise cardiaque|heart attack",q)
                                       or re.search(r"\b(avc|stroke|cerebral)\b",q)):
            return False
        if (re.findall(r"\[(\d+)\]", line) != [str(n)]
                or _hits(q, _CONDITIONS) != {topic} or _hits(q, _ORGANS) != organs
                or not re.search(modal, q)
                or re.search(r"\b(never|not|no|jamais|pas|aucun|toujours|always|must|doit|dose|should)\b", q)):
            return False
    return True
