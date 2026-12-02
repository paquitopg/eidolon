"""EID-DATA-01 — Référentiel des noms de lieux (COG Insee 2026) pour l'indice « commune + presse ».

Entrée  : data/raw/cog/2026/*.csv + MANIFEST.json
Sorties : data/processed/cog/2026/geo_names.{csv,parquet}     une ligne par entité géographique
          data/processed/cog/2026/geo_variants.{csv,parquet}  une ligne par variante → entités
          reports/stats_geo_names_2026.json

Usage : .venv/bin/python -I scripts/11_build_geo_names.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

from cppap_lib.geo import compact, name_variants  # noqa: E402
from cppap_lib.normalize import folded_title  # noqa: E402

LAB = HERE.parent
GEO_VERSION = "geo-names-0.1.0"
SHORT_LEN = 4  # variantes de ≤ 4 caractères : risque élevé de coïncidence (gap, pin, son…)
TYPES = {"COM": "commune", "COMD": "commune_deleguee", "COMA": "commune_associee", "ARM": "arrondissement_municipal"}


def read(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def main(raw: Path = LAB / "data" / "raw" / "cog" / "2026", out_root: Path = LAB / "data") -> dict:
    man = json.loads((raw / "MANIFEST.json").read_text(encoding="utf-8"))
    prov = {"source": "COG Insee", "source_dataset_id": man["dataset_id"], "source_version": man["millesime"],
            "source_valid_from": man["validity_date"], "retrieved_at": man["retrieved_at"],
            "geo_version": GEO_VERSION}
    rows = []
    c = read(raw / "v_commune_2026.csv")
    for r in c.itertuples():
        rows.append({"geo_id": f"{TYPES[r.TYPECOM]}:{r.COM}", "geo_type": TYPES[r.TYPECOM], "code": r.COM,
                     "dep": r.DEP or None, "reg": r.REG or None, "parent_code": r.COMPARENT or None,
                     "libelle": r.LIBELLE, "nccenr": r.NCCENR, "is_current": True,
                     "source_file": "v_commune_2026.csv",
                     "sha256_file": man["files"]["v_commune_2026.csv"]["sha256"]})
    for r in read(raw / "v_departement_2026.csv").itertuples():
        rows.append({"geo_id": f"departement:{r.DEP}", "geo_type": "departement", "code": r.DEP, "dep": r.DEP,
                     "reg": r.REG, "parent_code": None, "libelle": r.LIBELLE, "nccenr": r.NCCENR,
                     "is_current": True, "source_file": "v_departement_2026.csv",
                     "sha256_file": man["files"]["v_departement_2026.csv"]["sha256"]})
    for r in read(raw / "v_region_2026.csv").itertuples():
        rows.append({"geo_id": f"region:{r.REG}", "geo_type": "region", "code": r.REG, "dep": None, "reg": r.REG,
                     "parent_code": None, "libelle": r.LIBELLE, "nccenr": r.NCCENR, "is_current": True,
                     "source_file": "v_region_2026.csv", "sha256_file": man["files"]["v_region_2026.csv"]["sha256"]})
    for r in read(raw / "v_commune_comer_2026.csv").itertuples():
        rows.append({"geo_id": f"commune_comer:{r.COM_COMER}", "geo_type": "commune_comer", "code": r.COM_COMER,
                     "dep": r.COMER, "reg": None, "parent_code": r.COMER, "libelle": r.LIBELLE, "nccenr": r.NCCENR,
                     "is_current": True, "source_file": "v_commune_comer_2026.csv",
                     "sha256_file": man["files"]["v_commune_comer_2026.csv"]["sha256"]})
    # Noms de communes disparus (fusions, renommages) : la presse locale garde souvent l'ancien nom.
    h = read(raw / "v_commune_depuis_1943.csv")
    current = {folded_title(x) for x in c["LIBELLE"]}
    old = h[(h.DATE_FIN != "") & (h.TYPECOM == "COM")]
    old = old[~old["LIBELLE"].map(folded_title).isin(current)].drop_duplicates(["COM", "LIBELLE"])
    for r in old.itertuples():
        rows.append({"geo_id": f"commune_historique:{r.COM}:{r.DATE_DEBUT}", "geo_type": "commune_historique",
                     "code": r.COM, "dep": None, "reg": None, "parent_code": None, "libelle": r.LIBELLE,
                     "nccenr": r.NCCENR, "is_current": False, "valid_from": r.DATE_DEBUT, "valid_to": r.DATE_FIN,
                     "source_file": "v_commune_depuis_1943.csv",
                     "sha256_file": man["files"]["v_commune_depuis_1943.csv"]["sha256"]})
    g = pd.DataFrame(rows)
    g["name_folded"] = g["libelle"].map(folded_title)
    g["name_compact"] = g["nccenr"].map(lambda s: compact(folded_title(s)))
    g["domain_variants"] = [name_variants(l, n) for l, n in zip(g.libelle, g.nccenr)]
    # Les arrondissements municipaux (« Marseille 1er Arrondissement ») ne servent pas à la recherche.
    g["use_for_matching"] = g["geo_type"] != "arrondissement_municipal"
    g["short_name"] = g["name_compact"].str.len() <= SHORT_LEN
    g["homonym_count"] = g.groupby("name_compact")["geo_id"].transform("size")
    for k, v in prov.items():
        g[k] = v
    g = g.sort_values("geo_id").reset_index(drop=True)

    # Table de recherche : variante → entités
    ex = g[g.use_for_matching][["geo_id", "geo_type", "is_current", "domain_variants"]].explode("domain_variants")
    ex = ex.rename(columns={"domain_variants": "variant"}).dropna()
    gv = ex.groupby("variant").agg(
        geo_ids=("geo_id", lambda s: sorted(set(s))),
        geo_types=("geo_type", lambda s: sorted(set(s))),
        any_current=("is_current", "any"),
    ).reset_index()
    gv["n_entities"] = gv["geo_ids"].map(len)
    gv["variant_len"] = gv["variant"].str.replace("-", "", regex=False).str.len()
    gv["short_variant"] = gv["variant_len"] <= SHORT_LEN
    gv["hyphenated"] = gv["variant"].str.contains("-", regex=False)
    gv["geo_version"] = GEO_VERSION
    gv = gv.sort_values("variant").reset_index(drop=True)

    out = out_root / "processed" / "cog" / "2026"
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, df in (("geo_names", g), ("geo_variants", gv)):
        df.to_parquet(out / f"{name}.parquet", index=False)
        csv = df.copy()
        for col in ("domain_variants", "geo_ids", "geo_types"):
            if col in csv:
                csv[col] = csv[col].map("|".join)
        csv.to_csv(out / f"{name}.csv", index=False, lineterminator="\n")
        files[name] = {"rows": len(df), "csv_sha256": hashlib.sha256((out / f"{name}.csv").read_bytes()).hexdigest()}
    stats = {
        "geo_version": GEO_VERSION, "rows_by_type": g["geo_type"].value_counts().to_dict(),
        "use_for_matching": int(g["use_for_matching"].sum()), "short_names": int(g["short_name"].sum()),
        "variants": len(gv), "variants_short": int(gv["short_variant"].sum()),
        "variants_ambiguous_n_entities_gt1": int((gv["n_entities"] > 1).sum()),
        "max_homonyms": int(g["homonym_count"].max()),
        "top_homonyms": g.drop_duplicates("name_compact").nlargest(10, "homonym_count")[["name_compact", "homonym_count"]].values.tolist(),
        "files": files, "provenance": prov,
    }
    if out_root == LAB / "data":
        (LAB / "reports").mkdir(exist_ok=True)
        (LAB / "reports" / "stats_geo_names_2026.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in stats.items() if k not in ("files", "provenance")}, ensure_ascii=False, indent=1, default=str))
    return stats


if __name__ == "__main__":
    main()
