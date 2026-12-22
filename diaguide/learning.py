"""Resolve explicit learning requests without inferring a patient's profile."""
import re

from . import conversation as c, dialogue, evidence, factsheet, language

_SIMPLE = re.compile(
    r"(?:j'ai (?:pas|rien) (?:compris|pige)|j'ai du mal a comprendre|je (?:ne )?comprends? pas|"
    r"j'ai pas capte|en plus simple|en gros|en bref|resume(?: moi)?|je debute|"
    r"explique(?:[ -]moi)? (?:simplement|comme (?:a un debutant|si je debutais))|"
    r"simplifie(?: un peu)?|i (?:don't|didn't|do not) understand|in plain english|in simple terms|"
    r"explain (?:it |that )?(?:simply|in simple terms)|make it simpler|simpler please|"
    r"بسطها|بسط ليا|ببساطة|ما فهمتش|مفهمتش|ma fhemtch|mafhemtch|bssit|basset lia)"
)
_DEEP = re.compile(
    r"(?:je connais (?:deja )?les bases|va plus loin|plus de precisions|"
    r"explique(?:[ -]moi)? en detail|en profondeur|more detail[s]?|go deeper|"
    r"tell me more|explain (?:it |that )?in detail|in detail|بالتفصيل|زيد شرح|زيد وضح|zid chre7|zid chrah)"
)
_NUMBER = re.compile(
    r"(?:(?:reprends|reviens sur|developpe|explique|explique[ -]moi) )?"
    r"(?:(?:la |ma )?(premiere|deuxieme|seconde|troisieme|quatrieme) question|"
    r"(?:le )?(premier|deuxieme|second|troisieme|quatrieme) point|"
    r"(?:explain |go back to )?(?:the )?(first|second|third|fourth) (?:question|point)|"
    r"(?:la |le )?(?:question|point) (?:numero )?([1-4]))"
)
_ORDER = ({"premiere","premier","first","1"},{"deuxieme","seconde","second","2"},
          {"troisieme","third","3"},{"quatrieme","fourth","4"})


def preference(text):
    q = language.folded(text)
    if _SIMPLE.fullmatch(q) or c._PLAIN.fullmatch(q):
        return "simple"
    if _DEEP.fullmatch(q) or c._MORE.fullmatch(q):
        return "detailed"


def split_request(text):
    """Only remove a separate style instruction, never a clinical clause."""
    parts = re.split(r"\s*[:,،]\s*", text.strip(), maxsplit=1)
    if len(parts) == 2 and all(parts):
        for instruction, question in (parts, parts[::-1]):
            style = preference(instruction)
            if style:
                return style, question
    return preference(text), text


def educational(text):
    # No general history replay. Only whole public topics recognized by
    # the existing extractors are eligible, with their population intact.
    if factsheet.supported(text, "en"):
        return text, "en"
    clean = c.clean(text)
    if factsheet.supported(clean, "fr") or re.fullmatch(
        r"(?:symptomes|signes) du diabete de type 1|(?:(?:c'est quoi|a quoi sert|que signifie) )?"
        r"(?:la |l')?(?:metformine|insuline|hba1c|glycemie|hypoglycemie|hyperglycemie)", c.key(clean)
    ):
        return clean, "fr"
    if re.fullmatch(r"(?:what is|what does) (?:metformin|insulin|a1c|hypoglycemia|hyperglycemia)(?: mean)?", c.key(text)):
        return text, "en"
    if evidence.effect_topic(text) or evidence.mechanism(text):
        return text, "en" if re.match(r"(?i)^(how|what|why|does)\b", text) else "fr"


def numbered(text):
    return _NUMBER.fullmatch(c.key(text))


def educational_parts(parts):
    """Allow a short second part only after an unambiguous educational anchor."""
    if not 2 <= len(parts) <= 4:
        return []
    questions = []
    for part in parts:
        known = educational(part)
        if not known and questions:
            prior, lang = questions[-1]
            previous = [dict(role="user", content=prior)]
            if lang == "fr" and c._FOLLOW.fullmatch(c.key(c.clean(part))):
                resolved = c.resolve(c.clean(part), previous)
            elif lang == "en":
                resolved = c.english(part, previous)
            else:
                resolved = None
            if resolved:
                known = educational(resolved)
        if not known:
            return []
        questions.append(known)
    return questions


def choices(history, lang):
    for turn in reversed(history):
        if turn.get("role") != "user":
            continue
        _, prior = split_request(turn["content"])
        if numbered(prior) or preference(prior) or c.key(prior) in {"merci","thanks","ok","thank you","d'accord"}:
            continue
        parts = dialogue.questions(prior)
        if not educational_parts(parts):
            return []
        labels = (["Première", "Deuxième", "Troisième", "Quatrième"] if lang=="fr"
                  else ["First", "Second", "Third", "Fourth"])
        return [label+" question" for label in labels[:len(parts)]]
    return []


def recall(text, history):
    """Return None to keep the normal resolver, an empty subject to clarify."""
    number = numbered(text)
    if not number and not preference(text):
        return None
    for turn in reversed(history):
        if turn.get("role") != "user":
            continue
        _, prior = split_request(turn["content"])
        if number and numbered(prior):
            continue
        if preference(prior) or c.key(prior) in {"merci","ok","thanks","thank you","d'accord"}:
            continue
        parts = dialogue.questions(prior)
        if number:
            pos = next(i for i, names in enumerate(_ORDER) if number[number.lastindex] in names)
            if not parts and c._BACK.fullmatch(c.key(text)):
                return None
            if not parts or len(parts) > 4 or pos >= len(parts):
                return "", "en" if number[3] else "fr"
            # An unscreened or dependent part cannot be silently detached.
            questions = educational_parts(parts)
            if not questions:
                return "", "en" if number[3] else "fr"
            return questions[pos]
        if parts:
            return "", "en" if factsheet.supported(parts[0], "en") else "fr"
        return educational(prior)
    return ("", "en" if number[3] else "fr") if number else None


_EN_EFFECT = re.compile(
    r"(?:and |what about |how about |same question for )(sleep|exercise|physical activity|carbs|carbohydrates)"
)


def short_effect(question):
    q = c.key(question)
    en = _EN_EFFECT.fullmatch(q)
    if en:
        return f"How can {en[1]} affect blood glucose?", "en"
    fr = c._SHORT_TOPIC.fullmatch(q)
    if fr:
        subject = {"sommeil":"du sommeil", "sport":"du sport", "exercice":"de l’exercice",
                   "activite physique":"de l’activité physique", "glucides":"des glucides"}[fr[1]]
        return f"Quel est l’effet {subject} sur la glycémie ?", "fr"


def effect_followup(question, history):
    """A short factor can inherit only the exact blood glucose predicate."""
    candidate = short_effect(question)
    if not candidate:
        return None
    for turn in reversed(history):
        if turn.get("role") != "user":
            continue
        prior = turn["content"]
        if preference(prior) or c.key(prior) in {"merci", "thanks", "ok", "thank you", "d'accord"}:
            continue
        if evidence.effect_topic(prior) or dialogue.shared_effect(prior):
            return candidate
        break
    return None


def context(history):
    """Remember an explicitly selected subquestion for later follow-ups."""
    result = []
    for index, turn in enumerate(history):
        if turn.get("role") == "user":
            _, question = split_request(turn["content"])
            if _NUMBER.fullmatch(c.key(question)):
                chosen = recall(question, history[:index])
                if chosen and chosen[0]:
                    question = chosen[0]
            else:
                effect = effect_followup(question, result)
                if effect:
                    question = effect[0]
            if question != turn["content"]:
                turn = dict(turn, content=question)
        result.append(turn)
    return result

