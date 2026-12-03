"""T05 : scripts/verifier_service.py dit ce qui manque, sans accès réseau."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verifier_service.py"


def charger(tmp_path):
    spec = importlib.util.spec_from_file_location("verifier_service", SCRIPT)
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    v.DATA = tmp_path / "data"   # service vide : rien n'est encore installé
    v.RACINE = tmp_path
    return v


def test_service_vide_pas_pret(tmp_path):
    v = charger(tmp_path)
    c = {x["controle"]: x for x in v.controles()}
    assert set(c) == {"python", "donnees", "ressources", "sorties", "front", "api", "modele_b04"}
    for nom in ("donnees", "sorties", "front"):
        assert not c[nom]["ok"] and c[nom]["correction"], nom
    assert not c["ressources"]["obligatoire"] and not c["modele_b04"]["obligatoire"]
    assert v.main() == 1


def test_donnees_presentes(tmp_path):
    v = charger(tmp_path)
    (v.DATA / "afnic" / "quotidien").mkdir(parents=True)
    (v.DATA / "afnic" / "quotidien" / "20261130_CREA_fr.txt").write_text("fictif\n")
    (v.DATA / "reference" / "psl" / "abc").mkdir(parents=True)
    (v.DATA / "reference" / "psl" / "abc" / "public_suffix_list.dat").write_text("fr\n")
    c = {x["controle"]: x for x in v.controles()}
    assert c["donnees"]["ok"] and c["donnees"]["correction"] == ""
