"""Chemins communs. Tout le monde lit les données à partir d'ici, rien en dur ailleurs.

Les données ne sont jamais dans Git (voir .gitignore) : on les télécharge depuis
s3://paquitop/eidolon/ dans data/ (même disposition que celle des scripts de collecte).
"""
from __future__ import annotations

from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DATA = RACINE / "data"

# Entrées, écrites par scripts/ (collecte et référentiels)
AFNIC_QUOTIDIEN = DATA / "afnic" / "quotidien"   # scripts/archiver_afnic.py
CERTSTREAM = DATA / "certstream"                  # scripts/enregistrer_certstream.py
CRTSH = DATA / "crtsh"                            # scripts/premiers_certificats.py
RRN_CERTIFICATS = DATA / "rrn_certificats.csv"    # idem ; vérité terrain : evaluation/ uniquement
PROCESSED = DATA / "processed"                    # scripts/02_build_cppap.py, 11_build_geo_names.py

# Sorties du produit, écrites par src/eidolon/pipeline.py
SORTIES = DATA / "out"
