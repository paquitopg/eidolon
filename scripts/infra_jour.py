"""Score infra (B03) de chaque domaine d'une journée de certstream, en CSV (pour régler le score, B06).

    make infra JOUR=2026-12-02                         # télécharge les heures manquantes, puis calcule
    .venv/bin/python -I scripts/infra_jour.py --jour 2026-12-02 [--processus 3]

Seul l'indice B03 tourne (le plus rapide) : ~1 à 2 min par heure au lieu de ~15 pour toute la chaîne.
Un passage = une heure de certstream, comme dans la chaîne (T02) et C04 : la fenêtre de B03 est l'heure.
B03 est calculé sur TOUS les domaines de l'heure ; dans la chaîne, il ne compte que pour ceux que B01 ou B02
signalent aussi. Mêmes valeurs, mais ici sur tous les domaines.

Sortie : data/infra/<jour>.csv.gz, une ligne par domaine enregistrable vu dans l'heure :
    domaine            domaine enregistrable
    heures_vues        nombre d'heures du jour où il apparaît dans certstream
    infra_valeur       la plus forte sur la journée : 0 (rien), 0.3 (faible), 0.6 (moyenne)
    infra_force        aucune, faible, moyenne
    heure_max          heure (HH) de la valeur la plus forte
    nb_lies            nombre de domaines reliés (même certificat, même nom sur une autre extension)
    lies_exemples      jusqu'à 5 domaines reliés
    cree_afnic_ce_jour 1 si le domaine est dans la liste Afnic des créations de ce jour (si elle est en local)
    explication        phrase de B03 pour la valeur la plus forte

Heures exclues (décision de Rose, evaluation/c04_volume.py) : réservées aux tests de B01 et B02, aucun nom de
domaine ne doit en sortir. Les heures déjà regardées pendant le réglage de B01/B02 sont gardées mais listées
dans data/infra/<jour>.heures.txt : un poids réglé dessus serait un peu optimiste.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src")]

from eidolon.config import DATA  # noqa: E402

# Recopié de evaluation/c04_volume.py (Rose) : y reporter tout changement.
EXCLUES = {"2026-12-02/14": "B02-T2", "2026-12-01/22": "B02-T1", "2026-12-02/20": "B01-R3",
           "2026-12-03/01": "B01-R5", "2026-12-03/04": "B01-R4", "2026-12-03/05": "B01-R6"}
DEJA_VUES = {"2026-12-02/09", "2026-12-02/10", "2026-12-02/11", "2026-12-02/13",  # développement B01/B02
             "2026-12-02/03", "2026-12-02/16"}  # test unique de B01 v0.3.0
ORDRE = {"aucune": 0, "faible": 1, "moyenne": 2, "forte": 3}


def heure_de(f: Path) -> str:
    return f"{f.parent.name}/{f.name[:2]}"


def une_heure(fichier: str) -> tuple[str, dict]:
    """{domaine: (valeur, force, nb_lies, lies, explication)} pour une heure de certstream."""
    import warnings

    from eidolon.indices import infra
    from eidolon.sources import construire_candidats
    f = Path(fichier)
    with warnings.catch_warnings(record=True) as alertes:
        warnings.simplefilter("always")
        candidats, _ = construire_candidats(certstream=[f])
    calcule_le = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = {}
    for e in infra.evaluer_lot(candidats, {"calcule_le": calcule_le, "fenetre": candidats}):
        d = e.nom_hote
        lies = [x.removeprefix("cand:") for x in (e.candidats_lies or [])]
        out[d] = (e.valeur or 0.0, str(e.force.value if hasattr(e.force, "value") else e.force),
                  (e.details or {}).get("nb_lies", 0), lies[:5], e.explication)
    for a in alertes:
        print(f"  ⚠ {heure_de(f)} : {a.message}", flush=True)
    return heure_de(f), out


def afnic_du_jour(jour: str) -> set[str]:
    f = DATA / "afnic" / "quotidien" / f"{jour.replace('-', '')}_CREA_fr.txt"
    if not f.exists():
        return set()
    from eidolon.sources import construire_candidats
    return {c.domaine_enregistrable for c in construire_candidats(afnic=[f])[0]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jour", required=True, help="AAAA-MM-JJ")
    ap.add_argument("--processus", type=int, default=3, help="heures calculées en parallèle (~3 Go chacune)")
    ap.add_argument("--sortie", type=Path, default=DATA / "infra")
    a = ap.parse_args()

    fichiers = sorted((DATA / "certstream" / a.jour).glob("*.jsonl.gz"))
    gardes = [f for f in fichiers if heure_de(f) not in EXCLUES]
    exclues = sorted({heure_de(f) for f in fichiers} - {heure_de(f) for f in gardes})
    if not gardes:
        print(f"Aucune heure certstream du {a.jour} dans data/certstream/ : make donnees CERTSTREAM={a.jour}")
        return 1
    print(f"{a.jour} : {len(gardes)} fichiers d'heure, exclues {exclues or 'aucune'} ; {a.processus} en parallèle")
    t0 = time.time()
    jour: dict[str, list] = {}  # domaine → [valeur, force, heure, nb_lies, lies, explication, heures_vues]
    with ProcessPoolExecutor(a.processus) as pool:
        for h, res in pool.map(une_heure, map(str, gardes)):
            for d, (v, force, nb, lies, expl) in res.items():
                x = jour.get(d)
                if x is None:
                    jour[d] = [v, force, h[-2:], nb, lies, expl, 1]
                    continue
                x[6] += 1
                if v > x[0]:
                    x[:6] = [v, force, h[-2:], nb, lies, expl]
            print(f"  {h} : {len(res)} domaines ({time.time() - t0:.0f} s)", flush=True)
    afnic = afnic_du_jour(a.jour)
    a.sortie.mkdir(parents=True, exist_ok=True)
    cible = a.sortie / f"{a.jour}.csv.gz"
    with gzip.open(cible.with_suffix(".tmp"), "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["domaine", "heures_vues", "infra_valeur", "infra_force", "heure_max", "nb_lies", "lies_exemples",
                    "cree_afnic_ce_jour", "explication"])
        for d in sorted(jour):
            v, force, h, nb, lies, expl, n = jour[d]
            w.writerow([d, n, v, force, h, nb, " ".join(lies), int(d in afnic) if afnic else "", expl])
    cible.with_suffix(".tmp").replace(cible)
    vues = sorted({heure_de(f) for f in gardes})
    (a.sortie / f"{a.jour}.heures.txt").write_text(
        "heures calculées : " + " ".join(vues) + "\nheures exclues (réservées) : " + " ".join(exclues)
        + "\nheures déjà regardées pendant le réglage de B01/B02 : " + " ".join(h for h in vues if h in DEJA_VUES)
        + "\n", encoding="utf-8")
    n03 = sum(1 for x in jour.values() if x[0] >= 0.3)
    n06 = sum(1 for x in jour.values() if x[0] >= 0.6)
    print(f"{len(jour)} domaines, infra ≥ 0,3 : {n03} ({100 * n03 / max(len(jour), 1):.1f} %), dont 0,6 : {n06} ; "
          f"Afnic du jour : {len(afnic & jour.keys())}/{len(afnic)} vus dans certstream ; "
          f"{time.time() - t0:.0f} s → {cible}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
