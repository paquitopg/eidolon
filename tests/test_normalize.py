"""T1 — Normalisation des titres (entrées synthétiques)."""
import pytest

from cppap_lib.normalize import folded_title, normalize_title, title_core, tokens

CASES = [
    # id, entrée, normalized_title, folded_title
    ("T1.1", "Le  Monde ", "le monde", "le monde"),
    ("T1.2", "L’Équipe", "l'équipe", "l'equipe"),
    ("T1.3", "« Ouest–France »", "ouest-france", "ouest-france"),
    ("T1.4", "ＭＡＧＡＺＩＮＥ", "magazine", "magazine"),
    ("T1.5", "Straße", "strasse", "strasse"),
    ("T1.6", "   ", "", ""),
    ("T1.8", "Cœur de Ville !", "cœur de ville", "coeur de ville"),
    ("T1.9", "LE RÉPUBLICAIN LORRAIN", "le républicain lorrain", "le republicain lorrain"),
    ("T1.10", "Ça m’intéresse", "ça m'intéresse", "ca m'interesse"),
]


@pytest.mark.parametrize("cid,raw,norm,folded", CASES, ids=[c[0] for c in CASES])
def test_normalize(cid, raw, norm, folded):
    assert normalize_title(raw) == norm
    assert folded_title(raw) == folded


def test_none():
    assert normalize_title(None) == "" and folded_title(None) == ""


@pytest.mark.parametrize("raw", [c[1] for c in CASES] + ["«L'Écho»", "  --Le Point--  ", "Les Échos"])
def test_idempotence_T1_7(raw):
    n = normalize_title(raw)
    assert normalize_title(n) == n
    f = folded_title(raw)
    assert folded_title(f) == f


@pytest.mark.parametrize("raw,core", [
    ("Le Monde", "monde"), ("L'Équipe", "equipe"), ("Les Échos", "echos"),
    ("The Conversation", "conversation"), ("Lettre A", "lettre a"), ("Le", "le"), ("La", "la"),
])
def test_title_core(raw, core):
    assert title_core(raw) == core


def test_tokens():
    assert tokens(folded_title("L’Écho Républicain 2026")) == ["l", "echo", "republicain", "2026"]
