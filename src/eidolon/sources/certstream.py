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
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from eidolon.contract import Precision, Source

from .normalisation import Vue


def utc(secondes: float) -> str:
    return datetime.fromtimestamp(int(secondes), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def lire(chemin) -> Iterator[Vue]:
    chemin = Path(chemin)
    ref = f"certstream/{chemin.parent.name}/{chemin.name}"  # relatif à data/, comme sur le S3
    ouvrir = gzip.open if chemin.suffix == ".gz" else open
    with ouvrir(chemin, "rt", encoding="utf-8") as f:
        for n, ligne in enumerate(f, 1):
            try:
                d = json.loads(ligne)
                recu, noms = d["recu"], d["domaines"]
            except (json.JSONDecodeError, KeyError, TypeError):
                continue  # ligne tronquée (arrêt de l'enregistreur) : ignorée
            certificat = {"emetteur": d.get("emetteur"), "serie": d.get("serie"),
                          "valide_des": utc(d["not_before"]) if d.get("not_before") else None}
            observe_le = utc(recu)
            for nom in dict.fromkeys(noms):  # un nom répété dans le même certificat ne compte qu'une fois
                yield Vue(nom_brut=nom, source=Source.CERTSTREAM.value, observe_le=observe_le,
                          precision_date=Precision.SECONDE.value, ref_brute=f"{ref}:{n}", certificat=certificat)
