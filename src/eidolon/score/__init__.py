"""Score : Evidence → Alert. Documentation : docs/score.md.

Méthode utilisée par la chaîne (pipeline.py), choisie par la variable d'environnement EIDOLON_SCORE :
- « v0 » (défaut pendant la revue) : regles_v0.py, score-v0.9.0, gardé tel quel comme référence reproductible ;
- « corroboration » : regles_corroboration.py, score-c1.0.0, à activer explicitement (EIDOLON_SCORE=corroboration).
  Son activation par défaut sera décidée par Dan et Paco après la revue.

Les deux ont la même interface : scorer(evidences, candidats) -> list[Alert].
"""
from __future__ import annotations

import os

METHODES = ("v0", "corroboration")
DEFAUT = "v0"


def methode() -> str:
    m = os.environ.get("EIDOLON_SCORE", DEFAUT)
    if m not in METHODES:
        raise ValueError(f"EIDOLON_SCORE : « {m} » inconnu ({', '.join(METHODES)})")
    return m


def scorer(evidences, candidats, cfg: dict | None = None):
    """Applique la méthode choisie par EIDOLON_SCORE (lue à chaque appel)."""
    if methode() == "v0":
        from eidolon.score.regles_v0 import scorer as _scorer
    else:
        from eidolon.score.regles_corroboration import scorer as _scorer
    return _scorer(evidences, candidats, cfg)
