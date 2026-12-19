"""Extract short, complete passages for unambiguous public fact-sheet queries.
Only used after emergency, intent, and retrieval checks. No stored medical answers.
"""
import re
from .emergency import normalize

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

