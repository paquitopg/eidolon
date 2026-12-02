"""Charge les référentiels construits par scripts/ (CPPAP, COG, lexique) et les CSV de ce dossier.

Périmètre : MVP (P0).

Pour l'instant : ce dont A07 a besoin (Public Suffix List, domaines officiels à écarter).
Les indices ajoutent ici leurs propres chargements (référence des noms pour B01, etc.).
Les données viennent de `make donnees` ; une erreur claire dit quoi lancer si elles manquent.
"""
from __future__ import annotations

import csv
from functools import cache
from pathlib import Path

from cppap_lib.psl import PublicSuffixList

from eidolon import config

ICI = Path(__file__).resolve().parent


def _dernier(dossier: Path, quoi: str) -> Path:
    versions = sorted(p for p in dossier.iterdir() if p.is_dir()) if dossier.is_dir() else []
    if not versions:
        raise FileNotFoundError(f"{quoi} absent de {dossier} : lancer `make donnees`")
    return versions[-1]


@cache
def psl() -> PublicSuffixList:
    """Public Suffix List figée (dernier commit téléchargé)."""
    return PublicSuffixList(_dernier(config.PSL, "Public Suffix List") / "public_suffix_list.dat")


@cache
def domaines_officiels() -> frozenset[str]:
    """Domaines enregistrables légitimes, écartés par A07 avant tout indice.

    - médias de référence CPPAP (`use_as_domain_reference` : exclut les plateformes comme youtube.com) ;
    - institutions, partis et candidats de `institutions.csv` (A05), dès qu'elle est remplie.
    Sert uniquement à écarter : ce n'est pas une liste de négatifs vérifiés.
    """
    import pandas as pd

    md = pd.read_parquet(_dernier(config.PROCESSED / "cppap", "Référentiel CPPAP") / "media_domains.parquet",
                         columns=["registrable_domain", "use_as_domain_reference"])
    domaines = set(md.loc[md["use_as_domain_reference"], "registrable_domain"])
    # Même normalisation qu'A07 : « www.exemple.fr » ou « Exemple.FR » donnent « exemple.fr ».
    from eidolon.sources.normalisation import normaliser_nom
    with open(ICI / "institutions.csv", encoding="utf-8") as f:
        for ligne in csv.DictReader(f):
            res = normaliser_nom((ligne.get("domaine") or "").strip(), psl())
            if isinstance(res, tuple):
                domaines.add(res[1])
    return frozenset(domaines)
