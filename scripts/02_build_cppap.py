"""EID-DATA-01 — Nettoyage, normalisation et structuration du référentiel CPPAP.

Entrée  : data/raw/cppap/<version>/cppap_minimized.csv (+ MANIFEST.json), PSL figée.
Sorties : data/processed/cppap/<version>/{cppap_clean, media_reference, media_domain_links,
          hard_negative_candidates}.{csv,parquet}
          data/interim/cppap/<version>/parse_issues.csv
          reports/stats_before_after_<version>.json

Aucune ligne n'est supprimée ; aucune URL ni aucun domaine n'est deviné ; aucun label négatif
n'est attribué (tous les candidats sont `candidate_unverified`).

Usage : .venv/bin/python -I scripts/02_build_cppap.py [--raw DIR] [--psl DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # nécessaire en mode isolé (-I)

import pandas as pd  # noqa: E402

from cppap_lib import PIPELINE_VERSION  # noqa: E402
from cppap_lib.normalize import folded_title, normalize_title, title_core  # noqa: E402
from cppap_lib.psl import PublicSuffixList  # noqa: E402
from cppap_lib.urls import parse_url  # noqa: E402

LAB = HERE.parent
STALE_YEARS = 2  # seuil provisoire (décision D6 en attente) → `needs_review`, jamais exclusion
DATE_COLS = ["date_depot_derniere_demande", "date_expiration_inscription", "date_derniere_decision"]
BOOL_COLS = ["regime_derogatoire", "ajl"]
LIST_COLS = {"url_issues", "qualification", "hostnames", "media_ids", "title_cluster_ids",
             "eligibility_reasons", "folded_titles", "review_priority_reasons", "sld_tokens", "title_kinds"}


def latest_dir(parent: Path) -> Path:
    dirs = sorted(p for p in parent.iterdir() if p.is_dir())
    if not dirs:
        sys.exit(f"Aucun snapshot dans {parent}")
    return dirs[-1]


def sha1_12(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def write_outputs(df: pd.DataFrame, out_dir: Path, name: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_dir / f"{name}.parquet", index=False)
    csv_df = df.copy()
    for c in csv_df.columns:
        if c in LIST_COLS:
            csv_df[c] = csv_df[c].map(lambda v: "|".join(v) if isinstance(v, list) else v)
    csv_df.to_csv(out_dir / f"{name}.csv", index=False, sep=",", encoding="utf-8", lineterminator="\n")
    return {
        "rows": len(df), "columns": len(df.columns),
        "csv_sha256": hashlib.sha256((out_dir / f"{name}.csv").read_bytes()).hexdigest(),
        "parquet_sha256": hashlib.sha256((out_dir / f"{name}.parquet").read_bytes()).hexdigest(),
    }


def main(raw_dir: Path, psl_dir: Path, out_root: Path, stats_path: Path | None) -> dict:
    raw_manifest = json.loads((raw_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    psl_manifest = json.loads((psl_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    psl = PublicSuffixList(psl_dir / "public_suffix_list.dat")
    version_tag = raw_dir.name
    source_version = raw_manifest["source_version"]
    snapshot_date = pd.Timestamp(source_version[:10])

    prov = {
        "source": "CPPAP",
        "source_dataset_id": raw_manifest["dataset_id"],
        "source_resource_id": raw_manifest["resource_id"],
        "source_version": source_version,
        "source_sha256": raw_manifest["original_file"]["sha256"],
        "source_available_at": source_version,
        "retrieved_at": raw_manifest["retrieved_at"],
        "pipeline_version": PIPELINE_VERSION,
        "psl_version": psl_manifest["version_label"],
    }

    raw = pd.read_csv(raw_dir / "cppap_minimized.csv", sep=";", dtype=str, keep_default_na=False)
    stats: dict = {"version": source_version, "before": {
        "rows": len(raw), "columns": len(raw.columns),
        "url_spel_nonempty": int((raw.url_spel.str.strip() != "").sum()),
        "exact_duplicate_rows": int(raw.duplicated().sum()),
    }}

    # ---------- cppap_clean : typage + normalisation, une ligne par enregistrement source ----------
    df = raw.copy()
    df.insert(0, "source_row", range(1, len(df) + 1))  # n° de ligne de données dans le CSV source
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].str.strip().replace("", None)
    for c in DATE_COLS:
        df[c] = pd.to_datetime(df[c], format="%Y-%m-%d", errors="raise").dt.date
    for c in BOOL_COLS:
        df[c] = df[c].map({"Oui": True, "Non": False, None: None}).astype("boolean")
    df["qualification"] = df["qualification"].map(lambda v: v.split("/") if v else [])

    # media_id
    def make_id(row) -> str:
        if row.numero_cppap:
            return f"cppap:{row.numero_cppap}"
        key = f"{row.type_de_presse}|{raw.at[row.Index, 'nom_du_titre_de_presse']}|{raw.at[row.Index, 'url_spel']}"
        return f"cppap-nonum:{sha1_12(key)}"
    ids = [make_id(r) for r in df.itertuples()]
    if len(set(ids)) != len(ids):
        seen: dict[str, int] = {}
        for i, x in enumerate(ids):
            seen[x] = seen.get(x, 0) + 1
            if seen[x] > 1:
                ids[i] = f"{x}-{seen[x]}"
    df.insert(1, "media_id", ids)

    df["original_title"] = raw["nom_du_titre_de_presse"]
    df["normalized_title"] = raw["nom_du_titre_de_presse"].map(normalize_title)
    df["folded_title"] = raw["nom_du_titre_de_presse"].map(folded_title)
    df["title_core"] = raw["nom_du_titre_de_presse"].map(title_core)
    df["title_contains_url"] = raw["nom_du_titre_de_presse"].str.contains(r"https?://|www\.", case=False, regex=True)
    # title_kind : pour la plupart des SPEL, le « titre » est le nom de domaine lui-même.
    dl = re.compile(r"^(?:www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)/?$")

    def kind(folded: str, has_url: bool) -> str:
        if has_url:
            return "url"
        m = dl.match(folded)
        if m and psl.public_suffix(m.group(1))[1] is not None and psl.registrable_domain(m.group(1)):
            return "domain_like"
        return "name"
    df["title_kind"] = [kind(f, "://" in f) for f in df["folded_title"]]
    df["title_cluster_id"] = "tc:" + df["folded_title"].map(sha1_12)
    df["title_cluster_size"] = df.groupby("title_cluster_id")["media_id"].transform("size")

    parsed = pd.DataFrame([parse_url(v if v != "" else None, psl) for v in raw["url_spel"]])
    df = pd.concat([df.reset_index(drop=True), parsed.reset_index(drop=True)], axis=1)
    df["publication_type"] = df["type_de_presse"].map({"Publication imprimée": "print", "Service de presse en ligne": "online"})
    df["registration_status"] = df["statut_inscription"].map({"Inscrit": "registered", "Non Inscrit": "not_registered"})
    for k, v in prov.items():
        df[k] = v
    assert df["publication_type"].notna().all() and df["registration_status"].notna().all()
    df = df.sort_values("media_id", kind="stable").reset_index(drop=True)

    # ---------- media_reference ----------
    mr_cols = [
        "media_id", "original_title", "normalized_title", "folded_title", "title_core",
        "title_kind", "title_cluster_id", "title_cluster_size", "title_contains_url",
        "original_url", "url_parse_status", "url_issues", "service_kind", "hostname", "hostname_unicode",
        "registrable_domain", "public_suffix", "tld", "platform_hosted", "domain_identifies_media",
        "publication_type", "registration_status", "demande_en_cours", "qualification",
        "date_derniere_decision", "date_expiration_inscription", "departement", *prov.keys(),
    ]
    media_reference = df[mr_cols].rename(columns={
        "demande_en_cours": "pending_request", "date_derniere_decision": "last_decision_date",
        "date_expiration_inscription": "expiration_date",
    })

    # ---------- media_domain_links ----------
    has_host = df["url_parse_status"].isin(["ok", "ok_with_fixes"])
    links = df.loc[has_host, ["media_id", "hostname", "hostname_unicode", "registrable_domain", "public_suffix",
                              "psl_section", "tld", "url_path", "platform_hosted", "domain_identifies_media",
                              "publication_type", "registration_status", "date_expiration_inscription",
                              *prov.keys()]].copy()
    links.insert(1, "link_source", "url_spel")
    links["path_significant"] = df.loc[has_host, "url_issues"].map(lambda l: "path_significant" in l).values
    links = links.sort_values(["registrable_domain", "hostname", "media_id"]).reset_index(drop=True)

    # ---------- hard_negative_candidates (un domaine enregistrable par ligne) ----------
    rows = []
    for rd, g in links.groupby("registrable_domain", sort=True):
        sub = df[df["media_id"].isin(g["media_id"])]
        exp = pd.to_datetime(sub["date_expiration_inscription"])
        latest_exp = exp.max()
        any_reg = bool((sub["registration_status"] == "registered").any())
        years_since = None if pd.isna(latest_exp) else round((snapshot_date - latest_exp).days / 365.25, 2)
        clusters = sorted(sub["title_cluster_id"].unique())
        reasons = []
        platform = bool(g["platform_hosted"].any())
        if platform:
            eligibility, reasons = "excluded", ["platform_hosted"]
        else:
            if g["path_significant"].any():
                reasons.append("identity_via_path")
            if len(clusters) > 1:
                reasons.append("shared_domain_multiple_titles")
            eligibility = "needs_review" if reasons else "eligible"
        # D6 (validée le 2026-12-01) : le seuil d'ancienneté sert UNIQUEMENT à prioriser la revue.
        stale = (not platform) and (not any_reg) and years_since is not None and years_since > STALE_YEARS
        review_priority = "high" if stale else "normal"
        try:
            import idna
            rd_unicode = idna.decode(rd)
        except Exception:
            rd_unicode = rd
        rows.append({
            "candidate_id": f"hnc:{rd}", "registrable_domain": rd, "registrable_domain_unicode": rd_unicode,
            "public_suffix": g["public_suffix"].iloc[0], "tld": g["tld"].iloc[0],
            "hostnames": sorted(g["hostname"].unique()), "media_ids": sorted(g["media_id"].unique()),
            "folded_titles": sorted(sub["folded_title"].unique()), "title_cluster_ids": clusters,
            "n_records": len(sub), "n_distinct_titles": len(clusters),
            "n_registered": int((sub["registration_status"] == "registered").sum()),
            "any_registered_at_snapshot": any_reg,
            "latest_expiration_date": None if pd.isna(latest_exp) else latest_exp.date(),
            "years_since_latest_expiration": years_since,
            "any_pending_request": bool(sub["demande_en_cours"].notna().any()),
            "platform_hosted": platform,
            "eligibility": eligibility, "eligibility_reasons": reasons,
            "review_priority": review_priority,
            "review_priority_reasons": [f"stale_registration_gt_{STALE_YEARS}y"] if stale else [],
            "candidate_status": "candidate_unverified",
            "validation_method": None, "validated_by": None, "validated_at": None, "validation_evidence": None,
            "benchmark_conflict": None,  # non calculé : jeux positifs (RRN) hors périmètre de cette phase
            **prov,
        })
    hnc = pd.DataFrame(rows)
    if len(hnc):
        for c in ["validation_method", "validated_by", "validated_at", "validation_evidence"]:
            hnc[c] = hnc[c].astype("string")
        hnc["benchmark_conflict"] = hnc["benchmark_conflict"].astype("boolean")

    # ---------- media_domains : famille « références de domaines » (N1) ----------
    # Un domaine enregistrable par ligne ; sert à la comparaison domaine ↔ domaine et à
    # l'exclusion des médias connus lors de l'échantillonnage de négatifs (pas un label).
    md = hnc[["registrable_domain", "registrable_domain_unicode", "public_suffix", "tld", "hostnames",
              "media_ids", "folded_titles", "n_records", "n_distinct_titles", "n_registered",
              "any_registered_at_snapshot", "latest_expiration_date", "years_since_latest_expiration",
              "platform_hosted"]].copy()
    md.insert(0, "domain_ref_id", "dom:" + md["registrable_domain"])
    md.insert(3, "sld_label", [rd[: -(len(s) + 1)] for rd, s in zip(md.registrable_domain, md.public_suffix)])
    md.insert(4, "sld_compact", md["sld_label"].str.replace(r"[^a-z0-9]", "", regex=True))
    md.insert(5, "sld_tokens", md["sld_label"].map(lambda s: [t for t in re.split(r"[^a-z0-9]+|(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", s) if t]))
    ident = links.groupby("registrable_domain")["domain_identifies_media"].any()
    via_path = links.groupby("registrable_domain")["path_significant"].any()
    tk = df[df["media_id"].isin(links["media_id"])].groupby("registrable_domain")["title_kind"].agg(lambda s: sorted(set(s)))
    md["domain_identifies_media"] = md["registrable_domain"].map(ident).astype(bool)
    md["identity_via_path"] = md["registrable_domain"].map(via_path).astype(bool)
    md["title_kinds"] = md["registrable_domain"].map(tk)
    md["reference_family"] = "domain"
    md["use_as_domain_reference"] = ~md["platform_hosted"]
    for k, v in prov.items():
        md[k] = v
    md = md.sort_values("registrable_domain").reset_index(drop=True)

    # ---------- D6 : réconciliation « 868 enregistrements » ↔ « 766 domaines » ----------
    snap_ts = snapshot_date
    exp_all = pd.to_datetime(df["date_expiration_inscription"])
    stale_rec = (df["publication_type"] == "online") & (df["registration_status"] == "not_registered") & \
                (((snap_ts - exp_all).dt.days / 365.25) > STALE_YEARS)
    s = df[stale_rec]
    s_ok = s[s["url_parse_status"].isin(["ok", "ok_with_fixes"])]
    s_doms = set(s_ok["registrable_domain"])
    h_idx = hnc.set_index("registrable_domain")
    doms_platform = {d for d in s_doms if h_idx.at[d, "platform_hosted"]}
    doms_other_registered = {d for d in s_doms - doms_platform if h_idx.at[d, "any_registered_at_snapshot"]}
    doms_other_recent = {d for d in s_doms - doms_platform - doms_other_registered
                         if not (h_idx.at[d, "years_since_latest_expiration"] > STALE_YEARS)}
    d6 = {
        "stale_spel_records": int(len(s)),
        "minus_records_without_parsable_url": {
            "not_a_url": int((s["url_parse_status"] == "not_a_url").sum()),
            "missing": int((s["url_parse_status"] == "missing").sum()),
            "invalid": int((s["url_parse_status"] == "invalid").sum()),
        },
        "stale_records_with_domain": int(len(s_ok)),
        "distinct_domains_of_those_records": len(s_doms),
        "records_collapsed_by_shared_domains": int(len(s_ok) - len(s_doms)),
        "minus_domains_platform": len(doms_platform),
        "minus_domains_with_another_registered_record": len(doms_other_registered),
        "minus_domains_with_another_recent_expiration": len(doms_other_recent),
        "high_priority_domains": int((hnc["review_priority"] == "high").sum()) if len(hnc) else 0,
    }
    d6["check_balance"] = d6["distinct_domains_of_those_records"] - d6["minus_domains_platform"] - \
        d6["minus_domains_with_another_registered_record"] - d6["minus_domains_with_another_recent_expiration"] \
        == d6["high_priority_domains"]

    # ---------- cppap_clean : colonnes finales ----------
    clean_cols = ["source_row", "media_id", "numero_cppap", "type_de_presse", "publication_type",
                  "nom_du_titre_de_presse", "normalized_title", "folded_title", "title_core", "title_cluster_id",
                  "title_cluster_size", "title_contains_url", "title_kind", "statut_inscription", "registration_status",
                  "demande_en_cours", "date_depot_derniere_demande", "date_expiration_inscription",
                  "date_derniere_decision", "qualification", "regime_derogatoire", "ajl", "forme_juridique",
                  "departement", "categorie_publication", "sous_categorie_publication",
                  "url_spel", "url_parse_status", "url_issues", "service_kind", "scheme", "hostname",
                  "hostname_unicode", "url_path", "public_suffix", "psl_section", "registrable_domain", "tld",
                  "platform_hosted", "domain_identifies_media", *prov.keys()]
    df["url_spel"] = df["original_url"]
    clean = df[clean_cols]

    # ---------- écriture ----------
    out_dir = out_root / "processed" / "cppap" / version_tag
    files = {name: write_outputs(d, out_dir, name) for name, d in [
        ("cppap_clean", clean), ("media_reference", media_reference),
        ("media_domain_links", links), ("media_domains", md), ("hard_negative_candidates", hnc)]}

    issues = df.loc[df["url_issues"].map(len) > 0, ["media_id", "url_spel", "url_parse_status", "url_issues"]].copy()
    t_issue = df.loc[df["title_contains_url"], ["media_id", "nom_du_titre_de_presse"]].copy()
    issues = pd.concat([
        issues.assign(field="url_spel", original_value=issues["url_spel"],
                      issues=issues["url_issues"].map("|".join))[["media_id", "field", "original_value", "url_parse_status", "issues"]],
        t_issue.assign(field="nom_du_titre_de_presse", original_value=t_issue["nom_du_titre_de_presse"],
                       url_parse_status=None, issues="title_contains_url_not_used")[["media_id", "field", "original_value", "url_parse_status", "issues"]],
    ]).sort_values(["field", "media_id"])
    interim = out_root / "interim" / "cppap" / version_tag
    interim.mkdir(parents=True, exist_ok=True)
    issues.to_csv(interim / "parse_issues.csv", index=False, lineterminator="\n")

    # ---------- statistiques après traitement ----------
    ok = df["url_parse_status"].isin(["ok", "ok_with_fixes"])
    from collections import Counter
    issue_counts = Counter(i for l in df["url_issues"] for i in l)
    stats["after"] = {
        "cppap_clean_rows": len(clean), "media_reference_rows": len(media_reference),
        "rows_dropped": len(raw) - len(clean),
        "media_ids_unique": int(df["media_id"].is_unique),
        "media_ids_without_numero": int(df["media_id"].str.startswith("cppap-nonum:").sum()),
        "url_parse_status": df["url_parse_status"].value_counts().to_dict(),
        "url_issues": dict(sorted(issue_counts.items())),
        "service_kind_not_a_url": df.loc[df["url_parse_status"] == "not_a_url", "service_kind"].value_counts().to_dict(),
        "parsed_urls": int(ok.sum()),
        "unique_hostnames": int(df.loc[ok, "hostname"].nunique()),
        "unique_registrable_domains": int(df.loc[ok, "registrable_domain"].nunique()),
        "unique_registrable_domains_identifying_media": int(df.loc[ok & df["domain_identifies_media"], "registrable_domain"].nunique()),
        "unique_tlds": int(df.loc[ok, "tld"].nunique()),
        "title_clusters": int(df["title_cluster_id"].nunique()),
        "title_clusters_size_gt1": int((df.groupby("title_cluster_id").size() > 1).sum()),
        "records_in_multi_clusters": int((df["title_cluster_size"] > 1).sum()),
        "titles_containing_url": int(df["title_contains_url"].sum()),
        "title_kind_by_type": {f"{t}|{k}": int(n) for (t, k), n in df.groupby(["publication_type", "title_kind"]).size().items()},
        "media_domain_links_rows": len(links),
        "hard_negative_candidates_rows": len(hnc),
        "hnc_eligibility": hnc["eligibility"].value_counts().to_dict() if len(hnc) else {},
        "hnc_candidate_status": hnc["candidate_status"].value_counts().to_dict() if len(hnc) else {},
        "hnc_review_priority": hnc["review_priority"].value_counts().to_dict() if len(hnc) else {},
        "media_domains_rows": len(md),
        "media_domains_use_as_domain_reference": int(md["use_as_domain_reference"].sum()),
        "d6_reconciliation": d6,
    }
    stats["provenance"] = prov
    stats["files"] = {k: {**v, "path": str((out_dir / k).relative_to(out_root.parent)) + ".{csv,parquet}"} for k, v in files.items()}
    if stats_path:
        stats_path.parent.mkdir(parents=True, exist_ok=True)
        stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(stats["after"], ensure_ascii=False, indent=1, default=str))
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=None)
    ap.add_argument("--psl", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=LAB / "data", help="racine de sortie (défaut : data/)")
    ap.add_argument("--no-stats", action="store_true")
    a = ap.parse_args()
    raw_dir = a.raw or latest_dir(LAB / "data" / "raw" / "cppap")
    psl_dir = a.psl or latest_dir(LAB / "data" / "reference" / "psl")
    stats_path = None if a.no_stats else LAB / "reports" / f"stats_before_after_{raw_dir.name}.json"
    main(raw_dir, psl_dir, a.out, stats_path)
