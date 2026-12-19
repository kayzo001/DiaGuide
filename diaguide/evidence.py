"""Bilingual lexical search and query-focused context for the guarded pipeline."""
import re
from .emergency import normalize
from .store import tokenize
from . import terminology, clinical_scope

# Search terms only. Never used for the safety classifier or answer text.
_GROUPS = """
hba1c a1c hemoglobine_glyquee glycated_hemoglobin
egfr dfge estimated_glomerular_filtration_rate debit_de_filtration_glomerulaire_estime
uacr urine_albumin_to_creatinine_ratio rapport_albuminurie_creatininurie
gfr dfg glomerular_filtration_rate debit_de_filtration_glomerulaire
glycemie blood_glucose blood_sugar
hypoglycemie hypoglycemia hypoglycaemia low_blood_glucose low_blood_sugar
hyperglycemie hyperglycemia hyperglycaemia high_blood_glucose high_blood_sugar
insuline insulin
insulinoresistance insulin_resistance resistance_a_l_insuline
metformine metformin
pied pieds foot feet
yeux oeil vision eye eyes
retinopathie retinopathy
reins rein renal renale kidney kidneys
nephropathie nephropathy
nerf nerfs nerve nerves
circulation_sanguine circulation blood_flow
endommager endommage lesions damage damages
neuropathie neuropathy
coeur cardiaque heart
acidocetose ketoacidosis dka
cetones ketones
alimentation nutrition eating diet
exercice exercise activite_physique physical_activity
jeune fasting
grossesse pregnancy
gestationnel gestational
prediabete prediabetes
symptomes symptoms signes signs
risque risques risk risks
depistage screening
prevenir prevention prevent
traitement traitements treatment treatments
medicaments medicament medication medicines
effets_secondaires effets_indesirables side_effects
"""
_GROUPS = [tuple(t.replace("_"," ") for t in row.split()) for row in _GROUPS.strip().splitlines()]
_FILLER = set("diabete diabetes diabetique diabetic comment pourquoi sert expliquer explique moi peux tu dire fait faire avoir chez about tell explain please people person affect affects affecte affecter affectent affect impact abime pendant peut peuvent pourrait".split())


def words(text):
    return " " + " ".join(re.findall(r"\w+",normalize(text))) + " "


def concepts(question):
    q=words(question)
    groups=[]
    covered=set()
    for concept in sorted(terminology.mentions(question)):
        aliases=terminology.TERMS[concept]
        if aliases in _GROUPS or concept in ("insuline","metformine"):
            continue
        groups.append(tuple(dict.fromkeys(words(t).strip() for t in aliases)))
        for term in groups[-1]:
            if " "+term+" " in q:
                covered.update(term.split())
    for aliases in clinical_scope.CONDITIONS.values():
        group=tuple(words(t).strip() for t in aliases)
        if not any(" "+t+" " in q for t in group) or set(group).intersection({"hypoglycemia","pregnancy","fasting"}):
            continue
        groups.append(group)
        for term in group:
            if " "+term+" " in q:
                covered.update(term.split())
    for group in _GROUPS:
        matches=[t for t in group if " "+t+" " in q]
        if matches:
            groups.append(group)
            covered.update(" ".join(matches).split())
    for term in dict.fromkeys(tokenize(question)):
        if term not in covered and term not in _FILLER:
            groups.append((term,))
    return groups


def expanded(groups):
    return " ".join(dict.fromkeys(term for group in groups if len(group)>1 for term in group))


def coverage(text,groups):
    value=words(text)
    return sum(any(" "+term+" " in value for term in group) for group in groups)/max(1,len(groups))


def sections(text):
    return [s.strip() for s in re.split(r"\n\s*\n",text) if s.strip()]


def relevance(p,groups):
    text=p.get("texte","")
    # Prefer documents that address the question in a heading or a single
    # paragraph over long documents with incidental mentions far apart.
    scores=[coverage(p["metadata"].get("titre",""),groups)*0.65]
    for block in sections(text):
        bonus=0.3 if block.rstrip("* ").endswith("?") and not block.startswith("-") else 0
        scores.append(coverage(block,groups)*(1+bonus))
    return max(scores)


def focus(passages,question):
    """Use contiguous paragraphs without cutting sentences or removing qualifiers.
    Keep the full original passages for verification and citation display.
    """
    groups=concepts(question)
    if not groups:
        return passages
    out=[]
    for p in passages:
        blocks=sections(p["texte"])
        if len(blocks)<3 or len(p["texte"])<700:
            out.append(p)
            continue
        scores=[coverage(b,groups)*(1.25 if not b.startswith("-") and b.rstrip("* ").endswith("?") else 1) for b in blocks]
        if not max(scores):
            out.append(p)
            continue
        i=scores.index(max(scores))
        lo=i if blocks[i].rstrip("* ").endswith("?") else max(0,i-1)
        # Keep the whole chunk when shortening may separate clinical conditions.
        if re.search(r"\b(?:except\w*|unless|contraindic\w*|however|caution|warning|sauf|cependant|contre-indic\w*|precaution\w*|attention|pregnan\w*|grossesse)\b",normalize(p["texte"])):
            out.append(p)
            continue
        hi=min(len(blocks),i+2)
        # Keep a list together. Avoid showing only the start of a list of exceptions.
        while hi<len(blocks) and (len("\n\n".join(blocks[lo:hi]))<480 or
                                  blocks[hi].startswith(("- ","• ")) or blocks[hi-1].endswith(":")):
            hi+=1
        while lo and blocks[lo].startswith(("- ","• ")):
            lo-=1
        out.append(dict(p,texte="\n\n".join(blocks[lo:hi])))
    return out


_SENSITIVE = re.compile(
    r"\b(?:dose\w*|mg|mmol|medicament\w*|insulin\w*|traitement\w*|treatment\w*|"
    r"prescri\w*|metform\w*|pregnan\w*|grossesse|enceinte\w*|gestation\w*|"
    r"enfant\w*|child\w*|adolescen\w*|contre.indication\w*|contraindic\w*|"
    r"sauf|sans|except\w*|without|risque\w*|risk\w*|compare\w*|differen\w*|versus|ou|or)\b|\d"
)


def prompt_passages(passages,question):
    """Keep source identity together with every excerpt. Narrow only when
    two or more search concepts are covered with no lost matched concepts."""
    focused=focus(passages,question)
    groups=concepts(question)
    pairs=list(zip(passages,focused))
    # A diabetes type is a topic, never a dosing or measurement value.
    # Keep the full evidence set for other numbers and clinical restrictions.
    normalized=normalize(question)
    typed=re.search(r"\btype ([12])\b(?![.,]\d)",normalized)
    screened=re.sub(r"\btype [12]\b(?![.,]\d)","",normalized)
    if len(pairs)<3 or len(groups)<2 or _SENSITIVE.search(screened):
        return pairs

    def matches(p):
        text=words(p["texte"])
        return {i for i,g in enumerate(groups) if any(" "+t+" " in text for t in g)}

    hits=[matches(p) for p in focused]
    available=set().union(*hits)
    if len(available)<2 or len(available)<0.7*len(groups):
        return pairs
    best=max(range(len(hits)),key=lambda i:len(hits[i]))
    if len(hits[best])<2:
        return pairs
    chosen=[best]
    covered=hits[best].copy()
    while covered!=available or len(chosen)<2:
        remaining=[i for i in range(len(hits)) if i not in chosen]
        nxt=max(remaining,key=lambda i:(len(hits[i]-covered),len(hits[i]),-i))
        chosen.append(nxt)
        covered.update(hits[nxt])
    for i,p in enumerate(focused):
        if i not in chosen and hits[i] and re.search(
            r"\b(?:unless|except\w*|contraindic\w*|sauf|cependant|contre-indic\w*|warning|precaution\w*)\b",
            normalize(p["texte"])):
            chosen.append(i)
    if typed:
        subtype=rf"\btype {typed[1]}\b"
        if not any(re.search(subtype, normalize(focused[i]["texte"])) for i in chosen):
            return pairs
        if any(re.search(r"\btype [12]\b",normalize(p["texte"])) and
               not re.search(subtype,normalize(p["texte"])) for p in focused):
            return pairs
    return [pairs[i] for i in chosen]


# Extra lexical cues for ranking explanations within already retrieved sources.
# They never change the question or become claims in the answer.
_CUES = (
    ("lesion", "lesions", "plaie", "plaies", "blessure", "wound", "wounds", "sore", "sores", "injury"),
    ("cicatrisation", "cicatriser", "cicatrisent", "guerison", "heal", "healing", "heals"),
    ("inapercu", "inapercue", "unnoticed", "asymptomatique", "no symptoms",
     "do not have symptoms", "sans symptomes", "not feel", "lose feeling", "insensitive", "insensibilite"),
    ("vaisseaux", "vessels", "vasculaire", "vascular"),
    ("filtrer", "filtration", "filter", "filtering"),
    ("douleur", "douleurs", "pain", "painful"),
    ("infection", "infections", "infected", "infectee"),
)
_LINKERS = set("why can could might does go person personne passer elle elles ils il peut how quels".split())
_EXCEPTION = re.compile(
    r"\b(?:unless|except\w*|contraind\w*|sauf|cependant|contre.indic\w*|warning|caution|"
    r"precaution\w*|however|attention|pregnan\w*|grossesse|only if|seulement si)\b"
)
_LIMIT = re.compile(
    r"\b(?:"
    r"should|must|recommand\w*|recommend\w*|avoid|eviter|doit|doivent|(?<!know )if|si|"
    r"treatment|traitement|prescri\w*|dos\w*|en cas de)\b|[<>≤≥]"
)
_SPECIAL = re.compile(
    r"\b(?:age\w*|adult\w*|elderly|older|je|mon|mes|ma|my|i|nous|our|"
    r"diagnos\w*|depist\w*|screen\w*|emergen\w*|urgen\w*|guideline\w*|"
    r"seuil\w*|threshold\w*|dosage\w*|dialys\w*|fasting|jeune|ramadan|"
    r"contradi\w*|conflit\w*|conflict\w*|conseill\w*|but|mais|not|pas|jamais|never|when|quand|during|pendant|type)\b"
)


def reasoning_pairs(passages, question, baseline):
    """Choose complete explanatory paragraphs. None keeps the usual prompt."""
    q = normalize(question)
    if (not re.match(r"^(?:pourquoi|comment|how|why|explain|explique)\b", q)
            or _SENSITIVE.search(q) or _LIMIT.search(q) or _SPECIAL.search(q) or _EXCEPTION.search(q)
            or terminology.mentions(question) or len(passages) < 2):
        return None
    groups = []
    query_words = words(q)
    for group in concepts(question):
        if len(group) == 1 and group[0] in _LINKERS:
            continue
        cues = next((c for c in _CUES if any(" "+t+" " in query_words for t in set(group).intersection(c))), ())
        groups.append(set(group).union(cues))
    if len(groups) < 2:
        return None

    def hits(block):
        text = words(block)
        return {i for i, terms in enumerate(groups) if any(" "+t+" " in text for t in terms)}

    candidates = []
    needed = set()
    for p in passages:
        blocks = sections(re.sub(r"(?<=[a-z]) *\n\s*\n(?=[a-z])", " ", p["texte"]))
        found = hits(p["texte"])
        needed.update(found)
        if not found:
            continue
        # Retain qualifying passages intact, even if another document scores higher.
        protected = bool(_EXCEPTION.search(normalize(p["texte"])))
        if protected:
            candidates.append((p, p, found, True))
            continue
        paragraphs = []
        covered = set()
        for i, block in enumerate(blocks):
            matched = hits(block)
            if (not matched or not block.endswith((".", "!")) or _LIMIT.search(normalize(block)) or
                    block.startswith(("-", "•", "*", "#")) or not block[0].isupper() or
                    (i and blocks[i-1].endswith(":"))):
                continue
            paragraphs.append((i, matched))
        chosen = []
        while paragraphs and covered != found:
            i, matched = max(paragraphs, key=lambda item: (len(item[1]-covered), len(item[1])))
            if matched <= covered:
                break
            chosen.append(i)
            covered.update(matched)
        if covered:
            excerpt = "\n\n[…]\n\n".join(blocks[i] for i in sorted(chosen))
            candidates.append((p, dict(p, texte=excerpt), covered, False))

    if len(candidates) < 2 or len(needed) < max(2, len(groups)*0.6):
        return None
    chosen, covered = [], set()
    while candidates and (needed != covered or len(chosen) < 2):
        best = max(candidates, key=lambda item: (len(item[2]-covered), len(item[2])))
        if len(best[2]) < 2 or (len(chosen) >= 2 and best[2] <= covered):
            return None
        chosen.append(best)
        candidates.remove(best)
        covered.update(best[2])
    chosen.extend(item for item in candidates if item[3])
    if covered != needed or len(chosen) > 3:
        return None
    if sum(len(item[1]["texte"]) for item in chosen) > 0.8 * sum(len(t["texte"]) for _, t in baseline):
        return None
    return [(p, excerpt) for p, excerpt, _, _ in chosen]


def headings(p):
    for block in sections(p["texte"]):
        title=block.strip("# *")
        if title.endswith("?") and len(title)<145 and not title.startswith("-"):
            yield title


def heading_hits(kb,groups,k):
    # Index rebuilt with the active corpus on document removal.
    if not groups:
        return []
    ranked=[]
    for cid,labels in kb.search_labels.items():
        score=max((coverage(label,groups)*weight for label,weight in labels),default=0.)
        if score>=0.45:
            ranked.append((cid,score))
    return sorted(ranked,key=lambda item:-item[1])[:k]


def definition(question,passages):
    """Only exact, impersonal definition headings with a direct declarative answer."""
    q=normalize(question).strip(" ?.!")
    match=re.fullmatch(r"what is (?:the )?([a-z0-9 -]{2,60})",q)
    if not match or re.search(r"\b(my|me|i|you|your|should|dose|dosage|best|recommended|treatment)\b",q):
        return None
    subject=match[1]
    for p in passages:
        if p["metadata"].get("langue")!="en":
            continue
        blocks=sections(p["texte"])
        for title,body in zip(blocks,blocks[1:]):
            if normalize(title.strip("# *?"))!=q:
                continue
            sentence=re.split(r"(?<=\.)\s+",body)[0]
            if (not sentence.endswith(".") or not 30<=len(sentence)<=360 or
                re.search(r"[<>\[\]*]|\b(should|must|take|inject|dose|unless|except|mg|units)\b",sentence,re.I)):
                continue
            if re.match(r"(?:the )?"+re.escape(subject)+r" (?:is (?:a |an |the )|occurs when )",normalize(sentence)):
                return p,sentence
    return None
