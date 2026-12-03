from datetime import datetime, timedelta, timezone
import pytest
from eidolon.coordination.graphe import construire_graphe, Config

def events():
    start = datetime(2026,12,1,tzinfo=timezone.utc)
    return [dict(entity_id=d,content_id=str(i),
                 timestamp=(start+timedelta(hours=3*i,seconds=offset)).isoformat(),
                 provenance="fictif")
            for i in range(6) for d,offset in [("a",0),("b",20),("c",7200)]]

def test_reproductible_et_doublons():
    e = events()
    g = construire_graphe(e,provenance="fictif")
    assert g == construire_graphe(list(reversed(e))+e,provenance="fictif")
    assert {(x["source"],x["target"]) for x in g["edges"]} == {("a","b")}

def test_dates_absentes():
    g = construire_graphe([dict(entity_id="a",content_id="x",timestamp=None)],
                           provenance="fictif")
    assert g["sans_date"] == 1
    assert g["statut"] == "donnees_insuffisantes"
    assert not g["edges"]

def test_provenance_et_fuseau():
    e = events()[0]
    with pytest.raises(ValueError):
        construire_graphe([dict(e,provenance="réel")],provenance="fictif")
    with pytest.raises(ValueError):
        construire_graphe([dict(e,timestamp="2026-12-01T10:00:00")],provenance="fictif")

def test_bloc_degenere():
    e = [dict(entity_id=d,content_id=str(i),timestamp=f"2026-12-0{i+1}T10:00:00Z")
         for i in range(3) for d in ("a","b")]
    g = construire_graphe(e,provenance="fictif",config=Config(permutations=99))
    assert g["paires_testees"] == 1
    assert not g["edges"]
