---
title: Simplification d'eidolon après le hackathon - Plan
type: refactor
date: 2026-12-08
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Simplification d'eidolon après le hackathon - Plan

## Goal Capsule

- **Objective :** le seul mainteneur restant comprend tout le dépôt de bout en bout et le fait tourner (`make installer donnees pipeline test app`) sans outillage d'équipe, de démo ni de recherche abandonnée ; les alertes produites restent celles de la méthode de score retenue.
- **Means :** supprimer ce qui ne sert plus (démos, fonctions désactivées, scripts ponctuels, documentation d'équipe, branches), puis aplatir le code qui reste sans changer sa sortie (KTD1 à KTD7).
- **Autorité :** cette demande et les réponses du 2026-12-08, puis les règles de fond de [CLAUDE.md](../../CLAUDE.md) qui survivent (vocabulaire « indice »/« piste », vérité terrain seulement dans `evaluation/`, pas de secret versionné, données synthétiques jamais présentées comme réelles).
- **Arrêt :** s'arrêter et signaler si une suppression change les alertes d'une journée de référence au-delà de ce que R2 et KTD3 autorisent, ou si `src/eidolon/contract.py` doit changer.
- **Profil d'exécution :** une branche `refactor/simplification`, un commit par unité, une seule PR ouverte à la fin et seulement sur demande explicite (règle de CLAUDE.md). U1 (branches GitHub) se fait hors PR, après confirmation.
- **Qui finit :** l'exécutant (`ce-work`) jusqu'à U12 inclus ; le mainteneur fusionne.

---

## Product Contract

### Summary

On réduit eidolon à ce qu'un mainteneur seul fait tourner : la chaîne d'alertes (5 indices moins B05, score par corroboration), l'interface analyste sur les sorties locales, la coordination Bluesky, et une petite évaluation par rejeu. Tout le reste part : démo jury, fonctions expérimentales désactivées, constructeurs de référentiels déjà publiés sur S3, notebook, documentation d'équipe et branches GitHub. La documentation se ramène à un README, le contrat et une page de méthode.

### Problem Frame

Le dépôt a été écrit en une semaine par plusieurs équipes : environ 28 000 lignes de Python, 5 400 lignes de Markdown, 14 branches distantes, 17 cibles make. Une grande partie ne sert plus : la démo du jury, des fonctions jamais activées par défaut (priorisation, second axe S8, export STIX), un indice visuel (B05) qui rend toujours `non_calculé` en production mais charge torch à chaque passage, des scripts ponctuels dont les résultats sont sur S3, et des règles de coordination d'équipe (TODO.md, tables de propriété, plans). `make test` n'est même pas vert après `make installer` (networkx manque) ni sans `data/` (un chargement mort lit un parquet). Pour un seul mainteneur, ce poids rend chaque changement lent et risqué.

### Requirements

**Chaîne d'alertes**
- R1. `make pipeline` produit les alertes d'une journée avec la méthode de score par corroboration (S7), seule méthode restante.
- R2. Sur une journée de référence, les alertes après simplification sont identiques à celles d'avant calculées avec S7, aux traces de l'indice visuel près : pour chaque alerte, `id_alerte`, `alerte`, `indice_usurpation` et `contributions` sont identiques ; seuls la mention de couverture de `explication`, `ids_evidence` et `versions.indices` peuvent perdre leur part `visuel`.
- R3. Le contrat T01 (`src/eidolon/contract.py`) ne change pas.

**Interface analyste**
- R4. `make app` sert l'interface sur les sorties locales `data/out/` ; c'est le seul mode de données.
- R5. Les onglets Coordination et Propagation restent, sur leurs exemples fictifs et, si autorisé, sur des jeux réels ; le garde `EIDOLON_D04_AFFICHER_REEL` reste.

**Dépôt**
- R6. Il ne reste aucun code joignable seulement depuis la démo jury, les fonctions supprimées (priorisation, S8, STIX, B05) ou des scripts ponctuels.
- R7. `make installer && make donnees && make test` passe sur un service neuf ; les tests qui ne dépendent pas de `data/` passent aussi sans.
- R8. La documentation tient en quatre documents principaux (README, `docs/contrat.md`, `docs/methode.md`, un CLAUDE.md pour un mainteneur seul), plus les READMEs raccourcis de `app/web`, `evaluation` et `scripts` et les deux notes `MODELE_ML.md` et `VERITE_TERRAIN.md`.
- R9. Seule `main` reste sur GitHub ; la PR #96 est fermée.

### Key Decisions

- **S7 (corroboration) devient la seule méthode de score.** (session-settled: user-directed — choisi plutôt que V0 ou garder les deux : S7 corrige un défaut connu de V0 et a servi à la démo.) Governs R1, R2.
- **La coordination Bluesky reste ; priorisation, S8 et STIX partent.** (session-settled: user-directed — choisi parmi les quatre fonctions désactivées.) Governs R5, R6.
- **L'indice visuel B05 est supprimé entièrement.** (session-settled: user-directed — choisi plutôt que garder B05 sans OCR ni navigateur : il ne produit jamais de valeur en production.) Governs R2, R6.
- **Les constructeurs ponctuels et la recherche partent** (référentiels CPPAP/COG/lexique, logos A09, C04, Wayback, notebook). (session-settled: user-directed — choisi plutôt que garder les constructeurs : résultats sur S3, code dans l'historique git.) Governs R6.
- **Toutes les branches sauf `main` partent, sans rien porter.** (session-settled: user-approved — les deux correctifs repérés touchent des fichiers supprimés ici : `evaluation/rejeu.py` pour S8, la collecte Wayback.) Governs R9.

### Scope Boundaries

- Hors périmètre : changer les règles de score S7, les indices B01 à B04 ou le contrat.
- Hors périmètre : réécrire `scripts/cppap_lib` ; il reste, importé par le produit.
- Hors périmètre : Docker, uv, un framework de front, la CI.
- Non construit : déplacer les exemples fictifs lus par l'API hors de `tests/fixtures/demo/` ; utile mais sans gain de compréhension, à refaire si les fixtures bougent.
- Non construit : étiquettes `archive/<branche>` ou de fin de hackathon ; les audits n'ont rien trouvé à garder, la PR #96 reste lisible sur GitHub et l'étiquette `demo-j3` marque déjà l'état de démo.
- Non construit : réglage GitHub « supprimer la branche après fusion » ; non demandé, à activer si des branches s'accumulent de nouveau.
- Non construit : écran spécial « pas encore de sortie du pipeline » ; le seul utilisateur connaît `make pipeline`, que l'aide de `make app` rappelle (U10).

#### Deferred to Follow-Up Work

- Purge réelle de `data/demo/rss/` et de la copie sur le S3 privé, exigée par `docs/conformite-cnil.md:133` après le jury : c'est une action sur les données, pas sur le code (voir Open Questions).
- Factoriser les six helpers « heure UTC » et les lectures JSONL tolérantes : gain faible, risque de format.

### Open Questions

- Non bloquant : le mainteneur purge lui-même `data/demo/` et la copie du S3 privé (identifiants Vault), l'exécutant ne touche pas au S3. L'obligation reste écrite dans `docs/methode.md` (U11) jusqu'à la purge.

---

## Planning Contract

### Key Technical Decisions

- KTD1. **Référence de non-régression reproductible, prise avant tout changement.** Une journée Afnic de `data/` passée dans le pipeline sur `main` avec `EIDOLON_SCORE=corroboration`, un `--calcule-le` fixe et B04 neutralisé comme le fait `evaluation/rejeu.py` (B04 lit des sites en direct, donc sa sortie varie d'un jour à l'autre) sert de référence pour R2. La même commande est rejouée après chaque unité qui touche `src/`, et compare aussi le nombre d'Evidence par indice. B04 reste couvert par ses tests sur faux sites. C'est la seule façon de prouver « sortie inchangée » sur une suppression de 45 % de `src/`.
- KTD2. **S7 garde son comportement ; V0 part.** `regles_corroboration.py` et `score/second_axe.py` importent `_par_indice` de `regles_v0.py` : le helper déménage dans `regles_corroboration.py` et ses importeurs sont repointés avant la suppression. L'aiguillage `score/__init__.py` et `EIDOLON_SCORE` disparaissent ; `pipeline` importe le scorer directement. (session-settled: user-directed — voir Key Decisions, Governs R1.)
- KTD3. **B05 part de la configuration S7, version inchangée.** Dans `regles_corroboration.toml`, `visuel` sort de `principaux`, `identite.lies`, `valeur_max` et `decision.seuil_preuve_unique`, et `corroboration.second_principal` part (sa validation exige deux indices principaux). La version reste `score-c1.0.0` malgré la règle « changer une valeur = changer la version » : B05 valait toujours 0, les notes ne bougent pas, et `id_alerte` (clé des revues) reste stable. La comparaison KTD1 vérifie R2.
- KTD4. **Registre d'indices explicite.** Le chargement par `importlib` et la branche `pas_construit` deviennent un dictionnaire d'imports des 4 indices restants ; le chargement mort de `cppap_lib.local_press_index` dans `pipeline.contexte_par_defaut` part (sa seule lectrice l'ignore), ce qui rend `test_chaine_t02` indépendant du parquet absent.
- KTD5. **Dépendances déclarées dans `pyproject.toml`.** Les six `requirements*.txt` deviennent des dépendances statiques et des extras `app`, `contenu`, `coordination` ; `make installer` installe `.[app,coordination]` pour que `make test` soit vert. Le conflit torch disparaît avec l'extra `visuel`. `cryptography` (démo) part ; `numpy` est déclaré ; `sentencepiece` reste (tokenizer du modèle e5 de B04, à confirmer à l'exécution).
- KTD6. **Un seul mode de données pour l'app : `sorties`.** Le mode `fixtures` part de `app/api/donnees.py` ; les tests construisent un `data/out/` temporaire depuis `tests/fixtures/contract/`, comme le font déjà `test_app_api.py::sorties` et `test_t03_integration.py`.
- KTD7. **Les collecteurs restent.** `archiver_afnic`, `archiver_rss`, `enregistrer_certstream`, `certstream.sh`, `sync_s3.sh` et `tools/certstream/` sont la seule source de nouvelles journées (la liste Afnic disparaît après environ deux mois) ; ils sont petits (environ 680 lignes).

### High-Level Technical Design

État visé après simplification :

```mermaid
flowchart TB
  S3[(S3 public : make donnees)] --> D[data/]
  COL[collecteurs : afnic, certstream, rss] --> S3
  D --> P[pipeline.py]
  P --> I[indices : nom, commune_presse, infra, contenu]
  I --> SC[score S7 corroboration]
  SC --> O[data/out : alerts, candidates, evidence, journal]
  O --> API[app/api FastAPI]
  API --> WEB[app/web : file, fiche, revue, infra, contenu]
  BS[scripts coordination / propagation_bluesky] --> C[src/eidolon/coordination]
  C --> J[JSON coordination et propagation]
  J --> API
  D --> EV[evaluation : rejeu, c02, jeu_score]
```

### Assumptions

- Le service d'exécution peut lancer `make donnees` (S3 public anonyme) et télécharger les modèles Hugging Face de B04 ; sinon les tests B04 restent en `skip` comme aujourd'hui.
- Le script d'initialisation externe `paquitopg/sspcloud-init-scripts` n'installe pas eidolon depuis les `requirements*.txt` ; l'exécutant le vérifie avant U10.

### Risks & Dependencies

| Risque | Parade |
|---|---|
| Une suppression change les alertes sans qu'un test le voie | Comparaison KTD1 après chaque unité qui touche `src/` |
| Une référence vers un fichier supprimé reste (doc, Makefile, `spec_from_file_location`) | Recherche des noms supprimés en U12 ; `make test` et `make app` complets |
| La purge CNIL de la démo est oubliée | Open Questions, rappel dans le compte rendu final |
| Les revues existantes de `data/out/revues.jsonl`, liées à des `id_alerte` en `score-v0.9.0`, ne correspondent plus aux alertes S7 | Conséquence acceptée du choix de S7 ; la dire dans le compte rendu final |
| Suppression des branches irréversible | U1 attend une confirmation explicite ; l'audit `branches.md` montre qu'aucun contenu utile n'est perdu |

### Sources

Audits du 2026-12-08 (machine locale, au mieux) : `/tmp/compound-engineering-1000/ce-plan-research/718d5fa6/{core,app,scripts,docs,branches}.md`. Les listes de fichiers par unité en viennent ; l'exécutant les relit plutôt que de les redécouvrir.

---

## Implementation Units

| U-ID | Titre | Fichiers principaux | Dépend de |
|---|---|---|---|
| U1 | Nettoyer les branches GitHub | (GitHub) | — |
| U2 | Référence et état de départ | (scratch) | — |
| U3 | S7 seule méthode de score | `src/eidolon/score/` | U2 |
| U4 | Supprimer B05 et le référentiel logos | `indices/visuel.py`, `reference/logos.py`, `scripts/logos_lib/` | U3 |
| U5 | Supprimer priorisation, S8, STIX | `priorisation*.py`, `score/second_axe.py`, `export/`, `app/api/main.py` | U3 |
| U6 | Aplatir la chaîne et les indices | `pipeline.py`, `indices/nom.py`, `indices/commune_presse.py` | U4, U5, U7 |
| U7 | Démo, jury et app à un seul mode | `scripts/demo.py`, `app/api/donnees.py`, `app/web/src/` | U5 |
| U8 | Scripts ponctuels, évaluation, notebook | `scripts/`, `evaluation/`, `notebooks/` | U4, U7 |
| U9 | Ranger les tests | `tests/`, `scripts/test_*.py` | U3 à U8 |
| U10 | Makefile et dépendances | `Makefile`, `pyproject.toml`, `requirements*.txt` | U8, U9 |
| U11 | Documentation pour un mainteneur seul | `README.md`, `CLAUDE.md`, `docs/` | U3 à U10 |
| U12 | Vérification finale et revue | — | toutes |

### U1. Nettoyer les branches GitHub

- **Goal :** il ne reste que `main` sur `origin`, la PR #96 est fermée.
- **Requirements :** R9.
- **Dependencies :** aucune ; confirmation explicite du mainteneur juste avant (action irréversible et publique).
- **Files :** aucun fichier du dépôt.
- **Approach :**
  1. Fermer la PR #96 avec un commentaire court : abandonnée après le hackathon, code accessible par la PR.
  2. Supprimer les 12 branches distantes : les 6 fusionnées (`feat/d04-live`, `feat/e01-refonte-front`, `feat/e01-refonte-front-v1`, `feat/t02-scoring-reel`, `fix/demo-jury-faux-fr`, `fix/e01-finitions-demo`) et les 6 autres (`docs/todo-recale-etage2`, `feat/c03-rappel`, `fix/e06-source-alertes`, `fix/rejeu-second-axe`, `fix/wayback-echecs-retentes`, `integration/scoring-v2`), puis élaguer les références locales.
- **Test expectation :** none -- opération GitHub sans code.
- **Verification :** `origin` ne liste que `main` et `HEAD` ; la PR #96 est fermée.

### U2. Référence et état de départ

- **Goal :** avoir, avant toute modification, la sortie S7 d'une journée de référence et l'état de `make test`.
- **Requirements :** R2, R7.
- **Dependencies :** aucune.
- **Files :** aucun fichier versionné ; sorties dans un dossier scratch hors dépôt.
- **Approach :**
  1. Sur `main`, `make installer`, ajouter l'extra `coordination`, `make donnees`.
  2. Lancer le pipeline sur la dernière journée Afnic téléchargée avec `EIDOLON_SCORE=corroboration`, un `--calcule-le` fixe, B04 neutralisé et `EIDOLON_SORTIES` vers le scratch (KTD1) ; garder la commande exacte pour la rejouer.
  3. Noter le nombre d'Evidence par indice et vérifier que `nom`, `commune_presse` et `infra` en produisent au moins une ; sinon choisir une autre journée.
  4. Noter le résultat de `make test` (attendu : vert, environ 1 min, voir `scripts.md`).
- **Execution note :** c'est la caractérisation qui protège tout le reste ; ne pas commencer U3 sans elle.
- **Test expectation :** none -- mesure, pas de code.
- **Verification :** le scratch contient `alerts/`, `evidence/`, `candidates/` et `journal.jsonl` de la journée ; le jour, la commande et les décomptes par indice sont notés.
- **Note :** deux relances de la même commande sur `main` donnent les mêmes fichiers (sinon la référence ne prouve rien).

### U3. S7 seule méthode de score

- **Goal :** la chaîne note toujours avec S7, sans aiguillage.
- **Requirements :** R1, R2 ; KTD2.
- **Dependencies :** U2.
- **Files :** `src/eidolon/score/__init__.py`, `src/eidolon/score/regles_v0.py`, `src/eidolon/score/regles_v0.toml`, `src/eidolon/score/regles_corroboration.py`, `src/eidolon/score/second_axe.py` (import seulement), `src/eidolon/pipeline.py`, `src/eidolon/score/README.md`, `tests/test_score_regles_v0.py`, `tests/test_score_regles_corroboration.py`, `tests/test_indice_commune_presse.py`, `tests/test_second_axe.py`, `tests/test_demo.py`, `tests/test_c04_volume.py`, `tests/conftest.py`.
- **Approach :**
  1. Déplacer `_par_indice` (et ce qu'il utilise) dans `regles_corroboration.py` et repointer `second_axe.py` vers lui (S8 part en U5, mais chaque commit doit rester vert).
  2. Faire importer `scorer` de `regles_corroboration` par `pipeline.py` ; supprimer `regles_v0.*` et réduire `score/__init__.py` à rien.
  3. Supprimer `test_score_regles_v0.py` après avoir porté dans les tests S7 tout cas de `_par_indice` qu'il était seul à couvrir ; passer `test_indice_commune_presse.py` sur le scorer S7.
  4. Supprimer dès maintenant `test_demo.py` et `test_c04_volume.py`, qui importent `regles_v0` et partent de toute façon (U7, U8) ; repointer `test_second_axe.py` jusqu'à U5.
- **Patterns to follow :** l'interface `scorer(evidences, candidats, cfg)` existante.
- **Test scenarios :**
  - Une Evidence `nom` seule à 0,90 donne la note S7 documentée dans `regles_corroboration.toml` (63/100).
  - Deux Evidence du même indice pour un domaine : `_par_indice` retient la même que sur `main`.
  - Sans variable `EIDOLON_SCORE`, `pipeline` produit des alertes de version `score-c1.0.0`.
- **Verification :** alertes de la journée de référence identiques à U2 ; `make test` vert.

### U4. Supprimer B05 et le référentiel logos

- **Goal :** plus aucun code, test, dépendance ni cible make de l'indice visuel ou du référentiel A09.
- **Requirements :** R2, R6 ; KTD3.
- **Dependencies :** U3.
- **Files :** `src/eidolon/indices/visuel.py`, `src/eidolon/indices/visuel.toml`, `src/eidolon/indices/_bit_resnetv2.py`, `src/eidolon/reference/logos.py`, `src/eidolon/pipeline.py` (`contexte_visuel`, `_CaptureRefusee`, `captures_locales`, `visuel` dans les indices coûteux), `src/eidolon/score/regles_corroboration.toml`, `scripts/recuperer_logos.py`, `scripts/logos_lib/`, `scripts/50_collect_logos.py`, `scripts/51_build_b05_package.py`, `scripts/run_logos.sh`, `scripts/verifier_acces_s3.py`, `requirements-visuel.txt`, `app/web/src/ContenuVisuel.jsx` → `app/web/src/Contenu.jsx`, `app/web/src/Fiche.jsx`, `app/web/src/commun.jsx`, `app/web/src/VueEnsemble.jsx`, `app/web/src/File.jsx`, `tests/test_indice_visuel.py`, `tests/test_contexte_visuel.py`, `tests/test_reference_logos.py`, `tests/test_logos.py`.
- **Approach :**
  1. Retirer `visuel` de la configuration S7 (KTD3).
  2. Retirer B05 de la chaîne puis supprimer ses fichiers.
  3. Réduire l'écran `ContenuVisuel` au contenu (B04), le renommer `Contenu.jsx` et l'onglet de la fiche « Contenu » ; retirer `visuel` de `FAMILLES`, `COURT_INDICE` et des libellés de `commun.jsx`, qui alimentent le panneau de couverture de la vue d'ensemble et le filtre de la file.
  4. Retirer `logos_lib` du paquet et des données de paquet (`pyproject.toml`) — le reste du nettoyage pyproject est en U10.
- **Test scenarios :**
  - La configuration S7 sans `visuel` se charge et passe sa validation.
  - Les alertes de la journée de référence respectent R2 face à U3 : mêmes `id_alerte`, `alerte`, `indice_usurpation` et `contributions`.
  - La fiche d'une alerte s'affiche sans section visuelle, et le panneau de couverture de la vue d'ensemble ne liste plus la ressemblance visuelle.
- **Verification :** aucune occurrence de `visuel`, `logos_lib` ou `B05` dans `src/`, `app/`, `scripts/`, `tests/` ; `make test` vert.

### U5. Supprimer priorisation, S8 et STIX

- **Goal :** les trois fonctions désactivées disparaissent de la chaîne, de l'API et du front.
- **Requirements :** R6.
- **Dependencies :** U3.
- **Files :** `src/eidolon/priorisation.py`, `src/eidolon/priorisation_v2.py`, `src/eidolon/priorisation.toml`, `src/eidolon/score/second_axe.py`, `src/eidolon/score/second_axe.toml`, `src/eidolon/export/`, `src/eidolon/pipeline.py` (P, `Resultat.second_axe`, boucle d'écriture S8), `app/api/main.py` et `app/api/donnees.py` (note S8, filtre `dossiers_s8`, tri `note_s8`), `app/web/src/VueEnsemble.jsx` (panneau « Dossiers S8 », ligne S8 de la couverture, colonne `avecS8`), `app/web/src/File.jsx` (filtre, tri, badge S8), `src/eidolon/coordination/watchlist.py` (source S8, `lire_dossiers_s8`), `scripts/propagation_bluesky.py` (option `--s8`), `tests/fixtures/bluesky/second_axe_fictif.jsonl`, `tests/test_propagation_bluesky.py` (cas `dossiers_s8`), `tests/test_priorisation.py`, `tests/test_priorisation_v2.py`, `tests/test_second_axe.py`, `tests/test_app_second_axe.py`, `tests/test_export_stix.py`.
- **Approach :**
  1. Supprimer d'abord les lecteurs (API, front), puis la chaîne, puis les modules et leurs tests.
  2. La liste de surveillance Bluesky se construit à partir des alertes S7 et de la liste analyste seulement : la source S8 n'a jamais reçu de fichier en production (S8 désactivé par défaut), donc la coordination ne change pas de comportement.
- **Test scenarios :**
  - `/api/alertes` renvoie la file sans clé `second_axe` ; les paramètres `dossiers_s8` et `tri=note_s8` n'existent plus.
  - Un passage du pipeline n'écrit plus de dossier `second_axe/` et ne lit plus `priorisation.toml`.
  - La liste de surveillance construite sur les alertes fictives et la liste analyste des fixtures garde les mêmes domaines qu'avant, hors ceux qui ne venaient que de `second_axe_fictif.jsonl`.
- **Verification :** alertes de la journée de référence identiques à U4 ; aucune occurrence de `second_axe`, `dossiers_s8`, `note_s8`, `priorisation` ou `stix` hors historique ; `make test` vert ; le front se construit.

### U6. Aplatir la chaîne et les indices

- **Goal :** `pipeline.py` et les indices restants se lisent d'un trait, sans sortie différente.
- **Requirements :** R2, R6, R7 ; KTD4.
- **Dependencies :** U4, U5, U7.
- **Files :** `src/eidolon/pipeline.py`, `src/eidolon/indices/__init__.py`, `src/eidolon/indices/base.py`, `src/eidolon/indices/nom.py`, `src/eidolon/indices/commune_presse.py`, `src/eidolon/reference/dictionnaires.py`, `src/eidolon/reference/lexique_presse_v1.csv`, `src/eidolon/reference/stoplist_lieux_v1.csv`, `src/eidolon/sources/__main__.py`, `tests/test_chaine_t02.py`, `tests/test_indice_nom.py`, `tests/test_indice_commune_presse.py`, `tests/test_dictionnaires.py`.
- **Approach :**
  1. Registre explicite et suppression de `pas_construit` (KTD4).
  2. Retirer le chargement `local_press_index` et les deux CSV sans lecteur.
  3. Garder `--calcule-le` et `--corpus-rss` : la référence KTD1 en a besoin (`--fictifs` et `--sites` partent en U7).
  4. Une seule définition des chemins et SHA des dictionnaires (`reference/dictionnaires.py`), lue par `nom`, `commune_presse` et `pipeline` ; supprimer le repli « module partagé absent » de `commune_presse`.
  5. Retirer `nom.Options` (toujours tout vrai) et la branche « compatibilité lab » ; passer la PSL déjà chargée au lieu de la relire.
  6. Mettre la convention d'indice dans `indices/__init__.py`, supprimer `base.py` et `sources/__main__.py`.
- **Execution note :** comparer à la référence après chaque étape ; le moteur `analyser_segments` de `commune_presse` et le cœur de `nom` ne bougent pas.
- **Test scenarios :**
  - `test_chaine_t02` passe sans `data/processed/cog/` (le parquet n'est plus lu au démarrage), et la journée réelle passe avec `data/`.
  - Un dictionnaire absent produit le même avertissement qu'avant, avec `EIDOLON_RESSOURCES_STRICTES` comme avant.
  - Les cas de `test_indice_nom` qui utilisaient `Options.v020()` sont retirés, les autres inchangés.
- **Verification :** alertes de la journée de référence identiques à U5 ; `pipeline.py` sous 300 lignes ; `make test` vert avec et sans `data/`.

### U7. Démo, jury et app à un seul mode

- **Goal :** l'app n'a qu'un mode (`sorties`) et rien ne reste de la démo ni du jury.
- **Requirements :** R4, R5, R6 ; KTD6.
- **Dependencies :** U5.
- **Files :** `src/eidolon/pipeline.py` (`--fictifs`, `--sites`, `lire_fictifs`, `lecteur_fictif`), `scripts/demo.py`, `evaluation/demo_montage.py`, `evaluation/demo_jury.py`, `evaluation/demo_score.py`, `evaluation/demo_certificats.py`, `tests/test_demo.py`, `tests/fixtures/demo/candidats_fictifs.jsonl`, `tests/fixtures/demo/sites_fictifs.json`, `app/api/donnees.py`, `app/api/main.py`, `app/api/propagation.py`, `app/web/src/App.jsx`, `app/web/src/Coque.jsx`, `app/web/src/VueEnsemble.jsx`, `app/web/src/api.js`, `app/web/src/Perimetre.jsx`, `app/web/src/Sources.jsx`, `app/web/src/Methodologie.jsx`, `app/web/src/Investigations.jsx`, `app/web/src/Propagation.jsx`, `app/web/src/commun.jsx`, `app/web/src/style.css`, `scripts/verifier_service.py`, `tests/test_verifier_service.py`, `tests/test_app_api.py`, `tests/test_demo_coordination.py`, `src/eidolon/config.py`.
- **Approach :**
  1. Supprimer la démo et le jury (script, évaluations `demo_*`, fixtures de démo seules, tests), puis les options `--fictifs` et `--sites` du pipeline, qui ne servaient qu'à eux.
  2. Retirer le mode `fixtures` de `donnees.py` et le badge correspondant du front ; `EIDOLON_REVUES` part, `EIDOLON_SORTIES` reste.
  3. Supprimer les pages statiques ou mortes (`Perimetre`, `Sources`, `Methodologie`, `Investigations`) et toutes leurs entrées : `PAGES` de `App.jsx`, `NAV`, liens d'en-tête et de pied de page de `Coque.jsx`. Coordination et Propagation deviennent deux entrées de la navigation ; `RUBRIQUE`, le fil d'Ariane et le retour de Propagation (vers `#/coordination`) et le lien de la vue d'ensemble suivent ; `Coordination` reçoit `origine` de `/api/sante` comme le faisait `Investigations`. La mention « indice / piste, jamais un verdict » reste visible en pied de page.
  4. Dans la propagation, retirer `demo-live`, `/api/propagation/live` et `_comparaison` ; garder le jeu fictif et les jeux réels gardés par `reel_autorise` (R5).
  5. Supprimer `verifier_service.py` et son test (`/api/sante` donne la même information).
  6. Après suppression, retirer exports de `commun.jsx` et classes CSS devenus inutilisés.
- **Test scenarios :**
  - Le client de `test_app_api.py` sert la file depuis un `data/out/` temporaire copié de `tests/fixtures/contract/` ; les revues s'écrivent dans ce dossier.
  - `/api/sante` sans aucune alerte répond 0 alerte (cas `test_sante_sans_alerte` conservé).
  - `/api/coordination` sert l'exemple fictif par défaut ; `/api/propagation` sert le jeu fictif et refuse un jeu réel sans `EIDOLON_D04_AFFICHER_REEL=1`.
- **Verification :** `make app` sert l'interface sur les sorties du pipeline ; chaque page restante s'ouvre depuis la navigation sans erreur console ; aucun lien vers `#/sources`, `#/methodologie`, `#/investigations` ou `#/perimetre` ; `make test` vert.

### U8. Scripts ponctuels, évaluation et notebook

- **Goal :** `scripts/` ne garde que ce qui alimente les données, la coordination et les collecteurs ; `evaluation/` ne garde que le rejeu.
- **Requirements :** R6 ; KTD7.
- **Dependencies :** U4, U7.
- **Files :**
  - Supprimer : `scripts/02_build_cppap.py`, `03_eda_vocab_cppap.py`, `10_acquire_cog.py`, `11_build_geo_names.py`, `12_prepare_lexicon_annotation.py`, `13_lexicon_agreement.py`, `14_eval_local_press_index.py`, `20_prepare_s3_export.py`, `run_cppap.sh`, `premiers_certificats.py` (avec `scripts/test_premiers_certificats.py` et sa ligne dans la cible `test`), `inventaire_donnees_viginum.py`, `infra_jour.py`, `construire_mots_courants_fr.py` (avec l'option `--reconstruire` de `recuperer_ressources_b01.py`), `generer_fixtures_bluesky.py`, `benchmark_similarite.py`, `benchmark_nli.py`, `diagnostic_coordination_modeles.py` ; `evaluation/c04_*`, `d04_jeux.py`, `collecte_wayback.py`, `jeu_contenu.py`, `preparer_jeu.py`, `annotation_c05.py`, `b04_seuils.*` ; `notebooks/` ; `tests/fixtures/coordination/` ; `tests/test_pipeline.py`, `test_c04_volume.py`, `test_infra_jour.py`, `test_evaluation_extraction.py`, les parties « accord » et « 03 » de `test_geo_index_lexicon.py`.
  - Garder : `telecharger_donnees.py`, `recuperer_ressources_b01.py`, `01_acquire_cppap.py` (PSL pour `make donnees`), `cppap_lib/`, les collecteurs (KTD7), `propagation_bluesky.py`, `connexion_bluesky.py`, `analyser_coordination.py`, `collecter_coordination.py` ; `evaluation/rejeu.py`, `rrn_categories.csv`, `b03_reglage.py`, `c02_couverture.*`, `jeu_score.py`, `VERITE_TERRAIN.md`.
- **Approach :** supprimer par lots, en corrigeant à chaque lot les chemins écrits en dur qui pointaient vers un fichier supprimé ; corriger `evaluation/rejeu.py:89` (option `--afnic-mensuel` de `telecharger_donnees.py`, pas une variable make).
- **Test scenarios :**
  - `make donnees` télécharge toujours la PSL via `01_acquire_cppap.py`.
  - `evaluation/rejeu.py rrn` tourne après `make donnees`.
  - `test_c02_couverture` passe.
- **Verification :** aucune référence aux scripts supprimés (recherche des noms) ; `make test` vert.

### U9. Ranger les tests

- **Goal :** une seule commande pytest, sans doublons ni test d'un code disparu.
- **Requirements :** R7.
- **Dependencies :** U3 à U8.
- **Files :** `tests/test_coordination_{integration,pipeline,robustesse,rss,similarite}.py` → `tests/test_coordination.py`, `scripts/test_*.py` → `tests/`, `tests/conftest.py`, `tests/fixtures/b01/candidats_nom.jsonl`, `tests/fixtures/bluesky/` (garder : coordination reste), `tests/README.md` et READMEs de fixtures.
- **Approach :**
  1. Fusionner les cinq petits tests de coordination ; uniformiser `importorskip("networkx")` ou le retirer puisque networkx devient installé (KTD5).
  2. Déplacer les tests unittest des collecteurs dans `tests/` (pytest les exécute).
  3. Retirer de `conftest.py` l'isolation qui n'existait que pour `c04_volume`.
  4. Supprimer les fixtures sans lecteur.
- **Test expectation :** none -- réorganisation ; la preuve est le même nombre de cas utiles qui passent.
- **Verification :** `pytest tests/` seul exécute tout ; vert avec `data/` ; sans `data/`, seuls des `skip` (aucun échec).

### U10. Makefile et dépendances

- **Goal :** six cibles make et une seule liste de dépendances.
- **Requirements :** R7 ; KTD5.
- **Dependencies :** U8, U9.
- **Files :** `Makefile`, `pyproject.toml`, `requirements.txt`, `requirements-referentiel.txt`, `requirements-app.txt`, `requirements-contenu.txt`, `requirements-coordination.txt`, `.gitignore`.
- **Approach :**
  1. Cibles gardées : `aide`, `installer` (`.[app,coordination]`), `donnees`, `pipeline`, `test` (une ligne pytest), `app` (son aide dit de lancer `make pipeline` d'abord). Supprimer `onyxia`, `verifier`, `maj`, `infra`, `refs`, `logos`, `demo*`.
  2. Passer les dépendances en statique dans `pyproject.toml` et supprimer les `requirements*.txt` (KTD5) ; garder `pytest` et `httpx` dans `app`.
  3. `.gitignore` : retirer les lignes devenues sans objet (`*.session` si la coordination n'en écrit pas, `pictures/`, `/benchmark_d02_local/`, la ligne certstream reste si `tools/` reste).
- **Execution note :** surtout de l'empaquetage : prouver par un `.venv` neuf, pas par des tests unitaires.
- **Test expectation :** none -- empaquetage, vérifié par installation neuve.
- **Verification :** dans un clone neuf, `make installer donnees test` est vert ; `pip install -e ".[contenu]"` se résout.

### U11. Documentation pour un mainteneur seul

- **Goal :** la documentation est celle que R8 décrit, à jour.
- **Requirements :** R8.
- **Dependencies :** U3 à U10.
- **Files :**
  - Écrire : `README.md` (environ 150 lignes : problème, schéma, commandes make, extras, données, app, arborescence, limites), `docs/contrat.md` (déplacé depuis `docs/data/contrat.md`), `docs/methode.md` (indices B01 à B04, score S7, coordination et propagation, protocole d'évaluation, conformité CNIL avec l'obligation de purge de `data/demo/` et du S3 privé tant qu'elle n'est pas faite, résumé des référentiels), `CLAUDE.md` (environ 25 lignes).
  - Supprimer : `TODO.md`, `docs/architecture.md`, `docs/architecture-repo.md`, `docs/etat-projet.md`, `docs/plan.md`, les quatre plans du hackathon dans `docs/plans/` (ce plan reste jusqu'à U12), `docs/pitch/`, `docs/produit/`, `docs/demo.md`, `docs/deploiement-onyxia.md`, `docs/index.md`, `docs/architecture-interactive.html`, le reste de `docs/` et `docs/data/` une fois fondu dans `methode.md`, les READMEs par dossier sous `src/eidolon/` et `tests/fixtures/`.
  - Garder raccourcis : `app/web/README.md`, `evaluation/README.md`, `scripts/README.md` ; garder tels quels `src/eidolon/indices/b02_ressources/MODELE_ML.md` (en corrigeant le chemin `scripts/b02_analyse/ml.py` qui n'existe pas) et `evaluation/VERITE_TERRAIN.md`.
- **Approach :**
  1. Le nouveau CLAUDE.md garde seulement les règles de fond (Goal Capsule, Autorité) et les commandes ; il retire tout ce qui concerne équipes, tâches, propriété et PR relues par trois équipes.
  2. Mettre à jour les docstrings et commentaires qui citent un document supprimé (liste dans `docs.md` de l'audit) vers `docs/methode.md` ou les supprimer.
- **Test expectation :** none -- documentation.
- **Verification :** aucun lien Markdown cassé dans le dépôt ; aucune docstring ne cite un fichier absent ; chaque commande du README marche telle quelle.

### U12. Vérification finale et revue

- **Goal :** prouver que la simplification tient et la faire relire.
- **Requirements :** R1 à R8.
- **Dependencies :** toutes.
- **Files :** aucun prévu ; corrections issues de la revue.
- **Approach :**
  1. Rechercher dans tout le dépôt les noms supprimés (modules, scripts, variables `EIDOLON_*` retirées, cibles make, documents).
  2. Rejouer la comparaison KTD1.
  3. Lancer `/compound-engineering:ce-code-review` sur la branche contre `main` et appliquer les constats retenus.
  4. Rapporter les lignes avant/après par dossier.
  5. Dernier commit de la branche : supprimer ce plan et `docs/plans/` (l'historique git le garde).
- **Test expectation :** none -- vérification.
- **Verification :** voir Verification Contract et Definition of Done.

---

## Verification Contract

| Contrôle | Commande ou geste | Attendu |
|---|---|---|
| Installation neuve | clone neuf, `make installer` | sans erreur, networkx présent |
| Données | `make donnees` | `data/` rempli, PSL présente |
| Tests | `make test` (avec et sans `data/`) | vert avec ; seulement des `skip` sans |
| Non-régression | commande de U2 rejouée, comparaison des `alerts/`, `evidence/` et décomptes par indice | conforme à R2 |
| App | `make app`, puis `/api/sante` et chaque page | réponses 200, pas d'erreur console |
| Front | construction Vite (cible `app`) | sans avertissement d'import manquant |
| Revue | `/compound-engineering:ce-code-review` sur la branche | aucun constat important ouvert |

---

## Definition of Done

- R1 à R9 sont vrais, chacun vérifié par la ligne correspondante du Verification Contract.
- Aucun fichier, import, cible make, variable d'environnement ni lien de documentation ne pointe vers un élément supprimé.
- Aucun code d'essai abandonné ne reste dans le diff.
- Le compte rendu donne les lignes avant/après (Python, Markdown, front) et rappelle la purge CNIL laissée au mainteneur.
- La PR n'est ouverte que si le mainteneur la demande.
