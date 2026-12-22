"""Explicit, reversible deployment of a specific reviewed formulation."""
import os
import bcrypt
from . import config, graph, medical, references, store


def authorized(password):
    key = os.getenv("PUBLICATION_PASSWORD_HASH", "")
    if not key or not config.ADMIN_PASSWORD_HASH or key == config.ADMIN_PASSWORD_HASH or len(password.encode())>72:
        return False
    try:
        return (bcrypt.checkpw(password.encode(),key.encode()) and
                not bcrypt.checkpw(password.encode(),config.ADMIN_PASSWORD_HASH.encode()))
    except ValueError:
        return False


def history(case):
    return graph.run("""MATCH (d:DossierRevue {id:$case})-[:VERSION]->(v)-[:DIFFUSION]->(e:Diffusion)
        RETURN e.action AS action,e.operator AS responsable,e.reference AS attestation,
        e.seq AS avis,v.hash AS version,e.rev AS revision,toString(e.at) AS date,
        coalesce(d.current=v.hash AND v.published=e.id AND v.seq=e.seq,false) AS active
        ORDER BY date DESC""",case=case)


def change(case, body):
    data = medical.detail(case)
    if data["category"] not in {"Relation","Correction","Extraction"}:
        raise ValueError("Règle de sécurité protégée.")
    if body["action"]=="Publier" and len(data["sources"])!=len(data["passages"]):
        raise ValueError("Justificatif retiré.")
    evidence = medical.digest(sorted((p["id"],p["fingerprint"]) for p in data["passages"]))
    # Serialize against both later votes and other publishers. Never accept
    # replacement text, a source or a reviewer from the publication client.
    result = graph.run(medical.CURRENT+"""
        AND d.id=$case AND v.hash=$x.version
        SET v.lock=coalesce(v.lock,0)+1
        WITH d,v WHERE d.current=v.hash AND v.seq=$x.seq AND v.state='Approuvé'
          AND coalesce(v.rev,0)=$x.rev AND v.category IN ['Relation','Correction','Extraction']
        MATCH (v)-[:AVIS]->(a:AvisMedical {state:'Approuvé'}) WHERE a.seq=v.seq
        OPTIONAL MATCH (v)-[:JUSTIFIE_PAR]->(c:Chunk)
        WITH v,a,collect(c.chunk_id) AS ids
        WHERE ($x.action='Retirer' AND v.published IS NOT NULL)
          OR ($x.action='Publier' AND v.published IS NULL AND a.evidence=$proof
          AND size(ids)=size(v.sources) AND a.source IN ids AND all(k IN v.sources WHERE k IN ids)
          AND toLower(trim(a.name))<>toLower(trim($x.operator)))
        CREATE (e:Diffusion {id:randomUUID(),rev:$x.rev+1,operator:$x.operator,
            reference:$x.reference,action:$x.action,seq:v.seq,at:datetime()})
        CREATE (v)-[:DIFFUSION]->(e)-[:AVIS_PUBLIE]->(a)
        SET v.rev=e.rev,v.published=CASE WHEN e.action='Publier' THEN e.id ELSE null END
        RETURN e.id AS id,e.rev AS rev""",case=case,x=body,proof=evidence)
    if not result:
        raise ValueError("Avis périmé, responsable identique, preuve modifiée ou opération déjà enregistrée.")
    return result[0]


def active(passages):
    """Only use a correction alongside its original retrieved source."""
    if not passages:
        return {}
    rows = graph.run(medical.CURRENT+"""
        AND v.published IS NOT NULL AND v.state='Approuvé'
        MATCH (v)-[:DIFFUSION]->(e:Diffusion)-[:AVIS_PUBLIE]->(a:AvisMedical)
        WHERE e.id=v.published AND e.action='Publier' AND a.seq=v.seq AND a.state='Approuvé'
          AND a.source IN $ids AND all(k IN v.sources WHERE EXISTS {
               MATCH (v)-[:JUSTIFIE_PAR]->(:Chunk {chunk_id:k}) })
        RETURN a.source AS source,a.statement AS statement,a.evidence AS evidence,
               v.sources AS sources ORDER BY e.at DESC""",ids=[p["chunk_id"] for p in passages])
    if not rows:
        return {}
    by_id = store.get_kb().by_id
    removed = store.removed_docs()
    result = {}
    for row in rows:
        ids = row["sources"]
        if any(k not in by_id or by_id[k]["metadata"]["doc_id"] in removed for k in ids):
            continue
        if medical.digest(sorted((k,references.fingerprint(by_id[k])) for k in ids))==row["evidence"]:
            result.setdefault(row["source"],[]).append(row["statement"])
    return result
