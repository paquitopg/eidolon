"""B06 : règles pondérées lisibles, contribution de chaque indice. Evidence → Alert.

Périmètre : MVP (P0). Seuil et liste des indices : regles_v0.toml. Documentation : docs/score.md.

Ce que lit le score, pour chaque indice d'un candidat (contrat T01) :
- statut « calculé »               → disponible : sa valeur (0 à 1) compte ;
- statut « absent »                → disponible : compte pour 0 ;
- statut « non_calculé » ou « erreur » → pas disponible : ne compte pas,
  l'indice est cité dans l'explication. Jamais lu comme un zéro.

Les indices disponibles pèsent tous autant (1/n) :

    indice_usurpation = 100 × moyenne des valeurs des n indices disponibles
    alerte            = indice_usurpation ≥ seuil_alerte

Les contributions (en points sur 100) s'additionnent pour donner l'indice d'usurpation.
Aucun champ ne porte de verdict : l'alerte signale un seuil franchi, l'analyste décide.

    from eidolon.score.regles_v0 import scorer
    alertes = scorer(evidences, candidats)
"""
from __future__ import annotations

import tomllib
from collections import defaultdict
from pathlib import Path

from eidolon.contract import Alert, Candidate, Evidence, Provenance, Statut, jour_alerte

CONFIG = Path(__file__).with_name("regles_v0.toml")
_RANG = {Statut.CALCULE.value: 0, Statut.ABSENT.value: 1, Statut.ERREUR.value: 2, Statut.NON_CALCULE.value: 3}


def charger_config(chemin: str | Path = CONFIG) -> dict:
    """Lit et vérifie la configuration ; erreur explicite si elle est incohérente."""
    with open(chemin, "rb") as f:
        cfg = tomllib.load(f)
    if not 0 <= cfg["seuil_alerte"] <= 100:
        raise ValueError("seuil_alerte doit être dans [0, 100]")
    ind = cfg["indices"]
    if not ind or len(set(ind)) != len(ind) or not all(isinstance(k, str) and k for k in ind):
        raise ValueError(f"indices : liste non vide de noms distincts attendue, pas {ind!r}")
    return cfg


_DEFAUT: dict | None = None


def _cfg(cfg: dict | None) -> dict:
    global _DEFAUT
    if cfg is not None:
        return cfg
    if _DEFAUT is None:
        _DEFAUT = charger_config()
    return _DEFAUT


# ---------------------------------------------------------------- cœur du calcul
def calculer(valeurs: dict[str, float | None], cfg: dict | None = None) -> dict:
    """Cœur du score, sans le contrat.

    `valeurs` : par indice, un nombre de 0 à 1 (calculé, ou 0 pour absent), ou None pour un indice
    qui ne compte pas (non calculé, erreur). Un indice hors de la liste `indices` est ignoré.
    Chaque indice disponible pèse 1/n. Renvoie indice_usurpation (None si aucun indice
    n'est disponible), contributions, alerte."""
    cfg = _cfg(cfg)
    for k, v in valeurs.items():
        if v is not None and not 0 <= v <= 1:
            raise ValueError(f"valeur de {k} hors de [0, 1] : {v}")
    comptes = {k: valeurs[k] for k in cfg["indices"] if valeurs.get(k) is not None}
    n = len(comptes)
    if not n:
        return {"indice_usurpation": None, "contributions": {}, "alerte": False, "comptes": [],
                "seuil": cfg["seuil_alerte"]}
    contributions = {k: round(100 * v / n, 1) for k, v in comptes.items()}
    indice = round(100 * sum(comptes.values()) / n, 1)
    return {"indice_usurpation": indice, "contributions": contributions,
            "alerte": indice >= cfg["seuil_alerte"], "comptes": sorted(comptes), "seuil": cfg["seuil_alerte"]}


# ---------------------------------------------------------------- branchement sur le contrat
def _par_indice(evidences: list[Evidence]) -> dict[str, Evidence]:
    """Une Evidence par indice : celle qui en dit le plus (plusieurs noms d'hôte, ou plusieurs versions).
    Ordre : calculé (la plus forte valeur), puis absent, erreur, non calculé."""
    choix: dict[str, Evidence] = {}
    for e in evidences:
        cle = (_RANG[e.statut], -(e.valeur or 0))
        if e.indice not in choix or cle < (_RANG[choix[e.indice].statut], -(choix[e.indice].valeur or 0)):
            choix[e.indice] = e
    return choix


def _valeur(e: Evidence) -> float | None:
    if e.statut == Statut.CALCULE:
        return float(e.valeur)
    if e.statut == Statut.ABSENT:
        return 0.0
    return None  # non calculé, erreur : ne compte pas


def _explication(res: dict, choix: dict[str, Evidence], cfg: dict) -> str:
    seuil = cfg["seuil_alerte"]
    if res["indice_usurpation"] is None:
        tete = "pas d'indice d'usurpation : aucun indice disponible"
    else:
        etat = "alerte" if res["alerte"] else "sous le seuil"
        tete = f"{etat} : indice d'usurpation {res['indice_usurpation']:.0f}/100 (seuil {seuil})"
    parts = []
    n = len(res["comptes"])
    for k in cfg["indices"]:
        if k not in choix:
            continue
        e = choix[k]
        if e.statut == Statut.CALCULE:
            parts.append(f"{k} {e.valeur:.2f} × 1/{n} → {res['contributions'][k]:.0f} pts : {e.explication.rstrip('. ')}")
        elif e.statut == Statut.ABSENT:
            parts.append(f"{k} absent × 1/{n} → 0 pt")
        elif e.statut == Statut.NON_CALCULE:
            parts.append(f"{k} non calculé ({e.raison}), hors du total")
        else:
            parts.append(f"{k} en erreur, hors du total")
    manquants = [k for k in cfg["indices"] if k not in choix]
    if manquants:
        parts.append(f"sans Evidence : {', '.join(manquants)}")
    return tete + (". " + " ; ".join(parts) if parts else "") + "."


def _provenance(candidat: Candidate, evidences: list[Evidence]) -> Provenance:
    if candidat.provenance.nature == "réel" and all(e.provenance.nature == "réel" for e in evidences):
        return Provenance("réel")
    return Provenance("fictif", "Calculé par le score V0 sur un Candidate ou des Evidence fictifs.")


def scorer(evidences: list[Evidence], candidats: list[Candidate], cfg: dict | None = None) -> list[Alert]:
    """Une Alert par Candidate, dans l'ordre de `candidats`.

    `candidats` donne le jour d'alerte (plus ancienne observation) et la provenance : l'Evidence ne les porte pas.
    Un candidat sans Evidence reçoit une Alert sans indice d'usurpation."""
    cfg = _cfg(cfg)
    par_candidat: dict[str, list[Evidence]] = defaultdict(list)
    for e in evidences:
        par_candidat[e.id_candidat].append(e)
    inconnus = set(par_candidat) - {c.id_candidat for c in candidats}
    if inconnus:
        raise ValueError(f"Evidence sans Candidate : {sorted(inconnus)}")

    alertes = []
    for c in candidats:
        evs = par_candidat.get(c.id_candidat, [])
        choix = _par_indice(evs)
        res = calculer({k: _valeur(e) for k, e in choix.items()}, cfg)
        domaine = c.id_candidat.removeprefix("cand:")
        alertes.append(Alert(
            id_alerte=f"alert:{domaine}:{cfg['version']}",
            id_candidat=c.id_candidat,
            jour_alerte=jour_alerte(c),
            alerte=res["alerte"],
            ids_evidence=[e.id_evidence for e in evs],
            provenance=_provenance(c, evs),
            indice_usurpation=res["indice_usurpation"],
            contributions=res["contributions"],
            explication=_explication(res, choix, cfg),
            versions={"score": cfg["version"], "indices": {e.indice: e.version_indice for e in evs}},
        ))
    return alertes


if __name__ == "__main__":
    # Démonstration sur les fixtures du contrat (fictives pour la plupart).
    from eidolon.config import RACINE
    from eidolon.contract import lire_jsonl

    fix = RACINE / "tests" / "fixtures" / "contract"
    alertes = scorer(lire_jsonl(fix / "evidence.jsonl", Evidence), lire_jsonl(fix / "candidats.jsonl", Candidate))
    for a in alertes:
        print(f"{a.id_candidat:<40} {a.explication}")
