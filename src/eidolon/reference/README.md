# src/eidolon/reference/ : référentiels du légitime

| | |
|---|---|
| **Tâches** | A05, A06, A08, A09 (et chargement des sorties de A02, A04) |
| **Rôle** | Charger ce qui est légitime : médias CPPAP, communes COG, lexique, institutions, médias étrangers, flux RSS. |
| **Lit** | `data/processed/` (sorties de `scripts/`) et les CSV de ce dossier |
| **Écrit** | des référentiels en mémoire |
| **Règle** | Jamais de domaine malveillant ici : la vérité terrain va dans `evaluation/`. |

| Fichier | Tâche | Profil | Comment le remplir |
|---|---|---|---|
| `institutions.csv` | A05 | non technique | une ligne par domaine : gouv.fr, ministères, partis, candidats ; `source` = page où le domaine a été vérifié |
| `medias_etrangers.csv` | A06 | non technique | médias imités par RRN absents de la CPPAP (Spiegel, Bild…) |
| `lexique_presse_v1.csv` | A04 | non technique | mots et expressions « de presse » (85), annotés par Arthur et Chiara ; lu par B02 via `pipeline.contexte_par_defaut()` |
| `stoplist_lieux_v1.csv` | A04 | non technique | noms de communes qui sont aussi des mots courants (20) : B02 ne les prend pas pour des lieux |
| `flux_rss.csv` | A08 (**hors MVP**, P1) | non technique | un flux RSS par ligne : `nom`, `domaine`, `url_flux`, `langue`, `source`, `date_verification`, `conditions`, `couche` (nationale, regionale, imitee_rrn). Vérifier que le flux se lit (`python scripts/archiver_rss.py`) ; un éditeur qui refuse notre robot (403) ne va pas dans la liste |
| `charger.py` | — | technique | lecture des référentiels |
| `logos.py` | A09 | technique | chargeur du référentiel visuel (paquets B05 dans `data/reference/logos/`, `make logos`) : recherche par domaine ou entité, logos partagés, unités de comptage ([logos.md](../../../docs/data/logos.md)) |


Responsables et statuts : [TODO.md](../../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../../docs/architecture-repo.md).
