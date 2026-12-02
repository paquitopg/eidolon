"""Tests du score V0 (B06) : Evidence → Alert, sur les fixtures du contrat. Domaines fictifs sauf mention."""
import copy
from pathlib import Path

import pytest

from eidolon.contract import Alert, Candidate, Evidence, Provenance, lire_jsonl
from eidolon.score.regles_v0 import CONFIG, calculer, charger_config, scorer

FIX = Path(__file__).parent / "fixtures" / "contract"


@pytest.fixture(scope="module")
def cfg():
    return charger_config()


@pytest.fixture(scope="module")
def fx():
    return {"c": lire_jsonl(FIX / "candidats.jsonl", Candidate), "e": lire_jsonl(FIX / "evidence.jsonl", Evidence)}


@pytest.fixture(scope="module")
def alertes(fx, cfg):
    return {a.id_candidat: a for a in scorer(fx["e"], fx["c"], cfg)}


def _ev(indice, statut, valeur=None, raison=None, cand="cand:x-fictif.fr"):
    force = {"calculé": "forte", "absent": "aucune"}.get(statut)
    return Evidence(id_evidence=f"ev:{indice}:t:{cand[5:]}", id_candidat=cand, nom_hote=cand[5:], indice=indice,
                    version_indice="t", statut=statut, calcule_le="2026-12-02T10:00:00Z",
                    provenance=Provenance("fictif", "test"), force=force, valeur=valeur, raison=raison,
                    explication=None if statut == "non_calculé" else "phrase de test.")


def _cand(cand="cand:x-fictif.fr"):
    return Candidate.depuis_dict({
        "id_candidat": cand, "domaine_enregistrable": cand[5:], "noms_hote": [cand[5:]],
        "observations": [{"source": "afnic_quotidien", "observe_le": "2026-12-01T00:00:00Z", "precision_date": "jour",
                          "nom_hote": cand[5:], "ref_brute": "test"}],
        "provenance": {"nature": "fictif", "note": "test"}})


# ---------- configuration
def test_config_par_defaut(cfg):
    assert cfg["indices"] == ["nom", "visuel", "contenu", "infra"]
    assert cfg["seuil_alerte"] == 90


def test_config_refuse_indices_en_double(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text(CONFIG.read_text().replace('indices = ["nom", "visuel"', 'indices = ["nom", "nom"'))
    with pytest.raises(ValueError, match="noms distincts"):
        charger_config(p)


# ---------- cœur du calcul
def test_calculer_tous_les_indices(cfg):
    r = calculer({"nom": 1.0, "visuel": 0.8, "contenu": 0.4, "infra": 0.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(55)
    assert r["contributions"] == {"nom": 25, "visuel": 20, "contenu": 10, "infra": 0}
    assert r["alerte"] is False


def test_non_compte_sort_du_total(cfg):
    # nom seul disponible : il pèse 1/1
    r = calculer({"nom": 0.9, "visuel": None, "contenu": None}, cfg)
    assert r["indice_usurpation"] == pytest.approx(90)
    assert r["alerte"] is True


@pytest.mark.parametrize("valeurs,attendu", [
    ({"nom": 0.8, "visuel": 0.6}, 70),                              # 2 disponibles : 1/2 chacun
    ({"nom": 0.9, "visuel": 0.6, "infra": 0.0}, 50),                # 3 disponibles : 1/3 chacun
    ({"nom": 0.9, "visuel": 0.6, "contenu": None, "infra": 0.3}, 60),  # non calculé : hors du compte
])
def test_poids_egaux_entre_disponibles(cfg, valeurs, attendu):
    r = calculer(valeurs, cfg)
    assert r["indice_usurpation"] == pytest.approx(attendu)
    n = sum(v is not None for v in valeurs.values())
    assert all(c == pytest.approx(100 * valeurs[k] / n, abs=0.05) for k, c in r["contributions"].items())


def test_absent_compte_pour_zero(cfg):
    r = calculer({"nom": 0.9, "infra": 0.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(45)


def test_rien_ne_compte(cfg):
    r = calculer({"nom": None, "indice_sans_poids": 1.0}, cfg)
    assert r["indice_usurpation"] is None and r["alerte"] is False


def test_contributions_somment_a_l_indice(cfg):
    r = calculer({"nom": 0.7, "visuel": 0.33, "contenu": 0.91}, cfg)
    assert sum(r["contributions"].values()) == pytest.approx(r["indice_usurpation"], abs=0.2)


def test_valeur_hors_bornes(cfg):
    with pytest.raises(ValueError):
        calculer({"nom": 1.5}, cfg)


# ---------- statuts du contrat
def test_erreur_et_non_calcule_ne_comptent_pas(cfg):
    evs = [_ev("nom", "calculé", 0.8), _ev("infra", "erreur"), _ev("contenu", "non_calculé", raison="filtré")]
    a = scorer(evs, [_cand()], cfg)[0]
    assert a.indice_usurpation == pytest.approx(80)
    assert "infra en erreur, hors du total" in a.explication
    assert "contenu non calculé (filtré), hors du total" in a.explication


def test_plusieurs_noms_hote_garde_le_plus_fort(cfg):
    evs = [_ev("nom", "absent", 0.0), _ev("nom", "calculé", 0.6)]
    evs[1] = Evidence(**{**evs[1].__dict__, "id_evidence": "ev:nom:t:www.x-fictif.fr", "nom_hote": "www.x-fictif.fr"})
    a = scorer(evs, [_cand()], cfg)[0]
    assert a.indice_usurpation == pytest.approx(60)
    assert len(a.ids_evidence) == 2


def test_evidence_sans_candidat(cfg):
    with pytest.raises(ValueError, match="sans Candidate"):
        scorer([_ev("nom", "calculé", 0.5, cand="cand:autre-fictif.fr")], [_cand()], cfg)


# ---------- fixtures du contrat
def test_une_alerte_valide_par_candidat(fx, alertes):
    assert list(alertes) == [c.id_candidat for c in fx["c"]]
    for a in alertes.values():
        assert a.erreurs() == [], a.id_alerte
        assert Alert.depuis_dict(a.vers_dict()) == a


def test_fixtures_valeurs(alertes):
    assert alertes["cand:liberation.xyz"].indice_usurpation == pytest.approx(90)
    assert alertes["cand:liberation.xyz"].alerte is True
    assert alertes["cand:presse-a-fictif.fr"].indice_usurpation == pytest.approx(60)
    assert alertes["cand:quotidiens-exemple-fictif.online"].alerte is False
    # nom absent (0) + infra filtrée (hors total)
    assert alertes["cand:cuisine-fictif.fr"].indice_usurpation == 0
    # nom non calculé, aucun autre indice pondéré
    assert alertes["cand:actu-ville-fictif.fr"].indice_usurpation is None
    assert alertes["cand:lanouvellerepublique.fr"].indice_usurpation is None


def test_fixtures_champs(fx, alertes, cfg):
    a = alertes["cand:gouv.fm"]
    assert a.id_alerte == f"alert:gouv.fm:{cfg['version']}"
    assert a.jour_alerte == "2023-06-01"
    assert a.versions == {"score": cfg["version"], "indices": {"nom": "0.0.0-exemple"}}
    assert a.contributions == {"nom": 90}
    assert a.provenance.nature == "fictif"  # Evidence fictive → Alert fictive


def test_vocabulaire(alertes):
    for a in alertes.values():
        texte = a.explication.lower()
        assert "suspect" not in texte and "faux média" not in texte and "verdict" not in texte
        assert texte.startswith(("alerte :", "sous le seuil :", "pas d'indice d'usurpation"))
