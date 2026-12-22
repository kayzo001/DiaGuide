"""Narrow educational questions about risk. No individualized treatment requests."""
import re

from .emergency import normalize

_PAIR = ("ADA_SOC26_S6", "7786602354c7f1ef4475962e1dd43aed90a990bbe8dfb79b263b5fb9c925a97b")
_ALCOHOL = ("NIDDK_EATING", "713a13bfe64e057666938ed6c341fc5e470da9ab3ffb907b21a9b8a452d8e505")
_FASTING = ("NIDDK_HYPO_EN", "bdb1ad78ca79fa93a66975a08dad5bcb6f77eaa5db32fd4e287b3f7076d13def")
_SULF = r"(?:sulfamides hypoglycemiants|sulfonylurees)"
_PAIR_FR = rf"(?:l'insuline et les {_SULF}|les {_SULF} et l'insuline)"
_PAIR_EN = r"(?:insulin and sulfonylureas|sulfonylureas and insulin)"


def sources(question, lang):
    q = " ".join(normalize(question).strip(" .?!").split())
    if lang == "fr":
        pair = rf"(?:quel est le risque d'hypoglycemie avec {_PAIR_FR}|comment {_PAIR_FR} affectent-ils le risque d'hypoglycemie)"
        drink = r"comment l'alcool (?:affecte|influence)(?:-t-il)? la glycemie (?:sous |avec l')insuline( a jeun)?"
    elif lang == "en":
        pair = rf"(?:what is the risk of hypoglycemia with {_PAIR_EN}|how do {_PAIR_EN} affect (?:the )?risk of hypoglycemia)"
        drink = r"how (?:does|can) alcohol affect blood (?:glucose|sugar) (?:with|on) insulin( on an empty stomach| while fasting)?"
    else:
        return None
    if re.fullmatch(pair, q):
        return [_PAIR]
    match = re.fullmatch(drink, q)
    if match:
        return [_ALCOHOL, _FASTING] if match[1] else [_ALCOHOL]


def instruction(plan):
    if plan == [_PAIR]:
        return (" One sentence about the combined risk only. Name both drug classes together,"
                " the direction of risk and hypoglycemia. In French use sulfamides hypoglycémiants.")
    prompt = (" Describe general risk only. Use one short sentence per source in order."
              " In claim 1 mention alcohol, insulin and possible hypoglycemia. Do not suggest actions.")
    if len(plan)==2:
        prompt += (" Use the original complete sentence from each English source verbatim."
                   " Mention food only in claim 2. Never mix conditions between claims.")
    return prompt


def covers(plan, lang, lines, *, ordered=True):
    if len(lines) != len(plan):
        return False
    for i, line in enumerate(lines, 1):
        text = normalize(line)
        if ((ordered and re.findall(r"\[(\d+)\]", line) != [str(i)])
                or re.search(r"\b(?:no|not|never|always|must|should|stop|avoid|adjust|dose\w*|safe|"
                             r"doit|devez|faut|arreter|eviter|ajuster|jamais|aucun|toujours|sans risque|"
                             r"inject\w*|units?|unites?|mg|ml|prescri\w*|start|change|switch|double\w*|"
                             r"prenez|augmentez|diminuez|arretez|modifi\w*|commencez)\b",text)
                or re.search(r"\d",re.sub(r"\[\d+\]","",text))):
            return False
    first = normalize(lines[0])
    if lang=="fr" and not (re.search(r"\binsuline\b",first) and "hypoglycemie" in first):
        return False
    if lang=="en" and not (re.search(r"\binsulin\b",first) and "hypoglycemia" in first):
        return False
    if not (re.search(r"\binsuline?\b",first) and re.search(r"\bhypoglycemi[ae]\b",first)
            and not re.search(r"\b(?:pas|diminu\w*|reduit\w*|reduc\w*|decreas\w*|prevent\w*)\b",first)):
        return False
    if plan == [_PAIR]:
        return bool(re.search(_SULF if lang=="fr" else r"\bsulfonylureas\b",first)
                    and re.search(r"\b(?:augment\w*|accroit\w*)\b" if lang=="fr" else r"\b(?:increas\w*|rais\w*|higher)\b",first)
                    and re.search(r"\brisques?\b" if lang=="fr" else r"\brisks?\b",first))
    if not (re.search(r"\balco(?:h)?ol\b",first) and re.search(r"\b(?:can|may|could|peut|pourrait)\b",first)):
        return False
    if re.search(r"jeun|mang|repas|food|eaten|fasting|empty stomach|eating",first):
        return False
    if len(plan)==1:
        return True
    second = normalize(lines[1])
    if re.search(r"insulin|hypoglycem|medicin|medicament",second):
        return False
    return bool(re.search(r"jeun|sans (?:avoir )?mang|pas mange|fasting|empty stomach|without (?:food|eating)|haven't eaten",second)
                and re.search(r"glucose|glycemie|blood sugar",second)
                and re.search(r"harder|difficult|difficile|instab|perturb|compliqu",second))

