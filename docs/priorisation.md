# Priorisation P : qui reçoit un indice coûteux

**Statut :** expérimental, **désactivé par défaut**. Sans `EIDOLON_PRIORISATION=1`, la chaîne T02 reproduit exactement la règle actuelle : l'union des candidats signalés part vers les indices coûteux (`pipeline.retenir`).

- Code : [`src/eidolon/priorisation.py`](../src/eidolon/priorisation.py).
- Configuration : [`priorisation.toml`](../src/eidolon/priorisation.toml), version `p-0.1.0`.
- Branchement : `pipeline.analyser`.

## Pourquoi

Les indices rapides (B01 nom, B02 commune + presse, B03 infra) signalent **36 000 à 77 000 candidats par heure de certstream**, dont 80 à 92 % par B03 seul. Ce sont les mesures C04 sur 11 heures indépendantes du 02/12.

B04 (contenu) et B05 (visuel) ne pourront pas tous les analyser. P choisit lesquels passent en premier. Elle ne remplace pas le score (B06) : P décide d'un ordre de calcul, le score juge les preuves.

## Règle

Chaque indice coûteux est traité séparément, avec son propre budget. B04 n'est pas un filtre pour B05 : une imitation visuelle peut exister sans contenu journalistique.

1. **Groupes.** Les retenus sont regroupés par heure de première observation. Une observation datée au jour (Afnic) forme un groupe d'une journée, qui compte pour 24 heures. Un passage de plusieurs heures reçoit donc un budget par heure.
2. **Budget du groupe** = `budget_par_heure` × heures. Valeurs **expérimentales**, qui **ne sont pas des capacités mesurées** : B04 et B05 n'ont jamais tourné sur le flux.
   - B04 : 1 000 par heure ;
   - B05 : 100 par heure.
3. **Voies.** Elles se servent dans l'ordre, chacune parmi ses éligibles non encore choisis (dédoublonnage). Le quota qu'une voie n'utilise pas passe à la suivante, puis au classement de repli.

   | Indice | Voies (part du budget) | Repli |
   |---|---|---|
   | B05 visuel | B01 (+B03) 70 % · B02 10 % · B03 seul 10 % · exploration 10 % | B01 |
   | B04 contenu | B02 (+B03) 50 % · B01 (+B03) 25 % · B03 seul 10 % · exploration 15 % | B02 |

4. **Notes.** Une voie classe par la valeur de son indice principal p, avec une petite prime de corroboration : `1 − (1 − p)(1 − 0,3·infra)(1 − 0,2·autre)`.
   - Les valeurs de deux indices différents ne sont jamais comparées entre elles, car leurs échelles n'ont pas le même sens.
   - La voie « B03 seul » classe par la valeur d'infra (0,3 ou 0,6).
5. **Reproductibilité.** Les ex aequo sont départagés, et la voie d'exploration est tirée, par un hachage blake2b de `id_candidat` et de la graine. La sélection ne dépend pas de l'ordre des candidats.

## Candidats différés : la file d'attente

Un retenu non choisi est **différé**, pas écarté. Son Evidence pour l'indice coûteux est :

- `statut` : « non_calculé », **jamais « absent »**. Rien n'a été cherché, donc ce n'est pas une preuve négative.
- `raison` : « filtré », la valeur existante du contrat T01. Le contrat n'est pas modifié ; une raison « différé » demanderait une PR de contrat.
- `explication` : « Différé par la priorisation (p-0.1.0) : rang 1 234 dans le groupe 2026-12-02T09… ».
- `details["priorisation"]` : `version`, `differe`, `rang`, `groupe`, `budget_groupe`, `budget_par_heure`.

Ce sont ces informations qui constituent la file d'attente. La priorité est une fonction pure des Evidence rapides : elle se recalcule à chaque passage, ou dès qu'une nouvelle Evidence arrive.

Avec P active, le bilan du passage gagne une entrée `priorisation`, qui donne par indice les servis, les différés et le budget. Le journal D03 n'est pas modifié.

## Comportement mesuré (Evidence C04, aucun recalcul d'indice)

| Flux | Retenus | Servis B04 / B05 | Calcul de P |
|---|---|---|---|
| certstream 00 h (une heure) | 76 603 | 1 000 / 100 | 1,6 s |
| certstream 00, 01 et 02 h (un passage) | 76 603 · 54 691 · 47 421 | 1 000 / 100 par heure | 3 s |
| Afnic, 61 jours | 49 à 146 par jour | tous (budget 2 400 et 24 000 par jour) | aucun différé |

- **Afnic.** Avec ces budgets, P ne change rien sur Afnic.
- **Domaines revus.** 22 695 domaines réapparaissent d'une heure à l'autre sur ces trois heures. Une file d'attente persistante entre passages, qui ne referait pas deux fois le même domaine, serait une évolution ultérieure ; elle n'est pas dans ce MVP.

## Ce que P ne prétend pas

Les budgets et les parts sont posés a priori, sans réglage sur des labels. À budget égal, l'audit (EID-SCORING-AUDIT-01) a mesuré deux effets :

- P visuel garde toutes les alertes S7 « nom ≥ 0,90 » dès un budget de 100 par heure ;
- les voies B02 et B03 préservent les candidats qu'un classement par B01 seul ne voit jamais.

Ce sont des propriétés de classement, **pas une précision démontrée**.

```bash
EIDOLON_PRIORISATION=1 make pipeline        # activer P (défaut : désactivée, baseline exacte)
.venv/bin/python -m pytest tests/test_priorisation.py
```

## P V2 : priorisation par les preuves décisives (méthode alternative)

**Statut :** expérimental, **non activé par défaut**. V1 reste la méthode par défaut et reproduit exactement `p-0.1.0`.

- Activation : `EIDOLON_PRIORISATION=1 EIDOLON_PRIORISATION_METHODE=v2`, ou `methode = "v2"` dans `priorisation.toml`.
- Code : [`src/eidolon/priorisation_v2.py`](../src/eidolon/priorisation_v2.py). `pipeline.py` n'est pas modifié.

### Principe

S7 et S8 ne changent pas. V2 les **appelle** sur les indices rapides, avant B04 et B05, pour savoir à quoi servirait chaque analyse coûteuse. B04 et B05 sont traités séparément. Pour chaque candidat retenu et chaque indice coûteux, V2 détermine sa population :

| Population | Condition | Ce que fait V2 |
|---|---|---|
| **justifiée** | alerte S7 ou dossier S8 déjà acquis sans B04 ni B05 | signalée tout de suite ; enrichissement limité (`part_enrichissement`) |
| **intermédiaire** | il existe une valeur de l'indice qui ferait passer la décision, et elle est **plus basse** que s'il était seul : les preuves déjà présentes rendent l'analyse décisive | servie en priorité, de la valeur nécessaire la plus basse à la plus haute |
| **faible** | l'indice ne changerait la décision qu'à lui seul, ou jamais | conservée ; exploration reproductible (`part_exploration`) |

La « valeur nécessaire » (`besoin`) est la plus petite valeur de B04 ou de B05 qui fait passer l'alerte S7 ou le dossier S8. Elle est calculée **par S7 et S8 eux-mêmes**, par dichotomie, car leurs décisions sont monotones. Ce n'est pas une distance au seuil, ni une probabilité.

On suppose B01 et B05 cohérents sur l'identité, ce qui est le cas favorable.

**Tous les candidats reçoivent le score final, servis ou non : P n'est jamais un filtre d'accès à S7 ni à S8.**

### Budgets

- **Avec plafond** (`[v2] plafonds = true`, le défaut) : `budget_par_heure` sert de plafond technique. L'ordre de service est :
  1. les intermédiaires ;
  2. l'enrichissement des justifiées (10 %) ;
  3. l'exploration des faibles (5 %).

  Le quota libre d'une population passe aux suivantes.
- **Sans plafond** (`plafonds = false`) : toutes les intermédiaires et toutes les justifiées sont servies, plus 2 % des faibles. Le seul garde-fou est `[v2.plafond_technique_par_heure]` (0 = aucun).

### Mesures (Evidence C04, 4 heures indépendantes, budgets B04 1 000/h et B05 100/h)

| | V1 | V2 |
|---|---|---|
| B05 : intermédiaires servis par heure | 25,5 | **85** |
| B05 : analyses sur des alertes déjà justifiées | 46,2 | 10 |
| B04 : intermédiaires servis | 945 | 850 (B02 + B03 et B03 forts en tête) |
| Surcoût du scoring préliminaire | — | environ 1 s par heure pour 49 000 retenus |

**Pour B04, la population « intermédiaire » discrimine peu.** B04 peut compléter un dossier S8 avec B03 dès 0,47 à 0,61, ce qui rend presque tous les retenus intermédiaires (48 000 par heure). Sans plafond, V2 servirait donc à B04 presque toute l'union : **garder le plafond pour B04.**

Ce sont des **potentiels de changement de décision**, pas une précision mesurée : B04 et B05 n'ont pas tourné sur ces heures.
