"""Lexiques de presse.

SEED_PRESS_LEXICON_V0 : lexique a priori (53 mots), écrit sans regarder les domaines positifs
du benchmark. Il sert de base provisoire tant que `press_lexicon_v1` (annoté) n'existe pas.
"""
from __future__ import annotations

from pathlib import Path

SEED_PRESS_LEXICON_V0 = tuple(sorted(set("""
journal journaux gazette echo echos courrier nouvelles nouvelle republicain depeche presse hebdo hebdomadaire
quotidien quotidienne magazine mag revue lettre info infos actu actus actualite actualites news tribune
observateur independant voix reveil progres semaine bulletin chronique cahiers express matin soir post
times reporter informateur messager petit libre libere avenir telegramme liberte populaire courier daily
""".split())))


def load_lexicon(spec: str) -> tuple[frozenset[str], str]:
    """`seed` → lexique a priori v0 ; sinon chemin vers press_lexicon_v1.csv (colonne `item`, unigrammes)."""
    if spec == "seed":
        return frozenset(SEED_PRESS_LEXICON_V0), "seed-v0"
    import pandas as pd
    df = pd.read_csv(Path(spec), dtype=str, keep_default_na=False)
    terms = {t.replace(" ", "") for t in df["item"] if t}
    return frozenset(terms), f"annotated:{Path(spec).name}"
