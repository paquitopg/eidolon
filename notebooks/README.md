# notebooks/ : notebooks d'évaluation exécutés

| | |
|---|---|
| **Tâches** | C04 (et, au besoin, C03, C05, C06) |
| **Rôle** | Montrer, sorties comprises, les chiffres d'évaluation et leurs graphiques. Un notebook relit des tableaux agrégés produits par `evaluation/` : il ne calcule pas d'indice et ne règle aucun seuil. |
| **Lit** | les tableaux de `data/evaluation/<tâche>/tableaux/` (chemin donné par une variable d'environnement, par exemple `C04_SORTIE`) |
| **Écrit** | des figures dans `data/evaluation/<tâche>/figures/` (hors Git) |
| **Règle** | Aucun nom de domaine réel dans les sorties enregistrées : agrégats seulement. Pas de données dans Git. Un notebook est régénéré par son script de construction, jamais édité à la main. |

- `C04_pipeline_evaluation.ipynb` : volumes, recouvrements, coût, politiques de sélection et variantes de score de la chaîne T02 sur Afnic (61 jours) et une journée certstream. Rapport et commandes : `evaluation/c04_volume.md`.
