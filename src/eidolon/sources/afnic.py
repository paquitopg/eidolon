"""A07 : lit les listes quotidiennes Afnic (data/afnic/quotidien/AAAAMMJJ_CREA_fr.txt).

Périmètre : MVP (P0).

Format (scripts/archiver_afnic.py) : un en-tête de lignes « # », puis un domaine par ligne, puis « #EOF ».
Le fichier daté J est publié le jour J et liste les domaines créés à J-1 (contrat, section 4) :
`observe_le` = J à minuit UTC, précision « jour ». La date de création se retrouve par `ref_brute`.
"""
from __future__ import annotations

import re
import warnings
from collections.abc import Iterator
from pathlib import Path

from eidolon.contract import Precision, Source

from .normalisation import Vue

_NOM = re.compile(r"^(\d{4})(\d{2})(\d{2})_CREA_fr\.txt$")


class EncodageDouteux(UserWarning):
    """Fichier lu avec des octets non-UTF8 (remplacés par U+FFFD, invisible dans le bilan des rejets :
    une ligne ainsi abîmée échoue ensuite la conversion IDNA et se confond avec un rejet ordinaire)."""


def date_publication(chemin: Path) -> str:
    """« 20261130_CREA_fr.txt » → « 2026-11-30T00:00:00Z »."""
    m = _NOM.match(Path(chemin).name)
    if not m:
        raise ValueError(f"nom de fichier Afnic inattendu : {Path(chemin).name} (AAAAMMJJ_CREA_fr.txt)")
    return f"{m[1]}-{m[2]}-{m[3]}T00:00:00Z"


def lire(chemin) -> Iterator[Vue]:
    chemin = Path(chemin)
    observe_le = date_publication(chemin)
    abimees = 0
    with open(chemin, encoding="utf-8", errors="replace") as f:
        for n, ligne in enumerate(f, 1):
            if "�" in ligne:
                abimees += 1
            nom = ligne.strip()
            if not nom or nom.startswith("#"):
                continue
            yield Vue(nom_brut=nom, source=Source.AFNIC_QUOTIDIEN.value, observe_le=observe_le,
                      precision_date=Precision.JOUR.value, ref_brute=f"afnic/quotidien/{chemin.name}:{n}")
    if abimees:
        warnings.warn(f"afnic/quotidien/{chemin.name} : {abimees} ligne(s) avec des octets non-UTF8 "
                      f"(remplacés par U+FFFD, probablement rejetés ensuite sans que ce soit visible)",
                      EncodageDouteux, stacklevel=2)
