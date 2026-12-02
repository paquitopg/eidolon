# D02 — Graphe de co-partage entre sites (prototype V0)

Variante exploratoire de D02 : les nœuds sont des domaines suspects, non des comptes sociaux. Aucun verdict de fraude ni attribution automatique. À valider avec l'équipe avant intégration.

## Entrée et sortie

Après sélection des domaines et collecte autorisée, un module externe rapproche les contenus identiques ou similaires (par exemple B04 adapté aux sites suspects). Il fournit une ligne par publication avec :

- `domain` : domaine registrable normalisé en amont ;
- `content_id` : identifiant commun d'un contenu rapproché ;
- `timestamp` : date de publication ISO 8601 avec fuseau explicite, non date de collecte.

Une publication Telegram ne peut être rattachée à un domaine que si ce lien est documenté. Les identifiants de contenus doivent représenter des rapprochements fiables, pas seulement un thème commun. Aucun dataset n'est fourni.

Le module retourne un graphe NetworkX non orienté : nœuds (domaine, nombre de contenus, cluster), arêtes (poids brut, poids final, nombre de contenus communs, écarts moyen et médian, preuves datées). Les isolés ont un cluster nul. Les paramètres sont enregistrés dans les métadonnées du graphe.

## Méthode

Pour chaque contenu, retenir la première publication observée par domaine. Pour chaque paire de domaines, calculer l'écart absolu en secondes. Si l'écart ne dépasse pas la fenêtre maximale, ajouter exp(-écart/tau) au poids brut. Chaque contenu contribue au plus une fois par paire. Filtrer les liens, puis détecter les communautés pondérées avec Louvain. La normalisation optionnelle divise le poids brut par la racine du produit des nombres de contenus distincts observés sur les deux sites.

## Critères modifiables

| Paramètre | Défaut | Effet |
|---|---:|---|
| tau_minutes | 10 | Plus faible : privilégie les publications quasi simultanées |
| max_delay_minutes | 60 | Écart maximal accepté |
| min_shared_contents | 2 | Nombre minimal de contenus distincts rapprochés dans la fenêtre |
| min_weight | 0 | Seuil sur le poids final |
| normalization | none | cosine atténue le biais des sites très actifs |
| resolution | 1 | Plus élevée : tend à produire des communautés plus petites |
| seed | 42 | Reproductibilité de Louvain |

Ces valeurs sont des hypothèses, pas des seuils calibrés. Le seuil de similarité textuelle relève du module amont.

## Utilisation

Dans un environnement Python 3.11 isolé, installer `networkx>=3.2,<4`. Aucun fichier de dépendances existant n'est modifié.

Depuis la racine du dépôt, avec un futur CSV de publications rapprochées :

```python
import csv
from scripts.site_cosharing import build_cosharing_graph

with open("matched_publications.csv", encoding="utf-8", newline="") as f:
    graph = build_cosharing_graph(
        csv.DictReader(f),
        tau_minutes=10,
        max_delay_minutes=60,
        min_shared_contents=2,
        normalization="cosine",
    )
```

## Limites et suites

- Une source commune, une dépêche ou une actualité peuvent expliquer une synchronisation sans coordination.
- Horodatages imprécis, couverture inégale et erreurs de rapprochement peuvent fausser les liens. La première publication observée n'est pas forcément la première réelle.
- La comparaison est quadratique dans le nombre de domaines par contenu ; optimiser si nécessaire.
- La normalisation ne remplace pas un modèle nul préservant les rythmes d'activité et la popularité des contenus, prévu dans D02 mais non implémenté ici.
- Pas de collecte, de dataset de test, de visualisation, de branchement au pipeline ni de validation empirique dans cette V0.
