# État du projet au 3 décembre 2026 (soir)

Vue d'ensemble technique de `main` après les fusions du 3/12 (PR #60 à #89). Elle décrit ce que le code fait vraiment, ce qui est mesuré et ce qui ne l'est pas. Responsables et statuts : [TODO.md](../TODO.md). Description fonctionnelle : [architecture.md](architecture.md). Carte du dépôt : [architecture-repo.md](architecture-repo.md).

**En une phrase.** La chaîne de l'étage 1 tourne de bout en bout sur des données réelles (Afnic, certstream) et alimente une interface d'analyste. Trois indices rapides sont en service. Les deux indices coûteux existent : le contenu (B04) tourne, le visuel (B05) n'est pas encore branché. **Aucun chiffre de rappel ni de précision du produit n'existe encore** (C03, C05).

## 1. La chaîne (T02, `src/eidolon/pipeline.py`)

```
Afnic quotidien ─┐
certstream (CT) ─┴─► sources/ (A07) ─► Candidate ─► indices rapides, tout le flux ─► retenir() : OU ─┬─► indices coûteux ─► score/ ─► Alert ─► data/out/ ─► app/ (API + React)
                     domaine enregistrable          B01 nom · B02 commune+presse · B03 infra          │   B04 contenu                          │                        └─► export/stix.py (E07)
                     (PSL), jokers, doublons                                                         │   B05 visuel (non branché)             └─► S8 (option)
                                                                                                     └─► P : budget par heure (option)
```

- **Contrat (T01, `contract.py`, contrat-0.5.0)** : `Candidate` → `Evidence` (une par indice et par nom d'hôte) → `Alert` (une par candidat), plus `Revue` (4 décisions dont « à approfondir »). Toute Evidence a un statut : `calculé`, `absent` (a tourné, rien trouvé), `non_calculé` (filtré, hors budget, ressource absente) ou `erreur`. Ces statuts ne sont jamais confondus avec un zéro.
- **Calcul échelonné.** B01, B02 et B03 tournent sur tous les candidats. Un candidat signalé par au moins l'un d'eux (OU) passe aux indices coûteux ; les autres reçoivent « non calculé (filtré) ».
- **Pannes isolées.** Un indice qui plante donne « erreur », puis il est relancé domaine par domaine ; la chaîne continue.
- **Sorties** : `data/out/{candidates,evidence,alerts}/<jour>.jsonl.gz`, `data/out/revues.jsonl`, `data/out/journal.jsonl` (D03, sans nom de domaine). `EIDOLON_SORTIES`, `EIDOLON_DONNEES` et `EIDOLON_REVUES` déplacent ces dossiers (la démo s'en sert).
- **Garde vérité terrain (T03)** : un test statique vérifie qu'aucun module de `src/` ni de `app/` n'importe `evaluation/`.

## 2. Les briques

| ID | Module | Version | Ce qu'il calcule | Valeur de l'Evidence | État |
|---|---|---|---|---|---|
| A07 | `sources/` | — | Afnic et certstream → `Candidate` normalisés | — | En service. 1 journée Afnic en 0,3 s ; 1 h de certstream ≈ 2,05 M noms → 623 000 candidats |
| B01 | `indices/nom.py` | b01-0.3.0 | Nom entier comparé aux références (CPPAP, A05, A06) : même nom sur une autre extension, distance d'édition | 0 à 1 ; forte ≥ 0,85, moyenne ≥ 0,60 | En service. Mode strict (`EIDOLON_RESSOURCES_STRICTES`) : une ressource manquante arrête le passage |
| B02 | `indices/commune_presse.py` | b02-0.2.0 | Le nom combine une commune (COG) et un mot de presse (lexique A04 v1, stoplist) ; branche n-grammes | 0 à 1 | En service. **Ne déclenche jamais seul** : sans poids dans V0 |
| B03 | `indices/infra.py` | 0.2.0 | Certificat partagé avec un autre candidat, même nom sur plusieurs extensions, rafale (< 1 h) | 0,3 ou 0,6 seulement | En service. Indice d'appoint. Seuils réglés sur RRN 2022 |
| B04 | `indices/contenu.py` | 0.1.0 | Titres du site suspect (`/feed`, `/rss`, `/`) comparés au corpus RSS des 7 derniers jours (A08, 80 flux) : copier-coller (rapidfuzz ≥ 0,90) ou reformulation (`multilingual-e5-base`, cosinus ≥ 0,92) | part des titres repris | En service sur les retenus, lecture réelle des sites. Indice d'appoint. Seuils réglés sur les médias légitimes (20 % de leurs titres sont repris d'un autre média au seuil 0,92) |
| B05 | `indices/visuel.py` | b05-0.11.0 | Capture Playwright de l'en-tête, zones de logo (DOM), modèle siamois de Phishpedia contre 190 logos A09 ; juge LLM entre 0,87 et 0,95 | similarité siamoise | **Non branché** : `contexte["visuel"]` n'est pas chargé par `contexte_par_defaut()`, tout sort « non calculé » |
| B06 | `score/` | score-v0.9.0 (défaut), score-c1.0.0 | Evidence → `indice_usurpation` (0 à 100), contributions, alerte | — | V0 par défaut ; corroboration avec `EIDOLON_SCORE=corroboration` (§ 3) |
| P | `priorisation.py` | p-0.1.0 | Budget par heure pour B04 (1 000) et B05 (100), voies par indice rapide, part d'exploration | — | Désactivé par défaut (`EIDOLON_PRIORISATION=1`). Budgets non mesurés |
| S8 | `score/second_axe.py` | s8-0.1.0 | Note « média potentiellement inventé » à partir de B02, B03, B04 (D02 prévu), jamais B01 ni B05 | — | Désactivé par défaut (`EIDOLON_S8=1`). Ajoute une phrase à l'explication, hors contrat |
| D02 | `coordination/` | — | Co-partage de titres entre domaines signalés : similarité B04 (+ NLI optionnel), modèle nul par permutations, Louvain | — | Sur fixtures seulement, ni dans la chaîne ni dans l'interface |
| D03 | `conformite/` | — | Journal des passages, pseudonymisation HMAC (`EIDOLON_CLE_PSEUDO`) | — | En service (journal) ; purge D05 non faite |
| E02-E05 | `app/api/`, `app/web/` | — | FastAPI + React : file filtrable, fiche domaine, revue, vue infrastructure | — | En service (`make app`, `make demo`) |
| E07 | `export/stix.py` | — | STIX 2.1 : `domain-name`, `indicator` (`x_opencti_score`), `infrastructure` (groupes B03), `attack-pattern` DISARM (E08) | — | Valide pour `stix2-validator`. Import OpenCTI jamais essayé. Exporte toutes les alertes notées, pas seulement les levées |

## 3. Le score

**V0 (`regles_v0.toml`)** : moyenne pondérée renormalisée sur les indices qui comptent.
- `indice = 100 × Σ poids·valeur / Σ poids` ; poids nom, visuel, contenu, infra à 0,25 ; alerte si ≥ 90.
- `non_calculé` et `erreur` sortent du total. `absent` compte 0, sauf pour les indices d'appoint (`infra`, `contenu`), qui sortent alors du total et ne déclenchent jamais seuls.
- **Défaut connu** : une preuve d'appoint fait baisser l'indice (nom 0,90 + infra 0,6 → 75, pas d'alerte). Sur 3 heures de certstream, V0 supprime ainsi 29 alertes « nom ».
- **Piège pour B05** : `visuel` n'est pas d'appoint. Une fois branché, un « absent » ferait tomber un nom à 0,90 seul de 90 à 45.

**Corroboration (`regles_corroboration.toml`, score-c1.0.0)** :
- `M = max(nom, visuel)`, `C = 1 − (1 − 0,5·B03)(1 − 0,8·B04)(1 − 0,8·min(nom, visuel))`, `indice = 100 × (0,7·M + 0,3·C)` (maximum 99,16) ;
- alerte si indice ≥ 75 (dossier corroboré), ou si nom ≥ 0,90 ou visuel ≥ 0,90 (preuve unique forte) ;
- nom et visuel ne se corroborent que s'ils visent la même identité (`Evidence.cible`) ;
- contributions : valeurs de Shapley exactes ;
- piste « média inventé » (B02 ≥ 0,75 sans indice principal), jamais une alerte.

La bascule de V0 vers la corroboration n'est pas décidée (Dan, Paco). Elle demande aussi de trier la file par `alerte`, puis par indice, côté interface. Détail : [score.md](score.md).

## 4. Données

| Source | Où | Volume |
|---|---|---|
| Afnic quotidien et mensuel | `s3://paquitop/eidolon/afnic/` (public) | ~4 000 candidats par jour ; dernier fichier quotidien : 1/12 |
| certstream | `s3://paquitop/eidolon/certstream/` (public) | 36 h, du 1/12 17 h au 3/12 5 h 59 UTC, 2,2 Go ; collecte arrêtée |
| crt.sh des domaines RRN | `s3://paquitop/eidolon/crtsh/`, `rrn_certificats.csv` | — |
| Référentiels | `s3://paquitop/eidolon/reference/` (CPPAP 2 222 domaines, COG, lexique, logos A09, wordlists) | Manifeste SHA-256 |
| Corpus RSS (A08) | `s3://paquitop/eidolon-prive/rss/` (privé) | 80 flux, 7 jours glissants |
| Évaluation | `evaluation/` (code), `data/evaluation/` (local), `s3://…/eidolon/evaluation/` | RRN 637 domaines classés (C01), CopyCop, Wayback. **Le jeu `evaluation/dataset/` contient du texte de presse sur le préfixe public** ([conformite-cnil.md](conformite-cnil.md), § 10) |

`make donnees` télécharge le public ; `make maj` met à jour le dépôt, les dépendances et les données.

## 5. Ce qui est mesuré

| Mesure | Résultat | Nature |
|---|---|---|
| C02 : domaines RRN avec certificat TLS | 98,9 % ; 0,3 % en `.fr` ; délai médian 0 jour | mesuré : plafond de couverture de l'étage 1 |
| C04 : Afnic, 61 jours | 3 993 candidats, 84 retenus, 0,62 alerte levée par jour (37 jours sans alerte) | mesuré, V0, réseau bloqué (B04 non calculé, B05 absent) |
| C04 : certstream, 2/12 | par heure : 623 000 candidats, 47 000 retenus (dont 80 à 92 % par B03 seul), 38,8 alertes levées ; 885 s de calcul, 3,3 Go de mémoire au pic. 441 domaines alertés sur la journée | mesuré sur 14 h ; 23 h dans la [PR #88](https://github.com/paquitopg/eidolon/pull/88) (ouverte) |
| B01 seul | RRN : 48 domaines retenus sur 648 ; CopyCop : 12 sur 102 | exploratoire, hors protocole C03 |
| B02 seul | CopyCop : 72 sur 102 ; précision « nom de média » 0,28 à 0,46 | étiquettes produites par IA |
| B03 seul | RRN 2023-2025 : 1 domaine sur 285 (la campagne n'enregistre plus en rafale) | mesuré sur le jeu de test |
| B05 | 5 médias reconnus sur 8 sites légitimes, 0 fausse détection sur 8 témoins ; juge LLM : 32 bonnes décisions sur 32 paires de vrais logos (garder ou écarter) | essais manuels, pas de faux sites |
| D02 | F1 0,82 (0,98 avec NLI) sur 100 paires fictives | synthétique, non représentatif |

**Pas mesuré** :
- le rappel du produit sur RRN 2023-2025 (C03) et la précision des alertes (C05) ;
- B04 et B05 sur le flux réel ;
- la capacité réelle de B04 et B05 par heure, qui conditionne les budgets de P ;
- l'import OpenCTI.

## 6. Risques techniques ouverts

1. **Brancher B05 sous V0** fait disparaître les alertes « nom » (§ 3). Il faut d'abord passer `visuel` en appoint ou basculer vers la corroboration. L'envoi d'images au juge LLM attend aussi la validation F02.
2. **Volume** : 47 000 retenus par heure sur certstream, contre 3 à 10 s par site pour B05 et une lecture de site par candidat pour B04. Sans P, les indices coûteux ne passent pas à l'échelle du flux.
3. **Jeu d'évaluation (PR #67)** : 3 défauts confirmés en revue, non corrigés. Un domaine de test peut se retrouver dans l'entraînement de `pages.jsonl`, les échecs Wayback ne sont jamais retentés, et l'extraction perd du texte. Ne pas tirer de chiffre de ce jeu avant correction.
4. **Dénominateurs** : RRN compte 637 domaines (C01) ou 648 (B01, rejeu) ; CopyCop 84 (protocole) ou 102 (B01, B02). À aligner avant le pitch.
5. **Conformité** : texte de presse sur le S3 public, lecture de sites réels (B04, B05), sous-traitant LLM. Aucune validation F02 n'est tracée ([conformite-cnil.md](conformite-cnil.md), § 10).

## 7. Exploitation

| Commande | Effet |
|---|---|
| `make installer`, `make maj` | `.venv`, dépendances ; mise à jour complète |
| `make donnees [CERTSTREAM=2026-12-02/12]` | données publiques du S3 dans `data/` |
| `make pipeline` | chaîne T02 sur une journée Afnic → `data/out/` |
| `make app` | API et interface sur `data/out/` ou sur les fixtures |
| `make demo-preparer`, `make demo`, `make demo-jury` | démo hors ligne figée ; ouverture au jury sur le port 5000, protégée par mot de passe ([demo.md](demo.md)) |
| `make onyxia`, `make verifier` | installation complète sur un service Onyxia neuf, puis vérification (T05, [deploiement-onyxia.md](deploiement-onyxia.md)) |
| `make logos`, `make refs` | référentiel visuel A09 ; référentiels hors ligne |
| `make test` | pytest sur `tests/`, unittest sur `scripts/test_*.py` |

Variables : `EIDOLON_SCORE` (`v0` ou `corroboration`), `EIDOLON_PRIORISATION=1`, `EIDOLON_S8=1`, `EIDOLON_RESSOURCES_STRICTES`, `EIDOLON_SORTIES`, `EIDOLON_DONNEES`, `EIDOLON_REVUES`, `EIDOLON_CLE_PSEUDO`, `EIDOLON_DEMO_MOT_DE_PASSE`, `LLM_SANDBOX_URL`, `LLM_SANDBOX_KEY`. Les secrets vont dans `.env`, jamais dans Git.

## 8. Décisions en attente

- Score par défaut : V0 ou corroboration (Dan, Paco), et l'ordre de tri de la file qui en découle (Kays).
- Branchement de B05 : poids ou statut d'appoint, budget P, validation F02 du juge LLM.
- Retrait de `evaluation/dataset/` du préfixe public (reporté le 3/12).
- C05 : protocole de Chiara (20 + 20 alertes) ou script `annotation_c05.py` (200 domaines).
- Licence (EUPL ?) et visibilité du dépôt ; Docker (reporté). T05 est fait (`make onyxia`, PR #89) ; reste l'adresse web publique, avec l'accord F02.
