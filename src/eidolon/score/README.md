# src/eidolon/score/ : Evidence → Alert

| | |
|---|---|
| **Tâches** | B06 (règles : v0, corroboration), B07 (régression v1) |
| **Rôle** | Combiner les indices d'un candidat en une alerte expliquée indice par indice. |
| **Lit** | des `Evidence` |
| **Écrit** | des `Alert` |
| **Règle** | On parle d'« indice d'usurpation », jamais de verdict. Un indice en erreur ou non calculé est affiché comme tel, jamais compté comme zéro. |

| Fichier | Tâche |
|---|---|
| `second_axe.py` | S8 (expérimental, `EIDOLON_S8=1`) : second axe « médias potentiellement inventés » (B02, B03, B04) ; complète l'explication, n'écrase pas l'indice ; doc : [docs/second_axe.md](../../../docs/second_axe.md) |
| `second_axe.toml` | S8 : coefficients, seuil ancré, familles |
| `regles_v0.py` | B06 : `scorer(evidences, candidats) -> list[Alert]` ; doc : [docs/score.md](../../../docs/score.md) |
| `regles_v0.toml` | B06 : poids et seuil d'alerte |
| `regles_corroboration.py` | B06 : règles par corroboration (score-c1.0.0), proposée pour remplacer V0, activée par `EIDOLON_SCORE=corroboration` ; même interface |
| `regles_corroboration.toml` | B06 : plafond, coefficients de corroboration, cohérence des identités, seuils de décision (par indice principal) |
| `__init__.py` | `scorer` : choisit la méthode (`v0` par défaut pendant la revue, `corroboration` sur demande) |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
