# app/api/ : API de l'interface analyste

| | |
|---|---|
| **Tâches** | E02 (squelette), E03 (file d'alertes), E04 (fiche domaine et revue) |
| **Rôle** | Servir au front les alertes, leur candidat, leurs indices et leurs revues, et enregistrer les décisions de l'analyste. |
| **Lit** | `data/out/alerts/`, `candidates/`, `evidence/` (contrat T01) ; à défaut `tests/fixtures/contract/` |
| **Écrit** | `data/out/revues.jsonl` (ou `revues_fixtures.jsonl` sur les fixtures), format `Revue`, ajouté à la suite |
| **Règle** | Ne calcule rien, ne lit jamais la vérité terrain (`etiquettes.jsonl`, RRN). Routes : `GET /api/alertes`, `GET /api/alertes/{id}`, `POST /api/alertes/{id}/revue`. |

Tests : `tests/test_app_api.py`. Lancement : voir [app/README.md](../README.md).
