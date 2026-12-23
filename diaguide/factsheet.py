"""Extract short, complete passages for unambiguous public fact-sheet queries.
Only used after emergency, intent, and retrieval checks. No stored medical answers.
"""
import re
from hashlib import sha256
from . import prepared
from .emergency import normalize


# Only complete, unambiguous educational questions. Never strip extra conditions.
_FR_ITEM = r"(?:symptomes?|signes?|facteurs de risque|causes|complications)"
_FR_TYPE = r"(?:du |de )?diabete (?:de )?type 2"
_FR_PAIR = re.compile(
    rf"(?:(?:quels|quelles) sont |c'est quoi )?(?:les )?({_FR_ITEM})"
    rf"(?: {_FR_TYPE})? et (?:les )?({_FR_ITEM}) {_FR_TYPE}"
)
_EN_PAIR = re.compile(
    r"(?:what are )?(?:the )?(symptoms|risk factors) (?:of type 2 diabetes )?"
    r"and (?:the )?(symptoms|risk factors) (?:of|for) type 2 diabetes"
)


def outline(question, lang):
    """Map a whole question to existing extractors, preserving population limits."""
    q = " ".join(normalize(question).strip(" ?.!\\\t\n").split())
    if lang == "fr":
        adult = re.search(r" chez (?:les adultes|l'adulte)$", q)
        note = ""
        if adult:
            q = q[:adult.start()]
            note = "Ces extraits de l’OMS donnent des informations générales, sans distinction spécifique pour les adultes."
            if re.fullmatch(rf"(?:(?:quels sont|c'est quoi) )?(?:les )?(?:symptomes?|signes?) {_FR_TYPE}", q):
                return ("symptômes du diabète de type 2",), note
        match = _FR_PAIR.fullmatch(q)
        if not match:
            return None
        def part(item):
            if item == "complications":
                return "complications du diabète"
            if item in ("facteurs de risque", "causes"):
                return "facteurs de risque du diabète de type 2"
            return "symptômes du diabète de type 2"
        parts = tuple(part(item) for item in match.groups())
        if "complications du diabète" in parts:
            note = ("Les complications citées concernent le diabète en général. " + note).strip()
    elif lang == "en":
        if re.fullmatch(r"(?:what are )?(?:the )?(?:symptoms of type 2 diabetes|type 2 diabetes symptoms) in adults", q):
            return (("type 2 diabetes symptoms",),
                    "WHO describes these symptoms in general, without a separate list for adults.")
        match = _EN_PAIR.fullmatch(q)
        if not match:
            return None
        parts = tuple("type 2 diabetes symptoms" if item == "symptoms"
                      else "risk factors for type 2 diabetes" for item in match.groups())
        note = ""
    else:
        return None
    return (parts, note) if len(set(parts)) == len(parts) else None


def supported(question, lang):
    return bool(topic(question, lang) or outline(question, lang) or prepared.topic(question, lang))


def assemble(question, lang, by_id, style="standard"):
    """Require every section and keep each quote bound to its live passage."""
    if prepared.topic(question, lang):
        return prepared.assemble(question, lang, by_id)
    plan = outline(question, lang)
    parts, note = plan or ((question,), "")
    # Only add context that can be reproduced verbatim from the active corpus.
    if not plan and style=="detailed":
        topic_id=topic(question,lang)
        if topic_id in ("1","2","gestational"):
            parts=(question,"diabète" if lang=="fr" else "diabetes")
        elif topic_id in ("symptoms","risk","organs"):
            parts=(question,"diabète de type 2" if lang=="fr" else "type 2 diabetes") if "2" in question else (question,"diabète" if lang=="fr" else "diabetes")
    passages, quotes, sections = [], [], []
    for part in parts:
        hit = extract(part, lang, by_id)
        if not hit:
            if not plan and sections:
                break
            return None
        passage, text, quote = hit
        if style=="simple" and topic(question,lang) in ("general","2") and "\n" in text:
            # The first complete sentence is the definition. Keep warnings and lists intact.
            first=text.splitlines()[0]
            literal=first.replace(" [1].",".")
            if quote.startswith(literal) and not re.search(r"\b(?:except|sauf|unless|si|if)\b",normalize(quote)):
                text,quote=first,literal
        if not quote or quote not in passage["texte"] or "[1]" not in text:
            return None
        if passage not in passages:
            passages.append(passage)
            quotes.append([])
        index = passages.index(passage)
        quotes[index].append(quote)
        sections.append(text.replace("[1]", f"[{index+1}]"))
    if note:
        sections.append(note)
    return passages, "\n\n".join(sections), quotes

def topic(question,lang):
    q=normalize(question).strip(" ?.!\\\t\n")
    q=" ".join(q.split())
    if lang=="fr":
        if re.fullmatch(r"(?:(?:quelle est |c'est quoi )?la difference entre|difference entre|compare|comparer) (?:le )?(?:diabete (?:de )?)?type ([12]) et (?:le )?(?:diabete (?:de )?)?type (?!\1)[12]",q):
            return "compare_types"
        organ=r"(?:les (?:yeux|reins|pieds)|le (?:coeur|cœur))"
        if re.fullmatch(r"(?:quelles sont |c'est quoi )?(?:les )?complications (?:possibles )?du diabete",q):
            return "organs"
        if re.fullmatch(r"(?:comment le diabete (?:peut-il affecter|affecte|affecte-t-il|peut affecter|peut-il endommager)|(?:quels sont )?les effets du diabete sur) "+organ+r"(?: et "+organ+r")?",q):
            return "organs"
        label=r"(?:du |le |de la |de |la )?diabete(?: (?:de )?(?:type )?2)?"
        if re.fullmatch(r"(?:(?:quels? sont|quel est|c'est quoi) )?(?:les? )?(?:signes?|symptomes?) (?:du |de |de la )?diabete(?: (?:de )?(?:type )?2)?",q) or re.fullmatch(label+r" (?:signes?|symptomes?)",q):
            return "symptoms"
        if re.fullmatch(r"(?:(?:quels sont|c'est quoi) )?(?:les )?(?:causes|facteurs de risque) du diabete (?:de )?(?:type )?2",q):
            return "risk"
        match=re.fullmatch(r"(?:(?:c'est quoi|qu'est[- ]ce que|definition|explique(?: moi)?|que signifie) )?(?:(?:le|du|de) )?diabete(?: (?:de )?(?:type )?([12])| (gestationnel))?",q)
    else:
        if re.fullmatch(r"(?:what are )?(?:the )?(?:symptoms? (?:of |for )?(?:type 2 )?diabetes|(?:type 2 )?diabetes symptoms?)",q):
            return "symptoms"
        if re.fullmatch(r"(?:what are )?(?:the )?risk factors for type 2 diabetes",q):
            return "risk"
        match=re.fullmatch(r"(?:(?:what is|what's|define|explain) )?(?:type ([12]) |(gestational) )?diabetes",q)
    if match:
        return match[1] or ("gestational" if match[2] else "general")
    return None

# Headings and sentence boundaries in the indexed WHO fact sheets.
START={
    "fr":{"general":("Le diabète est une maladie chronique",2),"1":("Le diabète de type 1 (",1),
          "2":("Le diabète de type 2 modifie",2),"gestational":("Le diabète gestationnel se caractérise",2),
          "risk":("Les facteurs qui contribuent à l’apparition du diabète de type 2",1)},
    "en":{"general":("Diabetes is a chronic disease",2),"1":("Type 1 diabetes (",1),
          "2":("Type 2 diabetes affects",2),"gestational":("Gestational diabetes is hyperglycaemia",2),
          "risk":("Factors that contribute to developing type 2 diabetes",1)}
}

# French summaries of exact public NIDDK passages. Any source change invalidates
# the mapping. These are candidate claims, never returned without verification.
_FR_PUBLIC = {
    "e6543cab2371e26eaa816094efaf4b28009e875f06dfd7a7a36e943b2bba1956":
        ("L’organisme transforme les glucides des aliments en glucose, ce qui peut augmenter la glycémie",),
    "722442cfa6bdfa501acdd98b878c7f2c1c0e03486fe50ec2ea062120264bd04d":
        ("Une hypoglycémie peut persister pendant des heures ou des jours après l’activité physique",
         "Le risque d’hypoglycémie est plus élevé chez les personnes qui prennent de l’insuline ou certains autres médicaments contre le diabète, comme les sulfamides hypoglycémiants"),
    "3f4d7c0c7afec7f88b6a17445e786d1e607a2f26011450c699e2d971168c8528":
        ("Dormir trop ou trop peu peut augmenter la glycémie",),
    "11c11856180593675420b7d09889f16af4a6592f87c67eb1693473bf7a317135":
        ("L’activité physique peut aider à faire baisser la glycémie",),
    "d0c10337baf776c1e64bee1ddabc578b9f060ba346d9a6e1d1913e83c9468ba8":
        ("Un sommeil suffisant peut améliorer l’humeur, le niveau d’énergie et la glycémie",),
}


_FR_DETAIL = {
    "e6543cab2371e26eaa816094efaf4b28009e875f06dfd7a7a36e943b2bba1956":
        ("Certains fruits, les haricots et les légumes riches en amidon, comme les pommes de terre et le maïs, contiennent plus de glucides que d’autres aliments",),
    "3f4d7c0c7afec7f88b6a17445e786d1e607a2f26011450c699e2d971168c8528":
        ("Les habitudes de sommeil peuvent aussi influencer la santé mentale, et inversement",),
    "11c11856180593675420b7d09889f16af4a6592f87c67eb1693473bf7a317135":
        ("L’activité physique peut aussi aider à réduire la tension artérielle et le taux de cholestérol",),
}


def public_claims(excerpts,style="standard"):
    lines=[]
    for n,p in enumerate(excerpts,1):
        digest=sha256(p["texte"].encode("utf-8")).hexdigest()
        if digest not in _FR_PUBLIC:
            return None
        sentences=_FR_PUBLIC[digest]
        if style=="detailed":
            sentences+=_FR_DETAIL.get(digest,())
        if style=="simple" and digest=="722442cfa6bdfa501acdd98b878c7f2c1c0e03486fe50ec2ea062120264bd04d":
            # Keep both the duration and the medication qualification.
            sentences=("Après une activité physique, la glycémie peut rester trop basse pendant des heures ou des jours",
                       "Ce risque est plus élevé avec l’insuline ou certains autres médicaments contre le diabète")
        lines.extend(f"{sentence} [{n}]." for sentence in sentences)
    return "\n".join(lines) or None


def type_one_symptoms(question, lang, by_id):
    """Keep the WHO general list distinct from NIDDK's type-specific onset."""
    q=" ".join(normalize(question).strip(" .?!").split())
    if not re.fullmatch(r"(?:(?:quels sont |c'est quoi )?(?:les )?(?:symptomes|signes) (?:du |de )?diabete (?:de )?type 1|"
                        r"(?:what are )?(?:the )?(?:symptoms of type 1 diabetes|type 1 diabetes symptoms))",q):
        return None
    general=extract("symptômes du diabète" if lang=="fr" else "symptoms of diabetes",lang,by_id)
    if not general:
        return None
    who,body,quote=general
    title="Les symptômes du diabète comprennent :" if lang=="fr" else "Symptoms of diabetes include:"
    if title not in body or title not in quote:
        return None
    onset="Symptoms of type 1 diabetes usually develop quickly, over a few days or weeks."
    for p in by_id.values():
        if p["metadata"].get("doc_id")!="NIDDK_SYMPTOMS" or "\n\n"+onset not in p["texte"]:
            continue
        # Only translate this exact source sentence. The verifier also checks
        # the translated sentence separately against the live English excerpt.
        line=("Les symptômes du diabète de type 1 apparaissent généralement rapidement, en quelques jours ou semaines."
              if lang=="fr" else onset)
        return ([p,who],line[:-1]+" [1].\n\n"+body[body.index(title):].replace("[1]","[2]"),
                [onset,quote[quote.index(title):]])
    return None


def extract(question,lang,by_id):
    key=topic(question,lang)
    if not key:
        return None
    if key=="compare_types":
        first=extract("diabète de type 1",lang,by_id)
        second=extract("diabète de type 2",lang,by_id)
        if not first or not second or first[0]["chunk_id"]!=second[0]["chunk_id"]:
            return None
        passage=first[0]
        text=passage["texte"]
        start=text.index(first[2])
        finish=text.find(second[2],start+len(first[2]))
        if finish<0:
            return None
        return passage,first[1]+"\n\n"+second[1],text[start:finish+len(second[2])]
    doc="OMS_DIABETE_FR" if lang=="fr" else "OMS_DIABETES_EN"
    for p in by_id.values():
        if p["metadata"]["doc_id"]!=doc:
            continue
        text=p["texte"]
        if key=="organs":
            # Require the whole section, including context and qualifying language.
            start=text.find("Avec le temps, le diabète peut causer des lésions vasculaires")
            end=text.find("\n\nDiabète de type 1",start)
            if start<0 or end<0:
                continue
            quote=text[start:end].strip()
            lines=quote.splitlines()
            if (len(lines)!=4 or not all(line.endswith(".") for line in lines) or
                    not all(word in line for word,line in zip(
                        ("les yeux","insuffisance rénale","vision","pieds"),lines))):
                continue
            selected=[lines[0]]
            q=normalize(question).replace("œ","oe")
            for terms,line in zip((("reins","coeur"),("yeux",),("pieds",)),lines[1:]):
                if "complications" in q or any(term in q for term in terms):
                    selected.append(line)
            sentences=re.split(r"(?<=\.)\s+"," ".join(selected))
            if not all(t.endswith(".") and t in quote for t in sentences):
                continue
            return p,"\n".join(t[:-1]+" [1]." for t in sentences),quote
        if key=="symptoms":
            title="Les symptômes du diabète comprennent :" if lang=="fr" else "Symptoms of diabetes include:"
            before,found,after=text.partition("\n"+title+"\n\n")
            if not found:
                continue
            intro=before.strip().splitlines()[-1]
            context=intro.partition(". ")[2] if "2" in question else intro
            items=after.split("\n\n")
            if len(items)<5:
                continue
            items=items[:4]+[items[4].splitlines()[0]]
            parts=[context,title,*items]
            if not all(parts) or not context.endswith(".") or any("\n" in item or len(item)>120 for item in items):
                continue
            if "2" in question and "type 2" not in context:
                continue
            quote=text[text.index(context):text.index("\n"+title)+1+len(title)+2+len("\n\n".join(items))]
            if " ".join(quote.split())!=" ".join(parts):
                continue
            answer=context[:-1]+" [1].\n\n"+title+"\n"+"\n".join("• "+a.rstrip(".") for a in items)+" [1]."
        else:
            start,count=START[lang][key]
            offset=text.find(start)
            if offset<0:
                continue
            parts=re.split(r"(?<=\.)\s+",text[offset:].splitlines()[0])[:count]
            if len(parts)!=count or any(not part.endswith(".") for part in parts):
                continue
            quote=" ".join(parts)
            if quote not in text or len(quote)>600:
                continue
            answer="\n".join(part[:-1]+" [1]." for part in parts)
        return p,answer,quote
    return None

