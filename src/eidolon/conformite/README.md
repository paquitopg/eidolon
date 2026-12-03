# src/eidolon/conformite/ : conformité CNIL

| | |
|---|---|
| **Tâches** | D03 (journal des passages, pseudonymisation), F02 (règles) |
| **Rôle** | Journal des collectes, pseudonymisation par hachage salé, durées de conservation. |
| **Lit** | les passages de la chaîne T02 ; les identifiants de comptes de l'étage 2 (fixtures tant que D01 est suspendu) |
| **Écrit** | `data/out/journal.jsonl` (une ligne par passage), des identifiants pseudonymisés |
| **Règle** | Voir [docs/conformite-cnil.md](../../../docs/conformite-cnil.md). Aucun nom de domaine ni identifiant de personne dans le journal ; clé de pseudonymisation dans `.env`, jamais dans Git. |

| Fichier | Contenu |
|---|---|
| `journal.py` | ligne de journal F02 (section 5) : run_id, dates, statut, déclencheur, sources (nom, taille, empreinte), fenêtre UTC, volumes, versions, expiration (30 jours), purge ; écrit par `pipeline.main()`, y compris en cas d'échec |
| `pseudonymisation.py` | `pseudonymiser(identifiant, plateforme)` : HMAC-SHA-256, clé `EIDOLON_CLE_PSEUDO` (16 caractères au moins), code différent par plateforme, aucune table de correspondance |

Tests : `tests/test_conformite.py`. La purge n'est pas implémentée : effacement prévu à la fin du hackathon (copies locales), et règle automatique sur le S3 (Paco, Rose).


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
