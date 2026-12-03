# Score (B06) : Evidence → Alert

**Statut : indice pour prioriser l'examen d'un analyste, jamais un verdict.** Une alerte signale qu'une règle de décision est remplie ; l'analyste décide. Aucun score n'est une probabilité : rien n'est calibré.

Deux méthodes, même interface, choisies par `EIDOLON_SCORE` :

| `EIDOLON_SCORE` | Méthode | Version | Rôle |
|---|---|---|---|
| `v0` (défaut pendant la revue) | [`regles_v0.py`](../src/eidolon/score/regles_v0.py) + [`.toml`](../src/eidolon/score/regles_v0.toml) | score-v0.9.0 | méthode de la chaîne ; référence reproductible, inchangée |
| `corroboration` | [`regles_corroboration.py`](../src/eidolon/score/regles_corroboration.py) + [`.toml`](../src/eidolon/score/regles_corroboration.toml) | score-c1.0.0 | proposée pour remplacer V0 ; à activer explicitement. Son activation par défaut sera décidée par Dan et Paco. |

```python
from eidolon.score import scorer          # méthode choisie par EIDOLON_SCORE
alertes = scorer(evidences, candidats)    # list[Evidence], list[Candidate] -> list[Alert]
```

« V1 » reste le nom du score appris de B07 (régression, Dan) : la méthode ci-dessous est une nouvelle version des **règles** de B06.

Deux options expérimentales s'ajoutent au score sans le modifier : le **second axe S8** ([second_axe.md](second_axe.md), `EIDOLON_S8=1`), qui note les médias potentiellement inventés à partir de B02, B03 et B04, et la **priorisation P** ([priorisation.md](priorisation.md), `EIDOLON_PRIORISATION=1`), qui décide quels candidats reçoivent B04 et B05.

## Règles par corroboration (score-c1.0.0)

### Pourquoi changer V0

V0 calcule une **moyenne pondérée renormalisée** sur les indices disponibles. Deux incohérences en découlent (audit EID-SCORING-AUDIT-01, 2026-12-03) :

- **une preuve positive d'appoint fait baisser le score.** B03 ne produit que 0,3 ou 0,6 : nom 0,90 + infra 0,6 donne 75, et l'alerte disparaît. Sur trois heures certstream indépendantes du 02/12 passées dans la chaîne (C04, 00 h à 02 h), V0 supprime **29 alertes « nom » (nom ≥ 0,90) parce que B03 a trouvé quelque chose** : 31, 39 et 46 alertes au lieu de 36, 53 et 56 ;
- **un nom parfait seul vaut autant qu'un dossier complet** (100 dans les deux cas) : le score ne distingue pas une preuve unique de plusieurs preuves concordantes.

### Quatre éléments distincts

1. **Indice d'usurpation** (0-100) : les preuves **observées**, sans renormalisation.

   ```
   M = max(B01, B05)        m = min(B01, B05)          (nom, visuel : indices principaux)
   C = 1 − (1 − 0,5 · B03)(1 − 0,8 · B04)(1 − 0,8 · m)
   indice_usurpation = 100 × [ 0,7 · M + 0,3 · C ]
   ```

   - Une preuve principale parfaite seule vaut 70 ; la corroboration comble les 30 points restants.
   - Le maximum atteignable est **99,16** (affiché 99,2), et non 100 : B03 ne dépasse pas 0,6, et l'indice n'est pas renormalisé pour atteindre 100.
   - Une preuve positive en plus fait **toujours monter** l'indice.
   - Les valeurs sont prises telles quelles : B03 (0,3 ou 0,6) n'est pas ramené à 1.
   - « absent », « non calculé » et « erreur » n'apportent aucun point : ce ne sont pas des preuves.
   - `commune_presse` (B02) **n'entre pas** dans l'indice : un nom à caractère médiatique n'est pas une preuve d'usurpation.

2. **Cohérence des identités** (`[identite]`). Nom et visuel ne se corroborent que s'ils visent la **même identité** (`Evidence.cible`, ramenée au domaine : `dom:lemonde.fr`, `media:www.lemonde.fr` et `inst:lemonde.fr` sont la même). Si B01 imite Le Monde et B05 France 24, ce n'est pas un dossier corroboré.
   - L'indice est le **maximum de la formule sur les identités possibles** (fusion par hypothèse d'identité) : ajouter une preuve, cohérente ou non, ne le fait jamais baisser.
   - La divergence n'est pas supprimée : l'explication la donne à l'analyste (« identités divergentes, non comptées comme corroboration »).
   - Logo partagé par un groupe (A09, `attribution_level=group`) : `scorer(..., groupes={cible du logo: [cibles des membres]})` ; il vaut pour chacun des membres. Rien n'est branché dans la chaîne tant que B05 n'y est pas branché lui-même.
   - Cible inconnue : `cible_inconnue = "distincte"` (défaut prudent : ne corrobore rien) ou `"compatible"`.
   - Plusieurs noms d'hôte d'un même candidat : un indice compte **une fois** par identité (sa plus forte valeur), jamais deux.
   - Seuls nom et visuel sont « liés » ; B04 (`cible` = média repris) et B03 (sans cible) comptent pour toute identité. Lier B04 est une question ouverte.

3. **Couverture**, écrite dans l'explication. Le contrat T01 n'a pas encore de champ pour elle ; en ajouter un demande une PR de contrat. Elle comprend :
   - la liste des indices notés qui ont tourné ;
   - la liste des indices inconnus, en distinguant « non calculé » (avec sa raison), « erreur » et « sans Evidence » ;
   - la **borne haute** : ce que vaudrait l'indice si les inconnus trouvaient leur valeur maximale atteignable (`valeur_max`, B03 : 0,6).

4. **Décision d'investigation** (`Alert.alerte`) : ni « indice ≥ 90 », ni usurpation démontrée, ni verdict. Il faut un indice principal > 0, et l'une des deux voies suivantes ; la voie et son motif sont écrits en tête de l'explication :

   | Voie | Condition | Exemple |
   |---|---|---|
   | dossier corroboré | indice ≥ `seuil_investigation` (75) | nom 0,85 + contenu 0,85 → 79,9 |
   | preuve unique forte (investigation précoce) | nom ≥ `seuil_preuve_unique.nom` (0,90) ou visuel ≥ `seuil_preuve_unique.visuel` (0,90) | nom 0,90 seul → 63/100, alerte, mais pas le score d'un dossier |

   Les seuils de B01 et de B05 sont séparés (leurs valeurs n'ont pas la même signification) et provisoires.

   - Pas d'alerte, par exemple, pour nom 0,85 + infra 0,6 (68,5), nom 0,89 seul (62,3), ou infra / contenu / B02 sans indice principal.
   - **Piste « média inventé »** : B02 ≥ 0,75, aucun indice principal, et B03 ou B04 a trouvé quelque chose. L'explication la signale pour examen, **jamais comme une alerte d'usurpation**. B02 seul ne fait pas une piste.

### Contributions

Ce sont les **valeurs de Shapley exactes** (au plus 4 indices, 16 sous-ensembles), arrondies au plus fort reste :
- leur somme est exactement l'indice affiché ;
- elles ne dépendent pas de l'ordre des indices ;
- un indice à 0 n'en a pas.

Pour une preuve principale seule, la contribution est simplement 0,7 × valeur (nom 0,90 → 63 pts).

### Repères

| Cas (valeurs) | V0 (v0.9.0) | corroboration (c1.0.0) |
|---|---|---|
| nom 1,00 seul | 100, alerte | 70, alerte (preuve unique forte) |
| nom 0,90 seul | 90, alerte | 63, alerte (preuve unique forte) |
| nom 0,90 + infra 0,6 | **75, pas d'alerte** | 72, alerte (preuve unique forte) |
| nom 0,85 + contenu 0,85 | 85, pas d'alerte | 79,9, alerte (dossier corroboré) |
| tous les indices au maximum | 90 | 99,2 |
| infra 0,6 seul | 60, pas d'alerte | 9, pas d'alerte |
| B02 1,0 seul | aucun indice | aucun indice, pas d'alerte |

### Explication affichée

```
alerte d'investigation (preuve principale très forte : nom 0.90 ≥ 0.90 ; dossier non corroboré, seuil 75) ; preuve observée 63/100. analyses réalisées : 1/4 (visuel, infra et contenu sans Evidence) ; au plus 99/100 si les indices inconnus trouvaient leur maximum ; nom 0.90 → dom:liberation.fr : 63 pts (Nom identique à liberation.fr, sur l'extension .xyz).
sous le seuil d'investigation (75) ; preuve observée 48/100. analyses réalisées : 2/4 (visuel et contenu non calculés) ; au plus 97/100 si les indices inconnus trouvaient leur maximum ; nom 0.69 → dom:lemonde.fr : 48 pts (…) ; infra absent (a tourné, rien trouvé) ; …
```

Avec des identités divergentes, l'explication ajoute par exemple : `identités divergentes, non comptées comme corroboration (identité retenue : lemonde.fr) : visuel 0.80 → dom:france24.com`.

### Interface et tri

Les champs du contrat sont inchangés : `indice_usurpation`, `contributions`, `alerte`, `explication`, `versions`.

L'échelle change, en revanche : une alerte « preuve unique forte » peut avoir un indice (63) plus bas qu'un candidat sous le seuil (nom 0,85 + infra 0,6 → 68,5). Pour la file d'alertes, il faut donc trier par `alerte` puis par indice décroissant, et afficher la voie de déclenchement. Cela demande une évolution de l'API et de l'interface (Kays), à coordonner ; ce n'est pas fait ici.

### Limites

- Les paramètres (plafond 0,7, β, seuils 75 et 0,90) sont **heuristiques, posés a priori** et ancrés sur des cas lisibles ; aucun n'a été réglé sur une vérité terrain.
- Sur RRN 2022 et CopyCop, aucune différence de rappel avec V0 n'est mesurable : RRN 2022 n'a que 2 domaines avec un indice principal. Une amélioration de cohérence n'est **pas** une amélioration démontrée de la précision.
- B04 et B05 n'ont jamais été calculés sur le flux réel. La voie « dossier corroboré » ne compte aujourd'hui que des noms parfaits corroborés par B03 (2 à 10 par heure sur ces trois heures). Son volume avec B04 n'est pas mesuré.
- La cohérence des identités n'a été testée que sur des cas fictifs : B05 existe (PR #60) mais n'est pas branché dans la chaîne, et sur le flux réel la seule preuve principale est B01, dont un candidat garde de toute façon la plus forte valeur. Elle ne change donc aucun résultat mesuré à ce jour.

```bash
PYTHONPATH=src .venv/bin/python -m eidolon.score.regles_corroboration   # démonstration sur les fixtures
.venv/bin/python -m pytest tests/test_score_regles_corroboration.py
EIDOLON_SCORE=corroboration make pipeline                              # la chaîne avec cette méthode (défaut : v0)
```

## Référence : score V0 (score-v0.9.0)

Gardé tel quel pour reproduire les chiffres antérieurs (`EIDOLON_SCORE=v0`).

> **Limite constatée (audit du 2026-12-03).** La phrase « un indice d'appoint qui trouve quelque chose renforce l'indice d'usurpation » (V0.3) n'est vraie que si sa valeur dépasse la moyenne des autres indices. C'est presque jamais le cas pour B03 (0,3 ou 0,6) : le test `test_appoint_qui_trouve_renforce` montre d'ailleurs une baisse, de 95 à 83,3.


- Code : [`src/eidolon/score/regles_v0.py`](../src/eidolon/score/regles_v0.py)
- **Configuration** (poids, seuil, version) : [`src/eidolon/score/regles_v0.toml`](../src/eidolon/score/regles_v0.toml)
- Tests : [`tests/test_score_regles_v0.py`](../tests/test_score_regles_v0.py), sur les fixtures du contrat
- Contrat : [data/contrat.md](data/contrat.md)

### V0.1 Interface

```python
from eidolon.score.regles_v0 import scorer
alertes = scorer(evidences, candidats)   # list[Evidence], list[Candidate] -> list[Alert]
```

Le score renvoie une `Alert` par `Candidate`. Les candidats donnent le jour d'alerte (plus ancienne observation) et la provenance, que l'`Evidence` ne porte pas. Une `Evidence` sans `Candidate` est refusée.

Le cœur du calcul, `calculer(valeurs)`, est utilisable sans le contrat : il prend une valeur entre 0 et 1 par indice, ou `None` pour un indice qui ne compte pas.

### V0.2 Ce que lit le score

Pour chaque indice d'un candidat, le score retient une seule `Evidence` : celle qui en dit le plus. Un candidat peut en effet avoir plusieurs noms d'hôte. L'ordre de préférence est : calculé (la valeur la plus forte), absent, erreur, non calculé.

| Statut | Effet |
|---|---|
| `calculé` | sa `valeur` (0 à 1) compte, avec son poids |
| `absent` | compte pour 0, avec son poids : l'indice a tourné et n'a rien trouvé. **Sauf pour un indice d'appoint** (voir ci-dessous) : il sort du total |
| `non_calculé`, `erreur` | **ne compte pas** : son poids sort du total ; l'explication le cite avec sa raison |

Un indice qui n'est pas dans la table des poids n'entre pas dans le calcul. Ses `Evidence` restent listées dans `ids_evidence` et `versions`.

### V0.3 Calcul

```
indice_usurpation = 100 × Σ poids · valeur / Σ poids        (sur les indices qui comptent)
alerte            = indice_usurpation ≥ seuil_alerte (90)
```

Poids par défaut : nom 0,25 · visuel 0,25 · contenu reformulé 0,25 · infrastructure 0,25.

> **Avant de brancher B05 sous V0.** `visuel` n'est pas un indice d'appoint : un visuel « absent » compterait 0 avec son poids, et un nom à 0,90 seul tomberait de 90 à 45. Il faut d'abord ajouter `visuel` à `appoint` (nouvelle version du score) ou passer à la corroboration.

**Indices d'appoint** (`appoint` dans `regles_v0.toml` : aujourd'hui l'infrastructure et le contenu). Leur absence ne prouve rien : les domaines RRN de 2023-2025 n'ont aucun groupe d'infrastructure ([b03_reglage.md](../evaluation/b03_reglage.md)), et un site d'hameçonnage ou une page vide ne reprend aucun article de presse (B04, [b04_seuils.md](../evaluation/b04_seuils.md)). L'infrastructure est en plus fréquente chez des sites légitimes (~5 % d'une heure de certstream). D'où trois règles :

- un indice d'appoint qui **trouve quelque chose** compte avec son poids et renforce l'indice d'usurpation ;
- un indice d'appoint **absent** sort du total, comme un indice non calculé : il ne fait pas baisser un nom presque identique à un média ;
- un indice d'appoint **seul** ne déclenche jamais d'alerte, même au-dessus du seuil : il faut au moins un autre indice qui compte.

Exemple : nom 0,90 et infrastructure absente donnent 90/100 (alerte), et non 45/100 comme en v0.6.0.

`contributions` donne les points de chaque indice, et leur somme fait l'`indice_usurpation`. Si aucun indice pondéré ne compte, `indice_usurpation` reste vide et `alerte` vaut faux.

Le fichier `regles_v0.toml` est vérifié au chargement : les poids doivent être positifs et leur somme égale à 1, et le seuil doit être entre 0 et 100. Sa `version` part dans `Alert.versions["score"]` et dans `id_alerte` : **la changer à chaque changement de poids ou de seuil**.

### V0.4 Explication affichée

Elle commence par l'état du seuil, jamais par un verdict :

```
alerte : indice d'usurpation 90/100 (seuil 90). nom 0.90 → 90 pts : Nom identique à liberation.fr, sur l'extension .xyz ; sans Evidence : visuel, contenu, infra.
sous le seuil : indice d'usurpation 60/100 (seuil 90). infra 0.60 → 60 pts : Même certificat (FICTIF01) que presse-b-fictif.fr ; sans Evidence : nom, visuel, contenu.
sous le seuil : indice d'usurpation 0/100 (seuil 90). nom absent → 0 pt ; infra non calculé (filtré), hors du total ; sans Evidence : visuel, contenu.
alerte : indice d'usurpation 90/100 (seuil 90). nom 0.90 → 90 pts : … ; infra absent (indice d'appoint), hors du total ; sans Evidence : visuel, contenu.
```

La provenance est « fictif » dès qu'un `Candidate` ou une `Evidence` utilisé est fictif.

```bash
PYTHONPATH=src .venv/bin/python -m eidolon.score.regles_v0   # démonstration sur les fixtures
.venv/bin/python -m pytest tests/test_score_regles_v0.py
```

### V0.5 Limites et suite

- **Un indice seul peut déclencher une alerte, sauf un indice d'appoint.** Comme les indices non calculés et les indices d'appoint absents sortent du total, un nom à 0,90 sans autre indice donne 90/100. C'est voulu : le calcul est échelonné et ne lance pas les indices coûteux pour tous les candidats. L'explication indique alors ce qui manque.
- **Pourquoi pas des poids égaux sur les indices disponibles (proposition score-v0.7.0) :** c'était déjà le calcul de la v0.6.0, et il faisait tomber un nom à 0,90 à 45/100 dès que l'infrastructure, qui tourne sur tout le flux, ne trouvait rien. La table des poids est gardée pour pouvoir pondérer.
- **Les poids et le seuil sont posés a priori.** À recalibrer sur RRN 2022 seulement : RRN 2023-2025 est réservé à la mesure (C03), voir [evaluation/README.md](../evaluation/README.md). La V1 (B07), une régression logistique, gardera la contribution de chaque indice.
