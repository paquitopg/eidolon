# app/web/ : front React de l'interface analyste

| | |
|---|---|
| **Tâches** | E01 (maquette, refonte), E02 (squelette), E03 (file d'alertes), E04 (fiche domaine), E05 (infrastructure), E06 (coordination) |
| **Rôle** | Afficher la vue d'ensemble, la file d'alertes filtrable, la fiche d'investigation d'un domaine, la revue analyste et les investigations (graphe de coordination). |
| **Lit** | l'API `app/api/` (uniquement via `src/api.js`) |
| **Écrit** | rien directement : les revues passent par `POST /api/alertes/{id}/revue` |
| **Règle** | Vocabulaire : « indice », « piste », jamais « faux média » ni « verdict ». Une donnée fictive est marquée « fictif ». Le front ne calcule aucun score et n'appelle aucun service extérieur. Maquette de référence : E01 (`docs/produit/`). |

Construit par `make app` (Vite, dans `dist/`, ignoré par Git). Développement : `npm run dev` (proxy `/api` vers le port 8000).

## Écrans et fichiers

Les fichiers restent à plat dans `src/` : la règle du `Makefile` qui reconstruit `dist/` ne surveille que `src/*`.

| Route | Écran | Fichiers |
|---|---|---|
| `#/` | Vue d'ensemble (accueil) | `VueEnsemble.jsx` |
| `#/file` | File d'alertes, filtres, tri et pagination côté serveur, second axe S8 | `File.jsx` |
| `#/alerte/<id>` | Fiche d'investigation : synthèse, indices, infrastructure, contenu et visuel, observations, revue | `Fiche.jsx`, `Infrastructure.jsx`, `ContenuVisuel.jsx`, `Revue.jsx` |
| `#/investigations`, `#/coordination` | Investigations, graphe de coordination E06 | `Investigations.jsx`, `Coordination.jsx` |
| `#/sources`, `#/methodologie` | Pages documentaires | `Sources.jsx`, `Methodologie.jsx` |

Communs : `Coque.jsx` (en-tête, navigation, bandeau d'état), `commun.jsx` (libellés du contrat et de la maquette E01, formats, petits composants), `style.css` (système de design : palette Eidolon, composants). Polices Figtree et IBM Plex Mono auto-hébergées (`@fontsource`, importées dans `main.jsx`).

Le mode « fixtures » est celui de l'API (`make app DONNEES=fixtures`) : le front n'a pas d'adaptateur fictif.
