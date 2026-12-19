"""Regenerate read-only case lists from an imported local graph. No patient data."""
from pathlib import Path
import csv
from diaguide import medical,store

def safe(value):
    value=str(value)
    return "'"+value if value.lstrip().startswith(("=","@","-","+")) else value

def generate(folder):
    records=medical.registry()
    cases,mapping=medical.projection(list(records.values()))
    chunks={c["chunk_id"]:c["metadata"] for c in store.load_chunks() if c["metadata"]["doc_id"] not in store.removed_docs()}
    cases+=medical.rules(chunks)
    if sum(x["category"]=="Urgence" for x in cases)!=9:
        raise RuntimeError("Import the nine rules before export")
    with (folder/"consolidation_1012.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";")
        w.writerow(["Identifiant","Dossier de revue","Classement","Statut initial","Formulation initiale","Passage initial","Passage de revue","Autres rapprochements à consulter","Justification"])
        for x in mapping:
            r=records[x["id"]]
            w.writerow(map(safe,[x["id"],x["head"],x["kind"],x["status"],x["original"],x["source"],x["review_source"],", ".join(r["related"]),r["reason"]]))
    with (folder/"registre_medical_232.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";")
        w.writerow(["Dossier","Priorité","Catégorie","Proposition à examiner","Portée et précautions","Question","Documents","Liens","Références","Repères à contrôler","Identifiants regroupés","Variantes hors décision","Voisins hors décision","Avis","Reformulation","Justification","Édition et page","Médecin","Qualification","Date"])
        for x in sorted(cases,key=lambda x:(x["category"]!="Urgence",x["priority"],x["category"]!="Acidocétose",x["id"])):
            meta=[chunks[k] for k in x["sources"] if k in chunks]
            snippets=[records[k].get("revision",{}).get("anchor",records[k]["anchor"]) for k in x["members"]]
            w.writerow(map(safe,[x["id"],x["priority"],x["category"],x["statement"],x["scope"],x["question"],
                ", ".join(sorted({m["doc_id"] for m in meta})),"\n".join(sorted({m["url"] for m in meta})),
                ", ".join(x["sources"]) if x["members"] else "Choisir le passage dans le tableau de bord",
                "\n".join(dict.fromkeys(snippets)),", ".join(x["members"]),", ".join(x["variants"]),", ".join(x["related"]),"","","","","","",""]))
if __name__=="__main__":
    generate(Path("docs"))

