"""E06/D02 : l'exemple fictif de coordination servi par l'interface est exploitable et honnête.

`graphe_coordination_fictif.json` est committé tout prêt (déterministe), donc l'onglet
« Coordination » marche sans génération ni dépendance au moment de la démo. On vérifie son
contenu, et — si networkx est là — qu'il reste bien reproductible depuis son corpus.
"""
import json
from pathlib import Path

import pytest

DEMO = Path(__file__).parent / "fixtures" / "demo"
GRAPHE = DEMO / "graphe_coordination_fictif.json"
CORPUS = DEMO / "coordination_fictif.json"
TEMOIN = "brest-quotidien-independant.fr"


def _graphe():
    return json.loads(GRAPHE.read_text(encoding="utf-8"))


def test_exemple_est_marque_fictif():
    assert _graphe()["provenance"] == "fictif"


def test_une_communaute_de_sites_coordonnes():
    g = _graphe()
    assert g["statut"] == "calcule"
    assert len(g["communities"]) >= 1
    assert g["edges"], "aucun lien : la démo n'aurait rien à montrer"
    assert all(e["p_value_ajustee"] <= 0.05 for e in g["edges"])


def test_le_temoin_reste_isole():
    g = _graphe()
    assert all(TEMOIN not in (e["source"], e["target"]) for e in g["edges"])
    temoin = next(n for n in g["nodes"] if n["id"] == TEMOIN)
    assert temoin["community"] is None


def test_exemple_reproductible_depuis_le_corpus():
    # Garde-fou anti-dérive : le graphe committé doit rester celui que produit le corpus.
    pytest.importorskip("networkx")
    pytest.importorskip("rapidfuzz")
    from eidolon.coordination.pipeline import analyser
    d = json.loads(CORPUS.read_text(encoding="utf-8"))
    regen = analyser(d["publications"], domaines_signales=d["domaines_signales"],
                     provenance=d["provenance"], encodeur=False)
    attendu = _graphe()
    assert len(regen["edges"]) == len(attendu["edges"])
    assert len(regen["communities"]) == len(attendu["communities"])
