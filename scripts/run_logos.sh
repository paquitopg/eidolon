#!/usr/bin/env bash
# EID-VISUAL-DATA-01 — collecte incrémentale du référentiel de logos (Wikidata + Commons) → QC → rapport → tests.
# La source « sites officiels » reste verrouillée (aucune option --enable-site-extraction ici).
#   ./scripts/run_logos.sh                 # incrémental (domaines interrogés il y a < 30 jours ignorés)
#   ./scripts/run_logos.sh --max-age-days 0  # tout réinterroger
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY -I scripts/50_collect_logos.py --stages seeds,wikidata,commons,download,qc,report "$@"
$PY -m pytest -q tests/test_logos.py
