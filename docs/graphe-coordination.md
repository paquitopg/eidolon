# D02 — Graphe de coordination éditoriale

Extension entre domaines signalés ; le D02 officiel porte sur les comptes partageant les URL signalées. Le moteur de graphe est commun, mais les populations restent séparées. Aucun verdict de fraude.

## Installation
Python 3.12/3.13 : `python -m pip install -e ".[coordination,contenu]"`.
Les tests utilisent des encodeurs injectés et ne téléchargent aucun modèle. E5 et NLI peuvent télécharger leurs poids au premier usage.

## Interface
`python scripts/analyser_coordination.py corpus.json graphe.json [--nli]`
Le corpus JSON contient provenance (réel/fictif), domaines_signales (liste de domaines normalisés issus des alertes) et publications (liste de dictionnaires id_publication, domaine, texte, publie_le, provenance). Date ISO 8601 avec fuseau, ou null. Ne jamais substituer la collecte ou la date de référence. Granularité homogène, droits de collecte validés. Aucune collecte dans D02.
B04 sur main renvoie encore des titres sans dates propres au site ; l'adaptateur reste à écrire après livraison du collecteur enrichi.

## Similarité
Réutilisation de RapidFuzz et encoder_e5 de B04. Seuils du pipeline .99 OU .96 ; l'API bas niveau conserve ses anciens défauts. Regroupement glouton à compatibilité complète, pas de simple transitivité. Identifiants de contenu déterministes dans un lot mais susceptibles de changer si ses membres changent. Complexité quadratique.
NLI optionnel : MoritzLaurer/mDeBERTa-v3-base-mnli-xnli, veto si contradiction >= .80 dans un sens. Ce n'est pas une vérification de vérité ; peut écarter des reprises manipulées. Non validé, désactivé par défaut. Les textes longs peuvent être tronqués par les modèles.

## Évaluation
`python scripts/benchmark_similarite.py` puis `python scripts/benchmark_nli.py`.
100 paires fictives, 60 calibration et 40 validation, familles disjointes. Résultats communiqués par Zoé : méthode .90 OU .92, précision 62.5 %, rappel 100 %, F1 .769 ; .99 OU .96, précision 69 %, rappel 100 %, F1 .816, 9 faux positifs contre 12. Échantillon court, synthétique, non représentatif ; pas de garantie sur données réelles. NLI à évaluer, ne pas sélectionner ses paramètres sur la validation.
`python -m pytest tests/test_coordination_similarite.py tests/test_coordination_pipeline.py tests/test_coordination_robustesse.py -v`

## Graphe
Une première publication par entité/contenu ; dates manquantes exclues. Fenêtre 3600 s, tau 600 s, minimum 3 contenus, 999 permutations, alpha .05, Louvain résolution 1, seed 42. Poids observé somme exp(-délai/tau). Permutations par entité et journée UTC ; famille de tests fixée par nombre de contenus communs avant filtrage temporel. Poids final = excès positif sur moyenne nulle, filtrage BH.
Sortie JSON : nodes, edges, communities, paramètres, provenance, exclusions, contenus et événements ; communautés enrichies de densité, poids total et nombre de liens internes (pas de score calibré). Domaines sans publication exploitable distingués des isolés observés. Pas de score individuel.
Limites : permutations ne préservent pas la durée de circulation des articles, blocs peu fournis, dépendance BH, résolution limitée des p-values (augmenter les permutations si beaucoup de paires), actualité commune, dates déclaratives, flux incomplets. Fenêtre non estimée automatiquement. Aucun lien ne prouve une coordination malveillante.
Collectes réelles conditionnées par F02 ; comptes pseudonymisés en amont ; pas de mélange de populations ni de provenances. Adaptateur B04 et interface React restent à intégrer.
