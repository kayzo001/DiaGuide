"""
Étape 2 (v2) : nettoyer le texte des documents.

Corrections par rapport à step2_clean_corpus.py :
  - IDF_RAMADAN_2021 : chaque chapitre a sa propre liste de références. L'ancienne règle
    coupait tout après la première "References" et supprimait la fin du chapitre 10 et
    les chapitres 11 à 15 (41 % du document). On supprime maintenant chaque liste de
    références jusqu'au chapitre suivant, et on garde tout le reste ;
  - pages NIDDK converties par pymupdf4llm : suppression du sommaire "On this page"
    et des restes de navigation ("Donate", balises <u>).
Le reste du nettoyage est identique à la version d'origine.

Entrée : data/v2/step1_metadata/*.md   Sortie : data/v2/step2_clean/*.md
"""
import re
from pathlib import Path

INPUT_DIR = Path("data/v2/step1_metadata")
OUTPUT_DIR = Path("data/v2/step2_clean")
AUDIT_FILE = Path("data/v2/audit_apercu.txt")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
for old in OUTPUT_DIR.glob("*.md"):  # repartir d'un dossier propre à chaque exécution
    old.unlink()


def strip_idf_references(text: str) -> str:
    """IDF : retirer chaque liste de références jusqu'au début du chapitre suivant.

    Fonctionne sur les deux formats d'extraction :
      - pypdf      : '|| REFERENCES' ... puis 'CHAPTER <n>' seul sur sa ligne ;
      - pymupdf4llm: '#### **| REFERENCES**' ... puis '### CHAPTER <n>'.
    Les lignes du sommaire ('|**REFERENCES**|**18**|') et les en-têtes de page
    ('**CHAPTER 9**', 'CHAPTER 3 What happens...') ne déclenchent rien.
    """
    out, in_refs = [], False
    for line in text.splitlines():
        s = line.strip()
        bare = re.sub(r"[#*|\s]", "", s)
        if bare == "REFERENCES" and not s.startswith("|**"):
            in_refs = True
            continue
        is_chapter_start = re.fullmatch(r"CHAPTER\d+", bare) and (s.startswith("#") or "**" not in s)
        if in_refs and is_chapter_start:
            in_refs = False
        if not in_refs:
            out.append(line)
    return "\n".join(out)


def strip_repeated_lines(text: str, min_count: int = 4) -> str:
    """En-têtes et pieds de page répétés (ex. '**HAS** • Stratégie ... • mai 2024').

    Une ligne courte, identique au moins min_count fois dans le document, qui n'est
    ni un titre (#) ni une ligne de tableau (|), est un en-tête de page.
    """
    lines = text.splitlines()
    counts = {}
    for l in lines:
        s = l.strip()
        if s and len(s) <= 150 and not s.startswith(("#", "|")):
            counts[s] = counts.get(s, 0) + 1
    repeated = {s for s, n in counts.items() if n >= min_count}
    return "\n".join(l for l in lines if l.strip() not in repeated)


def strip_pymupdf_markup(text: str) -> str:
    """Restes de pymupdf4llm dans les grands PDF : texte OCR des images (souvent en
    morceaux, inutilisable), numéros de page '**197 l** 330', mentions de suite de tableau."""
    text = re.sub(r"(?s)<!-- Start of picture text -->.*?<!-- End of picture text -->", "", text)
    text = re.sub(r"<!--.*?-->", "", text)
    text = re.sub(r"(?m)^\s*\**\d{1,3}\s+l\**\s*\d{1,3}\s*$", "", text)
    text = re.sub(r"(?mi)^\s*\**table continued (on next page|from previous page)\**\s*$", "", text)
    return text


def strip_pymupdf_clutter(text: str) -> str:
    """Pages web imprimées en PDF puis converties par pymupdf4llm."""
    # Sommaire "On this page:" : de ce titre jusqu'au premier vrai titre "## "
    text = re.sub(r"(?ms)^#{1,6}\s*\**On this page:?\**\s*$.*?(?=^#{1,3}\s)", "", text)
    text = re.sub(r"(?m)^#{1,6}\s*\**(Donate|<u>Europe</u>)\**\s*$", "", text)
    text = re.sub(r"(?m)^\s*©\s*$", "", text)
    text = re.sub(r"</?u>", "", text)
    return text


def clean_document_body(doc_id: str, body: str) -> str:
    text = body

    if "<!--" in text or "**HAS** •" in text:  # Markdown produit par pymupdf4llm
        text = strip_pymupdf_markup(text)
        text = strip_repeated_lines(text)
    if doc_id == "IDF_RAMADAN_2021":
        text = strip_idf_references(text)
    if doc_id.endswith("_EN") and doc_id.startswith(("NIDDK_", "WHO_")):
        text = strip_pymupdf_clutter(text)

    # --- 1. NETTOYAGE DU DEBUT (Menus web, fil d'Ariane) ---
    if doc_id.startswith("NIDDK_"):
        text = re.sub(
            r"^.*?(Health Information\s*>.*?Diabetes.*?\n|On this page\s*\n)",
            "",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        )

    # --- 2. NETTOYAGE DU MILIEU (En-têtes PDF, numéros de page, boutons web) ---
    text = re.sub(r"^HAS\s*[•·\-].*?\d+\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^Diabetes Care Volume.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^Downloaded from http.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^IDF Diabetes and Ramadan.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^\s*(Page\s+)?S?\d{1,3}\s*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^\s*https?://\S+\s*$", "", text, flags=re.MULTILINE)
    web_buttons = (
        r"^(Find a Program|Get Support|Learn More|Read More|Access Tools|"
        r"Share|Print|Email|Back to Top|Previous:|Next:|En savoir plus|Lire la suite)\s*$"
    )
    text = re.sub(web_buttons, "", text, flags=re.MULTILINE | re.IGNORECASE)

    # --- 3. NETTOYAGE DE LA FIN (Uniquement dans la seconde moitié du document) ---
    midpoint = len(text) // 2
    first_half, second_half = text[:midpoint], text[midpoint:]

    if doc_id.startswith(("ADA_DKA", "ADA_HYPO")):
        second_half = re.split(r"\n\s*(Find a Program|Get Support|Related Content)\b",
                               second_half, maxsplit=1, flags=re.IGNORECASE)[0]

    if doc_id.startswith("NIDDK_"):
        second_half = re.split(r"\n\s*(Last Reviewed|References|More Information|Related Topics|Clinical Trials)\b",
                               second_half, maxsplit=1, flags=re.IGNORECASE)[0]

    if doc_id.startswith("OMS_"):
        second_half = re.split(r"\n\s*(Related links|Liens connexes|Related health topics|Sujets connexes)\b",
                               second_half, maxsplit=1, flags=re.IGNORECASE)[0]

    # Bibliographie finale des longs guides (HAS, Ministère, ADA). Pas pour l'IDF,
    # dont les références sont déjà retirées chapitre par chapitre.
    if len(text) > 10000 and doc_id != "IDF_RAMADAN_2021":
        end_sections = (
            r"\n\s*#*\s*\**\s*(Références bibliographiques|Bibliographie|Références|References|"
            r"Participants|Groupe de travail|Acknowledgments|Remerciements|"
            r"Duality of Interest|Funding|Annexe\s+\d*\s*[:.\-]?\s*Participants)\b"
        )
        second_half = re.split(end_sections, second_half, maxsplit=1, flags=re.IGNORECASE)[0]

    text = first_half + second_half

    # --- 4. NORMALISATION DES ESPACES ET LIGNES VIDES ---
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


files = sorted(INPUT_DIR.glob("*.md"))
audit_lines, alerts = [], []

print(f"{'DOCUMENT':<24} | {'AVANT':<8} | {'APRES':<8} | {'SUPPRIME':<8}")
print("-" * 58)

for file_path in files:
    raw_text = file_path.read_text(encoding="utf-8")
    match = re.match(r"^(---\s*\n.*?\n---\s*\n)(.*)$", raw_text, re.DOTALL)
    if not match:
        continue
    header, body = match.group(1), match.group(2)
    doc_id = file_path.stem.upper()
    cleaned_body = clean_document_body(doc_id, body)

    # Sécurité : signaler toute perte de plus de 30 %
    if body and len(cleaned_body) < len(body) * 0.7:
        alerts.append(f"[A VERIFIER] {file_path.stem} a perdu {1 - len(cleaned_body) / len(body):.0%} "
                      f"({len(body)} -> {len(cleaned_body)} car.)")

    (OUTPUT_DIR / file_path.name).write_text(header + "\n" + cleaned_body + "\n", encoding="utf-8")
    removed = len(body) - len(cleaned_body)
    print(f"{file_path.stem:<24} | {len(body):<8} | {len(cleaned_body):<8} | -{removed:<7}")

    lines = [l.strip() for l in cleaned_body.splitlines() if l.strip()]
    debut = " // ".join(lines[:3]) if lines else "VIDE"
    fin = " // ".join(lines[-3:]) if lines else "VIDE"
    audit_lines.append(f"=== {file_path.stem} ({len(cleaned_body)} car.) ===\nDEBUT : {debut}\nFIN   : {fin}\n")

AUDIT_FILE.write_text("\n".join(audit_lines), encoding="utf-8")
print(f"\n{len(files)} fichiers nettoyés dans '{OUTPUT_DIR}'.")
for a in alerts:
    print(a)
