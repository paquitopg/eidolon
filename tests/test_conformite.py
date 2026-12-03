"""D03 : journal des passages et pseudonymisation (F02, docs/conformite-cnil.md, sections 3 et 5)."""
import json
import re

import pytest

from eidolon import pipeline
from eidolon.conformite import journal
from eidolon.conformite.pseudonymisation import CleAbsente, normaliser, pseudonymiser
from eidolon.contract import Candidate, lire_jsonl

from test_chaine_t02 import CANDIDATS, CONTEXTE, _ok, indices  # noqa: F401  (fixture réutilisée)

CLE = "cle-de-test-fictive-0123456789"


# ------------------------------------------------------------------ pseudonymisation
def test_pseudonyme_stable_et_normalise():
    assert pseudonymiser("@Jean_Dupont", "telegram", CLE) == pseudonymiser(" jean_dupont ", "Telegram", CLE)


def test_pseudonyme_change_avec_la_cle_et_la_plateforme():
    p = pseudonymiser("compte_fictif", "telegram", CLE)
    assert p != pseudonymiser("compte_fictif", "telegram", CLE + "x")
    assert p != pseudonymiser("compte_fictif", "bluesky", CLE)
    assert re.fullmatch(r"ps_telegram_[0-9a-f]{20}", p)


def test_pseudonyme_ne_contient_pas_l_identifiant():
    assert "compte_fictif" not in pseudonymiser("compte_fictif", "telegram", CLE)


def test_pas_de_cle_pas_de_pseudonyme(monkeypatch):
    monkeypatch.delenv("EIDOLON_CLE_PSEUDO", raising=False)
    with pytest.raises(CleAbsente):
        pseudonymiser("compte_fictif", "telegram")
    with pytest.raises(CleAbsente):
        pseudonymiser("compte_fictif", "telegram", "courte")
    monkeypatch.setenv("EIDOLON_CLE_PSEUDO", CLE)
    assert pseudonymiser("compte_fictif", "telegram") == pseudonymiser("compte_fictif", "telegram", CLE)


def test_normaliser():
    assert normaliser("@ＪEAN") == "jean"


# ------------------------------------------------------------------ journal
def test_journal_d_un_passage_sans_nom_de_domaine(indices, tmp_path):  # noqa: F811
    indices([("t_ok", _ok("t_ok"))])
    r = pipeline.analyser(CANDIDATS, CONTEXTE, {"vues": 30, "rejet : ip_host": 2})
    src = tmp_path / "20261130_CREA_fr.txt"
    src.write_text("fictif\n", encoding="utf-8")
    debut = journal.maintenant()
    e = journal.entree(debut, journal.maintenant(), "test", [src], resultat=r, sortie=tmp_path)
    chemin = journal.ecrire(e, tmp_path)
    ligne = json.loads(chemin.read_text(encoding="utf-8").splitlines()[-1])
    for champ in ("run_id", "debut_utc", "fin_utc", "statut", "declencheur", "sources", "fenetre_utc", "volumes",
                  "versions", "expiration_utc", "purge"):
        assert champ in ligne, champ
    assert ligne["statut"] == "ok" and ligne["volumes"]["candidats"] == len(CANDIDATS)
    assert ligne["volumes"]["rejets"] == {"rejet : ip_host": 2}
    assert ligne["sources"][0]["fichier"] == src.name and len(ligne["sources"][0]["sha256"]) == 16
    texte = chemin.read_text(encoding="utf-8")
    assert not any(c.domaine_enregistrable in texte for c in CANDIDATS)  # F02 : aucun nom de domaine


def test_journal_d_un_echec(tmp_path):
    e = journal.entree(journal.maintenant(), journal.maintenant(), "test", [], erreur=ValueError("panne fictive"))
    journal.ecrire(e, tmp_path)
    journal.ecrire(e, tmp_path)  # ajouté à la suite, jamais réécrit
    lignes = (tmp_path / "journal.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 2 and json.loads(lignes[0])["statut"] == "erreur"
    assert "panne fictive" in json.loads(lignes[0])["erreur"]


def test_journal_echec_masque_les_noms_de_domaine(tmp_path):
    """F02 : un message d'erreur de validation du contrat contient un domaine ; le journal, conservé
    30 jours, ne doit en écrire AUCUN."""
    err = ValueError("id_candidat : attendu « cand:exemple-reel.fr » ; www.exemple-reel.fr manquant")
    e = journal.entree(journal.maintenant(), journal.maintenant(), "test", [], erreur=err)
    assert "exemple-reel.fr" not in e["erreur"] and "<domaine>" in e["erreur"]
    assert e["erreur"].startswith("ValueError")  # le type d'erreur reste lisible


def test_la_commande_journalise(tmp_path):
    """python -m eidolon.pipeline écrit une ligne de journal à côté des sorties (journée Afnic réelle si présente)."""
    from pathlib import Path
    jours = sorted((Path(__file__).resolve().parents[1] / "data" / "afnic" / "quotidien").glob("*_CREA_fr.txt"))
    if not jours:
        pytest.skip("données absentes : lancer `make donnees`")
    pipeline.main(["--afnic", str(jours[-1]), "--sortie", str(tmp_path)])
    ligne = json.loads((tmp_path / "journal.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert ligne["statut"] == "ok" and ligne["volumes"]["candidats"] > 0
    assert sum(len(lire_jsonl(f, Candidate)) for f in (tmp_path / "candidates").glob("*.jsonl.gz")) == ligne["volumes"]["candidats"]
