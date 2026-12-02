# CLAUDE.md

Règles d'équipe pour Claude Code sur eidolon. Préférences personnelles : `CLAUDE.local.md` (ignoré par Git).

## Avant de toucher au code
1. Trouver la tâche dans [TODO.md](TODO.md) (identifiant A01, B01…, responsable, statut). Ne pas reprendre une tâche EN COURS sans en parler à son responsable.
2. Trouver où elle se fait dans [docs/architecture-repo.md](docs/architecture-repo.md) (table « J'ai une tâche → où j'écris ? »).
3. **Lire le `README.md` du dossier concerné** avant de le modifier : il donne les tâches, le rôle, les entrées, les sorties et la règle du dossier.
4. Rester dans les fichiers de sa tâche et dans les dossiers de son équipe (table « Qui possède quoi » de architecture-repo.md). Si une autre brique doit changer, le signaler au lieu de la modifier.
5. Vérifier le périmètre : un fichier marqué « HORS MVP » attend que la chaîne MVP (T02) tourne.

Ce que fait le produit : [docs/architecture.md](docs/architecture.md).

## Commandes
- `make installer` : `.venv` (Python 3.12 ou 3.13) et `pip install -e .` (dépendances lues dans `requirements*.txt`)
- `make maj` : tout mettre à jour (git pull, dépendances, `make donnees`), à lancer après chaque fusion dans `main`
- `make donnees` : télécharge et met à jour les données du S3 dans `data/` (sans identifiants ; `CERTSTREAM=2026-12-02/12` pour une heure de certstream)
- `make test` : pytest sur `tests/`, unittest sur `scripts/test_*.py`
- `make refs` : référentiels hors ligne (`scripts/run_cppap.sh`)
- Les scripts se lancent avec `.venv/bin/python -I scripts/<script>.py`.

## Contrat T01
Livré : `src/eidolon/contract.py` définit `Candidate`, `Evidence`, `Alert` et `Revue`, leurs règles de validation et la lecture-écriture JSONL ; documentation dans [docs/data/contrat.md](docs/data/contrat.md), fixtures dans `tests/fixtures/contract/`. Il ne change que par une PR relue par un membre de chaque équipe (Tech, Data science, Analyse). Un indice produit des `Evidence` en suivant `src/eidolon/indices/base.py` ; `indices/commune_presse.py` est l'exemple de référence.

## Ne jamais
- Déplacer ou renommer `scripts/`, `scripts/cppap_lib/` ou les scripts existants (utilisés par `run_cppap.sh`, `sync_s3.sh`, les tests et la doc).
- Réécrire ce que `cppap_lib` fait déjà (PSL, URL, indice commune + presse) : l'importer.
- Versionner des données, du parquet, du SQLite, un `.env` ou des identifiants.
- Lire la vérité terrain (RRN, CopyCop, Portal Kombat) ailleurs que dans `evaluation/`, ou l'utiliser comme feature.
- Traiter la CPPAP comme des négatifs vérifiés, ou Afnic comme une population bénigne.
- Présenter des données synthétiques comme réelles.
- Ajouter Docker, uv ou un framework de front sans décision d'équipe (voir « Reporté » dans architecture-repo.md).
- Ouvrir une pull request sans demande explicite.

## Conventions
- Documentation et messages en français. Sorties : « indice », « piste », jamais « faux média » ni « verdict » sur un domaine réel.
- Une branche par tâche, avec son identifiant : `feat/b01-indice-nom`. Ne pas pousser sur `main`.
- Un indice = un fichier dans `src/eidolon/indices/`, qui suit `indices/base.py`.
- Nouveau dossier : un `README.md` au même format que les autres (Tâches, Rôle, Lit, Écrit, Règle) et une ligne dans les deux tables de `docs/architecture-repo.md`.
- Les petites fixtures de test vont dans `tests/fixtures/` (CSV ou JSONL, sans données personnelles).
- Données : `s3://paquitop/eidolon/` (lisible en anonyme sur `https://minio.lab.sspcloud.fr`), copiées en local dans `data/`.
