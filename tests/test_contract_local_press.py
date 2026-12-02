"""Tests : indice B02 (commune + presse), adaptateur vers le contrat Evidence.
Ressources construites à la main (liste de suffixes, lieux et lexique minimaux, non issus du COG)."""
import pytest

from cppap_lib.local_press_index import INDEX_VERSION, Resources, assess_domain
from cppap_lib.psl import PublicSuffixList
from eidolon.contract import Candidate, Observation, Provenance
from eidolon.indices import commune_presse

MAINTENANT = "2026-12-02T10:00:00Z"


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    psl = tmp_path_factory.mktemp("psl") / "public_suffix_list.dat"
    psl.write_text("// ===BEGIN ICANN DOMAINS===\nfr\nxyz\n", encoding="utf-8")
    return Resources(press_terms=frozenset({"journal", "info"}), lexicon_version="test", geo_version="test",
                     geo={"montreuil": (("geo:montreuil",), ("commune",), 1, True)},
                     psl=PublicSuffixList(psl), known_media_domains=frozenset({"journal-montreuil.fr"}))


def cand(*hotes):
    rd = hotes[0].split(".", 1)[-1] if hotes[0].count(".") > 1 else hotes[0]
    return Candidate(id_candidat=f"cand:{rd}", domaine_enregistrable=rd, noms_hote=list(hotes),
                     observations=[Observation(source="certstream", observe_le="2026-12-02T09:00:00Z",
                                               precision_date="seconde", nom_hote=hotes[0], ref_brute="test")],
                     provenance=Provenance(nature="fictif", note="test"))


def ev(hote, res):
    return commune_presse.evaluer(cand(hote), hote, res, MAINTENANT)


def test_lieu_et_presse_donne_calcule(res):
    e = ev("infos-montreuil.fr", res)
    brut = assess_domain("infos-montreuil.fr", res)
    assert brut["signal"]
    assert (e.statut, e.force) == ("calculé", {"weak": "faible", "medium": "moyenne"}[brut["signal_strength"]])
    assert brut["evidence"] in e.explication and e.valeur == brut["coverage"]
    assert e.version_indice == INDEX_VERSION and e.erreurs() == []


@pytest.mark.parametrize("hote, attendu", [
    ("montreuil.fr", "montreuil"),
    ("journal-xyz.fr", "journal"),
    ("boutique.fr", "Aucun"),
])
def test_sans_signal_donne_absent_avec_phrase(res, hote, attendu):
    e = ev(hote, res)
    assert (e.statut, e.force) == ("absent", "aucune")
    assert attendu in e.explication and e.erreurs() == []


def test_nom_illisible_donne_non_calcule_entree_invalide(res):
    e = ev("ab_c.fr", res)
    assert (e.statut, e.raison, e.force) == ("non_calculé", "entrée_invalide", None) and e.erreurs() == []


def test_suffixe_inconnu_donne_non_calcule_entree_manquante(res):
    e = ev("journal-montreuil.invalidtld", res)
    assert (e.statut, e.raison) == ("non_calculé", "entrée_manquante") and e.erreurs() == []


def test_appartenance_cppap_jamais_dans_details(res):
    assert "known_media_domain" in assess_domain("journal-montreuil.fr", res)["flags"]
    assert "known_media_domain" not in repr(ev("journal-montreuil.fr", res).details)


def test_lot_une_evidence_par_nom_d_hote(res):
    c = cand("infos-montreuil.fr", "www.infos-montreuil.fr")
    lot = commune_presse.evaluer_lot([c], {"ressources": res, "calcule_le": MAINTENANT})
    assert [e.nom_hote for e in lot] == c.noms_hote
    assert all(e.id_candidat == c.id_candidat and e.provenance == c.provenance for e in lot)


def test_nom_d_hote_hors_candidat_refuse(res):
    with pytest.raises(ValueError, match="autre.fr"):
        commune_presse.evaluer(cand("montreuil.fr"), "autre.fr", res, MAINTENANT)
