"""Tests : adaptateur de l'indice « commune + presse » vers le contrat Evidence.
Ressources construites à la main (liste de suffixes, lieux et lexique minimaux, non issus du COG) :
le test vérifie la traduction entre les deux formats, pas la qualité de l'indice."""
import pytest

from cppap_lib.local_press_index import INDEX_VERSION, Resources, assess_domain
from cppap_lib.psl import PublicSuffixList
from eidolon_contract import Candidate, Observation, Provenance
from eidolon_contract.local_press import local_press_evidence

NOW = "2026-12-02T10:00:00Z"


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    psl = tmp_path_factory.mktemp("psl") / "public_suffix_list.dat"
    psl.write_text("// ===BEGIN ICANN DOMAINS===\nfr\nxyz\n", encoding="utf-8")
    return Resources(press_terms=frozenset({"journal", "info"}), lexicon_version="test", geo_version="test",
                     geo={"montreuil": (("geo:montreuil",), ("commune",), 1, True)},
                     psl=PublicSuffixList(psl), known_media_domains=frozenset({"journal-montreuil.fr"}))


def cand(host):
    rd = host.split(".", 1)[-1] if host.count(".") > 1 else host
    return Candidate(candidate_id=f"cand:{rd}", registrable_domain=rd, hostnames=[host],
                     observations=[Observation(source="certstream", observed_at="2026-12-02T09:00:00Z",
                                               date_precision="second", hostname=host, raw_ref="test")],
                     provenance=Provenance(kind="synthetic", note="test"))


def ev(host, res):
    return local_press_evidence(cand(host), host, res, NOW)


def test_place_and_press_is_present(res):
    e = ev("infos-montreuil.fr", res)
    raw = assess_domain("infos-montreuil.fr", res)
    assert raw["signal"]
    assert (e.status, e.strength) == ("present", raw["signal_strength"])
    assert raw["evidence"] in e.explanation
    assert e.indicator_version == INDEX_VERSION and e.errors() == []


def test_place_only_is_absent_with_own_sentence(res):
    e = ev("montreuil.fr", res)
    assert (e.status, e.strength) == ("absent", "none")
    assert "montreuil" in e.explanation and e.errors() == []


def test_unparseable_is_not_computed_error(res):
    e = ev("ab_c.fr", res)
    assert (e.status, e.reason, e.strength) == ("not_computed", "error", None) and e.errors() == []


def test_unknown_suffix_is_not_computed_missing_input(res):
    e = ev("journal-montreuil.invalidtld", res)
    assert (e.status, e.reason) == ("not_computed", "missing_input") and e.errors() == []


def test_known_media_domain_never_reaches_value(res):
    assert "known_media_domain" in assess_domain("journal-montreuil.fr", res)["flags"]
    e = ev("journal-montreuil.fr", res)
    assert "known_media_domain" not in repr(e.value)


def test_hostname_and_provenance_follow_the_candidate(res):
    c = cand("www.infos-montreuil.fr")
    e = local_press_evidence(c, "www.infos-montreuil.fr", res, NOW)
    assert (e.candidate_id, e.hostname, e.provenance) == (c.candidate_id, "www.infos-montreuil.fr", c.provenance)


def test_hostname_must_belong_to_candidate(res):
    with pytest.raises(ValueError, match="autre.fr"):
        local_press_evidence(cand("montreuil.fr"), "autre.fr", res, NOW)
