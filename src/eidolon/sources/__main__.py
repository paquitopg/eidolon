"""A07 en ligne de commande : lit des fichiers bruts, affiche le bilan, écrit les Candidate si demandé.

    python -m eidolon.sources --afnic data/afnic/quotidien/20261130_CREA_fr.txt
    python -m eidolon.sources --certstream data/certstream/2026-12-02/12.jsonl.gz --sortie /tmp/candidats

Avec --sortie, un fichier par jour d'alerte (plus ancienne observation) : <sortie>/AAAA-MM-JJ.jsonl.gz.
Remplir data/out/ est le rôle de la chaîne T02 (pipeline.py), pas de cette commande.
"""
from __future__ import annotations

import argparse
import time
from collections import defaultdict
from pathlib import Path

from eidolon.contract import ecrire_jsonl, jour_alerte

from . import construire_candidats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--afnic", nargs="*", default=[], type=Path, help="listes quotidiennes AAAAMMJJ_CREA_fr.txt")
    ap.add_argument("--certstream", nargs="*", default=[], type=Path, help="archives horaires HH.jsonl.gz")
    ap.add_argument("--sortie", type=Path, help="dossier où écrire les Candidate, un fichier par jour")
    a = ap.parse_args()
    if not a.afnic and not a.certstream:
        ap.error("donner au moins un fichier --afnic ou --certstream")

    debut = time.time()
    candidats, bilan = construire_candidats(afnic=a.afnic, certstream=a.certstream)
    print(f"{len(candidats)} candidats en {time.time() - debut:.1f} s")
    for cle, n in sorted(bilan.items(), key=lambda kv: -kv[1]):
        print(f"  {n:>9}  {cle}")

    if a.sortie:
        par_jour = defaultdict(list)
        for c in candidats:
            par_jour[jour_alerte(c)].append(c)
        for jour, lot in sorted(par_jour.items()):
            ecrire_jsonl(a.sortie / f"{jour}.jsonl.gz", lot)
            print(f"  → {a.sortie / f'{jour}.jsonl.gz'} ({len(lot)})")


if __name__ == "__main__":
    main()
