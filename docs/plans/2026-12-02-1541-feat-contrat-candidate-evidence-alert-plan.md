---
title: Contrat Candidate, Evidence, Alert (T01) - Plan
type: feat
date: 2026-12-02
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

> **Plan réalisé, gardé pour mémoire.** La documentation de référence est dans [docs/](../index.md) ; l'état actuel dans [etat-projet.md](../etat-projet.md).

# Contrat Candidate, Evidence, Alert (T01) - Plan

## Goal Capsule

- **Objective :** chaque équipe de l'étage 1 (indices, score, interface, chaîne, évaluation) peut construire et tester son livrable contre un même format de données et un même jeu d'exemples, sans attendre les autres. Les pièces s'assemblent le jour 2 sans réécriture.
- **Means :** un petit module Python sans dépendance qui définit les trois enregistrements et leurs règles de validation (KTD1, KTD2), des fixtures JSONL communes sous `tests/` (KTD6), un adaptateur pour l'indice commune + presse existant (KTD7) et une page de documentation en français.
- **Autorité :** ce plan, puis [TODO.md](../../TODO.md) (tâche T01), puis [docs/architecture.md](../architecture.md).
- **Arrêt :** s'arrêter et demander si l'adaptateur exige de modifier `scripts/cppap_lib/local_press_index.py` au-delà de la lecture de sa sortie (module de Rose), si les données S3 nécessaires aux fixtures réelles sont illisibles, ou si une équipe a déjà publié un format concurrent dans une branche.
- **Profil d'exécution :** une seule PR, sur une branche dédiée, revue avant fusion. Ni données ni secrets dans Git.
- **Qui termine :** la personne qui prend T01 ; une fois fusionné, le statut de T01 passe à FAIT dans `TODO.md`.

---

## Product Contract

### Summary

Le plan livre le contrat `Candidate → Evidence → Alert` : un module Python de référence avec validation, des fixtures partagées qui mélangent des exemples publics réels et des cas fictifs étiquetés, un adaptateur qui fait parler l'indice commune + presse (B02) ce format, et une page `docs/data/contrat.md`. Les indices, le score, la chaîne et l'interface restent hors de ce plan ; ils consomment le contrat.

### Problem Frame

Quatre ou cinq personnes construisent en parallèle les indices B01 à B04, le score V0 (B06), la file d'alertes et la fiche domaine (E03, E04), la chaîne de bout en bout (T02) et les chiffres d'évaluation (C03, C04). Sans format commun, chacune invente le sien et l'assemblage du jour 2 devient une réécriture. Le jury, où siègent VIGINUM et un spécialiste des réseaux, regardera aussi la rigueur : un indice qui n'a pas tourné ne doit jamais se lire comme un indice négatif, un domaine fictif ne doit jamais passer pour réel, et la vérité terrain (RRN, CPPAP) ne doit jamais devenir une entrée du score.

### Requirements

**Enregistrements**

- R1. Un Candidate représente un domaine enregistrable unique et rassemble toutes ses observations (source, date, nom d'hôte observé, référence à l'enregistrement brut), pour qu'un domaine vu par certstream et par l'Afnic ne compte qu'une fois.
- R2. Un Candidate conserve les noms d'hôte observés en plus du domaine enregistrable, car la réduction par la liste des suffixes publics fait perdre l'imitation (`diplomatie.gouv.fm` devient `gouv.fm`).
- R3. Une Evidence est le résultat d'un indice, dans une version donnée, sur un nom d'hôte d'un Candidate : statut, force sur une échelle commune, valeur propre à l'indice, phrase d'explication en français.
- R4. Une Evidence distingue trois statuts : présent, absent, non calculé. Un statut « non calculé » porte toujours sa raison : filtré par l'indice 1, entrée manquante, erreur, indice pas encore construit.
- R5. Une Evidence peut désigner d'autres Candidates quand le fait observé concerne un groupe (même certificat, rafale de la même autorité dans la même heure).
- R6. Une Alert existe pour chaque Candidate passé par le score, avec un drapeau « alerté », la liste des Evidence utilisées et leurs versions, le score et la contribution de chaque indice une fois B06 livré.
- R7. Une Alert compte pour le jour UTC de la première observation de son Candidate, pour que les alertes par jour (C04) aient une seule définition.
- R8. Une Alert porte la décision de revue de l'analyste (non revue, confirmée, écartée, indéterminée), son auteur, sa date et une note. La valeur par défaut est « non revue ». Le contrat la définit mais rien ne la stocke encore.

**Garde-fous**

- R9. Aucun champ du contrat ne formule un verdict : les sorties sont des indices pour un analyste.
- R10. Chaque enregistrement indique s'il est réel ou fictif, avec une note de provenance, et cette information remonte jusqu'à l'Alert affichée.
- R11. La vérité terrain (étiquettes RRN, appartenance à la CPPAP) n'apparaît dans aucun champ qu'un indice ou le score peut lire. Les étiquettes des fixtures vivent dans un fichier à part.

**Partage**

- R12. Tout producteur peut vérifier ses sorties contre le contrat avant de les publier, avec des messages d'erreur qui nomment la ligne et le champ fautifs.
- R13. Des fixtures communes couvrent les cas réels de la démo et les cas limites, et servent de point de départ aux tests de B01 à B06, E03, E04 et T02.
- R14. L'indice commune + presse existant (B02) produit des Evidence conformes sans changement de son code.

### Key Decisions

- **Stockage en fichiers, pas de base de données pour l'instant.** Les enregistrements circulent en JSONL, sur S3 pour les données réelles. Une base PostgreSQL sur Onyxia ne deviendra utile que quand l'interface aura besoin d'un état de revue partagé. (session-settled: user-approved — chosen over une base PostgreSQL sur Onyxia dès T01 : aucun consommateur n'a encore besoin d'état partagé.) Governs R8, R12.
- **Fixtures mixtes réel et fictif, étiquetées.** Exemples publics réels pour la démo, cas fictifs pour les cas limites, chacun marqué. (session-settled: user-approved — chosen over des fixtures entièrement fictives : la démo et l'évaluation doivent reposer sur des cas réels.) Governs R10, R13.
- **Un adaptateur pour B02 prouve que le contrat tient sur du code réel.** (session-settled: user-approved — chosen over un contrat validé seulement sur des exemples écrits à la main : un format jamais confronté à un vrai indice cache ses trous.) Governs R14.
- **La décision de revue fait partie du contrat dès maintenant.** (session-settled: user-approved — chosen over l'ajouter plus tard : E01 et E04 conçoivent la fiche domaine dès J1.) Governs R8.

### Scope Boundaries

- Hors plan : les indices B01, B03, B04, B05 ; le score B06 ; la normalisation des entrées Afnic et certstream en Candidates (A07) ; la chaîne T02 ; l'interface E03, E04 ; l'export STIX E07. Ils consomment le contrat.
- Hors plan : l'étage 2 (comptes, publications). Le contrat ne couvre que des domaines.

#### Deferred to Follow-Up Work

- Disposition des fichiers sur S3 par exécution (`s3://paquitop/eidolon/…`) : décidée par T02, qui est le premier à écrire des données réelles.
- Stockage des décisions de revue (fichier ou PostgreSQL sur Onyxia) : décidé avec E02 et E04.
- Correspondance Evidence → objets STIX (`indicator`, `x_opencti_score`) : E07.

#### Considered and not built

- Schéma JSON exporté pour des consommateurs non Python : pas de consommateur non Python aujourd'hui (Streamlit ou FastAPI restent en Python). À revoir si E02 choisit un front JavaScript.
- Dépendance `pydantic` : la validation tient en quelques fonctions de la bibliothèque standard, et les collecteurs existants n'ont pas de dépendance. À revoir si les règles de validation se multiplient.
- Garde automatique qui bloquerait la lecture des étiquettes par le score : une règle de nommage, un fichier séparé et un test sur les fixtures suffisent (R11) ; un contrôle à l'exécution n'attraperait rien de plus dans un code de 3 jours.

### Success Criteria

- Une personne qui prend B01, B06 ou E04 écrit ses premiers tests en chargeant les fixtures, sans poser de question sur le format.
- La sortie de l'indice commune + presse sur les fixtures passe la validation sans retouche manuelle.

### Sources

- [TODO.md](../../TODO.md), tâches T01, A07, B01 à B06, C03 à C05, E03, E04, T02, T03.
- [docs/architecture.md](../architecture.md) : indices de l'étage 1, filtrage séquentiel, score expliqué.
- [docs/certificats.md](../certificats.md) : champs du flux certstream, jokers, sous-domaines.
- [docs/donnees.md](../donnees.md) : liste Afnic quotidienne publiée pour la veille, archives sur S3.
- [docs/data/local-press-index.md](../data/local-press-index.md) : sortie de l'indice commune + presse.

---

## Planning Contract

### Key Technical Decisions

- KTD1. **Un module Python sans dépendance externe, `scripts/eidolon_contract/`.** Les trois enregistrements sont des dataclasses de la bibliothèque standard, avec des fonctions de lecture et d'écriture JSONL (gzip accepté) et une validation qui renvoie la liste des erreurs. Les collecteurs (`scripts/enregistrer_certstream.py`, `scripts/archiver_afnic.py`) n'ont aucune dépendance, et le contrat doit pouvoir s'importer partout. Identifiants en anglais, comme `scripts/cppap_lib/`.
- KTD2. **Statut et force sont deux champs séparés.** `status` vaut `present`, `absent` ou `not_computed` ; `reason` est obligatoire si et seulement si le statut est `not_computed` ; `strength` vaut `none`, `weak`, `medium` ou `strong`, vaut `none` pour un indice absent et reste vide pour un indice non calculé. Le score lit `status` et `strength` ; `value` reste propre à chaque indice. Cela rend R4 vérifiable et donne à B06 une échelle commune sans connaître chaque indice.
- KTD3. **Identifiants déterministes et préfixés**, sur le modèle de `hnc:` et `dom:` dans `scripts/02_build_cppap.py` : `cand:<domaine enregistrable>`, une Evidence identifiée par Candidate, nom d'hôte, indice et version, une Alert par Candidate et version du score. Relancer un indice ne crée pas de doublon.
- KTD4. **Dates en ISO 8601 UTC, avec une précision explicite.** Chaque observation porte `observed_at` et `date_precision` (`second` ou `day`). `observed_at` est le moment où la source a rendu le domaine visible : réception pour certstream, date de publication du fichier pour l'Afnic quotidien (publié pour la veille). Le jour d'une Alert (R7) est le jour UTC de la plus ancienne `observed_at`.
- KTD5. **Version du contrat dans chaque enregistrement** (`contract_version`, chaîne du type `contract-0.1.0`, comme `INDEX_VERSION` dans `scripts/cppap_lib/local_press_index.py`). Un fichier sur S3 reste lisible après une évolution du contrat.
- KTD6. **Fixtures en JSONL sous `tests/fixtures/contract/`.** Le `.gitignore` exclut `data/` et tous les `*.parquet` ; les fixtures doivent donc être du texte hors de `data/`. Les étiquettes de vérité terrain vont dans un fichier séparé, `labels.jsonl`, que seuls les tests et l'évaluation lisent (R11).
- KTD7. **L'adaptateur B02 traduit la sortie de `assess_domain` sans toucher au module.** `parse_ok=False` devient `not_computed` avec la raison « erreur » ou « entrée manquante » selon le drapeau ; `signal=False` devient `absent` avec une phrase d'explication écrite par l'adaptateur (l'indice laisse `evidence` vide) ; `signal=True` devient `present` avec la force de l'indice et sa phrase. Le champ `known_media_domain`, tiré de la CPPAP, n'est pas recopié dans `value`, ni comme clé ni comme élément de la liste `flags`, où `assess_domain` l'ajoute aussi (R11) : l'exclusion des domaines officiels relève de A07.

### High-Level Technical Design

```mermaid
erDiagram
    CANDIDATE ||--|{ OBSERVATION : "rassemble"
    CANDIDATE ||--o{ EVIDENCE : "reçoit, une par indice, version et nom d'hôte"
    EVIDENCE }o--o{ CANDIDATE : "related_candidates (faits de groupe)"
    CANDIDATE ||--o{ ALERT : "une par version du score"
    ALERT }o--|{ EVIDENCE : "evidence_ids utilisées"
    ALERT ||--|| REVIEW : "décision de l'analyste, non revue par défaut"
    CANDIDATE {
        string candidate_id "cand:<domaine enregistrable>"
        string registrable_domain
        list hostnames
        object provenance "real ou synthetic + note"
    }
    OBSERVATION {
        string source "certstream, afnic_daily, afnic_monthly, crtsh"
        string observed_at "ISO 8601 UTC"
        string date_precision "second ou day"
        string hostname
        string raw_ref "fichier et ligne, ou émetteur + numéro de série"
    }
    EVIDENCE {
        string indicator "et indicator_version"
        string hostname
        string status "present, absent, not_computed"
        string reason "obligatoire si not_computed"
        string strength "none, weak, medium, strong"
        object value "propre à l'indice"
        string explanation "phrase en français"
    }
    ALERT {
        string alert_day "jour UTC de la première observation"
        bool alerted
        number score "vide avant B06"
        object contributions "par indice"
    }
```

Les statuts d'une Evidence suivent cette règle de cohérence, vérifiée par la validation :

| `status` | `reason` | `strength` | `explanation` |
|---|---|---|---|
| `present` | vide | `weak`, `medium` ou `strong` | obligatoire |
| `absent` | vide | `none` | obligatoire |
| `not_computed` | `filtered_out`, `missing_input`, `error` ou `not_implemented` | vide | facultative |

### Output Structure

```text
scripts/eidolon_contract/
  __init__.py          version du contrat et réexports
  model.py             enregistrements, validation, lecture et écriture JSONL
  local_press.py       adaptateur de l'indice commune + presse (B02)
tests/
  fixtures/contract/
    candidates.jsonl
    evidence.jsonl
    alerts.jsonl
    labels.jsonl       vérité terrain, lue seulement par les tests et l'évaluation
  test_contract_model.py
  test_contract_fixtures.py
  test_contract_local_press.py
docs/data/contrat.md
```

### Assumptions

- Le préfixe S3 `s3://paquitop/eidolon/` reste lisible sans identifiants : la ligne certstream réelle de `liberation.xyz` (heure 09 du 02/12/2026) et un domaine de presse locale de la CPPAP en sont extraits pour les fixtures.
- Python 3.11 ou plus récent (déjà exigé par `requirements-referentiel.txt`), ce qui donne `StrEnum`.

---

## Implementation Units

### U1. Enregistrements, validation et fichiers JSONL

- **Goal :** définir Candidate (avec ses observations), Evidence, Alert et Review, les règles de cohérence, et la lecture et l'écriture JSONL.
- **Requirements :** R1 à R10, R12 ; KTD1 à KTD5.
- **Dependencies :** aucune.
- **Files :**
  - créer `scripts/eidolon_contract/__init__.py`, `scripts/eidolon_contract/model.py` ;
  - tester dans `tests/test_contract_model.py`. Ce test attrape les règles de cohérence et les erreurs de format ; il ne vérifie pas que les indices réels les respectent (U2, U3).
- **Approach :**
  1. Dataclasses figées, valeurs énumérées par `StrEnum`, conversion vers et depuis un dictionnaire JSON.
  2. Une fonction de validation par type, qui renvoie la liste des erreurs au lieu de lever à la première.
  3. Une lecture JSONL (gzip accepté selon l'extension) qui valide chaque ligne et signale le numéro de ligne et le champ fautifs ; une écriture qui refuse un enregistrement invalide.
  4. Le jour d'une Alert se déduit des observations du Candidate (KTD4), pas d'une saisie libre.
- **Patterns to follow :** `INDEX_VERSION` et `RESULT_FIELDS` dans `scripts/cppap_lib/local_press_index.py` ; identifiants préfixés de `scripts/02_build_cppap.py` ; écriture gzip ligne par ligne de `scripts/enregistrer_certstream.py`.
- **Test scenarios :**
  - Un Candidate avec deux observations (certstream à la seconde, Afnic quotidien au jour) fait un aller-retour JSON sans perte.
  - Une Evidence `not_computed` sans `reason` est refusée, avec un message qui nomme `reason`.
  - Une Evidence `absent` avec `strength` à `weak` est refusée.
  - Une Evidence `present` sans phrase d'explication est refusée.
  - Une date sans fuseau ou hors UTC est refusée.
  - Le jour d'une Alert vaut le jour UTC de la plus ancienne observation, y compris quand celle-ci est à la précision du jour.
  - Une Alert sans décision de revue reçoit « non revue ».
  - Un fichier JSONL dont la troisième ligne est invalide produit une erreur qui cite la ligne 3.
  - Un fichier `.jsonl.gz` se lit comme un fichier non compressé.
- **Verification :** les tests passent sur un Python sans pandas ni pyarrow ; `model.py` n'importe que la bibliothèque standard.

### U2. Adaptateur de l'indice commune + presse

- **Goal :** transformer la sortie de `assess_domain` en Evidence conforme.
- **Requirements :** R3, R4, R11, R14 ; KTD2, KTD7.
- **Dependencies :** U1.
- **Files :**
  - créer `scripts/eidolon_contract/local_press.py` ;
  - tester dans `tests/test_contract_local_press.py`. Ce test attrape les erreurs de correspondance entre les deux formats ; il ne vérifie pas la qualité de l'indice, déjà testée par `tests/test_geo_index_lexicon.py`.
- **Approach :**
  1. Lire le dictionnaire produit par `assess_domain` et appliquer la correspondance de KTD7.
  2. Reprendre `index_version` comme version de l'indice, avec les versions du lexique et du référentiel géographique dans `value`.
  3. Ne jamais recopier `known_media_domain` : ni le champ, ni l'élément du même nom dans `flags` (KTD7).
- **Execution note :** les ressources de l'indice (`geo_variants.parquet`, liste des suffixes publics, domaines CPPAP) ne sont pas dans la copie locale ; construire un `Resources` minimal à la main dans le test, comme `tests/test_geo_index_lexicon.py`, plutôt que de dépendre de S3.
- **Patterns to follow :** construction de `Resources` dans `tests/test_geo_index_lexicon.py` ; saut conditionnel de `tests/conftest.py` quand une ressource manque.
- **Test scenarios :**
  - Un nom de type commune + mot de presse donne une Evidence `present`, avec la force de l'indice et sa phrase.
  - Un nom avec seulement une commune donne une Evidence `absent`, force `none`, avec une phrase écrite par l'adaptateur.
  - Un nom illisible (`parse_ok` faux, drapeau `unparseable`) donne `not_computed` avec la raison `error`.
  - Un nom sans domaine enregistrable donne `not_computed` avec la raison `missing_input`.
  - Un domaine connu de la CPPAP donne une Evidence dont `value` ne contient la chaîne `known_media_domain` nulle part, ni comme clé ni dans la liste `flags`.
  - Chaque Evidence produite passe la validation de U1.
- **Verification :** toutes les sorties de l'adaptateur sur les fixtures de U3 passent la validation.

### U3. Fixtures communes et étiquettes

- **Goal :** fournir un jeu d'exemples réels et fictifs, cohérent et validé, que les autres équipes chargent dans leurs tests.
- **Requirements :** R5, R10, R11, R13 ; KTD6.
- **Dependencies :** U1, U2.
- **Files :**
  - créer `tests/fixtures/contract/candidates.jsonl`, `evidence.jsonl`, `alerts.jsonl`, `labels.jsonl` ;
  - tester dans `tests/test_contract_fixtures.py`. Ce test attrape une fixture invalide, une référence cassée ou une fuite de vérité terrain ; il ne dit rien de la justesse des indices.
- **Approach :**
  1. Cas réels : `liberation.xyz`, avec sa vraie ligne certstream récupérée sur S3 ; un vrai titre de presse locale choisi dans les domaines CPPAP.
  2. Cas à domaine réel et observation fictive, marqué comme fictif avec une note : `gouv.fm` vu sous le nom d'hôte `diplomatie.gouv.fm` (domaine publié par VIGINUM pour RRN, aucune observation réelle dans nos flux).
  3. Cas fictifs en `*-fictif.fr`, comme `tests/test_pipeline.py` : un indice en erreur, un candidat filtré par l'indice 1, deux domaines couverts par le même certificat avec une Evidence de groupe, un nom d'hôte joker, une observation Afnic au jour, une Alert écartée par l'analyste.
  4. Étiquettes (RRN, CPPAP) uniquement dans `labels.jsonl`.
- **Test scenarios :**
  - Chaque ligne des quatre fichiers passe la validation de U1.
  - Chaque `candidate_id` cité par une Evidence ou une Alert existe dans `candidates.jsonl`, et chaque `evidence_id` d'une Alert existe dans `evidence.jsonl`.
  - Aucun enregistrement marqué réel n'a de domaine en `-fictif.fr`, et tout enregistrement fictif porte une note de provenance.
  - Aucune Evidence ni Alert ne contient de marqueur de vérité terrain (`known_media_domain`, `label`, `rrn`), ni comme clé ni comme valeur, y compris dans une liste ; `labels.jsonl` est le seul fichier qui en contient.
  - Les deux domaines du certificat partagé se désignent mutuellement dans leurs Evidence de groupe.
  - Chaque statut (présent, absent, non calculé) et chaque raison de non-calcul apparaît au moins une fois.
- **Verification :** une personne peut charger les fixtures en une ligne et obtenir des objets validés.

### U4. Documentation et suivi

- **Goal :** expliquer le contrat aux équipes, en français, et marquer T01 comme fait.
- **Requirements :** R9, R12, R13.
- **Dependencies :** U1, U2, U3.
- **Files :**
  - créer `docs/data/contrat.md` ;
  - modifier `TODO.md` (statut et livrable de T01), `docs/architecture.md` (lien depuis la section Score), `README.md` (arborescence).
- **Approach :**
  1. `docs/data/contrat.md` : les trois enregistrements, le tableau de cohérence des statuts, la règle du jour d'une Alert, la règle sur la vérité terrain, comment valider sa sortie, la liste des fixtures et ce que chacune illustre.
  2. Vocabulaire neutre (« indice », « piste »), sans verdict (R9).
- **Test expectation :** none -- documentation seule.
- **Verification :** chaque champ du module apparaît dans la page, et la page cite les fixtures par leur nom de fichier.

---

## Verification Contract

| Vérification | Commande ou contrôle | Prouve |
|---|---|---|
| Installation | `pip install -r requirements-referentiel.txt` (pytest n'est pas installé dans le service) | environnement de test |
| Tests du contrat | `python -m pytest tests/test_contract_model.py tests/test_contract_local_press.py tests/test_contract_fixtures.py` | U1, U2, U3 |
| Non-régression | `python -m pytest tests/` | les tests existants de `cppap_lib` passent toujours |
| Sans dépendance | lecture de `scripts/eidolon_contract/model.py` : imports de la bibliothèque standard seulement | KTD1 |
| Pas de données dans Git | `git status` ne montre aucun fichier sous `data/` ni aucun `*.parquet` | règle Git de `TODO.md` |

---

## Definition of Done

- U1 à U4 livrés dans une seule PR, tests verts.
- Les fixtures réelles viennent de vrais enregistrements (ligne certstream, domaine CPPAP), avec leur référence brute dans l'observation.
- `TODO.md` indique T01 comme FAIT, avec le lien vers la PR et vers `docs/data/contrat.md`.
- Aucun code d'essai abandonné ni fichier temporaire ne reste dans le diff.
