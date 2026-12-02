"""B04 : réglage des seuils de l'indice de contenu sur le corpus RSS réel (A08), sans vérité terrain.

Les médias de référence servent de témoins légitimes : chacun est traité comme un candidat, comparé
aux autres médias (son propre domaine écarté, comme pour un candidat). On mesure :
- la part de titres repris (au sens de l'indice) chez ces médias légitimes, par seuil sémantique ;
- la répartition de cette part entre médias, pour placer PART_MOYENNE et PART_FORTE au-dessus d'eux.

Ni RRN (sites morts) ni CopyCop (liste non publiée) : ce réglage dit seulement où se trouvent les
médias légitimes. Usage : .venv/bin/python -I evaluation/b04_seuils.py [AAAA-MM-JJTHH:MM:SSZ]
Sortie : un tableau Markdown, recopié dans evaluation/b04_seuils.md.
"""
import sys
from collections import defaultdict

import numpy as np
from rapidfuzz import fuzz, process, utils

from eidolon.indices import contenu
from eidolon.reference.charger import corpus_rss

TITRES_MIN = 10  # médias avec moins de titres : part trop bruitée


def main(jusqu_a: str) -> None:
    corpus = corpus_rss(jusqu_a, contenu.FENETRE_JOURS)
    titres = [a["titre"] for a in corpus]
    domaines = np.array([a["domaine"] for a in corpus])
    meme = domaines[:, None] == domaines[None, :]
    v = np.asarray(contenu.encoder_e5(titres))
    cos = v @ v.T
    cos[meme] = -1
    gra = process.cdist(titres, titres, scorer=fuzz.ratio, processor=utils.default_process, workers=8) / 100
    gra[meme] = -1
    meilleur_cos, meilleur_gra = cos.max(1), gra.max(1)
    hasard = cos[np.triu(~meme, 1)]

    print(f"Corpus : {len(corpus)} titres, {len(set(domaines))} médias, jusqu'au {jusqu_a}.\n")
    print(f"Paires au hasard (médias différents), cosinus : médiane {np.median(hasard):.3f}, "
          f"99e centile {np.percentile(hasard, 99):.3f}, 99,99e {np.percentile(hasard, 99.99):.3f}.")
    print(f"Copier-coller (graphèmes ≥ {contenu.SEUIL_GRAPHEME}) : {(meilleur_gra >= contenu.SEUIL_GRAPHEME).mean():.1%} des titres.\n")
    print("| seuil sémantique | titres repris (tous médias) | part par média : médiane | 90e centile | max |")
    print("|---|---|---|---|---|")
    for s in (0.88, 0.90, 0.92, 0.94, 0.96):
        repris = (meilleur_gra >= contenu.SEUIL_GRAPHEME) | (meilleur_cos >= s)
        par = defaultdict(list)
        for d, r in zip(domaines, repris):
            par[d].append(r)
        parts = np.array([np.mean(r) for r in par.values() if len(r) >= TITRES_MIN])
        print(f"| {s:.2f} | {repris.mean():.1%} | {np.median(parts):.2f} | {np.percentile(parts, 90):.2f} | {parts.max():.2f} |")


if __name__ == "__main__":
    from eidolon.pipeline import maintenant_utc
    main(sys.argv[1] if len(sys.argv) > 1 else maintenant_utc())
