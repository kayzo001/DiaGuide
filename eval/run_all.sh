#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8 RAGAS_DO_NOT_TRACK=true HF_HUB_DISABLE_TELEMETRY=1
export DIAGUIDE_RUN="${DIAGUIDE_RUN:-run_$(date -u +%Y%m%d_%H%M%S)}"
echo "Experiment $DIAGUIDE_RUN"
python -m eval.run_eval
python -m eval.stt_eval --synthetic
python -m eval.report --ragas "${RAGAS_N:-10}"
