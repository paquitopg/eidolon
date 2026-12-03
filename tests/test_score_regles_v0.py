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
    assert cfg["poids"] == {"nom": 0.25, "visuel": 0.25, "contenu": 0.25, "infra": 0.25}
    assert cfg["seuil_alerte"] == 90
    assert cfg["appoint"] == ["infra", "contenu"]


def test_config_refuse_appoint_sans_poids(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text(CONFIG.read_text().replace('appoint = ["infra", "contenu"]', 'appoint = ["commune_presse"]'))
    with pytest.raises(ValueError, match="appoint"):
        charger_config(p)


def test_config_refuse_poids_faux(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text(CONFIG.read_text().replace("nom     = 0.25", "nom     = 0.50"))
    with pytest.raises(ValueError, match="somme 1"):
        charger_config(p)


# ---------- cœur du calcul
def test_calculer_tous_les_indices(cfg):
    r = calculer({"nom": 1.0, "visuel": 0.8, "contenu": 0.4, "infra": 0.6}, cfg)
    assert r["indice_usurpation"] == pytest.approx(70)
    assert r["contributions"] == {"nom": 25, "visuel": 20, "contenu": 10, "infra": 15}
    assert r["alerte"] is False


def test_non_compte_sort_du_total(cfg):
    # nom seul compte : son poids devient tout le total
    r = calculer({"nom": 0.9, "visuel": None, "contenu": None}, cfg)
    assert r["indice_usurpation"] == pytest.approx(90)
    assert r["alerte"] is True


def test_absent_compte_pour_zero(cfg):
    r = calculer({"nom": 0.9, "visuel": 0.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(45)


def test_appoint_absent_ne_compte_pas(cfg):
    # pas de groupe d'infrastructure ne prouve rien (RRN 2023-2025 n'en a pas) : hors du total
    r = calculer({"nom": 0.9, "infra": 0.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(90) and r["alerte"] is True
    assert r["comptes"] == ["nom"]


def test_appoint_qui_trouve_renforce(cfg):
    r = calculer({"nom": 0.9, "infra": 0.6, "visuel": 1.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(83.3, abs=0.1)


def test_contenu_absent_ne_fait_pas_baisser_le_nom(cfg):
    # B04 : un site lu sans actualité reprise (hameçonnage, page vide) ne prouve rien
    r = calculer({"nom": 0.9, "contenu": 0.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(90) and r["alerte"] is True


def test_appoint_seul_ne_declenche_jamais(cfg):
    r = calculer({"infra": 1.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(100) and r["alerte"] is False
    r = calculer({"infra": 1.0, "nom": None, "visuel": 0.0}, cfg)
    assert r["alerte"] is False


def test_appoint_seul_ne_declenche_jamais_meme_avec_des_poids_asymetriques():
    """Trouvé en explorant la chaîne : avec des poids où l'appoint domine, un indice non-appoint
    « absent » (valeur 0, mais présent dans `comptes`) ne doit pas suffire à déclencher l'alerte —
    il faut qu'un AUTRE indice apporte un vrai signal. Pas atteignable avec les poids de production
    (0.25 partout), mais rien ne l'empêche structurellement si les poids sont recalibrés (B07)."""
    cfg = {"poids": {"nom": 0.05, "infra": 0.95}, "appoint": ["infra"], "seuil_alerte": 90, "version": "test"}
    r = calculer({"nom": 0.0, "infra": 1.0}, cfg)
    assert r["indice_usurpation"] == pytest.approx(95) and r["alerte"] is False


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


def test_appoint_calcule_a_zero_n_explique_sans_crash(cfg):
    """Un indice d'appoint « calculé » à 0.0 est exclu du total (comme un absent) : scorer ne doit pas
    planter (KeyError) en cherchant sa contribution absente, et l'explication le dit « hors du total »."""
    a = scorer([_ev("nom", "calculé", 0.9), _ev("infra", "calculé", 0.0)], [_cand()], cfg)[0]
    assert "infra" not in a.contributions and a.indice_usurpation == pytest.approx(90)
    assert "infra 0.00 (indice d'appoint), hors du total" in a.explication


def test_version_enregistree_est_celle_de_l_evidence_retenue(cfg):
    """versions['indices'] porte la version de l'Evidence retenue pour le score, pas la dernière vue."""
    v1 = Evidence(**{**_ev("nom", "calculé", 0.9).__dict__, "version_indice": "v1", "id_evidence": "ev:nom:v1:x"})
    v2 = Evidence(**{**_ev("nom", "erreur").__dict__, "version_indice": "v2", "id_evidence": "ev:nom:v2:x"})
    a = scorer([v1, v2], [_cand()], cfg)[0]
    assert a.versions["indices"]["nom"] == "v1"  # l'Evidence calculée retenue, pas l'erreur vue en dernier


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
