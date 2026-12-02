# app/ : interface analyste

| | |
|---|---|
| **Tâches** | MVP : E02 (choix du front), E03 (file d'alertes), E04 (fiche domaine), E05, E06 (vues graphes) |
| **Rôle** | Montrer les alertes à l'analyste et enregistrer sa revue (confirmer, écarter, indéterminé). |
| **Lit** | `data/out/` |
| **Écrit** | les décisions de revue, dans `data/out/revues.jsonl` (chemin : `config.REVUES` ; format : `Revue` du contrat, `ecrire_jsonl(..., ajouter=True)`) |
| **Règle** | L'interface lit, elle ne calcule rien. **Dossier vide tant que E02 n'est pas tranché** (Streamlit, ou FastAPI + front dans `app/api/` et `app/web/`). |


Responsables et statuts : [TODO.md](../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../docs/architecture-repo.md).
