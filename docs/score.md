# Score V0 (B06) : règles pondérées, Evidence → Alert

**Statut : indice pour prioriser l'examen d'un analyste, jamais un verdict.** Une alerte signale un seuil franchi ; l'analyste décide.

- Code : [`src/eidolon/score/regles_v0.py`](../src/eidolon/score/regles_v0.py)
- **Configuration** (poids, seuil, version) : [`src/eidolon/score/regles_v0.toml`](../src/eidolon/score/regles_v0.toml)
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
| `calculé` | sa `valeur` (0 à 1) compte, avec son poids |
| `absent` | compte pour 0, avec son poids : l'indice a tourné et n'a rien trouvé |
| `non_calculé`, `erreur` | **ne compte pas** : son poids sort du total ; l'explication le cite avec sa raison |

Un indice qui n'est pas dans la table des poids, comme `commune_presse` aujourd'hui, n'entre pas dans le calcul. Ses `Evidence` restent listées dans `ids_evidence` et `versions`.

## 3. Calcul

```
indice_usurpation = 100 × Σ poids · valeur / Σ poids        (sur les indices qui comptent)
alerte            = indice_usurpation ≥ seuil_alerte (90)
```

Poids par défaut : nom 0,25 · visuel 0,25 · contenu reformulé 0,25 · infrastructure 0,25.

`contributions` donne les points de chaque indice, et leur somme fait l'`indice_usurpation`. Si aucun indice pondéré ne compte, `indice_usurpation` reste vide et `alerte` vaut faux.

Le fichier `regles_v0.toml` est vérifié au chargement : les poids doivent être positifs et leur somme égale à 1, et le seuil doit être entre 0 et 100. Sa `version` part dans `Alert.versions["score"]` et dans `id_alerte` : **la changer à chaque changement de poids ou de seuil**.

## 4. Explication affichée

Elle commence par l'état du seuil, jamais par un verdict :

```
alerte : indice d'usurpation 90/100 (seuil 90). nom 0.90 → 90 pts : Nom identique à liberation.fr, sur l'extension .xyz ; sans Evidence : visuel, contenu, infra.
sous le seuil : indice d'usurpation 60/100 (seuil 90). infra 0.60 → 60 pts : Même certificat (FICTIF01) que presse-b-fictif.fr ; sans Evidence : nom, visuel, contenu.
sous le seuil : indice d'usurpation 0/100 (seuil 90). nom absent → 0 pt ; infra non calculé (filtré), hors du total ; sans Evidence : visuel, contenu.
```

La provenance est « fictif » dès qu'un `Candidate` ou une `Evidence` utilisé est fictif.

```bash
PYTHONPATH=src .venv/bin/python -m eidolon.score.regles_v0   # démonstration sur les fixtures
.venv/bin/python -m pytest tests/test_score_regles_v0.py
```

## 5. Limites et suite

- **Un indice seul peut déclencher une alerte.** Comme les indices non calculés sortent du total, un nom à 0,90 sans autre indice donne 90/100. C'est voulu : le filtrage séquentiel ne calcule pas les indices coûteux pour tous les candidats. L'explication indique alors ce qui manque.
- **Les poids et le seuil sont posés a priori.** À recalibrer, mais pas sur RRN, qui sert à l'évaluation (C03). La V1 (B07), une régression logistique, gardera la contribution de chaque indice.
- `commune_presse` n'a pas de poids : c'est à décider en équipe.
