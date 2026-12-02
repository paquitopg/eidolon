"""Variantes « domaine » des noms de lieux du COG.

Un nom comme « L'Abergement-Clémenciat » apparaît dans un domaine sous des formes collées ou
à tirets, avec ou sans article, avec « saint » abrégé : on génère ces variantes de façon
déterministe. Aucune variante n'est inventée hors de ces règles.
"""
from __future__ import annotations

import re

from .normalize import folded_title

_SAINT = [(r"\bsaint\b", "st"), (r"\bsainte\b", "ste"), (r"\bsaints\b", "sts"), (r"\bsaintes\b", "stes")]


def compact(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s)


def hyphenated(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def name_variants(libelle: str, nccenr: str) -> list[str]:
    """Variantes ASCII pour la recherche dans un label de domaine (sans point).

    libelle : avec article (« L'Abergement-Clémenciat ») ; nccenr : sans article.
    Retourne des formes collées et à tirets, avec/sans article, avec/sans « saint » abrégé.
    """
    out: set[str] = set()
    for base in {folded_title(libelle), folded_title(nccenr)}:
        if not base:
            continue
        forms = {base}
        abbr = base
        for pat, rep in _SAINT:
            abbr = re.sub(pat, rep, abbr)
        forms.add(abbr)
        for f in forms:
            out.add(compact(f))
            out.add(hyphenated(f))
    return sorted(v for v in out if v)
