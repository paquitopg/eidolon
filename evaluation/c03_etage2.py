"""C03, étage 2 (activation) : décisions S7 et S8 quand visuel et contenu sont connus, sur les pages annotées à la main.

    .venv/bin/python -I evaluation/c03_etage2.py            # lot 1 (entraînement) seulement
    .venv/bin/python -I evaluation/c03_etage2.py --test     # lot 1, puis lot 2 (une seule fois)

Lit : data/evaluation/annotation_etage2/cle.csv (annotation_etage2.py), annotations.csv (le fichier a_annoter.csv
rempli et arbitré : au moins les colonnes numero, visuel, contenu ; virgule ou point décimal), et
data/evaluation/dataset/jeu_complet.csv pour nom et commune_presse.
Écrit : evaluation/c03_etage2.md (chiffres agrégés).

Ce qui est mesuré : la part de domaines qui reçoivent une alerte S7 ou un dossier S8 avec les paramètres de `main`
(regles_corroboration.toml, second_axe.toml), appelés tels quels (`c03_rappel.axes`). Les valeurs de visuel et de contenu
sont annotées à la main : c'est la borne haute d'un indice parfait, pas B04 ni B05.

Pourquoi aucun paramètre n'est réglé ici :
- S7 : avec visuel pour seul principal, l'indice plafonne à 70 et l'alerte vient de la « preuve unique forte »
  (visuel ≥ 0,90), qui ne dépend d'aucun β ; un dossier corroboré demande nom ou visuel ET contenu forts ;
- S8 : les seuls négatifs du lot 1 avec une page sont des CPPAP, qui ne passent jamais dans la chaîne (pas de B02) :
  ils ne peuvent jamais faire un dossier, et un β réglé sur eux serait biaisé.
Les paramètres restent donc ceux posés a priori ; le lot 1 dit s'ils se comportent comme prévu, le lot 2 le mesure.

Les CPPAP sont notés sur visuel et contenu seulement (nom et commune + presse non calculés) : leurs fausses
décisions S7 sont comparables, leurs dossiers S8 non (jamais deux familles).
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "evaluation"))
import c03_rappel as c3  # noqa: E402

ANNOTATION = RACINE / "data" / "evaluation" / "annotation_etage2"
RAPPORT = RACINE / "evaluation" / "c03_etage2.md"


def lire_valeur(x) -> float | None:
    """« 0,5 », « 0.5 », « 1 » → nombre ; vide → None (critère sans objet)."""
    if x is None or (isinstance(x, float) and x != x) or str(x).strip() == "":
        return None
    v = float(str(x).strip().replace(",", "."))
    if v not in (0.0, 0.5, 1.0):
        raise ValueError(f"valeur annotée hors de 0 / 0,5 / 1 : {x}")
    return v


def charger(dossier: Path = ANNOTATION, jeu: Path = c3.JEU) -> pd.DataFrame:
    if not (dossier / "annotations.csv").exists():
        sys.exit(f"{dossier / 'annotations.csv'} absent : annoter a_annoter.csv (evaluation/annotation_etage2.md), "
                 "arbitrer, puis l'enregistrer sous ce nom")
    cle = pd.read_csv(dossier / "cle.csv")
    ann = pd.read_csv(dossier / "annotations.csv", encoding="utf-8-sig", dtype=str)[["numero", "visuel", "contenu"]]
    ann["numero"] = ann.numero.astype(int)
    for c in ("visuel", "contenu"):
        ann[c] = ann[c].map(lire_valeur)
    d = cle.merge(ann, on="numero", how="inner")
    indices = pd.read_csv(jeu, low_memory=False, usecols=["domaine", "nom", "commune_presse"])
    d = d.merge(indices, on="domaine", how="left")
    d["groupe"] = d.apply(groupe, axis=1)
    return d


def groupe(r) -> str:
    if r.origine == "vrai_cppap":
        return "vrais médias CPPAP"
    if r.origine == "copycop_botte":
        return "botte de foin CopyCop"
    return "faux sites CopyCop" if r.origine == "copycop" else "faux sites RRN"


def decider(d: pd.DataFrame) -> pd.DataFrame:
    """Décisions à l'étage 1 (nom, B02) et à l'étage 2 (+ visuel, contenu annotés). Infra neutralisée."""
    def ligne(r):
        n1 = c3.axes(_v(r.nom), _v(r.commune_presse))
        n2 = c3.axes(_v(r.nom), _v(r.commune_presse), r.visuel, r.contenu)
        return pd.Series({"alerte_s7_e1": n1[1], "dossier_s8_e1": n1[3], "alerte_s7": n2[1], "dossier_s8": n2[3],
                          "s7": n2[0], "s8": n2[2]})
    return d.join(d.apply(ligne, axis=1))


def _v(x) -> float | None:
    return None if x is None or x != x else float(x)


def _part(x: int, n: int) -> str:
    if n == 0:
        return "—"
    bas, haut = c3.wilson(x, n)
    return f"{x}/{n} : {100 * x / n:.0f} % ({100 * bas:.0f}–{100 * haut:.0f} %)"


def tableau(d: pd.DataFrame) -> list[str]:
    r = ["| groupe | n | alerte S7 (étage 1) | alerte S7 (étage 2) | dossier S8 (étage 2) | S7 ou S8 (étage 2) |",
         "|---|---|---|---|---|---|"]
    for g, s in d.groupby("groupe"):
        n = len(s)
        r.append(f"| {g} | {n} | {_part(int(s.alerte_s7_e1.sum()), n)} | {_part(int(s.alerte_s7.sum()), n)} | "
                 f"{_part(int(s.dossier_s8.sum()), n)} | {_part(int((s.alerte_s7 | s.dossier_s8).sum()), n)} |")
    return r


def rapport(d: pd.DataFrame, lots: tuple[int, ...]) -> str:
    r = ["# C03, étage 2 : décisions S7 et S8 avec visuel et contenu annotés", "",
         f"Produit par `evaluation/c03_etage2.py` le {date.today().isoformat()}, avec `{c3.CFG7['version']}` (S7) et "
         f"`{c3.CFG8['version']}` (S8), paramètres de `main` non réglés (voir l'en-tête du script). Visuel et contenu "
         "sont annotés à la main ([annotation_etage2.md](annotation_etage2.md)) : **borne haute** d'indices parfaits.", ""]
    for lot in lots:
        s = d[d.lot == lot] if "lot" in d else d
        titre = "Lot 1 (entraînement : faux sites RRN jusqu'au 31/08/2024, CPPAP)" if lot == 1 else \
            "Lot 2 (tests : RRN ensuite, CopyCop et sa botte de foin, CPPAP test)"
        r += [f"## {titre}", ""] + tableau(s) + [""]
    r += ["## Réserves", "",
          "- Valeurs annotées : ce que B04 et B05 apporteraient s'ils jugeaient comme un humain.",
          "- CPPAP : nom et commune + presse non calculés (ils n'entrent jamais dans la chaîne) ; leurs dossiers S8 "
          "sont impossibles par construction. Seule la botte de foin CopyCop mesure les faux dossiers S8.",
          "- Infrastructure neutralisée, comme à l'étage 1.",
          "- Aveugle imparfait : les annotateurs reconnaissent souvent la propagande et la date de la page.", ""]
    return "\n".join(r)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--test", action="store_true", help="mesurer aussi le lot 2 (une seule fois)")
    args = ap.parse_args()
    d = charger()
    d["lot"] = (d.partie_c03 != "entrainement").astype(int) + 1
    d = decider(d)
    RAPPORT.write_text(rapport(d, (1, 2) if args.test else (1,)), encoding="utf-8")
    print(f"→ {RAPPORT.relative_to(RACINE)} ({len(d)} domaines annotés)")


if __name__ == "__main__":
    main()
