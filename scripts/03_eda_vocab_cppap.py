"""EID-DATA-01 — Analyse exploratoire CPPAP et étude d'un vocabulaire journalistique.

Entrée  : data/processed/cppap/<version>/*.parquet
Sorties : reports/EDA_CPPAP_<version>.md, reports/eda_cppap_<version>.json
          data/interim/cppap/<version>/vocabulary/{title_unigrams,title_bigrams,seed_lexicon_coverage}.csv

Le vocabulaire est un résultat **exploratoire** (review_status = to_review) : il ne constitue ni
une liste validée ni un label.

Usage : .venv/bin/python -I scripts/03_eda_vocab_cppap.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

from cppap_lib.lexicon import SEED_PRESS_LEXICON_V0  # noqa: E402
from cppap_lib.normalize import tokens  # noqa: E402

LAB = HERE.parent

# Mots-outils FR/EN (liste a priori, fermée, documentée) — exclus du vocabulaire.
STOPWORDS = set("""
a au aux avec ce ces dans de des du en et l la le les leur leurs ou par pour sur un une d s n qu que qui
y est son sa ses mon ma mes ton ta tes notre nos votre vos se ne pas plus a the of and for in on to an at by
with from &
""".split())
# Lexique a priori de mots de « genre de presse » : voir cppap_lib/lexicon.py (source unique).
SEED_PRESS_LEXICON = list(SEED_PRESS_LEXICON_V0)


def md_table(df: pd.DataFrame, max_rows: int = 30) -> str:
    df = df.head(max_rows)
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r.values) + " |")
    return "\n".join(lines)


def vc(s: pd.Series, name: str, total: int | None = None) -> pd.DataFrame:
    out = s.value_counts(dropna=False).rename_axis(name).reset_index(name="n")
    out[name] = out[name].fillna("∅ (manquant)")
    total = total or len(s)
    out["%"] = (100 * out["n"] / total).round(1)
    return out


def sld_label(rd: str, suffix: str) -> str:
    return rd[: -(len(suffix) + 1)] if rd and suffix and rd.endswith("." + suffix) else rd


def compact(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s or "")


def main() -> None:
    pdir = sorted((LAB / "data" / "processed" / "cppap").iterdir())[-1]
    tag = pdir.name
    clean = pd.read_parquet(pdir / "cppap_clean.parquet")
    mr = pd.read_parquet(pdir / "media_reference.parquet")
    links = pd.read_parquet(pdir / "media_domain_links.parquet")
    hnc = pd.read_parquet(pdir / "hard_negative_candidates.parquet")
    stats = json.loads((LAB / "reports" / f"stats_before_after_{tag}.json").read_text())
    res: dict = {"version": stats["version"]}
    S: list[str] = []  # sections markdown

    # ---- 1. Volumes, statuts ----
    ct = pd.crosstab(clean["type_de_presse"], clean["statut_inscription"], margins=True, margins_name="Total")
    res["type_x_status"] = ct.to_dict()
    S.append("## 1. Volumes et statuts\n\n" + md_table(ct.reset_index()))
    spel = clean[clean.publication_type == "online"]
    S.append("\nSPEL — statut de l'URL :\n\n" + md_table(vc(spel["url_parse_status"], "url_parse_status")))
    S.append("\n`demande_en_cours` (toutes lignes) :\n\n" + md_table(vc(clean["demande_en_cours"], "demande_en_cours")))

    # ---- 2. Temporalité ----
    dec = pd.to_datetime(clean["date_derniere_decision"])
    exp = pd.to_datetime(clean["date_expiration_inscription"])
    by_year = pd.DataFrame({
        "decision_year": dec.dt.year.value_counts().sort_index(),
    }).rename_axis("annee").reset_index()
    res["decision_year"] = {int(k): int(v) for k, v in dec.dt.year.value_counts().sort_index().items()}
    snap = pd.Timestamp(stats["version"][:10])
    reg = clean[clean.registration_status == "registered"]
    notreg = clean[clean.registration_status == "not_registered"]
    exp_nr = pd.to_datetime(notreg["date_expiration_inscription"])
    tmp = {
        "decision_min": str(dec.min().date()), "decision_max": str(dec.max().date()),
        "expiration_min": str(exp.min().date()), "expiration_max": str(exp.max().date()),
        "registered_with_past_expiration": int((pd.to_datetime(reg["date_expiration_inscription"]) < snap).sum()),
        "not_registered_with_future_expiration": int((exp_nr >= snap).sum()),
        "not_registered_without_dates": int(exp_nr.isna().sum()),
    }
    res["temporal"] = tmp
    spel_exp = pd.to_datetime(spel.loc[spel.registration_status == "not_registered", "date_expiration_inscription"])
    yrs = ((snap - spel_exp).dt.days / 365.25)
    bins = pd.cut(yrs, [-1e9, 0, 1, 2, 5, 10, 1e9], labels=["futur", "≤1 an", "1–2 ans", "2–5 ans", "5–10 ans", ">10 ans"])
    res["spel_not_registered_years_since_expiration"] = bins.value_counts().sort_index().to_dict()
    S.append("## 2. Temporalité\n\n" + "\n".join(f"- `{k}` : {v}" for k, v in tmp.items()))
    S.append("\nDécisions par décennie : " + ", ".join(
        f"{int(d)}s : {n}" for d, n in (dec.dt.year // 10 * 10).value_counts().sort_index().items()))
    S.append("\n\nSPEL non inscrits — ancienneté de l'échéance (au snapshot) :\n\n" +
             md_table(bins.value_counts().sort_index().rename_axis("anciennete").reset_index(name="n")))

    # ---- 3. URL, hostnames, domaines ----
    ok = clean[clean.url_parse_status.isin(["ok", "ok_with_fixes"])]
    issues = Counter(i for l in clean["url_issues"] for i in l)
    S.append("## 3. URL, hostnames, domaines\n\n" + md_table(pd.DataFrame(sorted(issues.items(), key=lambda x: -x[1]), columns=["url_issue", "n"])))
    sub_kind = ok.apply(lambda r: "apex" if r.hostname == r.registrable_domain else ("www" if r.hostname == "www." + r.registrable_domain else "autre sous-domaine"), axis=1)
    res["host_kind"] = sub_kind.value_counts().to_dict()
    S.append("\nForme du hostname : " + ", ".join(f"{k} {v}" for k, v in sub_kind.value_counts().items()))
    S.append("\n\nSuffixes publics (domaines enregistrables uniques) :\n\n" + md_table(vc(hnc["public_suffix"], "public_suffix"), 20))
    res["public_suffix"] = hnc["public_suffix"].value_counts().to_dict()
    S.append(f"\nDomaines IDN : {int(hnc.registrable_domain.str.contains('xn--').sum())} ; "
             f"hostnames hors `.fr`/`.com` : {int((~hnc.public_suffix.isin(['fr', 'com'])).sum())} domaines.")

    # ---- 4. Relations titres ↔ hostnames ↔ domaines ----
    per_dom = links.groupby("registrable_domain")["media_id"].nunique()
    per_cluster = links.merge(mr[["media_id", "title_cluster_id"]], on="media_id").groupby("title_cluster_id")["registrable_domain"].nunique()
    rel = {
        "records_with_domain": int(links.media_id.nunique()),
        "domains": int(per_dom.size), "domains_1_record": int((per_dom == 1).sum()),
        "domains_multi_records": int((per_dom > 1).sum()), "max_records_per_domain": int(per_dom.max()),
        "title_clusters_with_domain": int(per_cluster.size),
        "title_clusters_multi_domains": int((per_cluster > 1).sum()),
        "hosts_shared_by_records": int((links.groupby("hostname").media_id.nunique() > 1).sum()),
    }
    res["relations"] = rel
    S.append("## 4. Relations titres ↔ hostnames ↔ domaines\n\n" + "\n".join(f"- `{k}` : {v}" for k, v in rel.items()))
    top_dom = hnc.sort_values(["n_records", "registrable_domain"], ascending=[False, True])[["registrable_domain", "n_records", "n_distinct_titles", "eligibility"]]
    S.append("\n\nDomaines portant plusieurs enregistrements :\n\n" + md_table(top_dom[top_dom.n_records > 1], 25))

    # Nature du champ titre : nom ou nom de domaine
    tk = pd.crosstab(clean["publication_type"], clean["title_kind"], margins=True, margins_name="Total")
    res["title_kind"] = tk.to_dict()
    S.append("\n\nNature du champ `nom_du_titre_de_presse` (`title_kind`) :\n\n" + md_table(tk.reset_index()))
    ok_dl = ok[ok.title_kind == "domain_like"]
    strip = ok_dl.folded_title.str.replace(r"^www\.", "", regex=True).str.rstrip("/")
    res["domain_like_title_matches"] = {
        "n": len(ok_dl),
        "equals_hostname_without_www": int((strip == ok_dl.hostname.str.replace(r"^www\.", "", regex=True)).sum()),
        "equals_registrable_domain": int((strip == ok_dl.registrable_domain).sum()),
    }
    S.append("\nSPEL à titre `domain_like` avec URL : " + ", ".join(f"{k} {v}" for k, v in res["domain_like_title_matches"].items()))

    # Alignement lexical titre ↔ domaine, seulement quand le titre est un vrai nom
    al = ok[ok.title_kind == "name"].copy()
    al["sld"] = [compact(sld_label(r, s)) for r, s in zip(al.registrable_domain, al.public_suffix)]
    al["t_compact"] = al["title_core"].map(compact)
    al["t_full"] = al["folded_title"].map(compact)

    def align(r) -> str:
        if not r.sld:
            return "n/a"
        if r.sld in (r.t_compact, r.t_full):
            return "identique"
        if r.sld in r.t_full or r.t_compact in r.sld:
            return "inclusion"
        return "similaire (≥0,6)" if SequenceMatcher(None, r.sld, r.t_full).ratio() >= 0.6 else "différent"
    al["alignment"] = al.apply(align, axis=1)
    res["title_domain_alignment"] = al["alignment"].value_counts().to_dict()
    S.append("\n\nAlignement titre (de type `name`) ↔ label du domaine (sans suffixe, alphanumérique) :\n\n" + md_table(vc(al["alignment"], "alignement")))
    S.append("\n\nExemples :\n\n" + md_table(al[["folded_title", "registrable_domain", "alignment"]].sort_values("alignment"), 20))

    # ---- 5. Doublons sémantiques ----
    multi = clean[clean.title_cluster_size > 1]
    g = multi.groupby("title_cluster_id")
    kinds = g["publication_type"].agg(lambda s: "print+online" if s.nunique() > 1 else f"{s.iloc[0]} seulement")
    dup = {
        "exact_duplicate_rows_source": stats["before"]["exact_duplicate_rows"],
        "title_clusters_gt1": int(kinds.size), "records_in_those_clusters": int(len(multi)),
        "max_cluster_size": int(clean.title_cluster_size.max()),
        **{f"clusters_{k}": int(v) for k, v in kinds.value_counts().items()},
        "clusters_mixed_status": int((g["registration_status"].nunique() > 1).sum()),
    }
    res["semantic_duplicates"] = dup
    S.append("## 5. Doublons\n\n" + "\n".join(f"- `{k}` : {v}" for k, v in dup.items()))
    big = clean.groupby("folded_title").size().sort_values(ascending=False).head(10)
    S.append("\n\nTitres pliés les plus répétés :\n\n" + md_table(big.rename_axis("folded_title").reset_index(name="n")))

    # ---- 6. Qualification / catégories / départements ----
    q = Counter(x for l in clean["qualification"] for x in l)
    S.append("## 6. Qualifications, catégories, départements\n\n" + md_table(pd.DataFrame(sorted(q.items(), key=lambda x: (-x[1], x[0])), columns=["qualification", "n"])))
    S.append("\n\nCatégorie (toutes lignes) :\n\n" + md_table(vc(clean["categorie_publication"], "categorie_publication")))
    S.append(f"\n\nDépartements : {clean.departement.nunique()} valeurs, {int(clean.departement.isna().sum())} manquants ; "
             f"SPEL avec département : {int(spel.departement.notna().sum())}/{len(spel)}.")

    # ---- 7. Vocabulaire journalistique ----
    # Seuls les titres de type `name` (les titres-domaines ne sont pas segmentables en mots).
    titles = clean[clean.title_kind == "name"].drop_duplicates("title_cluster_id")[["folded_title", "publication_type", "qualification", "title_cluster_id"]]
    titles = titles.assign(toks=titles.folded_title.map(lambda t: [w for w in tokens(t) if w not in STOPWORDS and not w.isdigit() and len(w) > 1]))
    n_t = len(titles)
    df_all = Counter(w for ts in titles.toks for w in set(ts))
    df_online = Counter(w for ts in titles[titles.publication_type == "online"].toks for w in set(ts))
    ipg_mask = titles.qualification.map(lambda l: "IPG" in l)
    df_ipg = Counter(w for ts in titles[ipg_mask].toks for w in set(ts))
    n_on, n_ipg = int((titles.publication_type == "online").sum()), int(ipg_mask.sum())

    # labels de domaines des SPEL (identifiant le média), pour mesurer la présence des termes dans les domaines
    dom = hnc[hnc.eligibility != "excluded"]
    dom_labels = [compact(sld_label(r, s)) for r, s in zip(dom.registrable_domain, dom.public_suffix)]
    dom_tokens = [set(re.split(r"[^a-z0-9]+", sld_label(r, s))) for r, s in zip(dom.registrable_domain, dom.public_suffix)]

    def in_domains(w: str) -> tuple[int, int]:
        tok = sum(1 for ts in dom_tokens if w in ts)
        sub = sum(1 for lab in dom_labels if w in lab) if len(w) >= 4 else tok
        return tok, sub

    rows = []
    # tri déterministe : fréquence décroissante puis ordre alphabétique (l'ordre des égalités
    # de Counter.most_common dépend du hachage des chaînes, aléatoire d'un processus à l'autre)
    for w, n in sorted(df_all.items(), key=lambda x: (-x[1], x[0])):
        if n < 5:
            break
        tok, sub = in_domains(w)
        rows.append({"term": w, "df_titles": n, "share_titles_pct": round(100 * n / n_t, 2),
                     "df_online_titles": df_online.get(w, 0), "df_ipg_titles": df_ipg.get(w, 0),
                     "ipg_lift": round((df_ipg.get(w, 0) / n_ipg) / (n / n_t), 2) if n_ipg else None,
                     "domains_token_match": tok, "domains_substring_match": sub,
                     "in_seed_lexicon": w in SEED_PRESS_LEXICON, "review_status": "to_review"})
    uni = pd.DataFrame(rows)
    bi = Counter()
    for ts in titles.folded_title.map(lambda t: [w for w in tokens(t) if not w.isdigit()]):
        bi.update({f"{a} {b}" for a, b in zip(ts, ts[1:])})
    bigrams = pd.DataFrame([{"bigram": k, "df_titles": v, "review_status": "to_review"} for k, v in sorted(bi.items(), key=lambda x: (-x[1], x[0])) if v >= 10])

    seed_rows = []
    for w in SEED_PRESS_LEXICON:
        tok, sub = in_domains(w)
        rank = int(uni.index[uni.term == w][0]) + 1 if (uni.term == w).any() else None
        seed_rows.append({"term": w, "df_titles": df_all.get(w, 0), "rank_in_titles": rank,
                          "domains_token_match": tok, "domains_substring_match": sub})
    seed = pd.DataFrame(seed_rows).sort_values("df_titles", ascending=False)
    seed_set = set(SEED_PRESS_LEXICON)
    cov_titles = titles.toks.map(lambda ts: bool(seed_set & set(ts))).mean()
    cov_online = titles[titles.publication_type == "online"].toks.map(lambda ts: bool(seed_set & set(ts))).mean()
    long_seed = [w for w in SEED_PRESS_LEXICON if len(w) >= 4]
    cov_dom_tok = sum(1 for ts in dom_tokens if seed_set & ts) / len(dom_tokens)
    cov_dom_sub = sum(1 for lab in dom_labels if any(w in lab for w in long_seed)) / len(dom_labels)
    top100 = uni.head(100)
    vocab = {
        "unique_titles": n_t, "unique_online_titles": n_on, "unique_ipg_titles": n_ipg,
        "terms_df_ge_5": len(uni), "bigrams_df_ge_10": len(bigrams),
        "seed_lexicon_size": len(SEED_PRESS_LEXICON),
        "seed_terms_present_in_titles": int((seed.df_titles > 0).sum()),
        "titles_with_seed_term_pct": round(100 * cov_titles, 1),
        "online_titles_with_seed_term_pct": round(100 * cov_online, 1),
        "domains_with_seed_token_pct": round(100 * cov_dom_tok, 1),
        "domains_with_seed_substring_len4_pct": round(100 * cov_dom_sub, 1),
        "top100_terms_in_seed": int(top100.in_seed_lexicon.sum()),
    }
    res["vocabulary"] = vocab
    vdir = LAB / "data" / "interim" / "cppap" / tag / "vocabulary"
    vdir.mkdir(parents=True, exist_ok=True)
    uni.to_csv(vdir / "title_unigrams.csv", index=False, lineterminator="\n")
    bigrams.to_csv(vdir / "title_bigrams.csv", index=False, lineterminator="\n")
    seed.to_csv(vdir / "seed_lexicon_coverage.csv", index=False, lineterminator="\n")

    S.append("## 7. Vocabulaire journalistique (exploratoire)\n\n" + "\n".join(f"- `{k}` : {v}" for k, v in vocab.items()))
    S.append("\n\n40 termes les plus fréquents (titres uniques, hors mots-outils) :\n\n" +
             md_table(uni[["term", "df_titles", "share_titles_pct", "df_online_titles", "ipg_lift", "domains_token_match", "domains_substring_match", "in_seed_lexicon"]], 40))
    S.append("\n\nLexique a priori — couverture :\n\n" + md_table(seed, 60))
    S.append("\n\n25 bigrammes les plus fréquents :\n\n" + md_table(bigrams[["bigram", "df_titles"]], 25))

    (LAB / "reports").mkdir(exist_ok=True)
    (LAB / "reports" / f"eda_cppap_{tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    header = (f"# Analyse exploratoire CPPAP — version {stats['version']}\n\n"
              f"Généré par `scripts/03_eda_vocab_cppap.py` (pipeline {stats['provenance']['pipeline_version']}, "
              f"PSL {stats['provenance']['psl_version']}). Fichier source SHA-256 `{stats['provenance']['source_sha256']}`.\n\n")
    (LAB / "reports" / f"EDA_CPPAP_{tag}.md").write_text(header + "\n\n".join(S) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ["temporal", "relations", "title_domain_alignment", "semantic_duplicates", "vocabulary", "host_kind", "spel_not_registered_years_since_expiration"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
