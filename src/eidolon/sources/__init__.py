"""A07 : sources Afnic et certstream → Candidate normalisés (contrat T01).

    from eidolon.sources import construire_candidats
    candidats, bilan = construire_candidats(afnic=[".../20261130_CREA_fr.txt"], certstream=[".../09.jsonl.gz"])

En ligne de commande : `python -m eidolon.sources --help`.
"""
from __future__ import annotations

from collections import Counter
from itertools import chain

from eidolon.contract import Candidate

from . import afnic as lecteur_afnic
from . import certstream as lecteur_certstream
from .normalisation import Vue, normaliser_nom, regrouper

__all__ = ["construire_candidats", "Vue", "normaliser_nom", "regrouper"]


def construire_candidats(afnic=(), certstream=(), psl=None, officiels=None) -> tuple[list[Candidate], Counter]:
    """Lit les fichiers bruts et renvoie les Candidate (un par domaine enregistrable) et le bilan.

    `psl` et `officiels` sont chargés depuis data/ s'ils ne sont pas fournis (tests : les fournir).
    """
    if psl is None or officiels is None:
        from eidolon.reference import charger
        psl = psl or charger.psl()
        officiels = charger.domaines_officiels() if officiels is None else officiels
    vues = chain((v for f in afnic for v in lecteur_afnic.lire(f)),
                 (v for f in certstream for v in lecteur_certstream.lire(f)))
    return regrouper(vues, psl, officiels)

