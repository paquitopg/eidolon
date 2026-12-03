"""A07b : lit le fichier mensuel Afnic (data/afnic/mensuel/AAAAMM_OPENDATA_A-NomsDeDomaineEnPointFr.zip).

Tous les .fr ayant existé depuis 2014, avec leur date de création et de retrait (domaines supprimés compris).
Sert à rejouer le passé : retrouver ce que la liste quotidienne aurait montré un jour donné.

Format : CSV « ; » en UTF-8 dans l'archive, colonnes « Nom de domaine », …, « Date de création » (JJ-MM-AAAA),
« Date de retrait du WHOIS ». Les noms accentués sont en clair (la normalisation A07 les passe en punycode).
`observe_le` = création + 1 jour à minuit UTC : c'est le jour où la liste quotidienne l'aurait publié
(le fichier du jour J liste les domaines créés à J-1, contrat section 4). Précision « jour ».
Ne lit que le nom et les dates : les colonnes sur le titulaire ne sont jamais chargées (minimisation, F02).
"""
from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

from eidolon.contract import Precision, Source

from .normalisation import Vue

COL_NOM, COL_CREATION = "Nom de domaine", "Date de création"


def _lignes(chemin: Path) -> Iterator[tuple[int, str, date]]:
    """(numéro de ligne, nom, date de création) de chaque domaine de l'archive."""
    with zipfile.ZipFile(chemin) as z:
        membre = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(membre) as f:
            lecteur = csv.reader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter=";")
            entete = next(lecteur)
            i_nom, i_crea = entete.index(COL_NOM), entete.index(COL_CREATION)
            for n, l in enumerate(lecteur, 2):
                try:
                    yield n, l[i_nom], datetime.strptime(l[i_crea], "%d-%m-%Y").date()
                except (IndexError, ValueError):
                    continue  # ligne incomplète ou date illisible


def dates_de_creation(chemin, domaines: Iterable[str]) -> dict[str, date]:
    """Date de création de chaque domaine demandé (nom tel qu'écrit dans le fichier, en minuscules)."""
    cherches = {d.lower() for d in domaines}
    return {nom.lower(): cree for _, nom, cree in _lignes(Path(chemin)) if nom.lower() in cherches}


def lire(chemin, jours: Iterable[date]) -> Iterator[Vue]:
    """Une Vue par domaine créé l'un des jours demandés, telle que la liste quotidienne l'aurait montrée."""
    chemin, jours = Path(chemin), set(jours)
    for n, nom, cree in _lignes(chemin):
        if cree in jours:
            publie = cree + timedelta(days=1)
            yield Vue(nom_brut=nom, source=Source.AFNIC_MENSUEL.value, observe_le=f"{publie.isoformat()}T00:00:00Z",
                      precision_date=Precision.JOUR.value, ref_brute=f"afnic/mensuel/{chemin.name}:{n}")
