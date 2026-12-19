"""Closed grammar for qualification of bilingual guideline statements.

An exclusion limits applicability. It never asserts the opposite advice.
Only equivalent conditions are eligible for a direct opposition signal.
"""
import re
from decimal import Decimal
from .terminology import fold

CONDITIONS={
    "MRC":("ckd","chronic kidney disease","maladie renale chronique","mrc"),
    "insuffisance rénale aiguë":("acute kidney injury","aki","insuffisance renale aigue"),
    "insuffisance rénale":("renal impairment","insuffisance renale"),
    "insuffisance cardiaque":("heart failure","insuffisance cardiaque"),
    "insuffisance cardiaque instable":("unstable heart failure","insuffisance cardiaque instable"),
    "grossesse":("pregnancy","grossesse","pregnant","enceinte"),
    "allaitement":("breastfeeding","allaitement"),
    "déshydratation":("dehydration","deshydratation"),
    "contre-indication":("contraindications","contraindication","contraindicated","contre-indique","contre-indication","contre-indications","contre indication"),
    "intolérance":("intolerance","poor tolerance","mauvaise tolerance"),
    "albuminurie":("albuminuria","albuminurie"),
    "hypertension":("hypertension","hypertension arterielle","hta"),
    "rétinopathie diabétique":("diabetic retinopathy","retinopathie diabetique"),
    "hypoglycémie sévère":("severe hypoglycemia","severe hypoglycaemia","hypoglycemie severe"),
    "hypoglycémie":("hypoglycemia","hypoglycaemia","hypoglycemie"),
    "maladie cardiovasculaire":("cardiovascular disease","maladie cardiovasculaire","cvd"),
    "maladie hépatique sévère":("severe liver disease","maladie hepatique severe"),
    "jeûne":("fasting","jeune"),
}
_BY_NAME={a:k for k,aliases in CONDITIONS.items() for a in aliases}
_OP={"<":"<",">":">","<=":"≤",">=":"≥","≤":"≤","≥":"≥",
     "below":"<","under":"<","less than":"<","inferieur a":"<","moins de":"<",
     "above":">","over":">","greater than":">","superieur a":">","plus de":">",
     "at least":"≥","au moins":"≥","at most":"≤","au plus":"≤",
     "inferieur ou egal a":"≤","superieur ou egal a":"≥"}
_INV={"<":"≥",">":"≤","≤":">","≥":"<"}
_BOUND=re.compile(r"(?:(egfr|dfge|estimated glomerular filtration rate|debit de filtration glomerulaire estime|age|aged|ages de) )?"
                  r"(?:is |est )?("+"|".join(sorted(_OP,key=len,reverse=True))+r") *(\d{1,3}(?:[.,]\d+)?) *(years?(?: old)?|ans|ml/min/1[.,]73 *m2)")
_NEG=r"unless|except in cases of|except in|except for|except during|without|in the absence of|sauf en cas de|sauf en cas d'|sauf pendant|sauf si|hors|sans|en l'absence de|en l'absence d'"
_POS=r"if|when|in case of|during|with|in the presence of|en cas de|en cas d'|en presence de|en presence d'|pendant|avec|si"
_MARK=r"(?:"+_NEG+"|"+_POS+r")(?: |(?<='))"
_PREFIX=re.compile(r"("+_MARK+r")(.{1,145}?), (.+)")
_SUFFIX=re.compile(r",? ("+_MARK+r")(.+)")
_GUARD=re.compile(r"\b(?:should|must|doivent|recommended|contraindicated|recommande\w*|deconseille\w*|contre-indique\w*)\b")


def atom(text,exclude):
    text=re.sub(r"^(?:the patient has |the patient is |they have |they are |there is |le patient a |le patient est |le |la |les |un |une |des |du |de |d'|l')","",text)
    text=re.sub(r"^(?:an? |une? |des |d'|l')","",text)
    name=_BY_NAME.get(text)
    if name:
        return name,"absent" if exclude else "présent"
    text=re.sub(r"^(?:aged |ages de )?(\d{1,3}) (?:years(?: old)? or older|ans (?:ou|et) plus)$",r"age ≥\1 ans",text)
    bound=_BOUND.fullmatch(text)
    if not bound:
        return None
    parameter,op,value,unit=bound.groups()
    renal=unit.startswith("ml")
    if renal != (parameter not in (None,"age","aged","ages de")):
        return None
    value=Decimal(value.replace(",","."))
    if value<=0 or (not renal and value>125):
        return None
    op=_OP[op]
    if exclude:
        op=_INV[op]
    return ("DFGe (mL/min/1,73 m²)" if renal else "âge (ans)"),op+format(value.normalize(),"f")


def conditions(marker,text):
    exclude=bool(re.fullmatch(_NEG,marker.strip()))
    # Only conjunctions of inclusions and lists of exclusions are unambiguous.
    sep=r" (?:or|ou) " if exclude else r" (?:and|et) "
    parts=re.split(sep,text)
    criteria=[atom(part,exclude) for part in parts]
    if not all(criteria) or len(criteria)>4:
        return None
    return criteria


def qualified(line,parse_base):
    if not _GUARD.search(fold(line)):
        return
    q=fold(line).removeprefix("- ").removeprefix("• ")
    if not q.endswith("."):
        return
    q=q[:-1]
    clauses=[]
    prefix=_PREFIX.fullmatch(q)
    if prefix:
        clauses.append(prefix.group(1,2))
        q=prefix[3]
    # Peel from the right. A scope such as "adults with diabetes" is part
    # of the base statement, not an extra condition.
    for _ in range(3):
        if parse_base(q+"."):
            break
        found=False
        for m in reversed(list(re.finditer(r"(?=,? ("+_MARK+r"))",q))):
            suffix=_SUFFIX.fullmatch(q[m.start():])
            if suffix and conditions(*suffix.groups()):
                clauses.append(suffix.groups())
                q=q[:m.start()].rstrip(",")
                found=True
                break
        if not found:
            break
    if not parse_base(q+"."):
        for m in re.finditer(r"(?= ("+_MARK+r"|and |et ))",q):
            tail=re.fullmatch(r" (.+?) ((?:should |must |doivent |ne doivent ).+)",q[m.start():])
            if not tail:
                continue
            candidate=q[:m.start()]+" "+tail[2]
            if parse_base(candidate+"."):
                marker="with " if m[1] in ("and ","et ") else m[1]
                clauses.append((marker,tail[1][len(m[1]):]))
                q=candidate
                break
    base=parse_base(q+".")
    if not base or not clauses:
        return
    criteria=[]
    for marker,text in clauses:
        parsed=conditions(marker,text)
        if not parsed:
            return
        criteria.extend(parsed)
    present={k for k,v in criteria if v=="présent"}
    absent={k for k,v in criteria if v=="absent"}
    if (("insuffisance cardiaque instable" in present and "insuffisance cardiaque" in absent)
        or ("hypoglycémie sévère" in present and "hypoglycémie" in absent)):
        return
    if len(criteria)>4 or len({k for k,_ in criteria})!=len(criteria):
        return
    scope,*rest=base
    suffix=" ; ".join(k+" "+v for k,v in sorted(criteria))
    return (scope+" | "+suffix,*rest)



def partial_overlap(a,b):
    """Only compare bounds on identical dimensions. Never merge a broader population."""
    if a==b or " | " not in a or " | " not in b:
        return False
    def split(value):
        base,terms=value.split(" | ",1)
        return base,dict(part.rsplit(" ",1) for part in terms.split(" ; "))
    pop,left=split(a)
    other,right=split(b)
    if pop!=other or left.keys()!=right.keys():
        return False
    for name,x in left.items():
        y=right[name]
        if x==y:
            continue
        if x[0] not in "<≤>≥" or y[0] not in "<≤>≥":
            return False
        if (x[0] in "<≤")==(y[0] in "<≤"):
            continue
        lower,upper=(x,y) if x[0] in ">≥" else (y,x)
        lo,hi=Decimal(lower[1:]),Decimal(upper[1:])
        if lo>hi or (lo==hi and (lower[0]==">" or upper[0]=="<")):
            return False
    return True
