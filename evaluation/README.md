# evaluation/ : évaluation

| | |
|---|---|
| **Tâches** | C01 à C06 |
| **Rôle** | Mesurer le produit : catégories RRN (C01), couverture TLS (C02), rappel par catégorie (C03), alertes par jour (C04), revue manuelle (C05), comparaison des indices (C06). |
| **Lit** | `rrn_categories.csv` (C01 : 637 domaines RRN, catégorie, règle, notes), `data/rrn_certificats.csv`, `data/crtsh/`, `data/out/` |
| **Écrit** | des chiffres et rapports reproductibles |
| **Règle** | `evaluation/` importe `eidolon`, jamais l'inverse. C'est le seul endroit où la vérité terrain (RRN, CopyCop, Portal Kombat) est lue. Les seuils se règlent sur RRN 2022 seulement ; RRN 2023-2025 est réservé à la mesure (C03), une fois les seuils fixés. Protocole complet : [docs/evaluation-protocole.md](../docs/evaluation-protocole.md). |

| Script | Rôle |
|---|---|
| `rejeu.py` | A07b : rejoue CopyCop (avec la botte de foin des mêmes jours) et RRN (2022 réglage / 2023-2025 test) dans la chaîne T02 |
| `jeu_score.py` | jeu de domaines pour régler le score : valeurs des indices, étiquette, partie (entrainement, validation, test_rrn, test_copycop) |
| `collecte_wayback.py` | pages archivées (Wayback Machine) des faux sites et d'un échantillon de vrais médias : contenu, identifiants de suivi, mise en sommeil |


Responsables et statuts : [TODO.md](../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../docs/architecture-repo.md).
