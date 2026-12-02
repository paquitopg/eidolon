"""T4/T5 — Déduplication, conservation, provenance, confidentialité, déterminisme.

- Tests synthétiques : un mini-snapshot fabriqué (données fictives) passe dans le pipeline complet.
- Tests sur les sorties réelles : invariants vérifiés sur les fichiers produits.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

LAB = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build", LAB / "scripts" / "02_build_cppap.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

HEADER = ["forme_juridique", "departement", "type_de_presse", "nom_du_titre_de_presse", "statut_inscription",
          "demande_en_cours", "date_depot_derniere_demande", "numero_cppap", "date_expiration_inscription",
          "date_derniere_decision", "qualification", "regime_derogatoire", "ajl", "url_spel",
          "categorie_publication", "sous_categorie_publication"]
P, O = "Publication imprimée", "Service de presse en ligne"
SYNTH = [
    # forme, dep, type, titre, statut, demande, depot, numero, exp, decision, qualif, derog, ajl, url, cat, souscat
    ["SAS", "75", P, "Le Journal Fictif", "Inscrit", "", "", "2500001", "2028-01-31", "2023-01-10", "IPG", "Non", "Oui", "", "", ""],
    ["SAS", "75", O, "Le Journal Fictif", "Inscrit", "", "", "2500002", "2028-01-31", "2023-01-10", "IPG/HORS_SERIE", "Non", "Non", "https://www.journal-fictif.fr", "", ""],
    ["SA", "69", O, "Fictif Sport", "Non Inscrit", "", "", "2500003", "2019-03-31", "2016-03-10", "", "Non", "Non", "http://sport.journal-fictif.fr", "", ""],
    ["SARL", "13", O, "Gazette Imaginaire", "Non Inscrit", "", "", "", "", "", "", "Non", "", "gazette-imaginaire.fr", "", ""],
    ["SARL", "13", O, "Gazette Imaginaire Bis", "Non Inscrit", "", "", "", "", "", "", "Non", "", "", "", ""],
    ["ASSOCIATION", "33", O, "La Lettre Fictive", "Inscrit", "", "", "2500006", "2027-06-30", "2024-06-01", "", "Non", "Non", "Lettre Fictive - Newsletter", "", ""],
    ["SARL", "29", O, "Ancien Echo", "Non Inscrit", "", "", "2500010", "2018-01-31", "2015-01-10", "", "Non", "Non", "https://ancien-echo.fr", "", ""],
    ["SAS", "75", O, "www.titre-domaine.fr", "Inscrit", "", "", "2500008", "2027-06-30", "2024-06-01", "", "Non", "Non", "https://www.titre-domaine.fr", "", ""],
    ["SAS", "75", P, "releya.mag", "Non Inscrit", "", "", "2500009", "2020-06-30", "2018-06-01", "", "Non", "Non", "", "", ""],
    ["SAS", "35", O, "Chaîne Fictive", "Inscrit", "", "", "2500007", "2027-06-30", "2024-06-01", "", "Non", "Non", "https://www.youtube.com/@chainefictive", "", ""],
]


def make_raw(tmp: Path) -> Path:
    raw = tmp / "raw" / "20260101T000000Z"
    raw.mkdir(parents=True)
    pd.DataFrame(SYNTH, columns=HEADER).to_csv(raw / "cppap_minimized.csv", sep=";", index=False)
    (raw / "MANIFEST.json").write_text(json.dumps({
        "dataset_id": "synthetic", "resource_id": "synthetic", "source_version": "2026-01-01T00:00:00+00:00",
        "retrieved_at": "2026-01-01T00:00:00Z", "original_file": {"sha256": "0" * 64}}))
    return raw


@pytest.fixture(scope="module")
def synth(tmp_path_factory, psl_dir):
    tmp = tmp_path_factory.mktemp("synth")
    raw = make_raw(tmp)
    build.main(raw, psl_dir, tmp / "out", None)
    d = tmp / "out" / "processed" / "cppap" / raw.name
    return {n: pd.read_parquet(d / f"{n}.parquet") for n in
            ["cppap_clean", "media_reference", "media_domain_links", "media_domains", "hard_negative_candidates"]} | {"dir": d, "raw": raw, "tmp": tmp}


def test_T4_6_conservation(synth):
    assert len(synth["media_reference"]) == len(SYNTH) == len(synth["cppap_clean"])


def test_T4_1_same_title_cluster_kept(synth):
    mr = synth["media_reference"]
    g = mr[mr.folded_title == "le journal fictif"]
    assert len(g) == 2 and g.title_cluster_id.nunique() == 1 and set(g.publication_type) == {"print", "online"}


def test_T4_2_shared_domain(synth):
    links, h = synth["media_domain_links"], synth["hard_negative_candidates"]
    row = h[h.registrable_domain == "journal-fictif.fr"]
    # sport.journal-fictif.fr et www.journal-fictif.fr → même domaine enregistrable, 2 liens distincts
    assert set(links.loc[links.registrable_domain == "journal-fictif.fr", "hostname"]) == {"www.journal-fictif.fr", "sport.journal-fictif.fr"}
    assert len(row) == 1 and row.iloc[0].n_records == 2 and row.iloc[0].n_distinct_titles == 2
    assert "shared_domain_multiple_titles" in list(row.iloc[0].eligibility_reasons)


def test_T4_5_stable_nonum_ids(synth, psl_dir, tmp_path):
    ids1 = sorted(i for i in synth["media_reference"].media_id if i.startswith("cppap-nonum:"))
    assert len(ids1) == 2 and len(set(ids1)) == 2
    build.main(synth["raw"], psl_dir, tmp_path / "out2", None)
    mr2 = pd.read_parquet(tmp_path / "out2" / "processed" / "cppap" / synth["raw"].name / "media_reference.parquet")
    assert sorted(i for i in mr2.media_id if i.startswith("cppap-nonum:")) == ids1


def test_T5_3_determinism(synth, psl_dir, tmp_path):
    build.main(synth["raw"], psl_dir, tmp_path / "o", None)
    d2 = tmp_path / "o" / "processed" / "cppap" / synth["raw"].name
    for f in sorted(synth["dir"].iterdir()):
        assert hashlib.sha256(f.read_bytes()).digest() == hashlib.sha256((d2 / f.name).read_bytes()).digest(), f.name


def test_no_guessing(synth):
    mr = synth["media_reference"]
    no_url = mr[mr.original_url.isna()]
    assert no_url.hostname.isna().all() and no_url.registrable_domain.isna().all()
    nl = mr[mr.original_title == "La Lettre Fictive"].iloc[0]
    assert nl.url_parse_status == "not_a_url" and nl.registrable_domain is None


def test_D6_stale_only_prioritises_review(synth):
    h = synth["hard_negative_candidates"].set_index("registrable_domain")
    # domaine propre, non inscrit, échéance > 2 ans → éligible, revue prioritaire
    assert h.at["ancien-echo.fr", "eligibility"] == "eligible"
    assert h.at["ancien-echo.fr", "review_priority"] == "high"
    # « Fictif Sport » (échu en 2019) partage son domaine avec un titre inscrit → priorité normale
    assert h.at["journal-fictif.fr", "review_priority"] == "normal"
    assert all("stale" not in r for rs in h["eligibility_reasons"] for r in rs)


def test_media_domains(synth):
    md = synth["media_domains"].set_index("registrable_domain")
    assert len(md) == len(synth["hard_negative_candidates"])
    assert md.at["journal-fictif.fr", "sld_label"] == "journal-fictif"
    assert list(md.at["journal-fictif.fr", "sld_tokens"]) == ["journal", "fictif"]
    assert md.at["youtube.com", "use_as_domain_reference"] == False  # noqa: E712
    assert (md["reference_family"] == "domain").all()


def test_title_kind(synth):
    mr = synth["media_reference"].set_index("original_title")
    assert mr.loc["Gazette Imaginaire", "title_kind"] == "name"
    assert mr.loc["www.titre-domaine.fr", "title_kind"] == "domain_like"
    assert mr.loc["releya.mag", "title_kind"] == "name"  # « .mag » n'est pas un suffixe public


def test_platform_excluded_not_dropped(synth):
    h = synth["hard_negative_candidates"]
    yt = h[h.registrable_domain == "youtube.com"].iloc[0]
    assert yt.eligibility == "excluded" and list(yt.eligibility_reasons) == ["platform_hosted"]
    assert "Chaîne Fictive" in set(synth["media_reference"].original_title)


def test_stale_needs_review(synth):
    h = synth["hard_negative_candidates"]
    g = h[h.registrable_domain == "gazette-imaginaire.fr"].iloc[0]
    assert g.eligibility == "eligible"  # pas de date d'expiration connue → pas de conclusion sur l'ancienneté


# ---------- invariants sur les sorties réelles ----------
@pytest.fixture(scope="module")
def real(processed_dir):
    if not processed_dir.exists():
        pytest.skip("sorties réelles absentes : lancer scripts/02_build_cppap.py")
    return {n: pd.read_parquet(processed_dir / f"{n}.parquet") for n in
            ["cppap_clean", "media_reference", "media_domain_links", "media_domains", "hard_negative_candidates"]} | {"dir": processed_dir}


def test_real_T5_1_no_personal_columns(real):
    for n in ["cppap_clean", "media_reference", "media_domain_links", "media_domains", "hard_negative_candidates"]:
        assert not {"editeur", "siret"} & set(real[n].columns), n
    for f in real["dir"].glob("*.csv"):
        header = f.read_text(encoding="utf-8").split("\n", 1)[0].split(",")
        assert "editeur" not in header and "siret" not in header


def test_real_T5_2_provenance(real):
    for n in ["cppap_clean", "media_reference", "media_domain_links", "media_domains", "hard_negative_candidates"]:
        df = real[n]
        for c in ["source_version", "source_sha256", "psl_version", "pipeline_version", "source_available_at"]:
            assert c in df.columns and df[c].notna().all() and df[c].nunique() == 1, (n, c)


def test_real_T5_5_no_negative_label(real):
    h = real["hard_negative_candidates"]
    assert (h.candidate_status == "candidate_unverified").all()
    assert h[["validation_method", "validated_by", "validated_at", "validation_evidence"]].isna().all().all()


def test_real_conservation_and_keys(real, raw_dir):
    raw = pd.read_csv(raw_dir / "cppap_minimized.csv", sep=";", dtype=str, keep_default_na=False)
    mr = real["media_reference"]
    assert len(mr) == len(raw) and mr.media_id.is_unique
    assert set(real["media_domain_links"].media_id) <= set(mr.media_id)
    assert real["hard_negative_candidates"].registrable_domain.is_unique


def test_real_original_values_preserved(real, raw_dir):
    raw = pd.read_csv(raw_dir / "cppap_minimized.csv", sep=";", dtype=str, keep_default_na=False)
    clean = real["cppap_clean"].sort_values("source_row")
    assert list(clean.nom_du_titre_de_presse) == list(raw.nom_du_titre_de_presse.str.strip())
    assert list(clean.url_spel.fillna("")) == list(raw.url_spel)


def test_real_no_domain_without_url(real):
    mr = real["media_reference"]
    assert mr.loc[mr.original_url.isna(), "registrable_domain"].isna().all()
    assert mr.loc[~mr.url_parse_status.isin(["ok", "ok_with_fixes"]), "registrable_domain"].isna().all()


def test_real_csv_parquet_consistent(real):
    for n in ["media_reference", "hard_negative_candidates"]:
        csv = pd.read_csv(real["dir"] / f"{n}.csv", dtype=str, keep_default_na=False)
        assert len(csv) == len(real[n]) and list(csv.columns) == list(real[n].columns)


def test_real_d6_reconciliation_balances(raw_dir):
    p = LAB / "reports" / f"stats_before_after_{raw_dir.name}.json"
    if not p.exists():
        pytest.skip("statistiques absentes : lancer scripts/02_build_cppap.py")
    s = json.loads(p.read_text())
    d6 = s["after"]["d6_reconciliation"]
    assert d6["check_balance"] is True
    assert d6["high_priority_domains"] == s["after"]["hnc_review_priority"].get("high", 0)
