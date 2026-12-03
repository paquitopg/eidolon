# scripts/ : collecte et référentiels (existant)

| | |
|---|---|
| **Tâches** | A01, A02, A03, A04 (travaux livrés ou en cours) |
| **Rôle** | Collecter les données (Afnic, certstream, crt.sh) et construire les référentiels (CPPAP, COG, lexique). |
| **Lit** | internet (Afnic, crt.sh, data.gouv.fr, Insee), le serveur certstream |
| **Écrit** | `data/` en local, puis `s3://paquitop/eidolon/` |
| **Règle** | **Ne rien déplacer ni renommer** : `run_cppap.sh`, `sync_s3.sh`, les tests et la doc utilisent ces chemins. Un nouveau script de collecte va ici ; la logique du produit va dans `src/eidolon/`. |

| Fichiers | Tâche | Doc |
|---|---|---|
| `archiver_afnic.py`, `enregistrer_certstream.py`, `certstream.sh`, `premiers_certificats.py`, `sync_s3.sh` | A01 collecte | [donnees.md](../docs/donnees.md), [certificats.md](../docs/certificats.md) |
| `01_…03_*.py` | A02 CPPAP | [cppap.md](../docs/data/cppap.md) |
| `10_…11_*.py` | A02 COG | [cppap.md](../docs/data/cppap.md) |
| `12_…13_*.py` | A04 lexique | [guide d'annotation](../docs/data/lexicon-annotation-guide.md) |
| `14_eval_local_press_index.py` | B02 | [local-press-index.md](../docs/data/local-press-index.md) |
| `20_prepare_s3_export.py` | A03 | [cppap.md](../docs/data/cppap.md) |
| `run_cppap.sh` | A02, A03 | reconstruit tout hors ligne |
| `telecharger_donnees.py` | — | `make donnees` (et `make maj`) : S3 → `data/`, sans identifiants ; met à jour les fichiers modifiés sur le S3, ne remplace jamais le paquet d'annotation du lexique |
| `inventaire_donnees_viginum.py` | — | inventaire des données VIGINUM |
| `50_collect_logos.py`, `51_build_b05_package.py`, `run_logos.sh`, `logos_lib/` | A09 | [logos.md](../docs/data/logos.md) : référentiel visuel pour B05 |
| `verifier_acces_s3.py` | A09 | permissions effectives d'un préfixe privé : politique du bucket + sondes anonymes sur un objet témoin, avant tout dépôt restreint |
| `recuperer_logos.py` | A09 | `make logos` : paquet public S3 → `data/reference/logos/`, SHA-256 vérifiés ; `--verifier` pour le paquet restreint |
| `cppap_lib/` | A02, B02 | PSL, URL, normalisation, noms de lieux, indice commune + presse (importable : `pip install -e .`) |
| `test_*.py` | — | tests unittest de la collecte |


Responsables et statuts : [TODO.md](../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../docs/architecture-repo.md).
