# eidolon — TODO collectif

> Version consolidée du 2 décembre 2026, alignée sur `main` (`56782ac`). Complète [docs/plan.md](docs/plan.md) sans le remplacer.
> Chaque membre inscrit son nom, met à jour le statut et cite son livrable (fichier, PR, résultat). Ne pas reprendre une tâche déjà prise sans en parler.

**Objectif du MVP.** Une plateforme de veille pour analystes : repérer les nouveaux domaines qui imitent un média ou une institution, les classer dans une file d'alertes expliquées indice par indice, permettre une revue humaine. Graphe d'infrastructure, propagation et export STIX viennent ensuite. Aucun verdict automatique sur un média ou une personne.

**Priorité :** P0 = indispensable au MVP · P1 = forte valeur ajoutée · P2 = bonus.
**Statut :** TODO · EN COURS · À CONFIRMER · BLOQUÉ · FAIT (= livrable identifié, pas méthode validée).
**Profil :** T = technique · NT = non technique · M = mixte.
**Responsable :** seuls les travaux déjà livrés ou en cours sont nominatifs ; les autres sont à attribuer en équipe.

## Démarrer maintenant (sans dépendance)

- **NT :** A04 (2 personnes), A05, A06, C01, E01, E08, F01, F03, F04
- **T :** T01 (en premier : il débloque le reste), A07, C02, E02, B03, D01

## A — Données et référentiels

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| A01 | P0 | T · Data | Collecte Afnic (quotidien depuis le 01/10 + mensuel), crt.sh des domaines RRN, certstream 36 h → `s3://paquitop/eidolon/` | Paco | EN COURS : Afnic et crt.sh FAIT (PR #4) ; certstream jusqu'au 03/12 06:00 UTC | — |
| A02 | P0 | T · Python | Référentiels CPPAP (2 222 domaines de médias) et COG 2026, pipeline et tests | Rose | FAIT : PR #5, #6 | — |
| A03 | P0 | T · Data | Datasets de référence sur S3 `reference/` (24 fichiers, manifeste SHA-256). Préfixe lisible en anonyme : rien de non publiable | Rose | FAIT | A02 |
| A04 | P0 | NT · Annotation | Annoter le lexique de presse (400 items, ~1 h par personne, [guide](docs/data/lexicon-annotation-guide.md)) ; commencer par `petit`, `mag`, `info`, `express`, `post` (~40 % des signaux) → `press_lexicon_v1` + `geo_stoplist_v1` | 2 personnes à attribuer (hors auteurs du lexique) | TODO | A02 |
| A05 | P0 | NT · Recherche | Liste de référence **institutions, partis et candidats** : `gouv.fr`, ministères, sites de partis et de candidats → CSV nom, domaine, source | À attribuer | TODO | — |
| A06 | P0 | NT · Recherche | Liste de référence **médias nationaux et étrangers absents de la CPPAP** et imités par RRN (Spiegel, Bild, Washington Post…) → CSV nom, domaine, source | À attribuer | TODO | — |
| A07 | P0 | T · Python | Normaliser les entrées Afnic et certstream : domaine enregistrable (PSL, `cppap_lib/psl.py`), jokers `*.`, sous-domaines des domaines officiels écartés, doublons, provenance et date → table `Candidate` | À attribuer | TODO | A01, T01 |
| A08 | P1 | M · Data | Corpus RSS des médias de référence pour D3lta : liste des flux (NT possible) puis archivage | À attribuer | TODO | A02 |

## B — Indices de détection (étage 1)

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| B01 | P0 | T · NLP | **Indice 1, ressemblance du nom** : noms entiers, changement d'extension, distance d'édition (pas de recherche de sous-chaîne : voir [certificats.md](docs/certificats.md)). Homoglyphes et variantes dnstwist en P1. Base de départ : features M7/M8 du lab de Rose (non versionnées) | À confirmer (Sentinelle ou Rose) | EN COURS : baseline M7/M8 | A02, A05, A06, T01 |
| B02 | P0 | T · NLP | **Indice commune + presse** (`local_press_index` v0) : relancer avec le lexique v1, réévaluer sur Afnic ; drapeau explicatif, jamais seul déclencheur | Rose | EN COURS | A04 |
| B03 | P0 | T · Cyber/Data | **Indice 4, infrastructure** : rafales (même autorité de certification, même heure), bureau d'enregistrement (Afnic mensuel) ; RDAP et DNS en P1. Preuves horodatées | À confirmer avec Paco | À CONFIRMER | A01, A07 |
| B04 | P1 | T · NLP | **Indice 3, contenu reformulé** : encapsuler D3lta, comparer les pages d'un candidat au corpus RSS | À attribuer | TODO | A08, T01 |
| B05 | P2 | T · Vision | **Indice 2, ressemblance visuelle** : capture Playwright en bac à sable, comparaison au site légitime | À attribuer | TODO | T01 |
| B06 | P0 | T · Data Science | **Score V0** : règles pondérées lisibles, contribution de chaque indice, indice absent ≠ non calculé ; tests sur fixtures | À attribuer | À CONFIRMER : prototype annoncé, non visible | T01, B01–B03 |
| B07 | P1 | T · Data Science | Score V1 : régression logistique calibrée (RRN positifs ; échantillon du flux hors RRN et hors référence, présenté comme non étiqueté) | À attribuer | TODO | B06, C01 |
| B08 | P2 | T · LLM | Bonus : assistant d'analyse (fiche DISARM rédigée par un modèle ouvert) ; narratifs traduits RU → FR | À attribuer | TODO | B06 |

## C — Évaluation

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| C01 | P0 | M · Recherche | Classer les 637 domaines RRN dans les catégories du plan : marque réelle sur extension exotique, mutation de slogan, média inventé, institution, indéterminé → CSV + règles de classement | À attribuer (NT possible avec un guide) | TODO | — |
| C02 | P0 | T · Data | Part des domaines RRN avec certificat TLS et en `.fr` (`rrn_certificats.csv`) : plafond de couverture de l'étage 1 | À attribuer | TODO | A01 |
| C03 | P0 | T · Data Science | **Chiffre 1** : rappel sur RRN par catégorie (indice 1 puis score), sans ajuster les seuils sur RRN | À attribuer | TODO | C01, B01 |
| C04 | P0 | T · Data Science | **Chiffre 2** : alertes par jour sur données réelles (Afnic 61 jours, une journée certstream complète), par indice et recouvrements | Rose (Afnic fait pour M1–M8) | EN COURS | A01, A07, B01–B03 |
| C05 | P0 | M · Annotation | Revue manuelle d'un échantillon d'alertes et d'un échantillon non retenu selon un guide commun ; garder « indéterminé » ; aucun label négatif automatique | À attribuer (NT possible) | TODO | C04 |
| C06 | P1 | T · Data Science | Comparer indices seuls et fusion à budget d'alertes égal, avec incertitude | À attribuer | TODO | C03–C05 |

## D — Coordination et propagation (étage 2)

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| D01 | P1 | M · Dev | Identifiants API Telegram (dans `.env`, jamais dans Git) ; test de collecte sur les 27 chaînes Portal Kombat | À attribuer | TODO | — |
| D02 | P1 | T · Graphes | Graphe de co-partage hors ligne : fenêtre estimée sur les données, comparaison à un modèle nul (horodatages permutés). Démo synthétique autorisée si étiquetée comme telle | À confirmer (équipe propagation) | À CONFIRMER | D01 |
| D03 | P1 | M · Conformité/Dev | Journal des collectes + identifiants pseudonymisés (hachage salé) | À attribuer | TODO | D01 |
| D04 | P2 | T · Data | Bluesky Jetstream filtré sur les URL signalées ; indices copier-coller, rafales de comptes, centralité | À attribuer | TODO | D02 |

## E — Produit et interface

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| E01 | P0 | NT · Produit/UX | Parcours analyste et maquette : file d'alertes, fiche domaine, revue (confirmer / écarter / indéterminé) ; formulation des alertes (« indice », jamais verdict) | À attribuer | TODO | — |
| E02 | P0 | T · Architecture | Trancher Streamlit ou FastAPI + front ; squelette et Docker Compose | À attribuer | À CONFIRMER | — |
| E03 | P0 | T · Frontend | File d'alertes filtrable, d'abord sur fixtures | À attribuer | TODO | E02, T01 |
| E04 | P0 | T · Frontend | Fiche domaine : indices, phrase d'explication, sources, dates, couverture, statut de revue | À attribuer | TODO | E01, T01 |
| E05 | P1 | M · Frontend/Data | Vue infrastructure (domaine ↔ autorité, bureau d'enregistrement, rafale) ; distinguer observé, documenté et inféré | À attribuer | TODO | B03, E03 |
| E06 | P1 | M · Frontend/Graphes | Vue propagation (graphe des comptes pseudonymisés, chronologie) | À attribuer | TODO | D02, E03 |
| E07 | P1 | T · Python/STIX | Export STIX 2.1 validé (`domain-name`, `indicator`, `infrastructure`, `attack-pattern` DISARM, `x_opencti_score`) ; import OpenCTI si faisable | À attribuer | TODO | B06, E08 |
| E08 | P1 | NT · Documentation | Table indices → techniques DISARM-FR, en normalisant les intitulés qui varient entre bundles (T0099…) | À attribuer | TODO | — |

## F — Pitch, conformité et relations

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| F01 | P0 | NT · Relations | Questions aux organisateurs et mentors : critères d'évaluation, format du rendu, durée du pitch, GPU et réseau, échange avec VIGINUM, liste CopyCop ; budget de revue d'un analyste → mettre à jour [questions-ouvertes.md](docs/questions-ouvertes.md) | À attribuer | TODO | — |
| F02 | P0 | NT/M · Conformité | Licences des sources, minimisation, conservation ; diapositive CNIL et réponses prêtes (pseudonymisation, réidentification, journal) | À attribuer | TODO | — |
| F03 | P0 | NT · Recherche | Exemples exacts et sourcés : RRN/Doppelgänger, Matriochka, CopyCop ; exemple de démo `diplomatie.gouv.fm` | À attribuer | TODO | — |
| F04 | P0 | NT · Pitch | Diapositives de positionnement : « eidolon détecte, Vigiscore évalue l'impact », nouveauté face au typosquatting, souveraineté (Onyxia, EUPL), DSA art. 40, deepfake audio écarté | À attribuer | TODO | — |
| F05 | P0 | M · QA/Produit | Scénario de démo de 5 min ; tester le parcours, les erreurs et les données manquantes | À attribuer | TODO | E01, T02 |
| F06 | P0 | NT/M · Pitch | Deck final avec chiffres vérifiés et limites ; répétition chronométrée | À attribuer | TODO | C03, C04, F03, F04 |
| F07 | P1 | NT · Documentation | README à jour (statut « cadrage » obsolète, section Équipe) | À attribuer | TODO | — |

## T — Intégration

| ID | Prio | Profil · compétences | Tâche → livrable | Responsable | Statut | Dépend. |
|---|---|---|---|---|---|---|
| T01 | P0 | T · Architecture | Contrat minimal `Candidate → Evidence → Alert` + `Revue` (domaine, source, date, indice, valeur, explication, version, statut calculé / absent / non calculé / erreur) + fixtures communes | Paco | FAIT : [docs/data/contrat.md](docs/data/contrat.md), `src/eidolon/contract.py`, `src/eidolon/indices/commune_presse.py`, `tests/fixtures/contract/` | — |
| T02 | P0 | T · Backend | Chaîne de bout en bout sur une journée Afnic : source → indices → score → interface | À attribuer | TODO | T01, A07, B01, B06, E03 |
| T03 | P0 | M · QA | Tests d'intégration : provenance, erreurs, aucune vérité terrain (RRN, CPPAP) utilisée comme feature | À attribuer | TODO | T02 |
| T04 | P0 | M · Dev/Produit | Démo hors ligne reproductible (rejeu de la fenêtre certstream de 36 h + Afnic) et plan de secours (captures, vidéo) ; gel des fonctionnalités | À attribuer | TODO | T02, T03 |
| T05 | P1 | T · DevOps | Déploiement sur Onyxia / SSPCloud | À attribuer | TODO | E02 |

## Jalons

- **J1, 2/12 :** T01 et fixtures ; A04, A05, A06, C01 lancés ; chaîne Afnic → alertes → file d'alertes, même rudimentaire.
- **J2, 3/12 :** fin de l'enregistrement certstream (06:00 UTC) → C04 ; score V0, fiche domaine, vue infrastructure ; STIX si possible.
- **J3, 4/12 :** gel des fonctionnalités, chiffres C03/C04, démo de secours, répétition. À caler sur les horaires officiels.

## Décisions à prendre en équipe

- Responsables, budget de revue d'un analyste, périmètre de l'étage 2 (module complet ou bonus).
- Qui porte l'indice 1 (B01) et l'infrastructure (B03), pour éviter les doublons.
- Interface : Streamlit ou FastAPI (E02). Nom des sorties : « indice d'usurpation » plutôt que « score ». Licence (EUPL ?) et visibilité du dépôt.
- Ne pas traiter la CPPAP comme des négatifs vérifiés, Afnic comme une population bénigne, ni RRN comme une classe unique. Ne jamais présenter de données synthétiques comme réelles.

## Git

Une branche par contribution, revue avant fusion ; ni secrets ni données dans Git (datasets sur S3).
