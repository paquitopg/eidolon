"""A07 : lit les archives horaires certstream (data/certstream/AAAA-MM-JJ/HH.jsonl.gz).

Périmètre : MVP (P0).

Format (scripts/enregistrer_certstream.py) : une ligne JSON par certificat,
`{"recu", "domaines", "not_before", "emetteur", "journal", "serie"}`, dates en secondes depuis 1970.
Chaque nom du certificat devient une vue : `observe_le` = réception (`recu`), précision « seconde ».
Le certificat (émetteur, numéro de série, début de validité) est gardé pour l'indice infrastructure (B03).
"""
from __future__ import annotations

import gzip
import json
import warnings
import zlib
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from eidolon.contract import Precision, Source

from .normalisation import Vue


def utc(secondes: float) -> str:
    return datetime.fromtimestamp(int(secondes), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FichierTronque(UserWarning):
    """Archive coupée avant sa fin (arrêt brutal de l'enregistreur) : les lignes lues sont gardées."""


def lire(chemin) -> Iterator[Vue]:
    """Une Vue par nom de chaque certificat. Une archive tronquée n'arrête rien : ce qui a pu être lu
    est gardé, et un avertissement FichierTronque le signale (la chaîne l'affiche)."""
    chemin = Path(chemin)
    ref = f"certstream/{chemin.parent.name}/{chemin.name}"  # relatif à data/, comme sur le S3
    ouvrir = gzip.open if chemin.suffix == ".gz" else open
    try:
        yield from _lignes(chemin, ref, ouvrir)
    except (EOFError, zlib.error, gzip.BadGzipFile) as e:
        warnings.warn(f"{ref} tronqué ({type(e).__name__}) : lignes lues jusqu'à la coupure gardées",
                      FichierTronque, stacklevel=2)


def _lignes(chemin: Path, ref: str, ouvrir) -> Iterator[Vue]:
    with ouvrir(chemin, "rt", encoding="utf-8") as f:
        for n, ligne in enumerate(f, 1):
            try:
                d = json.loads(ligne)
                recu, noms = d["recu"], d["domaines"]
                # Les conversions de date doivent être DANS le try : une ligne JSON valide mais au
                # « recu »/« not_before » non numérique lèverait sinon ValueError hors du filet, et une
                # seule ligne abîmée ferait perdre toute l'heure (jusqu'à ~690 000 candidats).
                observe_le = utc(recu)
                certificat = {"emetteur": d.get("emetteur"), "serie": d.get("serie"),
                              "valide_des": utc(d["not_before"]) if d.get("not_before") else None}
                noms = list(dict.fromkeys(noms))  # dédoublonne ; lève si « domaines » n'est pas itérable
            except (json.JSONDecodeError, KeyError, TypeError, ValueError, OverflowError, OSError):
                continue  # ligne abîmée (JSON, champ manquant/non itérable, date non numérique) : ignorée
            for nom in noms:  # un nom répété dans le même certificat ne compte qu'une fois
                yield Vue(nom_brut=nom, source=Source.CERTSTREAM.value, observe_le=observe_le,
                          precision_date=Precision.SECONDE.value, ref_brute=f"{ref}:{n}", certificat=certificat)
