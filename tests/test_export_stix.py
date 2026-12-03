"""E07 : bundle STIX 2.1, sur les fixtures du contrat."""
import json
from pathlib import Path

import pytest

from eidolon.contract import Alert, Candidate, Evidence, lire_jsonl
from eidolon.export.stix import _id, construire_bundle, domain_name, ecrire_bundle

FIX = Path(__file__).parent / "fixtures" / "contract"


@pytest.fixture(scope="module")
def fx():
    alertes = lire_jsonl(FIX / "alertes.jsonl", Alert)
    candidats = {c.id_candidat: c for c in lire_jsonl(FIX / "candidats.jsonl", Candidate)}
    evidence = {e.id_evidence: e for e in lire_jsonl(FIX / "evidence.jsonl", Evidence)}
    return alertes, candidats, evidence


@pytest.fixture(scope="module")
def bundle(fx):
    return construire_bundle(*fx)


def _objets(bundle, type_stix):
    return [o for o in bundle["objects"] if o["type"] == type_stix]


def test_bundle_valide(bundle):
    assert bundle["type"] == "bundle" and bundle["id"].startswith("bundle--")
    assert bundle["objects"]
    for o in bundle["objects"]:
        assert o["id"].startswith(f"{o['type']}--") and o["spec_version"] == "2.1"


def test_un_domain_name_par_candidat_alerte(bundle, fx):
    _, candidats, _ = fx
    domaines = {o["value"] for o in _objets(bundle, "domain-name")}
    attendus = {c.domaine_enregistrable for c in candidats.values()}
    # tous les candidats n'ont pas forcément d'alerte dans les fixtures : au moins ceux qui en ont une
    assert attendus & domaines
    assert domaines <= attendus


def test_indicator_jamais_de_verdict(bundle):
    indicateurs = _objets(bundle, "indicator")
    assert indicateurs
    for i in indicateurs:
        assert "indicator_types" not in i  # pas de verdict (malicious-activity…)
        assert i["pattern_type"] == "stix" and i["pattern"].startswith("[domain-name:value = '")


def test_score_porte_par_x_opencti_score(bundle, fx):
    alertes, candidats, _ = fx
    gouv = next(a for a in alertes if a.id_candidat == "cand:gouv.fm")
    indicateurs = _objets(bundle, "indicator")
    i = next(i for i in indicateurs if i["id"] == _id("indicator", gouv.id_alerte))
    assert i["x_opencti_score"] == round(gouv.indice_usurpation)


def test_alerte_sans_score_n_a_pas_de_x_opencti_score(bundle, fx):
    alertes, _, _ = fx
    sans_score = next(a for a in alertes if a.indice_usurpation is None)
    i = next(o for o in _objets(bundle, "indicator") if o["id"] == _id("indicator", sans_score.id_alerte))
    assert "x_opencti_score" not in i


def test_groupe_infra_relie_aux_deux_domaines(bundle):
    """presse-a-fictif.fr et presse-b-fictif.fr (fixtures) partagent un groupe d'infrastructure."""
    infras = _objets(bundle, "infrastructure")
    assert infras
    rels = _objets(bundle, "relationship")
    consiste = [r for r in rels if r["relationship_type"] == "consists-of"]
    cibles_par_infra = {}
    for r in consiste:
        cibles_par_infra.setdefault(r["source_ref"], set()).add(r["target_ref"])
    domaines = {o["id"]: o["value"] for o in _objets(bundle, "domain-name")}
    groupes_avec_2 = [cibles for cibles in cibles_par_infra.values() if len(cibles) >= 2]
    assert groupes_avec_2, "aucun groupe d'infrastructure ne relie plusieurs domaines"
    valeurs = {domaines[c] for c in next(iter(groupes_avec_2))}
    assert {"presse-a-fictif.fr", "presse-b-fictif.fr"} <= valeurs


def test_ids_deterministes_rejouer_ne_duplique_pas(fx):
    """Même entrée, deux appels : mêmes ids (OpenCTI ne doit pas voir deux fois le même objet)."""
    b1 = construire_bundle(*fx)
    b2 = construire_bundle(*fx)
    ids1 = sorted(o["id"] for o in b1["objects"])
    ids2 = sorted(o["id"] for o in b2["objects"])
    assert ids1 == ids2
    assert domain_name("exemple.fr")["id"] == domain_name("exemple.fr")["id"]


def test_candidat_sans_alerte_correspondante_ignore_sans_planter(fx):
    alertes, candidats, evidence = fx
    fausse = Alert(id_alerte="alert:inconnu.fr:v0", id_candidat="cand:inconnu.fr", jour_alerte="2026-12-02",
                   alerte=False, ids_evidence=[], provenance=alertes[0].provenance)
    bundle = construire_bundle([*alertes, fausse], candidats, evidence)
    assert not any("inconnu.fr" == o.get("value") for o in bundle["objects"])


def test_ecrire_bundle(tmp_path, bundle):
    chemin = tmp_path / "stix" / "2026-12-02.json"
    ecrire_bundle(bundle, chemin)
    relu = json.loads(chemin.read_text(encoding="utf-8"))
    assert relu == bundle
