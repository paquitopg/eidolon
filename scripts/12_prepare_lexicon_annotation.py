"""EID-DATA-01 — Paquet d'annotation du lexique journalistique (N3).

Entrées : data/interim/cppap/<v>/vocabulary/title_{unigrams,bigrams}.csv, cppap_clean.parquet,
          data/processed/cog/2026/geo_variants.parquet
Sortie  : data/interim/lexicon/press_lexicon_annotation_v1.csv (à remplir par 2 annotateurs)

Les colonnes de catégorie sont VIDES : aucune pré-annotation, pour ne pas biaiser les annotateurs.
Le repère `is_geo_name` est un fait vérifiable (le terme est une variante de nom du COG), pas un label.

Usage : .venv/bin/python -I scripts/12_prepare_lexicon_annotation.py [--top-unigrams 300] [--top-bigrams 100]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

from cppap_lib.normalize import tokens  # noqa: E402

LAB = HERE.parent
STOP = set("a au aux d de des du en et l la le les un une sur pour par the of and in".split())
CATEGORIES = ["press_genre", "place", "organisation", "topic", "generic", "other", "unsure"]


def main(top_uni: int, top_bi: int) -> Path:
    v = sorted((LAB / "data" / "interim" / "cppap").iterdir())[-1]
    uni = pd.read_csv(v / "vocabulary" / "title_unigrams.csv").head(top_uni)
    bi = pd.read_csv(v / "vocabulary" / "title_bigrams.csv")
    bi = bi[~bi["bigram"].map(lambda b: all(t in STOP for t in b.split()))].head(top_bi)
    clean = pd.read_parquet(LAB / "data" / "processed" / "cppap" / v.name / "cppap_clean.parquet",
                            columns=["folded_title", "nom_du_titre_de_presse", "title_kind", "title_cluster_id"])
    names = clean[clean.title_kind == "name"].drop_duplicates("title_cluster_id")
    names = names.assign(toks=names["folded_title"].map(tokens))
    geo = pd.read_parquet(LAB / "data" / "processed" / "cog" / "2026" / "geo_variants.parquet")
    geo = geo[~geo["hyphenated"]].set_index("variant")

    def examples(match) -> str:
        ex = names[names["toks"].map(match)]["nom_du_titre_de_presse"].str.strip()
        ex = ex.loc[ex.str.len().sort_values(kind="stable").index].drop_duplicates().head(3)
        return " ¦ ".join(ex)

    rows = []
    for r in uni.itertuples():
        g = geo.loc[r.term] if r.term in geo.index else None
        rows.append({"item": r.term, "kind": "unigram", "df_titles": r.df_titles, "df_online_titles": r.df_online_titles,
                     "ipg_lift": r.ipg_lift, "domains_token_match": r.domains_token_match,
                     "domains_substring_match": r.domains_substring_match, "in_seed_lexicon": r.in_seed_lexicon,
                     "is_geo_name": g is not None, "geo_types": "|".join(g["geo_types"]) if g is not None else "",
                     "geo_n_entities": int(g["n_entities"]) if g is not None else 0,
                     "examples": examples(lambda ts, t=r.term: t in ts)})
    for r in bi.itertuples():
        a, b = r.bigram.split()
        rows.append({"item": r.bigram, "kind": "bigram", "df_titles": r.df_titles, "df_online_titles": None,
                     "ipg_lift": None, "domains_token_match": None, "domains_substring_match": None,
                     "in_seed_lexicon": None, "is_geo_name": False, "geo_types": "", "geo_n_entities": 0,
                     "examples": examples(lambda ts, a=a, b=b: any(x == a and y == b for x, y in zip(ts, ts[1:])))})
    df = pd.DataFrame(rows)
    df.insert(0, "item_id", [f"{k[0]}{i:03d}" for i, k in enumerate(df["kind"], 1)])
    for c in ["annotator_1_category", "annotator_2_category", "adjudicated_category", "notes"]:
        df[c] = ""
    df["source_vocabulary_version"] = v.name
    out = LAB / "data" / "interim" / "lexicon"
    out.mkdir(parents=True, exist_ok=True)
    p = out / "press_lexicon_annotation_v1.csv"
    if p.exists():
        sys.exit(f"ERREUR : {p} existe déjà (peut contenir des annotations) — on n'écrase pas.")
    df.to_csv(p, index=False, lineterminator="\n")
    print(f"{len(df)} items ({(df.kind == 'unigram').sum()} unigrammes, {(df.kind == 'bigram').sum()} bigrammes), "
          f"{int(df.is_geo_name.sum())} repérés comme noms de lieux → {p}")
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--top-unigrams", type=int, default=300)
    ap.add_argument("--top-bigrams", type=int, default=100)
    a = ap.parse_args()
    main(a.top_unigrams, a.top_bigrams)
