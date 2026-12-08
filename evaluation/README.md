# evaluation/ : évaluation

| | |
|---|---|
| **Rôle** | Mesurer le produit sur des campagnes documentées : rejeu de la chaîne, couverture TLS, réglage de B03, jeu du score. |
| **Lit** | `rrn_categories.csv` (637 domaines RRN, catégorie, règle, notes), `data/rrn_certificats.csv`, `data/afnic/`, `data/out/` |
| **Écrit** | des chiffres et rapports reproductibles, dans `data/evaluation/` (hors Git) ou en Markdown ici |
| **Règle** | `evaluation/` importe `eidolon`, jamais l'inverse. C'est le seul endroit où la vérité terrain (RRN, CopyCop, Portal Kombat) est lue. Les seuils de B03 se règlent sur RRN 2022 seulement. |

| Fichier | Rôle |
|---|---|
| `rejeu.py` | rejoue CopyCop (avec la botte de foin des mêmes jours) et RRN dans la chaîne |
| `jeu_score.py` | jeu de domaines pour régler le score : valeurs des indices, étiquette, partie |
| `b03_reglage.py`, `b03_reglage.md` | réglage des seuils de l'indice infra (B03) sur RRN 2022 |
| `c02_couverture.py`, `c02_couverture.md` | part des domaines RRN visibles dans les journaux de certificats |
| `rrn_categories.csv` | catégories des domaines RRN |
