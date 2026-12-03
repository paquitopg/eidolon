import json
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient
from eidolon import config


def test_coordination(tmp_path, monkeypatch):
    from app.api.main import app
    monkeypatch.setattr(config, "SORTIES", tmp_path)
    client = TestClient(app)
    assert client.get("/api/coordination").json() == {"statut": "non_disponible"}
    chemin = tmp_path / "coordination" / "graphe.json"
    chemin.parent.mkdir()
    g = {"statut": "calcule", "provenance": "fictif",
         "nodes": [{"id": "a.test", "community": 0}, {"id": "b.test", "community": 0}],
         "edges": [{"source": "a.test", "target": "b.test", "weight": 2}],
         "communities": [{"id": 0, "size": 2}], "evenements": [{"texte": "non exposé"}]}
    chemin.write_text(json.dumps(g))
    r = client.get("/api/coordination")
    assert r.status_code == 200
    assert len(r.json()["nodes"]) == 2
    assert "evenements" not in r.json()
    g["provenance"] = "réel"
    chemin.write_text(json.dumps(g))
    assert client.get("/api/coordination").status_code == 422
    g["provenance"] = "fictif"
    g["edges"][0]["target"] = "inconnu.test"
    chemin.write_text(json.dumps(g))
    assert client.get("/api/coordination").status_code == 422
    chemin.write_text("{")
    assert client.get("/api/coordination").status_code == 422
