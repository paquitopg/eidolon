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
    alertes, candidats, _ = fx
    domaines = {o["value"] for o in _objets(bundle, "domain-name")}
    # Un domain-name par candidat effectivement alerté (ni plus, ni moins) : égalité, pas simple
    # intersection — sinon une perte silencieuse d'alertes passerait le test.
    attendus = {candidats[a.id_candidat].domaine_enregistrable for a in alertes if a.id_candidat in candidats}
    assert domaines == attendus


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


def test_attack_pattern_seulement_pour_un_indice_calcule(bundle, fx):
    """E08 (disarm.csv) : nom -> T0099.004 et T0099.002. liberation.xyz a nom=calculé (fixtures)."""
    alertes, _, _ = fx
    lib = next(a for a in alertes if a.id_candidat == "cand:liberation.xyz")
    rels = [r for r in _objets(bundle, "relationship") if r["relationship_type"] == "indicates"
            and r["source_ref"] == _id("indicator", lib.id_alerte)]
    aps = {o["id"]: o for o in _objets(bundle, "attack-pattern")}
    techniques = {aps[r["target_ref"]]["external_references"][0]["external_id"] for r in rels}
    assert techniques == {"T0099.004", "T0099.002"}


def test_aucun_attack_pattern_pour_indice_absent_ou_non_calcule(bundle, fx):
    """revue-fictif.fr (fixtures) : nom=absent, contenu=non_calculé -> aucune technique DISARM."""
    alertes, _, _ = fx
    revue = next(a for a in alertes if a.id_candidat == "cand:revue-fictif.fr")
    rels = [r for r in _objets(bundle, "relationship") if r["relationship_type"] == "indicates"
            and r["source_ref"] == _id("indicator", revue.id_alerte)]
    assert rels == []


def test_attack_pattern_jamais_un_verdict(bundle):
    for ap in _objets(bundle, "attack-pattern"):
        assert "attack_pattern_types" not in ap and "resource_level" not in ap  # pas de qualificatif ajouté
        assert ap["external_references"][0]["source_name"] == "disarm"
        assert ap["external_references"][0]["external_id"].startswith("T0")


def test_meme_technique_dedupliquee_entre_alertes(bundle):
    """T0099.004 (nom) est cité par plusieurs alertes des fixtures : un seul objet attack-pattern."""
    ids_t0099_004 = {o["id"] for o in _objets(bundle, "attack-pattern")
                     if o["external_references"][0]["external_id"] == "T0099.004"}
    assert len(ids_t0099_004) == 1


def test_mapping_absent_pour_un_indice_donne_aucune_technique(fx):
    """commune_presse (B02) est volontairement sans mapping dans disarm.csv (arbitrage E08)."""
    alertes, candidats, evidence = fx
    bundle_vide = construire_bundle(alertes, candidats, evidence, mapping_disarm={})
    assert _objets(bundle_vide, "attack-pattern") == []


def test_marquage_fictif_survit_a_l_export(bundle, fx):
    """Invariant : le marquage fictif ne se perd jamais, y compris à l'export (un domaine inventé ne
    doit pas être indiscernable d'un vrai dans OpenCTI). Les fixtures couvrent les deux natures."""
    alertes, candidats, _ = fx
    assert {c.provenance.nature for c in candidats.values()} == {"réel", "fictif"}  # sinon test vide
    dn_par_valeur = {o["value"]: o for o in _objets(bundle, "domain-name")}
    for c in candidats.values():
        dn = dn_par_valeur.get(c.domaine_enregistrable)
        if dn is not None:  # le domain-name (l'observable) est fictif ssi le candidat l'est
            assert dn.get("x_eidolon_fictif", False) == (c.provenance.nature == "fictif")
    indicateurs = {o["id"]: o for o in _objets(bundle, "indicator")}
    for a in alertes:
        if a.id_candidat not in candidats:
            continue  # l'indicator est fictif si l'alerte OU son candidat l'est ; préfixe [FICTIF] visible
        i = indicateurs[_id("indicator", a.id_alerte)]
        attendu = a.provenance.nature == "fictif" or candidats[a.id_candidat].provenance.nature == "fictif"
        assert i.get("x_eidolon_fictif", False) == attendu
        assert i["name"].startswith("[FICTIF] ") == attendu


def test_description_indicator_neutralise_les_domaines(bundle, fx):
    """La description (texte narratif) ne porte jamais un domaine cliquable ; le pattern garde le vrai."""
    alertes, _, _ = fx
    a = next(a for a in alertes if a.id_candidat == "cand:liberation.xyz")
    i = next(o for o in _objets(bundle, "indicator") if o["id"] == _id("indicator", a.id_alerte))
    assert "liberation[.]fr" in i["description"] and "liberation.fr" not in i["description"]
    assert "liberation.xyz" in i["pattern"]  # l'observable garde le domaine réel


def _cand(dom, nature="réel"):
    return Candidate.depuis_dict({
        "id_candidat": f"cand:{dom}", "domaine_enregistrable": dom, "noms_hote": [dom], "observations": [],
        "provenance": {"nature": nature, "note": "fixture de test" if nature == "fictif" else ""},
        "domaine_unicode": None, "version_contrat": "contrat-0.4.0"})


def _ev_infra(dom, lies):
    return Evidence.depuis_dict({
        "id_evidence": f"ev:infra:0.2.0:{dom}", "id_candidat": f"cand:{dom}", "nom_hote": dom, "indice": "infra",
        "version_indice": "0.2.0", "statut": "calculé", "calcule_le": "2026-12-02T11:00:00Z",
        "provenance": {"nature": "réel", "note": ""}, "force": "moyenne", "valeur": 0.6, "cible": None,
        "raison": None, "explication": "Même certificat.", "details": {}, "candidats_lies": lies,
        "version_contrat": "contrat-0.4.0"})


def _alerte_infra(dom):
    return Alert.depuis_dict({
        "id_alerte": f"alert:{dom}:test", "id_candidat": f"cand:{dom}", "jour_alerte": "2026-12-02",
        "alerte": True, "ids_evidence": [f"ev:infra:0.2.0:{dom}"], "provenance": {"nature": "réel", "note": ""},
        "indice_usurpation": 50, "contributions": {"infra": 50}, "explication": "test",
        "versions": {"score": "test", "indices": {"infra": "0.2.0"}}, "version_contrat": "contrat-0.4.0"})


def test_groupe_infra_un_seul_objet_pour_une_chaine_asymetrique():
    """Chaîne a—b—c : candidats_lies est asymétrique par membre, mais c'est un seul groupe connexe,
    donc un seul objet infrastructure relié aux trois domaines (pas trois objets fragmentés)."""
    doms = ("a-test.fr", "b-test.fr", "c-test.fr")
    candidats = {f"cand:{d}": _cand(d) for d in doms}
    evidence = {
        "ev:infra:0.2.0:a-test.fr": _ev_infra("a-test.fr", ["cand:b-test.fr"]),
        "ev:infra:0.2.0:b-test.fr": _ev_infra("b-test.fr", ["cand:a-test.fr", "cand:c-test.fr"]),
        "ev:infra:0.2.0:c-test.fr": _ev_infra("c-test.fr", ["cand:b-test.fr"]),
    }
    alertes = [_alerte_infra(d) for d in doms]
    bundle = construire_bundle(alertes, candidats, evidence, mapping_disarm={})
    infras = _objets(bundle, "infrastructure")
    assert len(infras) == 1 and "3 domaine(s)" in infras[0]["name"]
    domaines = {o["id"]: o["value"] for o in _objets(bundle, "domain-name")}
    cibles = {domaines[r["target_ref"]] for r in _objets(bundle, "relationship")
              if r["relationship_type"] == "consists-of" and r["source_ref"] == infras[0]["id"]}
    assert cibles == set(doms)


def test_un_groupe_infra_fictif_est_marque():
    """Un groupe d'infrastructure dont un membre est fictif est marqué fictif (jamais présenté réel)."""
    candidats = {"cand:reel.fr": _cand("reel.fr", "réel"), "cand:faux-fictif.fr": _cand("faux-fictif.fr", "fictif")}
    evidence = {
        "ev:infra:0.2.0:reel.fr": _ev_infra("reel.fr", ["cand:faux-fictif.fr"]),
        "ev:infra:0.2.0:faux-fictif.fr": _ev_infra("faux-fictif.fr", ["cand:reel.fr"]),
    }
    alertes = [_alerte_infra("reel.fr"), _alerte_infra("faux-fictif.fr")]
    bundle = construire_bundle(alertes, candidats, evidence, mapping_disarm={})
    infra = _objets(bundle, "infrastructure")[0]
    assert infra.get("x_eidolon_fictif") is True and infra["name"].startswith("[FICTIF] ")


def test_bundle_vide_sans_alerte():
    assert construire_bundle([], {}, {})["objects"] == []


def test_ecrire_bundle(tmp_path, bundle):
    chemin = tmp_path / "stix" / "2026-12-02.json"
    ecrire_bundle(bundle, chemin)
    relu = json.loads(chemin.read_text(encoding="utf-8"))
    assert relu == bundle
