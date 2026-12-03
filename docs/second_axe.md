# Second axe S8 : médias potentiellement inventés

**Statut : expérimental, désactivé par défaut** (`EIDOLON_S8=1` pour l'activer). Version `s8-0.1.0`.

- Code : [`src/eidolon/score/second_axe.py`](../src/eidolon/score/second_axe.py).
- Configuration : [`second_axe.toml`](../src/eidolon/score/second_axe.toml).

S8 sert à choisir des **dossiers à approfondir**. Ce n'est ni une probabilité de malveillance, ni un verdict.

## Pourquoi un second axe

L'indice d'usurpation (B06) mesure l'imitation d'une identité **existante**, par le nom (B01) ou le visuel (B05). Un média inventé peut n'imiter personne. S8 regarde donc d'autres familles d'indices :

| Famille | Indice | Ce qu'elle apporte | Ce qu'elle ne prouve pas |
|---|---|---|---|
| B02 | `commune_presse` | le nom a un caractère médiatique | rien sur la malveillance |
| B03 | `infra` | une infrastructure partagée (0,3 ou 0,6) | elle peut être légitime |
| B04 | `contenu` | une reprise ou reformulation d'articles | elle peut être autorisée |
| D02 | `propagation` | une diffusion coordonnée | **pas encore construit** |

S8 ne lit **jamais** B01 ni B05 : une même observation n'est pas comptée deux fois entre les deux axes.

## Formule exacte

```
note S8 = 100 × [ 1 − (1 − 0,5·B02)(1 − 0,5·B03)(1 − 0,8·B04)(1 − 0,8·D02) ]

dossier à approfondir  ⇔  au moins 2 familles > 0   ET   note ≥ 56,25
```

- **Coefficients β :** B02 0,5 ; B03 0,5 ; B04 0,8 ; D02 0,8. Les valeurs sont prises telles quelles : B03 n'est pas ramené de 0,6 à 1.
- **Seuil ancré : 56,25.** C'est la note du cas « B02 0,75 + B03 0,6 » : 100 × [1 − (1 − 0,375)(1 − 0,3)]. Le seuil est posé a priori, sans réglage sur des données.
- **Propriétés :**
  - la note est bornée entre 0 et 100 ;
  - elle est croissante en chaque famille : une preuve de plus ne la fait jamais baisser ;
  - elle n'est pas renormalisée ;
  - une famille seule ne fait jamais un dossier.

## Exemples numériques

| Cas | Note | Dossier | Contributions (points) |
|---|---|---|---|
| B02 0,75 + B03 0,6 (ancre) | 56,2 | oui | B02 31,9 · B03 24,3 |
| B02 1,0 seul | 50,0 | **non** (une famille) | B02 50,0 |
| B03 0,6 seul | 30,0 | **non** | B03 30,0 |
| B04 1,0 seul | 80,0 | **non** (une famille) | B04 80,0 |
| B02 0,5 + B03 0,6 | 47,5 | non | B02 21,2 · B03 26,3 |
| B02 1,0 + B03 0,3 | 57,5 | oui | B02 46,3 · B03 11,2 |
| **B03 0,6 + B04 0,5** (nom générique, B02 = 0) | 58,0 | **oui** | B03 24,0 · B04 34,0 |
| B03 0,3 + B04 0,6 | 55,8 | non | B03 11,4 · B04 44,4 |
| B03 0,3 + B04 0,3 | 35,4 | non | B03 13,2 · B04 22,2 |
| B02 0,4 + B04 0,6 | 58,4 | oui | B02 15,2 · B04 43,2 |
| B02 0,8 + B03 0,6 + B04 0,8 | 84,9 | oui | B02 23,7 · B03 17,0 · B04 44,2 |
| B02 0,8, B03 absent, B04 non calculé | 40,0 | non | B02 40,0 ; inconnue : B04 (au plus 88) |

## Quand un dossier remonte

Seuils d'entrée, calculés à partir de la formule :

| Avec | Il faut au moins |
|---|---|
| B03 0,6 | B02 ≥ 0,75, ou B04 ≥ 0,47 |
| B03 0,3 | B02 ≥ 0,97, ou B04 ≥ 0,61 |
| B02 0,4 | B04 ≥ 0,57 |
| B02 1,0 | B04 ≥ 0,16 (B02 au maximum : un faible taux de reprise suffit) |

**Un média inventé sans B02 positif peut remonter.** Il suffit que B03 et B04 concordent : par exemple B03 0,6 et B04 ≥ 0,47, ou B03 0,3 et B04 ≥ 0,61. Plus tard, D02 ouvrira une troisième voie. La formule multiplicative envisagée au départ (`B02 × …`) ne le permettait pas : elle vaut 0 dès que B02 ne reconnaît rien. Or B02 ne reconnaît que 7 des 351 médias inventés de RRN 2022, dont les noms sont génériques.

## Contributions

Ce sont des valeurs de Shapley exactes, au plus 4 familles, arrondies à 0,1 au plus fort reste. Leur somme est exactement la note, et une famille à 0 n'a pas de contribution.

## Données manquantes

| Statut de la famille | Effet sur la note | Couverture |
|---|---|---|
| calculé | apporte β·valeur | évaluée |
| absent (a tourné, rien trouvé) | 0 | évaluée |
| non calculé (pas construit, filtré, différé par P) ou erreur | 0 : **ce n'est pas une preuve négative** | **inconnue**, comptée dans la borne haute (valeur maximale atteignable) |
| aucune Evidence (D02 aujourd'hui) | 0 | **hors chaîne** : ni dans la note, ni dans la borne haute |

## Éviter un volume excessif de dossiers

1. **Il faut deux familles.** B02 seul, B03 seul ou B04 seul ne font jamais de dossier.
2. **Le seuil est ancré** sur un cas déjà jugé suffisant : B02 0,75 + B03 0,6, la « piste média inventé » de B06.
3. **B04 est borné par la priorisation P.** Avec P, B04 ne tourne que sur 1 000 candidats par heure (budget expérimental). Les dossiers qui dépendent de B04 ne peuvent donc pas dépasser ce nombre.
4. **Mesuré**, sur les Evidence C04 de 12 heures certstream du 02/12, avec B02 et B03 seulement (B04 n'y est jamais calculé) : **2 à 14 dossiers par heure**, presque tous sans signal B01.
5. **Simulé, et seulement simulé :** si B04 trouvait son maximum partout, on atteindrait jusqu'à 75 000 dossiers par heure. Tout dépend donc de la sélectivité réelle de B04, qui n'est pas encore mesurée. S8 reste expérimental tant que B04 n'a pas tourné.

## Sortie et contrat T01

Le contrat **n'est pas modifié**. Avec `EIDOLON_S8=1`, la chaîne produit deux sorties.

**1. Une sortie structurée**, une ligne par candidat qui a au moins une famille > 0, dans `data/out/second_axe/AAAA-MM-JJ.jsonl.gz`. Ce fichier est écrit par `pipeline.ecrire`, de façon atomique et avant les alertes. Il est validé par `second_axe.erreurs()`, et retiré quand on repasse le même jour sans S8. Exemple de ligne :

```json
{"id_candidat": "cand:x.fr", "id_alerte": "alert:x.fr:score-c1.0.0", "jour_alerte": "2026-12-02", "version": "s8-0.1.0",
 "note": 58.0, "dossier": true, "seuil": 56.25, "familles": 2, "contributions": {"infra": 24.0, "contenu": 34.0},
 "valeurs": {"infra": 0.6, "contenu": 0.5}, "evaluees": ["b02", "infra", "contenu"], "inconnues": [],
 "hors_chaine": ["d02"], "borne_haute": 58.0}
```

L'interface peut **trier** sur `note`, **filtrer** sur `dossier` et **afficher** `contributions`, la couverture (`evaluees`, `inconnues`, `hors_chaine`) et `borne_haute`. La jointure avec les alertes se fait par `id_alerte` ou `id_candidat`. Le bilan du passage reçoit aussi `second_axe` : version, nombre de notes, nombre de dossiers.

**2. Un rappel lisible** : une phrase en fin d'`Alert.explication`, et `Alert.versions["second_axe"]`.

`indice_usurpation`, `alerte` et `contributions` restent ceux du score B06 : **S8 n'écrase rien**, et S7 et S8 coexistent pour un même candidat. Sans `EIDOLON_S8`, aucun fichier ni aucun champ n'est ajouté : c'est la baseline.

**À valider avec Paco et Kays :**

- la lecture de `second_axe/` par l'API, par exemple dans la fiche d'un domaine ou dans un filtre « dossiers S8 » ;
- plus tard, le passage éventuel de ce format dans le contrat (PR T01), sous la forme d'un champ facultatif `Alert.second_axe`.

```bash
EIDOLON_S8=1 make pipeline
.venv/bin/python -m pytest tests/test_second_axe.py
```
