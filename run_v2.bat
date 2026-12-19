@echo off
REM DiaGuide - pipeline v2 (metadonnees, nettoyage, decoupage). Ecrit dans data\v2\
cd /d "%~dp0"
if not exist data\v2 mkdir data\v2
REM Trouver un Python qui a langchain_text_splitters (celui utilise pour step3_chunking.py)
set PY=
for %%C in (python py "%USERPROFILE%\anaconda3\python.exe") do (
  if not defined PY (
    %%~C -c "import langchain_text_splitters" >nul 2>&1 && set PY=%%~C
  )
)
if not defined PY (
  echo langchain_text_splitters introuvable : installation dans Anaconda...
  set PY="%USERPROFILE%\anaconda3\python.exe"
  "%USERPROFILE%\anaconda3\python.exe" -m pip install --quiet langchain-text-splitters
)
echo Python utilise : %PY% > data\v2\run_log.txt
REM Etape 0b : reconvertir les 5 grands PDF (une seule fois ; supprimer data\v2\step0_pdf pour refaire)
if not exist data\v2\step0_pdf\IDF_RAMADAN_2021.md (
  %PY% -c "import pymupdf4llm" >nul 2>&1 || %PY% -m pip install --quiet "pymupdf4llm==1.28.2"
  echo === step0b === >> data\v2\run_log.txt
  %PY% step0b_convert_large_pdfs_v2.py >> data\v2\run_log.txt 2>&1
)
echo === step1 === >> data\v2\run_log.txt
%PY% step1_fix_metadata_v2.py >> data\v2\run_log.txt 2>&1
echo === step2 === >> data\v2\run_log.txt
%PY% step2_clean_corpus_v2.py >> data\v2\run_log.txt 2>&1
echo === step3 === >> data\v2\run_log.txt
%PY% step3_chunking_v2.py >> data\v2\run_log.txt 2>&1
type data\v2\run_log.txt
echo.
echo Termine. Resultats dans data\v2\
pause
