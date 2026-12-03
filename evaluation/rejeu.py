"""A07b : rejouer le passé dans la chaîne T02, pour mesurer le rappel (C03) sur des campagnes connues.

Principe : pour chaque faux site connu, reconstituer ce qu'eidolon aurait vu le jour de son apparition,
dans sa botte de foin quand on l'a, puis passer chaque journée dans la chaîne normale (indices + score),
sans aucun réglage d'après les réponses. Les sorties vont dans data/evaluation/rejeu/<campagne>/,
jamais dans data/out/ (l'interface n'affiche pas l'évaluation).

    python evaluation/rejeu.py copycop     # 84 sites PROPAGIA (.fr), botte de foin : tous les .fr créés le même jour
    python evaluation/rejeu.py rrn         # domaines RRN datés (crt.sh), sans botte de foin historique

Vérité terrain : lue ICI seulement (listes de domaines), jamais écrite dans un Candidate (provenance neutre).
Les Candidate de la botte de foin et des faux sites sont construits de la même façon : rien ne les distingue.

Limites, dites dans le bilan :
- CopyCop : la date de création vient du fichier mensuel Afnic, qui ne garde que la DERNIÈRE création. Un domaine
  supprimé puis réenregistré a une date postérieure à ses articles : il est compté à part (« réenregistré »).
- RRN : 2022 a servi à régler B03 → seul RRN 2023-2025 est un test ; 2022 est affiché à part, à ne pas annoncer.
- CopyCop : les affixes de B01 ont été écrits après avoir vu un extrait de CopyCop (indices/nom.py) ; pour B02,
  à confirmer avec sa responsable. Annoncer le chiffre CopyCop avec cette réserve.
- RRN : pas de flux de certificats historique ; chaque jour ne contient que les domaines RRN vus ce jour-là
  (fenêtre de B03 limitée à eux, comme dans evaluation/b03_reglage.py). Pas de volume d'alertes (C04) possible.
- Contenu (B04) : désactivé (visiterait aujourd'hui des sites d'hier) → « non calculé : entrée manquante ».
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts"), str(RACINE / "evaluation")]

import idna  # noqa: E402

from eidolon import pipeline  # noqa: E402
from eidolon.contract import Provenance, Statut, jour_alerte  # noqa: E402
from eidolon.reference import charger  # noqa: E402
from eidolon.sources import afnic_mensuel  # noqa: E402
from eidolon.sources.normalisation import regrouper  # noqa: E402

DATA = RACINE / "data"
SORTIE = DATA / "evaluation" / "rejeu"
NEUTRE = Provenance(nature="réel", note="Rejeu historique : observations reconstituées (évaluation).")
PEU_COUTEUX = pipeline.RAPIDES


def contexte_rejeu() -> dict:
    ctx = pipeline.contexte_par_defaut()
    ctx["corpus"] = None  # B04 : pas de visite de sites d'hier (voir l'en-tête)
    return ctx


def analyser_par_jour(par_jour: dict[date, list], contexte: dict) -> pipeline.Resultat:
    """Chaque journée passe seule dans la chaîne : la fenêtre de B03 est celle de ce jour-là."""
    tout = pipeline.Resultat([], [], [], {})
    for jour in sorted(par_jour):
        r = pipeline.analyser(par_jour[jour], contexte)
        tout.candidats += r.candidats
        tout.evidences += r.evidences
        tout.alertes += r.alertes
        tout.second_axe += r.second_axe  # S8 (EIDOLON_S8=1), sinon vide
    return tout


def signaux(resultat: pipeline.Resultat) -> dict[str, dict]:
    """Par candidat : indices peu coûteux « calculé », indice d'usurpation, alerte."""
    par = defaultdict(lambda: {"indices": set(), "note": None, "alerte": False})
    for e in resultat.evidences:
        if e.indice in PEU_COUTEUX and e.statut == Statut.CALCULE:
            par[e.id_candidat]["indices"].add(e.indice)
    for a in resultat.alertes:
        par[a.id_candidat]["note"], par[a.id_candidat]["alerte"] = a.indice_usurpation, a.alerte
    return par


def _pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f} %)" if d else "0/0"


# ------------------------------------------------------------------ CopyCop (PROPAGIA)
def copycop() -> None:
    zipf = glob.glob(str(DATA / "afnic" / "mensuel" / "*.zip"))
    if not zipf:
        sys.exit("fichier mensuel Afnic absent : make donnees AFNIC_MENSUEL… (python scripts/telecharger_donnees.py --afnic-mensuel)")
    prop = json.load(open(DATA / "evaluation" / "propagia" / "propagia.json", encoding="utf-8"))
    premier_article = {}
    for a in prop:
        d = a["url"].split("/")[2].removeprefix("www.")
        j = date(*map(int, reversed(a["date"].split("-"))))
        premier_article[d] = min(premier_article.get(d, j), j)
    forme = {d: (idna.decode(d) if "xn--" in d else d) for d in premier_article}  # le fichier écrit les accents en clair

    t = time.time()
    creation = afnic_mensuel.dates_de_creation(zipf[0], forme.values())
    cree = {d: creation.get(forme[d].lower()) for d in premier_article}
    reenregistres = {d for d, c in cree.items() if c and c > premier_article[d]}
    jours = {c for d, c in cree.items() if c and d not in reenregistres}
    print(f"{len(premier_article)} sites CopyCop ; dates de création retrouvées : {sum(c is not None for c in cree.values())} ;"
          f" réenregistrés après leurs articles (mis à part) : {len(reenregistres)} ; {len(jours)} journées à rejouer")

    candidats, bilan = regrouper(afnic_mensuel.lire(zipf[0], jours), charger.psl(), charger.domaines_officiels())
    par_jour = defaultdict(list)
    for c in candidats:
        par_jour[date.fromisoformat(jour_alerte(c))].append(c)
    print(f"botte de foin : {len(candidats)} .fr créés ces jours-là ({time.time() - t:.0f} s) ; analyse…")
    r = analyser_par_jour(par_jour, contexte_rejeu())
    ecrits = pipeline.ecrire(r, SORTIE / "copycop")

    s = signaux(r)
    vus = {d: f"cand:{d}" for d in premier_article if d not in reenregistres and cree[d]}
    sig = {d for d, i in vus.items() if s[i]["indices"]}
    ale = {d for d, i in vus.items() if s[i]["alerte"]}
    print(f"\nCopyCop (hors réenregistrés), vus le jour de leur publication Afnic :")
    print(f"  signalés par au moins un indice peu coûteux : {_pct(len(sig), len(vus))}")
    print(f"  alerte (indice d'usurpation ≥ seuil)         : {_pct(len(ale), len(vus))}")
    print(f"  par indice : {dict(Counter(x for d in sig for x in s[vus[d]]['indices']))}")
    avance = sorted((premier_article[d] - date.fromisoformat(jour_alerte(next(c for c in r.candidats if c.id_candidat == vus[d])))).days
                    for d in sig)
    if avance:
        print(f"  jours d'avance sur le premier article (signalés) : médiane {avance[len(avance) // 2]}, min {avance[0]}, max {avance[-1]}")
    autres = [x for x in r.candidats if x.id_candidat not in set(vus.values())]
    fp_sig = sum(1 for x in autres if s[x.id_candidat]["indices"])
    fp_ale = sum(1 for x in autres if s[x.id_candidat]["alerte"])
    print(f"  botte de foin (autres .fr des mêmes jours, non étiquetés) : {_pct(fp_sig, len(autres))} signalés,"
          f" {fp_ale} alertes, soit {fp_ale / len(jours):.1f} alertes par jour rejoué")
    print(f"  sorties : {ecrits[0].parent.parent}/")


# ------------------------------------------------------------------ RRN (VIGINUM, crt.sh)
def rrn() -> None:
    import csv
    from b03_reglage import candidats_rrn  # construction de Paco (premier certificat après création)
    categories = {l["domain"]: l["category"] for l in csv.DictReader(open(RACINE / "evaluation" / "rrn_categories.csv", encoding="utf-8"))}
    # RRN 2022 a servi à régler B03 (evaluation/b03_reglage.py) : c'est un jeu de RÉGLAGE, pas de test.
    # Seul RRN 2023-2025 mesure le rappel ; 2022 est affiché à part, pour information, jamais comme résultat.
    parts = candidats_rrn()
    for part, titre in (("2023-2025", "TEST (seul chiffre à annoncer)"),
                        ("2022", "RÉGLAGE de B03 : pour information, à ne pas annoncer")):
        par_jour = defaultdict(list)
        for vu, c in parts.get(part, []):
            par_jour[vu].append(replace(c, provenance=NEUTRE))  # l'étiquette RRN ne voyage pas avec le candidat
        n = sum(len(v) for v in par_jour.values())
        print(f"\n=== RRN {part} — {titre} : {n} domaines datés, {len(par_jour)} journées")
        r = analyser_par_jour(par_jour, contexte_rejeu())
        ecrits = pipeline.ecrire(r, SORTIE / "rrn" / part)
        s = signaux(r)
        par_cat = defaultdict(list)
        for c in r.candidats:
            par_cat[categories.get(c.domaine_enregistrable, "hors C01")].append(c.id_candidat)
        for cat, ids in sorted(par_cat.items(), key=lambda kv: -len(kv[1])):
            par_indice = Counter(x for i in ids for x in s[i]["indices"])
            print(f"  {cat:<38} signalés {_pct(sum(1 for i in ids if s[i]['indices']), len(ids)):>14}"
                  f"  alerte {_pct(sum(1 for i in ids if s[i]['alerte']), len(ids)):>12}  {dict(par_indice)}")
        print(f"  sorties : {ecrits[0].parent.parent}/")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("campagne", choices=["copycop", "rrn"])
    a = ap.parse_args()
    {"copycop": copycop, "rrn": rrn}[a.campagne]()


if __name__ == "__main__":
    main()
