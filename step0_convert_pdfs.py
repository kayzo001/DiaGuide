import re
import unicodedata
from pathlib import Path
import pymupdf4llm

RAW_DIR = Path("doc")
OUT_DIR = Path("data/step1_metadata")  # <-- Beddel hada b l-dossier d'entrée dyal step1_fix_metadata.py
OUT_DIR.mkdir(parents=True, 
              exist_ok=True)

# (mot-clé f smiya, doc_id, pages 1-indexed, metadata YAML)
RULES = [
    ("WHO-UCN-NCD-20.1", "WHO_HEARTS_D_EN", list(range(7, 28)) + list(range(29, 36)), {
        "organisme": "World Health Organization (WHO) / IDF",
        "titre": "HEARTS-D: Diagnosis and Management of Type 2 Diabetes",
        "annee": "2020", "langue": "en", "pays": "INT", "priorite": "normale",
        "url": "https://www.who.int/publications/i/item/who-ucn-ncd-20.1",
        "licence": "CC BY-NC-SA 3.0 IGO"
    }),
    ("Diabète", "WHO_FACTSHEET_FR", [1, 2, 3, 4, 5], {
        "organisme": "Organisation mondiale de la Santé (OMS)",
        "titre": "Diabète — Principaux faits",
        "annee": "2026", "langue": "fr", "pays": "INT", "priorite": "normale",
        "url": "https://www.who.int/fr/news-room/fact-sheets/detail/diabetes",
        "licence": "CC BY-NC-SA 3.0 IGO"
    }),
    ("Diabetes Tests & Diagnosis", "NIDDK_TESTS_EN", [1, 2, 3, 4, 5], {
        "organisme": "NIDDK / NIH",
        "titre": "Diabetes Tests & Diagnosis",
        "annee": "2022", "langue": "en", "pays": "US", "priorite": "normale",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis",
        "licence": "Public Domain (NIH)"
    }),
    ("Gestational Diabetes", "NIDDK_GDM_EN", [1, 2], {
        "organisme": "NIDDK / NIH",
        "titre": "Tests & Diagnosis for Gestational Diabetes",
        "annee": "2017", "langue": "en", "pays": "US", "priorite": "normale",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/gestational/tests-diagnosis",
        "licence": "Public Domain (NIH)"
    }),
    ("Low Blood Glucose", "NIDDK_HYPO_EN", list(range(1, 9)), {
        "organisme": "NIDDK / NIH",
        "titre": "Low Blood Glucose (Hypoglycemia)",
        "annee": "2021", "langue": "en", "pays": "US", "priorite": "haute",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/low-blood-glucose-hypoglycemia",
        "licence": "Public Domain (NIH)"
    }),
    ("Insulin, Medicines", "NIDDK_INSULIN_EN", list(range(1, 10)), {
        "organisme": "NIDDK / NIH",
        "titre": "Insulin, Medicines, & Other Diabetes Treatments",
        "annee": "2022", "langue": "en", "pays": "US", "priorite": "normale",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/insulin-medicines-treatments",
        "licence": "Public Domain (NIH)"
    }),
    ("The A1C Test", "NIDDK_A1C_EN", list(range(1, 8)), {
        "organisme": "NIDDK / NIH",
        "titre": "The A1C Test & Diabetes",
        "annee": "2018", "langue": "en", "pays": "US", "priorite": "normale",
        "url": "https://www.niddk.nih.gov/health-information/diagnostic-tests/alc-test",
        "licence": "Public Domain (NIH)"
    }),
    ("Diabetic Kidney Disease", "NIDDK_KIDNEY_EN", [1, 2, 3, 4, 5], {
        "organisme": "NIDDK / NIH",
        "titre": "Diabetic Kidney Disease",
        "annee": "2017", "langue": "en", "pays": "US", "priorite": "normale",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-problems/diabetic-kidney-disease",
        "licence": "Public Domain (NIH)"
    }),
    ("Diabetes", "WHO_EUROPE_EN", [1, 2, 3], {
        "organisme": "World Health Organization (WHO Europe)",
        "titre": "Diabetes — Fact Sheet",
        "annee": "2024", "langue": "en", "pays": "INT", "priorite": "normale",
        "url": "https://www.who.int/europe/news-room/fact-sheets/item/diabetes",
        "licence": "CC BY-NC-SA 3.0 IGO"
    }),
]

def clean_text(text: str) -> str:
    text = re.sub(r"^\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}\s*(?:AM|PM).*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^https?://(?:www\.)?(?:niddk\.nih\.gov|who\.int)/\S+\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+/\d+\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^HEARTS\s*-\s*D Diagnosis and management of Type 2 diabetes\s*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^(?:English|العربية|中文|Русский|Español|Donate)\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"(?im)^#*\s*(?:On this page|In this section)\s*:.*?(?=\n#{1,3}\s|\n[A-Z][a-z]+.*?\n)", "", text, flags=re.DOTALL)
    text = re.sub(r"(?im)^#*\s*Clinical Trials for\b.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"(?im)^#*\s*(?:References|Références bibliographiques)\b.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"(?im)^Last Reviewed\b.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"\s+NIH\b", "", text)
    text = re.sub(r"^Watch a video.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()

for pdf_path in RAW_DIR.glob("*.pdf"):
    norm_name = unicodedata.normalize("NFC", pdf_path.name)
    matched = next((r for r in RULES if r[0].lower() in norm_name.lower()), None)

    if matched:
        _, doc_id, pages_1idx, meta = matched
        pages_0idx = [p - 1 for p in pages_1idx]
    else:
        # Cas dyal l-PDF dyal l-Maroc (ila kan f 'doc')
        doc_id = "MAROC_REF_DIABETE"
        pages_0idx = None
        meta = {
            "organisme": "Ministère de la Santé (Maroc)",
            "titre": "Référentiel National de Prise en Charge du Diabète",
            "annee": "2024", "langue": "fr", "pays": "MA", "priorite": "normale",
            "url": "https://www.sante.gov.ma", "licence": "Usage éducatif"
        }

    yaml_header = "---\n" + "\n".join(f'{k}: "{v}"' for k, v in meta.items()) + "\n---\n\n"
    body = clean_text(pymupdf4llm.to_markdown(str(pdf_path), pages=pages_0idx))
    (OUT_DIR / f"{doc_id}.md").write_text(yaml_header + body, encoding="utf-8")
    print(f"[OK] {norm_name} -> {doc_id}.md")