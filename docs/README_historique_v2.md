# DiaGuide – dossier final des données

Version finale du corpus et des scripts qui le reconstruisent. État : **étape 3.3 du plan terminée jusqu'au découpage** (collecte, licences, extraction, nettoyage, chunks). Prochaine étape : embeddings bge-m3, index TurboVec, graphe Neo4j.

## Ce qu'il faut utiliser

| Fichier | Rôle |
|---|---|
| `data/v2/step3_chunks/chunks.jsonl` | **Le corpus final** : 1 128 passages de 34 documents, un objet JSON par ligne (même contenu dans `chunks.json`) |
| `sources_inventory.csv` | Les 34 documents : organisme, titre, année, langue, format, nombre de passages, licence, URL (séparateur `;`) |
| `testset/` | 40 questions écrites (20 urgences, 15 hors sujet / refus, 5 pièges) + 166 questions MedQuAD NIDDK |
| `regles/URGENCES_SEUILS_brouillon.txt` | Brouillon des seuils d'urgence, **exclu du corpus** : base pour le fichier Cypher des seuils, à faire valider par un médecin |
| `docs/` | Cahier des charges, plan de développement, prompt pour construire l'application avec Claude Code |

### Format d'un passage

```json
{"chunk_id": "MSPS_RBP_DT2_2013_chunk_0066",
 "text":  "[Source: ... (2013) | Document: ...]\n<passage>",
 "texte": "<passage sans l'en-tête>",
 "metadata": {"doc_id", "organisme", "titre", "annee", "langue", "url", "priorite", "licence", "section"}}
```

- `text` : à transformer en vecteurs (bge-m3). `texte` : pour BM25 et l'extrait affiché.
- `chunk_id` : identifiant commun à TurboVec et au nœud `Chunk` de Neo4j (RG 27).
- `organisme` : un des 6 noms autorisés (RG 25) : OMS, ADA, FID, HAS, NIDDK, Ministère de la Santé et de la Protection Sociale (Maroc).
- `annee` : année du document, ou année « last reviewed » des pages NIDDK, ou `n.d.` (3 pages ADA sans date).
- `section` : titre d'où vient le passage (« Général » pour les pages web courtes).

## Le corpus en chiffres

- 34 documents : 10 en français (457 passages), 24 en anglais (671 passages).
- Organismes : NIDDK 14 documents, OMS 7, ADA 5, Ministère (Maroc) 4, HAS 3, FID 1.
- Taille visée : ~1 800 caractères (≈ 300–500 tokens), chevauchement ≈ 50 tokens (RG 26). Environ 73 % des passages sont entre 300 et 500 tokens (estimation à 3,8 caractères par token, à confirmer avec le nombre de tokens renvoyé par Ollama).
- **Attention** : le guide Ramadan de l'IDF représente 34 % des passages. Limiter le nombre de passages par document après la fusion RRF.
- Le guide marocain date de 2013 : pour les traitements, HAS 2024 et ADA 2026 sont à jour.

## Reconstruire le corpus

Double-cliquer sur `run_v2.bat` (Windows). Il trouve un Python qui a les bibliothèques, puis lance :

| Script | Entrée | Sortie |
|---|---|---|
| `step0_convert_pdfs.py` (script d'origine de l'équipe) | `doc/` : 9 PDF NIDDK / OMS | `data/step1_metadata/` |
| `step0b_convert_large_pdfs_v2.py` | `doc_v2/` : 5 grands PDF (HAS ×3, Ministère, IDF) | `data/v2/step0_pdf/` |
| `step1_fix_metadata_v2.py` | `corpus/*.txt` + les deux dossiers ci-dessus | `data/v2/step1_metadata/` |
| `step2_clean_corpus_v2.py` | `data/v2/step1_metadata/` | `data/v2/step2_clean/` + `data/v2/audit_apercu.txt` |
| `step3_chunking_v2.py` | `data/v2/step2_clean/` | `data/v2/step3_chunks/` |

`run_v2.bat` ne relance pas l'étape 0 : ses sorties sont déjà dans le dossier. Pour refaire l'étape 0b, supprimer `data/v2/step0_pdf`. L'étape 0 d'origine se lance à la main si besoin.

Bibliothèques : voir `requirements.txt`. Utiliser `pymupdf4llm==1.28.2` : la version 2.0 publiée sur PyPI est vide.

## Corrections par rapport à la première version de l'équipe

1. Le nettoyage coupait tout le guide Ramadan après les références du chapitre 9 : la fin du chapitre 10 et les chapitres 11 à 15 sont maintenant gardés, seules les listes de références sont retirées.
2. Les années manquantes n'affichent plus « 2026 ».
3. `URGENCES_SEUILS` est sorti du corpus (RG 25 et RG 30).
4. Les noms d'organismes sont normalisés vers les 6 noms officiels.
5. Chaque passage a son URL (RG 16).
6. Les 5 grands PDF sont convertis avec pymupdf4llm : titres de section, paragraphes recollés, en-têtes et numéros de page retirés.
7. Taille des passages ajustée à RG 26, sections courtes regroupées.
8. Les 5 anciennes pages web NIDDK remplacées par leur version PDF ne sont plus en double.

## Outils

`outils/download_corpus.py` et `outils/sources.csv` : le script qui a téléchargé les pages web et les PDF d'origine (`corpus/*.txt`). Utile pour ajouter une source ; l'inventaire à jour est `sources_inventory.csv`.

---

# L'application DiaGuide (modules 1 à 7)

```
diaguide/            code de l'application
  config.py          TOUS les réglages (modèles, k RRF, plafond par document, seuils, ...) ; surchargeables par variables d'environnement
  emergency.py       Module 4 – détection d'urgence niveau 1 (règles, unités, nombres en lettres, "HI"/"LO")
  llm.py             client Ollama (local)
  store.py           Module 1 – passages + index TurboVec + BM25
  ingest.py          Module 1 – embeddings bge-m3 + construction de l'index TurboVec
  graph.py           Module 2 – Neo4j : chargement, extraction LLM, validation, requêtes Cypher, urgence niveau 2
  retrieval.py       Module 3 – TurboVec + BM25 + Neo4j, fusion RRF, plafond par document
  rag.py             Modules 3+4 – pipeline LangGraph : urgence -> refus -> recherche -> génération -> vérification
  voice.py           Module 5 – faster-whisper (STT) et Piper (TTS)
  api.py, admin.py   Module 6 – API FastAPI, connexion admin (bcrypt)
ui/app.py            Module 6 – interface de discussion Streamlit ; ui/pages/admin.py = tableau d'administration
cypher/              schéma du graphe et seuils d'urgence saisis à la main (à valider par un médecin)
eval/                Module 7 – jeu de 100 questions, comparaison des configurations et des LLM, WER
tests/               tests unitaires (détection d'urgence)
index/, results/     générés (ne pas modifier à la main)
```

## Installation (Windows, sans Docker pour le code Python)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-app.txt
ollama pull bge-m3; ollama pull qwen2.5:7b; ollama pull mistral:7b; ollama pull llama3.1:8b
.venv\Scripts\python -m piper.download_voices --download-dir voices fr_FR-siwis-medium en_US-lessac-medium
copy .env.example .env          # puis mettre le hash admin : .venv\Scripts\python -m diaguide.admin
docker compose up -d neo4j
```

## Construire la base de connaissances

```powershell
.venv\Scripts\python -m diaguide.ingest              # Module 1 : ~40 min sur CPU (1 128 passages)
.venv\Scripts\python -m diaguide.graph load          # Module 2 : documents, passages, seuils d'urgence
.venv\Scripts\python -m diaguide.graph extract --limit 50   # extraction LLM (reprend là où elle s'est arrêtée)
```

Les relations extraites ont `valide:false` : elles ne servent au chatbot qu'après validation dans la page d'administration (RG 29).

## Lancer

```powershell
$env:ADMIN_PASSWORD_HASH = "<hash>"
.venv\Scripts\uvicorn diaguide.api:app --port 8000
.venv\Scripts\streamlit run ui/app.py
```

Ou tout en Docker : `docker compose up --build` (Ollama, Neo4j, API, interface). Si Ollama tourne déjà sous Windows (port 11434 occupé), mettre `OLLAMA_URL=http://host.docker.internal:11434` dans `.env` et lancer `docker compose up neo4j api ui`. Avec Docker, les modèles se téléchargent dans le conteneur `ollama` : `docker compose exec ollama ollama pull bge-m3` (etc.), et l'index se construit avec `docker compose run --rm api python -m diaguide.ingest`.

## Tests et évaluation

```powershell
.venv\Scripts\python -m pytest tests -q                       # détection d'urgence
.venv\Scripts\python -m eval.build_testset                    # testset/test_100.csv (20 traductions FR à relire)
.venv\Scripts\python -m eval.run_eval --models qwen2.5:7b     # 4 configurations ; reprend là où elle s'est arrêtée
.venv\Scripts\python -m eval.report --ragas 10                # results/report.md, summary.csv, matrices de confusion
.venv\Scripts\python -m eval.stt_eval --synthetic             # WER (ou enregistrements réels dans testset/audio/)
```
