"""B06, règles par corroboration (score-c1.0.0) : preuve principale plafonnée + bonus de corroboration. Evidence → Alert.

Seule méthode de score de la chaîne (pipeline.py). Doc : docs/score.md. Configuration : regles_corroboration.toml.
Méthode S7 de l'audit EID-SCORING-AUDIT-01, qui a remplacé V0.

Pourquoi : V0 calcule une MOYENNE renormalisée sur les indices disponibles. Un indice d'appoint qui trouve quelque
chose y fait donc baisser un nom fort (nom 0,90 + infra 0,6 → 75, plus d'alerte), et un nom parfait seul vaut autant
qu'un dossier où tous les indices sont parfaits (100).

Trois choses distinctes, pour chaque candidat :

1. l'indice d'usurpation (0-100) résume les preuves OBSERVÉES, sans renormalisation :
       M = le plus fort des indices principaux (nom B01, visuel B05) ; m = l'autre
       C = 1 − (1 − 0,5·infra)(1 − 0,8·contenu)(1 − 0,8·m)
       indice_usurpation = 100 × [ 0,7 · M + 0,3 · C ]
   Une preuve positive le fait toujours monter ; une preuve principale seule plafonne à 70 ; le maximum atteignable
   est 99,16 (B03 ne dépasse pas 0,6). « absent », « non calculé » et « erreur » n'y apportent rien ;
2. la cohérence des identités : nom et visuel ne se corroborent que s'ils visent la même identité (Evidence.cible,
   ramenée au domaine ; un logo partagé par un groupe vaut pour chacun de ses membres). L'indice est le maximum de la
   formule sur les identités possibles ; une divergence (nom → Le Monde, visuel → France 24) n'est pas comptée comme
   corroboration, mais elle est écrite dans l'explication. Plusieurs noms d'hôte d'un même candidat : un indice compte
   une fois par identité (sa plus forte valeur), jamais deux ;
3. la couverture (analyses réalisées, indices inconnus, borne haute si les inconnus trouvaient leur maximum), écrite
   dans l'explication : le contrat T01 n'a pas de champ pour elle ;
4. la décision d'investigation (Alert.alerte), qui n'est ni « indice ≥ 90 », ni une usurpation démontrée :
       alerte = un indice principal > 0  ET  ( indice ≥ seuil_investigation                 → « dossier corroboré »
                                              OU un principal ≥ son seuil_preuve_unique   → « preuve unique forte » )
   B02 (commune_presse), infra et contenu ne déclenchent jamais seuls une alerte. B02 n'entre pas dans l'indice :
   un nom à caractère médiatique n'est pas une preuve d'usurpation. Corroboré par B03 ou B04 sans indice principal,
   il donne une « piste média inventé » dans l'explication, jamais une alerte.

Contributions : valeurs de Shapley exactes sur l'identité retenue (indices à 0 hors jeu), arrondies au plus fort
reste : leur somme est exactement l'indice affiché, et elle ne dépend pas de l'ordre des indices. Rien ici n'est une
probabilité calibrée.

    from eidolon.score.regles_corroboration import scorer
    alertes = scorer(evidences, candidats)
"""
from __future__ import annotations

import itertools
import math
import tomllib
from collections import defaultdict
from pathlib import Path
from typing import Iterable, NamedTuple

from eidolon.contract import Alert, Candidate, Evidence, Provenance, Statut, jour_alerte

CONFIG = Path(__file__).with_name("regles_corroboration.toml")
VOIES_ALERTE = ("dossier corroboré", "preuve unique forte")
_PREFIXES_DOMAINE = ("dom", "inst", "media")   # B01 (CPPAP, A05, A06), B04 : cible = <préfixe>:<domaine>
_RANG = {Statut.CALCULE.value: 0, Statut.ABSENT.value: 1, Statut.ERREUR.value: 2, Statut.NON_CALCULE.value: 3}


class Observation(NamedTuple):
    """Une Evidence « calculé » d'un indice noté, réduite à ce que la cohérence des identités lit."""
    indice: str
    valeur: float
    cible: str | None = None
    nom_hote: str | None = None


def charger_config(chemin: str | Path = CONFIG) -> dict:
    """Lit et vérifie la configuration ; erreur explicite si elle est incohérente."""
    with open(chemin, "rb") as f:
        cfg = tomllib.load(f)
    pr, co, vm, de = cfg["principaux"], cfg["corroboration"], cfg["valeur_max"], cfg["decision"]
    if not 1 <= len(pr) <= 2:
        raise ValueError("principaux : un ou deux indices")
    if not 0 < cfg["plafond_principal"] < 1:
        raise ValueError("plafond_principal : strictement entre 0 et 1")
    if any(not 0 <= b <= 1 for b in co.values()):
        raise ValueError("corroboration : coefficients β entre 0 et 1")
    if set(co) & set(pr):
        raise ValueError(f"corroboration : {sorted(set(co) & set(pr))} est un indice principal (utiliser second_principal)")
    if "second_principal" in co and len(pr) < 2:
        raise ValueError("corroboration.second_principal : il faut deux indices principaux")
    notes = indices_notes(cfg)
    if set(vm) != set(notes) or any(not 0 < v <= 1 for v in vm.values()):
        raise ValueError(f"valeur_max : une valeur dans ]0, 1] pour chacun de {sorted(notes)}")
    pu = de["seuil_preuve_unique"]
    if not 0 <= de["seuil_investigation"] <= 100:
        raise ValueError("decision.seuil_investigation : dans [0, 100]")
    if not isinstance(pu, dict) or set(pu) != set(pr) or any(not 0 < v <= 1 for v in pu.values()):
        raise ValueError(f"decision.seuil_preuve_unique : un seuil dans ]0, 1] pour chacun de {pr}")
    ide = cfg.get("identite", {"lies": [], "cible_inconnue": "distincte"})
    if not set(ide["lies"]) <= set(notes) or ide["cible_inconnue"] not in ("distincte", "compatible"):
        raise ValueError("identite : « lies » parmi les indices notés, cible_inconnue « distincte » ou « compatible »")
    cfg["identite"] = ide
    pm = cfg.get("piste_media_invente", {})
    if pm and (pm["indice"] in notes or not 0 <= pm["seuil"] <= 1):
        raise ValueError("piste_media_invente : un indice NON noté et un seuil dans [0, 1]")
    return cfg


def indices_notes(cfg: dict) -> list[str]:
    return list(cfg["principaux"]) + [k for k in cfg["corroboration"] if k != "second_principal"]


_DEFAUT: dict | None = None


def _cfg(cfg: dict | None) -> dict:
    global _DEFAUT
    if cfg is not None:
        return cfg
    if _DEFAUT is None:
        _DEFAUT = charger_config()
    return _DEFAUT


def maximum_atteignable(cfg: dict | None = None) -> float:
    """Indice (0-100) quand chaque indice noté vaut sa valeur maximale atteignable : 99,16 avec B03 ≤ 0,6."""
    cfg = _cfg(cfg)
    return 100 * _fusion(dict(cfg["valeur_max"]), cfg)


# ---------------------------------------------------------------- fusion des preuves
def _fusion(x: dict[str, float], cfg: dict) -> float:
    """Indice entre 0 et 1, croissant en chaque valeur. x : valeur observée par indice noté (0 si rien)."""
    pr = sorted((x.get(k, 0.0) for k in cfg["principaux"]), reverse=True)
    second = pr[1] if len(pr) > 1 else 0.0
    prod = 1.0
    for k, beta in cfg["corroboration"].items():
        prod *= 1 - beta * (second if k == "second_principal" else x.get(k, 0.0))
    c = cfg["plafond_principal"]
    return c * pr[0] + (1 - c) * (1 - prod)


def _shapley(x: dict[str, float], cfg: dict) -> dict[str, float]:
    """Valeur de Shapley exacte de chaque indice > 0 (au plus 4 joueurs : 16 sous-ensembles). Σ = fusion(x)."""
    joueurs = [k for k, v in x.items() if v > 0]
    zero = dict.fromkeys(x, 0.0)
    cache: dict[frozenset, float] = {}

    def v(t: frozenset) -> float:
        if t not in cache:
            cache[t] = _fusion({**zero, **{k: x[k] for k in t}}, cfg)
        return cache[t]

    n = len(joueurs)
    out = {}
    for i in joueurs:
        autres = [j for j in joueurs if j != i]
        out[i] = sum(math.factorial(r) * math.factorial(n - r - 1) / math.factorial(n)
                     * (v(frozenset(t) | {i}) - v(frozenset(t)))
                     for r in range(n) for t in itertools.combinations(autres, r))
    return out


def _arrondir(contrib: dict[str, float], total: float) -> dict[str, float]:
    """Points sur 100, à 0,1 près, au plus fort reste : la somme affichée est exactement `total`."""
    if not contrib:
        return {}
    cible = round(total * 10)
    bas = {k: math.floor(v * 10 + 1e-9) for k, v in contrib.items()}
    for k in sorted(contrib, key=lambda k: -(contrib[k] * 10 - bas[k]))[:max(0, cible - sum(bas.values()))]:
        bas[k] += 1
    return {k: b / 10 for k, b in bas.items()}


# ---------------------------------------------------------------- cohérence des identités
def cle_identite(cible: str | None) -> str | None:
    """dom:www.LeMonde.fr, inst:lemonde.fr, media:lemonde.fr → lemonde.fr ; autre préfixe (titre:…) : tel quel."""
    if not cible:
        return None
    prefixe, _, reste = cible.partition(":")
    if prefixe in _PREFIXES_DOMAINE and reste:
        return reste.strip().lower().removeprefix("www.")
    return cible.strip().lower()


def _identites(o: Observation, groupes: dict[str, Iterable[str]], inconnue: str) -> frozenset[str] | None:
    """Identités que vise une observation ; None = joker (cible inconnue, politique « compatible »).
    Un logo partagé (cible présente dans `groupes`) vise chacun des membres du groupe."""
    if not o.cible:
        return None if inconnue == "compatible" else frozenset({f"?{o.indice}:{o.nom_hote}"})
    membres = groupes.get(o.cible)
    if membres:
        return frozenset(filter(None, (cle_identite(m) for m in membres)))
    return frozenset({cle_identite(o.cible)})


def _par_identite(x: dict[str, float], obs: list[Observation], cfg: dict, groupes) -> tuple[str | None, dict, list]:
    """Hypothèse d'identité qui donne l'indice le plus fort. Renvoie (identité, valeurs retenues, divergences).
    Les indices non « liés » comptent pour toutes les identités (B03 : infrastructure ; pas de cible)."""
    ide = cfg["identite"]
    lies = [k for k in ide["lies"] if x.get(k, 0) > 0]
    obs = [o for o in obs if o.indice in lies and o.valeur > 0]
    if not obs:
        return None, x, []
    vise = [(o, _identites(o, groupes, ide["cible_inconnue"])) for o in obs]
    hypotheses = sorted({h for _, ids in vise if ids for h in ids}) or [None]
    meilleure = None
    for h in hypotheses:
        xh = {**x, **dict.fromkeys(lies, 0.0)}
        for o, ids in vise:
            if ids is None or h in ids:
                xh[o.indice] = max(xh[o.indice], o.valeur)
        cle = (_fusion(xh, cfg), max(xh[k] for k in cfg["principaux"]))
        if meilleure is None or cle > meilleure[0]:
            meilleure = (cle, h, xh)
    _, h, xh = meilleure
    divergences = sorted({(o.indice, o.cible or "cible inconnue", o.valeur) for o, ids in vise
                          if not (ids is None or h in ids) and (o.cible or xh[o.indice] == 0)}, key=lambda t: (-t[2], t[0], t[1]))
    return h, xh, divergences


# ---------------------------------------------------------------- cœur du calcul
def calculer(etats: dict[str, tuple[str, float | None]], cfg: dict | None = None,
             observations: list[Observation] | None = None, groupes: dict[str, Iterable[str]] | None = None) -> dict:
    """Cœur du score, sans le contrat. `etats` : par indice, (statut, valeur) retenus (règle de V0 : calculé le plus
    fort, puis absent, erreur, non calculé) ; un indice sans Evidence est omis. `observations` : les Evidence
    « calculé » avec leur cible, pour la cohérence des identités (None : pas d'information de cible, un seul dossier).

    Renvoie indice_usurpation (None si aucun indice noté n'a tourné), contributions (points, somme = indice),
    alerte, voie (« dossier corroboré », « preuve unique forte », « piste média inventé » ou None), motif,
    identite, divergences, et la couverture : evalues, non_calcules, erreurs, sans_evidence, borne_haute."""
    cfg = _cfg(cfg)
    notes = indices_notes(cfg)
    x, evalues, non_calc, erreurs, sans = {}, [], [], [], []
    for k in notes:
        statut, valeur = etats.get(k, (None, None))
        if statut == Statut.CALCULE.value:
            if valeur is None or not 0 <= valeur <= 1:
                raise ValueError(f"valeur de {k} hors de [0, 1] : {valeur}")
            x[k] = float(valeur)
        else:
            x[k] = 0.0
        if statut in (Statut.CALCULE.value, Statut.ABSENT.value):
            evalues.append(k)
        elif statut == Statut.ERREUR.value:
            erreurs.append(k)
        elif statut == Statut.NON_CALCULE.value:
            non_calc.append(k)
        else:
            sans.append(k)
    identite, xr, divergences = _par_identite(x, list(observations or []), cfg, groupes or {})
    haut = {**xr, **{k: cfg["valeur_max"][k] for k in non_calc + erreurs + sans}}
    res = {"evalues": evalues, "non_calcules": non_calc, "erreurs": erreurs, "sans_evidence": sans,
           "borne_haute": round(100 * _fusion(haut, cfg), 1), "seuil": cfg["decision"]["seuil_investigation"],
           "identite": identite, "divergences": divergences, "valeurs_retenues": xr}
    if not evalues:
        return {**res, "indice_usurpation": None, "contributions": {}, "alerte": False, "voie": None, "motif": None}

    indice = round(100 * _fusion(xr, cfg), 1)
    contributions = _arrondir({k: 100 * v for k, v in _shapley(xr, cfg).items()}, indice)
    de = cfg["decision"]
    fortes = [k for k in cfg["principaux"] if x[k] > 0 and x[k] >= de["seuil_preuve_unique"][k]]
    voie, motif = None, None
    if max(xr[k] for k in cfg["principaux"]) > 0 and indice >= de["seuil_investigation"]:
        voie = "dossier corroboré"
        motif = f"indice {indice:.0f} ≥ {de['seuil_investigation']}"
    elif fortes:
        voie = "preuve unique forte"
        motif = " ; ".join(f"{k} {x[k]:.2f} ≥ {de['seuil_preuve_unique'][k]:.2f}" for k in fortes)
    else:
        pm = cfg.get("piste_media_invente")
        st, v = etats.get(pm["indice"], (None, None)) if pm else (None, None)
        principal = max(x[k] for k in cfg["principaux"])
        corrobore = any(x[k] > 0 for k in notes if k not in cfg["principaux"])
        if pm and principal == 0 and st == Statut.CALCULE.value and (v or 0) >= pm["seuil"] and corrobore:
            voie = "piste média inventé"
            motif = f"{pm['indice']} {v:.2f} ≥ {pm['seuil']:.2f}, corroboré, sans indice principal"
    return {**res, "indice_usurpation": indice, "contributions": contributions,
            "alerte": voie in VOIES_ALERTE, "voie": voie, "motif": motif}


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


def _etat(e: Evidence) -> tuple[str, float | None]:
    return (str(e.statut), None if e.valeur is None else float(e.valeur))


def _observations(evs: list[Evidence], cfg: dict) -> list[Observation]:
    notes = set(indices_notes(cfg))
    return [Observation(e.indice, float(e.valeur), e.cible, e.nom_hote) for e in evs
            if e.indice in notes and e.statut == Statut.CALCULE and e.valeur is not None]


def _liste(mots: list[str]) -> str:
    return mots[0] if len(mots) == 1 else ", ".join(mots[:-1]) + " et " + mots[-1]


def _explication(res: dict, choix: dict[str, Evidence], cfg: dict) -> str:
    """Motif de déclenchement, preuve observée, analyses réalisées, détail par indice. Jamais un verdict."""
    de = cfg["decision"]
    i = res["indice_usurpation"]
    if i is None:
        tete = "pas d'indice d'usurpation : aucun indice noté n'a été calculé"
    elif res["voie"] == "dossier corroboré":
        tete = f"alerte d'investigation (dossier corroboré : {res['motif']}) ; preuve observée {i:.0f}/100"
    elif res["voie"] == "preuve unique forte":
        tete = (f"alerte d'investigation (preuve principale très forte : {res['motif']} ; dossier non corroboré, "
                f"seuil {de['seuil_investigation']}) ; preuve observée {i:.0f}/100")
    else:
        tete = f"sous le seuil d'investigation ({de['seuil_investigation']}) ; preuve observée {i:.0f}/100"
    notes = indices_notes(cfg)
    inconnus = res["non_calcules"] + res["erreurs"] + res["sans_evidence"]
    couverture = f"analyses réalisées : {len(res['evalues'])}/{len(notes)}"
    groupes = [(res["non_calcules"], "non calculé"), (res["erreurs"], "en erreur"), (res["sans_evidence"], "sans Evidence")]
    detail = [f"{_liste(ks)} {lib}{'s' if len(ks) > 1 and lib == 'non calculé' else ''}" for ks, lib in groupes if ks]
    if detail:
        couverture += " (" + " ; ".join(detail) + ")"
    if inconnus and i is not None:
        couverture += f" ; au plus {res['borne_haute']:.0f}/100 si les indices inconnus trouvaient leur maximum"
    parts = [couverture]
    for k in notes:
        if k not in choix:
            continue
        e = choix[k]
        if e.statut == Statut.CALCULE:
            v = res["valeurs_retenues"].get(k, 0.0)
            pts = res["contributions"].get(k, 0.0)
            vise = f" → {e.cible}" if e.cible and k in cfg["identite"]["lies"] else ""
            parts.append(f"{k} {v:.2f}{vise} : {pts:.0f} pts ({(e.explication or '').rstrip('. ')})")
        elif e.statut == Statut.ABSENT:
            parts.append(f"{k} absent (a tourné, rien trouvé)")
        elif e.statut == Statut.NON_CALCULE:
            parts.append(f"{k} non calculé ({e.raison})")
        else:
            parts.append(f"{k} en erreur")
    if res["divergences"]:
        retenue = res["identite"] if res["identite"] and not res["identite"].startswith("?") else "non précisée"
        parts.append("identités divergentes, non comptées comme corroboration (identité retenue : " + retenue + ") : "
                     + ", ".join(f"{k} {v:.2f} → {c}" for k, c, v in res["divergences"]))
    if res["voie"] == "piste média inventé":
        parts.append(f"piste « média inventé » à examiner ({res['motif']}) : pas une alerte d'usurpation")
    return tete + ". " + " ; ".join(parts) + "."


def _provenance(candidat: Candidate, evidences: list[Evidence], cfg: dict) -> Provenance:
    """Même règle que V0 (réel seulement si tout est réel), mais le libellé nomme la bonne méthode."""
    if candidat.provenance.nature == "réel" and all(e.provenance.nature == "réel" for e in evidences):
        return Provenance("réel")
    return Provenance("fictif", f"Calculé par le score par corroboration ({cfg['version']}) sur un Candidate ou des "
                                f"Evidence fictifs.")


def scorer(evidences: list[Evidence], candidats: list[Candidate], cfg: dict | None = None,
           groupes: dict[str, Iterable[str]] | None = None) -> list[Alert]:
    """Une Alert par Candidate, dans l'ordre de `candidats`.
    `groupes` (facultatif) : cible d'un logo partagé → cibles de ses membres (A09, attribution_level=group)."""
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
        res = calculer({k: _etat(e) for k, e in choix.items()}, cfg, _observations(evs, cfg), groupes)
        domaine = c.id_candidat.removeprefix("cand:")
        alertes.append(Alert(
            id_alerte=f"alert:{domaine}:{cfg['version']}",
            id_candidat=c.id_candidat,
            jour_alerte=jour_alerte(c),
            alerte=res["alerte"],
            ids_evidence=[e.id_evidence for e in evs],
            provenance=_provenance(c, evs, cfg),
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
