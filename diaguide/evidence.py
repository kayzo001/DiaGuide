"""Bilingual lexical search and query-focused context for the guarded pipeline."""
import re
from .emergency import normalize
from .store import tokenize
from . import terminology, clinical_scope

# Search terms only. Never used for the safety classifier or answer text.
_GROUPS = """
hba1c a1c hemoglobine_glyquee glycated_hemoglobin glycated_haemoglobin
mrc ckd maladie_renale_chronique chronic_kidney_disease
hta hypertension hypertension_arterielle high_blood_pressure
albuminurie albuminuria
polyurie polyuria urines_frequentes frequent_urination
polydipsie polydipsia soif_excessive excessive_thirst
paresthesies paresthesia paresthesias fourmillements tingling
cicatrisation guerison_des_plaies wound_healing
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
jeune jeuner fasting
grossesse enceinte pregnancy pregnant
gestationnel gestational
prediabete prediabetes
symptomes symptoms signes signs
risque risques risk risks
depistage screening
prevenir prevention prevent
proteger protege protegent protection protect benefit benefits
traitement traitements treatment treatments
medicaments medicament medication medicines
effets_secondaires effets_indesirables effet_secondaire effet_indesirable evenement_indesirable evenements_indesirables side_effects side_effect adverse_effects adverse_events risque_accru increased_risk
nausee nausees nauseous nausea vomissements gastrointestinal
rhume grippe maladie_intercurrente illness intercurrent_illness sick
diarrhee diarrhea diarrhoea troubles_digestifs gastrointestinal gastro_intestinal gastro_intestinaux
"""
_GROUPS = [tuple(t.replace("_"," ") for t in row.split()) for row in _GROUPS.strip().splitlines()]
_FILLER = set("ai suis dois puis prends prend lie normal normale souvent envie monte take taking feel feeling diabete diabetes diabetique diabetic comment pourquoi sert expliquer explique moi peux tu dire fait faire avoir chez about tell explain please people person affect affects affecte affecter affectent affect impact abime pendant peut peuvent pourrait".split())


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


# Broad words an answer can satisfy without repeating them.
_BROAD = {"side effects", "benefit", "risk", "treatment", "medication", "prevent", "symptoms"}


def on_topic(question, answer):
    """When a medicine is asked about with a subject (kidneys, nausea), the answer must mention that subject."""
    if not terminology.mentions(question):
        return True
    topics=[g for g in concepts(question) if len(g)>1 and not _BROAD.intersection(g) and not terminology.mentions(" ".join(g))]
    text=words(answer)
    return not topics or any(f" {t} " in text or f" {t}s " in text for g in topics for t in g)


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
    scores=[coverage(p.get("metadata",{}).get("titre",""),groups)*0.65]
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


def _new_document(p, selected):
    doc=p.get("metadata",{}).get("doc_id")
    return bool(doc and all(other.get("metadata",{}).get("doc_id")!=doc for other in selected))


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
    # On a tie, prefer the passage whose matches sit in the same paragraph.
    close=[relevance(p,groups) for p in passages]
    best=max(range(len(hits)),key=lambda i:(len(hits[i]),close[i]))
    if len(hits[best])<2:
        return pairs
    chosen=[best]
    covered=hits[best].copy()
    while covered!=available or len(chosen)<2:
        remaining=[i for i in range(len(hits)) if i not in chosen]
        nxt=max(remaining,key=lambda i:(len(hits[i]-covered),len(hits[i]),close[i],
                    _new_document(passages[i],(passages[j] for j in chosen)), -i))
        chosen.append(nxt)
        covered.update(hits[nxt])
    closest=max(range(len(close)),key=close.__getitem__)
    if closest not in chosen:
        chosen.append(closest)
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


def closest(pairs, question):
    """Drop passages that share nothing with the question. For a medicine, keep only the closest ones."""
    groups=concepts(question)
    scores=[relevance(p,groups) for p,_ in pairs] if groups else []
    if not scores or not max(scores):
        return pairs
    floor=max(scores) if terminology.mentions(question) else 0
    return [pair for pair,score in zip(pairs,scores) if score and score>=floor]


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
        best = max(candidates, key=lambda item: (len(item[2]-covered), len(item[2]),
                    _new_document(item[0],(row[0] for row in chosen))))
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


def compact_explanations(question, pairs):
    """Trim unrelated trailing paragraphs without removing any matched concept.

    Only shorten general explanations. Preserve the original passage, order,
    headings, first following paragraph and any possible clinical qualifier.
    """
    q=normalize(question)
    if (not re.match(r"^(?:pourquoi|comment|why|how|explain|explique)\b",q)
            or any(rule.search(q) for rule in (_SENSITIVE,_LIMIT,_SPECIAL,_EXCEPTION))
            or terminology.mentions(question)):
        return pairs
    groups=[g for g in concepts(question) if len(g)>1 or g[0] not in _LINKERS]
    if len(groups)<2:
        return pairs
    result=[]
    for original,excerpt in pairs:
        text=excerpt["texte"]
        blocks=sections(text)
        if len(text)>=600 and len(blocks)>=4:
            matches=[i for i,b in enumerate(blocks) if coverage(b,groups)]
            if matches and matches[-1]+2<len(blocks):
                end=matches[-1]+1
                tail=normalize("\n".join(blocks[end+1:]))
                boundary=blocks[end]
                if (boundary.endswith(".") and not boundary.startswith(("-","•","*","#"))
                        and not any(rule.search(tail) for rule in (_SENSITIVE,_LIMIT,_SPECIAL,_EXCEPTION))
                        and not re.search(r"(?m)^[-•*]|\b(?:although|however|only|except|si|sinon|neanmoins|toutefois|uniquement|attention|otherwise|instead)\b",tail)):
                    prefix="\n\n".join(blocks[:end+1])
                    if text.startswith(prefix) and len(prefix)<0.8*len(text):
                        excerpt=dict(excerpt,texte=prefix)
        result.append((original,excerpt))
    return result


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


_ORGAN_TERMS = {
    "kidney":r"reins?|renale?s?|kidneys?|nephropath\w*",
    "eye":r"yeux|oeil|œil|vision|eyes?|sight|retin\w*|visuell?e?s?",
    "foot":r"pieds?|foot|feet|orteils?|toes?",
}


def organ_scope(text):
    return {k for k,pattern in _ORGAN_TERMS.items() if re.search(rf"\b(?:{pattern})\b",normalize(text))}


def mechanism(question):
    q=" ".join(normalize(question).strip(" .?!").split())
    if re.fullmatch(r"(?:(?:comment|pourquoi) (?:le )?diabete (?:peut.il |peut )?"
                    r"(?:abim\w*|endommage\w*|affecte\w*|touche\w*|cause des lesions aux) (?:les )?(?:reins|yeux|pieds)|"
                    r"(?:why|how) (?:does|can|might) diabetes (?:damage|affect|harm) (?:the )?(?:kidneys|eyes|feet))",q):
        return next(iter(organ_scope(q)),None)


_EFFECT = re.compile(
    r"(?:(?:comment|pourquoi) (?:l'|le |les )?(?P<fr>activite physique|exercice(?: physique)?|sport|sommeil|glucides) "
    r"(?:(?:agit|agissent)(?:-elle|-il|-ils)? sur|(?:influence|affecte|modifie)(?:nt)?(?:-t-elle|-t-il|-ils)?) la glycemie|"
    r"(?:quel est l'effet|quels sont les effets) (?:de l'|du |des )(?P<nom>activite physique|exercice(?: physique)?|sport|sommeil|glucides) sur la glycemie|"
    r"(?:why|how) (?:can|does|do) (?P<en>exercise|physical activity|sleep|carbs|carbohydrates) "
    r"(?:affect|influence|change) blood (?:glucose|sugar)(?: levels?)?)")

# Locate complete educational statements, never generate from these search keys.
# Exercise needs both the general effect and the paragraph on low glucose.
_EFFECT_SECTIONS = {
    "activity": (("NIDDK_MANAGING", "Physical activity may help you lower blood glucose", False),
                 ("NIDDK_EATING", "Check your blood glucose level before, during, and right after physical activity.", True)),
    "sleep": (("NIDDK_EATING", "Sleeping too much or too little may raise", True),
              ("NIDDK_MANAGING", "Getting enough sleep may improve", False)),
    "carbs": (("NIDDK_EATING", "Your body turns carbohydrates, or carbs,", True),),
}


def effect_topic(question):
    match = _EFFECT.fullmatch(" ".join(normalize(question).strip(" .?!").split()))
    if match:
        name = next(value for value in match.groups() if value)
        return ("sleep" if name in ("sleep","sommeil") else
                "carbs" if name in ("glucides","carbs","carbohydrates") else "activity")


def effect_sections(question, by_id):
    """Exact general intents only. A missing or changed section keeps normal retrieval."""
    topic = effect_topic(question)
    if not topic:
        return None
    pairs = []
    for doc, prefix, whole in _EFFECT_SECTIONS[topic]:
        for p in by_id.values():
            if p["metadata"].get("doc_id") != doc:
                continue
            body = next((b for b in sections(p["texte"]) if b.startswith(prefix)), "")
            if not whole:
                body = body[:body.find(".")+1]
            if not body.endswith(".") or "blood glucose" not in body or body not in p["texte"]:
                continue
            if topic=="activity" and whole and not all(
                x in body for x in ("lowers","low blood glucose","if you take insulin")):
                continue
            pairs.append((p,dict(p,texte=body)))
            break
        else:
            return None
    return pairs


_ORGAN_BLOCKS = {
    "kidney": ("NIDDK_KIDNEY_EN", "9265e094453f7c9c6357804ff71754be1405a0c729f38606d62e37ccd4cfacdd"),
    "eye": ("NIDDK_EYES", "bd0599572e4d5a923300a38504e3a64044081a29a805ffda1bdb2c2f38d2ee95"),
    "foot": ("NIDDK_FEET", "ba90fee3e6d181d545095e1204b69a77febf1800f0b73a6a0eafc6c86f392029"),
    "nerve": ("NIDDK_NERVES", "fbd5fed18fac17c240069ec00af8b3ce4ab5cdbd3698b192532008f7461c12b0"),
}


def circulation_followup(question, history):
    """Carry the diabetes context only for an explicit, adjacent organ question."""
    q = " ".join(normalize(question).strip(" .?!").split())
    if not re.fullmatch(r"comment (?:la |une mauvaise )?circulation (?:sanguine )?"
                        r"(?:affecte|touche|influence)(?:-t-elle)? les pieds", q):
        return False
    prior = next((t["content"] for t in reversed(history) if t.get("role")=="user"), "")
    return bool(mechanism(prior) or organ_question(prior) == "nerve")


def organ_question(question, history=()):
    """Only inherit diabetes from an explicit same-organ mechanism question."""
    q = " ".join(normalize(question).strip(" .?!").split())
    if history and circulation_followup(question, history):
        return "foot"
    if re.fullmatch(r"(?:how|why) (?:can|does) diabetes (?:damage|affect|harm) (?:the )?nerves|"
                    r"(?:comment|pourquoi) (?:le )?diabete (?:endommage|affecte|abime)(?:-t-il)? les nerfs", q):
        return "nerve"
    if re.fullmatch(r"(?:how|why) (?:does|can) diabetes (?:reduce|affect) blood flow (?:in|to) (?:the )?feet|"
                    r"comment le diabete (?:reduit|affecte)(?:-il|-t-il)? la circulation (?:sanguine )?dans les pieds", q):
        return "foot"
    silent = re.fullmatch(r"why (?:might|can|does) (?:early )?(diabetic )?(kidney|eye) disease "
                          r"(?:go unnoticed|have no symptoms)|"
                          r"pourquoi (?:la )?maladie (renale|oculaire) (diabetique )?peut(?:-elle)? passer inapercue", q)
    if silent:
        organ = "kidney" if (silent[2] or silent[3]) in ("kidney", "renale") else "eye"
        prior = next((t["content"] for t in reversed(history) if t.get("role")=="user"), "")
        if silent[1] or silent[4] or mechanism(prior) == organ:
            return organ


def organ_passage(topic, active):
    from hashlib import sha256
    doc, digest = _ORGAN_BLOCKS[topic]
    for p in active.values():
        if p["metadata"].get("doc_id") == doc:
            for block in sections(p["texte"]):
                if sha256(block.encode()).hexdigest() == digest:
                    if topic == "foot":
                        # Keep the two complete circulation statements. The later
                        # sentences describe downstream complications of infection.
                        block = ". ".join(block.split(". ")[:2]) + "."
                    return p, dict(p, texte=block)


def educational_excerpt(question,by_id):
    """Select a complete introductory section only for exact educational intents.

    In particular, the following section in the symptoms guide covers a
    complication. Lists there should never be presented as general symptoms.
    """
    q=" ".join(normalize(question).strip(" .?!").split())
    organ=mechanism(q)
    if organ:
        doc,title,length={
            "kidney":("NIDDK_KIDNEY_EN","How does diabetes cause kidney disease?",1),
            "eye":("NIDDK_EYES","How does diabetes affect my eyes?",3),
            "foot":("NIDDK_FEET","How can diabetes affect my feet?",2)
        }[organ]
        for p in by_id.values():
            if p["metadata"].get("doc_id")!=doc:
                continue
            blocks=sections(p["texte"])
            for i,heading in enumerate(blocks):
                if heading.strip("#* ")!=title:
                    continue
                body=blocks[i+1:i+1+length]
                if len(body)!=length or any(b.startswith(("#","-","*")) for b in body):
                    continue
                # A chunk can end mid-sentence. Keep only complete source sentences.
                text="\n\n".join(body)
                text=text[:text.rfind(".")+1]
                if len(text)>60 and organ_scope(text)=={organ} and text in p["texte"]:
                    return p,dict(p,texte=text)
        return None
    if re.fullmatch(r"(?:(?:quels sont |c'est quoi )?(?:les )?(?:symptomes|signes) (?:du |de )?diabete (?:de )?type 1|"
                    r"(?:what are )?(?:the )?(?:symptoms of type 1 diabetes|type 1 diabetes symptoms))",q):
        for p in by_id.values():
            if p["metadata"].get("doc_id")!="NIDDK_SYMPTOMS":
                continue
            text=p["texte"]
            start=text.find("What are the symptoms of diabetes?\n\nCommon symptoms")
            end=text.find("Symptoms of type 1 diabetes usually develop",start)
            if start<0 or end<0 or "Type 1 diabetes symptoms" not in text[start:end]:
                continue
            stop=text.find(". ",end)
            if stop>end and stop-start<1600:
                return p,dict(p,texte=text[start:stop+1])
        return None
    match=re.fullmatch(
        r"(?:(?:c'est quoi|explique(?:.moi)?|que signifie|qu'est.ce que|what is|explain) )?"
        r"(?:(?:en mots simples|en termes simples|in simple terms) )?(?:l'|la |le |the )?"
        r"(hba1c|a1c|a1c test|hemoglobine glyquee|hypoglycemie|hypoglycemia|low blood glucose|diabetic eye disease)"
        r"(?: en mots simples| en termes simples| in simple terms| sans jargon)?",q)
    if not match:
        return None
    term=match[1]
    if term in {"hypoglycemie","hypoglycemia","low blood glucose"}:
        doc,title="NIDDK_HYPO_EN","What is low blood glucose?"
    elif term=="diabetic eye disease":
        doc,title="NIDDK_EYES","What is diabetic eye disease?"
    else:
        doc,title="NIDDK_A1C_EN","What is the A1C test?"
    for p in by_id.values():
        if p["metadata"].get("doc_id")!=doc:
            continue
        blocks=sections(p["texte"])
        for heading,paragraph in zip(blocks,blocks[1:]):
            if heading.strip("* #")!=title:
                continue
            sentence=re.split(r"(?<=\.)\s+",paragraph)[0]
            if 40<len(sentence)<340 and sentence.endswith(".") and not re.search(r"[<>*]|mg/dL|should|unless",sentence):
                return p,dict(p,texte=sentence)
    return None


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
