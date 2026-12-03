"""S8 : second axe d'investigation — médias potentiellement inventés (s8-0.1.0, EXPÉRIMENTAL). Doc : docs/second_axe.md.

Distinct de l'indice d'usurpation (B06, regles_v0 ou regles_corroboration) : celui-ci mesure l'imitation d'une
identité existante (nom, visuel). Un média inventé peut n'imiter personne ; S8 regarde d'autres familles :
  B02 commune_presse (caractère médiatique du nom), B03 infra, B04 contenu (reprise d'articles), D02 propagation
  (pas encore construit). Jamais B01 ni B05 : une même observation n'est pas comptée deux fois.

    note = 100 × [ 1 − (1 − 0,5·B02)(1 − 0,5·B03)(1 − 0,8·B04)(1 − 0,8·D02) ]
    dossier à approfondir = au moins 2 familles > 0  ET  note ≥ 56,25 (note du cas « B02 0,75 + B03 0,6 »)

Une famille « non calculé » ou « erreur » n'apporte rien à la note (ce n'est pas une preuve négative) : elle est
comptée comme inconnue, et la borne haute dit ce que vaudrait la note si elle trouvait son maximum. Une famille sans
aucune Evidence (D02, pas encore dans la chaîne) est « hors chaîne » : ni dans la note, ni dans la borne haute.
Ce n'est ni une probabilité de malveillance, ni un verdict.

Sortie compatible avec le contrat T01, SANS le modifier : annoter() ajoute une phrase à Alert.explication et
versions["second_axe"] ; indice_usurpation, alerte et contributions restent ceux du score.
"""
from __future__ import annotations

import itertools
import math
import os
import tomllib
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from eidolon.contract import Alert, Evidence, Statut
from eidolon.score.regles_v0 import _par_indice

CONFIG = Path(__file__).with_name("second_axe.toml")


def charger_config(chemin: str | Path = CONFIG) -> dict:
    with open(chemin, "rb") as f:
        cfg = tomllib.load(f)
    fam = list(cfg["familles"])
    if set(cfg["beta"]) != set(fam) or set(cfg["valeur_max"]) != set(fam):
        raise ValueError("beta et valeur_max : une valeur par famille")
    if any(not 0 <= b <= 1 for b in cfg["beta"].values()) or any(not 0 < v <= 1 for v in cfg["valeur_max"].values()):
        raise ValueError("beta dans [0, 1], valeur_max dans ]0, 1]")
    if "nom" in cfg["familles"].values() or "visuel" in cfg["familles"].values():
        raise ValueError("familles : nom (B01) et visuel (B05) appartiennent à l'indice d'usurpation")
    if cfg["decision"]["familles_min"] < 2:
        raise ValueError("decision.familles_min : au moins 2 (une famille seule ne fait jamais un dossier)")
    return cfg


def active(cfg: dict) -> bool:
    env = os.environ.get("EIDOLON_S8")
    if env is None or env == "":
        return bool(cfg.get("actif", False))
    if env not in ("0", "1"):
        raise ValueError(f"EIDOLON_S8 : « {env} » (0 ou 1)")
    return env == "1"


def _note(x: dict[str, float], cfg: dict) -> float:
    p = 1.0
    for f, b in cfg["beta"].items():
        p *= 1 - b * x.get(f, 0.0)
    return 100 * (1 - p)


def _shapley(x: dict[str, float], cfg: dict) -> dict[str, float]:
    joueurs = [f for f, v in x.items() if v > 0]
    n = len(joueurs)
    out = {}
    for i in joueurs:
        autres = [j for j in joueurs if j != i]
        out[i] = sum(math.factorial(r) * math.factorial(n - r - 1) / math.factorial(n)
                     * (_note({**{k: x[k] for k in t}, i: x[i]}, cfg) - _note({k: x[k] for k in t}, cfg))
                     for r in range(n) for t in itertools.combinations(autres, r))
    return out


def _arrondir(contrib: dict[str, float], total: float) -> dict[str, float]:
    """À 0,1 près, au plus fort reste : la somme affichée est exactement `total`."""
    if not contrib:
        return {}
    bas = {k: math.floor(v * 10 + 1e-9) for k, v in contrib.items()}
    for k in sorted(contrib, key=lambda k: -(contrib[k] * 10 - bas[k]))[:max(0, round(total * 10) - sum(bas.values()))]:
        bas[k] += 1
    return {k: b / 10 for k, b in bas.items()}


def calculer(etats: dict[str, tuple[str, float | None]], cfg: dict) -> dict:
    """etats : par INDICE (commune_presse, infra, contenu…), (statut, valeur). Renvoie note (0-100, à 0,1 près),
    dossier, familles (nombre > 0), contributions (points par famille, Shapley, somme = note), inconnues (non calculé
    ou erreur), hors_chaine (aucune Evidence : exclue de la borne haute), borne_haute."""
    x, inconnues, evaluees, hors_chaine = {}, [], [], []
    for f, indice in cfg["familles"].items():
        st, v = etats.get(indice, (None, None))
        x[f] = 0.0
        if st == Statut.CALCULE.value:
            if v is None or not 0 <= v <= 1:
                raise ValueError(f"valeur de {indice} hors de [0, 1] : {v}")
            x[f] = float(v)
            evaluees.append(f)
        elif st == Statut.ABSENT.value:
            evaluees.append(f)
        elif st is None:
            hors_chaine.append(f)          # aucune Evidence : indice absent de la chaîne (D02 aujourd'hui)
        else:
            inconnues.append(f)            # non calculé (pas construit, filtré, différé) ou erreur
    brute = _note(x, cfg)
    note = round(brute, 1)
    familles = sum(v > 0 for v in x.values())
    de = cfg["decision"]
    dossier = familles >= de["familles_min"] and brute >= de["seuil"] - 1e-9
    contrib = _arrondir(_shapley(x, cfg), note)
    haut = round(_note({**x, **{f: cfg["valeur_max"][f] for f in inconnues}}, cfg), 1)
    return {"note": note, "dossier": dossier, "familles": familles, "contributions": contrib,
            "evaluees": evaluees, "inconnues": inconnues, "hors_chaine": hors_chaine, "borne_haute": haut, "valeurs": x}


def phrase(res: dict, cfg: dict) -> str:
    tete = (f"second axe S8 ({cfg['version']}, expérimental, distinct de l'indice d'usurpation) : "
            f"{res['note']:.0f}/100")
    if res["dossier"]:
        tete += f", dossier à approfondir ({res['familles']} familles, seuil {cfg['decision']['seuil']:g})"
    parts = [f"{f} {res['valeurs'][f]:.2f} → {p:.0f} pts" for f, p in sorted(res["contributions"].items(), key=lambda t: -t[1])]
    if res["inconnues"]:
        parts.append(f"inconnues : {', '.join(res['inconnues'])} (au plus {res['borne_haute']:.0f}/100)")
    return tete + (" ; " + " ; ".join(parts) if parts else "") + "."


CHAMPS = ("id_candidat", "id_alerte", "jour_alerte", "version", "note", "dossier", "seuil", "familles", "contributions",
          "valeurs", "evaluees", "inconnues", "hors_chaine", "borne_haute")


def _resultats(alertes: list[Alert], evidences: list[Evidence], cfg: dict):
    par: dict[str, list[Evidence]] = defaultdict(list)
    for e in evidences:
        par[e.id_candidat].append(e)
    for a in alertes:
        choix = _par_indice(par.get(a.id_candidat, []))
        yield a, calculer({k: (str(e.statut), None if e.valeur is None else float(e.valeur)) for k, e in choix.items()}, cfg)


def annoter(alertes: list[Alert], evidences: list[Evidence], cfg: dict | None = None) -> list[Alert]:
    """Ajoute S8 à l'explication et à versions des alertes ; ne touche ni indice_usurpation, ni alerte, ni
    contributions. Rien n'est ajouté quand aucune famille n'a de signal (note 0), pour ne pas alourdir."""
    cfg = cfg or charger_config()
    out = []
    for a, res in _resultats(alertes, evidences, cfg):
        if res["familles"] == 0:
            out.append(a)
            continue
        expl = (a.explication.rstrip() + " " if a.explication else "") + phrase(res, cfg)
        out.append(replace(a, explication=expl, versions={**a.versions, "second_axe": cfg["version"]}))
    return out


def enregistrements(alertes: list[Alert], evidences: list[Evidence], cfg: dict | None = None) -> list[dict]:
    """Sortie STRUCTURÉE de S8, une ligne par candidat qui a au moins une famille > 0 (pas un enregistrement du
    contrat T01 : fichier à part, data/out/second_axe/AAAA-MM-JJ.jsonl.gz, écrit par pipeline.ecrire).
    Champs : CHAMPS ; l'interface peut trier sur `note`, filtrer sur `dossier`, afficher `contributions`."""
    cfg = cfg or charger_config()
    out = []
    for a, res in _resultats(alertes, evidences, cfg):
        if res["familles"] == 0:
            continue
        out.append({"id_candidat": a.id_candidat, "id_alerte": a.id_alerte, "jour_alerte": a.jour_alerte,
                    "version": cfg["version"], "note": res["note"], "dossier": res["dossier"],
                    "seuil": cfg["decision"]["seuil"], "familles": res["familles"], "contributions": res["contributions"],
                    "valeurs": {f: v for f, v in res["valeurs"].items() if v > 0}, "evaluees": res["evaluees"],
                    "inconnues": res["inconnues"], "hors_chaine": res["hors_chaine"], "borne_haute": res["borne_haute"]})
    return out


def erreurs(e: dict) -> list[str]:
    """Validation d'un enregistrement S8 (comme Evidence.erreurs() pour le contrat)."""
    errs = [f"champ manquant : {k}" for k in CHAMPS if k not in e]
    if not errs:
        if not 0 <= e["note"] <= 100:
            errs.append(f"note hors de [0, 100] : {e['note']}")
        if abs(sum(e["contributions"].values()) - e["note"]) > 1e-6:
            errs.append("contributions : leur somme doit faire la note")
        if e["dossier"] and e["familles"] < 2:
            errs.append("dossier : au moins deux familles")
    return errs
