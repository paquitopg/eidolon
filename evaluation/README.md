# evaluation/ : évaluation

| | |
|---|---|
| **Tâches** | C01 à C06 |
| **Rôle** | Mesurer le produit : catégories RRN (C01), couverture TLS (C02), rappel par catégorie (C03), alertes par jour (C04), revue manuelle (C05), comparaison des indices (C06). |
| **Lit** | `rrn_categories.csv` (C01 : 637 domaines RRN, catégorie, règle, notes), `data/rrn_certificats.csv`, `data/crtsh/`, `data/out/` |
| **Écrit** | des chiffres et rapports reproductibles |
| **Règle** | `evaluation/` importe `eidolon`, jamais l'inverse. C'est le seul endroit où la vérité terrain (RRN, CopyCop, Portal Kombat) est lue. Les seuils se règlent sur RRN 2022 seulement ; RRN 2023-2025 est réservé à la mesure (C03), une fois les seuils fixés. |


Responsables et statuts : [TODO.md](../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../docs/architecture-repo.md).
