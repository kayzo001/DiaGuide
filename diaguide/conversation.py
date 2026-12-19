"""Resolve a small grammar of French questions from user turns, never from generated claims."""
import re

from .emergency import normalize
from . import factsheet, terminology


def medicines(text):
    """Match known drug names and classes only, never infer a drug from a typo."""
    q = terminology.fold(text)
    hits = terminology.mentions(q).difference(terminology.TESTS)
    for pattern, name in (
        (r"\bi?-?sglt-?2\b", "inhibiteurs SGLT2"),
        (r"\bi?-?dpp-?4\b", "inhibiteurs DPP-4"),
        (r"\b(?:a-?glp-?1|glp-?1 ra|agonistes? (?:du )?glp-?1)\b", "agonistes GLP-1"),
    ):
        if re.search(pattern, q):
            hits.add(name)
    return hits

_ALIASES = {
    "diabete":"diabète", "diabet":"diabète", "diabte":"diabète", "diabette":"diabète",
    "diabthe":"diabète", "diabetique":"diabétique", "diabetik":"diabétique",
    "symptome":"symptômes", "symptomes":"symptômes", "symptomees":"symptômes",
    "symtome":"symptômes", "symtomes":"symptômes", "simptomes":"symptômes",
    "sympthomes":"symptômes", "glycemie":"glycémie", "glicemie":"glycémie",
    "glycemiee":"glycémie", "insuline":"insuline", "insulne":"insuline",
    "dt2":"diabète de type 2", "dt1":"diabète de type 1",
    "koi":"quoi", "pk":"pourquoi", "pq":"pourquoi", "cmt":"comment",
    "commentt":"comment", "jsuis":"je suis", "jss":"je suis",
    "cmb":"combien", "cb":"combien", "kel":"quel", "kelle":"quelle", "keske":"qu'est-ce que",
    "jprends":"je prends", "jpeux":"je peux", "jdois":"je dois", "svp":"s'il vous plaît", "stp":"s'il te plaît",
}
# Only known topic words. Never infer medication names, doses, units or hypo/hyper polarity.
_WORDS = "diabète diabétique symptômes glycémie complications prévention dépistage gestationnel alimentation".split()


def _word(m):
    raw=m.group()
    key=normalize(raw)
    if key in _ALIASES:
        return _ALIASES[key]
    if 6<=len(key)<=15 and key.isascii():
        for word in _WORDS:
            target=normalize(word)
            if key==target:
                return word
            if len(key)==len(target) and any(key[:i]+key[i:i+2][::-1]+key[i+2:]==target for i in range(len(key)-1)):
                return word
            if len(target)==len(key)+1 and any(target[:i]+target[i+1:]==key for i in range(len(target))):
                return word
    return raw


def clean(text):
    text=text.strip().replace("’","'")
    text=re.sub(r"\b(?:c|cest|c est)\s+(?:koi|quoi)\b","c'est quoi",text,flags=re.I)
    text=re.sub(r"\b(?:dt[12]|[^\W\d_]{2,})\b",_word,text,flags=re.I)
    text=re.sub(r"^(?:slt|salut|bonjour|bjr|merci|ok|bonsoir)[ ,!]+","",text,flags=re.I)
    text=re.sub(r"^(?:g|jai|j ai) (?=(?:le|du|une?|la|des|mal|tres|très|soif) )","j'ai ",text,flags=re.I)
    text=re.sub(r"[, ]+s'il (?:te|vous) plaît([ ?.!\s]*)$",r"\1",text,flags=re.I)
    text=re.sub(r"\btype([12])\b",r"type \1",text,flags=re.I)
    text=re.sub(r"\bdiabète t([12])\b",r"diabète de type \1",text,flags=re.I)
    text=re.sub(r"^(?:ça|ca) (?:veut dire quoi|signifie quoi) ","c'est quoi ",text,flags=re.I)
    text=re.sub(r"^(?:et )?(?:c'est quoi|quels sont) (?:les? |ses )?(symptômes|signes|causes|complications)\b",r"\1",text,flags=re.I)
    text=re.sub(r"^et[, ]+", "et ", text, flags=re.I)
    return text.strip() or "?"


_TOPIC = re.compile(r"\b(?:diabete(?: (?:de )?(?:type )?[12]| gestationnel)?|metformine|insuline|hypoglycemie|hyperglycemie|prediabete|hba1c)\b")
_FOLLOW = re.compile(r"(?:(?:et|sinon) )?(?:pour )?(?:(?:les|des|ses|leurs|le|la) )?(symptomes|signes|causes|complications|facteurs de risque|prevention|traitements?|effets secondaires|yeux|pieds|reins|coeur|enfants|adultes|type [12]|ca sert a quoi|comment le prevenir|comment l'eviter)")
_ACCENTS={"symptomes":"symptômes","prevention":"prévention","coeur":"cœur"}


def key(text):
    return " ".join(normalize(text).strip(" \t\n.!?\\").split())


_ACK = re.compile(r"(?:merci(?: beaucoup)?|ok|d'accord|compris|tres bien|super|continue|explique plus simplement|peux.tu reformuler)")
_BACK = re.compile(r"(?:revenons|retour|reviens) (?:a|au|sur) (?:la |le )?(premier sujet|premiere question|sujet precedent)(?:[ ,]+(.+))?")
_COMPARE = re.compile(r"(?:et )?(?:(?:quelle est |c'est quoi )?la difference entre (?:les|ces) deux|compare les deux|en quoi (?:sont.ils|sont.elles) differents?)")
_MODIFIER = re.compile(r"(.+?) (chez les enfants|chez les adultes|chez les adolescents|chez la femme enceinte|pendant la grossesse|a long terme|a court terme|pendant le ramadan|chez les personnes agees)")
_PAIR_ITEM = r"(symptomes|signes|causes|facteurs de risque|complications|traitements?|pieds|reins|yeux|coeur)"
_PAIR = re.compile(rf"(?:et )?(?:pour )?(?:les |le )?{_PAIR_ITEM} et (?:les |le |la )?{_PAIR_ITEM}")


_ORDINAL = re.compile(
    r"(?:et )?(?:(?:pour |concernant )?(?:le |la |l'))"
    r"(premier|premiere|deuxieme|second|seconde|autre)"
    r"(?: type| sujet| cas)?(?:[, ]+(?:quels sont |quelles sont )?(?:les |ses |la |le )?"
    r"(symptomes|signes|causes|facteurs de risque|complications|traitement|effets secondaires))?"
)
_SCOPE_ONLY = re.compile(r"(?:et )?(?:chez les |pour les )(enfants|adultes|adolescents|personnes agees)")
_ORGANS = {"coeur":"le cœur","yeux":"les yeux","reins":"les reins","pieds":"les pieds"}


def reference(q,history):
    """Resolve ordinals only when a pair is explicit, with unambiguous order."""
    match=_ORDINAL.fullmatch(q)
    if not match:
        return None
    topics=user_topics(history)
    if len(topics)!=2:
        return ""
    last=next((key(clean(m["content"])) for m in reversed(history)
               if m.get("role")=="user" and not _ACK.fullmatch(key(m["content"]))),"")
    if match[1]=="autre":
        if not last or _COMPARE.fullmatch(last) or len(set(_TOPIC.findall(last)))!=1:
            return ""
        subject=topics[0]
    else:
        # The French comparison extract presents type 1 first, then type 2.
        if (_COMPARE.fullmatch(last) or factsheet.topic(last,"fr")=="compare_types"):
            if set(topics)!={"diabete de type 1","diabete de type 2"}:
                return ""
            topics=sorted(topics)
        else:
            return ""
        subject=topics[0 if match[1].startswith("premier") else 1]
    if not match[2]:
        return clean(subject)
    return _simple(match[2],[dict(role="user",content=subject)])


def user_topics(history):
    """Use medical topic names only, never copy arbitrary text from history into a query."""
    topics=[]
    for turn in history:
        if turn.get("role")!="user":
            continue
        old=key(clean(turn["content"]))
        hits=_TOPIC.findall(old)
        if re.fullmatch(r"(?:et )?(?:pour )?(?:le )?type [12]",old):
            hits=["diabete de "+old[-6:]]
        for hit in hits:
            hit=re.sub(r"^diabete (?:de )?(?:type )?([12])$",r"diabete de type \1",hit)
            if hit in topics:
                topics.remove(hit)
            topics.append(hit)
    return topics


def faithful_rewrite(original, rewritten):
    """A model may add the subject, never import or alter a reading from history."""
    if medicines(original) and medicines(original) != medicines(rewritten):
        return False
    def values(text):
        q=re.sub(r"\btype\s*[12]\b(?![.,]\d|\s*(?:mg|mmol|g/|%))","",normalize(text))
        return [re.sub(r"\s+","",m).replace(",",".") for m in re.findall(
            r"\d+(?:[.,]\d+)?\s*(?:mg\s*/\s*dl|mmol\s*/\s*l|g\s*/\s*l|mg|ml|unites?|units?|%)?",q)]
    if values(original)!=values(rewritten):
        return False
    negation=r"\b(?:pas|jamais|sans|aucun\w*|not|never|without)\b"
    if bool(re.search(negation,normalize(original)))!=bool(re.search(negation,normalize(rewritten))):
        return False
    for group in ("enfants?|child\\w*","adolescen\\w*","adult\\w*","enceinte\\w*|grossesse|pregnan\\w*"):
        pattern=rf"\b(?:{group})\b"
        if re.search(pattern,normalize(original)) and not re.search(pattern,normalize(rewritten)):
            return False
    return True


def memory_excerpt(history,question):
    """Bound rewrite latency. Keep recent exchanges and relevant older user questions."""
    terms=set(re.findall(r"\b\w{4,}\b",normalize(question)))
    older=[]
    for index,turn in enumerate(history[:-4]):
        if turn.get("role")!="user":
            continue
        text=normalize(turn["content"])
        similarity=len(terms.intersection(re.findall(r"\b\w{4,}\b",text)))
        older.append((similarity, bool(_TOPIC.search(text)), index))
    top=sorted(i for _,_,i in sorted(older,reverse=True)[:3])
    return [history[i] for i in top]+history[-4:]


def resolve(text,history):
    # Replay explicit topic changes so the turn after "revenons au premier
    # sujet" stays on that topic. No state is shared across chats.
    replay=[]
    for turn in history:
        if turn.get("role")=="user":
            old=clean(turn["content"])
            if _BACK.fullmatch(key(old)) or _ORDINAL.fullmatch(key(old)):
                restored=_resolve(old,replay)
                if restored:
                    turn=dict(turn,content=restored)
        replay.append(turn)
    return _resolve(text,replay)


def _resolve(text,history):
    q=key(text)
    q=re.sub(r"^(?:et )?(?:(?:les|ses|leurs) )?effets indesirables\b","effets secondaires",q)
    q=re.sub(r"^(?:et )?(?:a quoi (?:sert|servent) (?:ca|elles?|ils?)|ca sert a quoi)$","ca sert a quoi",q)
    selected=reference(q,history)
    if selected is not None:
        return selected
    if _COMPARE.fullmatch(q):
        topics=user_topics(history)
        if len(topics)!=2:
            return ""
        return "Quelle est la différence entre "+clean(topics[0])+" et "+clean(topics[1])+" ?"
    back=_BACK.fullmatch(q)
    if back:
        anchors=[m for m in history if m.get("role")=="user" and _TOPIC.search(key(clean(m["content"])))]
        if not anchors:
            return ""
        if back[1]=="sujet precedent":
            topics=user_topics(history)
            if len(topics)<2:
                return ""
            anchor=topics[-2]
        else:
            hits=set(_TOPIC.findall(key(clean(anchors[0]["content"]))))
            if len(hits)!=1:
                return ""
            anchor=hits.pop()
        if not back[2]:
            return clean(anchor)
        if _FOLLOW.fullmatch(back[2]):
            return _simple(back[2],[dict(role="user",content=anchor)])
        return None
    scope_only=_SCOPE_ONLY.fullmatch(q)
    if scope_only:
        prior=next((key(clean(m["content"])) for m in reversed(history)
                    if m.get("role")=="user" and not _ACK.fullmatch(key(m["content"]))),"")
        qualified=_MODIFIER.fullmatch(prior)
        prior=qualified[1] if qualified else prior
        outline = factsheet.outline(prior, "fr")
        if outline and len(outline[0]) > 1:
            return prior + " chez les " + scope_only[1] + " ?"
        if _PAIR.fullmatch(prior):
            pair_query=_resolve(prior,history[:-1])
            return pair_query.rstrip(" ?")+" chez les "+scope_only[1]+" ?" if pair_query else ""
        if _FOLLOW.fullmatch(prior) or _TOPIC.search(prior):
            anchored=_simple("enfants",history)
            return anchored.replace("chez les enfants","chez les "+scope_only[1]) if anchored else ""
        return ""
    mod=_MODIFIER.fullmatch(q)
    base=mod[1] if mod else q
    base_original=base
    pair=_PAIR.fullmatch(base)
    if pair:
        parts=[_simple(term,history) for term in pair.groups()]
        if not all(parts):
            return ""
        if all(t in _ORGANS for t in pair.groups()):
            resolved=parts[0].rstrip(" ?")+" et "+_ORGANS[pair[2]]+" ?"
        else:
            resolved=" et ".join(part.rstrip(" ?") for part in parts)+" ?"
    else:
        base=re.sub(r"^(?:et )?(?:quels? sont|quelles sont|explique.moi|parle.moi de|peux.tu expliquer) ","",base)
        base=re.sub(r"^et (?:dans le cas du|pour le) type ([12])(?: c'est pareil| aussi)?$",r"et le type \1",base)
        if not _FOLLOW.fullmatch(base):
            return _simple(text,history)
        resolved=_simple(base,history)
    if resolved and "c'est pareil" in base_original:
        topics=user_topics(history)
        if not topics or not topics[-1].startswith("diabete"):
            return ""
        resolved="Comparer "+resolved.rstrip(" ?")+" avec le "+clean(topics[-1])+" ?"
    if resolved and not mod:
        # Preserve the population for a related follow-up until a subject switch.
        for m in reversed(history):
            if m.get("role")!="user":
                continue
            prior=key(clean(m["content"]))
            standalone_scope=_SCOPE_ONLY.fullmatch(prior)
            if standalone_scope:
                return resolved.rstrip(" ?")+" chez les "+standalone_scope[1]+" ?"
            scope=_MODIFIER.fullmatch(prior)
            if scope and scope[2].startswith(("chez ","pendant ")):
                return resolved.rstrip(" ?")+" "+scope[2]+" ?"
            if not (_FOLLOW.fullmatch(prior) or _ACK.fullmatch(prior)):
                break
    if resolved and mod:
        return resolved.rstrip(" ?")+" "+mod[2]+" ?"
    return resolved


def _simple(text,history):
    """Return a standalone query, None for the model, or '' for a missing referent."""
    q=key(text)
    if factsheet.supported(text,"fr") or factsheet.supported(text,"en"):
        return text
    follow=_FOLLOW.fullmatch(q)
    if not follow:
        if not history or (re.match(r"^(?:c'est quoi|qu'est-ce que|comment|pourquoi|a quoi sert|quels? sont)\b",q)
                           and _TOPIC.search(q) and not re.search(r"\b(?:ses|son|sa|aussi|ca|lui|ceci|cela)\b",q)):
            return text
        return None

    intent=follow[1]
    if not history and intent.startswith("type "):
        return "diabète de "+intent
    subject=None
    previous=None
    for turn in reversed(history):
        if turn.get("role")!="user":
            continue
        old=key(clean(turn["content"]))
        if _ACK.fullmatch(old) or _ACK.fullmatch(key(turn["content"])):
            continue
        old_mod=_MODIFIER.fullmatch(old)
        if _SCOPE_ONLY.fullmatch(old):
            continue
        prior=_FOLLOW.fullmatch(old_mod[1] if old_mod else old)
        if _PAIR.fullmatch(old_mod[1] if old_mod else old):
            continue
        if prior:
            if prior[1].startswith("type "):
                subject="diabete de "+prior[1]
                break
            previous=previous or prior[1]
            continue
        drugs=medicines(old)
        if drugs and intent in ("effets secondaires","ca sert a quoi"):
            if len(drugs)!=1:
                return ""
            drug=drugs.pop()
            if drug not in ("metformine","insuline"):
                label="Effets secondaires" if intent=="effets secondaires" else "À quoi ça sert"
                return f"{drug} — {label} ?"
            subject=drug
            break
        hits=set(_TOPIC.findall(old))
        if len(hits)!=1:
            return ""
        subject=hits.pop()
        if not previous:
            previous=next((term for term in ("symptomes","signes","causes","complications","traitement","prevention") if term in old),None)
        break
    if not subject:
        return ""
    if intent.startswith("type "):
        if not subject.startswith("diabete"):
            return ""
        subject="diabete de "+intent
        if not previous:
            return clean(subject)
        intent=previous
    if intent=="effets secondaires" and subject not in ("insuline","metformine"):
        return ""
    if subject.startswith("diabete"):
        name="le "+clean(subject)
        genitive="du "+clean(subject)
    elif subject in ("metformine","prediabete"):
        name=("la metformine" if subject=="metformine" else "le prédiabète")
        genitive=("de la metformine" if subject=="metformine" else "du prédiabète")
    else:
        name="l'"+("HbA1c" if subject=="hba1c" else subject)
        genitive="de "+name
    if intent in ("yeux","pieds","reins","coeur"):
        return f"Comment {name} affecte {('le cœur' if intent=='coeur' else 'les '+intent)} ?"
    if intent in ("enfants","adultes"):
        return f"{_ACCENTS.get(previous,previous) or 'Informations'} {genitive} chez les {intent} ?"
    if intent=="ca sert a quoi":
        return f"À quoi sert {name} ?"
    if intent.startswith("comment"):
        return f"Comment prévenir {name} ?"
    if intent=="causes" and subject.startswith("diabete"):
        intent="facteurs de risque"
    return f"{_ACCENTS.get(intent,intent)} {genitive} ?"

