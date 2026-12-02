# B04 : réglage des seuils de l'indice de contenu

Script : [b04_seuils.py](b04_seuils.py). Indice : [src/eidolon/indices/contenu.py](../src/eidolon/indices/contenu.py), version 0.1.0.
Corpus : RSS des médias de référence (A08) au 2 décembre 2026, 3 832 titres, 66 médias, trois jours d'archive.
Modèle : `intfloat/multilingual-e5-base` (CPU, 8 fils : ~50 s pour encoder le corpus).

Aucune vérité terrain : RRN n'a plus de sites en ligne, la liste CopyCop n'est pas publiée. Les seuils sont
placés **par rapport aux médias légitimes**, qui servent de témoins. Les titres de presse ne sont pas
recopiés ici (corpus privé, 7 jours).

## Ce que montrent les médias légitimes

Chaque média de référence est traité comme un candidat, comparé aux autres (son domaine écarté).

| seuil sémantique | titres repris (tous médias) | part par média : médiane | 90e centile | max |
|---|---|---|---|---|
| 0.88 | 38.2% | 0.45 | 0.71 | 0.83 |
| 0.90 | 27.9% | 0.31 | 0.64 | 0.70 |
| 0.92 | 20.3% | 0.20 | 0.55 | 0.70 |
| 0.94 | 14.0% | 0.16 | 0.51 | 0.65 |
| 0.96 | 9.1% | 0.10 | 0.44 | 0.60 |

- Paires de titres au hasard (médias différents) : cosinus médian 0,751, 99e centile 0,836.
- Au-dessus de 0,90, les paires lues (échantillon par tranche) parlent du même événement ; entre 0,86 et 0,88,
  seulement du même thème.
- Copier-coller (graphèmes ≥ 0,90) : 3,4 % des titres, surtout des dépêches reprises telles quelles.

**Conséquence** : les médias se reprennent beaucoup entre eux (même actualité, dépêches AFP). Une paire seule
ne dit rien ; seule une part de titres repris **au-dessus de celle des médias légitimes** est un indice.

## Seuils retenus

| constante | valeur | pourquoi |
|---|---|---|
| `SEUIL_GRAPHEME` | 0,90 | copier-coller : titre identique à la ponctuation près |
| `SEUIL_SEMANTIQUE` | 0,92 | même événement ; retrouve 7 reformulations sur 9 (démo ci-dessous) |
| `PART_FAIBLE` | 0,55 | au-dessus de 9 médias légitimes sur 10 ; en dessous : « absent » |
| `PART_MOYENNE` | 0,75 | au-dessus de tous les médias légitimes mesurés (max 0,70) |
| `PART_FORTE` | 0,85 | la quasi-totalité du site reprend des articles récents |
| `TITRES_SITE_MIN` | 5 | en dessous, la part ne veut rien dire : « non calculé » |

## Contrôles

- **Sites de presse hors liste**, lus pour de vrai le 2 décembre (10 domaines) : 4 « absent », avec 14 % à 24 % de
  titres repris et des paires correctes (même événement) ; 6 « non calculé » (403 ou mur de cookies : jamais
  contourné). Deux sites sans rapport avec la presse : 0 titre repris.
- **Site fictif façon CopyCop** : 10 titres, dont 9 reformulés à la main à partir d'articles du corpus et 1 sans lien.
  Le plus proche voisin est toujours le bon article ou le même événement ; cosinus 0,897 à 0,975.
  Au seuil 0,92 : 7 sur 10 repris, part 0,70, force « faible ».

## Limites

- Une seule démo positive, écrite par nous : le rappel réel sur des sites CopyCop n'est pas mesuré.
- Trois jours de corpus ; à relancer après une semaine d'archivage (`python evaluation/b04_seuils.py`).
- Titres seulement (pas les chapôs) ; pas de traduction (reprise d'un article étranger) : reportée.
- Les grands sites de presse bloquent les robots : un faux site hébergé chez eux serait « non calculé ».
