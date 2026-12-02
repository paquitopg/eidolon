"""Réglage des seuils de B03 (infrastructure) sur RRN 2022, mesure sur RRN 2023-2025.

Séparation dans le temps : on règle sur une campagne passée, on mesure sur la suite, comme en
conditions réelles. RRN 2023-2025 ne sert qu'à la mesure finale, une seule fois, avec les seuils
choisis sur 2022 (et c'est la seule partie de RRN que C03 pourra présenter comme rappel).

Usage :
    python evaluation/b03_reglage.py [heure certstream de bruit de fond] [evaluation/b03_reglage.md]

Simulation : chaque domaine RRN daté devient un Candidate vu à son premier certificat émis après
sa création (crt.sh, data/crtsh/), avec les certificats de sa première journée ; un domaine sans
certificat est vu le jour de sa création, sans certificat. Pour chaque jour D, la fenêtre de B03
contient les domaines RRN de la même partie vus entre D - FENETRE et D. Détecté = statut « calculé ».

Bruit de fond : part des candidats d'une heure réelle de certstream (non étiquetée, en grande
majorité légitime) pour lesquels B03 déclenche. Règle de choix, fixée avant de regarder 2023-2025 :
le meilleur rappel sur 2022 parmi les réglages qui ne déclenchent pas plus souvent sur le bruit de
fond que les seuils a priori (10, 4) ; à égalité, le moins de bruit, puis la plus petite fenêtre.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from itertools import product
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts")]

from eidolon.contract import Candidate, Observation, Provenance  # noqa: E402
from eidolon.indices import infra  # noqa: E402

DATA = RACINE / "data"
BRUIT = DATA / "certstream" / "2026-12-02" / "19.jsonl.gz"
SORTIE = RACINE / "evaluation" / "b03_reglage.md"
GRILLE = {"CERTIFICAT_MUTUALISE": [5, 10, 20], "ETIQUETTE_MIN": [3, 4, 5, 6], "FENETRE_JOURS": [0, 1, 3]}
A_PRIORI = {"CERTIFICAT_MUTUALISE": 10, "ETIQUETTE_MIN": 4}
PROVENANCE = Provenance(nature="réel", note="Domaine RRN publié par VIGINUM, certificats crt.sh : évaluation seulement.")


def _iso(s: str) -> str:
    return s[:19] + "Z"


def candidats_rrn() -> dict[str, list[tuple[date, Candidate]]]:
    """{"2022": [...], "2023-2025": [...]} : (jour vu, Candidate) pour chaque domaine RRN daté."""
    parts = defaultdict(list)
    with (DATA / "rrn_certificats.csv").open(encoding="utf-8") as f:
        lignes = [l for l in csv.DictReader(f) if l["cree_le"] and l["statut"] in ("certificats", "aucun certificat")]
    for l in lignes:
        rd, cree = l["domaine"], date.fromisoformat(l["cree_le"])
        seuil = (cree - timedelta(days=1)).isoformat()
        fichier = DATA / "crtsh" / f"{rd}.json"
        certs = sorted((c for c in json.loads(fichier.read_text()) if c["not_before"] >= seuil),
                       key=lambda c: c["not_before"]) if fichier.exists() else []
        if certs:
            debut = datetime.fromisoformat(certs[0]["not_before"])
            obs = [Observation(source="crtsh", observe_le=_iso(c["not_before"]), precision_date="seconde",
                               nom_hote=rd, ref_brute=f"crtsh/{rd}.json:{c['id']}",
                               certificat={"emetteur": c["issuer_name"], "serie": str(c["id"]),
                                           "valide_des": _iso(c["not_before"])})
                   for c in certs if datetime.fromisoformat(c["not_before"]) - debut <= timedelta(days=1)]
            vu = debut.date()
        else:
            obs = [Observation(source="crtsh", observe_le=f"{cree}T00:00:00Z", precision_date="jour",
                               nom_hote=rd, ref_brute="rrn_certificats.csv")]
            vu = cree
        c = Candidate(id_candidat=f"cand:{rd}", domaine_enregistrable=rd, noms_hote=[rd], observations=obs,
                      provenance=PROVENANCE)
        parts["2022" if cree.year == 2022 else "2023-2025"].append((vu, c))
    return parts


def _appliquer(reglage: dict) -> None:
    infra.CERTIFICAT_MUTUALISE = reglage["CERTIFICAT_MUTUALISE"]
    infra.ETIQUETTE_MIN = reglage["ETIQUETTE_MIN"]


def rappel(part: list[tuple[date, Candidate]], reglage: dict) -> tuple[int, int]:
    _appliquer(reglage)
    par_jour = defaultdict(list)
    for vu, c in part:
        par_jour[vu].append(c)
    detectes = 0
    for jour, cs in par_jour.items():
        fenetre = [c for vu, c in part if jour - timedelta(days=reglage["FENETRE_JOURS"]) <= vu <= jour]
        ev = infra.evaluer_lot(cs, {"calcule_le": f"{jour}T23:59:59Z", "fenetre": fenetre})
        detectes += sum(e.statut == "calculé" for e in ev)
    return detectes, len(part)


def bruit_de_fond(candidats, reglage: dict) -> float:
    _appliquer(reglage)
    ev = infra.evaluer_lot(candidats, {"calcule_le": "2026-12-02T23:59:59Z", "fenetre": candidats})
    return sum(e.statut == "calculé" for e in ev) / len(candidats)


def choisir(resultats: list[dict]) -> dict:
    plafond = next(r["bruit"] for r in resultats
                   if all(r[k] == v for k, v in A_PRIORI.items()) and r["FENETRE_JOURS"] == 0)
    admis = [r for r in resultats if r["bruit"] <= plafond + 1e-12]
    return max(admis, key=lambda r: (r["rappel_2022"], -r["bruit"], -r["FENETRE_JOURS"]))


def _pct(n, d):
    return f"{n} / {d} ({100 * n / d:.1f} %)".replace(".", ",")


def main(bruit: Path = BRUIT, sortie: Path = SORTIE) -> None:
    from eidolon.sources import construire_candidats
    parts = candidats_rrn()
    fond, _ = construire_candidats(certstream=[bruit])
    bruits = {(m, e): bruit_de_fond(fond, {"CERTIFICAT_MUTUALISE": m, "ETIQUETTE_MIN": e})
              for m, e in product(GRILLE["CERTIFICAT_MUTUALISE"], GRILLE["ETIQUETTE_MIN"])}
    resultats = []
    for m, e, w in product(*GRILLE.values()):
        reglage = {"CERTIFICAT_MUTUALISE": m, "ETIQUETTE_MIN": e, "FENETRE_JOURS": w}
        d, n = rappel(parts["2022"], reglage)
        resultats.append({**reglage, "rappel_2022": d, "n_2022": n, "bruit": bruits[(m, e)]})
    choix = choisir(resultats)
    a_priori = next(r for r in resultats if all(r[k] == v for k, v in A_PRIORI.items()) and r["FENETRE_JOURS"] == 0)
    test = {nom: rappel(parts["2023-2025"], r) for nom, r in (("choisi", choix), ("a priori", a_priori))}
    lignes = "\n".join(
        f"| {r['CERTIFICAT_MUTUALISE']} | {r['ETIQUETTE_MIN']} | {r['FENETRE_JOURS']} | "
        f"{_pct(r['rappel_2022'], r['n_2022'])} | {100 * r['bruit']:.2f} %".replace(".", ",") + " |"
        + (" **choisi**" if r is choix else "") for r in resultats)
    texte = f"""# Réglage de B03 sur RRN 2022, mesure sur RRN 2023-2025

Généré par `evaluation/b03_reglage.py` le {date.today().isoformat()}. Règle de choix et simulation : voir l'en-tête du script.

## Résultat

- **Réglage choisi sur 2022 :** certificat mutualisé au-delà de {choix['CERTIFICAT_MUTUALISE']} domaines, étiquettes de {choix['ETIQUETTE_MIN']} lettres et plus, fenêtre de {choix['FENETRE_JOURS']} jour(s) avant le jour vu. Bruit de fond : {100 * choix['bruit']:.2f} % des candidats d'une heure de certstream.
- **Rappel de B03 seul sur RRN 2023-2025 (jamais vu pendant le réglage) :** {_pct(*test['choisi'])}. Avec les seuils a priori : {_pct(*test['a priori'])}.
- Sur 2022, le réglage choisi atteint {_pct(choix['rappel_2022'], choix['n_2022'])}. Ce chiffre est optimiste par construction : il ne doit pas être présenté comme une performance.

## Limites

- B03 seul : c'est la part des domaines RRN qu'un fait de groupe relie à un autre domaine RRN de la fenêtre. Le rappel du produit (C03) combinera les indices.
- Simulation à partir de crt.sh, pas du flux : un domaine est « vu » à son premier certificat après création.
- Bruit de fond mesuré sur une seule heure de certstream, non étiquetée : un majorant du taux de fausses alertes, pas un taux mesuré.
- La fenêtre de plusieurs jours ne change pas le bruit mesuré sur une heure, mais en ajouterait sur une vraie fenêtre plus longue.

## Grille (réglage sur 2022)

| Certificat mutualisé au-delà de | Étiquette min. | Fenêtre (jours) | Rappel 2022 | Bruit de fond |
|---|---|---|---|---|
{lignes}
"""
    Path(sortie).write_text(texte, encoding="utf-8")
    print(texte)


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:3]))
