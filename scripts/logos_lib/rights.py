"""Classes de droits des images (stockage / analyse / redistribution) et durées de conservation (F02 §4).

| rights_class                         | Stockage + analyse | Redistribution                                          |
|--------------------------------------|--------------------|---------------------------------------------------------|
| free_pd                              | oui                | oui (domaine public / CC0) ; droit des marques réservé  |
| free_attribution                     | oui                | oui avec attribution (et partage à l'identique si SA)   |
| dataset_cc_by_sa_logo_rights_owner   | oui                | NON acquise : compilation CC BY-SA, logos aux titulaires|
| internal_analysis_only               | oui (TDM, F02)     | non                                                     |
| unknown                              | à vérifier         | non                                                     |
Dans tous les cas : un logo est une marque ; aucun usage ne doit suggérer une affiliation avec son titulaire.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

REDISTRIBUTABLE = {"free_pd", "free_attribution"}
# F02 §4 : « candidats et preuves techniques autorisés : 30 jours maximum » — appliqué aux images de sites et BIMI
# tant que la durée n'est pas validée par Chiara. Commons et LogoTrust : référentiels licenciés, durée du projet.
INTERNAL_RETENTION_DAYS = 30


def commons_class(license_code: str | None, license_short: str | None) -> str:
    s = f"{license_code or ''} {license_short or ''}".lower()
    if re.search(r"\b(pd|public domain|cc0)\b", s):
        return "free_pd"
    if re.search(r"cc[- ]by", s) or "gfdl" in s or re.search(r"\bfal\b", s):
        return "free_attribution"
    return "unknown"


def expiry(days: int = INTERNAL_RETENTION_DAYS) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
