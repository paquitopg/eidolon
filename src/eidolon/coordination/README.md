# src/eidolon/coordination/ : étage 2

| | |
|---|---|
| **Tâches** | **Hors MVP** (P1, D04 en P2) : D01 (collecte Telegram), D02 (co-partage), D04 (Bluesky, autres indices) |
| **Rôle** | À partir d'un domaine signalé, retrouver les comptes qui partagent ses liens de façon coordonnée. |
| **Lit** | les domaines signalés par l'étage 1 |
| **Écrit** | des groupes de comptes et leur score |
| **Règle** | Collecte ciblée uniquement (URL déjà signalées). Score par groupe, jamais par individu. Identifiants dans `.env`, jamais dans Git. |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
