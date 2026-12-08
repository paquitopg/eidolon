"""Tests : variantes de noms de lieux (COG), indice « commune + presse » de cppap_lib.
Domaines d'exemple fictifs (sauf noms de communes, qui viennent du COG)."""
from pathlib import Path

import pandas as pd
import pytest

from cppap_lib.geo import name_variants

LAB = Path(__file__).resolve().parents[1]


# ---------- variantes COG ----------
def test_variants_article_and_saint():
    v = name_variants("L'Abergement-Clémenciat", "Abergement-Clémenciat")
    assert {"labergementclemenciat", "abergementclemenciat", "abergement-clemenciat"} <= set(v)
    v = name_variants("Saint-Étienne", "Saint-Étienne")
    assert {"saintetienne", "stetienne", "saint-etienne", "st-etienne"} <= set(v)


def test_variants_deterministic():
    assert name_variants("Le Mans", "Mans") == name_variants("Le Mans", "Mans")


@pytest.fixture(scope="module")
def geo():
    p = LAB / "data" / "processed" / "cog" / "2026"
    if not (p / "geo_names.parquet").exists():
        pytest.skip("référentiel COG absent : make donnees")
    return pd.read_parquet(p / "geo_names.parquet"), pd.read_parquet(p / "geo_variants.parquet")


def test_geo_counts(geo):
    g, gv = geo
    assert (g.geo_type == "commune").sum() == 34875 and (g.geo_type == "departement").sum() == 101
    assert g.geo_id.is_unique and gv.variant.is_unique
    assert not g.loc[g.geo_type == "arrondissement_municipal", "use_for_matching"].any()


# ---------- indice ----------
@pytest.fixture(scope="module")
def res():
    from cppap_lib.local_press_index import load_resources
    try:
        return load_resources()
    except FileNotFoundError:
        pytest.skip("référentiels absents")


def test_unknown_suffix_not_parsed(res):
    from cppap_lib.local_press_index import assess_domain
    r = assess_domain("journal-montreuil.invalidtld", res)
    assert r["parse_ok"] is False and r["signal"] is False and "no_registrable_domain" in r["flags"]


@pytest.mark.parametrize("domain,place,press,strength", [
    ("lejournaldemontreuil-fictif.fr", "montreuil", "journal", None),
    ("le-courrier-de-saint-etienne.fr", "saintetienne", "courrier", "medium"),
    ("st-etienne-infos.fr", "stetienne", "infos", "medium"),
    ("montreuil-infos.com", "montreuil", "infos", "medium"),
])
def test_signal_cases(res, domain, place, press, strength):
    from cppap_lib.local_press_index import assess_domain
    r = assess_domain(domain, res)
    assert r["signal"] and r["place_match"] == place and r["press_match"] == press
    if strength:
        assert r["signal_strength"] == strength


@pytest.mark.parametrize("domain", [
    "revuecharles-fictif.fr",      # « arles » dans « charles » : rejeté
    "lejournaldelamaison-x.fr",    # « lama » dans « lamaison » : rejeté
    "news-assurances-x.com",       # « rances » dans « assurances » : rejeté
    "gap-actu.fr",                 # « pact » à cheval sur le tiret : rejeté ; « gap » trop court
    "exemple.fr",
])
def test_no_accidental_place(res, domain):
    from cppap_lib.local_press_index import assess_domain
    r = assess_domain(domain, res)
    assert r["signal"] is False, r


def test_output_contract(res):
    from cppap_lib.local_press_index import DISCLAIMER, RESULT_FIELDS, assess_domain
    for d in ["montreuil-infos.com", "exemple.fr", "", "https://Montreuil-Infos.com/page"]:
        r = assess_domain(d, res)
        assert set(RESULT_FIELDS) <= set(r) and r["disclaimer"] == DISCLAIMER
        assert r["signal_strength"] in ("none", "weak", "medium")  # jamais « malveillant »
    assert assess_domain("https://Montreuil-Infos.com/page", res)["registrable_domain"] == "montreuil-infos.com"


def test_known_media_flag(res):
    from cppap_lib.local_press_index import assess_domain
    known = next(iter(res.known_media_domains))
    assert "known_media_domain" in assess_domain(known, res)["flags"]


def test_stoplist(res):
    from dataclasses import replace
    from cppap_lib.local_press_index import assess_domain
    assert assess_domain("union-info.fr", res)["place_match"] == "union"
    r2 = replace(res, geo_stoplist=frozenset({"union"}))
    assert assess_domain("union-info.fr", r2)["signal"] is False
