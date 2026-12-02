"""Tests : fixtures communes du contrat (tests/fixtures/contract/).
Elles servent de point de départ aux tests des indices, du score, de l'interface et de la chaîne."""
import json
from pathlib import Path

import pytest

from eidolon.contract import Alert, Candidate, Decision, Evidence, Revue, Statut, jour_alerte, lire_jsonl

FIX = Path(__file__).parent / "fixtures" / "contract"
# Marqueurs de vérité terrain : réservés à etiquettes.jsonl, jamais lisibles par un indice ou le score.
VERITE_TERRAIN = ("known_media_domain", "rrn", "cppap", "viginum", "source_etiquette")


@pytest.fixture(scope="module")
def fx():
    return {"c": lire_jsonl(FIX / "candidats.jsonl", Candidate), "e": lire_jsonl(FIX / "evidence.jsonl", Evidence),
            "a": lire_jsonl(FIX / "alertes.jsonl", Alert), "r": lire_jsonl(FIX / "revues.jsonl", Revue)}


def _jetons(obj):
    """Toutes les clés et toutes les valeurs texte, à toute profondeur."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _jetons(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _jetons(v)
    elif isinstance(obj, str):
        yield obj


def test_references_resolues(fx):
    cands = {c.id_candidat: c for c in fx["c"]}
    ev = {e.id_evidence: e for e in fx["e"]}
    alertes = {a.id_alerte for a in fx["a"]}
    assert len(cands) == len(fx["c"]) and len(ev) == len(fx["e"]) and len(alertes) == len(fx["a"]), "doublons"
    for e in fx["e"]:
        assert e.nom_hote in cands[e.id_candidat].noms_hote, e.id_evidence
        assert set(e.candidats_lies) <= set(cands), e.id_evidence
    for a in fx["a"]:
        assert a.jour_alerte == jour_alerte(cands[a.id_candidat]), a.id_alerte
        assert all(ev[i].id_candidat == a.id_candidat for i in a.ids_evidence), a.id_alerte
    assert all(r.id_alerte in alertes and r.id_candidat in cands for r in fx["r"])


def test_faits_de_groupe_reciproques(fx):
    lies = {e.id_candidat: set(e.candidats_lies) for e in fx["e"] if e.candidats_lies}
    assert lies, "aucune Evidence de groupe"
    for cid, autres in lies.items():
        assert all(cid in lies.get(o, set()) for o in autres), cid


def test_reel_et_fictif_jamais_confondus(fx):
    cands = {c.id_candidat: c for c in fx["c"]}
    for c in fx["c"]:
        assert not (c.provenance.nature == "réel" and c.domaine_enregistrable.endswith("-fictif.fr")), c.id_candidat
    for r in fx["e"] + fx["a"]:
        if cands[r.id_candidat].provenance.nature == "fictif":
            assert r.provenance.nature == "fictif", "un enregistrement tiré d'un candidat fictif ne peut pas être réel"
    assert {c.provenance.nature for c in fx["c"]} == {"réel", "fictif"}


def test_verite_terrain_seulement_dans_les_etiquettes(fx):
    for r in fx["c"] + fx["e"] + fx["a"] + fx["r"]:
        fuite = {m for m in VERITE_TERRAIN for tok in _jetons(r.vers_dict()) if m in tok.lower()}
        assert not fuite, (r, fuite)
    etiquettes = [json.loads(l) for l in (FIX / "etiquettes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert etiquettes and all("source_etiquette" in e for e in etiquettes)


def test_chaque_statut_et_decision_illustre(fx):
    assert {e.statut for e in fx["e"]} == {s.value for s in Statut}
    assert {r.decision for r in fx["r"]} == {d.value for d in Decision}
    assert any(e.raison for e in fx["e"])
