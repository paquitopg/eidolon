# Score V0 (B06) : règles pondérées, Evidence → Alert

**Statut : indice pour prioriser l'examen d'un analyste, jamais un verdict.** Une alerte signale un seuil franchi ; l'analyste décide.

- Code : [`src/eidolon/score/regles_v0.py`](../src/eidolon/score/regles_v0.py)
- **Configuration** (indices, seuil, version) : [`src/eidolon/score/regles_v0.toml`](../src/eidolon/score/regles_v0.toml)
- Tests : [`tests/test_score_regles_v0.py`](../tests/test_score_regles_v0.py), sur les fixtures du contrat
- Contrat : [data/contrat.md](data/contrat.md)

## 1. Interface

```python
from eidolon.score.regles_v0 import scorer
alertes = scorer(evidences, candidats)   # list[Evidence], list[Candidate] -> list[Alert]
```

Le score renvoie une `Alert` par `Candidate`. Les candidats donnent le jour d'alerte (plus ancienne observation) et la provenance, que l'`Evidence` ne porte pas. Une `Evidence` sans `Candidate` est refusée.

Le cœur du calcul, `calculer(valeurs)`, est utilisable sans le contrat : il prend une valeur entre 0 et 1 par indice, ou `None` pour un indice qui ne compte pas.

## 2. Ce que lit le score

Pour chaque indice d'un candidat, le score retient une seule `Evidence` : celle qui en dit le plus. Un candidat peut en effet avoir plusieurs noms d'hôte. L'ordre de préférence est : calculé (la valeur la plus forte), absent, erreur, non calculé.

| Statut | Effet |
|---|---|
| `calculé` | disponible : sa `valeur` (0 à 1) compte |
| `absent` | disponible : compte pour 0 (l'indice a tourné et n'a rien trouvé) |
| `non_calculé`, `erreur` | **pas disponible, ne compte pas** ; l'explication le cite avec sa raison |

Un indice qui n'est pas dans la liste `indices` de la configuration n'entre pas dans le calcul. Ses `Evidence` restent listées dans `ids_evidence` et `versions`.

## 3. Calcul

```
indice_usurpation = 100 × (somme des valeurs des n indices disponibles) / n
alerte            = indice_usurpation ≥ seuil_alerte (90)
```

Les indices disponibles pèsent tous autant : avec le nom et le visuel seuls, 1/2 chacun ; avec trois indices, 1/3 chacun. Indices pris en compte : nom, visuel, contenu reformulé, infrastructure.

| Indices disponibles | Calcul | Indice d'usurpation |
|---|---|---|
| nom 0,9 | 0,9 / 1 | 90 |
| nom 0,8 · visuel 0,6 | (0,8 + 0,6) / 2 | 70 |
| nom 0,9 · visuel 0,6 · infra absente (0) | (0,9 + 0,6 + 0) / 3 | 50 |

`contributions` donne les points de chaque indice, et leur somme fait l'`indice_usurpation`. Si aucun indice pondéré ne compte, `indice_usurpation` reste vide et `alerte` vaut faux.

Le fichier `regles_v0.toml` est vérifié au chargement : la liste des indices doit être non vide et sans doublon, et le seuil doit être entre 0 et 100. Sa `version` part dans `Alert.versions["score"]` et dans `id_alerte` : **la changer à chaque changement d'indices ou de seuil**.

## 4. Explication affichée

Elle commence par l'état du seuil, jamais par un verdict :

```
alerte : indice d'usurpation 90/100 (seuil 90). nom 0.90 × 1/1 → 90 pts : Nom identique à liberation.fr, sur l'extension .xyz ; sans Evidence : visuel, contenu, infra.
sous le seuil : indice d'usurpation 60/100 (seuil 90). infra 0.60 × 1/1 → 60 pts : Même certificat (FICTIF01) que presse-b-fictif.fr ; sans Evidence : nom, visuel, contenu.
sous le seuil : indice d'usurpation 0/100 (seuil 90). nom absent × 1/1 → 0 pt ; infra non calculé (filtré), hors du total ; sans Evidence : visuel, contenu.
```

La provenance est « fictif » dès qu'un `Candidate` ou une `Evidence` utilisé est fictif.

```bash
PYTHONPATH=src .venv/bin/python -m eidolon.score.regles_v0   # démonstration sur les fixtures
.venv/bin/python -m pytest tests/test_score_regles_v0.py
```

## 5. Limites et suite

- **Un indice seul peut déclencher une alerte.** Comme les indices non calculés sortent du total, un nom à 0,90 sans autre indice donne 90/100. C'est voulu : le filtrage séquentiel ne calcule pas les indices coûteux pour tous les candidats. L'explication indique alors ce qui manque.
- **Calculer un indice de plus peut faire baisser la note.** Un nom à 0,9 seul donne 90 ; le même nom avec une infrastructure absente donne 45. Les domaines les plus examinés peuvent donc avoir des notes plus basses. Choix assumé pour la V0, à revoir avec l'équipe.
- **Le seuil est posé a priori.** À recalibrer, mais pas sur RRN, qui sert à l'évaluation (C03). La V1 (B07), une régression logistique, gardera la contribution de chaque indice.
