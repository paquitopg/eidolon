"""Tests du jeu fictif (evaluation/jeu_fictif.py) : valide pour le contrat, entièrement « fictif », sans doublon,
chaque scénario présent. La chaîne complète (evaluation/c03_fictif.py) demande les modèles de B04 et B05 : hors tests."""
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "evaluation"))
import jeu_fictif as jf  # noqa: E402

from eidolon import pipeline  # noqa: E402


def test_jeu_fictif(tmp_path):
    jf.ecrire(jf.construire(random.Random(jf.GRAINE)), tmp_path)
    candidats = pipeline.lire_fictifs(tmp_path / "candidats.jsonl")   # refuse tout candidat non « fictif »
    assert all(not c.erreurs() for c in candidats)
    domaines = [c.domaine_enregistrable for c in candidats]
    assert len(domaines) == len(set(domaines))
    cle = list(csv.DictReader(open(tmp_path / "cle.csv", encoding="utf-8")))
    assert {l["domaine"] for l in cle} == set(domaines)
    assert {l["attendu"] for l in cle} == {"S7", "S8", "aucun"}
    par = Counter(l["scenario"] for l in cle)
    assert par["ordinaire"] == 250 and par["s7_rafale_infra"] == 9
    sites = json.loads((tmp_path / "sites.json").read_text(encoding="utf-8"))
    assert set(sites) == set(domaines)
    assert all((tmp_path / "pages" / d / "index.html").exists() for d in domaines)
    refs = list(csv.DictReader(open(tmp_path / "references_fictives.csv", encoding="utf-8")))
    assert all((tmp_path / "logos" / r["domaine"] / "logo.png").exists() for r in refs)
    # les rafales partagent un certificat, à moins d'une heure d'écart
    rafale = [c for c in candidats if c.domaine_enregistrable.startswith("orvanne-matin.") and
              c.domaine_enregistrable.split(".")[1] in ("online", "ltd", "pics")]
    assert len({c.observations[0].certificat["serie"] for c in rafale}) == 1


def test_jeu_fictif_reproductible(tmp_path):
    a = jf.construire(random.Random(jf.GRAINE))
    b = jf.construire(random.Random(jf.GRAINE))
    assert [s["domaine"] for s in a.sites] == [s["domaine"] for s in b.sites]
    assert [s["titres"] for s in a.sites] == [s["titres"] for s in b.sites]
