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
| `nom.py` | B01 ressemblance du nom (MVP) |
| `commune_presse.py` | B02 caractère médiatique du nom (commune + presse élargi, règles ∪ n-grammes) : générateur de candidats, jamais déclencheur seul ; doc [indice-commune-presse.md](../../../docs/indice-commune-presse.md) (MVP) |
| `infra.py` | B03 infrastructure (MVP) |
| `contenu.py` | B04 contenu reformulé, méthode D3lta et `multilingual-e5-base` (P1, coûteux ; `pip install -e ".[contenu]"`, réglage : [evaluation/b04_seuils.md](../../../evaluation/b04_seuils.md)) |
| `visuel.py` | B05 ressemblance visuelle (**hors MVP**, P2) |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
