#!/usr/bin/env bash
# Pipeline complet et reproductible (EID-DATA-01) : CPPAP, COG, lexicon, indice commune + presse.
#   ./scripts/run_cppap.sh            → reconstruit tout depuis les snapshots locaux (hors ligne)
#   ./scripts/run_cppap.sh --acquire  → télécharge d'abord une nouvelle version CPPAP (nouveau snapshot daté)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=".venv/bin/python -I"
if [[ "${1:-}" == "--acquire" ]]; then
  $PY scripts/01_acquire_cppap.py
fi
$PY scripts/02_build_cppap.py > /dev/null
$PY scripts/03_eda_vocab_cppap.py > /dev/null
$PY scripts/11_build_geo_names.py > /dev/null
$PY scripts/14_eval_local_press_index.py --builtin cppap > /dev/null
$PY -m pytest tests -q -p no:cacheprovider
