# src/eidolon/coordination/ : étage 2

| | |
|---|---|
| **Tâches** | Étage 2, **Bluesky uniquement** (Telegram hors périmètre) : D02 (graphe de co-partage, `graphe.py`, `pipeline.py`, `similarite.py`, `collecte_rss.py`), D04 (collecte Bluesky : `watchlist.py`, `bluesky.py`, `bluesky_auth.py`, `collecte_bluesky.py`, `propagation.py`, `direct.py` pour le mode en direct) |
| **Rôle** | À partir d'un domaine signalé (S7, S8, liste analyste), retrouver les comptes Bluesky qui partagent ses URL et repérer le co-partage synchronisé. |
| **Lit** | alertes S7 (`data/out/alerts/`), dossiers S8 (`data/out/second_axe/`), liste analyste ; flux Jetstream ou searchPosts (après F02), ou fixtures `tests/fixtures/bluesky/` |
| **Écrit** | `data/out/propagation/` : partages pseudonymisés (7 jours), `journal.jsonl`, `graphe_bluesky.json` (lu par E06) |
| **Règle** | Collecte ciblée uniquement, désactivée sans validation F02 (`EIDOLON_D04_COLLECTE_REELLE=1` + référence). DID pseudonymisé par D03 dès la lecture. Liens statistiques par paire et communauté, jamais un verdict ni un score individuel. Clé HMAC dans `.env`, jamais dans Git. Doc : [docs/propagation-bluesky.md](../../../docs/propagation-bluesky.md). |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
