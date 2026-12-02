# Organisation du code : qui écrit quoi, où

[architecture.md](architecture.md) explique **ce que fait** eidolon (étages, indices, sorties). Cette page explique **où se trouve le code**, pour que chacun sache où intervenir sans gêner les autres. Les tâches (A01, B01…) sont celles de [TODO.md](../TODO.md).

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
- **Trois objets circulent entre les briques**, définis dans `src/eidolon/contract.py` (T01) : `Candidate`, `Evidence`, `Alert`. Une brique qui respecte le contrat peut être développée seule, sur les fixtures de `tests/fixtures/`.

## Je travaille sur… → j'écris dans…

| Tâche | Où | Profil |
|---|---|---|
| A01 collecte Afnic, crt.sh, certstream | `scripts/archiver_afnic.py`, `enregistrer_certstream.py`, `premiers_certificats.py`, `sync_s3.sh` (existants) | T |
| A02, A03 référentiels CPPAP et COG | `scripts/01…03`, `10…11`, `20`, `scripts/cppap_lib/` (existants) | T |
| A04 annotation du lexique | `data/interim/lexicon/press_lexicon_annotation_v1.csv`, puis `scripts/13_lexicon_agreement.py` ([guide](data/lexicon-annotation-guide.md)) | NT |
| A05 institutions, partis, candidats | `src/eidolon/reference/institutions.csv` | NT |
| A06 médias étrangers imités | `src/eidolon/reference/medias_etrangers.csv` | NT |
| A07 normalisation des entrées | `src/eidolon/sources/` | T |
| A08 corpus RSS | liste des flux : à créer dans `src/eidolon/reference/` ; archivage : nouveau script dans `scripts/` | M |
| B01 à B05 indices | `src/eidolon/indices/<indice>.py`, un fichier chacun | T |
| B06, B07 score | `src/eidolon/score/` | T |
| B08 assistant d'analyse (bonus) | à créer dans `src/eidolon/` le moment venu | T |
| C01 à C06 évaluation | `evaluation/` | M |
| D01 à D04 étage 2 | `src/eidolon/coordination/` | T |
| D03, F02 conformité | `src/eidolon/conformite/`, [conformite-cnil.md](conformite-cnil.md) | M |
| E01 parcours analyste, maquette | `docs/` | NT |
| E02 à E06 interface | `app/` (vide tant que E02 n'est pas tranché) | T |
| E07 export STIX | `src/eidolon/export/stix.py` | T |
| E08 table DISARM-FR | `src/eidolon/export/disarm.csv` | NT |
| F01 à F06 pitch, questions, exemples | `docs/` | NT |
| T01 contrat et fixtures | `src/eidolon/contract.py`, `src/eidolon/indices/base.py`, `tests/fixtures/` | T |
| T02 chaîne de bout en bout | `src/eidolon/pipeline.py` | T |
| T03 tests d'intégration | `tests/` | M |

Chaque dossier a un README de quelques lignes : rôle, ce qu'il lit, ce qu'il écrit, règle à respecter.

## Règles

1. **Un fichier, une personne.** Deux personnes ne modifient pas le même fichier en parallèle. Exception : `contract.py`, qui ne change que par une PR relue.
2. **On enveloppe `cppap_lib`, on ne le réécrit pas.** La PSL, le parsing d'URL et l'indice commune + presse existent déjà : `sources/normalisation.py` et `indices/commune_presse.py` les appellent.
3. **La vérité terrain ne sert qu'à l'évaluation.** RRN, CopyCop et Portal Kombat sont lus dans `evaluation/` uniquement. `evaluation/` importe `eidolon`, jamais l'inverse. La CPPAP décrit le légitime : ce n'est pas une liste de négatifs vérifiés.
4. **Un indice qui plante n'arrête rien.** Il produit une `Evidence` au statut `erreur` ; le score continue et l'interface l'affiche.
5. **Ni données ni secrets dans Git.** Les données sont sur `s3://paquitop/eidolon/` et en local dans `data/` (ignoré). Les secrets vont dans `.env` (ignoré). Seules les petites fixtures de `tests/fixtures/` sont versionnées.
6. **Une branche et une PR par tâche**, avec l'identifiant du TODO dans le nom (`feat/b01-indice-nom`).

## Installation

```bash
make installer   # .venv + requirements*.txt + pip install -e . (Python ≥ 3.12)
make test        # tests pytest (tests/) et unittest (scripts/)
make refs        # reconstruit les référentiels hors ligne
```

`pip install -e .` rend importables `eidolon` (dans `src/`) et `cppap_lib` (resté dans `scripts/`), sans rien déplacer. Les scripts existants fonctionnent comme avant.

Sous WSL ou Debian, si `make installer` échoue sur `ensurepip`, installer `python3-venv`, ou créer l'environnement avec `uv venv --python 3.12 .venv`.

## Reporté volontairement

| Quoi | Pourquoi | Quand |
|---|---|---|
| Dockerfile, docker-compose (T05) | Rien à lancer tant que T02 ne tourne pas ; l'image dépend du choix du front et des dépendances lourdes (D3lta, Playwright) | Quand T02 tourne et E02 est tranché, avant la démo hors ligne (T04) |
| `uv` et `uv.lock` | Décision séparée : `requirements*.txt` et `.venv` restent la référence | À décider en équipe |
| Contenu de `app/` | Streamlit, ou FastAPI + front (`app/api/`, `app/web/`) : E02 | Après la décision E02 |
| Déplacer `cppap_lib` dans `src/` | Casserait les scripts, les tests et les liens de la doc | Plus tard, par sa responsable, ou jamais |
