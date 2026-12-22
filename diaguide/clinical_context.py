"""Bounded source selection after normal retrieval, triage and classification."""
import hashlib
import re

from . import evidence
from .emergency import normalize

# Only grammatical connectors and general information requests may remain after
# concept recognition. Numbers, personal requests, negations and novel qualifiers
# must go through the regular full-context path.
_CONNECTORS = set("""what which are is the of and with in case for a an how does do can
    affect affects effect effects on influence why during about between explain
    quels quelles quel quelle sont est le la les des du de d l et en cas avec pour
    comment pourquoi un une sur lors au aux pendant dans peut peuvent il ils elle elles
    affecter affectent affecte influencer influencent influence effets effet lien entre
    expliquer explique risques risque risk risks impact links link relationship
    dangers danger precautions restrictions contre indications contraindications
    associated related linked to factors situations facteurs associes associe associees
    lies lie liees relation rapports usage use taking prise consommation consumption
    when combined together combines association associations""".split())
_TERMS = {
    "metformin": ("metformine","metformin"),
    "alcohol": ("alcohol abuse","abus d alcool","alcool","alcohol","excessive alcohol","alcool excessif"),
    "ckd": ("insuffisance renale","renal impairment","kidney impairment","chronic kidney disease",
            "maladie renale chronique","mrc","ckd","kidney disease","maladie renale",
            "impaired kidney function","reduced kidney function","fonction renale diminuee"),
    "liver": ("severe liver impairment","severe liver disease","insuffisance hepatique severe"),
    "respiratory": ("respiratory insufficiency","insuffisance respiratoire"),
    "cardiac": ("acute heart failure","insuffisance cardiaque aigue"),
    "history": ("history of lactic acidosis","antecedent d acidose lactique","antecedents d acidose lactique"),
}
# Each label localizes one entry of the WHO list. The complete list, including
# its heading, must still be present byte-for-byte at generation and verification.
_LABELS = {
    "ckd": ("la maladie rénale chronique avec un débit de filtration glomérulaire estimé inférieur à 30 mL/min/1,73 m²",
            "chronic kidney disease with an estimated filtration rate (eGFR) below 30 mL/min/1.73 m²"),
    "alcohol": ("l’abus d’alcool","alcohol abuse"),
    "liver": ("l’altération sévère de la fonction hépatique","severely reduced liver function"),
    "respiratory": ("l’insuffisance respiratoire","respiratory insufficiency"),
    "cardiac": ("l’insuffisance cardiaque aiguë","acute heart failure"),
    "history": ("un antécédent d’acidose lactique","a history of lactic acidosis"),
}
_WHO = "4f0dd3e5cff42afa816c077098b75c9b5b27d3365b9c54edd5555981b90a9cb0"
_EDU = {terms[0]:terms for terms in evidence._GROUPS if terms[0] in {
    "hta","glycemie","hypoglycemie","hyperglycemie","pied","yeux","reins","neuropathie",
    "circulation sanguine","nerf","coeur","alimentation","exercice","insuline","retinopathie",
    "insulinoresistance","albuminurie","hba1c","cicatrisation","nephropathie"}}
_EDU.update(diabetes=("diabetes","diabete"), cholesterol=("cholesterol",),
            damage=("endommager","endommagent","endommage","damage","damages","harm","abimer"),
            vessels=("blood vessels","vaisseaux sanguins"), sleep=("sleep","sommeil"),
            obesity=("obesity","obesite"), weight=("weight","poids"))
_EXCLUDE = re.compile(r"\b(?:unless|except|however|instead|children|pregnan\w*|avoid|emergency|dose\w*|"
                      r"should|must|stop|contraindic\w*|prescri\w*|taking less|take less|increase your|ask your)\b|\d")


def _parse(question, vocab):
    if re.search(r"[^a-z\s’'?!.,:\-]", normalize(question)) or re.search(r"\?\s*\w",question):
        return set()
    text = evidence.words(question)
    found = set()
    for term, key in sorted(((t,k) for k,terms in vocab.items() for t in terms),
                            key=lambda item: -len(item[0])):
        if " "+term+" " in text:
            found.add(key)
            text = text.replace(" "+term+" ", " ")
    return found if not set(text.split()) - _CONNECTORS else set()


def restriction(question, lang, active):
    keys = _parse(question, _TERMS)
    if (len(keys)<3 or "metformin" not in keys or lang not in ("en","fr")
            or re.search(r"\b(why|pourquoi|how much|when)\b",normalize(question))
            or re.search(r"\bindications\b",re.sub(r"contre[- ]indications","",normalize(question)))):
        return None
    for p in active.values():
        if p["metadata"].get("doc_id") != "WHO_HEARTS_D_EN":
            continue
        match = re.search(r"Metformin is contraindicated in:(?:\s*\n\s*- [^\n]+){6}",p["texte"])
        if not match or hashlib.sha256(match[0].strip().encode()).hexdigest()!=_WHO:
            continue
        labels = [v[int(lang=="en")] for k,v in _LABELS.items() if k in keys]
        if lang=="fr":
            answer = "Pour la metformine, le guide de l’OMS cite séparément parmi les contre-indications " + " et ".join(labels)
        else:
            answer = "The WHO guide lists separate contraindications to metformin including " + " and ".join(labels)
        return p, dict(p,texte=match[0].strip()), answer+" [1]."


def _covers(text, keys):
    words = evidence.words(text)
    return all(any(" "+term+" " in words for term in _EDU[k]) for k in keys)


def paragraph(question, passages):
    """Require a single intact public education paragraph, never a list fragment."""
    keys = _parse(question,_EDU)
    if (len(keys-{"damage","diabetes"})<2 or "insuline" in keys and "exercice" not in keys
            or re.search(r"\b(?:contraindications|contre|precautions|restrictions|danger\w*)\b",normalize(question))):
        return None
    matches = {}
    for p in passages:
        if not p["metadata"].get("doc_id","").startswith("NIDDK_"):
            continue
        for block in evidence.sections(p["texte"]):
            if (80<=len(block)<=650 and block[0].isupper() and block.endswith(".")
                    and not _EXCLUDE.search(normalize(block)) and _covers(block,keys)):
                matches[block] = p
    if len(matches)==1:
        block,p = next(iter(matches.items()))
        return p,dict(p,texte=block)


def quotation(question, lang, block):
    """Use complete English statements together. Drop only a leading monitoring
    instruction or a trailing reading link, never a medical exception."""
    if lang!="en":
        return None
    lines = re.split(r"(?<=\.)\s+",block)
    if lines[0].startswith("Check your blood glucose level ") and " if " not in lines[0]:
        lines = lines[1:]
    if lines and lines[-1].startswith("Learn more about "):
        lines.pop()
    if not 1<=len(lines)<=3:
        return None
    for line in lines:
        if (not re.match(r"(?:High |Low |Many people |People |Physical activity |When the |You are most likely |"
                         r"Diabetes |Over time, |Blood |Having |A lack of |Smoking |Too much )",line)
                or not line.endswith(".") or re.search(r"[:?!;\[\]]",line)):
            return None
    raw = "\n".join(line[:-1]+" [1]." for line in lines)
    return raw if supported(question,lang,raw,block) else None


def supported(question, lang, raw, block):
    keys = _parse(question,_EDU)
    text = normalize(raw)
    if not keys or not _covers(raw,keys) or _EXCLUDE.search(re.sub(r"\[1\]","",text)):
        return False
    if re.search(r"\b(can|may|could|might)\b",normalize(block)) and not re.search(
            r"\b(can|may|could|might|peut|peuvent|pourrait|pourraient)\b",text):
        return False
    for line in raw.splitlines():
        # Second person is permitted only in a complete, unmodified statement
        # from the source, never in generated advice or an imperative.
        if re.search(r"\b(?:you|vous)\b",normalize(line)):
            sentence = line.replace(" [1].",".")
            if not sentence.startswith("You are ") or sentence not in re.split(r"(?<=\.)\s+",block):
                return False
    if re.search(r"\b(?:never|always|not|no|aucun|jamais|pas|toujours|doit|faut|"
                 r"reduce your|adjust|ajust\w*|modifi\w*|arrete\w*|prenez|inject\w*|devez)\b",text):
        return False
    if "insuline" in keys and not re.search(r"hypoglyc|low blood (?:glucose|sugar)|glycemie basse", text):
        return False
    if "hours or days" in block and not re.search(r"hours or days|heures ou (?:des )?jours",text):
        return False
    return all(re.findall(r"\[(\d+)\]",line)==["1"] for line in raw.splitlines())

