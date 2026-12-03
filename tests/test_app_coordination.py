import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient
from eidolon import config
from app.api import coordination
from app.api.main import app


def test_coordination_instantane(tmp_path, monkeypatch):
    monkeypatch.setenv("EIDOLON_DONNEES", "fixtures")
    monkeypatch.setattr(config, "SORTIES", tmp_path)
    # Ni instantané calculé, ni exemple fictif : l'onglet est vide.
    monkeypatch.setattr(coordination, "EXEMPLE_FICTIF", tmp_path / "absent.json")
    client = TestClient(app)
    assert client.get("/api/coordination").json() == {"statut": "non_disponible"}
    chemin = tmp_path / "coordination" / "graphe.json"
    monkeypatch.setattr(coordination, "EXEMPLE_FICTIF", chemin)
    chemin.parent.mkdir()
    g = {"statut": "calcule", "provenance": "fictif",
         "nodes": [{"id": "presse-a-fictif.fr", "community": 0}, {"id": "presse-b-fictif.fr", "community": 0}],
         "edges": [{"source": "presse-a-fictif.fr", "target": "presse-b-fictif.fr", "weight": 2}],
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


def test_exemple_fictif_servi_par_defaut(tmp_path, monkeypatch):
    # Sans instantané calculé, l'API sert l'exemple fictif committé : l'onglet n'est jamais vide par défaut.
    monkeypatch.setattr(config, "SORTIES", tmp_path)
    r = TestClient(app).get("/api/coordination")
    assert r.status_code == 200
    j = r.json()
    assert j["provenance"] == "fictif"
    assert len(j["communities"]) >= 1
    assert j["edges"]


def test_perimetre_file(monkeypatch):
    from app.api import donnees
    monkeypatch.setenv("EIDOLON_DONNEES", "fixtures")
    d = donnees.charger()
    ids = {a.id_candidat.removeprefix("cand:") for a in donnees.alertes_courantes(d) if a.alerte}
    j = TestClient(app).get("/api/coordination").json()
    assert {n["id"] for n in j["nodes"]} <= ids
    assert j["domaines_signales"] == len(ids)


def test_pas_de_repli_fictif(tmp_path, monkeypatch):
    monkeypatch.setenv("EIDOLON_DONNEES", "sorties")
    monkeypatch.setattr(config, "SORTIES", tmp_path)
    assert TestClient(app).get("/api/coordination").json()["statut"] == "non_disponible"
