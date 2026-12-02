"""Tests : C02, couverture TLS et .fr des domaines RRN (domaines fictifs)."""
import importlib.util
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("c02", RACINE / "evaluation" / "c02_couverture.py")
c02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c02)
EXTRAIT = RACINE / "tests" / "fixtures" / "evaluation" / "rrn_certificats_extrait.csv"


def test_comptes():
    m = c02.mesurer(c02.lire(EXTRAIT))
    assert m["total"] == 7
    assert m["mesures"] == 6                 # l'échec crt.sh est exclu du dénominateur
    assert m["echecs"] == 1
    assert m["avec_certificat"] == 5         # dont les certificats d'un ancien propriétaire
    assert m["dates"] == 5                   # domaines mesurés avec une date de création, avec ou sans certificat
    assert m["certificat_apres_creation"] == 3
    assert m["fr"] == 2 and m["fr_avec_certificat"] == 2


def test_delais_en_jours():
    m = c02.mesurer(c02.lire(EXTRAIT))
    assert m["delais"] == [0, 1, 30]
    assert m["delai_median"] == 1 and m["sous_1_jour"] == 2 and m["sous_7_jours"] == 2


def test_rapport_cite_ses_sources_et_ses_limites():
    texte = c02.rapport(c02.mesurer(c02.lire(EXTRAIT)), EXTRAIT)
    assert "5 / 6" in texte and "3 / 5" in texte and "2 / 7" in texte
    assert "rrn_certificats_extrait.csv" in texte and "ancien propriétaire" in texte
