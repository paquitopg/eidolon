"""Tests : contrat Candidate → Evidence → Alert, et Revue (enregistrements, validation, JSONL).
Domaines d'exemple fictifs."""
import gzip
import json

import pytest

from eidolon.contract import (Alert, Candidate, Evidence, Observation, Provenance, Revue, ecrire_jsonl,
                              jour_alerte, lire_jsonl, revues_courantes)

FICTIF = Provenance(nature="fictif", note="exemple de test")


def candidat(**kw):
    obs = [
        Observation(source="certstream", observe_le="2026-12-02T09:19:32Z", precision_date="seconde",
                    nom_hote="www.journal-fictif.fr", ref_brute="certstream/2026-12-02/09.jsonl.gz:12",
                    certificat={"emetteur": "/CN=R1", "serie": "0A1B", "valide_des": "2026-12-02T08:00:00Z"}),
        Observation(source="afnic_quotidien", observe_le="2026-12-02T00:00:00Z", precision_date="jour",
                    nom_hote="journal-fictif.fr", ref_brute="afnic/quotidien/20261202_CREA_fr.txt:3"),
    ]
    d = dict(id_candidat="cand:journal-fictif.fr", domaine_enregistrable="journal-fictif.fr",
             noms_hote=["journal-fictif.fr", "www.journal-fictif.fr"], observations=obs, provenance=FICTIF)
    d.update(kw)
    return Candidate(**d)


def evidence(**kw):
    d = dict(id_evidence="ev:commune_presse:0.1.0:journal-fictif.fr", id_candidat="cand:journal-fictif.fr",
             nom_hote="journal-fictif.fr", indice="commune_presse", version_indice="0.1.0",
             statut="calculé", force="faible", valeur=0.4, explication="« fictif » + « journal »",
             calcule_le="2026-12-02T10:00:00Z", provenance=FICTIF)
    d.update(kw)
    return Evidence(**d)


def alerte(**kw):
    d = dict(id_alerte="alert:journal-fictif.fr:none", id_candidat="cand:journal-fictif.fr",
             jour_alerte="2026-12-02", alerte=False, ids_evidence=[], provenance=FICTIF)
    d.update(kw)
    return Alert(**d)


def test_aller_retour_candidat():
    c = candidat()
    assert c.erreurs() == []
    assert Candidate.depuis_dict(json.loads(json.dumps(c.vers_dict()))) == c


@pytest.mark.parametrize("kw, champ", [
    (dict(statut="non_calculé", force=None, valeur=None), "raison"),
    (dict(statut="absent", force="faible", valeur=None), "force"),
    (dict(statut="absent", force="aucune", valeur=0.4), "valeur"),
    (dict(valeur=None), "valeur"),
    (dict(valeur=1.5), "valeur"),
    (dict(statut="non_calculé", force=None, raison="filtré", valeur=0.1), "valeur"),
    (dict(statut="calculé", explication=None), "explication"),
    (dict(statut="calculé", raison="filtré"), "raison"),
    (dict(statut="non_calculé", raison="filtré", force="aucune", valeur=None), "force"),
    (dict(statut="erreur", force=None, valeur=None, explication=None), "explication"),
    (dict(statut="erreur", force="faible", valeur=None), "force"),
    (dict(statut="erreur", force=None, valeur=None, raison="filtré"), "raison"),
    (dict(statut="peut-être"), "statut"),
])
def test_regles_de_statut(kw, champ):
    errs = evidence(**kw).erreurs()
    assert errs and any(champ in e for e in errs), errs


def test_cas_valides():
    assert evidence().erreurs() == []
    assert evidence(statut="absent", force="aucune", valeur=0.0, explication="aucun lieu").erreurs() == []
    assert evidence(statut="non_calculé", force=None, valeur=None, raison="filtré", explication=None).erreurs() == []
    assert evidence(statut="erreur", force=None, valeur=None, explication="IndexError : list index").erreurs() == []


@pytest.mark.parametrize("ts", ["2026-12-02T09:19:32", "2026-12-02T09:19:32+01:00", "02/12/2026", "2026-12-02"])
def test_dates_en_utc_iso(ts):
    assert any("observe_le" in e for e in candidat(observations=[
        Observation(source="certstream", observe_le=ts, precision_date="seconde",
                    nom_hote="journal-fictif.fr", ref_brute="x")]).erreurs())


def test_precision_jour_exige_minuit():
    c = candidat(observations=[Observation(source="afnic_quotidien", observe_le="2026-12-02T09:00:00Z",
                                           precision_date="jour", nom_hote="journal-fictif.fr", ref_brute="x")])
    assert any("precision_date" in e for e in c.erreurs())


def test_nom_hote_observe_doit_etre_liste():
    c = candidat(noms_hote=["journal-fictif.fr"])
    assert any("www.journal-fictif.fr" in e for e in c.erreurs())


def test_fictif_exige_une_note():
    assert any("note" in e for e in candidat(provenance=Provenance(nature="fictif", note="")).erreurs())


def test_jour_alerte_est_le_jour_utc_de_la_premiere_observation():
    c = candidat()
    assert jour_alerte(c) == "2026-12-02"
    tot = Observation(source="certstream", observe_le="2026-12-01T23:59:59Z", precision_date="seconde",
                      nom_hote="journal-fictif.fr", ref_brute="x")
    assert jour_alerte(candidat(observations=[*c.observations, tot])) == "2026-12-01"


@pytest.mark.parametrize("kw, champ", [
    (dict(indice_usurpation=72, explication="nom identique", versions={}), "versions"),
    (dict(indice_usurpation=72, versions={"score": "v0"}), "explication"),
    (dict(indice_usurpation=140, explication="x", versions={"score": "v0"}), "indice_usurpation"),
    (dict(alerte="oui"), "alerte"),
    (dict(jour_alerte="02/12/2026"), "jour_alerte"),
])
def test_regles_d_alerte(kw, champ):
    assert alerte().erreurs() == []
    assert alerte(indice_usurpation=72, explication="nom identique", versions={"score": "v0"}).erreurs() == []
    assert any(champ in e for e in alerte(**kw).erreurs())


def revue(**kw):
    d = dict(id_alerte="alert:journal-fictif.fr:score-exemple-0", id_candidat="cand:journal-fictif.fr",
             decision="écarté", auteur="analyste-1", revu_le="2026-12-02T11:00:00Z")
    d.update(kw)
    return Revue(**d)


def test_revue_rattachee_au_candidat():
    assert revue().erreurs() == []
    assert any("id_candidat" in e for e in revue(id_candidat="journal-fictif.fr").erreurs())
    assert any("id_candidat" in e for e in revue(id_candidat="cand:autre-fictif.fr").erreurs())


def test_revue_courante_par_candidat_survit_au_changement_de_score():
    v0 = revue(decision="indéterminé", revu_le="2026-12-02T11:00:00Z")
    v1 = revue(id_alerte="alert:journal-fictif.fr:score-v1", decision="confirmé", revu_le="2026-12-03T09:00:00Z")
    autre = revue(id_alerte="alert:autre-fictif.fr:none", id_candidat="cand:autre-fictif.fr")
    assert revues_courantes([v1, autre, v0]) == {"cand:journal-fictif.fr": v1, "cand:autre-fictif.fr": autre}


def test_revue():
    assert Revue(id_alerte="alert:x:v0", id_candidat="cand:x", decision="écarté", auteur="analyste-1",
                 revu_le="2026-12-02T11:00:00Z").erreurs() == []
    assert any("auteur" in e for e in Revue(id_alerte="alert:a:v0", id_candidat="cand:a", decision="écarté", auteur="",
                                             revu_le="2026-12-02T11:00:00Z").erreurs())
    assert any("decision" in e for e in Revue(id_alerte="alert:a:v0", id_candidat="cand:a", decision="non_revue", auteur="x",
                                               revu_le="2026-12-02T11:00:00Z").erreurs())


def test_revue_a_approfondir_avec_elements_manquants(tmp_path):
    """0.5 : statut de la maquette E01 ; une revue 0.4 (sans elements_manquants) se relit toujours."""
    r = revue(decision="à approfondir", elements_manquants="Contenu du site non collecté.")
    assert r.erreurs() == []
    p = tmp_path / "revues.jsonl"
    ancienne = {k: v for k, v in revue().vers_dict().items() if k != "elements_manquants"} | {"version_contrat": "contrat-0.4.0"}
    p.write_text(__import__("json").dumps(ancienne, ensure_ascii=False) + "\n", encoding="utf-8")
    ecrire_jsonl(p, [r], ajouter=True)
    lues = lire_jsonl(p, Revue)
    assert [x.decision for x in lues] == ["écarté", "à approfondir"] and lues[0].elements_manquants == ""


def test_revues_ajoutees_a_la_suite(tmp_path):
    p = tmp_path / "revues.jsonl"
    r1 = Revue(id_alerte="alert:x:v0", id_candidat="cand:x", decision="indéterminé", auteur="a", revu_le="2026-12-02T11:00:00Z")
    r2 = Revue(id_alerte="alert:x:v0", id_candidat="cand:x", decision="confirmé", auteur="a", revu_le="2026-12-02T12:00:00Z")
    ecrire_jsonl(p, [r1])
    ecrire_jsonl(p, [r2], ajouter=True)
    assert lire_jsonl(p, Revue) == [r1, r2]


def test_jsonl_erreur_nomme_ligne_et_champ(tmp_path):
    p = tmp_path / "evidence.jsonl"
    lignes = [evidence().vers_dict(), evidence().vers_dict(), {**evidence().vers_dict(), "statut": "peut-être"}]
    p.write_text("\n".join(json.dumps(r) for r in lignes) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"ligne 3.*statut"):
        lire_jsonl(p, Evidence)


def test_jsonl_champ_inconnu_refuse(tmp_path):
    p = tmp_path / "c.jsonl"
    p.write_text(json.dumps({**candidat().vers_dict(), "verdict": "malveillant"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="verdict"):
        lire_jsonl(p, Candidate)


def test_jsonl_gzip_aller_retour(tmp_path):
    p = tmp_path / "candidats.jsonl.gz"
    ecrire_jsonl(p, [candidat()])
    with gzip.open(p, "rt", encoding="utf-8") as f:
        assert json.loads(f.readline())["id_candidat"] == "cand:journal-fictif.fr"
    assert lire_jsonl(p, Candidate) == [candidat()]


def test_ecriture_refuse_un_enregistrement_invalide(tmp_path):
    with pytest.raises(ValueError, match="raison"):
        ecrire_jsonl(tmp_path / "e.jsonl", [evidence(statut="non_calculé", force=None, valeur=None)])
    assert not (tmp_path / "e.jsonl").exists()


@pytest.mark.parametrize("champ, mauvais", [("provenance", None), ("provenance", "réel")])
def test_jsonl_objet_imbrique_mal_forme(tmp_path, champ, mauvais):
    p = tmp_path / "alertes.jsonl"
    p.write_text(json.dumps({**alerte().vers_dict(), champ: mauvais}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=rf"ligne 1.*{champ}"):
        lire_jsonl(p, Alert)


def test_jsonl_statut_non_hachable(tmp_path):
    p = tmp_path / "evidence.jsonl"
    p.write_text(json.dumps({**evidence().vers_dict(), "statut": ["calculé"]}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ligne 1"):
        lire_jsonl(p, Evidence)
