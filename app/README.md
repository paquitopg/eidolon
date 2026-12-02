# app/ : interface analyste

| | |
|---|---|
| **Tâches** | MVP : E02 (choix du front), E03 (file d'alertes), E04 (fiche domaine), E05, E06 (vues graphes) |
| **Rôle** | Montrer les alertes à l'analyste et enregistrer sa revue (confirmer, écarter, indéterminé). |
| **Lit** | `data/out/` |
| **Écrit** | les décisions de revue, dans `data/out/revues.jsonl` (chemin : `config.REVUES` ; format : `Revue` du contrat, `ecrire_jsonl(..., ajouter=True)`) |
| **Règle** | L'interface lit, elle ne calcule rien. E02 : FastAPI (`app/api/`) + React (`app/web/`). Une donnée fictive porte toujours le badge « fictif ». |

## Lancer

```bash
make installer        # une fois : .venv et dépendances Python (dont requirements-app.txt)
make app              # construit le front (Node.js 18+) et ouvre http://127.0.0.1:8000
make app DONNEES=fixtures   # forcer les fixtures du contrat, même si data/out/ existe
```

Sans `data/out/alerts/` (T02 pas encore lancé), l'interface montre les fixtures de `tests/fixtures/contract/` ; leurs revues vont dans `data/out/revues_fixtures.jsonl`, jamais dans `revues.jsonl`. Documentation de l'API : http://127.0.0.1:8000/api/docs. Pour travailler sur le front avec rechargement automatique : `make app` dans un terminal, `cd app/web && npm run dev` dans un autre (http://127.0.0.1:5173).


Responsables et statuts : [TODO.md](../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../docs/architecture-repo.md).
