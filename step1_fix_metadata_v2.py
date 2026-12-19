"""
Étape 1 (v2) : rassembler les documents et corriger leurs métadonnées.

Corrections par rapport à step1_fix_metadata.py :
  - l'année manquante n'est plus remplacée par "2026" : on met l'année "Last reviewed"
    de la page NIDDK, sinon "n.d." (RG 16 : ne pas afficher une fausse année) ;
  - URGENCES_SEUILS est exclu du corpus de recherche (RG 25 : seulement des organismes
    officiels ; RG 30 : les seuils vont dans Neo4j, saisis à la main) ;
  - les noms d'organismes sont normalisés vers les 6 noms officiels ;
  - chaque document garde son id et son url (RG 16, RG 27).

Entrées :
  corpus/*.txt                    documents texte (pages web + PDF extraits)
  data/step1_metadata/<ID>.md     PDF convertis par step0_convert_pdfs.py (pymupdf4llm)
Sortie :
  data/v2/step1_metadata/<ID>.md
"""
import re
from pathlib import Path

CORPUS_DIR = Path("corpus")
PDF_MD_DIR = Path("data/step1_metadata")  # sorties de step0_convert_pdfs.py
LARGE_PDF_DIR = Path("data/v2/step0_pdf")  # sorties de step0b_convert_large_pdfs_v2.py (prioritaires)
OUTPUT_DIR = Path("data/v2/step1_metadata")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
for old in OUTPUT_DIR.glob("*.md"):  # repartir d'un dossier propre à chaque exécution
    old.unlink()

# Documents produits par step0 (pymupdf4llm) à reprendre tels quels
PDF_IDS = ["NIDDK_A1C_EN", "NIDDK_GDM_EN", "NIDDK_HYPO_EN", "NIDDK_INSULIN_EN",
           "NIDDK_KIDNEY_EN", "NIDDK_TESTS_EN", "WHO_EUROPE_EN", "WHO_HEARTS_D_EN"]

# Exclus du corpus de recherche
EXCLUDE = {
    "URGENCES_SEUILS": "document rédigé par l'équipe : à charger dans Neo4j (seed des seuils), pas dans le RAG",
    # pages web remplacées par leur version PDF (pymupdf4llm), pour éviter les doublons
    "NIDDK_HYPO": "remplacé par NIDDK_HYPO_EN",
    "NIDDK_DIAGNOSIS": "remplacé par NIDDK_TESTS_EN",
    "NIDDK_KIDNEY": "remplacé par NIDDK_KIDNEY_EN",
    "NIDDK_GESTATIONAL": "remplacé par NIDDK_GDM_EN",
    "NIDDK_INSULIN_MEDS": "remplacé par NIDDK_INSULIN_EN",
}

# Les 6 organismes autorisés (RG 25) et les variantes rencontrées
ALLOWED = {"OMS", "ADA", "FID", "HAS", "NIDDK",
           "Ministère de la Santé et de la Protection Sociale (Maroc)"}
ORG_MAP = {
    "NIDDK / NIH": "NIDDK",
    "WHO": "OMS",
    "World Health Organization (WHO) / IDF": "OMS",
    "World Health Organization (WHO Europe)": "OMS",
    "Organisation mondiale de la Santé (OMS)": "OMS",
    "Ministère de la Santé (Maroc)": "Ministère de la Santé et de la Protection Sociale (Maroc)",
}

# Année "Last Reviewed" relevée dans les pages NIDDK enregistrées (corpus/raw/*.html).
# Les pages ADA n'affichent pas de date : elles restent "n.d.".
LAST_REVIEWED = {
    "NIDDK_WHAT_IS": "2023", "NIDDK_SYMPTOMS": "2024", "NIDDK_MANAGING": "2023",
    "NIDDK_EATING": "2023", "NIDDK_HEART": "2021", "NIDDK_FEET": "2017",
    "NIDDK_EYES": "2017", "NIDDK_NERVES": "2018",
}

KEY_ORDER = ["id", "organisme", "titre", "annee", "langue", "pays", "url", "licence", "priorite"]


def parse(content: str):
    m = re.match(r"^﻿?---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
    if not m:
        return None, content
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, m.group(2)


def priority(doc_id: str) -> str:
    if "2013" in doc_id:
        return "basse"
    if doc_id.startswith(("NIDDK_", "ADA_HYPO", "ADA_DKA", "HAS_DT2_SYNTHESE")):
        return "haute"
    return "normale"


def fix(doc_id: str, meta: dict) -> dict:
    meta = dict(meta)
    meta["id"] = doc_id
    org = ORG_MAP.get(meta.get("organisme", ""), meta.get("organisme", ""))
    if org not in ALLOWED:
        raise ValueError(f"{doc_id}: organisme non autorisé (RG 25) : {org!r}")
    meta["organisme"] = org
    if not meta.get("annee"):
        meta["annee"] = LAST_REVIEWED.get(doc_id, "n.d.")
    if not meta.get("url"):
        raise ValueError(f"{doc_id}: url manquante (RG 16)")
    if meta.get("langue") not in ("fr", "en"):
        raise ValueError(f"{doc_id}: langue invalide : {meta.get('langue')!r}")
    if not meta.get("licence"):
        meta["licence"] = "Source officielle publique - usage éducatif"
    meta["priorite"] = priority(doc_id)
    # ne garder que les champs utiles, dans un ordre stable
    return {k: meta[k] for k in KEY_ORDER if meta.get(k)}


def write(doc_id: str, meta: dict, body: str):
    header = "---\n" + "\n".join(f'{k}: "{v}"' for k, v in meta.items()) + "\n---\n\n"
    (OUTPUT_DIR / f"{doc_id}.md").write_text(header + body.lstrip(), encoding="utf-8")


# Pour les grands PDF reconvertis par pymupdf4llm, prendre la version Markdown
sources = [(p.stem, LARGE_PDF_DIR / f"{p.stem}.md" if (LARGE_PDF_DIR / f"{p.stem}.md").exists() else p)
           for p in sorted(CORPUS_DIR.glob("*.txt"))]
sources += [(i, PDF_MD_DIR / f"{i}.md") for i in PDF_IDS]

print(f"{'DOCUMENT':<24} | {'ORGANISME':<10} | {'ANNEE':<5} | {'LANG':<4} | {'PRIORITE':<8} | SOURCE")
print("-" * 66)
done, skipped = 0, []
for doc_id, path in sources:
    if doc_id in EXCLUDE:
        skipped.append(f"{doc_id} : {EXCLUDE[doc_id]}")
        continue
    if not path.exists():
        skipped.append(f"{doc_id} : fichier introuvable ({path})")
        continue
    meta, body = parse(path.read_text(encoding="utf-8-sig"))
    if meta is None:
        skipped.append(f"{doc_id} : pas d'en-tête YAML")
        continue
    meta = fix(doc_id, meta)
    write(doc_id, meta, body)
    done += 1
    org = "Ministère" if meta["organisme"].startswith("Minist") else meta["organisme"]
    src = "pymupdf4llm" if path.suffix == ".md" else "texte"
    print(f"{doc_id:<24} | {org:<10} | {meta['annee']:<5} | {meta['langue']:<4} | {meta['priorite']:<8} | {src}")

print(f"\n{done} documents écrits dans '{OUTPUT_DIR}'.")
for s in skipped:
    print("EXCLU  " + s)
