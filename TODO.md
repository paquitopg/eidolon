# eidolon — TODO collectif, par équipe

> Version du 2 décembre 2026 au soir : tâches du TODO précédent, responsables du Sheet (onglet Tâches, lu le 2/12 à 17 h 25), rangement par équipe proposé dans le document « eidolon : to-do par équipe et architecture codable ».
> Chaque membre met à jour le statut et cite son livrable (fichier, PR, résultat). Ne pas reprendre une tâche déjà prise sans en parler.

**Objectif du MVP.** Une plateforme de veille pour analystes : repérer les nouveaux domaines qui imitent un média ou une institution, les classer dans une file d'alertes expliquées indice par indice, permettre une revue humaine. Graphe d'infrastructure, propagation et export STIX viennent ensuite. Aucun verdict automatique sur un média ou une personne.

**Priorité :** P0 = indispensable au MVP · P1 = forte valeur ajoutée · P2 = bonus.
**Statut :** TODO · EN COURS · À CONFIRMER · BLOQUÉ · FAIT (= livrable identifié, pas méthode validée).
**Responsable :** un nom suivi de * est une proposition pour une tâche sans responsable dans le Sheet, **à valider**.
**Jalons :** J1 = 2/12, J2 = 3/12, J3 = 4/12.

## Les équipes et leurs dossiers

Chaque équipe possède ses dossiers : elle y écrit librement ; les autres les lisent et les importent, sans les modifier. Le seul fichier partagé est `src/eidolon/contract.py` : il ne change que par une PR relue par **un membre de chaque équipe**. Carte complète : [docs/architecture-repo.md](docs/architecture-repo.md).

| Équipe | Membres | Ce qu'elle produit | Dossiers du code |
|---|---|---|---|
| **Tech / plateforme** | Kays, Omar, Paco, Rose | La chaîne de bout en bout : collecte, normalisation, contrat commun, indices de nom, commune + presse et infrastructure, application | `scripts/`, `src/eidolon/sources/`, `contract.py`, `pipeline.py`, `reference/charger.py`, `indices/nom.py`, `indices/commune_presse.py`, `indices/infra.py`, `export/stix.py`, `coordination/` (collecte), `conformite/`, `app/`, `tests/` |
| **Data science** | Dan, Zoé | Le score, l'indice de contenu (D3lta), l'étage 2, les chiffres d'évaluation | `src/eidolon/score/`, `indices/contenu.py`, `indices/visuel.py`, `coordination/` (graphe), `evaluation/` |
| **Analyse et référentiels** | Arthur, Chiara | Les listes de référence, l'annotation, la conformité, le parcours analyste, le pitch | `src/eidolon/reference/*.csv`, `export/disarm.csv`, `docs/`, `data/interim/lexicon/` |

Les profils d'Arthur, Chiara, Zoé et Dan sont déduits de leurs tâches : **à confirmer**.

## Tech / plateforme (Kays, Omar, Paco, Rose)

| ID | Prio | Tâche → livrable | Responsable | Où | Jalon | Statut | Attend |
|---|---|---|---|---|---|---|---|
| T01 | P0 | Contrat `Candidate → Evidence → Alert` + `Revue`, et 20 candidats d'exemple | Paco | `contract.py`, `indices/base.py`, `tests/fixtures/contract/` | J1, en premier | FAIT : [contrat.md](docs/data/contrat.md), contrat 0.4.0 ([PR #17](https://github.com/paquitopg/eidolon/pull/17)) puis 0.5.0 (statut « à approfondir », `elements_manquants`, additif) ([PR #25](https://github.com/paquitopg/eidolon/pull/25)), les deux relus et fusionnés par Paco. | — |
| A01 | P0 | Collecte Afnic (quotidien depuis le 01/10 + mensuel), crt.sh des domaines RRN, certstream 36 h → `s3://paquitop/eidolon/` | Paco | `scripts/` | fin le 3/12 à 7 h | EN COURS : Afnic et crt.sh FAIT (PR #4) ; certstream jusqu'au 3/12 06:00 UTC | — |
| A02 | P0 | Référentiels CPPAP (2 222 domaines de médias) et COG 2026, pipeline et tests | Rose | `scripts/`, `scripts/cppap_lib/` | — | FAIT : PR #5, #6 | — |
| A03 | P0 | Datasets de référence sur S3 `reference/` (manifeste SHA-256), lisibles en anonyme : rien de non publiable | Rose | `scripts/20_prepare_s3_export.py` | — | FAIT | A02 |
| E02 | P0 | Choisir Streamlit ou FastAPI, squelette de l'application qui démarre en une commande | Kays, Omar | `app/` | J1 | EN COURS : FastAPI + React validé par Kays et Omar (2/12) ; squelette sur `feat/e02-squelette-app` (`make app`, lit les fixtures du contrat ou `data/out/`). À prévoir : E06 en React (Zoé), Docker en deux étapes (T05). | — |
| C02 | P0 | Part des domaines RRN avec certificat TLS et en `.fr` : plafond de couverture de l'étage 1 | Paco | `evaluation/c02_couverture.py` | J1 | FAIT : [c02_couverture.md](evaluation/c02_couverture.md) — 98,9 % avec certificat, 0,3 % en .fr, délai médian 0 jour | A01 |
| A07 | P0 | Afnic et certstream → `Candidate` normalisés : domaine enregistrable (`cppap_lib.psl`), jokers, doublons, sous-domaines des domaines officiels écartés, provenance et date | Omar | `sources/` | J1-J2 | FAIT : [PR #24](https://github.com/paquitopg/eidolon/pull/24) (1 journée Afnic en 0,3 s, 1 h de certstream en 46 s) ; branché dans T02 | T01 |
| B01 | P0 | **Indice 1, ressemblance du nom** : noms entiers, changement d'extension, distance d'édition (pas de sous-chaîne : voir [certificats.md](docs/certificats.md)) ; homoglyphes et variantes dnstwist en P1. Temps de calcul mesuré | Rose | `indices/nom.py` | J2 | EN COURS : baseline M7/M8 | T01, A05, A06 |
| B02 | P0 | **Indice commune + presse** : adaptateur de `cppap_lib` (fait avec T01), à relancer avec le lexique v1 ; explique une alerte, ne la déclenche jamais seul | Rose | `indices/commune_presse.py` | J2 | EN COURS : adaptateur FAIT, lexique v1 à brancher | A04, T01 |
| B03 | P0 | **Indice 4, infrastructure** : certificat partagé et même nom sur plusieurs extensions (rafale si moins d'une heure d'écart), preuves horodatées ; bureau d'enregistrement Afnic, RDAP et DNS en P1 | Paco | `indices/infra.py` | J2 | FAIT (v0.2.0) : seuils réglés sur RRN 2022 ([b03_reglage.md](evaluation/b03_reglage.md)) ; rappel seul sur RRN 2023-2025 : 1/285, la campagne n'enregistre plus en rafales ; à brancher sur B01 | A01, A07 |
| C04 | P0 | **Chiffre 2** : alertes par jour sur données réelles (Afnic, une journée certstream), par indice et recouvrements | Rose | `evaluation/c04_volume.py` | J2-J3 | EN COURS : Afnic fait pour M1–M8 | B01-B03, B06 |
| T02 | P0 | Chaîne de bout en bout sur une journée Afnic : une commande remplit `data/out/`, l'interface affiche les alertes | Omar*, Paco* | `pipeline.py` | J2 | EN COURS : `make pipeline` sur `feat/t02-chaine` (A07 → nom, commune + presse, infra → score → `data/out/`, calcul échelonné du 2/12, pannes isolées, 10 tests) ; 1 journée Afnic en 7 s, lue par l'interface E03/E04. Reste : certstream (relance par jour, volume) et filtre budgété | T01, A07, B01, B06, E03 |
| E03 | P0 | File d'alertes filtrable (par indice, source, statut de revue), d'abord sur les fixtures | Kays* | `app/` | J2 | FAIT : filtres (indice, source, statut, période, recherche), tri, pagination, cas vides ; sur `feat/e02-squelette-app`. Reste : tester sur les vraies sorties `data/out/` quand T02 tournera. | E02, T01 |
| E04 | P0 | Fiche domaine : indices, phrase d'explication, sources, dates, boutons de revue (`data/out/revues.jsonl`) | Kays* | `app/` | J2 | EN COURS : écran et serveur par Kays (Omar passe sur A07 puis T02, accord du 2/12) ; indices, observations, revue (4 statuts dont « à approfondir », contrat 0.5), navigation précédente/suivante, sur `feat/e02-squelette-app`. Reste : validation de la maquette E01 avec Omar, bloc « éléments manquants » plus visible. | E01, T01 |
| T03 | P0 | Tests d'intégration : provenance, erreurs, aucune vérité terrain utilisée comme indice | Kays* | `tests/` | J3 | TODO | T02 |
| T04 | P0 | Démo hors ligne reproductible (rejeu certstream + Afnic) et plan de secours (captures, vidéo) ; gel des fonctionnalités | Paco* | `scripts/`, `app/`, `Makefile` | J3 | TODO | T02, T03 |
| D01 | P1 | Identifiants Telegram (dans `.env`, jamais dans Git) ; collecte test sur les 27 chaînes Portal Kombat, tracée | Omar | `coordination/` | J2 | TODO | F02 |
| D03 | P1 | Journal des collectes et identifiants pseudonymisés (hachage salé), exigés par la délibération CNIL 2025-108 | Omar* | `conformite/` | J2 | TODO | D01, F02 |
| E05 | P1 | Vue infrastructure (domaine ↔ autorité, bureau d'enregistrement, rafale) ; distinguer observé, documenté et inféré | Paco* | `app/` | J3 | TODO | B03, E03 |
| E07 | P1 | Export STIX 2.1 validé (`domain-name`, `indicator`, `infrastructure`, `attack-pattern` DISARM) ; import OpenCTI si possible | Kays* | `export/stix.py` | J3 | TODO | B06, E08 |
| T05 | P1 | Déploiement sur Onyxia / SSPCloud : argument de souveraineté devant la DINUM | Omar* | racine | J3 | TODO | E02, T02 |

## Data science (Dan, Zoé)

| ID | Prio | Tâche → livrable | Responsable | Où | Jalon | Statut | Attend |
|---|---|---|---|---|---|---|---|
| B06 | P0 | **Score V0** : règles pondérées lisibles, `indice_usurpation` de 0 à 100 et contribution de chaque indice ; un indice absent, non calculé ou en erreur n'est jamais compté comme zéro | Dan, Zoé | `score/regles_v0.py` | J2 | EN COURS : [PR #19](https://github.com/paquitopg/eidolon/pull/19) ouverte, aligné sur le contrat T01 (`scorer(evidences, candidats) -> list[Alert]`, absent = 0, non calculé et erreur hors du total), testé sur les fixtures. Poids nom, visuel, contenu, infra à 25 % : visuel et contenu, hors MVP, sortent du total tant qu'ils ne sont pas calculés. | T01 (les fixtures suffisent pour commencer) |
| C03 | P0 | **Chiffre 1** : rappel sur RRN par catégorie (indice 1 puis score), sans ajuster les seuils sur RRN | Dan* | `evaluation/c03_rappel.py` | J3 | TODO | C01, B01, B06 |
| A08 | P1 | Corpus RSS des médias de référence pour D3lta : liste des flux puis archivage | Zoé | `reference/flux_rss.csv`, `scripts/` | J2 | TODO | A02, F02 |
| B04 | P1 | **Indice 3, contenu reformulé** : encapsuler D3lta, comparer les pages d'un candidat au corpus RSS | Dan | `indices/contenu.py` | J2-J3 | TODO | A08, T01 |
| D02 | P1 | Graphe de co-partage hors ligne : fenêtre estimée sur les données, comparaison à un modèle nul (horodatages permutés). Démo synthétique autorisée si étiquetée comme telle | Zoé, Dan | `coordination/` | J2-J3 | À CONFIRMER | D01 |
| E06 | P1 | Vue propagation (graphe des comptes pseudonymisés, chronologie) | Zoé* | `app/` | J3 | TODO | D02, E03 |
| B07 | P1 | Score V1 : régression logistique calibrée (RRN positifs ; échantillon du flux présenté comme non étiqueté) | Dan | `score/` | J3 | TODO | B06, C01, C05 |
| C06 | P1 | Indices seuls ou fusionnés, à budget d'alertes égal, avec incertitude | Dan* | `evaluation/` | J3 | TODO | C03-C05 |
| B05 | P1 | **Indice 2, ressemblance visuelle** (plus optionnel) : capture en bac à sable, logo de référence cherché dans l'en-tête, approche Phishpedia (valeur = similarité maximale du modèle siamois ; pHash et texte/OCR Mistral en confirmation) | Zoé, Dan | `indices/visuel.py` | J3 | EN COURS : méthode écrite, essayée sur 9 sites réels avec la banque de Phishpedia (6/6 logos actuels reconnus, 0 faux positif) ([doc](docs/indice-visuel.md)). Manquent la banque de logos, la clé Mistral, le calibrage, le branchement T02 et la licence des poids Phishpedia | T01, F02, logos A05/A06 |

## Analyse et référentiels (Arthur, Chiara)

| ID | Prio | Tâche → livrable | Responsable | Où | Jalon | Statut | Attend |
|---|---|---|---|---|---|---|---|
| A05 | P0 | Liste de référence **institutions, partis et candidats** : nom, domaine, type, source, date de vérification ; tous les partis couverts, pour rester neutre | Chiara (prise en charge confirmée) | `reference/institutions.csv` | J1 | FAIT : V1 livrée, 87 domaines dans `main` ([PR #18](https://github.com/paquitopg/eidolon/pull/18), [CSV Drive](https://drive.google.com/file/d/132Z8CGWph3xl1OSxaEve698McTG222k4/view)). Candidats reportés ; intégration B01/PSL à suivre. | — |
| A06 | P0 | **Médias nationaux et étrangers absents de la CPPAP** et imités par RRN (Spiegel, Bild, Washington Post…), chaque ligne sourcée | Arthur | `reference/medias_etrangers.csv` | J1 | FAIT : collecte réalisée par Arthur ([CSV Drive](https://drive.google.com/file/d/1HczE7PMR-4l87kXdEZ8V5WKEmABGdbGi/view)). Adaptation au schéma Git et intégration technique à suivre. | — |
| A04 | P0 | Annoter les 400 mots du lexique de presse, chacun de son côté (~1 h, [guide](docs/data/lexicon-annotation-guide.md)) ; accord calculé par `13_lexicon_agreement.py` | Arthur, Chiara | `data/interim/lexicon/` | J1 | FAIT : 400 éléments annotés ; [lexique V1 (85 entrées)](https://drive.google.com/file/d/1kLsnb6Ami1O_I8fwhKyb8wOEoxkWcnXE/view), [stoplist (20 entrées)](https://drive.google.com/file/d/1i_aoifm10HhU-z3UsjA0Q6zjBli-MeMY/view). Annotation de Chiara assistée par IA, retenue avec Arthur ; kappa non calculé. Intégration par Rose à confirmer (B02). | A02 |
| C01 | P0 | Classer les 637 domaines RRN : vraie marque sur extension exotique, slogan déformé, média inventé, institution, indéterminé → CSV + règle de classement | Arthur | `evaluation/rrn_categories.csv` | J1 | FAIT : 637 domaines classés par Arthur ; [CSV Drive](https://drive.google.com/file/d/1idflYqeTHCboR46bawvJDv5BKtQgIGQ-/view). Qualité des annotations et intégration dans Git à confirmer. | — |
| F02 | P0 | Licences des sources, minimisation, conservation ; ce qui est autorisé (RSS, Telegram, captures) ; diapositive CNIL. **Bloque A08, B04, B05, D01, D02, D03, D04** | Chiara | `docs/conformite-cnil.md` | J1 | FAIT : cadrage V1 et [livrables Drive](https://drive.google.com/drive/folders/1up-RtsbZpk6u2NOMWJh1r3fogau3wNCv) : documentation, fiche développeurs, synthèse jury. Audit statique, cartographie et consignes complétés ; droits et accès S3, conservation et purge à valider/tester. Collectes réelles conditionnées aux validations. | — |
| E01 | P0 | Parcours analyste et maquette : file d'alertes, fiche domaine, revue ; mots des alertes (« indice », jamais « faux média ») ; validée par Kays et Omar | Arthur, Chiara | `docs/produit/` | J1 | EN COURS : conception livrée, [specs V0.6](https://docs.google.com/document/d/1pI5z-bqmMknBOrmkt9ot3l5rEpGnsF3RK37FSX19m1g/edit), [E03](https://www.figma.com/design/PIPnNOAGjiV7upXP5oz7i6?node-id=4-29), [E04](https://www.figma.com/design/PIPnNOAGjiV7upXP5oz7i6?node-id=22-72), thème clair et ordre validés ; validation Kays/Omar et accès specs à confirmer. | — |
| F01 | P0 | Questions aux organisateurs et mentors : critères, durée du pitch, GPU et réseau, échange avec VIGINUM, liste CopyCop | Arthur, Chiara | `docs/questions-ouvertes.md` | J1 | FAIT : préparation V3 livrée ([Drive](https://docs.google.com/document/d/19gEeO47bh-R_DH5F-jHAFKfgj43kfmYF3GnqON1Em5M/edit)) ; réponses mentors et divergences des consignes à confirmer. | — |
| C05 | P0 | Revue manuelle d'un échantillon d'alertes et d'un échantillon non retenu, selon un guide commun ; garder « indéterminé » ; aucun label négatif automatique | Arthur*, Chiara* | `evaluation/revue.csv` | J3 | TODO | C04 |
| F03, F04 | P0 | Exemples exacts et sourcés (RRN, Matriochka, CopyCop, `diplomatie.gouv.fm`) ; diapositives de positionnement (« eidolon détecte, Vigiscore évalue l'impact », souveraineté, DSA art. 40) | Arthur, Chiara | `docs/pitch/` | J2 | F03 : FAIT côté documentation ([cas sourcés](docs/pitch/exemples-sources.md)) ; F04 : TODO. | — |
| F05 | P0 | Scénario de démo de 5 minutes, testé avec erreurs et données manquantes | Arthur*, Kays* | `docs/produit/` | J3 | TODO | E01, T02 |
| F06 | P0 | Présentation finale avec chiffres vérifiés et limites ; répétition chronométrée | Arthur*, Chiara* | hors dépôt | J3 | TODO | C03, C04, F03, F04 |
| E08 | P1 | Table indices → techniques DISARM-FR, intitulés unifiés entre bundles (T0099…) | Arthur, Chiara, Zoé | `export/disarm.csv` | J2 | TODO | — |
| F07 | P1 | README à jour : statut « cadrage » obsolète, section Équipe | Arthur, Chiara | `README.md` | J3 | TODO | — |

**Bonus sans responsable :** B08 (assistant d'analyse : fiche DISARM rédigée par un modèle ouvert) et D04 (extension à Bluesky).

## Ordre de travail

**Ce soir (J1), dans cet ordre :**
1. Fusionner la PR de consolidation (squelette d'Omar + contrat T01) : tout le monde travaille ensuite dans la même arborescence.
2. Relire le contrat T01 : un membre de chaque équipe.
3. Kays et Omar tranchent Streamlit ou FastAPI (E02).
4. En parallèle, sans attendre personne : Arthur et Chiara lancent A05, A06, C01 et F02 ; Dan et Zoé écrivent le score V0 sur les fixtures.

**Chemin critique :** T01 et A05/A06 → B01 (nom) → B06 (score) → T02 (chaîne complète) → E03/E04 (application) → F05 (démo).

**Jalons :**
- **J1, 2/12 :** T01 et fixtures ; A04, A05, A06, C01, F02 lancés ; E02 tranché.
- **J2, 3/12 :** fin de l'enregistrement certstream (06:00 UTC) → C04 ; indices B01-B03, score V0, chaîne T02, file d'alertes et fiche domaine.
- **J3, 4/12 :** gel des fonctionnalités, chiffres C03/C04, démo de secours, répétition. À caler sur les horaires officiels.

## À trancher en équipe

- [x] Score : calcul échelonné (indices peu coûteux sur tout le flux, coûteux si au moins un peu coûteux signale le candidat), score en parallèle sur tout ce qui est calculé. Décidé le 2/12 : [architecture.md](docs/architecture.md#indices).
- [x] RRN : réglage des seuils sur 2022, mesure du rappel sur 2023-2025 seulement ([evaluation/README.md](evaluation/README.md)).

- [ ] Confirmer les profils d'Arthur, Chiara, Zoé et Dan (data analyst, data consultant, data scientist).
- [ ] Valider les répartitions marquées * (tâches sans responsable dans le Sheet).
- [ ] Relire le contrat T01 (un membre de chaque équipe).
- [ ] Candidats aux municipales : dans `reference/institutions.csv` dans Git, ou ailleurs ? C'est une donnée personnelle, et le dépôt pourrait redevenir public.
- [x] F02 : Chiara confirmée ; cadrage livré. Valider collectes réelles, responsable du traitement et garanties avec l'équipe.
- [ ] Docker : reporté par le squelette, alors que E02 le demandait. À acter (voir « Reporté » dans [architecture-repo.md](docs/architecture-repo.md)).
- [ ] Garder ce TODO.md et le Sheet en accord (noms, phases).
- [ ] Budget de revue d'un analyste (combien d'alertes par jour) ; licence (EUPL ?) et visibilité du dépôt.
- Rappels : ne pas traiter la CPPAP comme des négatifs vérifiés, Afnic comme une population bénigne, ni RRN comme une classe unique ; ne jamais présenter de données synthétiques comme réelles.

## Git

Une branche par tâche, avec son identifiant (`feat/b01-indice-nom`), revue avant fusion ; ni secrets ni données dans Git (datasets sur S3).
