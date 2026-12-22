"""Bounded multilingual aliases. Never treat partial matches as translations."""
import re
from .emergency import normalize


def folded(text):
    q = normalize(text).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    q = re.sub(r"[\u064b-\u065f\u0670ـ]", "", q)
    return " ".join(q.strip(" ؟?!.,،").split())


_ASK = r"(?:ما (?:هو|هي)|شنو(?:ا| هو| هي| هما)?|واش (?:هو|هي|هما)|وش (?:هو|هي|هما)|wach (?:howa|homa)|wech (?:houwa|howa|homa)|chno(?: howa| homa)?|chno houwa|chniya|c'est quoi)"
_SIGNS = r"(?:اعراض|الاعراض|علامات|العلامات|les symptomes|symptomes|a3rad|l'a3rad)"
_SUBJECT = r"(?:مرض السكري|داء السكري|السكري|السكر|سكري|diabete|diabet|sokkar|sokor|ssokor|sukkar|skker|soker|dt)"
_TYPE = r"(?:(?:من )?(?:النوع|نوع|type|t) ?)?(1|2|الاول|الثاني)"
_EDU = re.compile(rf"(?:{_ASK} )?(?:({_SIGNS}) (?:(?:ديال|تاع|ta3|dyal|dial|du) )?)?{_SUBJECT}(?: ?{_TYPE})?")
_TOPIC = {"الانسولين":"insuline", "انسولين":"insuline", "الميتفورمين":"metformine",
          "ميتفورمين":"metformine", "السكر التراكمي":"HbA1c", "hba1c":"HbA1c",
          "metformine":"metformine", "insuline":"insuline"}


def alias(text):
    """Map a fully recognized Arabic/Darija or mixed question to French."""
    q = folded(text)
    intent = r"(الاسباب|اسباب|المضاعفات|مضاعفات|عوامل الخطر|الوقاية|asbab|l'asbab|moda3afat|mouda3afat|les complications|les causes)"
    if re.search(r"[\u0600-\u06ff]|\b(?:asbab|moda3afat|mouda3afat|chno|dyal|dial|ta3|wach)\b", q):
        match = re.fullmatch(rf"(?:و ?|w |et )?(?:{_ASK} )?{intent}(?: (?:(?:ديال|تاع|dyal|dial|ta3|du|من) )?{_SUBJECT}(?: ?{_TYPE})?)?", q)
        if match:
            term = match[1]
            label = ("causes" if term in {"الاسباب","اسباب","asbab","l'asbab","les causes"}
                     else "facteurs de risque" if term=="عوامل الخطر"
                     else "prévention" if term=="الوقاية" else "complications")
            if match.end(1) == len(q):
                return f"et {label} ?"
            number = {"الاول":"1","الثاني":"2"}.get(match[2], match[2])
            return f"{label} du diabète" + (f" de type {number}" if number else "") + " ?"
        if re.fullmatch(r"(?:و ?|w )?(?:النوع|type) ?(?:الاول|الثاني|[12])", q):
            return "et le type " + ("1" if q.endswith(("الاول","1")) else "2") + " ?"
        if re.fullmatch(r"(?:شنو الفرق بين|ما الفرق بين|chno lfar9 bin) (?:السكري من )?(?:النوع|type) ?(?:1|الاول) (?:و ?|w )(?:(?:النوع|type) ?)?(?:2|الثاني)", q):
            return "différence entre le type 1 et le type 2 ?"
    if not re.search(r"[\u0600-\u06ff]|\b(?:chno|chniya|wach|wech|dyal|dial|ta3|a3rad|sokkar|sokor|ssokor|sukkar|skker|soker)\b",q):
        return None
    # Bare 'sugar' may be a reading, food or diabetes. Do not infer disease.
    if q in ("سكر","السكر","sokkar","sokor","soker"):
        return ""
    m = _EDU.fullmatch(q)
    if m:
        topic = "diabète"
        if m[2]:
            topic += " de type " + {"الاول":"1","الثاني":"2"}.get(m[2],m[2])
        return ("symptômes du " if m[1] else "c'est quoi le ") + topic + " ?"
    if re.fullmatch(rf"(?:و ?|et )?(?:{_ASK} )?{_SIGNS}",q):
        return "et les symptômes ?"
    if re.fullmatch(r"(?:و ?|et )?(?:النوع|type) ?(?:الاخر|l'autre)",q):
        return "et pour l'autre type ?"
    m = re.fullmatch(rf"{_ASK} (.+)",q)
    if m and m[1] in _TOPIC:
        return "c'est quoi " + _TOPIC[m[1]] + " ?"
    return None


def personal_request(text):
    q = folded(text)
    if re.search(r"\b(?:n7bes|nhbes|nzid|nbdel|n9es|nwa9ef|نقص|نزيد|نحبس|نبدل|نوقف) (?:l[' ]?)?(?:insuline?|metformine?|dwa|dose|جرعة|الدواء|الميتفورمين|الانسولين)\b", q):
        return "prescription"
    if re.search(r"(?:شحال|كم|ch7al|chhal|bchhal).{0,42}(?:انسولين|ناخذ|ندير|نحقن|حبة|جرعة|unites?|insulin|metformin|dose|nakhod|nakhed|ndir)|(?:نزيد|نوقف|نحبس|نبدل) (?:الدواء|الانسولين|الجرعة)",q):
        return "prescription"
    if re.search(r"(?:واش|هل|عندي ولا|wach|wech) (?:انا )?(?:عندي|فيا|3andi|3ndi) (?:السكري|السكر|سكري|sokor|sokkar|diabete)",q):
        return "diagnostic"


# Exact lexical replacements only on model prose, before claim verification.
# Never edit verbatim quotations, input, units, numbers or citations.
_FR = {
    "sulfonylureas":"sulfamides hypoglycémiants", "sulphonylureas":"sulfamides hypoglycémiants",
    "sulfonylurea":"sulfamide hypoglycémiant", "sulphonylurea":"sulfamide hypoglycémiant",
    "blood glucose levels":"taux de glucose dans le sang", "blood sugar levels":"taux de sucre dans le sang",
    "blood glucose":"glucose sanguin", "blood sugar":"sucre sanguin",
    "hypoglycemia":"hypoglycémie", "hyperglycemia":"hyperglycémie",
    "insulin":"insuline", "metformin":"metformine", "kidneys":"reins",
}
_TERM = re.compile(r"\b(?:"+"|".join(map(re.escape,_FR))+r")\b",re.I)


def french_prose(text):
    def replace(m):
        value = _FR[m[0].lower()]
        return value.capitalize() if m[0][0].isupper() else value
    return _TERM.sub(replace,text).replace("certaines autres médicaments","certains autres médicaments")

