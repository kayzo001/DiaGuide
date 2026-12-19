"""
Étape 0b (v2) : reconvertir les 5 grands PDF avec pymupdf4llm.

Ces PDF avaient été extraits avec pypdf (texte brut, sans titres) : leurs passages
avaient tous la section "Général". pymupdf4llm produit du Markdown avec des titres
(#, ##), ce qui permet à step3 de découper par section.

Les métadonnées viennent de l'en-tête du fichier corpus/<ID>.txt correspondant.
Entrée  : doc_v2/<ID>.pdf  (copie des PDF d'origine)
Sortie  : data/v2/step0_pdf/<ID>.md   (step1_fix_metadata_v2.py les utilise à la place de corpus/<ID>.txt)

Nécessite : pip install "pymupdf4llm==1.28.2"   (la version 2.0 publiée sur PyPI est vide)
"""
import re
import sys
import time
from pathlib import Path
import pymupdf4llm

PDF_DIR = Path("doc_v2")
CORPUS_DIR = Path("corpus")
OUT_DIR = Path("data/v2/step0_pdf")
OUT_DIR.mkdir(parents=True, exist_ok=True)

LARGE_PDF_IDS = ["HAS_DT2_SYNTHESE", "HAS_DT2_RECO", "HAS_PARCOURS_DT2_2025",
                 "MSPS_RBP_DT2_2013", "IDF_RAMADAN_2021"]


def header_from_txt(doc_id: str) -> str:
    txt = (CORPUS_DIR / f"{doc_id}.txt").read_text(encoding="utf-8-sig")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", txt, re.DOTALL)
    if not m:
        raise ValueError(f"{doc_id}: pas d'en-tête dans corpus/{doc_id}.txt")
    keep = [l for l in m.group(1).splitlines()
            if l.split(":", 1)[0].strip() not in ("date_telechargement", "caracteres")]
    return "---\n" + "\n".join(keep) + "\n---\n\n"


ids = sys.argv[1:] or LARGE_PDF_IDS
for doc_id in ids:
    pdf = PDF_DIR / f"{doc_id}.pdf"
    if not pdf.exists():
        print(f"[ABSENT] {pdf}")
        continue
    t0 = time.time()
    md = pymupdf4llm.to_markdown(str(pdf), show_progress=False)
    md = re.sub(r"\n{3,}", "\n\n", md)
    (OUT_DIR / f"{doc_id}.md").write_text(header_from_txt(doc_id) + md, encoding="utf-8")
    n_titles = len(re.findall(r"(?m)^#{1,4}\s", md))
    print(f"[OK] {doc_id}: {len(md)} car., {n_titles} titres, {time.time() - t0:.0f} s")
