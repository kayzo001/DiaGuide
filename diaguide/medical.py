"""Source-preserving clinical review projection. No writer here publishes clinical facts."""
import hashlib
import json
import re
from collections import defaultdict
from functools import lru_cache
from . import config, graph, store
from .emergency import normalize

# Equivalent review statements only. The archived edges and prior decisions remain intact.
GROUPS = {16:[50],71:[178],78:[180],118:[268],243:[269],31:[32,33],57:[56],119:[314],200:[201],338:[337],
          407:[783],401:[20]}
# Broader/narrower concepts, context or formulation differs. Never inherit evidence.
RELATED = {29,59,61,107,135,248,257,289,322,323,343,428,453,463,503,567,568,569,
           576,577,582,636,809,823,839,917,919,926,970}
STATES = ("En attente","À préciser","Approuvé","Rejeté")
def ident(i):
    return f"DG-{i:04d}"

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def clean(s):
    return " ".join(normalize(s).split())

def projection(rows):
    by={x["id"]:x for x in rows}
    heads={ident(i):ident(k) for k,v in GROUPS.items() for i in v}
    members=defaultdict(list)
    mapping=[]
    for x in rows:
        key=x["id"]
        state=x["status"]
        if state in {"MEDECIN","PROPOSITION"}:
            head=heads.get(key,key)
            kind="Fusion" if key!=head else "Dossier"
        elif state=="RENVOI":
            ref=x["batch4"]["link"]
            head=heads.get(ref,ref)
            kind="Voisin" if int(key[3:]) in RELATED else "Variante"
        else:
            head=""
            kind="Archive"
        if head:
            if by[head]["status"] not in {"MEDECIN","PROPOSITION"}:
                raise ValueError("Invalid canonical case")
            members[head].append((x,kind))
        mapping.append(dict(id=key,head=head,kind=kind,status=state,source=x.get("previous_chunk",x["chunk"]),review_source=x["chunk"],
                            original=f"{x['subject']} → {x['type']} {x['direction']} → {x['target']}"))
    cases=[]
    for head,items in sorted(members.items()):
        root=by[head]
        primary=sorted([x for x,t in items if t in ("Dossier","Fusion")], key=lambda x:x["id"]!=head)
        y=root.get("revision",{})
        category="Correction" if y else ("Relation" if root["eligible"] else "Acidocétose")
        proposed=root["fix"] if y else f"{root['subject']} → {root['type']} → {root['target']}"
        # An audit group's sources come only from full claims, never cross-references.
        cases.append(dict(id=head,category=category,priority=min(x["priority"] for x in primary),
            statement=proposed,subject=root["subject"],predicate=y.get("relation",root["type"]),
            target=y.get("target",root["target"]),sl=y.get("sl",{"DG-0056":"Symptome","DG-0259":"Complication","DG-0260":"Complication"}.get(head,root["sl"])),tl=y.get("tl",root["tl"]),
            scope="\n".join(dict.fromkeys(x["reason"] for x in primary)),
            question=root["question"],members=[x["id"] for x in primary],
            variants=[x["id"] for x,t in items if t=="Variante"],
            related=[x["id"] for x,t in items if t=="Voisin"],
            sources=sorted({x["chunk"] for x in primary}),
            search=" ".join(f"{x['id']} {x['subject']} {x['target']} {x['doc']}" for x,_ in items)))
    return cases,mapping

@lru_cache(maxsize=1)
def records(stamp):
    path=config.CHUNKS_PATH.with_name("review.json")
    return {x["id"]:x for x in json.loads(path.read_text(encoding="utf8"))["rows"]}

def registry():
    path=config.CHUNKS_PATH.with_name("review.json")
    return records(path.stat().st_mtime_ns)

def rules(chunks):
    items=graph.run("""MATCH (s:Entite)-[r]->(t:Urgence)
        WHERE r.source IS NOT NULL AND type(r) IN ['SIGNE_DE','DECLENCHE']
        RETURN s.key AS key,s.nom AS name,t.nom AS target,r.source AS doc,type(r) AS typ,
        s.suffisant AS single,s.conditions AS conditions,s.alias AS aliases,s.regle AS code ORDER BY s.key""")
    out=[]
    for x in items:
        code=x["code"] or ("SIG-"+clean(x["key"]).replace(" ","-"))
        opts=[k for k,m in chunks.items() if m["doc_id"]==x["doc"]]
        note="Vérifier le seuil, l’opérateur, les unités et les conditions associées."
        if x["code"]=="RG 09":
            note+=" Écart signalé entre le comparateur et les conditions du prototype et ceux de la HAS. Trancher explicitement."
        if not x["code"]:
            note=("Le prototype traite ce signe comme suffisant." if x["single"] else
                  "Le prototype attend plusieurs signes.")+" Variantes détectées : "+", ".join(x["aliases"] or [])
        out.append(dict(id=code,category="Urgence",priority="P1",subject=x["name"],predicate=x["typ"],
            target=x["target"],sl="SeuilGlycemique" if x["code"] else "Symptome",tl="Urgence",
            statement=f"{x['name']} → {x['target']}",scope=note,question="Examiner la règle et documenter la section exacte. Aucun déclenchement automatique.",
            members=[],variants=[],related=[],sources=sorted(opts),search=x["doc"],rule_hash=digest(x)))
    return out

def save_cases(cases,tx):
    # The evidence set and clinical wording form an immutable review version.
    for c in cases:
        c["skey"]=concept(c["subject"])
        c["tkey"]=concept(c["target"])
        c["version"]=digest({k:v for k,v in c.items() if k not in ("version","search")})
    tx.run("""UNWIND $rows AS x MERGE (d:DossierRevue {id:x.id})
        MERGE (v:VersionRevue {hash:x.version})
        ON CREATE SET v += x, v.state='En attente', v.seq=0, v.created=datetime()
        SET d.current=x.version, v.search=x.search
        MERGE (d)-[:VERSION]->(v)
        MERGE (s:ConceptRevue {key:x.skey})
        MERGE (t:ConceptRevue {key:x.tkey})
        MERGE (v)-[:SUJET {role:x.sl}]->(s)
        MERGE (v)-[:CIBLE {role:x.tl}]->(t)
        WITH v,x UNWIND x.sources AS cid MATCH (c:Chunk {chunk_id:cid})
        MERGE (v)-[:JUSTIFIE_PAR]->(c)""",rows=cases).consume()

def sync(active):
    cases,mapping=projection(list(registry().values()))
    chunks={c["chunk_id"]:c["metadata"] for c in store.load_chunks() if c["chunk_id"] in active}
    cases.extend(rules(chunks))
    def persist(tx):
        tx.run("""MATCH (d:DossierRevue) WHERE NOT d.id STARTS WITH 'EXT-'
            AND NOT d.id IN $ids REMOVE d.current""",ids=[c["id"] for c in cases]).consume()
        tx.run("MATCH (:TraceRevue)-[a:RATTACHE_A]->(:DossierRevue) DELETE a").consume()
        save_cases(cases,tx)
        tx.run("""UNWIND $rows AS x MERGE (t:TraceRevue {id:x.id}) SET t += x
                 WITH t,x MATCH (d:DossierRevue {id:x.head})
                 MERGE (t)-[a:RATTACHE_A]->(d) SET a.role=x.kind""",rows=mapping).consume()
    with graph.driver().session() as sess:
        sess.execute_write(persist)

CURRENT="""MATCH (d:DossierRevue)-[:VERSION]->(v:VersionRevue) WHERE d.current=v.hash """
def queue():
    return graph.run(CURRENT+"""
        OPTIONAL MATCH (v)-[:JUSTIFIE_PAR]->(c:Chunk)
        WITH d,v,count(c) AS n
        RETURN d.id AS id,v.category AS category,v.priority AS priority,v.statement AS statement,
        v.predicate AS predicate,v.state AS state,v.search AS search,
        n=size(v.sources) AND n>0 AS available, size(v.members) AS members
        ORDER BY priority,id""")

def detail(case_id):
    rows=graph.run(CURRENT+"""AND d.id=$cid
        OPTIONAL MATCH (v)-[:JUSTIFIE_PAR]->(c:Chunk)
        RETURN properties(v) AS entry,collect(c.chunk_id) AS available""",cid=case_id)
    if not rows:
        raise KeyError(case_id)
    v=rows[0]["entry"]
    v.pop("created",None)
    v.pop("search",None)
    available=set(rows[0]["available"])
    v["passages"]=[]
    removed=store.removed_docs()
    for c in store.load_chunks():
        if c["chunk_id"] in available and c["metadata"]["doc_id"] not in removed:
            m=c["metadata"]
            v["passages"].append(dict(id=c["chunk_id"],doc=m["doc_id"],section=m.get("section",""),
                                      url=m.get("url",""),text=c["texte"]))
    v["originals"]=[]
    for key in v["members"]+v["variants"]+v["related"]:
        x=registry()[key]
        v["originals"].append(dict(id=key,subject=x["subject"],relation=x["type"],direction=x["direction"],
            target=x["target"],source=x["chunk"],original_source=x.get("previous_chunk",x["chunk"]),
            reason=x["reason"],quote=x.get("revision",{}).get("anchor",x["anchor"])))
    if v["members"]:
        v["previous"]=graph.run("""MATCH ()-[r]->() WHERE r.audit_id IN $ids AND r.decision IS NOT NULL
            RETURN r.audit_id AS dossier,r.reviewer AS responsable,r.decision AS decision,
            toString(r.reviewed_at) AS date,r.evidence AS preuve""",ids=v["members"])
    v["history"]=history(case_id)
    return v

def history(case_id=None):
    return graph.run("""MATCH (d:DossierRevue)-[:VERSION]->(v)-[:AVIS]->(a:AvisMedical)
        WHERE $cid IS NULL OR d.id=$cid
        RETURN d.id AS id,v.hash AS version, v.statement AS proposition,a.seq AS numero,
        a.statement AS formulation,a.state AS decision,a.name AS medecin,a.qualification AS qualification,
        a.reason AS justification,a.reference AS reference,a.source AS passage,toString(a.at) AS date
        ORDER BY date DESC""",cid=case_id)

def decide(case_id,body):
    data=detail(case_id)
    if (body["version"]!=data["hash"] or body["seq"]!=data["seq"]
        or len(data["passages"])!=len(data["sources"])
        or body["source"] not in {p["id"] for p in data["passages"]}):
        raise ValueError("Dossier modifié ou source retirée.")
    if body["state"]=="Approuvé" and body["statement"].strip()!=data["statement"].strip():
        prior=data["history"]
        if not any(h["version"]==data["hash"] and h["numero"]==data["seq"] and
                   h["decision"]=="À préciser" and h["formulation"]==body["statement"] for h in prior):
            raise ValueError("Enregistrer la reformulation à préciser avant approbation.")
    # Acquire the version write lock before checking the optimistic sequence.
    result=graph.run(CURRENT+"""AND d.id=$cid AND v.hash=$x.version
        SET v.lock=coalesce(v.lock,0)+1
        WITH d,v WHERE v.seq=$x.seq AND d.current=v.hash
        MATCH (v)-[:JUSTIFIE_PAR]->(c:Chunk)
        WITH v,collect(c.chunk_id) AS ids WHERE size(ids)=size(v.sources) AND $x.source IN ids
        CREATE (a:AvisMedical {id:randomUUID(),name:$x.name,qualification:$x.qualification,
            state:$x.state,reason:$x.reason,statement:$x.statement,reference:$x.reference,
            source:$x.source,at:datetime(),seq:v.seq+1})
        CREATE (v)-[:AVIS]->(a)
        SET v.seq=a.seq,v.state=a.state RETURN a.id AS id""",cid=case_id,x=body)
    if not result:
        raise ValueError("Conflit de version.")
    return result[0]

# Conservative equivalences, never inferred from spelling similarity alone.
ALIASES = (
    ("diabete de type 1","type 1 diabetes","diabete type 1","t1dm","dt1","type 1 diabetes mellitus"),
    ("diabete de type 2","type 2 diabetes","diabete type 2","t2dm","dt2","type 2 diabetes mellitus"),
    ("diabete gestationnel","gestational diabetes","gestational diabetes mellitus"),
    ("diabete","diabetes","diabetes mellitus"),("insuline","insulin"),("metformine","metformin"),
    ("hypoglycemie","hypoglycemia","hypoglycaemia","hypoglycemies","low blood glucose"),
    ("hyperglycemie","hyperglycemia","hyperglycaemia"),("acidocetose diabetique","diabetic ketoacidosis","dka"),
    ("sulfonylurees","sulfonylureas","sulfonylurea","sulphonylureas","sulphonylurea"),
    ("glycemie","blood glucose","blood sugar"),("polyurie","polyuria"),("polydipsie","polydipsia"),
    ("sglt2 inhibitors","sglt-2 inhibitors","inhibiteurs des sglt-2","sglt2i","sglt2 inhibitor"),
    ("insulin analogues","insuline analogs","insulin analogs"),("vitamin b12 deficiency","carence en vitamine b12"),
    ("retinopathie","retinopathy"),("nephropathie","nephropathy"),("neuropathie","neuropathy"),
    ("a1c","hba1c","a1c test"),("ogtt","oral glucose tolerance test"))
def token(s):
    return re.sub(r"[\W_]+"," ",clean(s)).strip()
LEXICON={token(t):group[0] for group in ALIASES for t in group}
def concept(s):
    return LEXICON.get(token(s),token(s))

SCHEMA={
    "FACTEUR_RISQUE_DE":("FacteurRisque",("Maladie","TypeDiabete","Complication")),
    "SIGNE_POSSIBLE":("Symptome",("Maladie","TypeDiabete","Complication","EvenementGlycemique")),
    "OPTION_POUR":("Medicament",("Maladie","TypeDiabete")),
    "RISQUE_ASSOCIE":("Medicament",("EffetIndesirable","Complication")),
    "COMPLICATION_POSSIBLE":("Complication",("Maladie","TypeDiabete")),
    "DEPISTE":("Examen",("Maladie","TypeDiabete")),
    "MESURE":("Examen",("ParametreBiologique",)),
    "ASSOCIEE_A":("Affection",("Maladie","TypeDiabete"))}
FAMILY={"FACTEUR_RISQUE_DE":"SIGNE_DE","SIGNE_POSSIBLE":"SIGNE_DE","OPTION_POUR":"TRAITE",
        "RISQUE_ASSOCIE":"PROVOQUE","COMPLICATION_POSSIBLE":"COMPLIQUE","DEPISTE":"DIAGNOSTIQUE",
        "MESURE":"DIAGNOSTIQUE","ASSOCIEE_A":"COMPLIQUE"}
CUES={"FACTEUR_RISQUE_DE":"risk|risque|contribu","SIGNE_POSSIBLE":"symptom|symptome|sign|signe",
      "OPTION_POUR":"treat|trait|therap|prescri","RISQUE_ASSOCIE":"risk|risque|cause|effect|effet",
      "COMPLICATION_POSSIBLE":"complication|cause","DEPISTE":"screen|depist","MESURE":"measur|mesur",
      "ASSOCIEE_A":"associ"}
UNSAFE=re.compile(r"\b(no|not|never|without|isn t|doesn t|cannot|can t|ne|pas|peu|negative|absence|ni|aucun\w*|jamais|sans|contre indication|contraindicat\w*|versus|vs|compar\w*|placebo|trial|essai|lower|less|moins|reduced|decrease\w*|dimin\w*|reduction|avoid|eviter|non|except|sauf|if|si|unless|mg|mmol|dose\w*|units?|unites?)\b")
def signature(subject,typ,target):
    return concept(subject),FAMILY.get(typ,typ),concept(target)

@lru_cache(maxsize=1)
def blocked(stamp):
    excluded=set()
    for x in records(stamp).values():
        excluded.add(signature(x["subject"],x["type"],x["target"]))
        rev=x.get("revision")
        if rev and rev["relation"]:
            excluded.add(signature(rev["subject"],rev["relation"],rev["target"]))
    return excluded

def extract_candidates(chunk,data):
    if not isinstance(data,dict) or not isinstance(data.get("relations"),list):
        raise ValueError("Expected a list of relations")
    if len(data["relations"])>10:
        raise ValueError("Too many candidates")
    text=" ".join(chunk["texte"].split())
    sentences=set(re.split(r"(?<=[.!?])\s+",text))
    excluded=blocked(config.CHUNKS_PATH.with_name("review.json").stat().st_mtime_ns)
    cases={}
    for r in data["relations"]:
        fields=("source","relation","cible","sl","tl","preuve")
        if not isinstance(r,dict) or not all(isinstance(r.get(k),str) for k in fields):
            continue
        s,typ,t,sl,tl,quote=(" ".join(r[k].split()) for k in fields)
        if typ not in SCHEMA or sl!=SCHEMA[typ][0] or tl not in SCHEMA[typ][1]:
            continue
        if quote not in sentences or not 16<=len(quote)<=500 or any(c in quote for c in "|<>;:!?") or not quote.endswith("."):
            continue
        if any(len(token(a))<3 or len(a)>100 or not re.search(r"(?<!\w)"+re.escape(a)+r"(?!\w)",quote,re.I) for a in (s,t)):
            continue
        if any(" "+token(a)+" " in " "+token(b)+" " for a,b in ((s,t),(t,s))):
            continue
        if any(re.search(r"\b(?:dka|urgence|emergency|coma|ketoacidosis|acidocetose|threshold|seuil)\b",token(a)) for a in (s,t)):
            continue
        if UNSAFE.search(token(quote)) or not re.search(r"\b("+CUES[typ]+")",token(quote)):
            continue
        sig=signature(s,typ,t)
        if sig in excluded or sig[0]==sig[2]:
            continue
        # One separate, unpublished case for each canonical triple and evidence context.
        cid=chunk["chunk_id"]
        code="EXT-"+digest([sig,chunk["metadata"]["doc_id"],token(quote)])[:24]
        cases.setdefault(code,dict(id=code,category="Extraction",priority="P2",members=[],related=[],variants=[],
            subject=s,target=t,sl=sl,tl=tl,predicate=typ,statement=f"{s} → {typ} → {t}",
            sources=[cid],scope=quote,search=chunk["metadata"]["doc_id"],
            question="Vérifier attribution, sens, portée et population dans le texte complet."))
    return list(cases.values())

def stage(chunk,data):
    cases=extract_candidates(chunk,data)
    def persist(tx):
        lock=tx.run("""MATCH (c:Chunk {chunk_id:$cid}) SET c.extraction_version=2,c.extrait=true
            RETURN c.chunk_id AS id""",cid=chunk["chunk_id"]).single()
        if not lock:
            raise ValueError("Unknown chunk")
        accepted=[]
        for c in cases:
            found=tx.run("""MATCH (d:DossierRevue)-[:VERSION]->(v:VersionRevue)
                WHERE v.hash=d.current AND v.skey=$s AND v.tkey=$t AND v.predicate=$p
                AND (v.state='Rejeté' OR d.id=$id) RETURN d.id LIMIT 1""",
                s=concept(c["subject"]),t=concept(c["target"]),p=c["predicate"],id=c["id"]).single()
            if not found:
                accepted.append(c)
        save_cases(accepted,tx)
        return len({concept(c[k]) for c in accepted for k in ("subject","target")}),len(accepted)
    with graph.driver().session() as sess:
        return sess.execute_write(persist)
