"""Tests : fixtures communes du contrat (tests/fixtures/contract/).
Elles servent de point de départ aux tests des indices, du score, de l'interface et de la chaîne."""
import json
from pathlib import Path

import pytest

from eidolon_contract import Alert, Candidate, Evidence, Reason, Status, alert_day, read_jsonl

FIX = Path(__file__).parent / "fixtures" / "contract"
# Marqueurs de vérité terrain : réservés à labels.jsonl, jamais lisibles par un indice ou le score.
GROUND_TRUTH = ("known_media_domain", "rrn", "cppap", "viginum", "label_source")


@pytest.fixture(scope="module")
def fx():
    return {"c": read_jsonl(FIX / "candidates.jsonl", Candidate), "e": read_jsonl(FIX / "evidence.jsonl", Evidence),
            "a": read_jsonl(FIX / "alerts.jsonl", Alert)}


def _tokens(obj):
    """Toutes les clés et toutes les valeurs texte, à toute profondeur."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _tokens(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _tokens(v)
    elif isinstance(obj, str):
        yield obj


def test_references_resolve(fx):
    cands = {c.candidate_id: c for c in fx["c"]}
    ev = {e.evidence_id: e for e in fx["e"]}
    assert len(cands) == len(fx["c"]) and len(ev) == len(fx["e"]), "identifiants en double"
    for e in fx["e"]:
        assert e.hostname in cands[e.candidate_id].hostnames, e.evidence_id
        assert set(e.related_candidates) <= set(cands), e.evidence_id
    for a in fx["a"]:
        assert a.alert_day == alert_day(cands[a.candidate_id]), a.alert_id
        assert all(ev[i].candidate_id == a.candidate_id for i in a.evidence_ids), a.alert_id


def test_group_evidence_is_mutual(fx):
    rel = {e.candidate_id: set(e.related_candidates) for e in fx["e"] if e.related_candidates}
    assert rel, "aucune Evidence de groupe"
    for cid, others in rel.items():
        assert all(cid in rel.get(o, set()) for o in others), cid


def test_real_and_synthetic_are_never_mixed_up(fx):
    cands = {c.candidate_id: c for c in fx["c"]}
    for c in fx["c"]:
        assert not (c.provenance.kind == "real" and c.registrable_domain.endswith("-fictif.fr")), c.candidate_id
    for r in fx["e"] + fx["a"]:
        if cands[r.candidate_id].provenance.kind == "synthetic":
            assert r.provenance.kind == "synthetic", "un enregistrement tiré d'un candidat fictif ne peut pas être réel"
    assert {c.provenance.kind for c in fx["c"]} == {"real", "synthetic"}


def test_ground_truth_only_in_labels(fx):
    for r in fx["c"] + fx["e"] + fx["a"]:
        leaked = {m for m in GROUND_TRUTH for tok in _tokens(r.to_dict()) if m in tok.lower()}
        assert not leaked, (getattr(r, "evidence_id", None) or r.candidate_id, leaked)
    labels = [json.loads(line) for line in (FIX / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    assert labels and all("label_source" in l for l in labels)


def test_every_status_and_reason_is_illustrated(fx):
    assert {e.status for e in fx["e"]} == set(Status)
    assert {e.reason for e in fx["e"] if e.reason} == set(Reason)
    assert {a.review.decision for a in fx["a"]} == {"unreviewed", "confirmed", "dismissed", "undetermined"}
