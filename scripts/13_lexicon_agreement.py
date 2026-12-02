"""EID-DATA-01 — Accord inter-annotateurs et construction du lexique v1.

Entrée  : data/interim/lexicon/press_lexicon_annotation_v1.csv (annoté)
Sorties : data/interim/lexicon/{agreement_report.json, disagreements.csv,
          press_lexicon_v1.csv, geo_stoplist_v1.csv}

Règle : catégorie finale = adjudicated_category si renseignée, sinon la catégorie commune
aux deux annotateurs ; un item en désaccord non arbitré n'entre dans AUCUNE liste.

Usage : .venv/bin/python -I scripts/13_lexicon_agreement.py [--file CHEMIN]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd

LAB = Path(__file__).resolve().parents[1]
CATEGORIES = ["press_genre", "place", "organisation", "topic", "generic", "other", "unsure"]


def cohen_kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def build(df: pd.DataFrame) -> dict:
    df = df.fillna("")
    for c in ("annotator_1_category", "annotator_2_category", "adjudicated_category"):
        df[c] = df[c].str.strip().str.lower()
        bad = set(df[c]) - set(CATEGORIES) - {""}
        if bad:
            raise ValueError(f"catégories inconnues dans {c} : {sorted(bad)}")
    both = df[(df.annotator_1_category != "") & (df.annotator_2_category != "")]
    a, b = list(both.annotator_1_category), list(both.annotator_2_category)
    per_cat = {}
    for k in CATEGORIES:
        per_cat[k] = cohen_kappa([x == k for x in a], [y == k for y in b]) if both.size else None
    agree = both.annotator_1_category == both.annotator_2_category
    df["final_category"] = df.apply(
        lambda r: r.adjudicated_category or (r.annotator_1_category if r.annotator_1_category and
                                             r.annotator_1_category == r.annotator_2_category else ""), axis=1)
    report = {
        "items": len(df), "annotated_by_both": len(both),
        "raw_agreement": round(float(agree.mean()), 3) if len(both) else None,
        "cohen_kappa": cohen_kappa(a, b), "kappa_by_category_one_vs_rest": per_cat,
        "disagreements": int((~agree).sum()), "adjudicated": int((df.adjudicated_category != "").sum()),
        "final_category_counts": df["final_category"].replace("", "unresolved").value_counts().to_dict(),
    }
    return {"report": report, "df": df, "disagreements": both[~agree]}


def main(path: Path) -> dict:
    res = build(pd.read_csv(path, dtype=str, keep_default_na=False))
    out = path.parent
    df = res["df"]
    res["disagreements"].to_csv(out / "disagreements.csv", index=False, lineterminator="\n")
    lex = df[df.final_category == "press_genre"][["item_id", "item", "kind", "df_titles"]]
    lex.to_csv(out / "press_lexicon_v1.csv", index=False, lineterminator="\n")
    stop = df[(df.is_geo_name.astype(str) == "True") & (df.final_category != "") & (df.final_category != "place")]
    stop[["item_id", "item", "final_category", "geo_types"]].to_csv(out / "geo_stoplist_v1.csv", index=False, lineterminator="\n")
    res["report"].update(press_lexicon_v1_size=len(lex), geo_stoplist_v1_size=len(stop))
    (out / "agreement_report.json").write_text(json.dumps(res["report"], ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res["report"], ensure_ascii=False, indent=1))
    return res["report"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", type=Path, default=LAB / "data" / "interim" / "lexicon" / "press_lexicon_annotation_v1.csv")
    main(ap.parse_args().file)
