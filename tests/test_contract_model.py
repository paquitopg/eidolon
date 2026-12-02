"""Tests : contrat Candidate → Evidence → Alert (enregistrements, validation, JSONL).
Domaines d'exemple fictifs."""
import gzip
import json

import pytest

from eidolon_contract import (Alert, Candidate, Evidence, Observation, Provenance, Review,
                              alert_day, read_jsonl, write_jsonl)

FICTIF = Provenance(kind="synthetic", note="exemple de test")


def candidate(**kw):
    obs = [
        Observation(source="certstream", observed_at="2026-12-02T09:19:32Z", date_precision="second",
                    hostname="www.journal-fictif.fr", raw_ref="certstream/2026-12-02/09.jsonl.gz:12",
                    cert={"issuer": "/CN=R1", "serial": "0A1B", "not_before": "2026-12-02T08:00:00Z"}),
        Observation(source="afnic_daily", observed_at="2026-12-02T00:00:00Z", date_precision="day",
                    hostname="journal-fictif.fr", raw_ref="afnic/quotidien/20261202_CREA_fr.txt:3"),
    ]
    d = dict(candidate_id="cand:journal-fictif.fr", registrable_domain="journal-fictif.fr",
             hostnames=["journal-fictif.fr", "www.journal-fictif.fr"], observations=obs, provenance=FICTIF)
    d.update(kw)
    return Candidate(**d)


def evidence(**kw):
    d = dict(evidence_id="ev:local_press:0.1.0:journal-fictif.fr", candidate_id="cand:journal-fictif.fr",
             hostname="journal-fictif.fr", indicator="local_press", indicator_version="0.1.0",
             status="present", strength="weak", explanation="« fictif » + « journal »",
             computed_at="2026-12-02T10:00:00Z", provenance=FICTIF)
    d.update(kw)
    return Evidence(**d)


def test_candidate_roundtrip():
    c = candidate()
    assert c.errors() == []
    assert Candidate.from_dict(json.loads(json.dumps(c.to_dict()))) == c


@pytest.mark.parametrize("kw, field", [
    (dict(status="not_computed", strength=None), "reason"),
    (dict(status="absent", strength="weak"), "strength"),
    (dict(status="present", explanation=None), "explanation"),
    (dict(status="present", reason="error"), "reason"),
    (dict(status="not_computed", reason="error", strength="none"), "strength"),
    (dict(status="maybe"), "status"),
])
def test_evidence_status_rules(kw, field):
    errs = evidence(**kw).errors()
    assert errs and any(field in e for e in errs), errs


def test_evidence_valid_cases():
    assert evidence().errors() == []
    assert evidence(status="absent", strength="none", explanation="aucun lieu").errors() == []
    assert evidence(status="not_computed", strength=None, reason="filtered_out", explanation=None).errors() == []


@pytest.mark.parametrize("ts", ["2026-12-02T09:19:32", "2026-12-02T09:19:32+01:00", "02/12/2026", "2026-12-02"])
def test_dates_must_be_utc_iso(ts):
    assert any("observed_at" in e for e in candidate(observations=[
        Observation(source="certstream", observed_at=ts, date_precision="second",
                    hostname="journal-fictif.fr", raw_ref="x")]).errors())


def test_day_precision_must_be_midnight():
    c = candidate(observations=[Observation(source="afnic_daily", observed_at="2026-12-02T09:00:00Z",
                                            date_precision="day", hostname="journal-fictif.fr", raw_ref="x")])
    assert any("date_precision" in e for e in c.errors())


def test_observation_hostname_must_be_listed():
    c = candidate(hostnames=["journal-fictif.fr"])
    assert any("www.journal-fictif.fr" in e for e in c.errors())


def test_synthetic_needs_a_note():
    assert any("note" in e for e in candidate(provenance=Provenance(kind="synthetic", note="")).errors())


def test_alert_day_is_first_observation_utc_day():
    c = candidate()
    assert alert_day(c) == "2026-12-02"
    early = Observation(source="certstream", observed_at="2026-12-01T23:59:59Z", date_precision="second",
                        hostname="journal-fictif.fr", raw_ref="x")
    assert alert_day(candidate(observations=[*c.observations, early])) == "2026-12-01"


def test_alert_review_defaults_to_unreviewed():
    a = Alert(alert_id="alert:journal-fictif.fr:none", candidate_id="cand:journal-fictif.fr",
              alert_day="2026-12-02", alerted=False, evidence_ids=[], provenance=FICTIF)
    assert a.review.decision == "unreviewed" and a.errors() == []


def test_review_decision_needs_reviewer_and_date():
    assert any("reviewer" in e for e in Review(decision="dismissed").errors())
    assert Review(decision="dismissed", reviewer="analyste-1", reviewed_at="2026-12-02T11:00:00Z").errors() == []


def test_jsonl_error_names_line_and_field(tmp_path):
    p = tmp_path / "evidence.jsonl"
    rows = [evidence().to_dict(), evidence().to_dict(), {**evidence().to_dict(), "status": "maybe"}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"ligne 3.*status"):
        read_jsonl(p, Evidence)


def test_jsonl_unknown_field_is_an_error(tmp_path):
    p = tmp_path / "c.jsonl"
    p.write_text(json.dumps({**candidate().to_dict(), "verdict": "malveillant"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="verdict"):
        read_jsonl(p, Candidate)


def test_jsonl_gzip_roundtrip(tmp_path):
    p = tmp_path / "candidates.jsonl.gz"
    write_jsonl(p, [candidate()])
    with gzip.open(p, "rt", encoding="utf-8") as f:
        assert json.loads(f.readline())["candidate_id"] == "cand:journal-fictif.fr"
    assert read_jsonl(p, Candidate) == [candidate()]


def test_write_refuses_invalid_record(tmp_path):
    with pytest.raises(ValueError, match="reason"):
        write_jsonl(tmp_path / "e.jsonl", [evidence(status="not_computed", strength=None)])
    assert not (tmp_path / "e.jsonl").exists()


@pytest.mark.parametrize("field, bad", [("provenance", None), ("provenance", "réel"), ("review", None)])
def test_jsonl_malformed_nested_field_names_the_line(tmp_path, field, bad):
    a = Alert(alert_id="alert:journal-fictif.fr:none", candidate_id="cand:journal-fictif.fr",
              alert_day="2026-12-02", alerted=False, evidence_ids=[], provenance=FICTIF)
    p = tmp_path / "alerts.jsonl"
    p.write_text(json.dumps({**a.to_dict(), field: bad}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=rf"ligne 1.*{field}"):
        read_jsonl(p, Alert)


def test_jsonl_unhashable_status_names_the_line(tmp_path):
    p = tmp_path / "evidence.jsonl"
    p.write_text(json.dumps({**evidence().to_dict(), "status": ["present"]}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ligne 1"):
        read_jsonl(p, Evidence)
