# Carte du dépôt : quelle tâche, quel endroit

**C'est la page de référence pour savoir où travailler.** Elle se lit dans les deux sens :

- [J'ai une tâche → où j'écris ?](#jai-une-tâche--où-jécris-) : toutes les tâches de [TODO.md](../TODO.md), A01 à T05 ;
- [Je suis dans un dossier → à quoi il sert ?](#je-suis-dans-un-dossier--à-quoi-il-sert-) : tous les dossiers.

Les responsables et les statuts sont **uniquement** dans [TODO.md](../TODO.md), pour qu'il n'y ait qu'un seul endroit à tenir à jour. [architecture.md](architecture.md) explique ce que fait le produit ; cette page explique où se trouve chaque chose.

Chaque dossier a un `README.md` au même format : **Tâches, Rôle, Lit, Écrit, Règle**.

## Qui possède quoi

Chaque dossier du code appartient à une équipe : elle y écrit librement ; les autres le lisent et l'importent, sans le modifier (sinon : PR relue par l'équipe propriétaire). Membres et tâches : [TODO.md](../TODO.md).

```mermaid
flowchart TB
    classDef tech stroke:#3b82f6,stroke-width:2px
    classDef ds stroke:#ea580c,stroke-width:2px
    classDef ana stroke:#16a34a,stroke-width:2px
    COL["Collecte · scripts/<br/>A01 Paco : Afnic, certstream, crt.sh"]:::tech
    REF["Référentiels · reference/*.csv<br/>CPPAP, COG, lexique (Rose, fait)<br/>institutions A05 · médias étrangers A06"]:::ana
    SRC["sources/ → Candidate<br/>A07 Omar"]:::tech
    CHG["reference/charger.py<br/>charge les référentiels une fois"]:::tech
    subgraph IND["indices/ → Evidence · un fichier par indice"]
        NOM["nom.py · B01 Rose"]:::tech
        CP["commune_presse.py · B02 Rose"]:::tech
        INF["infra.py · B03 Paco"]:::tech
        CON["contenu.py · B04 Paco"]:::ds
        VIS["visuel.py · B05 Dan, Zoé<br/>codé, non branché"]:::ds
    end
    PRI["priorisation.py · P Rose<br/>budget de B04 et B05 (option)"]:::tech
    SCO["score/ → Alert<br/>B06 Dan, Paco : V0 · corroboration Rose<br/>S8 second axe Rose (option)"]:::ds
    COO["coordination/ · D02 Zoé, Dan<br/>graphe, sur fixtures"]:::ds
    APP["app/ · interface<br/>E03, E04 Kays · E05 Paco"]:::tech
    EXP["export/ · STIX<br/>E07 Kays · E08 DISARM Arthur, Chiara"]:::tech
    EVA["evaluation/<br/>C03 Dan · C04 Rose · A07b Omar · C01, C05 Arthur, Chiara"]:::ds
    COL --> SRC -->|Candidate| IND
    REF --> CHG -->|Referentiels| IND
    PRI -.->|qui reçoit B04, B05| IND
    IND -->|Evidence| SCO -->|data/out/| APP & EXP & EVA
    SCO -.->|domaines signalés| COO
```

Bleu : Tech (Kays, Omar, Paco, Rose) · orange : Data science (Dan, Zoé) · vert : Analyse et référentiels (Arthur, Chiara). **`contract.py` (T01) fixe `Candidate`, `Evidence`, `Alert` et `Revue` : il ne change que par une PR relue par un membre de chaque équipe.**

## Démarrer en 3 commandes

```bash
make installer   # .venv + paquet eidolon et ses dépendances
make donnees     # données de l'équipe depuis le S3 (sans identifiants, ~145 Mo) → data/
make test        # ~650 tests pytest et 14 unittest réussis une fois les données présentes (3/12 : 651 réussis, 2 ignorés)
```

## Périmètre du MVP

Le MVP correspond aux tâches **P0** du TODO. Le reste attend que la chaîne MVP tourne (T02) : les fichiers existent, mais leur en-tête indique « HORS MVP ».

| | Briques | Fichiers |
|---|---|---|
| **MVP (P0)** | données et référentiels, indices nom + commune/presse + infrastructure, score V0, file d'alertes, fiche domaine, revue de l'analyste, évaluation RRN et alertes/jour, démo hors ligne, pitch | `sources/`, `reference/charger.py`, `institutions.csv`, `medias_etrangers.csv`, `indices/nom.py`, `commune_presse.py`, `infra.py`, `score/regles_v0.py`, `pipeline.py`, `app/`, `evaluation/`, `docs/produit/`, `docs/pitch/` |
| **Au-delà du MVP, fait (P1)** | contenu reformulé (B04) et corpus RSS (A08), journal et pseudonymisation (D03), STIX et DISARM (E07, E08), vue infrastructure (E05), déploiement Onyxia (T05) ; options désactivées par défaut : score par corroboration, priorisation P, second axe S8 ; graphe D02 sur fixtures | `indices/contenu.py`, `reference/flux_rss.csv`, `conformite/`, `export/`, `score/regles_corroboration.py`, `priorisation.py`, `score/second_axe.py`, `coordination/` |
| **Au-delà du MVP, à faire ou non branché** | ressemblance visuelle (B05 : codée, pas branchée dans la chaîne), score V1 (B07), collecte Telegram et Bluesky (D01, D04, suspendues par F02), vue propagation (E06), assistant (B08) | `indices/visuel.py`, `score/`, `coordination/`, `app/` |

**Données de démo :** une journée Afnic (≈ 4 200 à 4 600 domaines) et un extrait de certstream rejoué (≈ un million de certificats par heure : chronométrer B01 tôt).

**Revue de l'analyste :** l'interface écrit les décisions (confirmer, écarter, à approfondir, indéterminé) dans `data/out/revues.jsonl`, séparé des sorties calculées : relancer le pipeline ne les efface jamais. Format : l'enregistrement `Revue` du contrat ([contrat.md](data/contrat.md)).

## Le flux en une image

```
            COLLECTE ET RÉFÉRENTIELS                         LE PRODUIT
                 (scripts/)                                (src/eidolon/)

 Afnic, certstream, crt.sh ──► data/afnic, data/certstream ──► sources/   ──► Candidate
 CPPAP, COG, lexique       ──► data/processed           ──► reference/       │
                                                                             ▼
                                                             indices/   ──► Evidence
                                                                             │
                                                             score/     ──► Alert ──► data/out/
                                                                                         │
                                         ┌───────────────────────────────────────────────┤
                                         ▼                     ▼                         ▼
                                      app/              export/ (STIX)            evaluation/
                                  (interface)                                (RRN, alertes/jour)
```

- **`scripts/` produit, `src/eidolon/` consomme.** Les scripts collectent et construisent les référentiels ; le produit lit leurs fichiers et ne les recalcule jamais.
- **Trois objets circulent entre les briques**, définis dans `src/eidolon/contract.py` (T01) : `Candidate`, `Evidence`, `Alert` ; un quatrième, `Revue`, porte les décisions de l'analyste. Une brique qui respecte le contrat peut être développée seule, sur les fixtures de `tests/fixtures/`.

## J'ai une tâche → où j'écris ?

Profil : **T** technique, **NT** non technique, **M** mixte.

### A — Données et référentiels
| Tâche | Où | Profil |
|---|---|---|
| A01 collecte Afnic, crt.sh, certstream | `scripts/archiver_afnic.py`, `enregistrer_certstream.py`, `premiers_certificats.py`, `sync_s3.sh` (existants) | T |
| A02 référentiels CPPAP et COG | `scripts/01…03`, `10…11`, `scripts/cppap_lib/` (existants) | T |
| A03 datasets sur S3 | `scripts/20_prepare_s3_export.py` (existant) | T |
| A04 annotation du lexique | `data/interim/lexicon/press_lexicon_annotation_v1.csv`, puis `scripts/13_lexicon_agreement.py` ([guide](data/lexicon-annotation-guide.md)) | NT |
| A05 institutions, partis, candidats | `src/eidolon/reference/institutions.csv` | NT |
| A06 médias étrangers imités | `src/eidolon/reference/medias_etrangers.csv` | NT |
| A07 normalisation des entrées | `src/eidolon/sources/` | T |
| A07b rejeu historique pour l'évaluation | `src/eidolon/sources/afnic_mensuel.py`, `evaluation/rejeu.py` | T |
| A08 corpus RSS | liste : `src/eidolon/reference/flux_rss.csv` (NT) ; archivage : nouveau script dans `scripts/` (T) | M |
| A09 référentiel visuel (logos, favicons) pour B05 | collecte et paquets : `scripts/50_collect_logos.py`, `51_build_b05_package.py`, `scripts/logos_lib/` ; chargeur : `src/eidolon/reference/logos.py` ; `make logos` ([doc](data/logos.md)) | T |

### B — Indices de détection
| Tâche | Où | Profil |
|---|---|---|
| B01 ressemblance du nom | `src/eidolon/indices/nom.py` | T |
| B02 commune + presse | `src/eidolon/indices/commune_presse.py` (adaptateur de `scripts/cppap_lib/local_press_index.py`) | T |
| B03 infrastructure | `src/eidolon/indices/infra.py` | T |
| B04 contenu reformulé (D3lta) | `src/eidolon/indices/contenu.py` | T |
| B05 ressemblance visuelle | `src/eidolon/indices/visuel.py` | T |
| B06 score V0 et par corroboration | `src/eidolon/score/regles_v0.py`, `regles_corroboration.py` (+ leurs `.toml`), [score.md](score.md) | T |
| S8 second axe (médias inventés) | `src/eidolon/score/second_axe.py` (+ `.toml`), [second_axe.md](second_axe.md) | T |
| B07 score V1 | `src/eidolon/score/` (nouveau fichier `logit_v1.py`) | T |
| B08 assistant d'analyse (bonus) | `src/eidolon/assistant/` (à créer si la tâche est lancée) | T |

### C — Évaluation
| Tâche | Où | Profil |
|---|---|---|
| C01 catégories des domaines RRN | `evaluation/` | M |
| C02 couverture TLS et `.fr` | `evaluation/` | T |
| C03 rappel sur RRN | `evaluation/` | T |
| C04 alertes par jour | `evaluation/` | T |
| C05 revue manuelle (guide et échantillons) | `evaluation/` | M |
| C06 comparaison des indices | `evaluation/` | T |

### D — Coordination (étage 2)
| Tâche | Où | Profil |
|---|---|---|
| D01 collecte Telegram | `src/eidolon/coordination/` ; identifiants dans `.env` | M |
| D02 graphe de co-partage | `src/eidolon/coordination/` | T |
| D03 journal et pseudonymisation | `src/eidolon/conformite/` | M |
| D04 Bluesky, autres indices | `src/eidolon/coordination/` | T |

### E — Produit et interface
| Tâche | Où | Profil |
|---|---|---|
| E01 parcours analyste, maquette | `docs/produit/` | NT |
| E02 choix du front, squelette | `app/api/` (FastAPI), `app/web/` (React) | T |
| E03 file d'alertes | `app/` | T |
| E04 fiche domaine et revue | `app/` ; décisions de revue → `data/out/revues.jsonl` | T |
| E05 vue infrastructure | `app/` | M |
| E06 vue propagation | `app/` | M |
| E07 export STIX | `src/eidolon/export/stix.py` | T |
| E08 table DISARM-FR | `src/eidolon/export/disarm.csv` | NT |

### F — Pitch, conformité, relations
| Tâche | Où | Profil |
|---|---|---|
| F01 questions aux organisateurs | `docs/questions-ouvertes.md` (existant) | NT |
| F02 conformité, diapositive CNIL | `docs/conformite-cnil.md` (existant), `src/eidolon/conformite/` | NT/M |
| F03 exemples sourcés | `docs/pitch/` | NT |
| F04 positionnement | `docs/pitch/` | NT |
| F05 scénario de démo | `docs/produit/` | M |
| F06 deck et répétition | hors dépôt (Drive Pitch & Démo) | NT/M |
| F07 README à jour | `README.md` | NT |

### T — Intégration
| Tâche | Où | Profil |
|---|---|---|
| T01 contrat et fixtures | `src/eidolon/contract.py`, `src/eidolon/indices/base.py`, `tests/fixtures/` | T |
| T02 chaîne de bout en bout | `src/eidolon/pipeline.py` | T |
| P priorisation des indices coûteux | `src/eidolon/priorisation.py` (+ `.toml`), [priorisation.md](priorisation.md) | T |
| T03 tests d'intégration | `tests/` | M |
| T04 démo hors ligne | `scripts/demo.py`, `src/eidolon/pipeline.py` (options de rejeu), `Makefile`, [demo.md](demo.md) | M |
| T05 déploiement | `Makefile` (`make onyxia`, `make verifier`), `scripts/verifier_service.py`, [deploiement-onyxia.md](deploiement-onyxia.md) ; Docker reporté (voir plus bas) | T |

## Je suis dans un dossier → à quoi il sert ?

| Dossier | Tâches | En une phrase |
|---|---|---|
| [scripts/](../scripts/) | A01 à A04 | collecte et construction des référentiels (existant, ne rien déplacer) |
| [scripts/cppap_lib/](../scripts/cppap_lib/) | A02, B02 | bibliothèque partagée : PSL, URL, noms de lieux, indice commune + presse |
| [scripts/logos_lib/](../scripts/logos_lib/) | A09 | référentiel visuel : collecte, contrôle qualité, paquets B05 (aucune comparaison visuelle) |
| [src/eidolon/](../src/eidolon/) | T01, T02 | le produit |
| [src/eidolon/sources/](../src/eidolon/sources/) | A07, A07b | entrées brutes → `Candidate` |
| [src/eidolon/reference/](../src/eidolon/reference/) | A05, A06, A08, A09 | ce qui est légitime ; CSV à remplir ; chargeur des logos (`logos.py`) |
| [src/eidolon/indices/](../src/eidolon/indices/) | B01 à B05 | un fichier par indice → `Evidence` |
| [src/eidolon/score/](../src/eidolon/score/) | B06, B07, S8 | `Evidence` → `Alert` ; second axe S8 |
| [src/eidolon/export/](../src/eidolon/export/) | E07, E08 | STIX 2.1 et DISARM-FR |
| [src/eidolon/coordination/](../src/eidolon/coordination/) | D01, D02, D04 | étage 2 : graphe de co-partage entre domaines signalés (D02, [doc](graphe-coordination.md)) |
| [src/eidolon/conformite/](../src/eidolon/conformite/) | D03, F02 | journal des collectes, pseudonymisation |
| [app/](../app/) | E02 à E06 | interface analyste : `make app` |
| [app/api/](../app/api/) | E02, E03, E04 | API FastAPI : lit `data/out/` (ou les fixtures), écrit les revues |
| [app/web/](../app/web/) | E02 à E06 | front React : file d'alertes, fiche domaine, revue |
| [evaluation/](../evaluation/) | C01 à C06 | chiffres ; seul endroit où la vérité terrain est lue |
| [tests/](../tests/) | T03 | tests ; [fixtures/](../tests/fixtures/) : jeux communs (T01) |
| [docs/produit/](produit/) | E01, F05 | parcours analyste, maquettes, scénario de démo |
| [docs/pitch/](pitch/) | F03, F04 | exemples sourcés ; positionnement et deck sur le Drive |
| [docs/data/](data/) | A02, A04, B02 | documentation des référentiels |
| `docs/` (racine) | F01, F02 | état du projet ([etat-projet.md](etat-projet.md)), contexte, données, conformité, questions ouvertes, doc des indices et du score |
| [docs/plans/](plans/) | — | plans d'implémentation réalisés, gardés pour mémoire |
| `data/` (ignoré par Git) | — | copies locales de `s3://paquitop/eidolon/` (`make donnees`), sorties `data/out/`, revues `data/out/revues.jsonl` |

## Règles

1. **Un dossier, une équipe ; un fichier, une personne.** Chaque équipe possède ses dossiers (voir « Qui possède quoi ») ; deux personnes ne modifient pas le même fichier en parallèle. Exception : `contract.py`, qui ne change que par une PR relue par un membre de chaque équipe.
2. **Le contrat est livré (T01) : on code contre lui.** Champs et règles : [data/contrat.md](data/contrat.md) ; fixtures communes : `tests/fixtures/contract/`. Un besoin de champ nouveau passe par une PR sur `contract.py`, pas par un dictionnaire local.
3. **On enveloppe `cppap_lib`, on ne le réécrit pas.** La PSL, le parsing d'URL et l'indice commune + presse existent déjà : `sources/normalisation.py` et `indices/commune_presse.py` les appellent.
4. **La vérité terrain ne sert qu'à l'évaluation.** RRN, CopyCop et Portal Kombat sont lus dans `evaluation/` uniquement. `evaluation/` importe `eidolon`, jamais l'inverse. La CPPAP décrit le légitime : ce n'est pas une liste de négatifs vérifiés.
5. **Un indice qui plante n'arrête rien.** Il produit une `Evidence` au statut `erreur` ; le score continue et l'interface l'affiche.
6. **Ni données ni secrets dans Git.** Les données sont sur `s3://paquitop/eidolon/` et en local dans `data/` (ignoré). Les secrets vont dans `.env` (ignoré). Seules les petites fixtures de `tests/fixtures/` sont versionnées.
7. **Une branche par tâche**, avec l'identifiant du TODO dans le nom (`feat/b01-indice-nom`).
8. **Nouveau dossier ou nouvelle tâche :** ajouter une ligne dans les deux tables de cette page et un `README.md` au même format.

## Installation

```bash
make installer                          # .venv + pip install -e . (dépendances lues dans requirements*.txt)
make maj                                # tout mettre à jour : git pull, dépendances, make donnees (après chaque fusion)
make donnees                            # référentiels, Afnic quotidien, crt.sh RRN, évaluation (PROPAGIA), PSL (~145 Mo)
make donnees CERTSTREAM=2026-12-02/12   # + une heure de certstream (~60 Mo) ; CERTSTREAM=tout : plus de 1 Go
make test                               # tests pytest (tests/) et unittest (scripts/)
make refs                               # reconstruit les référentiels hors ligne
```

Python 3.12 ou 3.13 (3.14 ne convient pas : `pandas==2.2.3` n'y existe pas). `pip install -e .` installe les dépendances et rend importables `eidolon` (dans `src/`) et `cppap_lib` (resté dans `scripts/`), sans rien déplacer. Les scripts existants fonctionnent comme avant.

`make donnees` remet chaque fichier du S3 à l'endroit où les scripts le produisent (`reference/cppap/<version>/` → `data/processed/cppap/<version>/`, etc.), vérifie les empreintes SHA-256 des référentiels et **met à jour un fichier modifié sur le S3** (taille ou empreinte différente). Seul le paquet d'annotation du lexique, édité à la main, n'est jamais écrasé : le bilan signale s'il diffère du S3. Les dictionnaires de B01 (`reference/wordlists/`) et la vérité terrain d'évaluation (`evaluation/`, dont PROPAGIA) sont aussi récupérés. `make pipeline` signale par « ⚠ » une ressource facultative absente (dictionnaires de B01).

Sous WSL ou Debian, si `make installer` échoue sur `ensurepip`, installer `python3-venv`, ou créer l'environnement avec `uv venv --python 3.13 .venv` puis `uv pip install --python .venv/bin/python -e .`. C'est le cas des services VSCode Onyxia : `python3` y est en 3.14 et le Python 3.12 du système n'a pas `venv`. Sur un service Onyxia neuf, `make onyxia` gère ce cas sans uv (environnement sans pip, puis `get-pip.py`) et télécharge Node.js si besoin ([deploiement-onyxia.md](deploiement-onyxia.md)).

## Reporté volontairement

| Quoi | Pourquoi | Quand |
|---|---|---|
| Dockerfile, docker-compose | T05 a été fait sans image : `make onyxia` installe et vérifie un service Onyxia neuf. Une image dépendrait des dépendances lourdes (modèle de B04, Playwright pour B05) | Décision d'équipe, après le hackathon |
| `uv` et `uv.lock` | Décision séparée : `requirements*.txt` et `.venv` restent la référence | À décider en équipe |
| Déplacer `cppap_lib` dans `src/` | Casserait les scripts, les tests et les liens de la doc | Plus tard, par sa responsable, ou jamais |
