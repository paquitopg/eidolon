# src/eidolon/ : le produit

| | |
|---|---|
| **Tâches** | T01, T02 et toutes les briques ci-dessous |
| **Rôle** | Transformer les nouveaux domaines en alertes expliquées pour un analyste. |
| **Lit** | les fichiers préparés par `scripts/` dans `data/` |
| **Écrit** | `data/out/` |
| **Règle** | Le produit consomme les sorties de `scripts/`, il ne recalcule jamais les référentiels. |

| Fichier ou dossier | Tâches |
|---|---|
| `contract.py` | T01 contrat commun |
| `config.py` | chemins communs |
| `pipeline.py` | T02 chaîne de bout en bout |
| [sources/](sources/) | A07 |
| [reference/](reference/) | A05, A06, A08 |
| [indices/](indices/) | B01 à B05 |
| [score/](score/) | B06, B07 |
| [export/](export/) | E07, E08 |
| [coordination/](coordination/) | D01, D02, D04 |
| [conformite/](conformite/) | D03, F02 |


Responsables et statuts : [TODO.md](../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../docs/architecture-repo.md).
