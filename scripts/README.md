# scripts/ : collecte, données et coordination

| | |
|---|---|
| **Rôle** | Collecter les données (Afnic, certstream, RSS), les récupérer depuis le S3, lancer la coordination Bluesky. |
| **Lit** | internet (Afnic, certstream, flux RSS, Bluesky), `s3://paquitop/eidolon/` |
| **Écrit** | `data/` en local, puis `s3://paquitop/eidolon/` (`sync_s3.sh`, avec identifiants) |
| **Règle** | La logique du produit va dans `src/eidolon/`, pas ici. `cppap_lib/` est importé par les indices : ne pas le renommer. |

| Fichiers | Rôle |
|---|---|
| `telecharger_donnees.py` | `make donnees` : S3 → `data/`, sans identifiants |
| `01_acquire_cppap.py` | Public Suffix List au commit figé (appelé par `make donnees`) |
| `recuperer_ressources_b01.py` | dictionnaires de B01 et B02, vérifiés par SHA-256 (`--verifier`) |
| `archiver_afnic.py`, `enregistrer_certstream.py`, `certstream.sh`, `archiver_rss.py`, `sync_s3.sh` | collecteurs (Afnic, certstream, corpus RSS) et envoi au S3 |
| `propagation_bluesky.py`, `connexion_bluesky.py`, `analyser_coordination.py`, `collecter_coordination.py` | coordination et propagation sur Bluesky |
| `cppap_lib/` | PSL, URL, normalisation, noms de lieux (importable : `pip install -e .`) |
| `test_*.py` | tests unittest des collecteurs |
