"""Select complementary, self-contained statements from active educational sources.

Unrecognized content words remain mandatory search terms. Never cache questions
or model outputs. Exact source offsets and publication state are checked again
after generation.
"""
import re
from functools import lru_cache

from . import combined, conversation, evidence
from .emergency import normalize

# Search equivalents only. They do not provide text for the model's answer.
_GROUPS = (
    ("blood glucose","blood sugar","glucose","glycemie"),
    ("high blood glucose","high blood sugar","hyperglycemie","hyperglycemia","glycemie elevee"),
    ("high blood pressure","hypertension","hypertension arterielle"),
    ("heart","cardiaque","cardiaques","cardiovasculaires","cardiovasculaire","coeur","cœur","cardiovascular"),
    ("smoking","tabagisme","tabac","fumer"),
    ("sleep","sleeping","sommeil","dormir"),
    ("long term","prolonged","chronic","prolonge","chronique","de longue duree"),
    ("too much or too little","disrupted","perturbe","perturbees"),
    ("kidney","kidneys","reins","rein","renal","renale","renales","renaux"),
    ("feet","foot","pieds","pied"),
    ("ulcer","ulcers","ulcere","ulceres"),
    ("reduced sensation","loss of sensation","insensitive","perte de sensibilite"),
    ("poor circulation","poor blood flow","not having enough blood flowing","mauvaise circulation"),
    ("heal","healing","cicatrisation","guerison"),
    ("delay","delays","impairs","make it hard","make it difficult","hinder","slows","retarde"),
    ("damage","damages","endommager","endommagent","abimer"),
    ("eye","eyes","yeux","oculaire","oculaires"),
    ("nerve","nerves","nerfs","nerveux","nerveuses"),
    ("cholesterol","cholesterolemie"),
)
_ALIASES = {alias:group[0] for group in _GROUPS for alias in group}
_PHRASES = re.compile(r"\b(?:"+"|".join(sorted(_ALIASES,key=len,reverse=True))+r")\b")
_SKIP = set("""how why what explain can could do does might may affect affects influence influences
contribute contributes link links linked impact effects effect relationship interact control
diabetes diabetic complications problems people individuals the an a in for on with of and to
is are that between comment pourquoi explique expliquer quels quel quelle quelles contribuent
ils il elles elle affectent peuvent peut effet effets influence influencent chez personnes
diabete diabetiques diabetique le la les de l d un une des du sur en et a au aux entre""".split())
_UNSAFE = re.compile(r"\b(?:without|sans|nor|neither|non|ne|no|personal|women|men|woman|man|"
                     r"take|taking|dosage|stop|check|ask|call|avoid|contact|seek|yourself|"
                     r"medicines?|medications?|drugs?|surgery|alcohol|alcool|instead|whereas|"
                     r"always|never|either|severe|acute|only|emergenc\w*|under|overdose|unless)\b")
_START = re.compile(r"^(?:This|These|They|That|Such|It|As a result|In addition|Instead|Also|"
                    r"However|For example|Therefore|Consequent|Its|Their|Your|You)\b")
_MODAL = re.compile(r"\b(?:can|could|may|might|peut|peuvent|pourrait|pourraient)\b")


@lru_cache(maxsize=4096)
def _source_terms(sentence):
    return frozenset(terms(sentence))


def terms(text):
    cleaned = evidence.words(text)
    cleaned = _PHRASES.sub(lambda m: _ALIASES[m[0]].replace(" ","_"),cleaned)
    return [t.replace("_"," ") for t in cleaned.split() if t not in _SKIP]


def _blocked(text, *, statement=False):
    if statement:
        # An alternative in a complete statement is not a request to choose
        # between treatments. Keep clinical restrictions and negations blocked.
        text = re.sub(r"\b(?:risks?|risques?|or|ou)\b"," ",text)
        text = text.replace("not having enough blood flowing","insufficient blood flow")
        text = re.sub(r", but you can learn ways to\b",", learn ways to",text)
    return any(rule.search(text) for rule in (evidence._SENSITIVE,evidence._LIMIT,
               evidence._EXCEPTION,evidence._SPECIAL,_UNSAFE))


def eligible(question):
    q = normalize(question)
    if (not re.search(r"\b(and|et)\b",q) or re.search(r"[;:/]|\?\s*\w",q)
            or _blocked(q) or conversation.medicines(question)):
        return False
    return 3 <= len(set(terms(q))) <= 9


def candidates(active, needed):
    for p in active.values():
        if not p["metadata"].get("doc_id","").startswith(("NIDDK_","OMS_DIABET","WHO_HEARTS_D_EN")):
            continue
        for block in evidence.sections(p["texte"]):
            if block.startswith(("-","*","#","•")) or evidence._EXCEPTION.search(normalize(block)):
                continue
            for sentence in re.split(r"(?<=\.)\s+",block):
                if (not 45<=len(sentence)<=420 or not sentence.endswith(".")
                        or not sentence[0].isupper() or _START.search(sentence)):
                    continue
                hits = needed & _source_terms(sentence)
                if len(hits)<2 or _blocked(normalize(sentence),statement=True) or conversation.medicines(sentence):
                    continue
                yield p, sentence, hits


def select(question, active):
    if not eligible(question):
        return None
    ordered = list(dict.fromkeys(terms(question)))
    needed = set(ordered)
    # Both sides of the conjunction need direct evidence about the SAME
    # outcome. Sharing just a factor or an incidental word is insufficient.
    left_q,right_q = re.split(r"\b(?:and|et)\b",normalize(question),maxsplit=1)
    bound = re.split(r"\b(?:affect\w*|influenc\w*|contribut\w*|contribu\w*|interact\w*|"
                     r"damage|harm|endommage\w*|impact|alter|change|modify|affecter)\b",right_q,maxsplit=1)
    if len(bound)!=2:
        return None
    first,second,outcome = map(lambda s:set(terms(s)),(left_q,bound[0],bound[1]))
    if not first or not second or not outcome:
        return None
    best = None
    score = None
    rows = list(candidates(active,needed))
    for i,(p,a,left) in enumerate(rows):
        for q,b,right in rows[i+1:]:
            if (left|right != needed or not left & right or not left-right or not right-left
                    or p["metadata"]["doc_id"]==q["metadata"]["doc_id"]):
                continue
            if not (left & right & outcome):
                continue
            forward = first <= left-right and second <= right-left
            if not forward and not (first <= right-left and second <= left-right):
                continue
            rank = (len(left & right),min(len(left),len(right)),-len(a)-len(b))
            if score is None or rank>score:
                best = [(p,dict(p,texte=a)),(q,dict(q,texte=b))]
                if not forward:
                    best.reverse()
                score = rank
    return best


def covers_topics(question, answer):
    return set(terms(question)) <= set(terms(answer))


_ORGAN = r"(?:les |le )?(?:yeux|reins|pieds|nerfs|cœur|coeur)"
_SHORT = re.compile(rf"et (?:pour |au niveau (?:des |du )|sur )?({_ORGAN}(?: et {_ORGAN})?)")
_FACTOR = r"(?:le |la |l['’])?(?:diab[eè]te|hyperglyc[eé]mie|hypertension(?: art[eé]rielle)?|tabagisme|ob[eé]sit[eé]|cholest[eé]rol [eé]lev[eé])"
_PAIR = re.compile(rf"comment ({_FACTOR} et {_FACTOR}) "
                   rf"(?:(?:affectent|touchent|endommagent|ab[iî]ment)(?:-ils|-elles)? {_ORGAN}(?: et {_ORGAN})?"
                   rf"|contribuent(?:-ils|-elles)? aux complications cardiovasculaires du diab[eè]te)",re.I)


def followup(question, history):
    """Retain both explicit subjects for an organ switch, never a patient detail."""
    request = _SHORT.fullmatch(conversation.key(question))
    if not request:
        return None
    organs = re.findall(r"yeux|reins|pieds|nerfs|cœur|coeur", request[1])
    target = " et ".join(("le " if t in ("coeur","cœur") else "les ")+t for t in organs)
    for turn in reversed(history):
        if turn.get("role") != "user":
            continue
        previous = " ".join(turn["content"].strip(" .?!\n").split())
        if _SHORT.fullmatch(conversation.key(previous)):
            continue
        match = _PAIR.fullmatch(previous)
        if not match:
            return None
        result = f"Comment {match[1]} affectent-ils {target} ?"
        if combined.scope(result,"fr") or (len(organs)==1 and eligible(result)
                                            and len(set(terms(match[1])))==2):
            return result
        return None


def french_focus(question):
    """Keep explicit coordinated subjects separate in the model's instructions."""
    pair = re.match(rf"comment ({_FACTOR}) et ({_FACTOR}) ",question,re.I)
    if not pair:
        return ""
    return (f" Phrase 1 : uniquement {pair[1]}. Phrase 2 : uniquement {pair[2]}."
            " Dans chaque phrase, précise l’effet sur l’organe demandé, sans énumérer les autres organes.")


def french_questions(question, excerpts):
    """Bind the two independent questions to their respective evidence, in source order."""
    pair = re.fullmatch(rf"comment ({_FACTOR}) et ({_FACTOR}) affectent(?:-ils|-elles)? "
                        rf"({_ORGAN}(?: et {_ORGAN})?)\s*\??",question.strip(),re.I)
    if not pair or len(excerpts)!=2:
        return question
    subjects=list(pair.groups()[:2])
    parsed=combined.scope(question,"fr")
    if parsed and parsed[0][0] not in combined._hits(subjects[0],combined._CONDITIONS):
        subjects.reverse()
    requests=[]
    for i,(subject,excerpt) in enumerate(zip(subjects,excerpts),1):
        q=f"Source {i} : quel effet peut avoir {subject} sur {pair[3]} ?"
        if not parsed:
            if re.search(r"\brisk\b",excerpt["texte"],re.I):
                q+=" Conserve le mot « risque »."
            if excerpt["texte"].startswith("Over time,"):
                q+=" Commence par « Avec le temps »."
        requests.append(q)
    return "\n".join(requests)


def source_order(raw):
    """Reorder intact independent claims only. Never change citation numbers."""
    lines=raw.splitlines()
    if (len(lines)==2 and [re.findall(r"\[(\d+)\]",line) for line in lines]==[["2"],["1"]]
            and not any(re.search(r"(?i)^(?:it|this|that|they|also|however|ceci|cela|il|elle|ils|elles|mais|aussi)\b",line)
                        for line in lines)):
        return "\n".join(reversed(lines))
    return raw


def complete(question, lines, excerpts, lang):
    if len(lines)!=2 or len(excerpts)!=2:
        return False
    needed = set(terms(question))
    hits = [needed & _source_terms(e["texte"]) for e in excerpts]
    for i,line in enumerate(lines):
        if re.findall(r"\[(\d+)\]",line)!=[str(i+1)]:
            return False
        text = normalize(re.sub(r"\[\d+\]","",line))
        if (_blocked(text,statement=True) or conversation.medicines(text) or
                needed & set(terms(text)) != hits[i]):
            return False
        if _MODAL.search(normalize(excerpts[i]["texte"])) and not _MODAL.search(text):
            return False
        if re.search(r"\brisk\b",normalize(excerpts[i]["texte"])) and not re.search(r"\b(?:risks?|risques?|chances?)\b",text):
            return False
        if lang=="fr" and re.search(r"\b(?:the|your|can|may|and|raises|blood|heart|smoking)\b",text):
            return False
        if re.search(r"\b(?:ne|jamais|cannot|can't|won't|always|definitely|certainement|guarantees?|"
                     r"take|talk|manage|learn|know|keep|follow|try|devez|prenez|consultez)\b",text):
            return False
        for pattern in (r"\b(?:too much or too little|too little or too much|trop ou trop peu)\b",
                        r"\b(?:over time|avec le temps|au fil du temps|a long terme|sur le long terme|sur la duree)\b",
                        r"\b(?:walking|walk|marcher|marche)\b",r"\b(?:long.term|prolonged|prolonge|chronique)\b"):
            if re.search(pattern,normalize(excerpts[i]["texte"])) and not re.search(pattern,text):
                return False
    return True

