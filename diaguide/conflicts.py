"""Medical review candidates are derived from active documents, never from patient chats."""
import hashlib
import json
import re
from functools import lru_cache
from . import references
from itertools import combinations
from . import comparison, graph, store, terminology
from .emergency import normalize

MED="Médicaments"
COMP="Complications"
TOPICS={
 "sglt-renal":(MED,"Inhibiteurs SGLT2 · maladie rénale chronique",
               "Distinguer les critères de fonction rénale, l’albuminurie, les traitements associés et les alternatives. Vérifier la portée des conditions."),
 "statin-age":(MED,"Statines · âge et accès aux traitements",
               "Comparer la borne d’âge, la population, la force de la recommandation et la condition d’accès aux traitements. Une possibilité n’est pas une obligation."),
 "glyburide":(MED,"Glibenclamide / glyburide · restrictions d’emploi",
             "Deux dénominations du même médicament (MeSH D005905). Vérifier les populations et les précautions propres à chaque extrait. L’absence de mention ne vaut pas autorisation."),
 "met-first":(MED,"Metformine · place en première intention",
              "Comparer l’indication initiale, les alternatives et les conditions de prescription."),
 "met-renal":(MED,"Metformine · fonction rénale",
              "Distinguer initiation, poursuite, adaptation et arrêt. Vérifier les unités et la normalisation à la surface corporelle."),
 "sglt-hf":(MED,"Inhibiteurs SGLT2 · insuffisance cardiaque",
            "Vérifier la population, les contre-indications, la tolérance et les critères cardiovasculaires."),
 "insulin":(MED,"Insuline · diabète de type 1",
            "Vérifier la portée de la recommandation générale, sans en déduire de posologie."),
 "sulfo":(MED,"Sulfamides · risque d’hypoglycémie",
          "Vérifier si le comparateur et la durée d’action sont les mêmes."),
 "eyes":(COMP,"Rétinopathie · dépistage",
         "Comparer le premier examen, la fréquence de suivi, le type de diabète et les exceptions ophtalmologiques."),
 "feet":(COMP,"Pied diabétique · surveillance",
         "Distinguer une inspection à chaque visite d’un bilan du risque et des soins spécialisés."),
 "kidney":(COMP,"Néphropathie · dépistage",
           "Vérifier les examens concernés, le type de diabète et l’ancienneté de la maladie."),
 "target":("Suivi","HbA1c · objectifs","Vérifier les critères d’inclusion, les exclusions et les opérateurs."),
 "frequency":("Suivi","HbA1c · fréquence","Comparer un minimum annuel, un intervalle et une fréquence conditionnelle."),
}
# Match complete statements, including exceptions and the following sentence when needed.
# These are review anchors, not chat prompts or executable clinical thresholds.
RULES=[
 ("sglt-renal","renal","DT2 et MRC · DFGe et/ou albuminurie, alternative GLP-1","recommend",r"9\.10 In adults with type 2 diabetes who have chronic kidney disease \(CKD\) [^\n]{1,180}?and/or albuminuria\), an SGLT2 inhibitor or GLP-1 RA [^\n]{1,230}?\(irrespective of A1C\) \(Fig\. 9\.4\)\."),
 ("sglt-renal","renal","MRC · traitement IEC/ARAII, sous condition de DFG","consider",r"En présence d’une maladie rénale chronique chez un patient sous traitement opti-<br>mal \(IEC/ARAII\), [^\n]{1,180}?si le<br>débit de filtration glomérulaire le permet, la prescription d’un iSGLT2[^\n]{1,250}?\(grade A\)\."),
 ("statin-age","prevention","DT2 · borne incluse, accès aux traitements","conditional",r"Statins are recommended for all people with type 2 diabetes 40 years old or older, but only if this does not negatively impact access to glucose-lowering and blood pressurelowering medication\."),
 ("statin-age","prevention","Borne stricte · possibilité évoquée","may",r"If you are over 40 years old, you may need to take medicine, such as a statin, to lower your cholesterol levels and protect your heart\."),

 ("glyburide","use","Maladie rénale chronique · glyburide","caution",r"Glyburide: generally not recommended in CKD\b"),
 ("glyburide","use","Âge, foie, hypoglycémie et activité professionnelle · glibenclamide","caution",r"Glibenclamide is not recommended in:\s+- people aged 60 years or older\s+- people with severe liver disease\s+- in patients for whom hypoglycaemia is a concern [^\n]{1,190}\s+- people who drive or operate machinery as part of their job\."),
 ("met-first","first","DT2 · hors considérations supplémentaires","historical",r"For individuals with type 2 diabetes who require initiation [^\n]{1,510}?historically has been the first-line treatment for type 2 diabetes \(93,94\)\."),
 ("met-first","first","DT2 · première intention","recommend",r"La metformine reste à ce jour le traitement recommandé [^\n]{1,300}?\(grade C\)\."),
 ("met-first","first","Après les mesures hygiéno-diététiques","recommend",r"Metformin does not cause weight gain [^\n]{1,240}?diet and physical activity\."),
 ("met-renal","initiation","DFGe · initiation puis traitement en cours","adjust",r"Importantly, metformin should not be started [^\n]{1,330}?stopped once eGFR is [^\n]{1,65}?\(99\)\."),
 ("met-renal","continuation","DFG · contre-indication et adaptation","adjust",r"La metformine est contre indiquée lorsque le débit de filtration glomérulaire [^\n]{1,180}?les doses\."),
 ("sglt-hf","heart","DT2 · insuffisance cardiaque · fraction d’éjection","recommend",r"In adults with type 2 diabetes who have heart failure \(HF\) [^\n]{1,300}?an SGLT2 inhibitor is recommended [^\n]{1,190}?\(irrespective of A1C\)"),
 ("sglt-hf","heart","DT2 · insuffisance cardiaque · tolérance","recommend",r"Tout patient DT2 et ayant une insuffisance cardiaque [^\n]{1,280}?hospitalisation pour insuffisance cardiaque \(5\)\."),
 ("insulin","insulin","Diabète de type 1","essential",r"Insulin treatment is essential for individuals with type 1 diabetes [^\n.]+\."),
 ("insulin","insulin","Diabète de type 1","essential",r"If you have type 1 diabetes, you must take insulin because [^\n.]+\."),
 ("sulfo","risk","Durée d’action et puissance","risk",r"Les épisodes hypoglycémiques surviennent plus fréquemment avec les sulfamides [^\n.]+glibenclamide[^\n.]+\."),
 ("sulfo","risk","Comparaison de deux sulfamides","risk",r"Hypoglycaemia is a possible side-effect of sulfonylurea, [^\n.]+glibenclamide[^\n.]+\."),
 ("eyes","screen","DT2 · dès le diagnostic","annual",r"Un examen ophtalmologique annuel est indispensable chez tous les diabétiques de type 2 [^\n.]+\."),
 ("eyes","screen","DT2 · dès le diagnostic","biennial_conditional",r"People with type 2 diabetes should be screened for retinopathy [^\n]+biennially thereafter, or as recommended by an ophthalmologist,[\s\S]{1,200}?fundus photography\."),
 ("eyes","screen","La plupart des personnes diabétiques","annual_conditional",r"Most people with diabetes should see an eye care professional once a year [^.]+\. Your own health care team may [^.]+\."),
 ("feet","exam","Consultation · recherche d’ulcères","visit",r"Examine feet for ulcers at every visit\."),
 ("feet","exam","Consultation · examen des pieds","visit",r"Ask your health care team to check your feet at each visit\."),
 ("kidney","screen","DT2 · analyses urinaires ou DFGe","annual",r"People with type 2 diabetes should be screened once a year [^\n.]+prognostic ability\)\."),
 ("kidney","screen","DT2 ou DT1 selon ancienneté","annual",r"You should get tested every year for kidney disease if you\s+have type 2 diabetes\s+have had type 1 diabetes for more than 5 years\s+Health care professionals use blood and urine tests to check for kidney disease\."),
 ("kidney","creatinine","Créatinine sérique","minimum",r"Dosage de la créatinine sérique au moins une fois par an quel que soit [^\n.]+\."),
]
COMPILED=[(*rule[:-1],re.compile(rule[-1])) for rule in RULES]


def finding(p,action,scope,value,quote):
    m=p["metadata"]
    return dict(id=p["chunk_id"],doc=m["doc_id"],org=comparison.publisher(p),year=str(m["annee"]),
                title=m["titre"],url=m["url"],section=m.get("section",""),quote=quote,
                action=action,scope=scope,value=value,content=hashlib.sha256(p["texte"].encode()).hexdigest())


def classify(a,b):
    if a["action"]!=b["action"]:
        return "Actions distinctes"
    if a["scope"]!=b["scope"]:
        return "Contextes distincts"
    if a["value"]==b["value"]:
        return "Concordance à vérifier"
    if {a["value"],b["value"]}=={"yes","no"}:
        return "Opposition possible"
    return "Écart à vérifier"


def intervals(p):
    for quote,parsed in terminology.statements(p["texte"]):
        if not parsed:
            continue
        scope,stage,name,negative,months=parsed
        if stage=="examiner" and months and not negative and name in terminology.TESTS and name not in ("surveillance continue du glucose","autosurveillance glycémique"):
            key=terminology.TESTS[name]
            yield key,finding(p,name,scope,str(months)+" mois",quote)


def build(by_id):
    groups={}
    metadata = {p["chunk_id"]:p["metadata"] for p in by_id.values()}
    for p in by_id.values():
        for key,f in intervals(p):
            groups.setdefault(key,{}).setdefault((f["doc"],f["scope"],f["action"],f["value"]),f)
        for key,action,scope,value,pattern in COMPILED:
            for m in pattern.finditer(p["texte"]):
                f=finding(p,action,scope,value,m[0])
                groups.setdefault(key,{}).setdefault((f["doc"],scope,m[0]),f)
        for key in ("target","frequency"):
            for r in comparison.extract(p,key):
                f=finding(p,key,comparison._SCOPES[r.scope][0],r.operator+" "+r.value+" "+r.unit,r.quote)
                groups.setdefault(key,{}).setdefault((f["doc"],r.scope,r.quote),f)
    dynamic={}
    for a,b in comparison.opposition_pairs(by_id.values(),partial=True):
        identity=a.scope+a.metric
        if a.scope!=b.scope:
            identity+=b.scope+a.passage["chunk_id"]+b.passage["chunk_id"]
        key="opposed-"+hashlib.sha256(identity.encode()).hexdigest()[:16]
        cat=MED if re.search("glibenclamide|SGLT2|GLP-1|metformin|glp|sglt|insulin|statin|aspirin|sulf|drug|medication|medicament|therapy|traitement",a.metric) else COMP
        concept=a.metric.split(" · ")[1] if " · " in a.metric else None
        if concept in terminology.TERMS and concept not in terminology.TESTS:
            cat=MED
        if terminology.TESTS.get(concept)=="frequency":
            cat="Suivi"
        dynamic[key]=(cat,"Avis opposés · "+a.metric,"Confirmer la population, le geste, les exclusions et les dates avant de conclure.")
        if a.scope!=b.scope:
            dynamic[key]=(cat,"Chevauchement · "+a.metric,"Vérifier les bornes et les exceptions dans la zone commune. Ne pas généraliser aux deux populations.")
        for r in (a,b):
            f=finding(r.passage,r.metric,r.scope,r.value,r.quote)
            groups.setdefault(key,{}).setdefault((f["doc"],r.value),f)
    cases={}
    for key,group in groups.items():
        for a,b in combinations(sorted(group.values(),key=lambda x:x["id"]),2):
            if a["doc"]==b["doc"]:
                continue
            if a["org"]==b["org"]:
                if a["value"]==b["value"] or not references.distinct_editions(
                        metadata[a["id"]], metadata[b["id"]]):
                    continue
            category,title,question=(dynamic if key in dynamic else TOPICS)[key]
            flag=classify(a,b)
            if key in dynamic and flag!="Opposition possible":
                if a["value"]==b["value"] or a["scope"]==b["scope"]:
                    continue
                flag="Chevauchement à vérifier"
            if key=="target" and a["value"]!=b["value"]:
                flag="Critères à comparer"
            case=dict(topic=key,category=category,title=title,question=question,flag=flag,sources=[a,b])
            version=hashlib.sha256(json.dumps(case,sort_keys=True).encode()).hexdigest()
            cid="CF-"+version[:16]
            cases[cid]=dict(case,id=cid,version=version)
    return cases


@lru_cache(maxsize=1)
def _cases(kb,removed):
    return build({k:p for k,p in kb.by_id.items() if p["metadata"]["doc_id"] not in removed})


def cases():
    return _cases(store.get_kb(),frozenset(store.removed_docs()))


def queue():
    rows=graph.run("""MATCH (a:AvisConflit) WHERE a.version IN $versions
        WITH a ORDER BY a.seq DESC WITH a.version AS version, head(collect(a)) AS latest
        RETURN version, latest.state AS state, latest.seq AS seq""",
        versions=[v["version"] for v in cases().values()])
    current={row["version"]:row for row in rows}
    result=[]
    for cid,v in cases().items():
        latest=current.get(v["version"],{})
        item={k:v[k] for k in ("id","category","title","flag","version")}
        result.append(dict(item,chronology=references.chronology(*v["sources"]),state=latest.get("state","En attente"),seq=latest.get("seq",0),
                           publishers=" / ".join(f"{s['org']} {s['year']}" for s in v["sources"])))
    order=["Opposition possible","Chevauchement à vérifier","Écart à vérifier","Actions distinctes","Critères à comparer","Contextes distincts"]
    return sorted(result,key=lambda r:(r["flag"] not in order, order.index(r["flag"]) if r["flag"] in order else 9,r["title"]))


def detail(cid):
    v=cases()[cid]
    by_id=store.get_kb().by_id
    history=graph.run("""MATCH (a:AvisConflit {version:$version})
        RETURN a.name AS medecin,a.qualification AS qualification,a.seq AS seq,a.state AS decision,
               a.reason AS justification,a.reference AS reference,toString(a.at) AS date ORDER BY seq DESC""",
        version=v["version"])
    sources=[{**s, **references.locate(by_id[s["id"]],s["quote"]), "text":by_id[s["id"]]["texte"]} for s in v["sources"]]
    return dict(v,chronology=references.chronology(*sources),history=history,sources=sources,seq=history[0]["seq"] if history else 0)


# Lock the same pair in stable order before checking the sequence. Only review events
# are created. No clinical edge, publication state or emergency rule is modified.
VOTE="""MATCH (c:Chunk) WHERE c.chunk_id IN $sources
    WITH c ORDER BY c.chunk_id
    SET c.conflictLock=coalesce(c.conflictLock,0)+1
    WITH collect(c) AS evidence WHERE size(evidence)=2
    OPTIONAL MATCH (old:AvisConflit {version:$x.version})
    WITH evidence,coalesce(max(old.seq),0) AS lastSeq WHERE lastSeq=$x.seq
    CREATE (a:AvisConflit {id:randomUUID(),caseId:$cid,version:$x.version,seq:lastSeq+1,
       name:$x.name,qualification:$x.qualification,state:$x.state,reason:$x.reason,
       reference:$x.reference,at:datetime(),snapshot:$snapshot})
    FOREACH (c IN evidence | CREATE (a)-[:EXAMINE]->(c))
    RETURN a.seq AS seq,a.state AS state"""


def decide(cid,body):
    case=cases()[cid]
    if body["version"]!=case["version"]:
        raise ValueError("Les extraits ont changé.")
    result=graph.run(VOTE,cid=cid,x=body,sources=[s["id"] for s in case["sources"]],
                     snapshot=json.dumps(case,ensure_ascii=False))
    if not result:
        raise ValueError("Avis plus récent ou source retirée. Actualisez le dossier.")
    return result[0]

def topic(question):
    q=normalize(question)
    if re.search(r"\b(?:mon|ma|mes|je|moi|my|i|me|enfants?|child\w*|pregnan\w*|enceinte|grossesse|dose\w*|posologie|dosage|inject\w*|mg|treatment change)\b",q):
        return None
    if "glibenclamide" in terminology.mentions(q) and re.search("precaution|restriction|contre.indic|recomm|caution|avoid|eviter|confli|contradi",q):
        return "glyburide"
    if re.search(r"\b(?:statin|statine)s?\b",q) and re.search(r"\b(?:age|ages|ans|older|years|acces|access)\b",q):
        return "statin-age"
    if ("sglt2" in q or "inhibiteurs SGLT2" in terminology.mentions(q)) and re.search(
            r"\b(?:ckd|mrc|chronic kidney disease|maladie renale chronique)\b",q):
        return "sglt-renal"
    if "metformin" in q:
        if re.search("rein|renal|kidney|dfg|egfr",q):
            return "met-renal"
        if re.search("intention|premiere ligne|first.line|initial",q):
            return "met-first"
    if ("sglt2" in q or "inhibiteurs SGLT2" in terminology.mentions(q)) and re.search("heart failure|insuffisance cardiaque",q):
        return "sglt-hf"
    if "insulin" in q and re.search(r"\b(?:type ?1|dt1)\b",q):
        return "insulin"
    if re.search("sulfamide|sulfonylurea|glibenclamide",q) and "hypogly" in q:
        return "sulfo"
    if re.search("depist|screen|surveillance|control|frequen|examen|exam|check|suivi|how often|interval|visite",q):
        if re.search("retinop|ophtalm|yeux|œil|oeil|eye",q):
            return "eyes"
        if re.search("pieds?|feet|foot",q):
            return "feet"
        if re.search("renal|rein|nephrop|kidney|albumin",q):
            return "kidney"
    return None


def match(question,by_id):
    key=topic(question)
    if not key:
        return []
    wanted=comparison.requested(question)
    if len(wanted)==1:
        return []
    if not wanted and not comparison.explicit(question) and key!="eyes":
        return []
    if key=="eyes" and re.search("retinopathie connue|existing|deja|laser|traitement|treatment|type ?1",normalize(question)):
        return []
    rows={}
    for p in by_id.values():
        org=comparison.publisher(p)
        if wanted and org not in wanted:
            continue
        for k,action,scope,value,pattern in COMPILED:
            if k!=key:
                continue
            m=pattern.search(p["texte"])
            if m:
                rows.setdefault(org,comparison.Finding(k,scope,action,value,"clinical",m[0],p))
    if len(rows)<2 or set(wanted)-rows.keys():
        return []
    return [rows[org] for org in (wanted or list(rows))]


def describe(rows,lang):
    key=rows[0].metric
    english=lang=="en"
    if key=="eyes":
        explanations={"biennial_conditional":("Dépistage à partir du diagnostic du DT2, puis tous les deux ans ou selon l’ophtalmologiste","Type 2 screening from diagnosis, then every two years or as directed by the ophthalmologist"),
                      "annual":("Examen annuel dès le diagnostic du DT2","Annual eye exam from type 2 diagnosis"),
                      "annual_conditional":("Examen annuel pour la plupart des personnes, avec adaptation individuelle","Annual exam for most people, subject to individual exceptions")}
        lines=[("The intervals and exceptions must be interpreted in context." if english else "Les intervalles et les exceptions sont à interpréter dans leur contexte.")]
    else:
        explanations={}
        lines=[("The publications cover different conditions or clinical actions. This comparison cannot determine individual care."
                if english else "Les publications sont à interpréter selon le contexte et le geste étudié. Cette comparaison ne fixe pas de conduite individuelle.")]
    labels={
        "use":"Restrictions on use of glibenclamide (glyburide)",
        "first":"First-line treatment and eligibility","initiation":"Initiation and subsequent use by indexed kidney function",
        "continuation":"Contraindications and adjustments by kidney function","heart":"Type 2 diabetes and heart failure",
        "insulin":"Role of insulin in type 1 diabetes","risk":"Hypoglycemia risk with sulfonylureas",
        "exam":"Foot checks during visits","screen":"Kidney screening and eligibility","creatinine":"Serum creatinine testing"}
    if key=="sglt-renal":
        lines[0]=("These excerpts differ in eligibility criteria and available alternatives. They do not establish a contradiction."
                  if english else "Les critères d’éligibilité et les alternatives diffèrent. Ces extraits ne suffisent pas à établir une contradiction.")
    if key=="statin-age":
        lines[0]=("The wording differs in the age boundary, strength of advice and access conditions. This does not establish a contradiction."
                  if english else "Les textes diffèrent sur la borne d’âge, la force de la recommandation et les conditions d’accès. Cela ne démontre pas une contradiction.")
    if key=="glyburide":
        lines[0]=("Glyburide and glibenclamide are two names for the same medication. These excerpts concern different circumstances, not conflicting instructions."
                  if english else "Glyburide et glibenclamide désignent le même médicament. Les contextes cités diffèrent. Ces extraits ne démontrent pas de contradiction.")
    years = {references.year(row.passage["metadata"]["annee"]) for row in rows}
    if len(years)>1 or None in years:
        lines.append("Check the editions. Dates alone cannot establish which guidance applies."
                     if english else "Vérifiez les éditions. La date seule ne permet pas de trancher.")
    for i,row in enumerate(rows,1):
        m=row.passage["metadata"]
        if key=="sglt-renal":
            labels["renal"]="eGFR and/or albuminuria, GLP-1 alternative" if row.value=="recommend" else "Background ACE inhibitor/ARB therapy and GFR condition"
        if key=="statin-age":
            labels["prevention"]="Inclusive age boundary and access condition" if row.value=="conditional" else "Strict age boundary, possible use"
        label=explanations[row.value][int(english)] if key=="eyes" else (labels[row.operator] if english else row.scope)
        if english and key=="glyburide":
            label="Glyburide · chronic kidney disease" if "rénale" in row.scope else "Glibenclamide · age, liver disease, hypoglycemia and occupation"
        lines.append(f"{comparison.publisher(row.passage)} ({m['annee']}) — {label} [{i}].")
    lines.append("Do not change treatment or follow-up based on this comparison. Discuss it with a clinician." if english else
                 "Ne modifiez pas votre traitement ou votre suivi sur cette base. Demandez un avis médical.")
    return "\n\n".join(lines)
