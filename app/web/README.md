# app/web/ : front React de l'interface analyste

| | |
|---|---|
| **Rôle** | Afficher la vue d'ensemble, la file d'alertes filtrable, la fiche d'un domaine avec sa revue, la coordination et la propagation. |
| **Lit** | l'API `app/api/` (uniquement via `src/api.js`), qui lit `data/out/` |
| **Écrit** | rien directement : les revues passent par `POST /api/alertes/{id}/revue` |
| **Règle** | Vocabulaire : « indice », « piste », jamais « faux média » ni « verdict ». Une donnée fictive est marquée « fictif ». Le front ne calcule aucun score et n'appelle aucun service extérieur. |

Construit par `make app` (Vite, dans `dist/`, ignoré par Git). Développement : `npm run dev` (proxy `/api` vers le port 8000).

## Écrans et fichiers

Les fichiers restent à plat dans `src/` : la règle du `Makefile` qui reconstruit `dist/` ne surveille que `src/*`.

| Route | Écran | Fichiers |
|---|---|---|
| `#/` | Vue d'ensemble (accueil) | `VueEnsemble.jsx` |
| `#/file` | File d'alertes, filtres, tri et pagination côté serveur | `File.jsx` |
| `#/alerte/<id>` | Fiche : synthèse, indices, infrastructure, contenu, observations, revue | `Fiche.jsx`, `Infrastructure.jsx`, `Contenu.jsx`, `Revue.jsx` |
| `#/coordination` | Graphe de coordination | `Coordination.jsx` |
| `#/propagation` | Propagation Bluesky entre comptes | `Propagation.jsx` |

Communs : `Coque.jsx` (en-tête, navigation, bandeau d'état), `commun.jsx` (libellés du contrat, formats, petits composants), `style.css` (système de design). Polices Figtree et IBM Plex Mono auto-hébergées (`@fontsource`, importées dans `main.jsx`).

## Système de design et migration éventuelle vers le DSFR

Le front utilise un système de design **indépendant** : identité Eidolon, police Figtree, badge « Prototype » et mention « pas un service officiel de l'État ». Il s'inspire de principes publics de conception institutionnelle : grille de 4 px, angles droits, en-tête blanc, hiérarchie typographique, contrastes AA. Il **n'utilise aucune ressource du système de design de l'État** (DSFR) : ni code, ni police Marianne, ni bloc-marque, ni pictogramme.

Les modalités d'utilisation du DSFR (§ 7, 10, 11, 14 et 46-48 de `doc/legal/cgu.md` du paquet `@gouvfr/dsfr`) le réservent aux sites des services de l'État en `.gouv.fr` et aux opérateurs de l'État après agrément. Elles soumettent toute création ou refonte à l'agrément du SIG et précisent que télécharger les ressources vaut acceptation. **Aucune migration sans autorisation écrite et éligibilité confirmée.**

Pour rendre une éventuelle migration mécanique :

| Eidolon (`style.css`, composants) | Équivalent DSFR |
|---|---|
| Jetons sémantiques `--texte*`, `--bleu`, `--rouge`, `--ambre`, `--bord*`, `--fond` | couleurs fonctionnelles (`--text-*`, `--background-*`, `--border-*`) |
| Espacements `--e1`… `--e12` (grille de 4 px) | espacements `1v`… `12v` |
| `Coque.jsx` : `.entete`, `.marque`, `.recherche-globale` | `fr-header` (bloc-marque, nom du service, accès rapides, recherche) |
| `.nav`, `.nav-liste` | `fr-nav` (navigation principale) |
| `.pied` | `fr-footer` |
| `.bouton`, `.bouton-secondaire`, `.lien-bouton` | `fr-btn`, `fr-btn--secondary`, `fr-link` |
| `.saisie`, `.champ`, `.interrupteur` | `fr-input`, `fr-select`, `fr-toggle` |
| `.tableau`, `.pagination` | `fr-table`, `fr-pagination` |
| `.etiquette`, `.motif`, `.fictif`, `.puce` | `fr-badge`, `fr-tag` (`fr-tag--dismiss` pour les filtres actifs) |
| `.onglets`, `.onglet` | `fr-tabs` |
| `.msg-*` | `fr-alert` / `fr-notice` |
| `.panneau`, `.kpi` | `fr-card`, `fr-tile` |
| `.fil` | `fr-breadcrumb` |

La logique (`api.js`, `App.jsx`, calculs d'affichage de `commun.jsx`) est indépendante du style. Une migration remplacerait `style.css` et le balisage des composants de présentation, éventuellement par `@codegouvfr/react-dsfr` (licence MIT, compatible Vite), qui embarque `@gouvfr/dsfr`.
