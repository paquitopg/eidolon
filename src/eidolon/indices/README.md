# src/eidolon/indices/ : indices de détection

| | |
|---|---|
| **Tâches** | B01 à B05 |
| **Rôle** | Chaque indice dit ce qu'il observe sur un candidat, avec une explication. |
| **Lit** | des `Candidate` et les référentiels |
| **Écrit** | des `Evidence` |
| **Règle** | Un fichier = un indice = une personne. Convention commune : [base.py](base.py). Un indice ne lit jamais la vérité terrain. |

| Fichier | Tâche |
|---|---|
| `nom.py` | B01 ressemblance du nom |
| `commune_presse.py` | B02 commune + presse (adaptateur de `cppap_lib.local_press_index`) |
| `infra.py` | B03 infrastructure |
| `contenu.py` | B04 contenu reformulé (D3lta) |
| `visuel.py` | B05 ressemblance visuelle (bonus) |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
