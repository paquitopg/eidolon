"""Étage 2 : fichier à annoter à la main pour les indices visuel et contenu, faute de pouvoir les calculer sur le passé.

    .venv/bin/python -I evaluation/annotation_etage2.py

Pourquoi à la main : B05 (visuel) n'est pas fusionné et la livraison n'a pas de captures ; B04 (contenu) compare au
corpus RSS de 2026 et ne peut rien dire de pages de 2022-2025. Les valeurs annotées sont donc une **borne haute** (ce
qu'un indice parfait apporterait), pas les indices eux-mêmes. Le dire avec tout chiffre qui en sort.

Lit : data/evaluation/dataset/pages.jsonl et jeu_complet.csv.
Écrit (data/, hors Git) dans data/evaluation/annotation_etage2/ :
    a_annoter.csv    une ligne par domaine (sa page active la plus riche), sans étiquette ni origine ni note ;
    cle.csv          numéro → domaine, étiquette, origine, partie C03 : NE PAS montrer aux annotateurs ;
    consignes.txt    les questions et les règles (protocole : evaluation/annotation_etage2.md).

Deux lots, à annoter dans l'ordre : lot 1 = entraînement C03 (sert à régler), lot 2 = tests (sert à mesurer).
Dans chaque lot, faux sites et sites ordinaires sont mélangés (graine fixe). Les N_COMMUN premiers numéros du lot 1
sont annotés par les deux annotateurs (accord), le reste est partagé.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "evaluation"))
from c03_rappel import repartir  # noqa: E402

DATASET = RACINE / "data" / "evaluation" / "dataset"
SORTIE = RACINE / "data" / "evaluation" / "annotation_etage2"
N_COMMUN = 50
NB_CAR_MIN = 300      # même seuil que page_active dans la livraison
GRAINE = 2026

COLONNES = ["numero", "lot", "annotateur_prevu", "domaine", "url_archive", "date_page", "titre_site", "titres",
            "media_imite", "url_media_imite_archive", "visuel", "contenu", "preuve_contenu", "commentaire"]

CONSIGNES = [
    ("Unité", "Un domaine, jugé sur la page archivée indiquée (url_archive). Ne jamais ouvrir le site actuel, "
              "ne jamais remplir de formulaire."),
    ("media_imite", "Le nom ou la page évoque-t-il un média réel précis ? Écrire son domaine (ex. spiegel.de), "
                    "sinon laisser vide."),
    ("visuel", "Seulement si media_imite est rempli. Ouvrir ce média sur la Wayback Machine à la date de la page "
               "(url_media_imite_archive). 0 = aucune ressemblance ; 0,5 = nom ou logo repris, mise en page "
               "différente ; 1 = logo, couleurs et mise en page copiés. Vide si media_imite est vide."),
    ("contenu", "Chercher 2 titres d'articles entre guillemets (moteur de recherche, puis titre traduit en anglais "
                "si rien). 0 = articles originaux ou sans rapport avec l'actualité ; 0,5 = reformulation probable "
                "d'un article d'un vrai média ; 1 = copie ou traduction quasi littérale. Vide si la page n'a pas "
                "d'articles. Mettre l'adresse de l'article source dans preuve_contenu."),
    ("Ce qu'on ne juge pas", "Ni « propagande ou pas », ni « faux site ou pas » : un site propagandiste peut avoir "
                             "visuel = 0 et contenu = 0. Juger chaque critère seul."),
    ("Doute", "Hésitation entre deux valeurs : la plus basse, et une phrase dans commentaire."),
    ("Double annotation", f"Numéros 1 à {N_COMMUN} : annotés par A ET par B, chacun dans sa copie du fichier, "
                          "sans regarder l'autre."),
    ("Ordre", "Lot 1 d'abord (il sert à régler les poids), puis lot 2 (il sert à mesurer)."),
]


def page_par_domaine(pages: list[dict]) -> dict[str, dict]:
    """Page active la plus riche de chaque domaine ; à richesse égale, celle qui cite le nom du site."""
    meilleure: dict[str, dict] = {}
    for p in pages:
        if p["vide"] or p["nb_caracteres"] < NB_CAR_MIN:
            continue
        cle = (p["nb_caracteres"], p["nom_dans_page"])
        if p["domaine"] not in meilleure or cle > (meilleure[p["domaine"]]["nb_caracteres"],
                                                    meilleure[p["domaine"]]["nom_dans_page"]):
            meilleure[p["domaine"]] = p
    return meilleure


def partie_c03(jeu: pd.DataFrame) -> dict[str, str]:
    """RRN et CopyCop : découpage C03 ; CPPAP : partie de la livraison (entrainement ou test_vrais)."""
    p = repartir(jeu)
    cppap = jeu.origine == "vrai_cppap"
    p[cppap] = jeu.loc[cppap, "partie"]
    return dict(zip(jeu.domaine, p))


def main() -> None:
    pages = [json.loads(l) for l in (DATASET / "pages.jsonl").read_text(encoding="utf-8").split("\n") if l.strip()]
    jeu = pd.read_csv(DATASET / "jeu_complet.csv", low_memory=False, dtype={"jour": str})
    parties = partie_c03(jeu)
    choisies = page_par_domaine(pages)

    lots: dict[int, list[dict]] = {1: [], 2: []}
    for d, p in sorted(choisies.items()):
        partie = parties.get(d, "hors")
        if partie == "hors":
            continue
        lots[1 if partie == "entrainement" else 2].append({**p, "partie_c03": partie})
    rng = random.Random(GRAINE)
    for lot in lots.values():
        rng.shuffle(lot)

    lignes, cle = [], []
    for n, (lot, p) in enumerate(((lot, p) for lot in (1, 2) for p in lots[lot]), start=1):
        h = p["horodatage"]
        lignes.append({
            "numero": n, "lot": lot,
            "annotateur_prevu": "A et B" if n <= N_COMMUN else ("A" if n % 2 else "B"),
            "domaine": p["domaine"], "url_archive": p["url_archive"],
            "date_page": f"{h[:4]}-{h[4:6]}-{h[6:8]}", "titre_site": p["titre_site"],
            "titres": " | ".join(p["titres"][:3]),
            **{c: "" for c in COLONNES[8:]}})
        cle.append({"numero": n, "domaine": p["domaine"], "etiquette": p["etiquette"], "origine": p["origine"],
                    "partie_c03": p["partie_c03"]})

    SORTIE.mkdir(parents=True, exist_ok=True)
    # utf-8-sig et en-tête en premier : lisible tel quel par les tableurs (comme annotation_c05.py)
    with open(SORTIE / "a_annoter.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(lignes)
    with open(SORTIE / "cle.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cle[0]))
        w.writeheader()
        w.writerows(cle)
    (SORTIE / "consignes.txt").write_text("\n".join(f"{k} : {v}" for k, v in CONSIGNES) + "\n", encoding="utf-8")

    c = pd.DataFrame(cle)
    print(f"→ {SORTIE.relative_to(RACINE)} : {len(lignes)} domaines, lot 1 = {len(lots[1])}, lot 2 = {len(lots[2])}")
    print(c.groupby(["partie_c03", "etiquette"]).size().to_string())


if __name__ == "__main__":
    main()
