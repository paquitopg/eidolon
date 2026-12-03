# scripts/logos_lib/ : référentiel visuel (logos, wordmarks, favicons)

| | |
|---|---|
| **Tâches** | A09 (référentiel visuel), données pour B05 (ressemblance visuelle : Dan, Zoé) |
| **Rôle** | Collecter, contrôler et empaqueter les logos et icônes des médias CPPAP, institutions A05 et médias étrangers A06, avec licences, empreintes et statut de validation. Aucune comparaison visuelle : c'est B05. |
| **Lit** | `data/processed/cppap/<version>/` (`make donnees`), `src/eidolon/reference/institutions.csv` et `medias_etrangers.csv`, Wikidata, Wikimedia Commons, LogoTrust (instantané `data/raw/logotrust/`), DNS BIMI, sites officiels (vagues, cadre F02) |
| **Écrit** | `data/processed/logos/` : base `logo_ref.sqlite`, `images/<sha256[:2]>/`, `exports/<run>/`, `b05_delivery/<id>/{public,restricted}` |
| **Règle** | Jamais de domaine suspect ni issu des flux : uniquement des domaines de référentiels officiels (CPPAP inscrits, A05, A06). Aucune image, base ou paquet dans Git. Paquet restreint : stockage privé seulement (F02). |

| Fichier | Rôle |
|---|---|
| `http.py` | client HTTP poli (User-Agent, délai par hôte, reprises, redirections hors domaine refusées) |
| `store.py` | schéma SQLite, migrations, stockage des fichiers adressé par SHA-256 |
| `seeds.py` | référentiels d'entrée : CPPAP (+ portée B02), A05/A06, CSV générique |
| `wikidata.py`, `commons.py` | URL officielle P856 exacte → logos P154/P8972 → licence Commons fichier par fichier |
| `logotrust.py`, `bimi.py` | jeu LogoTrust (KOR-Labs, CC BY-SA 4.0) ; enregistrements DNS BIMI |
| `sitefav.py`, `live.py` | sites officiels par vagues (robots.txt, réserves TDM, minimisation), purge F02, journal de collecte |
| `images.py` | SHA-256, dimensions, pHash/dHash v2 (fond gris) — dédoublonnage et contrôle qualité seulement |
| `rights.py` | classes de droits et conservation |
| `report.py` | contrôle qualité, groupes de logos partagés, couverture, planches contact |
| `review/` | décisions de revue tracées : `shared_groups_review.csv` (famille / générique), `generic_denylist.csv` (icônes par défaut) |

Scripts : `scripts/50_collect_logos.py` (collecte, QC, rapport), `scripts/51_build_b05_package.py` (paquets B05),
`scripts/recuperer_logos.py` (`make logos`), `scripts/run_logos.sh`. Documentation : [docs/data/logos.md](../../docs/data/logos.md).
Chargeur côté produit : `src/eidolon/reference/logos.py`.

Responsables et statuts : [TODO.md](../../TODO.md). Carte complète du dépôt : [docs/architecture-repo.md](../../docs/architecture-repo.md).
