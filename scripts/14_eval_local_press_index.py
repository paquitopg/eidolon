"""EID-DATA-01 — Évaluation de l'indice « commune + vocabulaire de presse » sur un ou plusieurs lots.

Ce script n'acquiert aucune donnée : il lit des fichiers de domaines déjà disponibles, par exemple
- `--builtin cppap` : domaines de médias CPPAP (vrais médias : mesure le déclenchement « attendu à tort ») ;
- des fichiers CSV/TXT fournis (listes Afnic quotidiennes, échantillon certstream, domaines RRN…)
  récupérés depuis le S3 de l'équipe (`--input fichier --set nom`).

Sorties : data/interim/local_press_index/<run_id>/{results.csv,results.parquet,summary.json}
Aucune métrique de « précision » n'est calculée sans vérité terrain : on rapporte des taux de
déclenchement par lot. L'indice est une piste, pas une preuve.

Usage :
  .venv/bin/python -I scripts/14_eval_local_press_index.py --builtin cppap
  .venv/bin/python -I scripts/14_eval_local_press_index.py --input 20261201_CREA_fr.txt --set afnic_2026-12-01
  options : --domain-col domain  --lexicon seed|data/interim/lexicon/press_lexicon_v1.csv
            --geo-stoplist data/interim/lexicon/geo_stoplist_v1.csv  --run-id NOM
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

from cppap_lib.local_press_index import INDEX_VERSION, assess_domain, load_resources, to_json_row  # noqa: E402

LAB = HERE.parent


def read_domains(path: Path, col: str) -> list[str]:
    if path.suffix in (".txt", ".lst"):
        # format Afnic : un nom par ligne, commentaires « # », fin « #EOF »
        return [l.strip() for l in path.read_text(encoding="utf-8", errors="replace").splitlines()
                if l.strip() and not l.startswith("#")]
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, dtype=str, keep_default_na=False)
    return [d for d in df[col].tolist() if d]


def summarise(df: pd.DataFrame) -> dict:
    sig = df[df.signal]
    flags = Counter(f for fl in df["flags"] for f in fl)
    return {
        "n": len(df), "parse_ok": int(df.parse_ok.sum()),
        "signal": int(df.signal.sum()), "signal_rate_pct": round(100 * df.signal.mean(), 2) if len(df) else None,
        "signal_strength": df.signal_strength.value_counts().to_dict(),
        "pattern": df.pattern.value_counts().to_dict(),
        "known_media_domain": int(df.known_media_domain.sum()),
        "signal_excluding_known_media": int((df.signal & ~df.known_media_domain).sum()),
        "flags": dict(sorted(flags.items(), key=lambda x: (-x[1], x[0]))),
        "top_places_in_signals": sig.place_match.value_counts().head(15).to_dict(),
        "top_press_terms_in_signals": sig.press_match.value_counts().head(15).to_dict(),
    }


def main(a) -> dict:
    res = load_resources(a.lexicon, a.geo_stoplist)
    sets: list[tuple[str, list[str]]] = []
    if a.builtin == "cppap":
        md_dir = sorted((LAB / "data" / "processed" / "cppap").iterdir())[-1]
        md = pd.read_parquet(md_dir / "media_domains.parquet")
        sets.append((f"cppap_media_{md_dir.name}", md.loc[md.use_as_domain_reference, "registrable_domain"].tolist()))
    for p in a.input or []:
        sets.append((a.set or Path(p).stem, read_domains(Path(p), a.domain_col)))
    if not sets:
        sys.exit("Aucun lot : utiliser --builtin cppap et/ou --input FICHIER")
    rows = []
    for name, doms in sets:
        for d in doms:
            r = assess_domain(d, res)
            r["set"] = name
            rows.append(r)
    df = pd.DataFrame(rows)
    run_id = a.run_id or "__".join(n for n, _ in sets) + f"__{res.lexicon_version}"
    out = LAB / "data" / "interim" / "local_press_index" / run_id
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "results.parquet", index=False)
    pd.DataFrame([to_json_row(r) for r in rows]).to_csv(out / "results.csv", index=False, lineterminator="\n")
    summary = {"run_id": run_id, "index_version": INDEX_VERSION, "lexicon_version": res.lexicon_version,
               "geo_version": res.geo_version, "geo_stoplist_size": len(res.geo_stoplist),
               "sets": {n: summarise(df[df.set == n]) for n, _ in sets},
               "note": "Taux de déclenchement par lot ; aucune précision calculée sans vérité terrain. "
                       "L'indice est une piste, pas une preuve."}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--builtin", choices=["cppap"])
    ap.add_argument("--input", action="append")
    ap.add_argument("--set")
    ap.add_argument("--domain-col", default="domain")
    ap.add_argument("--lexicon", default="seed")
    ap.add_argument("--geo-stoplist")
    ap.add_argument("--run-id")
    main(ap.parse_args())
