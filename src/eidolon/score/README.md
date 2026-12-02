# src/eidolon/score/ : Evidence → Alert

| | |
|---|---|
| **Tâches** | B06 (règles v0), B07 (régression v1) |
| **Rôle** | Combiner les indices d'un candidat en une alerte expliquée indice par indice. |
| **Lit** | des `Evidence` |
| **Écrit** | des `Alert` |
| **Règle** | On parle d'« indice d'usurpation », jamais de verdict. Un indice en erreur ou non calculé est affiché comme tel, jamais compté comme zéro. |

| Fichier | Tâche |
|---|---|
| `regles_v0.py` | B06 : `scorer(evidences, candidats) -> list[Alert]` ; doc : [docs/score.md](../../../docs/score.md) |
| `regles_v0.toml` | B06 : indices du score et seuil d'alerte |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
