"""C03 : rappel à budget des deux axes S7 (usurpation) et S8 (média inventé), à la naissance (étage 1).

    .venv/bin/python -I evaluation/c03_rappel.py            # réglage seul (entraînement)
    .venv/bin/python -I evaluation/c03_rappel.py --test     # réglage, puis mesure sur les tests (une fois)

Lit : data/evaluation/dataset/jeu_complet.csv (livraison de preparer_jeu.py, copiée depuis
s3://paquitop/eidolon/evaluation/dataset/) et evaluation/rrn_categories.csv (C01).
Écrit : evaluation/c03_rappel.md (chiffres agrégés, aucun domaine cité).

Architecture mesurée (docs/second_axe.md, docs/priorisation.md) : deux axes séparés, chacun avec sa file.
- S7, `score/regles_corroboration.py` (score-c1) : nom et visuel principaux, corroborés par infra et contenu ;
- S8, `score/second_axe.py` : B02 commune + presse, infra, contenu, propagation.
Les notes viennent des fonctions `calculer` de la chaîne, appelées telles quelles (aucune formule recopiée ici).

À la naissance, dans le rejeu, chaque axe se réduit à un indice : visuel et contenu ne sont pas calculés, et
l'infrastructure est neutralisée (mise à « absent ») : elle ne s'allume que sur RRN 2022, qui a réglé B03, et vaut 0
ailleurs faute de certificats et d'extensions variées dans le rejeu. S7 classe donc par `nom`, S8 par `commune_presse`.
Les paramètres des formules (β, plafonds) n'ont aucun effet sur ces classements : rien à régler de ce côté.

Le seul choix de l'étage 1 est **le partage du budget de l'analyste entre les deux files** : sur k domaines lus par
jour, k7 = round(part_s7 × k) viennent de la tête de la file S7, k − k7 de la tête de la file S8. Un faux site est
trouvé s'il est dans l'une des deux têtes. Les deux files sont lues sans dédoublonnage : un domaine en tête des deux
compte deux fois dans le budget, le rappel est donc un peu sous-estimé par rapport à une lecture dédoublonnée.

Découpage C03 (remplace la colonne `partie` de la livraison, voir docs/evaluation-protocole.md) :
- entrainement : RRN jusqu'au 31/08/2024 + journées Afnic de novembre 2026 ; validation croisée groupée par jour ;
- test_rrn : RRN à partir du 01/09/2024 ; test_copycop : CopyCop et la botte de foin des mêmes jours.
RRN n'a pas de botte de foin du jour (chaque jour rejoué ne contient que lui) : il est classé contre des journées de
référence (entraînement : Afnic novembre 2026 ; test : journées de la botte CopyCop, qui ne règlent rien), et son
rappel est la moyenne sur ces journées. CopyCop est classé parmi les domaines de son propre jour.

Ex aequo : départagés au hasard, en espérance. Avec `sup` domaines devant et `egal` à égalité, la probabilité d'être
dans les k premiers est clip((k − sup) / (egal + 1), 0, 1) ; les deux files ont des tirages indépendants, d'où
P(trouvé) = 1 − (1 − p7)(1 − p8).
"""
from __future__ import annotations

import argparse
import math
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from eidolon.score import regles_corroboration as s7  # noqa: E402
from eidolon.score import second_axe as s8  # noqa: E402

JEU = RACINE / "data" / "evaluation" / "dataset" / "jeu_complet.csv"
CATEGORIES = RACINE / "evaluation" / "rrn_categories.csv"
RAPPORT = RACINE / "evaluation" / "c03_rappel.md"

COUPURE_RRN = "2024-08-31"        # dernier jour RRN de l'entraînement
KS = (10, 25, 50)
K_OBJECTIF = 25                    # k optimisé par le réglage
PARTS = np.round(np.arange(0, 1.0001, 0.1), 1)    # part du budget donnée à la file S7
N_PLIS = 5

CFG7 = s7.charger_config()
CFG8 = s8.charger_config()


# ---------------------------------------------------------------- données
def charger(chemin: Path = JEU) -> pd.DataFrame:
    if not chemin.exists():
        sys.exit(f"{chemin} absent : copier s3://paquitop/eidolon/evaluation/dataset/ dans data/evaluation/dataset/")
    d = pd.read_csv(chemin, low_memory=False, dtype={"jour": str})
    cats = pd.read_csv(CATEGORIES).rename(columns={"domain": "domaine", "category": "categorie"})
    d = d.merge(cats[["domaine", "categorie"]], on="domaine", how="left")
    return d.assign(partie_c03=repartir(d))


def repartir(d: pd.DataFrame) -> pd.Series:
    """Partie C03 de chaque ligne (voir l'en-tête). « hors » = ne sert ni au réglage ni à la mesure de l'étage 1."""
    o, j = d["origine"], d["jour"].fillna("")
    rrn = o.str.startswith("rrn_")
    p = pd.Series("hors", index=d.index)
    p[rrn & (j <= COUPURE_RRN)] = "entrainement"
    p[rrn & (j > COUPURE_RRN)] = "test_rrn"
    p[o == "afnic_2026_11"] = "entrainement"
    p[o.isin(["copycop", "copycop_botte"])] = "test_copycop"
    return p


# ---------------------------------------------------------------- notes des deux axes (code de la chaîne)
def etat(v: float | None) -> tuple[str, float | None]:
    """Valeur de la livraison → (statut, valeur) du contrat : vide = non calculé, 0 = absent."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ("non_calculé", None)
    return ("calculé", float(v)) if v > 0 else ("absent", 0.0)


@lru_cache(maxsize=None)
def axes(nom: float | None, commune_presse: float | None, visuel: float | None = None,
         contenu: float | None = None) -> tuple[float, bool, float, bool]:
    """(note S7, alerte S7, note S8, dossier S8) d'un domaine. Infra neutralisée (absent) : voir l'en-tête."""
    etats = {"nom": etat(nom), "commune_presse": etat(commune_presse), "visuel": etat(visuel),
             "contenu": etat(contenu), "infra": ("absent", 0.0)}
    r7 = s7.calculer(etats, CFG7)
    r8 = s8.calculer(etats, CFG8)
    note7 = r7["indice_usurpation"]
    return (-1.0 if note7 is None else note7, bool(r7["alerte"]), r8["note"], bool(r8["dossier"]))


def noter(d: pd.DataFrame) -> pd.DataFrame:
    """Colonnes s7, alerte_s7, s8, dossier_s8. Un indice non calculé ne rapporte rien (0), comme dans la chaîne."""
    cols = [c for c in ("nom", "commune_presse", "visuel", "contenu") if c in d]
    cle = [tuple(None if pd.isna(x) else round(float(x), 6) for x in t) for t in d[cols].itertuples(index=False)]
    res = [axes(**dict(zip(cols, t))) for t in cle]
    return pd.DataFrame(res, columns=["s7", "alerte_s7", "s8", "dossier_s8"], index=d.index)


# ---------------------------------------------------------------- rappel à budget
def proba_top_k(sup: np.ndarray, egal: np.ndarray, k: int) -> np.ndarray:
    """Probabilité d'être dans les k premiers, ex aequo départagés au hasard."""
    return np.clip((k - sup) / (egal + 1), 0, 1)


def _sup_egal(s: np.ndarray, fond: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pour chaque note de s : nombre de notes de fond strictement au-dessus, et à égalité."""
    f = np.sort(fond)
    gauche, droite = np.searchsorted(f, s, "left"), np.searchsorted(f, s, "right")
    return len(f) - droite, droite - gauche


def _p(s: np.ndarray, fond: np.ndarray, k: int) -> np.ndarray:
    return proba_top_k(*_sup_egal(s, fond), k) if k > 0 else np.zeros(len(s))


def budget(k: int, part_s7: float) -> tuple[int, int]:
    k7 = int(round(part_s7 * k))
    return k7, k - k7


def rappel_contre_fond(f7, f8, fond7, fond8, jours_fond, k: int, part_s7: float) -> np.ndarray:
    """RRN : chaque faux site inséré dans chaque journée de fond ; P(trouvé) moyenne sur les journées."""
    k7, k8 = budget(k, part_s7)
    acc = np.zeros(len(f7))
    uniques = np.unique(jours_fond)
    for j in uniques:
        m = jours_fond == j
        acc += 1 - (1 - _p(f7, fond7[m], k7)) * (1 - _p(f8, fond8[m], k8))
    return acc / len(uniques)


def rappel_meme_jour(n7, n8, faux, jours, k: int, part_s7: float) -> np.ndarray:
    """CopyCop : chaque faux site classé parmi tous les domaines de son jour (lui exclu)."""
    k7, k8 = budget(k, part_s7)
    out = []
    for i in np.flatnonzero(faux):
        autres = jours == jours[i]
        autres[i] = False
        p7 = _p(n7[i:i + 1], n7[autres], k7)[0]
        p8 = _p(n8[i:i + 1], n8[autres], k8)[0]
        out.append(1 - (1 - p7) * (1 - p8))
    return np.array(out)


def wilson(x: float, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = x / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, c - m), min(1.0, c + m))


# ---------------------------------------------------------------- réglage
def regler(d: pd.DataFrame) -> dict:
    """Part du budget S7 : validation croisée groupée par jour, puis valeur finale sur tout l'entraînement."""
    e = d[d.partie_c03 == "entrainement"]
    faux, fond = (e.etiquette == 1).to_numpy(), (e.origine == "afnic_2026_11").to_numpy()
    jours = sorted(e["jour"].dropna().unique())
    pli = e["jour"].map({j: i % N_PLIS for i, j in enumerate(jours)}).to_numpy()[faux]
    s7_, s8_ = e.s7.to_numpy(), e.s8.to_numpy()
    jf = e["jour"].to_numpy()[fond]
    par_part = {p: rappel_contre_fond(s7_[faux], s8_[faux], s7_[fond], s8_[fond], jf, K_OBJECTIF, p) for p in PARTS}

    def meilleure(masque: np.ndarray) -> float:
        # ex aequo : la part la plus proche de 0,5 (budget partagé à égalité), le choix le plus simple à expliquer
        return max(PARTS, key=lambda p: (round(par_part[p][masque].mean(), 6), -abs(p - 0.5)))

    cv = []
    for k in range(N_PLIS):
        p = meilleure(pli != k)
        cv.append({"pli": k, "part": p, "n_faux": int((pli == k).sum()),
                   "rappel": float(par_part[p][pli == k].mean()),
                   "s7_seul": float(par_part[1.0][pli == k].mean()), "s8_seul": float(par_part[0.0][pli == k].mean())})
    return {"part": meilleure(np.ones_like(pli, dtype=bool)), "cv": cv,
            "courbe": {p: float(v.mean()) for p, v in par_part.items()},
            "n_faux": int(faux.sum()), "n_jours_fond": int(len(np.unique(jf)))}


# ---------------------------------------------------------------- mesure
def mesurer(d: pd.DataFrame, parts: dict[str, float]) -> list[dict]:
    """Rappel à budget sur test_rrn (contre la botte CopyCop) et test_copycop (même jour), par catégorie C01."""
    t = d[d.partie_c03.isin(["test_rrn", "test_copycop"])]
    rrn = (t.partie_c03 == "test_rrn").to_numpy()
    cc = (t.partie_c03 == "test_copycop").to_numpy()
    fond = cc & (t.etiquette == 0).to_numpy()
    n7, n8, jours = t.s7.to_numpy(), t.s8.to_numpy(), t.jour.to_numpy()
    faux_cc = (t.etiquette == 1).to_numpy()[cc]
    cats = t.categorie.to_numpy()[rrn]
    lignes = []
    for nom, part in parts.items():
        for k in KS:
            r_rrn = rappel_contre_fond(n7[rrn], n8[rrn], n7[fond], n8[fond], jours[fond], k, part)
            r_cc = rappel_meme_jour(n7[cc], n8[cc], faux_cc, jours[cc], k, part)
            lignes.append(_ligne(nom, "test_rrn", "toutes", k, r_rrn))
            for c in sorted(set(cats)):
                lignes.append(_ligne(nom, "test_rrn", c, k, r_rrn[cats == c]))
            lignes.append(_ligne(nom, "test_copycop", "toutes", k, r_cc))
    return lignes


def decisions(d: pd.DataFrame, parties: tuple[str, ...]) -> list[dict]:
    """Décisions de la chaîne (sans budget) : alerte S7 et dossier S8, chez les faux sites et par journée ordinaire."""
    out = []
    for p in parties:
        s = d[d.partie_c03 == p]
        f, o = s[s.etiquette == 1], s[(s.etiquette == 0)]
        par_jour = o.groupby("jour")[["alerte_s7", "dossier_s8"]].sum()
        out.append({"partie": p, "n_faux": len(f), "alerte_s7": int(f.alerte_s7.sum()),
                    "dossier_s8": int(f.dossier_s8.sum()),
                    "alertes_s7_jour": float(par_jour.alerte_s7.median()) if len(par_jour) else float("nan"),
                    "dossiers_s8_jour": float(par_jour.dossier_s8.median()) if len(par_jour) else float("nan")})
    return out


def _ligne(variante: str, jeu: str, categorie: str, k: int, r: np.ndarray) -> dict:
    x, n = float(np.nansum(r)), int(len(r))
    bas, haut = wilson(x, n)
    return {"variante": variante, "jeu": jeu, "categorie": categorie, "k": k, "n": n,
            "rappel": x / n if n else float("nan"), "bas": bas, "haut": haut}


# ---------------------------------------------------------------- rapport
def _pc(x: float) -> str:
    return "—" if x != x else f"{100 * x:.0f} %"


def _n(x: float) -> str:
    return "—" if x != x else f"{x:.0f}"


def _tableau_mesures(mesures: list[dict]) -> list[str]:
    r = ["| file(s) lue(s) | jeu | catégorie | n | rappel@10 | rappel@25 | rappel@50 |", "|---|---|---|---|---|---|---|"]
    m = pd.DataFrame(mesures)
    for (v, j, c), g in m.groupby(["variante", "jeu", "categorie"], sort=False):
        cell = {row.k: f"{_pc(row.rappel)} ({_pc(row.bas)}–{_pc(row.haut)})" for row in g.itertuples()}
        r.append(f"| {v} | {j} | {c} | {int(g.n.iloc[0])} | {cell[10]} | {cell[25]} | {cell[50]} |")
    return r


def rapport(d: pd.DataFrame, reglage: dict, dec: list[dict], mesures: list[dict] | None) -> str:
    p = reglage["part"]
    r = ["# C03 : rappel à budget des axes S7 et S8 (étage 1, naissance)", "",
         f"Produit par `evaluation/c03_rappel.py` le {date.today().isoformat()}, avec "
         f"`{CFG7['version']}` (S7) et `{CFG8['version']}` (S8). Protocole : "
         "[docs/evaluation-protocole.md](../docs/evaluation-protocole.md).", "",
         "Étage 1 seulement : à la naissance, dans le rejeu, S7 classe par `nom` et S8 par `commune_presse` "
         "(visuel et contenu non calculés, infrastructure neutralisée). L'étage 2 (visuel, contenu) se mesure sur "
         "les pages annotées : [annotation_etage2.md](annotation_etage2.md).", "",
         "## Découpage", "", "| partie | faux sites | domaines ordinaires (non vérifiés) |", "|---|---|---|"]
    for q in ("entrainement", "test_rrn", "test_copycop"):
        s = d[d.partie_c03 == q]
        r.append(f"| {q} | {int(s.etiquette.sum())} | {int((s.etiquette == 0).sum())} |")
    r += ["", f"Entraînement : RRN jusqu'au {COUPURE_RRN}, classé contre {reglage['n_jours_fond']} journées Afnic de "
          "novembre 2026. test_rrn : RRN ensuite, classé contre les journées de la botte CopyCop. test_copycop : chaque "
          "faux site parmi les domaines de son jour.", "",
          "## Décisions de la chaîne (sans budget)", "",
          "| partie | faux sites | alerte S7 | dossier S8 | alertes S7 par journée ordinaire (médiane) | "
          "dossiers S8 par journée (médiane) |", "|---|---|---|---|---|---|"]
    for x in dec:
        r.append(f"| {x['partie']} | {x['n_faux']} | {x['alerte_s7']} | {x['dossier_s8']} | "
                 f"{_n(x['alertes_s7_jour'])} | {_n(x['dossiers_s8_jour'])} |")
    r += ["", "À la naissance, une alerte S7 ne peut venir que d'une « preuve unique forte » (nom ≥ 0,90) et un dossier "
          "S8 est impossible (il faut deux familles, or seul B02 est calculé). La file de l'analyste, triée par note, "
          "est donc ce qui compte à cet étage : d'où le rappel à budget.", "",
          "## Réglage : partage du budget entre les files S7 et S8 (entraînement seulement)", "",
          f"Objectif : rappel à k = {K_OBJECTIF} domaines lus par jour. Validation croisée en {N_PLIS} plis groupés "
          "par jour.", "", "| part S7 | rappel@25 entraînement |", "|---|---|"]
    for q in PARTS:
        r.append(f"| {q:.1f} | {_pc(reglage['courbe'][q])} |")
    r += ["", "| pli | faux sites | part S7 choisie sur les autres plis | rappel@25 du pli | S7 seul | S8 seul |",
          "|---|---|---|---|---|---|"]
    for c in reglage["cv"]:
        r.append(f"| {c['pli']} | {c['n_faux']} | {c['part']:.1f} | {_pc(c['rappel'])} | {_pc(c['s7_seul'])} | "
                 f"{_pc(c['s8_seul'])} |")
    k7, k8 = budget(K_OBJECTIF, p)
    r += ["", f"**Part retenue : {p:.1f}** du budget à la file S7, soit {k7} domaines S7 et {k8} domaines S8 "
          f"sur {K_OBJECTIF} lus par jour.", ""]
    if mesures is None:
        r += ["## Mesure", "", "Pas encore faite : `--test` la lance, une seule fois, une fois la part figée.", ""]
    else:
        r += ["## Mesure (tests)", "",
              "Rappel espéré (ex aequo départagés au hasard), fourchette de Wilson à 95 %. Les tests ont été vus une "
              "première fois avec le score V0 (registre du protocole) ; cette mesure est la seconde, part figée sur "
              "l'entraînement avant de la lancer.", ""]
        r += _tableau_mesures(mesures) + [""]
    r += ["## Réserves", "",
          "- Étage 1 seulement. Un faux site muet à la naissance (nom et commune + presse à 0) n'est trouvé qu'au "
          "hasard des ex aequo : c'est la limite de l'étage 1, pas un défaut du réglage.",
          "- RRN n'a pas de botte de foin du jour : il est classé contre des journées .fr (Afnic), alors que RRN n'est "
          "presque jamais en .fr. Le rappel RRN dit « ce domaine serait-il sorti un jour ordinaire ».",
          "- Les affixes de B01 ont été écrits en voyant CopyCop : le chiffre CopyCop de S7 n'est pas indépendant. Le "
          "lexique de B02 est à confirmer avec sa responsable (réserve sur le chiffre CopyCop de S8).",
          "- Les domaines ordinaires ne sont pas vérifiés (C05) : la précision n'est pas mesurée ici.",
          "- Infrastructure neutralisée : elle ne s'allume que sur RRN 2022, qui a servi à régler B03. Dans la chaîne "
          "réelle (certstream), elle corrobore S7 et compte comme famille de S8 : le rejeu ne peut pas la tester.", ""]
    return "\n".join(r)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jeu", type=Path, default=JEU)
    ap.add_argument("--test", action="store_true", help="mesurer sur les tests (part S7 figée sur l'entraînement)")
    args = ap.parse_args()

    d = charger(args.jeu)
    d = d.join(noter(d))
    reglage = regler(d)
    print(f"part S7 retenue : {reglage['part']:.1f} ; validation croisée :",
          ", ".join(f"{c['rappel']:.2f} (S7 seul {c['s7_seul']:.2f}, S8 seul {c['s8_seul']:.2f})"
                    for c in reglage["cv"]))
    mesures, parties = None, ("entrainement",)
    if args.test:
        parties = ("entrainement", "test_rrn", "test_copycop")
        mesures = mesurer(d, {"S7 seule": 1.0, "S8 seule": 0.0,
                              f"S7 + S8 (part S7 {reglage['part']:.1f})": reglage["part"]})
    RAPPORT.write_text(rapport(d, reglage, decisions(d, parties), mesures), encoding="utf-8")
    print(f"→ {RAPPORT.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
