# D02 — Graphe de coordination (prototype 0.1.0)

Extension éditoriale entre domaines suspects ; le D02 officiel porte sur les comptes partageant les URL signalées. Le moteur est commun, mais les deux populations doivent rester séparées.

## Entrée provisoire
Liste de dictionnaires : entity_id (domaine ou pseudonyme D03), content_id (URL normalisée ou groupe de titres rapprochés), timestamp (publication ISO 8601 avec fuseau), provenance (réel/fictif). Ne jamais substituer la date de collecte ni celle du média de référence. Les dates absentes sont comptées et exclues. Les identifiants doivent être normalisés en amont.

B04 sur main retourne encore list[str] ; son champ publie_le dans les paires concerne la référence. L'adaptateur vers les publications enrichies de Paco reste à écrire après livraison. Réutiliser encoder_e5 et RapidFuzz (seuils B04 0.92 et 0.90 à recalibrer), sans collecte supplémentaire. Ne pas regrouper par simple transitivité des similarités. Aucun accès réseau dans ce moteur.

## Exécution
Python 3.12/3.13 ; installer séparément networkx>=3.2,<4 (dépendance non ajoutée au projet à ce stade).
```python
from eidolon.coordination.graphe import construire_graphe, Config
resultat = construire_graphe(evenements, provenance="fictif", config=Config())
```

## Critères modifiables
- fenetre_secondes=3600 : maximum de délai ; à estimer sur données de calibration indépendantes.
- tau_secondes=600 : décroissance exp(-délai/tau).
- minimum_contenus=3 : minimum de contenus distincts.
- permutations=999 : nombre de simulations.
- alpha=0.05 : seuil BH.
- resolution=1 : Louvain.
- seed=42 : reproductibilité.

Une première publication par entité/contenu. Permutations par entité et journée UTC ; famille de tests fixée par nombre de contenus communs avant filtrage temporel. Poids final = excès positif sur la moyenne nulle. Sortie JSON avec paramètres, provenance, nœuds, arêtes et communautés. Isolés sans communauté.

## Limites et suites
Les permutations ne préservent pas la durée de circulation de chaque article ; actualité commune, dates déclaratives et flux incomplets peuvent biaiser les résultats. Les blocs peu fournis donnent peu de puissance. BH est exploratoire sous dépendance des tests ; vérifier robustesse et envisager BY. Le nombre de permutations limite la résolution des p-values. Aucun verdict ni score individuel. Pas de score de groupe calibré à ce stade. Ne pas mélanger plateformes/populations ou provenances. Fenêtre non estimée automatiquement. Adaptateur B04, rapprochement de titres, tests de calibration, agrégats de groupe et intégration React restent à réaliser. Collectes réelles conditionnées par F02 ; fixtures fictives uniquement pour la démo non autorisée.
