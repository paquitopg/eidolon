# src/eidolon/export/ : exports

| | |
|---|---|
| **Tâches** | **Hors MVP** (P1) : E07 (STIX), E08 (table DISARM-FR) |
| **Rôle** | Produire un bundle STIX 2.1 importable dans OpenCTI. |
| **Lit** | des `Alert` |
| **Écrit** | un bundle STIX |
| **Règle** | Chaque technique DISARM citée a une source. |

| Fichier | Tâche | Profil |
|---|---|---|
| `stix.py` | E07 | technique |
| `disarm.csv` | E08 | non technique : une ligne par indice et par technique DISARM-FR, avec la source |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
