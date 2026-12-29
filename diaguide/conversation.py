"""Resolve a small grammar of French questions from user turns, never from generated claims."""
import re

from .emergency import low_glucose, normalize
from . import factsheet, terminology, language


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
    "symptms":"symptômes", "simptome":"symptômes", "sympt":"symptômes",
    "diabett":"diabète", "glysemi":"glycémie",
    "kels":"quels", "kelles":"quelles", "keski":"qu'est-ce qui",
    "pquoi":"pourquoi", "pkoi":"pourquoi", "komen":"comment", "komment":"comment",
    "bcp":"beaucoup", "tjrs":"toujours", "jsais":"je sais", "jveux":"je veux",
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
    translated=language.alias(text)
    if translated:
        text=translated
    text=text.strip().replace("’","'")
    text=re.sub(r"(?i)\b(?:c[ ']*est|c) (?:kwa|koi|quoi)\b","c'est quoi",text)
    text=re.sub(r"(?i)\b(?:diab|diabète|diabete) (?:t|type ?)([12])\b",r"diabète de type \1",text)
    text=re.sub(r"(?i)\bdt ([12])\b",r"diabète de type \1",text)
    text=re.sub(r"(?i)\b(?:effets? sec(?:ondaires?)?|effets? ind[eé]sirables?)\b","effets secondaires",text)
    text=re.sub(r"(?i)\bc est\s+(?:koi|quoi)\b","c'est quoi",text)
    text=re.sub(r"\b(?:dt[12]|[^\W\d_]{2,})\b",_word,text,flags=re.I)
    text=re.sub(r"^(?:slt|salut|bonjour|bjr|bsr|cc|merci|ok|bonsoir)[ ,!]+","",text,flags=re.I)
    text=re.sub(r"^(?:tu peux me dire |dis.moi |tu sais )(?=c'est quoi|quels|quelles|comment|pourquoi)","",text,flags=re.I)
    text=re.sub(r"^c'est quoi (?:les |des )?(?:symptômes|signes) (?:du |de )?diabète\b","symptômes du diabète",text,flags=re.I)
    text=re.sub(r"^(?:quels|quelles) (?:sont|st) (?:les )?(symptômes|signes) (?:du |de )?diabète\b",r"\1 du diabète",text,flags=re.I)
    text=re.sub(r"^(?:g|jai|j ai) (?=(?:le|du|une?|la|des|mal|tres|très|soif) )","j'ai ",text,flags=re.I)
    text=re.sub(r"[, ]+s'il (?:te|vous) plaît([ ?.!\s]*)$",r"\1",text,flags=re.I)
    text=re.sub(r"\btype([12])\b",r"type \1",text,flags=re.I)
    text=re.sub(r"\bdiabète t([12])\b",r"diabète de type \1",text,flags=re.I)
    text=re.sub(r"^(?:ça|ca) (?:veut dire quoi|signifie quoi) ","c'est quoi ",text,flags=re.I)
    text=re.sub(r"^(?:et )?(?:c'est quoi|quels sont) (?:les? |ses )?(symptômes|signes|causes|complications)\b",r"\1",text,flags=re.I)
    text=re.sub(r"^et[, ]+", "et ", text, flags=re.I)
    return text.strip() or "?"


_TOPIC = re.compile(r"\b(?:diabete(?: (?:de )?(?:type )?[12]| gestationnel)?|metformine|insuline|hypoglycemie|hyperglycemie|prediabete|hba1c|glycemie|neuropathie|retinopathie|nephropathie|insulinoresistance)\b")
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
    def cues(text):
        normalized=key(clean(text))
        ignored={"pour","avec","dans","quoi","comment","quels","quelles","what","about","that","does","this"}
        return (set(re.findall(r"\b\w{4,}\b",normalized))-ignored,
                set(_TOPIC.findall(normalized))|medicines(normalized))
    terms,subjects=cues(question)
    older=[]
    for index,turn in enumerate(history[:-4]):
        if turn.get("role")!="user":
            continue
        words,topics=cues(turn["content"])
        similarity=len(terms & words)+4*len(subjects & topics)
        older.append((similarity, bool(topics), index))
    top=sorted(i for _,_,i in sorted(older,reverse=True)[:3])
    return [history[i] for i in top]+history[-4:]


_FIX = re.compile(
    r"(?:(?:non|pardon|desole|oups)[, ]+)?"
    r"(?:je (?:voulais dire|parlais (?:de|du)|me suis trompe[e]?)|en fait(?: c'est)?|"
    r"je (?:pensais (?:a|au)|parle (?:de|du))|je corrige|c'etait|rectification|"
    r"correction|plutot|non|pardon)[ ,:]+(?:le |la |l')?"
    r"(.+?)(?:[, ]+(?:et )?pas (?:le |la |l')?(.+))?"
)
_PLAIN = re.compile(r"(?:(?:tu peux |peux.tu )?(?:explique(?:.moi)?|expliquer|reformule|reformuler|redis) )?"
                    r"(?:plus simple(?:ment)?|en (?:mots|termes) simples|sans jargon|en clair)|j'ai (?:rien|pas) (?:compris|pige)")
_VAGUE = re.compile(r"(?:et )?(?:ca|cela|c'est grave|c'est dangereux|combien|pourquoi|apres|c'est quoi|c'est quoi ca|comment ca marche|ca veut dire quoi|lequel|laquelle|symptomes de quoi)")


def _repair(q,history):
    """Build a replacement from known names and intents only."""
    fix=_FIX.fullmatch(q)
    if not fix:
        return None
    def canonical(value):
        if re.fullmatch("type [12]",value):
            return "diabete de "+value
        if _TOPIC.fullmatch(value):
            return value
        return next((m for m in medicines(value) if key(m)==value),None)
    target=canonical(fix[1])
    if not target or (fix[2] and not canonical(fix[2])):
        return None
    if fix[2] and canonical(fix[2])==target:
        return ""
    for turn in reversed(history):
        if turn.get("role")!="user":
            continue
        prior=key(clean(turn["content"]))
        if _ACK.fullmatch(prior):
            continue
        scope=_MODIFIER.fullmatch(prior)
        base=scope[1] if scope else prior
        intents=re.findall(r"\b(?:symptomes|signes|causes|facteurs de risque|prevention|complications|effets secondaires|traitements?)\b",base)
        if len(intents)==1 and not re.search(r"\d|\b(?:sans|pas|si|sauf|pendant|chez|avec|pour|dose|mg|je|ma|mon|enfant\w*|enceinte\w*)\b|[?;]",re.sub(r"\btype [12]\b","",base)):
            revised=_simple(intents[0],[dict(role="user",content=target)])
            if revised:
                return revised.rstrip(" ?")+(" "+scope[2] if scope else "")+" ?"
        if re.match(r"(?:a quoi sert|ca sert a quoi)",base):
            return _simple("ca sert a quoi",[dict(role="user",content=target)])
        break
    return clean(target)


def clarification(question,history,lang):
    if lang=="en":
        return "Which condition, medicine or term do you mean, and what would you like to know about it?"
    for turn in reversed(history):
        if turn.get("role")!="user":
            continue
        prior=clean(turn["content"])
        drugs=sorted(medicines(prior))
        names=drugs if len(drugs)>1 else user_topics([dict(role="user",content=prior)])
        if len(names)==2:
            return f"Quel sujet souhaitez-vous aborder, « {clean(names[0])} » ou « {clean(names[1])} » ?"
        if names:
            break
    if "effets" in key(question):
        return "De quel médicament souhaitez-vous connaître les effets secondaires ?"
    return "De quel sujet parlez-vous ? Précisez le type de diabète, le médicament ou le problème concerné."


_RETURN = re.compile(r"(?:revenons|retour|reviens|on revient) (?:au|a|sur) (?:le |la |l')?"
                     r"(.+?)(?:[, :]+(?:et )?(?:les |la |ses )?(symptomes|causes|signes|complications|"
                     r"effets secondaires|prevention|facteurs de risque|traitements?|reins|yeux|pieds))?")
_MORE = re.compile(r"(?:tu peux |peux.tu )?(?:developpe|developper|precise|plus de details|en detail|"
                   r"explique(?:.moi)? (?:plus|davantage)|dis.m'en plus|et plus precisement)")


def _redirect(q,history):
    # Only resolve an explicit, named topic. Do not copy unrestricted history.
    back=_RETURN.fullmatch(q)
    if back and (_TOPIC.fullmatch(back[1]) or re.fullmatch("type [12]",back[1]) or
                 any(key(m)==back[1] for m in medicines(back[1]))):
        name=clean(("diabete de " if back[1].startswith("type ") else "")+back[1])
        return _simple(back[2],[dict(role="user",content=name)]) if back[2] else name
    # Also accept "pas le type 2, le type 1" without altering other negations.
    reverse=re.fullmatch(r"(?:non[, ]+)?pas (?:le )?((?:diabete de )?type [12])[, ]+(?:mais )?(?:le )?((?:diabete de )?type [12])",q)
    if reverse:
        return _repair("correction "+reverse[2]+" pas "+reverse[1],history)
    return _repair(q,history)


def english(text,history):
    """Resolve only named, unqualified educational intents from user messages."""
    q=key(text)
    if q in {"causes","complications"}:
        prior=next((key(m["content"]) for m in reversed(history) if m.get("role")=="user"),"")
        if not re.search(r"\b(?:what|how|why|diabetes|i meant)\b",prior):
            return None
    fix=re.fullmatch(r"(?:(?:no|sorry)[, ]+)?(?:i meant|i mean|actually|correction)[ ,:]+(?:the )?type ([12])(?: diabetes)?(?:,? not type ([12]))?",q)
    intent=r"(symptoms|signs|risk factors|complications|causes)"
    follow=re.fullmatch(r"(?:and |what about |what are )?(?:the |its )?"+intent,q)
    if not fix and not follow:
        return None
    for turn in reversed(history):
        if turn.get("role")!="user":
            continue
        prior=key(turn["content"])
        if prior in ("thanks","thank you","ok","okay"):
            continue
        if re.search(r"\b(?:with|if|during|without|in|my|child\w*|adult\w*|pregnan\w*|except|unless)\b",prior):
            return ""
        old_fix=re.fullmatch(r"(?:(?:no|sorry)[, ]+)?(?:i meant|i mean|actually|correction)[ ,:]+(?:the )?type ([12])(?: diabetes)?(?:,? not type [12])?",prior)
        types=set(re.findall(r"\btype ([12])\b",prior))
        if old_fix:
            types={old_fix[1]}
        elif "diabetes" in prior and not re.fullmatch(
            r"(?:(?:what is|what are|what causes|tell me about) )?(?:the )?"
            r"(?:(?:symptoms|signs|risk factors|complications|causes) (?:of|for) )?"
            r"(?:type [12] )?diabetes(?: type [12])?(?: symptoms| signs| complications| risk factors| causes)?",prior
        ):
            return ""
        elif fix and "diabetes" not in prior and not re.fullmatch(
            r"(?:and |what about |what are )?(?:the |its )?"+intent,prior
        ):
            return ""
        if len(types)>1 or (fix and fix[1]==fix[2]):
            return ""
        if fix:
            last=re.search(intent,prior)
            if not last:
                return f"What is type {fix[1]} diabetes?"
            types={fix[1]}
            term=last[1]
        elif "diabetes" in prior or old_fix:
            term=follow[1]
        elif re.fullmatch(r"(?:and |what about |what are )?(?:the |its )?"+intent,prior):
            continue
        else:
            return None
        topic=("type "+types.pop()+" " if types else "")+"diabetes"
        return "What are the "+term+(" for " if term=="risk factors" else " of ")+topic+"?"
    return f"What is type {fix[1]} diabetes?" if fix else ""


_SWITCH = re.compile(r"(?:(?:et|sinon) )?(?:(?:la )?meme (?:chose|question)|idem|pareil|c'est pareil)?"
                     r" *(?:pour |avec |concernant |chez )?(?:le |la )?(l'autre type|type [12]|dt[12])")
_SHORT_TOPIC = re.compile(r"(?:et |sinon )?(?:la meme question |idem |pareil )?(?:pour |avec )?"
                          r"(?:le |les |l')?(sommeil|sport|exercice|activite physique|glucides)")


# Questions that leave "with diabetes" unsaid. A special situation in the chat needs its own advice, so these general answers stay out.
_UNSAID = (
    (re.compile(r"(?:et )?(?:quels|quel) aliments? (?:faut[- ]il|dois[- ]je|doit[- ]on|je dois|il faut) (limiter|eviter)"), r"Quels aliments \1 quand on a un diabète ?"),
    (re.compile(r"(?:et )?(?:les fruits,? (?:je peux|on peut|puis[- ]je|peut[- ]on) en manger|(?:puis[- ]je|je peux|peut[- ]on|on peut) manger des fruits|(?:et )?(?:pour )?les fruits)"),
     "Peut-on manger des fruits avec un diabète ?"),
    (re.compile(r"(?:et )?(?:est[- ]ce que )?(?:le sport|l'exercice|la marche|l'activite physique)(?: ca)? (?:aide|est utile|est important)(?:[- ]t[- ]il|[- ]t[- ]elle)?|"
                r"je marche (?:\d{1,3} (?:minutes?|min|heures?|h) )?(?:par jour|tous les jours|chaque jour)[ .,!]*(?:quels sont|c'est quoi) les (?:bienfaits|benefices|avantages)"),
     "Est-ce que l'activité physique aide quand on a un diabète ?"),
)
_SPECIAL_CONTEXT = re.compile(r"\b(?:enceinte|grossesse|gestationnel|allait\w*|bebe|enfants?|fils|fille|\d+ (?:ans|mois)|reins?|renale?s?|dialyse|greff\w*|"
                              r"cancer|coeur|cardiaque|allerg\w*|coeliaque|gluten|jeune|jeuner|ramadan|hypo\w*|malaise|pancreas|chirurgie|opere\w*)\b")


_AGAIN = re.compile(r"(?:(?:ca va|je vais|je me sens) (?:beaucoup )?mieux(?: maintenant)?[ ,.!]*)?(?:merci(?: beaucoup)?[ ,.!]*)?(?:et )?"
                    r"comment (?:(?:puis[- ]je|je peux|peut[- ]on|faire pour) )?(?:eviter|empecher) (?:que (?:ca|cela) (?:recommence|se reproduise|revienne|m'arrive encore)|(?:ca|cela))")


def _unsaid_subject(q,history):
    said=[key(clean(m["content"])) for m in history if m.get("role")=="user"]
    if not any(_SPECIAL_CONTEXT.search(old) for old in said):
        for pattern,full in _UNSAID:
            m=pattern.fullmatch(q)
            if m:
                return m.expand(full) if m.groups() else full
    if _AGAIN.fullmatch(q) and not any(_SPECIAL_CONTEXT.search(re.sub(r"\bhypo\w*|\bmalaise\b","",old)) for old in said):
        last=next((m["content"] for m in reversed(history) if m.get("role")=="user" and not _ACK.fullmatch(key(m["content"]))),"")
        if low_glucose(last) or "hypoglycemie" in user_topics([dict(role="user",content=last)]):
            return "Comment éviter une hypoglycémie ?"
    topic=(user_topics(history) or [""])[-1]
    if topic.startswith("diabete") and "gestationnel" not in topic:
        other=re.fullmatch(r"(?:et )?(?:quelle est |c'est quoi )?la difference avec le type ([12])",q)
        if other and not topic.endswith(other[1]):
            return "Quelle est la différence entre le diabète de type 1 et le diabète de type 2 ?"
        if re.fullmatch(r"(?:et )?comment (?:(?:on|je) (?:le|la) surveille|(?:le|se) surveiller|(?:faut[- ]il|dois[- ]je|peut[- ]on) le surveiller|ca se surveille)",q):
            return "Comment surveiller le diabète ?"
    if topic=="hba1c" and re.fullmatch(r"(?:et )?(?:tous les combien|combien de fois(?: par an)?|a quelle frequence) (?:faut[- ]il|dois[- ]je|doit[- ]on|il faut|on doit)"
                                       r" (?:la |le )?(?:controler|faire|mesurer|refaire|verifier)",q):
        return "Tous les combien faut-il contrôler l'HbA1c ?"
    harmed=re.fullmatch(r"comment le diabete (?:affecte|abime|endommage)(?:[- ]t[- ]il)? les (reins|pieds)",said[-1]) if said else None
    if harmed and re.fullmatch(r"(?:et )?comment (?:les proteger|en prendre soin)",q):
        return f"Comment protéger ses {harmed[1]} ?"
    organ=re.fullmatch(r"(?:et )?(?:pour )?(?:les |le )?(yeux|reins|coeur|pieds)",q)
    if organ and said and re.fullmatch(r"(?:quelles )?(?:sont les )?complications (?:peut[- ]on avoir|possibles|du diabete)?(?: avec le temps)?",said[-1]):
        return "Comment le diabète affecte "+_ORGANS[organ[1]]+" ?"
    return None


def _linked_question(q,history):
    """Only carry a known educational intent, never a reading or an inferred treatment."""
    unsaid=_unsaid_subject(q,history)
    if unsaid:
        return unsaid
    recall=re.fullmatch(r"(?:reprends|reviens sur|retour a|rappelle.moi) (?:ma |la )?(?:derniere |premiere )?question (?:sur|concernant) (?:le |la |l')?(.+)",q)
    if recall:
        subject=key(clean(recall[1]))
        if not _TOPIC.fullmatch(subject):
            return ""
        records=history if "premiere question" in q else reversed(history)
        for turn in records:
            if turn.get("role")!="user":
                continue
            original=clean(turn["content"])
            if subject not in _TOPIC.findall(key(original)):
                continue
            if factsheet.supported(original,"fr") or re.fullmatch(
                    r"(?:symptomes|signes) du diabete de type 1|(?:c'est quoi |a quoi sert )(?:la |l')?(?:metformine|insuline|hba1c)",key(original)):
                return original
            return ""
        return ""
    switch=_SWITCH.fullmatch(q)
    effect=_SHORT_TOPIC.fullmatch(q)
    if not switch and not effect:
        return None
    from .evidence import effect_topic
    for m in reversed(history):
        if m.get("role")!="user":
            continue
        old=key(clean(m["content"]))
        if _ACK.fullmatch(old) or _MORE.fullmatch(old) or _PLAIN.fullmatch(old):
            continue
        if effect:
            if not effect_topic(old):
                return None
            topic={"sommeil":"le sommeil","sport":"le sport","exercice":"l’exercice",
                   "activite physique":"l’activité physique","glucides":"les glucides"}[effect[1]]
            verb={"les glucides":"affectent-ils","l’activité physique":"affecte-t-elle"}.get(topic,"affecte-t-il")
            return f"Comment {topic} {verb} la glycémie ?"
        match=re.fullmatch(r"(?:(?:c'est quoi|qu'est-ce que|quels sont) )?(?:les )?"
                           r"(?:(symptomes|signes|complications|causes|facteurs de risque) )?"
                           r"(?:(?:du|le|de) )?diabete (?:de )?type ([12])",old)
        if not match:
            return "" if switch[1]=="l'autre type" or "meme" in q or "pareil" in q else None
        number=str(3-int(match[2])) if switch[1]=="l'autre type" else switch[1][-1]
        intent=match[1]
        prefix=(_ACCENTS.get(intent,intent)+" du ") if intent else "c'est quoi le "
        return f"{prefix}diabète de type {number} ?"
    return "" if switch and switch[1]=="l'autre type" else None


def resolve(text,history):
    # Replay explicit topic changes so the turn after "revenons au premier
    # sujet" stays on that topic. No state is shared across chats.
    replay=[]
    for turn in history:
        if turn.get("role")=="user":
            old=clean(turn["content"])
            repair=_linked_question(key(old),replay) or _redirect(key(old),replay)
            if repair:
                turn=dict(turn,content=repair)
            elif _BACK.fullmatch(key(old)) or _ORDINAL.fullmatch(key(old)):
                restored=_resolve(old,replay)
                if restored:
                    turn=dict(turn,content=restored)
            elif _MORE.fullmatch(key(old)) or _PLAIN.fullmatch(key(old)):
                continue
        replay.append(turn)
    q=key(text)
    linked=_linked_question(q,replay)
    if linked is not None:
        return linked
    q=re.sub(r"^(?:et )?(?:qu'en est.il (?:de|des)|quid (?:de|des)|et concernant|et niveau|et pour ce qui est (?:de|des)) (?:les |la |ses )?","et ",q)
    if _FOLLOW.fullmatch(q):
        text=q
    repair=_redirect(q,replay)
    if repair is not None:
        return repair
    # A bare topic can be the user's answer to our clarification.
    previous=next((key(clean(t["content"])) for t in reversed(replay) if t.get("role")=="user"),"")
    if _FOLLOW.fullmatch(previous) and not _FOLLOW.fullmatch(q):
        resumed=_repair("correction "+q,replay)
        if resumed and key(resumed)!=q and _simple(previous,replay[:-1])=="":
            return resumed
    if _PLAIN.fullmatch(q) or _MORE.fullmatch(q):
        prefix="Explique en détail " if _MORE.fullmatch(q) else "Explique en mots simples "
        for index in range(len(replay)-1,-1,-1):
            turn=replay[index]
            if turn.get("role")!="user":
                continue
            old=key(clean(turn["content"]))
            if _ACK.fullmatch(old) or _PLAIN.fullmatch(old):
                continue
            topics=set(_TOPIC.findall(old)) | medicines(old)
            if _FOLLOW.fullmatch(old):
                full=_resolve(old,replay[:index])
                return prefix+full if full else ""
            if len(topics)==1:
                topic=topics.pop()
                full=_repair("correction "+topic,[turn])
                return prefix+(full or clean(topic)).rstrip(" ?")+" ?"
            return ""
        return ""
    if _VAGUE.fullmatch(q):
        return ""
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
        if _ACK.fullmatch(old) or _PLAIN.fullmatch(old) or _ACK.fullmatch(key(turn["content"])):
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
    elif subject in ("glycemie","neuropathie","retinopathie","nephropathie"):
        name="la "+subject
        genitive="de "+name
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

