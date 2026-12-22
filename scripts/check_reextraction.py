"""Audit complete local runs and stage only curated, source-bound records in a test graph."""
import csv
from collections import Counter,defaultdict
import json
import os
from pathlib import Path
import sys

from diaguide import medical, graph, store, references
from scripts.reextract import inventory,save


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def csv_out(path, rows):
    if not rows:
        return
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),delimiter=";")
        w.writeheader()
        for row in rows:
            w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v
                        for k,v in row.items()})


def check(folder, stage=False):
    manifest, expected=inventory()
    chunks={p["chunk_id"]:p for p in store.load_chunks()}
    docs={x["doc"] for x in manifest.values()}
    seen=set()
    raw=[]
    links={}
    occurrences=Counter()
    passed=Counter()
    reviewed=read(folder/"curation.json")
    candidates=defaultdict(list)
    records=[]
    for root in [folder,folder/"headings"]:
        header=read(root/"manifest.json")
        if {k:v["fingerprint"] for k,v in header["manifest"].items()}!={k:v["fingerprint"] for k,v in manifest.items()}:
            raise ValueError("Evidence changed")
        for path in sorted(root.glob("batch-*.json")):
            batch=read(path)
            inputs=batch["inputs"]
            doc=batch["doc"]
            if batch["reason"]!="stop" or len(batch["output"]["relations"])>=10:
                raise ValueError(f"Check for incomplete inference in {path}")
            for quote,ids in inputs.items():
                # Identical sentences may recur within one source chunk. Check
                # multiplicity before collapsing their common citation key.
                if not ids or Counter(ids)!=Counter(expected[doc][quote]):
                    raise ValueError("Source mismatch")
                for cid in set(ids):
                    if (cid,quote) in seen:
                        raise ValueError("Duplicate inference batch")
                    seen.add((cid,quote))
            for row in batch["output"]["relations"]:
                occurrences[doc]+=1
                quote=" ".join(row["preuve"].split())
                ids=inputs.get(quote,[])
                # Resolve formatting differences only for traceability. Never admit a partial quote.
                anchor=medical.token(quote)
                similar=[q for q in inputs if len(anchor)>=24 and " "+anchor+" " in " "+medical.token(q)+" "]
                aligned=quote if ids else (similar[0] if len(similar)==1 else "")
                matches=medical.extract_candidates(chunks[ids[0]],{"relations":[row]}) if ids else []
                if not ids:
                    status="Preuve non identique à la source"
                elif row["source"] in (row["sl"],row["tl"]) or row["cible"] in (row["sl"],row["tl"]):
                    status="Catégorie à la place du terme"
                elif matches:
                    status="Admissible techniquement"
                    passed[doc]+=1
                else:
                    status="Rejet du schéma, du sens, du contexte ou doublon"
                raw.append(dict(document=doc,lot=str(path.relative_to(folder)),**row,original=aligned,passages=", ".join(dict.fromkeys(inputs.get(aligned,[]))),
                                controle=status,action="Exclure la sortie brute"))
    if seen!={(k,q) for k,x in manifest.items() for q in x["eligible"]}:
        raise ValueError("Missing inference batch")
    for decision in reviewed:
        cid=decision["cid"]
        p=chunks[cid]
        q=decision["quote"]
        if (cid,q) not in seen or q not in " ".join(p["texte"].split()):
            raise ValueError("Unverified review source")
        ref=references.locate(p,q)
        m=p["metadata"]
        key=decision["id"]
        if "triple" in decision:
            s,kind,t,role=decision["triple"]
            row=dict(source=s,sl=medical.SCHEMA[kind][0],relation=kind,cible=t,tl=role,preuve=q)
            case,=medical.extract_candidates(p,{"relations":[row]})
            key=case["id"]
            candidates[cid].append(row)
        for original in raw:
            if original["document"]==m["doc_id"] and (original["original"]==q or medical.token(original["preuve"])==medical.token(q) or (original["original"].endswith(" "+q) and cid in original["passages"].split(", "))):
                original["action"]="Voir "+key+" · "+decision["route"]
        links[(cid,q)]=key
        records.append(dict(ID=key,priorite=decision["priority"],traitement=decision["route"],
                            proposition=" → ".join(decision["triple"][:3]) if "triple" in decision else "",
                            question=decision["question"],rapprochement=decision.get("legacy",""),
                            document=m["doc_id"],annee=m["annee"],repere=ref["locator"],
                            extrait=q,lien=decision.get("url",ref["link"]),statut="En attente",
                            avis="",justification="",medecin="",date=""))
    if len({x["ID"] for x in records})!=len(records):
        raise ValueError("Duplicate decision")
    coverage=[]
    for doc in sorted(docs):
        rows=[v for v in manifest.values() if v["doc"]==doc]
        coverage.append(dict(document=doc,passages=len(rows),avec_preuve=sum(bool(v["eligible"]) for v in rows),
                             extraits_distincts=len(expected.get(doc,{})),sorties=occurrences[doc],
                             admissibles_brutes=passed[doc],propositions=sum(r["document"]==doc and bool(r["proposition"]) for r in records),
                             contexte=sum(r["document"]==doc and not r["proposition"] for r in records)))
    proof=[]
    for doc,items in sorted(expected.items()):
        for q,ids in items.items():
            source=chunks[ids[0]]
            matches=[x for x in raw if x["document"]==doc and x["original"]==q]
            ref=references.locate(source,q)
            proof.append(dict(document=doc,annee=source["metadata"]["annee"],repere=ref["locator"],
                              extrait=q,sorties=len(matches),passages=", ".join(dict.fromkeys(ids)),
                              dossier=links.get((ids[0],q),"Aucune proposition retenue"),lien=ref["link"]))
    csv_out(folder/"preuves.csv",proof)
    csv_out(folder/"couverture.csv",coverage)
    csv_out(folder/"audit.csv",raw)
    csv_out(folder/"medecin.csv",sorted(records,key=lambda x:x["priorite"]))
    save(folder/"proposals.json",candidates)
    print(len(docs),len(chunks),len(seen),len({k for k,q in seen}),sum(len(e) for e in expected.values()),
          len(raw),Counter(r["controle"] for r in raw),sum(map(len,candidates.values())),len(records))
    if stage:
        if os.getenv("DG_TEST_GRAPH")!="temporary" or graph.run("MATCH (e:Diffusion) RETURN e LIMIT 1"):
            raise ValueError("Use a new isolated graph only")
        for cid,c in chunks.items():
            medical.stage(c,{"relations":candidates.get(cid,[])})
        count=graph.run("MATCH (c:Chunk {extraction_version:3}) RETURN count(c) AS n")[0]["n"]
        queue=medical.queue()
        new=[x for x in queue if x["id"].startswith("EXT-")]
        if count!=len(chunks) or {x["id"] for x in new}!={r["ID"] for r in records if r["proposition"]}:
            raise ValueError("Incomplete staging")
        if any(r["published"] or not r["available"] or r["state"]!="En attente" for r in new):
            raise ValueError("Invalid staging")
        save(folder/"neo4j.json",dict(scanned=count,previous=len(queue)-len(new),pending=new))
        print("Graph verified",count,len(queue),len(new))


if __name__=="__main__":
    check(Path(sys.argv[1]),"--stage-test" in sys.argv)
