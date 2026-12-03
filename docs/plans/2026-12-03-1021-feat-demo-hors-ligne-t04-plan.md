---
title: Démo hors ligne reproductible (T04) - Plan
type: feat
date: 2026-12-03
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

> **Plan réalisé, gardé pour mémoire.** La documentation de référence est dans [docs/](../index.md) ; l'état actuel dans [etat-projet.md](../etat-projet.md).

# Démo hors ligne reproductible (T04) - Plan

## Goal Capsule

- **Objective :** le 4/12, l'équipe montre au jury la file d'alertes et la fiche d'un domaine sur des données réelles (une journée Afnic et un extrait de certstream), sans dépendre du réseau ni du hasard d'une exécution. Si la démo en direct échoue, des captures et une vidéo prennent le relais en moins d'une minute.
- **Means :** préparer la veille un instantané de démo calculé à heure fixe dans un dossier séparé (KTD1, KTD2, KTD3), puis le servir le jour J avec une commande qui ne touche ni au réseau ni aux vraies sorties (KTD4).
- **Autorité :** ce plan, puis [TODO.md](../../TODO.md) (tâche T04), puis [CLAUDE.md](../../CLAUDE.md) et [docs/conformite-cnil.md](../conformite-cnil.md).
- **Arrêt :** s'arrêter et signaler si la préparation dépasse 30 minutes sur un extrait d'une heure de certstream, si une sortie de démo contient une donnée fictive sans provenance « fictif », ou si le changement exige de modifier `src/eidolon/contract.py` (PR inter-équipes).
- **Profil d'exécution :** une seule PR sur `feat/t04-demo-hors-ligne`. Ni données, ni sorties de démo, ni titres de presse dans Git.
- **Qui termine :** Paco (responsable de T04) ; à la fusion, T04 passe à FAIT dans `TODO.md` et `docs/demo.md` devient le mode d'emploi de F05 (Arthur, Kays).

---

## Product Contract

### Summary

Deux commandes. `make demo-preparer`, lancée la veille avec le réseau, calcule une démo complète à heure fixe dans `data/demo/` : journée Afnic choisie, extrait de certstream, corpus RSS figé, sites fictifs étiquetés pour l'indice de contenu. `make demo`, lancée le jour J sans réseau, vérifie que tout est en place, vide les revues de démo et ouvre l'interface sur cet instantané. Un mode d'emploi (`docs/demo.md`) couvre la veille, le jour J, le gel et le plan de secours.

### Problem Frame

Toutes les briques de l'étage 1 existent et tournent sur une vraie journée Afnic, mais rien ne garantit qu'une démo se passe deux fois de la même façon. L'heure de calcul change à chaque passage et fait glisser la fenêtre de 7 jours du corpus RSS. Les sorties de démo se mélangeraient aux vraies journées de `data/out/`, et les clics de la répétition réapparaîtraient le jour J. L'indice de contenu lit de vrais sites et un modèle de 1,1 Go. Une heure de certstream (690 000 candidats) n'a jamais été passée dans la chaîne. Le jury compte VIGINUM et la CNIL : une donnée fictive présentée comme réelle ou une panne en direct coûteraient plus cher qu'une démo modeste.

### Requirements

**Rejeu**

- R1. La démo est calculée sur des données réelles déjà téléchargées : une journée Afnic désignée et un extrait désigné d'une heure de certstream.
- R2. Deux préparations avec les mêmes entrées donnent des sorties identiques une fois décompressées (candidats, Evidence, alertes).
- R3. Le jour J, ouvrir la démo ne demande aucun accès réseau (ni Hugging Face, ni S3, ni npm, ni lecture de sites).

**Séparation et étiquetage**

- R4. La démo ne lit ni n'écrit rien dans `data/out/` ni dans `data/out/revues.jsonl`.
- R5. Chaque lancement de la démo part d'un fichier de revues de démo vide.
- R6. Tout contenu inventé pour la démo (candidats ou titres de site) porte la provenance « fictif » jusqu'à l'alerte, donc le badge dans l'interface ; aucun titre inventé n'est attribué à un domaine réel.

**Exploitation**

- R7. `make demo` échoue en quelques secondes avec un message clair si l'instantané, le front construit ou le port manquent.
- R8. Un mode d'emploi décrit la préparation, le lancement, le gel des fonctionnalités et le plan de secours (captures, vidéo, seuil de bascule).

### Key Decisions

- **Contenu (B04) en démo : titres de fixtures, pas de lecture de sites réels.** (session-settled: user-approved — chosen over une démo qui lit de vrais sites en direct : les sites tombent, bloquent les robots, et la lecture réelle reste à valider par F02.) Governs R3, R6.
  - Conflit relevé, compatible : des titres inventés servis à un domaine réel donneraient une Evidence « réel » (`src/eidolon/indices/contenu.py` reprend la provenance du candidat). Les titres de fixtures ne sont donc servis qu'aux candidats fictifs ; les domaines réels reçoivent une liste vide (KTD3).
- **Recalculer la veille, relire le jour J.** Une heure de certstream n'a jamais été chronométrée dans la chaîne et B04 encode le corpus pendant ~50 s ; le jour J ne fait que servir un instantané. Governs R1, R3.

### Scope Boundaries

- Hors périmètre : l'apparition progressive d'un domaine « en direct » dans la file ; l'interface relit un instantané complet.
- Hors périmètre : capture d'écran du site (B05), coordination des comptes (D02, E06), import dans OpenCTI. F05 les présente en capture ou les retire du scénario.
- Hors périmètre : rendre l'export STIX identique octet pour octet (`bundle--uuid4` dans `src/eidolon/export/stix.py`, brique E07) ; l'export se lance en direct sur l'instantané.

#### Considered and not built

- Docker ou un paquet d'installation hors ligne : CLAUDE.md l'exclut sans décision d'équipe. La démo tourne sur le service Onyxia qui l'a préparée ; changerait si l'équipe décide T05.
- Rejouer une heure entière de certstream : pas mesuré, risque de plusieurs minutes et de dizaines de milliers de domaines passés à B04. À reconsidérer si la mesure de U3 montre moins de 10 minutes.
- Capturer et rejouer les vrais titres des sites candidats : aurait permis un B04 « réel », mais demande une lecture de sites réels que F02 n'a pas validée.

#### Deferred to Follow-Up Work

- Scénario de 5 minutes et choix du domaine montré (F05, Arthur et Kays) : T04 fournit l'instantané et la commande.
- Bundle STIX déterministe (uuid5 sur le jour) : à proposer au responsable d'E07.

### Success Criteria

- La répétition de la veille et la démo du jour J montrent les mêmes alertes, dans le même ordre, avec les mêmes contributions.
- Service coupé du réseau, `make demo` ouvre l'interface en moins de 30 secondes.

---

## Planning Contract

### Key Technical Decisions

- KTD1. **Un seul réglage du dossier de sorties : `EIDOLON_SORTIES`, lu par `src/eidolon/config.py`.** `SORTIES` devient la valeur de cette variable, `data/out` par défaut ; les sous-dossiers, `REVUES`, la valeur par défaut de `--sortie` du pipeline, l'API (`app/api/donnees.py`) et l'export STIX (`src/eidolon/export/stix.py`) suivent sans autre changement. `config.py` est partagé : la PR le signale dans sa description.
- KTD2. **Heure de calcul et corpus figés en ligne de commande.** `python -m eidolon.pipeline` gagne `--calcule-le` (ISO 8601 UTC) et `--corpus-rss DOSSIER` ; `contexte_par_defaut` les reçoit et charge le corpus jusqu'à cette heure, depuis ce dossier. Sans ces options, rien ne change.
- KTD3. **Candidats et sites fictifs injectés par fichier, servis aux seuls fictifs.** `--fictifs FICHIER` ajoute des `Candidate` JSONL (provenance « fictif » obligatoire, refus sinon) aux candidats du passage ; `--sites FICHIER` (JSON domaine → titres) remplace `lire_site` par une lecture de ce fichier qui ne sert que les domaines des candidats fictifs et renvoie une liste vide pour tous les autres, donc jamais de réseau. Le score propage déjà « fictif » à l'alerte (`src/eidolon/score/regles_v0.py`, `_provenance`).
- KTD4. **Un script `scripts/demo.py` à deux sous-commandes, appelé par deux cibles make.** `preparer` : extrait certstream, copie figée du corpus RSS, vérification de l'encodeur e5 hors ligne (`HF_HUB_OFFLINE=1`) avant le calcul pour ne pas tomber dans la relance domaine par domaine de `lancer_indice`, passage de la chaîne vers `data/demo/out/`, manifeste. `lancer` : contrôles, revues vidées, uvicorn avec `EIDOLON_SORTIES`, `EIDOLON_DONNEES=sorties`, `EIDOLON_REVUES`. Bibliothèque standard, comme les autres scripts de `scripts/`.
- KTD5. **Extrait de certstream = les N premières minutes d'une heure archivée, recopiées dans `data/demo/`.** N est choisi à l'exécution pour que la préparation tienne sous 30 minutes (Arrêt), et noté dans le manifeste comme « extrait ».
- KTD6. **`make demo` ne déclenche jamais `npm`.** La cible appelle `uvicorn` directement et échoue si `app/web/dist/index.html` manque ; `make demo-preparer` construit le front (cible `app/web/dist/index.html` existante) pendant qu'il y a le réseau.

### High-Level Technical Design

```mermaid
flowchart TB
  subgraph VEILLE["make demo-preparer (veille, réseau)"]
    A[data/afnic/quotidien/JOUR] --> P
    C[data/certstream/HEURE] -->|N premières minutes| X[data/demo/certstream_extrait.jsonl.gz] --> P
    R[data/rss/ 7 jours] -->|copie figée| RF[data/demo/rss/] --> P
    F[tests/fixtures/demo/candidats_fictifs.jsonl] --> P
    S[data/demo/sites.json] --> P
    E{{encodeur e5 hors ligne ?}} -->|oui| P
    P[eidolon.pipeline --calcule-le --corpus-rss --fictifs --sites] --> O[data/demo/out/]
    P --> M[data/demo/manifeste.json]
    W[npm ci + build] --> D[app/web/dist/]
  end
  subgraph JOURJ["make demo (jour J, sans réseau)"]
    K{contrôles : out, dist, port, fastapi} -->|ok| V[revues de démo vidées] --> U[uvicorn, EIDOLON_SORTIES=data/demo/out]
    K -->|échec| Z[message clair, bascule secours]
  end
  O --> K
  D --> K
```

### Output Structure

Rien de ce qui suit sous `data/demo/` n'est versionné (`data/` est ignoré par Git).

```text
scripts/demo.py
tests/test_demo.py
tests/fixtures/demo/candidats_fictifs.jsonl
tests/fixtures/demo/sites_fictifs.json
docs/demo.md
data/demo/            certstream_extrait.jsonl.gz, rss/, sites.json, out/, revues.jsonl, manifeste.json
```

### Assumptions

- La démo tourne sur le même service Onyxia que la préparation : `.venv`, `data/`, le modèle e5 et `app/web/dist/` sont sous `/home/onyxia/work` et survivent.
- Le domaine phare reste un choix de F05 ; T04 livre un exemple fictif (`diplomatie.gouv.fm`, déjà fictif dans `tests/fixtures/contract/`) et le moyen d'en ajouter.
- `data/demo/sites.json` (titres fictifs qui reformulent des articles réels du corpus) est écrit à la main la veille et n'est jamais versionné, car il dérive de titres de presse ; le dépôt ne contient qu'un exemple aux titres inventés.
- Valeurs par défaut de la démo : journée Afnic du 2026-12-01, heure certstream 2026-12-02/12, `calcule_le` 2026-12-02T13:00:00Z, port 8000 (réglable par `PORT`).

---

## Implementation Units

### U1. Dossier de sorties, heure de calcul et corpus réglables

- **Goal :** rendre la chaîne rejouable à l'identique dans un dossier séparé.
- **Requirements :** R2, R4 ; KTD1, KTD2.
- **Dependencies :** aucune.
- **Files :** `src/eidolon/config.py`, `src/eidolon/pipeline.py`, `tests/test_demo.py`.
- **Approach :**
  1. `config.SORTIES` lit `EIDOLON_SORTIES` (KTD1).
  2. `contexte_par_defaut` accepte une heure de calcul et un dossier de corpus ; `main()` expose `--calcule-le` et `--corpus-rss` et les lui passe (KTD2).
- **Patterns to follow :** `EIDOLON_REVUES` et `EIDOLON_DONNEES` dans `app/api/donnees.py` ; `corpus_rss(dossier=)` dans `src/eidolon/reference/charger.py`.
- **Test scenarios :**
  - Deux appels de `analyser` sur les mêmes candidats d'exemple avec la même `calcule_le` donnent des listes de candidats, Evidence et alertes égales.
  - `EIDOLON_SORTIES=<tmp>` dans un sous-processus : `config.SORTIES_ALERTES` et `config.REVUES` sont sous `<tmp>`.
  - `main()` avec `--calcule-le` et `--sortie <tmp>` sur une petite liste Afnic de test : toutes les Evidence portent cette `calcule_le` ; rien n'est écrit sous `data/out/`.
  - `--calcule-le` mal formé : erreur argparse explicite.
- **Verification :** les tests existants de `tests/test_chaine_t02.py` et `tests/test_app_api.py` passent sans changement.

### U2. Candidats et sites fictifs pour l'indice de contenu

- **Goal :** montrer B04 « calculé » en démo sans réseau et sans présenter de fictif comme réel.
- **Requirements :** R3, R6 ; KTD3 (instancie la Key Decision « Contenu en démo »).
- **Dependencies :** U1.
- **Files :** `src/eidolon/pipeline.py`, `tests/fixtures/demo/candidats_fictifs.jsonl`, `tests/fixtures/demo/sites_fictifs.json`, `tests/fixtures/README.md`, `tests/test_demo.py`.
- **Approach :**
  1. `--fictifs` lit des `Candidate` JSONL avec `lire_jsonl`, refuse le fichier si un candidat n'est pas « fictif », les ajoute aux candidats du passage.
  2. `--sites` construit un lecteur qui ne sert que les domaines des candidats fictifs et renvoie `[]` pour les autres ; il est placé dans `contexte["lire_site"]`.
  3. Fixtures : deux ou trois candidats fictifs (dont `diplomatie.gouv.fm`) observés le jour de la démo, et des titres inventés.
- **Patterns to follow :** `tests/fixtures/contract/candidats.jsonl` (provenance fictive avec note) ; injection de `lire_site` et `encodeur` dans `tests/test_indice_contenu.py`.
- **Test scenarios :**
  - Avec un corpus et un encodeur factices, un candidat fictif dont les titres reprennent le corpus obtient une Evidence contenu « calculé » à provenance « fictif », et son alerte est « fictif ».
  - Un candidat réel présent dans `sites.json` reçoit une liste vide : Evidence contenu « non calculé (entrée manquante) », aucun appel réseau (le lecteur réel est remplacé par un leurre qui échoue s'il est appelé).
  - `--fictifs` avec un candidat « réel » : la chaîne refuse avant tout calcul, avec le nom du candidat.
  - Les titres des fixtures ne contiennent ni « faux média » ni « verdict ».
- **Verification :** une passe sur les fixtures produit au moins une alerte fictive dont la fiche montre des paires de titres.

### U3. Script de démo : préparer et lancer

- **Goal :** deux commandes sûres pour la veille et le jour J.
- **Requirements :** R1, R2, R3, R4, R5, R7 ; KTD4, KTD5, KTD6.
- **Dependencies :** U1, U2.
- **Files :** `scripts/demo.py`, `Makefile`, `tests/test_demo.py`.
- **Approach :**
  1. `preparer` : extrait des N premières minutes de l'heure certstream (KTD5) ; vidage de `data/demo/out/` (une préparation précédente sur une autre journée ne doit pas laisser de jours en trop dans la file) ; copie des fichiers RSS de la fenêtre dans `data/demo/rss/` ; chargement de l'encodeur avec `HF_HUB_OFFLINE=1` et arrêt net s'il échoue ; appel de la chaîne avec les options de U1 et U2 et `EIDOLON_SORTIES=data/demo/out` ; manifeste (commit, journée, heure, minutes extraites, `calcule_le`, nombres d'alertes et d'alertes levées).
  2. `lancer` : contrôles (alertes de démo, `app/web/dist/index.html`, `fastapi` importable, port libre), fichier de revues de démo vidé, puis uvicorn avec les variables de KTD4.
  3. `Makefile` : cibles `demo-preparer` (dépend de la cible du front) et `demo`, lignes d'aide.
- **Execution note :** mesurer d'abord la préparation sur 10 minutes de certstream, puis ajuster N avant de fixer la valeur par défaut.
- **Patterns to follow :** `scripts/telecharger_donnees.py` (argparse, bilan imprimé) ; cibles `pipeline` et `app` du `Makefile`.
- **Test scenarios :**
  - `lancer` sans `data/demo/out/alerts/` : code de sortie non nul et message qui nomme `make demo-preparer`.
  - `lancer` sans `app/web/dist/index.html` : message qui nomme la construction du front, aucun appel à npm.
  - `lancer` avec un port occupé (socket ouvert par le test) : message qui nomme le port et `PORT=`.
  - Revues de démo non vides avant `lancer` : vidées ; `data/out/revues.jsonl` inchangé.
  - Extrait certstream : à partir d'une archive de test de trois minutes, un extrait de deux minutes ne garde que les lignes des deux premières minutes.
  - `preparer` deux fois sur les fixtures avec la même `calcule_le` : sorties décompressées identiques, manifeste identique hors horodatage de préparation.
  - `preparer` sur une journée A puis sur une journée B : seuls les fichiers de B restent dans `data/demo/out/`.
- **Verification :** sur ce service, `make demo-preparer` puis `make demo` ouvrent la file de démo ; réseau coupé (variables proxy invalides), `make demo` fonctionne encore.

### U4. Mode d'emploi, gel et documentation

- **Goal :** que n'importe quel membre de l'équipe puisse préparer, lancer ou basculer sur le secours.
- **Requirements :** R8.
- **Dependencies :** U3.
- **Files :** `docs/demo.md`, `docs/architecture.md`, `docs/architecture-repo.md`, `TODO.md`, `README.md`.
- **Approach :**
  1. `docs/demo.md` : veille (installation `.[app,contenu]` avec réseau, `make donnees` avec l'heure certstream, écriture de `data/demo/sites.json`, `make demo-preparer`, répétition, captures et vidéo après le gel, copie de `data/demo/` et des captures sur le préfixe privé `s3://paquitop/eidolon-prive/demo/`), jour J (`make demo`, URL par le port exposé du service et non par le proxy VSCode), gel (tag `demo-j3`, plus de `make maj` sur le service de démo), secours (bascule après 30 s, captures et vidéo hors du service), étiquetage « fictif » à dire à l'oral.
  2. `docs/architecture.md` : retirer « nécessaire pour la démo hors ligne (T04) » de la ligne Docker Compose.
  3. `docs/architecture-repo.md` : ligne T04 → `scripts/demo.py`, `pipeline.py` (options de rejeu), `Makefile`.
  4. `TODO.md` : T04 FAIT avec lien ; `README.md` : `make demo` dans le démarrage rapide.
- **Test expectation :** none -- documentation ; le vocabulaire est vérifié par le contrôle de U2.
- **Verification :** un relecteur qui n'a pas suivi T04 peut lancer la démo avec `docs/demo.md` seul.

---

## Verification Contract

| Commande | Quand | Prouve |
|---|---|---|
| `make test` | à chaque unité | tests existants et `tests/test_demo.py` (sans réseau, sans torch grâce aux encodeur et corpus factices) |
| `make demo-preparer` puis `make demo` | U3, sur ce service | R1, R3, R7 de bout en bout |
| deux `make demo-preparer`, puis comparaison des sorties décompressées | U3 | R2 |
| `git status` après la démo | U3 | R4 : rien sous `data/out/`, rien de nouveau dans Git |
| `grep -ri "faux média\|verdict"` sur `docs/demo.md` et les fixtures de démo | U4 | vocabulaire |

## Definition of Done

- U1 à U4 faits ; `make test` passe.
- La préparation réelle a tourné sur ce service ; le manifeste donne la journée, l'heure, les minutes extraites et le nombre d'alertes ; sa durée est sous 30 minutes.
- Toute alerte de démo issue d'une fixture est « fictif » dans l'interface.
- `data/out/` et `data/out/revues.jsonl` sont inchangés après une préparation et un lancement.
- Aucun code d'essai abandonné dans le diff ; aucune donnée, aucun titre de presse dans Git.
- `TODO.md` : T04 FAIT ; la PR signale le changement de `config.py` (partagé) et de `pipeline.py` (T02).
