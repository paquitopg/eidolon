"""Contrôle des dictionnaires partagés B01/B02 : mode dégradé (avertissement) et mode strict (exception)."""
import hashlib

import pytest

from eidolon.indices import nom as N
from eidolon.reference import dictionnaires as D


def _racine(tmp_path, contenus):
    for nom, contenu in contenus.items():
        p = tmp_path / D.DICTIONNAIRES[nom][0]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(contenu)
    return tmp_path


def test_absents_avertissement_par_defaut(tmp_path, monkeypatch):
    monkeypatch.delenv(D.VARIABLE_STRICTE, raising=False)
    with pytest.warns(RuntimeWarning, match="web2 absent.*lexique383 absent"):
        assert D.controler(tmp_path) == {"web2": "absent", "lexique383": "absent"}


def test_empreinte_differente_detectee(tmp_path, monkeypatch):
    monkeypatch.delenv(D.VARIABLE_STRICTE, raising=False)
    racine = _racine(tmp_path, {"web2": b"autre\nliste", "lexique383": b"abc"})
    with pytest.warns(RuntimeWarning, match="différent"):
        assert set(D.controler(racine).values()) == {"différent"}


@pytest.mark.parametrize("par", ["variable", "argument"])
def test_mode_strict_echoue(tmp_path, monkeypatch, par):
    if par == "variable":
        monkeypatch.setenv(D.VARIABLE_STRICTE, "1")
    with pytest.raises(D.RessourcesNonConformes, match="recuperer_ressources_b01"):
        D.controler(tmp_path, strict=True if par == "argument" else None)


def test_strict_desactive_explicitement(tmp_path, monkeypatch):
    monkeypatch.setenv(D.VARIABLE_STRICTE, "0")
    assert not D.mode_strict()
    with pytest.warns(RuntimeWarning):
        D.controler(tmp_path)


def test_conformes_silencieux(tmp_path, monkeypatch):
    monkeypatch.setenv(D.VARIABLE_STRICTE, "1")
    contenus = {nom: b"x" for nom in D.DICTIONNAIRES}
    racine = _racine(tmp_path, contenus)
    monkeypatch.setattr(D, "DICTIONNAIRES", {nom: (rel, hashlib.sha256(b"x").hexdigest())
                                             for nom, (rel, _) in D.DICTIONNAIRES.items()})
    assert set(D.controler(racine).values()) == {"ok"}


def test_b01_strict_echoue_avant_tout_chargement(tmp_path, monkeypatch):
    """B01 en mode strict refuse de construire son contexte sans les dictionnaires évalués."""
    monkeypatch.setenv(D.VARIABLE_STRICTE, "1")
    with pytest.raises(D.RessourcesNonConformes, match="B01"):
        N.construire_contexte(tmp_path)
