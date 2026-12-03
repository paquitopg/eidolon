"""Jeu de données pour régler le score (B06) : une ligne par domaine, ses indices, son étiquette, sa partie.

    python evaluation/jeu_score.py      # après : python evaluation/rejeu.py rrn  et  python evaluation/rejeu.py copycop

Sortie : data/evaluation/jeu_score/jeu_score.csv (data/ n'est pas dans Git).

Colonnes
    partie        entrainement (régler les poids) | validation (choisir le seuil, comparer des versions)
                  | test_rrn (même campagne, plus tard) | test_copycop (autre campagne) — les tests : UNE fois, à la fin
    origine       rrn_2022, afnic_2026_11, certstream_2026-12-02_12 | rrn_2023 | rrn_2024-2025 | copycop, copycop_botte
                  Protocole complet : docs/evaluation-protocole.md
    etiquette     1 = faux site connu ; 0 = non étiqueté (présumé ordinaire, JAMAIS vérifié : ne pas l'appeler « négatif »)
    jour          jour d'apparition (la chaîne range les domaines par jour : comparer les domaines d'un même jour)
    <indice>_valeur   valeur de l'indice (0 à 1) si calculé, 0 si absent, vide si non calculé / erreur
    <indice>_statut   calculé, absent, non_calculé, erreur
    nb_signaux    nombre d'indices peu coûteux à « calculé »
    note_actuelle indice_usurpation du score actuel (pour comparer)

Règles pour un chiffre honnête :
- ne JAMAIS régler sur les lignes « test » ; les regarder une seule fois, à la fin ;
- RRN 2022 a déjà servi à régler B03 : c'est un jeu de réglage, pas un test ;
- l'Afnic d'octobre 2026 a servi à entraîner B02 : il est exclu (ses valeurs B02 seraient biaisées vers le bas) ;
- biais connus : les faux sites d'entraînement (RRN 2022) sont surtout des slogans allemands vus par l'infra,
  ceux du test CopyCop des médias génériques français vus par le vocabulaire : un poids appris sur 2022
  peut mal se transposer. Le dire avec le chiffre.
"""
from __future__ import annotations

import csv
import glob
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts")]

from eidolon import config, pipeline  # noqa: E402
from eidolon.contract import Alert, Evidence, lire_jsonl  # noqa: E402
from eidolon.sources import construire_candidats  # noqa: E402

DATA = config.DATA
REJEU = DATA / "evaluation" / "rejeu"
SORTIE = DATA / "evaluation" / "jeu_score"
INDICES = ("nom", "commune_presse", "infra")
ECHANTILLON_CERTSTREAM = 50_000


def lignes(evidences, alertes, partie: str, origine: str, positifs: set[str] | None, tout_positif: bool = False):
    par = defaultdict(dict)
    for e in evidences:
        if e.indice not in INDICES:
            continue
        valeur = e.valeur if e.statut == "calculé" else (0.0 if e.statut == "absent" else None)
        ancien = par[e.id_candidat].get(e.indice)
        if ancien is None or (valeur or 0) > (ancien[0] or 0):  # plusieurs noms d'hôte : le plus fort
            par[e.id_candidat][e.indice] = (valeur, str(e.statut))
    for a in alertes:
        d = a.id_candidat.removeprefix("cand:")
        pos = tout_positif or (positifs is not None and a.id_candidat in positifs)
        ligne = {"partie": partie, "origine": origine if not (positifs and not pos) else origine + "_botte",
                 "domaine": d, "etiquette": int(pos), "jour": a.jour_alerte}
        for i in INDICES:
            v, s = par[a.id_candidat].get(i, (None, "non_calculé"))
            ligne[f"{i}_valeur"], ligne[f"{i}_statut"] = ("" if v is None else round(v, 4)), s
        ligne["nb_signaux"] = sum(ligne[f"{i}_statut"] == "calculé" for i in INDICES)
        ligne["note_actuelle"] = "" if a.indice_usurpation is None else a.indice_usurpation
        yield ligne


def lire_rejeu(dossier: Path):
    ev = [e for f in sorted(glob.glob(str(dossier / "evidence" / "*.jsonl.gz"))) for e in lire_jsonl(f, Evidence)]
    al = [a for f in sorted(glob.glob(str(dossier / "alerts" / "*.jsonl.gz"))) for a in lire_jsonl(f, Alert)]
    if not al:
        sys.exit(f"{dossier} vide : lancer d'abord python evaluation/rejeu.py (rrn et copycop)")
    return ev, al


def main() -> None:
    out = []
    # ---- RRN 2023 (validation) et 2024-2025 (test) : année de création d'après C01
    annee = {l["domain"]: l["created_on"][:4] for l in csv.DictReader(open(RACINE / "evaluation" / "rrn_categories.csv", encoding="utf-8"))}
    ev, al = lire_rejeu(REJEU / "rrn" / "2023-2025")
    for l in lignes(ev, al, "?", "?", None, tout_positif=True):
        val = annee.get(l["domaine"]) == "2023"
        out.append({**l, "partie": "validation" if val else "test_rrn", "origine": "rrn_2023" if val else "rrn_2024-2025"})
    # ---- CopyCop et sa botte de foin (rejeu A07b) : test sur une autre campagne
    ev, al = lire_rejeu(REJEU / "copycop")
    prop = json.load(open(DATA / "evaluation" / "propagia" / "propagia.json", encoding="utf-8"))
    copycop = {"cand:" + a["url"].split("/")[2].removeprefix("www.") for a in prop}
    out += lignes(ev, al, "test_copycop", "copycop", copycop)
    # ---- entraînement : RRN 2022 (rejeu), Afnic novembre 2026 et un échantillon de certstream (calculés ici)
    ev, al = lire_rejeu(REJEU / "rrn" / "2022")
    out += lignes(ev, al, "entrainement", "rrn_2022", None, tout_positif=True)
    ctx = pipeline.contexte_par_defaut()
    ctx["corpus"] = None  # B04 désactivé, comme dans le rejeu
    for f in sorted(config.AFNIC_QUOTIDIEN.glob("202611*_CREA_fr.txt")):
        r = pipeline.executer(afnic=[f], contexte=ctx)
        out += lignes(r.evidences, r.alertes, "entrainement", "afnic_2026_11", set())
        print(f"  {f.name} : {len(r.alertes)} domaines", flush=True)
    heure = config.CERTSTREAM / "2026-12-02" / "12.jsonl.gz"
    if heure.exists():
        cands, _ = construire_candidats(certstream=[heure])
        ech = random.Random(0).sample(cands, min(ECHANTILLON_CERTSTREAM, len(cands)))
        r = pipeline.analyser(ech, ctx)
        out += lignes(r.evidences, r.alertes, "entrainement", "certstream_2026-12-02_12", set())
        print(f"  certstream 12 h : {len(ech)} domaines (échantillon)", flush=True)

    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "jeu_score.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    bilan = defaultdict(lambda: [0, 0])
    for l in out:
        bilan[(l["partie"], l["origine"])][l["etiquette"]] += 1
    print(f"\n{len(out)} lignes → {SORTIE / 'jeu_score.csv'}")
    for (p, o), (n0, n1) in sorted(bilan.items()):
        print(f"  {p:<13} {o:<28} faux sites {n1:>5}   non étiquetés {n0:>6}")


if __name__ == "__main__":
    main()
