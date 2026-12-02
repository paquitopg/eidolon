# evaluation/ : C01 à C06

**Rôle :** mesurer le produit : rappel sur RRN par catégorie (C03), alertes par jour (C04), revue manuelle (C05).
**Lit :** `data/rrn_certificats.csv`, `data/crtsh/`, les sorties de `data/out/`.
**Règle :** `evaluation/` importe `eidolon`, jamais l'inverse. C'est le seul endroit où la vérité terrain est lue.
