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
