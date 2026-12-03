"""P : priorisation des candidats avant les indices coûteux (B04 contenu, B05 visuel). Doc : docs/priorisation.md.

Distincte du score (B06) : P décide QUI reçoit un indice coûteux quand le budget ne permet pas de tout analyser ;
elle ne dit rien de la gravité d'un candidat. Désactivée par défaut (EIDOLON_PRIORISATION absent ou 0) : la chaîne
reproduit alors exactement la règle actuelle (pipeline.retenir : union des signalés → indices coûteux).

Une fois activée, pour chaque indice coûteux et séparément (B04 et B05 ont chacun leur budget) :
  1. les candidats retenus (signalés par au moins un indice rapide) sont regroupés par heure de première observation
     (une observation datée au jour, comme Afnic, forme un groupe d'une journée, qui compte pour 24 heures) ;
  2. dans chaque groupe, budget = budget_par_heure × heures ; les voies de la configuration se servent dans l'ordre,
     chacune parmi ses éligibles non encore choisis (dédoublonnage), et le quota inutilisé passe à la suivante,
     puis au classement de repli ;
  3. ex aequo et voie d'exploration : hachage blake2b(id_candidat, graine) ; la sélection est reproductible et ne
     dépend pas de l'ordre des candidats ;
  4. les candidats non choisis sont DIFFÉRÉS, pas écartés : leur Evidence est « non calculé » (raison « filtré » du
     contrat), jamais « absent », avec leur rang, leur groupe et la version de P dans details["priorisation"]. C'est
     la file d'attente : elle se reconstruit à partir des Evidence, et la priorité se recalcule dès qu'une nouvelle
     Evidence rapide arrive (fonction pure des Evidence disponibles).

Notes : une voie classe par la valeur de son indice principal p, avec une petite prime de corroboration
    note = 1 − (1 − p)(1 − 0,3·infra)(1 − 0,2·autre)         (autre = nom ou commune_presse, celui qui n'est pas p)
et la voie « B03 seul » par la valeur d'infra (0,3 ou 0,6 : surtout des ex aequo, départagés par le hachage).
"""
from __future__ import annotations

import hashlib
import math
import os
import tomllib
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from eidolon.contract import Candidate, Evidence, Statut

CONFIG = Path(__file__).with_name("priorisation.toml")
RAPIDES = ("nom", "commune_presse", "infra")
ELIGIBLES = ("nom", "commune_presse", "infra_seul", "signale")
NOTES = ("nom", "commune_presse", "infra", "exploration")


def charger_config(chemin: str | Path = CONFIG) -> dict:
    with open(chemin, "rb") as f:
        cfg = tomllib.load(f)
    for indice, voies in cfg["voies"].items():
        if indice not in cfg["budget_par_heure"] or indice not in cfg["repli"]:
            raise ValueError(f"voies.{indice} : budget_par_heure et repli obligatoires")
        if cfg["budget_par_heure"][indice] < 0:
            raise ValueError(f"budget_par_heure.{indice} : positif ou nul")
        if any(v["eligible"] not in ELIGIBLES or v["note"] not in NOTES or not 0 <= v["part"] <= 1 for v in voies):
            raise ValueError(f"voies.{indice} : eligible dans {ELIGIBLES}, note dans {NOTES}, part dans [0, 1]")
        if sum(v["part"] for v in voies) > 1 + 1e-9:
            raise ValueError(f"voies.{indice} : la somme des parts dépasse 1")
    v2 = cfg.get("v2")
    if v2 is not None and (not 0 <= v2["part_enrichissement"] + v2["part_exploration"] <= 1
                           or not 0 <= v2["exploration_sans_plafond"] <= 1
                           or any(n < 0 for n in v2["plafond_technique_par_heure"].values())):
        raise ValueError("v2 : parts dans [0, 1] (enrichissement + exploration ≤ 1), plafonds techniques ≥ 0")
    return cfg


def active(cfg: dict) -> bool:
    """EIDOLON_PRIORISATION=1|0 l'emporte sur `actif` du TOML."""
    env = os.environ.get("EIDOLON_PRIORISATION")
    if env is None or env == "":
        return bool(cfg.get("actif", False))
    if env not in ("0", "1"):
        raise ValueError(f"EIDOLON_PRIORISATION : « {env} » (0 ou 1)")
    return env == "1"


# ---------------------------------------------------------------- entrées
def valeurs_rapides(evidences: list[Evidence]) -> dict[str, dict[str, float]]:
    """Par candidat : la plus forte valeur « calculé » de chaque indice rapide (0 sinon ; plusieurs noms d'hôte)."""
    out: dict[str, dict[str, float]] = defaultdict(lambda: dict.fromkeys(RAPIDES, 0.0))
    for e in evidences:
        if e.indice in RAPIDES and e.statut == Statut.CALCULE and e.valeur is not None:
            x = out[e.id_candidat]
            x[e.indice] = max(x[e.indice], float(e.valeur))
    return out


def groupe(c: Candidate) -> tuple[str, int]:
    """(clé du groupe, nombre d'heures) : heure de la première observation, ou sa journée si elle est datée au jour."""
    o = min(c.observations, key=lambda o: o.observe_le)
    if o.precision_date == "jour":
        return o.observe_le[:10], 24
    return o.observe_le[:13], 1


def _hachage(id_candidat: str, graine: str) -> float:
    return int.from_bytes(hashlib.blake2b(f"{graine}|{id_candidat}".encode(), digest_size=8).digest(), "big") / 2**64


def _eligible(regle: str, x: dict[str, float]) -> bool:
    if regle == "signale":
        return any(v > 0 for v in x.values())
    if regle == "infra_seul":
        return x["infra"] > 0 and x["nom"] == 0 and x["commune_presse"] == 0
    return x[regle] > 0


def _note(regle: str, x: dict[str, float]) -> float:
    if regle == "infra":
        return x["infra"]
    autre = "commune_presse" if regle == "nom" else "nom"
    return 1 - (1 - x[regle]) * (1 - 0.3 * x["infra"]) * (1 - 0.2 * x[autre])


# ---------------------------------------------------------------- sélection
@dataclass(frozen=True)
class Decision:
    choisi: bool
    rang: int          # dans son groupe : 1 = premier servi ; les différés suivent, par note de repli
    voie: str | None   # voie qui l'a choisi (None si différé)
    groupe: str
    budget: int        # budget du groupe pour cet indice (V2 sans plafond : nombre de candidats servis)
    population: str | None = None   # V2 : « justifiée », « intermédiaire », « faible »
    besoin: float | None = None     # V2 : valeur minimale de l'indice coûteux qui changerait la décision


def methode(cfg: dict) -> str:
    """« v1 » (voies et quotas, défaut) ou « v2 » (populations et preuves décisives) ; EIDOLON_PRIORISATION_METHODE
    l'emporte sur `methode` du TOML."""
    m = os.environ.get("EIDOLON_PRIORISATION_METHODE") or cfg.get("methode", "v1")
    if m not in ("v1", "v2"):
        raise ValueError(f"méthode de priorisation « {m} » (v1 ou v2)")
    return m


def selectionner(indice: str, retenus: list[Candidate], valeurs: dict[str, dict[str, float]], cfg: dict) -> dict[str, Decision]:
    """Décision pour chaque candidat retenu, pour un indice coûteux (méthode choisie par methode(cfg))."""
    if methode(cfg) == "v2":
        from eidolon import priorisation_v2
        return priorisation_v2.selectionner(indice, retenus, valeurs, cfg)
    return selectionner_v1(indice, retenus, valeurs, cfg)


def selectionner_v1(indice: str, retenus: list[Candidate], valeurs: dict[str, dict[str, float]], cfg: dict) -> dict[str, Decision]:
    """V1 : voies et quotas. Pure : mêmes entrées → même sortie."""
    graine, voies = cfg["graine"], cfg["voies"][indice]
    par_groupe: dict[tuple[str, int], list[Candidate]] = defaultdict(list)
    for c in retenus:
        par_groupe[groupe(c)].append(c)
    zero = dict.fromkeys(RAPIDES, 0.0)
    out: dict[str, Decision] = {}
    for (cle, heures), membres in sorted(par_groupe.items()):
        budget = cfg["budget_par_heure"][indice] * heures
        x = {c.id_candidat: valeurs.get(c.id_candidat, zero) for c in membres}
        h = {i: _hachage(i, graine) for i in x}
        choisis: list[tuple[str, str]] = []
        pris: set[str] = set()
        report = 0
        etapes = [*voies, {"nom": "repli", "eligible": "signale", "note": cfg["repli"][indice], "part": None}]
        for v in etapes:
            q = budget - len(choisis) if v["part"] is None else math.floor(v["part"] * budget + 0.5) + report
            q = max(0, min(q, budget - len(choisis)))
            el = [i for i in x if i not in pris and _eligible(v["eligible"], x[i])]
            if v["note"] == "exploration":
                el.sort(key=lambda i: h[i])
            else:
                el.sort(key=lambda i: (-_note(v["note"], x[i]), h[i]))
            for i in el[:q]:
                choisis.append((i, v["nom"]))
                pris.add(i)
            report = q - min(q, len(el)) if v["part"] is not None else 0
        for r, (i, voie) in enumerate(choisis, 1):
            out[i] = Decision(True, r, voie, cle, budget)
        reste = sorted((i for i in x if i not in pris), key=lambda i: (-_note(cfg["repli"][indice], x[i]), h[i]))
        for r, i in enumerate(reste, len(choisis) + 1):
            out[i] = Decision(False, r, None, cle, budget)
    return out


def details(d: Decision, cfg: dict, indice: str) -> dict:
    out = {"version": cfg["version"], "differe": not d.choisi, "rang": d.rang, "groupe": d.groupe,
           "budget_groupe": d.budget, "budget_par_heure": cfg["budget_par_heure"][indice]}
    if d.population is not None:  # V2 seulement : V1 garde exactement ses details
        out.update(methode="v2", population=d.population, besoin=d.besoin)
    return {"priorisation": out}


def explication_differe(d: Decision, cfg: dict, indice: str) -> str:
    if d.population is not None:  # V2
        pourquoi = {"justifiée": "alerte déjà justifiée sans cet indice",
                    "intermédiaire": f"il faudrait {indice} ≥ {d.besoin:.2f} pour changer la décision"
                    if d.besoin is not None else "intermédiaire",
                    "faible": "cet indice ne changerait la décision qu'avec une valeur très forte, ou pas du tout"}[d.population]
        return (f"Différé par la priorisation V2 ({cfg['version']}) : suspicion {d.population} ({pourquoi}) ; rang "
                f"{d.rang} dans le groupe {d.groupe}. En file d'attente : rien n'a été cherché ; le score final "
                f"est calculé sans cet indice.")
    return (f"Différé par la priorisation ({cfg['version']}) : rang {d.rang} dans le groupe {d.groupe}, au-delà du "
            f"budget expérimental de {d.budget} pour l'indice {indice}. En file d'attente : rien n'a été cherché.")


def file_attente(evidences: list[Evidence]) -> list[dict]:
    """La file d'attente, reconstruite à partir des Evidence d'un passage (ou relues dans data/out/evidence/) :
    un élément par (candidat, indice coûteux) différé, trié par indice, groupe et rang. Rien n'est perdu : un
    différé a sa ligne ici tant qu'aucun passage ne l'a servi."""
    vus = {}
    for e in evidences:
        p = (e.details or {}).get("priorisation")
        if p and p.get("differe") and e.statut == Statut.NON_CALCULE:
            vus[(e.id_candidat, e.indice)] = {"id_candidat": e.id_candidat, "indice": e.indice, "rang": p["rang"],
                                             "groupe": p["groupe"], "budget_groupe": p["budget_groupe"],
                                             "version": p["version"]}
    return sorted(vus.values(), key=lambda x: (x["indice"], x["groupe"], x["rang"]))
