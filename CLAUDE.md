# CLAUDE.md

Règles d'équipe pour Claude Code sur eidolon. Préférences personnelles : `CLAUDE.local.md` (ignoré par Git).

## À lire d'abord
- [TODO.md](TODO.md) : tâches, responsables, statuts. Ne pas reprendre une tâche EN COURS sans en parler à son responsable.
- [docs/architecture-repo.md](docs/architecture-repo.md) : où va chaque morceau de code.
- [docs/architecture.md](docs/architecture.md) : ce que fait le produit.

## Commandes
- `make installer` : `.venv` (Python ≥ 3.12), `requirements*.txt`, `pip install -e .`
- `make test` : pytest sur `tests/`, unittest sur `scripts/test_*.py`
- `make refs` : référentiels hors ligne (`scripts/run_cppap.sh`)
- Les scripts se lancent avec `.venv/bin/python -I scripts/<script>.py`.

## Ne jamais
- Déplacer ou renommer `scripts/`, `scripts/cppap_lib/` ou les scripts existants (utilisés par `run_cppap.sh`, `sync_s3.sh`, les tests et la doc).
- Réécrire ce que `cppap_lib` fait déjà (PSL, URL, indice commune + presse) : l'importer.
- Versionner des données, du parquet, du SQLite, un `.env` ou des identifiants.
- Lire la vérité terrain (RRN, CopyCop, Portal Kombat) ailleurs que dans `evaluation/`, ou l'utiliser comme feature.
- Traiter la CPPAP comme des négatifs vérifiés, ou Afnic comme une population bénigne.
- Présenter des données synthétiques comme réelles.
- Modifier `src/eidolon/contract.py` sans le signaler explicitement dans la PR.
- Ajouter Docker, uv ou un framework de front sans décision d'équipe (voir « Reporté » dans architecture-repo.md).

## Conventions
- Documentation et messages en français. Sorties : « indice », « piste », jamais « faux média » ni « verdict » sur un domaine réel.
- Une branche et une PR par tâche, avec son identifiant : `feat/b01-indice-nom`. Ne pas pousser sur `main`.
- Un indice = un fichier dans `src/eidolon/indices/`, qui suit `indices/base.py`.
- Les petites fixtures de test vont dans `tests/fixtures/` (CSV ou JSONL, sans données personnelles).
- Données : `s3://paquitop/eidolon/` (lisible en anonyme sur `https://minio.lab.sspcloud.fr`), copiées en local dans `data/`.
