"""P V2 : priorisation par les preuves DÉCISIVES (méthode alternative à V1, choisie par EIDOLON_PRIORISATION_METHODE=v2
ou `methode = "v2"` dans priorisation.toml). Doc : docs/priorisation.md, section « P V2 ».

Ne change ni S7 ni S8 : V2 les APPELLE (regles_corroboration.calculer, second_axe.calculer) sur les indices rapides,
avant B04/B05, pour savoir à quoi servirait chaque analyse coûteuse. Tous les candidats reçoivent ensuite le score
final, servis ou non : P n'est jamais un filtre d'accès à S7 ni à S8.

Pour chaque indice coûteux i (B04 contenu, B05 visuel, traités indépendamment) et chaque candidat retenu :
  - S7 et S8 préliminaires (B04, B05 inconnus) : alerte S7 ou dossier S8 déjà acquis → population « justifiée » ;
  - besoin_i = la plus petite valeur de i qui ferait passer la DÉCISION (alerte S7 ou dossier S8), les autres preuves
    restant celles du candidat ; obtenue en appelant S7 et S8 eux-mêmes (recherche par dichotomie, décisions
    monotones). Rien si aucune valeur ne la change. Ce n'est pas une distance au seuil : c'est la condition réelle ;
  - « intermédiaire » : besoin_i existe ET est plus bas que ce que i obtiendrait SEUL (sans les preuves déjà
    présentes) : les preuves du candidat rendent l'analyse décisive ;
  - « faible » : le reste (i ne changerait la décision qu'à lui seul, ou pas du tout).

Service, par groupe horaire (comme V1) :
  - avec plafond (budget_par_heure, garde-fou technique) : intermédiaires par besoin croissant, puis enrichissement
    des justifiées (part_enrichissement), puis exploration des faibles (part_exploration, tirage par hachage) ; le
    quota libre d'une population passe aux suivantes ;
  - sans plafond (plafonds = false) : toutes les intermédiaires et les justifiées, plus une part des faibles
    (exploration_sans_plafond), dans la limite du plafond technique s'il est réglé (0 = aucun).
Hypothèses : identités B01/B05 supposées cohérentes (le cas favorable) ; valeurs d'indices traitées comme des
conditions de décision, jamais comme des probabilités.
"""
from __future__ import annotations

import math
from collections import defaultdict
from functools import lru_cache

from eidolon.contract import Candidate
from eidolon.priorisation import RAPIDES, Decision, _hachage, groupe

POPULATIONS = ("justifiée", "intermédiaire", "faible")
_ETAPES_DICHOTOMIE = 14


@lru_cache(maxsize=1)
def _configs():
    from eidolon.score import regles_corroboration as RC
    from eidolon.score import second_axe as S8
    return RC, RC.charger_config(), S8, S8.charger_config()


def _etat(v: float) -> tuple[str, float]:
    return ("calculé", float(v)) if v > 0 else ("absent", 0.0)


@lru_cache(maxsize=200_000)
def _decision(nom: float, b02: float, infra: float, contenu: float | None, visuel: float | None) -> tuple[bool, bool, float]:
    """(alerte S7, dossier S8, indice S7) avec ces valeurs ; None = indice coûteux non calculé."""
    RC, c7, S8, c8 = _configs()
    etats = {"nom": _etat(nom), "commune_presse": _etat(b02), "infra": _etat(infra),
             "contenu": ("non_calculé", None) if contenu is None else _etat(contenu),
             "visuel": ("non_calculé", None) if visuel is None else _etat(visuel)}
    r7, r8 = RC.calculer(etats, c7), S8.calculer(etats, c8)
    return r7["alerte"], r8["dossier"], r7["indice_usurpation"] or 0.0


def _decide(x: tuple, indice: str, v: float) -> bool:
    nom, b02, infra = x
    a7, d8, _ = _decision(nom, b02, infra, v if indice == "contenu" else None, v if indice == "visuel" else None)
    return a7 or d8


@lru_cache(maxsize=200_000)
def besoin(nom: float, b02: float, infra: float, indice: str) -> float | None:
    """Plus petite valeur de `indice` (au millième près) qui donne une alerte S7 ou un dossier S8."""
    x = (nom, b02, infra)
    if not _decide(x, indice, 1.0):
        return None
    bas, haut = 0.0, 1.0
    for _ in range(_ETAPES_DICHOTOMIE):
        m = (bas + haut) / 2
        bas, haut = (bas, m) if _decide(x, indice, m) else (m, haut)
    bas3 = math.floor(haut * 1000) / 1000           # au millième : la plus petite valeur qui décide vraiment
    return bas3 if _decide(x, indice, bas3) else math.ceil(haut * 1000) / 1000


def classer(x: dict[str, float], indice: str) -> tuple[str, float | None, float]:
    """(population, besoin, indice S7 préliminaire) d'un candidat pour un indice coûteux."""
    nom, b02, infra = (round(float(x.get(k, 0.0)), 4) for k in RAPIDES)
    a7, d8, s7 = _decision(nom, b02, infra, None, None)
    if a7 or d8:
        return "justifiée", None, s7
    b = besoin(nom, b02, infra, indice)
    seul = besoin(0.0, 0.0, 0.0, indice)
    if b is not None and (seul is None or b < seul - 1e-9):
        return "intermédiaire", b, s7
    return "faible", b, s7


def selectionner(indice: str, retenus: list[Candidate], valeurs: dict[str, dict[str, float]], cfg: dict) -> dict[str, Decision]:
    v2, graine = cfg["v2"], cfg["graine"]
    par_groupe: dict[tuple[str, int], list[Candidate]] = defaultdict(list)
    for c in retenus:
        par_groupe[groupe(c)].append(c)
    zero = dict.fromkeys(RAPIDES, 0.0)
    out: dict[str, Decision] = {}
    for (cle, heures), membres in sorted(par_groupe.items()):
        info = {c.id_candidat: classer(valeurs.get(c.id_candidat, zero), indice) for c in membres}
        h = {i: _hachage(i, graine) for i in info}
        pop = {p: [i for i in info if info[i][0] == p] for p in POPULATIONS}
        pop["intermédiaire"].sort(key=lambda i: (info[i][1], h[i]))        # le moins exigeant d'abord
        pop["justifiée"].sort(key=lambda i: (-info[i][2], h[i]))           # les alertes les plus fortes d'abord
        pop["faible"].sort(key=lambda i: h[i])                             # exploration reproductible
        if v2["plafonds"]:
            budget = cfg["budget_par_heure"][indice] * heures
            parts = {"justifiée": v2["part_enrichissement"], "faible": v2["part_exploration"]}
            quotas = {p: math.floor(parts[p] * budget + 0.5) for p in parts}
            quotas["intermédiaire"] = budget - sum(quotas.values())
            choisis, report = [], 0
            for p in ("intermédiaire", "justifiée", "faible"):
                q = quotas[p] + report
                pris = pop[p][:q]
                choisis += [(i, p) for i in pris]
                report = q - len(pris)
            deja = {i for i, _ in choisis}
            reste = [(i, p) for p in ("intermédiaire", "justifiée", "faible") for i in pop[p] if i not in deja]
            choisis += reste[:max(0, budget - len(choisis))]
        else:
            n_explo = math.ceil(v2["exploration_sans_plafond"] * len(pop["faible"]))
            choisis = ([(i, "intermédiaire") for i in pop["intermédiaire"]] + [(i, "justifiée") for i in pop["justifiée"]]
                       + [(i, "faible") for i in pop["faible"][:n_explo]])
            plafond = v2["plafond_technique_par_heure"][indice] * heures
            if plafond:
                choisis = choisis[:plafond]
            budget = len(choisis)
        servis = {i for i, _ in choisis}
        for r, (i, p) in enumerate(choisis, 1):
            out[i] = Decision(True, r, f"V2 {p}", cle, budget, p, info[i][1])
        reste = [i for p in ("intermédiaire", "justifiée", "faible") for i in pop[p] if i not in servis]
        for r, i in enumerate(reste, len(choisis) + 1):
            out[i] = Decision(False, r, None, cle, budget, info[i][0], info[i][1])
    return out
