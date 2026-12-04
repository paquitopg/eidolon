# D02 — Graphe de coordination éditoriale

Extension entre domaines signalés ; le D02 officiel porte sur les comptes partageant les URL signalées : population Bluesky branchée par D04, voir [propagation-bluesky.md](propagation-bluesky.md) (même moteur `construire_graphe`, inchangé). Le moteur de graphe est commun, mais les populations restent séparées. Aucun verdict de fraude.

## Installation
Python 3.12/3.13 : `python -m pip install -e ".[coordination,contenu]"`.
Les tests utilisent des encodeurs injectés et ne téléchargent aucun modèle. E5 et NLI peuvent télécharger leurs poids au premier usage.

## Interface
`python scripts/analyser_coordination.py corpus.json graphe.json [--nli]`
Le corpus JSON contient provenance (réel/fictif), domaines_signales (liste de domaines normalisés issus des alertes) et publications (liste de dictionnaires id_publication, domaine, texte, publie_le, provenance). Date ISO 8601 avec fuseau, ou null. Ne jamais substituer la collecte ou la date de référence. Granularité homogène, droits de collecte validés. Aucune collecte réseau dans D02.

## Collecteur RSS hors ligne
`python scripts/collecter_coordination.py alertes.jsonl.gz dossier_flux corpus.json --collecte-le 2026-12-03T12:00:00Z`
Le dossier contient des fichiers fictifs `<domaine>.xml`. Seules les alertes positives fictives sont retenues. RSS pubDate ou Atom published, UTC, titres uniquement, 50 entrées et 1 Mo maximum par flux, fenêtre de sept jours. Dates absentes, futures ou contradictoires exclues du calcul temporel. URL limitées au domaine et ses sous-domaines ; paramètres supprimés (risque de fusion des URL distinguées par leur requête). Aucun accès réseau ; activation réelle conditionnée par F02.

## Similarité
Réutilisation de RapidFuzz et encoder_e5 de B04. Seuils du pipeline .99 OU .96 ; l'API bas niveau conserve ses anciens défauts. Regroupement glouton à compatibilité complète, pas de simple transitivité. Identifiants de contenu déterministes dans un lot mais susceptibles de changer si ses membres changent. Complexité quadratique.
NLI optionnel : MoritzLaurer/mDeBERTa-v3-base-mnli-xnli, veto si contradiction >= .80 dans un sens. Ce n'est pas une vérification de vérité ; peut écarter des reprises manipulées. Évalué sur fixtures synthétiques, désactivé par défaut. Les textes longs peuvent être tronqués par les modèles.

## Évaluation
`python scripts/benchmark_similarite.py` puis `python scripts/benchmark_nli.py`.
100 paires fictives, 60 calibration et 40 validation, familles disjointes. Résultats communiqués par Zoé : méthode .90 OU .92, précision 62.5 %, rappel 100 %, F1 .769 ; .99 OU .96, précision 69 %, rappel 100 %, F1 .816, 9 faux positifs contre 12. Échantillon court, synthétique, non représentatif ; pas de garantie sur données réelles. Avec NLI à .80 : validation TP20 FP1 TN19 FN0, précision 95,24 %, rappel 100 %, F1 .976 ; calibration F1 .968. Ne pas sélectionner ses paramètres sur la validation.
`python -m pytest tests/test_coordination*.py -v` : 14 tests réussis localement le 3 décembre 2026.

`python scripts/diagnostic_coordination_modeles.py` : diagnostic avec les modèles réels, sur les mêmes familles fictives que le benchmark (pas une validation indépendante). Résultat local : 60 publications, 10 sans date, 22 paires rejetées par NLI, 3 liens attendus retrouvés, aucun lien inattendu, une communauté de trois sites. Sorties dans `benchmark_d02_local/`, ignoré par Git.

## Graphe
Une première publication par entité/contenu ; dates manquantes exclues. Fenêtre 3600 s, tau 600 s, minimum 3 contenus, 999 permutations, alpha .05, Louvain résolution 1, seed 42. Poids observé somme exp(-délai/tau). Permutations par entité et journée UTC ; famille de tests fixée par nombre de contenus communs avant filtrage temporel. Poids final = excès positif sur moyenne nulle, filtrage BH.
Sortie JSON : nodes, edges, communities, paramètres, provenance, exclusions, contenus et événements ; communautés enrichies de densité, poids total et nombre de liens internes (pas de score calibré). Domaines sans publication exploitable distingués des isolés observés. Pas de score individuel.
Limites : permutations ne préservent pas la durée de circulation des articles, blocs peu fournis, dépendance BH, résolution limitée des p-values (augmenter les permutations si beaucoup de paires), actualité commune, dates déclaratives, flux incomplets. Fenêtre non estimée automatiquement. Aucun lien ne prouve une coordination malveillante.
Collectes réelles conditionnées par F02 ; comptes pseudonymisés en amont ; pas de mélange de populations ni de provenances. Téléchargement réel sécurisé et interface React restent à intégrer. Le collecteur hors ligne ne dépend pas d'un adaptateur B04.
