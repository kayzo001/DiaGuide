"""Bounded, independent questions. Never use model-generated text as a new question."""
import re

from . import conversation as c

_BOUNDARY = re.compile(
    r"(?:[?؟;]+\s*|\n+|(?<!\d)\.\s+(?=what|why|how|quels?|quelles?|comment|pourquoi|c'est))(?:(?:et|puis|and|also)\s+)?|"
    r"\s+(?:et|puis|and)\s+(?=(?:comment|pourquoi|quels?|quelles?|c['’ ]?est|c koi|"
    r"what|how|why|à quoi|a quoi|que signifie|qu['’]est)\b)", re.I)
_LINKED = re.compile(r"\b(?:si|sauf|chez|pendant|malgre|avec|sans|mais|sous|en cas|"
                     r"if|unless|except|during|without|but|with|while|instead|rather|"
                     r"correction|plutot|je voulais dire|je parlais|pas|non|grossesse|enceinte|pregnan\w*|"
                     r"enfants?|child\w*|adultes?|adolescen\w*|compare\w*|difference|contrairement|versus|vs)\b")
_START = re.compile(r"^(?:qui|que|quels?|quelles?|qu[' ]est|c'est|comment|pourquoi|a quoi|"
                    r"what|why|how|when|can|does|is|are|symptomes|signes|causes|"
                    r"complications|prevention|traitements?|effets|facteurs|le|la|les|"
                    r"diabete|metformine|insuline|hypoglycemie|hyperglycemie|hba1c)\b")


def shared_effect(raw):
    """Expand only a complete shared predicate with two independent factors."""
    q = c.key(raw)
    fr = r"(le sport|l'exercice|l'activite physique|le sommeil|les glucides)"
    en = r"(exercise|physical activity|sleep|carbs|carbohydrates)"
    match = re.fullmatch(rf"comment {fr} et {fr} (?:affectent|influencent|modifient)(?:-ils)? la glycemie", q)
    if match:
        labels = {"le sport":"du sport","l'exercice":"de l’exercice","l'activite physique":"de l’activité physique",
                  "le sommeil":"du sommeil","les glucides":"des glucides"}
        parts = [f"Quel est l’effet {labels[x]} sur la glycémie ?" for x in match.groups()]
    else:
        match = re.fullmatch(rf"how (?:do|can) {en} and {en} (?:affect|influence) blood (?:glucose|sugar)(?: levels?)?", q)
        if not match:
            return []
        parts = [f"How can {x} affect blood glucose?" for x in match.groups()]
    from .evidence import effect_topic
    topics = {effect_topic(part) for part in parts}
    return parts if None not in topics and len(topics) == 2 else []


def questions(raw):
    pair = shared_effect(raw)
    if pair:
        return pair
    parts = [p.strip(" \t\r\n?.!") for p in _BOUNDARY.split(raw) if p.strip(" \t\r\n?.!")]
    if len(parts)<2 or _LINKED.search(c.key(raw)):
        return []
    numbered=[re.sub(r"^\s*(?:[-•]|\d{1,2}[.)])\s+","",p) for p in parts]
    if all(x!=y for x,y in zip(parts,numbered)):
        parts=numbered
    if not all(_START.match(c.key(c.clean(p))) or c._FOLLOW.fullmatch(c.key(c.clean(p))) for p in parts):
        return []
    return parts


def merge(results, lang):
    """Keep only verified outputs. Each citation retains its own original locator."""
    sources, claims, passages, blocks = [], [], [], []
    missing = []
    seen = {}
    labels = []
    for i, result in enumerate(results, 1):
        if result["status"]!="answered":
            if result.get("categorie")=="clarify":
                labels.append([str(i)])
                blocks.append(result["answer"])
                continue
            missing.append(str(i))
            continue
        retrieved=result["retrieved"]
        # Comparisons and restricted excerpts must keep their dedicated presentation.
        if retrieved.get("comparison") or retrieved.get("private_quote"):
            return None
        body=result["answer"]
        if body in seen:
            labels[seen[body]].append(str(i))
            continue
        seen[body]=len(blocks)
        labels.append([str(i)])
        index={}
        for source in result["sources"]:
            n=source["n"]
            index[n]=len(sources)+1
            sources.append(dict(source,n=index[n]))
            passages.append(retrieved["passages"][n-1])
        def remap(text):
            return re.sub(r"\[(\d+)\]",lambda m:f"[{index[int(m[1])]}]",text)
        blocks.append(remap(body))
        for claim in result.get("claims",[]):
            phrase=claim["phrase"] if claim.get("verbatim") else remap(claim["phrase"])
            claims.append(dict(claim,phrase=phrase,
                               citations=[index[n] for n in claim["citations"]]))
    blocks=[f"{', '.join(nums)}. {body}" for nums,body in zip(labels,blocks)]
    if missing:
        label=("Question " if len(missing)==1 else "Questions ")+", ".join(missing)
        blocks.append((f"{label} — Je n’ai pas pu vérifier cette partie dans les documents. "
                       "Pouvez-vous préciser le sujet ou le terme à expliquer ?") if lang=="fr" else
                      f"{label} — I couldn't verify this part in the documents. Could you specify the topic or term?")
    return dict(answer="\n\n".join(blocks),sources=sources,claims=claims,
                status="answered" if sources else "idk",
                retrieved=dict(passages=passages,facts=[],graph_status=next(
                    (r["retrieved"]["graph_status"] for r in results if r.get("retrieved",{}).get("graph_status")), "unused")))
