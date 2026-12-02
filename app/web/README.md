# app/web/ : front React de l'interface analyste

| | |
|---|---|
| **Tâches** | E02 (squelette), E03 (file d'alertes), E04 (fiche domaine), E05, E06 (vues graphes) |
| **Rôle** | Afficher la file d'alertes filtrable, la fiche d'un domaine et les boutons de revue. |
| **Lit** | l'API `app/api/` (uniquement via `src/api.js`) |
| **Écrit** | rien directement : les revues passent par `POST /api/alertes/{id}/revue` |
| **Règle** | Vocabulaire : « indice », « piste », jamais « faux média » ni « verdict ». Une donnée fictive est marquée « fictif ». Maquette de référence : E01 (`docs/produit/`). |

Construit par `make app` (Vite, dans `dist/`, ignoré par Git). Développement : `npm run dev`.
