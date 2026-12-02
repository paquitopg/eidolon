# src/eidolon : le produit

Lit les données préparées par `scripts/`, produit des alertes dans `data/out/`. Ne recalcule jamais les référentiels.

| Dossier | Tâches | Lit | Écrit |
|---|---|---|---|
| [sources/](sources/) | A07 | `data/afnic`, `data/certstream` | `Candidate` |
| [reference/](reference/) | A05, A06 (+ sorties A02, A04) | `data/processed`, CSV du dossier | référentiels en mémoire |
| [indices/](indices/) | B01 à B05 | `Candidate` + référentiels | `Evidence` |
| [score/](score/) | B06, B07 | `Evidence` | `Alert` |
| [export/](export/) | E07, E08 | `Alert` | bundle STIX |
| [coordination/](coordination/) | D01 à D04 | domaines signalés | groupes de comptes |
| [conformite/](conformite/) | D03, F02 | collectes | journal, identifiants pseudonymisés |
| `contract.py` | T01 | | les trois objets communs |
| `pipeline.py` | T02 | tout | `data/out/` |
