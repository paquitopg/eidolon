# Score V0 de la sentinelle : somme pondérée

**Statut : indice pour prioriser l'examen d'un analyste, jamais une preuve.** Aucune action automatique.

- Code : [`scripts/score/score_v0.py`](../scripts/score/score_v0.py)
- **Configuration** (seuil, échelle du nom, poids) : [`scripts/score/score_v0.toml`](../scripts/score/score_v0.toml)
- Tests : [`tests/test_score_v0.py`](../tests/test_score_v0.py)

## 1. Entrées

Les sous-scores sont **calculés ailleurs**, par la brique de chaque indice :

| Clé | Indice | Échelle |
|---|---|---|
| `name` | ressemblance du nom | note de 1 à 3 (1 = pas de ressemblance) |
| `visual` | ressemblance visuelle | [0, 1] |
| `content` | contenu reformulé | [0, 1] |

Un sous-score absent ou égal à `None` signifie que l'indice n'a pas été calculé. On peut joindre une phrase de preuve par indice (`evidence`) : elle est reprise telle quelle dans l'explication. Le drapeau `is_reference_domain` signale un domaine qui figure lui-même dans la liste de référence.

## 2. Décision

```
domaine de la liste de référence (vrai média, institution)        → référence
score = w_nom · (note − 1) / (3 − 1)  +  w_visuel · visuel  +  w_contenu · contenu
  score ≥ 0,90                                                     → suspect
  sinon                                                            → non suspect
  indice de poids > 0 non fourni                                   → incomplet
```

La note du nom est ramenée sur [0, 1] : 1 → 0, 2 → 0,5, 3 → 1.

Poids par défaut : nom 0,40 · visuel 0,40 · contenu reformulé 0,20.

Toutes ces valeurs se trouvent dans `score_v0.toml`. Le fichier est vérifié au chargement : l'échelle du nom doit être dans le bon ordre, les poids positifs et leur somme égale à 1.

Le décompte est conservé dans `contributions` : pour chaque indice, le poids, la valeur brute, le sous-score normalisé, la contribution et la preuve.

## 3. Exemple (cas fictif)

```
jour-nal-exemple.info : NON SUSPECT — score combiné 71% < 90%
  Ressemblance du nom (note 2)     0.50 × 0.40 = 0.200   proche de journalexemple.fr
  Ressemblance visuelle            0.95 × 0.40 = 0.380   logo imité
  Contenu reformulé                0.67 × 0.20 = 0.134
  score combiné 0.714 / seuil 0.90
```

```bash
cd scripts && ../.venv/bin/python -m score.score_v0     # démonstration
.venv/bin/python -m pytest tests/test_score_v0.py
```

## 4. Limites et suite

- **Avec les réglages par défaut, une note de nom de 2 ne peut jamais donner « suspect ».** Le score plafonne à 0,2 + 0,4 + 0,2 = 0,80. Il faut revoir les poids ou le seuil avant l'évaluation.
- Sans filtre sur le nom, le visuel et le contenu doivent être fournis pour chaque domaine évalué, sinon la décision est « incomplet ». Sur le flux de certificats, c'est un coût de capture et d'analyse important : le choix des domaines à analyser se fait en amont du score.
- Les seuils et les poids sont posés a priori. À recalibrer sur RRN, puis à remplacer par la V1, une régression logistique (voir [architecture.md](architecture.md#score)).
- Le nom reste à trancher : « indice d'usurpation » plutôt que « score », pour éviter la confusion avec Vigiscore (voir [questions-ouvertes.md](questions-ouvertes.md)).
