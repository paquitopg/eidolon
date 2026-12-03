"""Interface : les dossiers du second axe S8 (data/out/second_axe/, hors contrat T01) sont consultables dans la file
et la fiche, y compris ceux qui n'ont aucune alerte d'usurpation. Fixtures du contrat, domaines fictifs."""
import json
import shutil

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient


def _s8(id_alerte, id_candidat, note, dossier):
    return {"id_candidat": id_candidat, "id_alerte": id_alerte, "jour_alerte": "2026-12-02", "version": "s8-0.1.0",
            "note": note, "dossier": dossier, "seuil": 56.25, "familles": 2,
            "contributions": {"b02": round(note * 0.4, 1), "infra": round(note * 0.6, 1)},
            "valeurs": {"b02": 0.8, "infra": 0.6}, "evaluees": ["b02", "infra"], "inconnues": ["contenu"],
            "hors_chaine": ["d02"], "borne_haute": 92.0}


@pytest.fixture
def sorties(tmp_path, monkeypatch):
    from eidolon import config
    from app.api import donnees
    fx = donnees.FIXTURES
    for nom, dossier in (("alertes", "alerts"), ("candidats", "candidates"), ("evidence", "evidence")):
        (tmp_path / dossier).mkdir()
        shutil.copy(fx / f"{nom}.jsonl", tmp_path / dossier / "2026-12-02.jsonl")
    monkeypatch.setattr(config, "SORTIES_ALERTES", tmp_path / "alerts")
    monkeypatch.setattr(config, "SORTIES_CANDIDATS", tmp_path / "candidates")
    monkeypatch.setattr(config, "SORTIES_EVIDENCE", tmp_path / "evidence")
    monkeypatch.delenv("EIDOLON_DONNEES", raising=False)
    monkeypatch.setenv("EIDOLON_REVUES", str(tmp_path / "revues.jsonl"))
    from app.api.main import app
    alertes = [json.loads(l) for l in (fx / "alertes.jsonl").read_text().splitlines() if l.strip()]
    levee = next(a for a in alertes if a["alerte"])
    non_levee = next(a for a in alertes if not a["alerte"] and a.get("indice_usurpation") is not None)
    return TestClient(app), tmp_path, levee, non_levee


def _ecrire(dossier, lignes):
    (dossier / "second_axe").mkdir(exist_ok=True)
    (dossier / "second_axe" / "2026-12-02.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lignes))


def test_sans_fichier_s8_rien_ne_change(sorties):
    c, _, _, _ = sorties
    r = c.get("/api/alertes").json()
    assert r["total"] == 17 and all(l["second_axe"] is None for l in r["alertes"])
    assert r["kpi"]["dossiers_s8"] == 0 and r["problemes"] == []


def test_dossier_exclusivement_s8_consultable(sorties):
    c, dossier, levee, non_levee = sorties
    _ecrire(dossier, [_s8(non_levee["id_alerte"], non_levee["id_candidat"], 58.0, True),
                      _s8(levee["id_alerte"], levee["id_candidat"], 40.0, False)])
    r = c.get("/api/alertes?dossiers_s8=true").json()
    assert [l["id_alerte"] for l in r["alertes"]] == [non_levee["id_alerte"]]
    ligne = r["alertes"][0]
    assert ligne["alerte"] is False and ligne["second_axe"]["dossier"] and ligne["second_axe"]["note"] == 58.0
    assert ligne["indice_usurpation"] == non_levee["indice_usurpation"]                # S7/B06 inchangé
    assert r["kpi"]["dossiers_s8"] == 1 and r["kpi"]["dossiers_s8_sans_alerte"] == 1
    f = c.get(f"/api/alertes/{non_levee['id_alerte']}").json()
    assert f["second_axe"]["contributions"] and f["second_axe"]["inconnues"] == ["contenu"]
    assert f["alerte"]["alerte"] is False                                                # pas une alerte S7


def test_tri_par_note_s8_sans_note_a_la_fin(sorties):
    c, dossier, levee, non_levee = sorties
    _ecrire(dossier, [_s8(non_levee["id_alerte"], non_levee["id_candidat"], 58.0, True),
                      _s8(levee["id_alerte"], levee["id_candidat"], 70.0, True)])
    r = c.get("/api/alertes?tri=note_s8&par_page=100").json()
    notes = [l["second_axe"]["note"] if l["second_axe"] else None for l in r["alertes"]]
    assert notes[:2] == [70.0, 58.0] and all(n is None for n in notes[2:])


def test_ligne_s8_invalide_signalee(sorties):
    c, dossier, _, non_levee = sorties
    _ecrire(dossier, [_s8(non_levee["id_alerte"], non_levee["id_candidat"], 58.0, True), {"id_alerte": "cassée"}])
    r = c.get("/api/alertes").json()
    assert r["kpi"]["dossiers_s8"] == 1
    assert len(r["problemes"]) == 1 and "second_axe" in r["problemes"][0]


def test_cache_suit_le_fichier_s8(sorties):
    c, dossier, _, non_levee = sorties
    assert c.get("/api/alertes").json()["kpi"]["dossiers_s8"] == 0
    _ecrire(dossier, [_s8(non_levee["id_alerte"], non_levee["id_candidat"], 58.0, True)])
    assert c.get("/api/alertes").json()["kpi"]["dossiers_s8"] == 1                      # nouveau passage S8 pris en compte
