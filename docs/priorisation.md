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
