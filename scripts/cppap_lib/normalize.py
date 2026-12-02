"""Normalisation des titres de presse.

normalized_title : NFKC, ponctuation typographique unifiée, casefold, espaces, ponctuation de bord.
folded_title     : normalized_title sans diacritiques, ligatures œ/æ développées.
title_core       : folded_title sans article initial (le, la, les, l', the).
Les fonctions sont pures et idempotentes.
"""
from __future__ import annotations

import re
import unicodedata

_APOS = dict.fromkeys(map(ord, "’‘ʼ`´′"), "'")
_QUOTES = dict.fromkeys(map(ord, "«»“”„‟"), '"')
_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_TRANSLATE = {**_APOS, **_QUOTES, **_DASHES}
_EDGE = " \"'.,;:!?-_*·•()[]{}/\\|"
_LIGATURES = str.maketrans({"œ": "oe", "æ": "ae"})
_LEADING_ARTICLE = re.compile(r"^(?:(?:les|le|la|the)\s+|l'\s*)(?=\S)")
_TOKEN = re.compile(r"[a-z0-9]+")


def normalize_title(s: str | None) -> str:
    if s is None:
        return ""
    s = unicodedata.normalize("NFKC", s).translate(_TRANSLATE).casefold()
    s = re.sub(r"\s+", " ", s).strip(_EDGE)
    return s


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", s).translate(_LIGATURES)


def folded_title(s: str | None) -> str:
    return fold(normalize_title(s))


def title_core(s: str | None) -> str:
    f = folded_title(s)
    core = _LEADING_ARTICLE.sub("", f, count=1).strip(_EDGE)
    return core or f


def tokens(folded: str) -> list[str]:
    """Tokens alphanumériques ASCII d'un titre déjà plié (l'apostrophe sépare : l'equipe → l, equipe)."""
    return _TOKEN.findall(folded)
