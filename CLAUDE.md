# CLAUDE.md

eidolon repère les nouveaux domaines qui imitent un média ou une institution française. Présentation : [README.md](README.md) ; méthode : [docs/methode.md](docs/methode.md) ; format des données : [docs/contrat.md](docs/contrat.md).

## Commandes
- `make installer` : `.venv` (Python 3.12 ou 3.13), `pip install -e ".[app,coordination]"` ; B04 : extra `contenu`
- `make donnees` : données du S3 dans `data/` (sans identifiants ; `CERTSTREAM=2026-12-02/12` pour une heure de certstream)
- `make pipeline` : dernière journée Afnic → `data/out/` ; `make test` : pytest ; `make app` : interface sur le port 8000
- Les scripts se lancent avec `.venv/bin/python -I scripts/<script>.py`.

## Règles
- Vocabulaire des sorties : « indice », « piste », « alerte » ; jamais « faux média » ni « verdict » sur un domaine réel.
- La vérité terrain (RRN, CopyCop, Portal Kombat) se lit seulement dans `evaluation/`, jamais comme feature.
- La CPPAP n'est pas une liste de négatifs vérifiés ; les créations Afnic ne sont pas une population bénigne.
- Des données synthétiques ou fictives ne sont jamais présentées comme réelles (`provenance.nature = "fictif"`).
- Ne jamais versionner de données, de parquet, de SQLite, de `.env`, de session ni d'identifiant.
- Le contrat (`src/eidolon/contract.py`) change avec sa `VERSION_CONTRAT` et `docs/contrat.md`.
- Un indice = un fichier dans `src/eidolon/indices/`, déclaré dans `pipeline.RAPIDES` ou `pipeline.COUTEUX` (convention : `indices/__init__.py`).
- Changer un paramètre du score = changer sa `version` dans `score/regles_corroboration.toml`.
- `scripts/cppap_lib/` est importé par les indices : l'importer, ne pas le réécrire ni le renommer.
- Documentation et messages en français. Ne pas pousser sur `main` ; pas de pull request sans demande.

Données : `s3://paquitop/eidolon/` (lisible en anonyme sur `https://minio.lab.sspcloud.fr`), copiées dans `data/`.
