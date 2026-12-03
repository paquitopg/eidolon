"""Extraction du texte des pages archivées (evaluation/collecte_wayback.py), cas relevés en revue de la PR #67."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from collecte_wayback import extraire  # noqa: E402

ARTICLE = "Texte de l'article, assez long pour être gardé."


def test_element_vide_dans_le_pied_de_page_ne_masque_pas_la_suite():
    assert ARTICLE in extraire(f"<footer><hr></footer><p>{ARTICLE}</p>")["texte"]


def test_image_dans_le_menu_ne_masque_pas_les_paragraphes():
    assert ARTICLE in extraire(f"<nav><img src=x></nav><p>{ARTICLE}</p>")["texte"]


def test_menu_profond_exclu():
    html = f"<nav><ul><li><a><span>Accueil Politique</span></a></li></ul></nav><main><p>{ARTICLE}</p></main>"
    t = extraire(html)["texte"]
    assert "Accueil" not in t and ARTICLE in t


def test_balises_non_fermees():
    t = extraire(f"<div><p>Premier paragraphe<li>élément</div><p>{ARTICLE}")["texte"]
    assert "Premier paragraphe" in t and ARTICLE in t


def test_titre_et_scripts():
    r = extraire(f"<title>Mon site</title><script>var x = 'cache';</script><p>{ARTICLE}</p>")
    assert r["titre"] == "Mon site" and "cache" not in r["texte"]


# ---- Reprise après un échec de la Wayback Machine (revue PR #67, #2)
import json  # noqa: E402
import urllib.error  # noqa: E402

import pytest  # noqa: E402

import collecte_wayback as cw  # noqa: E402


def _cdx(tmp_path, lignes):
    (tmp_path / "cdx.jsonl").write_text("".join(json.dumps(l) + "\n" for l in lignes), encoding="utf-8")


def test_echec_et_absence_ne_sont_pas_confondus(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "SORTIE", tmp_path)
    (tmp_path / "pages" / "a.fr").mkdir(parents=True)
    (tmp_path / "pages" / "a.fr" / "20250101000000.html.gz").write_bytes(b"")
    _cdx(tmp_path, [
        {"domaine": "a.fr", "choix": "v2", "nb_captures": 3, "retenues": ["20250101000000"]},  # ancienne, page là
        {"domaine": "b.fr", "choix": "v2", "nb_captures": 0, "retenues": []},  # ancienne : panne ou rien ?
        {"domaine": "c.fr", "choix": "v2", "nb_captures": 2, "retenues": ["20250101000000"]},  # page absente
        {"domaine": "d.fr", "choix": "v2", "nb_captures": 0, "retenues": [], "complet": True},  # nouvelle : rien
    ])
    assert cw.deja_faits() == {"a.fr", "d.fr"}


def test_une_ligne_sure_l_emporte(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "SORTIE", tmp_path)
    _cdx(tmp_path, [{"domaine": "b.fr", "groupe": "faux_rrn", "choix": "v2", "nb_captures": 0, "retenues": []},
                    {"domaine": "b.fr", "groupe": "faux_rrn", "choix": "v2", "nb_captures": 0, "retenues": [],
                     "complet": True}])
    assert cw.deja_faits() == {"b.fr"} and len(cw.lignes_cdx()) == 1 and cw.lignes_cdx()[0]["complet"]


def test_panne_leve_abandon_et_404_rend_none(monkeypatch):
    monkeypatch.setattr(cw, "PAUSE", 0)
    monkeypatch.setattr(cw.time, "sleep", lambda s: None)
    monkeypatch.setattr(cw, "journal", lambda m: None)

    def panne(req, timeout):
        raise urllib.error.URLError("coupé")
    monkeypatch.setattr(cw.urllib.request, "urlopen", panne)
    with pytest.raises(cw.Abandon):
        cw.obtenir("https://web.archive.org/x")

    def absente(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "absente", {}, None)
    monkeypatch.setattr(cw.urllib.request, "urlopen", absente)
    assert cw.obtenir("https://web.archive.org/x") is None
