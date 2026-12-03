"""Chemins communs. Tout le monde lit les données à partir d'ici, rien en dur ailleurs.

Les données ne sont jamais dans Git (voir .gitignore). `make donnees` les télécharge depuis
s3://paquitop/eidolon/ dans data/, à l'emplacement où les scripts les produisent
(sur le S3, reference/cppap/<version>/ devient data/processed/cppap/<version>/, etc.).
"""
from __future__ import annotations

import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DATA = RACINE / "data"

# Entrées, écrites par scripts/ (collecte et référentiels)
AFNIC_QUOTIDIEN = DATA / "afnic" / "quotidien"   # scripts/archiver_afnic.py
CERTSTREAM = DATA / "certstream"                  # scripts/enregistrer_certstream.py
RSS = DATA / "rss"                                # scripts/archiver_rss.py : corpus de B04, 7 jours glissants
CRTSH = DATA / "crtsh"                            # scripts/premiers_certificats.py
RRN_CERTIFICATS = DATA / "rrn_certificats.csv"    # idem ; vérité terrain : evaluation/ uniquement
PROCESSED = DATA / "processed"                    # scripts/02_build_cppap.py, 11_build_geo_names.py
PSL = DATA / "reference" / "psl"                  # scripts/01_acquire_cppap.py (un dossier par commit)

# Sorties du produit, écrites par src/eidolon/pipeline.py. EIDOLON_SORTIES les déplace (démo : data/demo/out).
SORTIES = Path(os.environ.get("EIDOLON_SORTIES") or DATA / "out")
# Un fichier par jour d'observation : <dossier>/AAAA-MM-JJ.jsonl.gz (format : le contrat T01)
SORTIES_CANDIDATS = SORTIES / "candidates"
SORTIES_EVIDENCE = SORTIES / "evidence"
SORTIES_ALERTES = SORTIES / "alerts"

# Décisions de l'analyste (confirmer / écarter / indéterminé), écrites par l'interface (app/).
# Séparées des sorties calculées : relancer le pipeline ne les efface jamais. Format : `Revue` du contrat.
# data/ est ignoré par Git : les revues restent sur la machine de démo.
REVUES = SORTIES / "revues.jsonl"  # enregistrements Revue du contrat, ajoutés à la suite
