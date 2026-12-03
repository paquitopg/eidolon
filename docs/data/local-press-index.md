# Indice « commune + vocabulaire de presse » — interface d'évaluation (v0.1.0)

> **Document historique (état au 2/12).** Décrit la v0.1.0 de `cppap_lib.local_press_index`. Le produit utilise `src/eidolon/indices/commune_presse.py` (b02-0.2.0, lexique A04 v1 et stoplist) : voir [indice-commune-presse.md](../indice-commune-presse.md). Les chiffres du § 5 datent de la v0. Pour l'état actuel : [etat-projet.md](../etat-projet.md) et [TODO.md](../../TODO.md).

**Statut : piste de détection, jamais une preuve.** De vrais journaux locaux portent ce type de nom : sur les 2 222 domaines de médias CPPAP, 160 déclenchent l'indice (voir §5).

## 1. Objet
Repérer les domaines dont le nom combine un **nom de lieu français** (COG Insee 2026) et un **mot de presse** (`lejournaldemontreuil`, `info-chalon`), comme les faux sites de presse locale de la campagne CopyCop. L'indice sert à **prioriser** l'examen d'un analyste, en complément de l'indice 1 (ressemblance avec un média précis).

## 2. Interface
```python
from cppap_lib.local_press_index import load_resources, assess_domain
res = load_resources(lexicon="seed" | "data/interim/lexicon/press_lexicon_v1.csv",
                     geo_stoplist=None | "data/interim/lexicon/geo_stoplist_v1.csv")
r = assess_domain("montreuil-infos.com", res)   # dict plat, sans réseau, ~0,04 ms
```
Entrée : un nom de domaine, un hostname ou une URL (ASCII, punycode ou Unicode).

| Champ | Sens |
|---|---|
| `registrable_domain`, `label`, `label_compact` | domaine (PSL figée), label sans suffixe, forme compacte analysée |
| `signal` | `True` si un lieu **et** un mot de presse sont trouvés sans chevauchement |
| `signal_strength` | `none` · `weak` · `medium` (jamais « malveillant ») |
| `pattern` | `place+press`, `press+place`, `place_only`, `press_only`, `none` |
| `place_match`, `place_geo_ids`, `place_geo_types`, `place_n_entities`, `place_is_current` | lieu trouvé et entités COG correspondantes |
| `press_match` | mot de presse trouvé |
| `coverage` | part du label couverte par lieu + mot de presse |
| `flags` | `place_half_anchored`, `short_place`, `homonym_place`, `historic_place_only`, `place_is_department_or_region`, `known_media_domain`, `no_registrable_domain`, `unparseable` |
| `known_media_domain` | le domaine est un média CPPAP connu (référence de domaine) |
| `evidence` | phrase lisible par l'analyste |
| `index_version`, `lexicon_version`, `geo_version`, `disclaimer` | traçabilité |

`medium` exige : lieu ≥ 6 caractères, ancré des deux côtés, couverture ≥ 60 %, pas de lieu court.

## 3. Méthode (v0)
1. Domaine → domaine enregistrable (PSL) → label → pliage (minuscules, sans accents), découpage aux tirets.
2. **Points d'ancrage** : bords du label, tirets, puis, par propagation, les mots de presse qui touchent un ancrage, et les mots-outils (`l'`, `d'`, `de`, `la`, `du`…) qui commencent sur un ancrage.
3. **Lieu** : la plus longue variante COG (≥ 4 caractères, hors liste d'exclusion) dont les deux bords sont ancrés. Avec un seul bord ancré, elle n'est retenue que si l'autre côté laisse un fragment d'au moins 5 lettres ; elle est alors marquée `place_half_anchored`.
4. **Mot de presse** : le plus long terme du lexique qui ne chevauche pas le lieu.
5. Aucune correspondance à cheval sur un tiret, sauf sur des segments entiers (`saint-etienne`).

Exemples de rejets voulus : `arles` dans `revuecharles`, `lama` dans `lejournaldelamaison`, `rances` dans `news-assurances`, `pact` dans `gap-actu`.

## 4. Évaluation
```bash
.venv/bin/python -I scripts/14_eval_local_press_index.py --builtin cppap
.venv/bin/python -I scripts/14_eval_local_press_index.py --input 20261201_CREA_fr.txt --set afnic_2026-12-01
```
- Les lots acceptés sont : listes Afnic (`.txt`, un nom par ligne), CSV ou Parquet (`--domain-col`). **Aucune acquisition** : les fichiers Afnic et certstream viennent du S3 de l'équipe.
- Les sorties vont dans `data/interim/local_press_index/<run_id>/` : `results.{csv,parquet}` et `summary.json` (taux de déclenchement par lot, motifs, drapeaux, lieux et mots les plus fréquents).
- **Aucune précision n'est calculée sans vérité terrain.** Les mesures prévues :
  - taux de déclenchement sur les **médias connus** (CPPAP) : les fausses alertes qu'on aurait sans exclusion des médias connus ;
  - taux de déclenchement et **volume d'alertes par jour** sur les nouveaux domaines (Afnic quotidien, certstream) ;
  - rappel sur des positifs « presse locale », quand on en aura (liste CopyCop demandée à VIGINUM ; domaines RRN catégorisés).

## 5. Premier résultat (lexique a priori v0, sans liste d'exclusion)
Sur les 2 222 domaines de médias CPPAP :

| Mesure | Valeur |
|---|---|
| Signal | **160 (7,2 %)** |
| dont `medium` | 76 : vrais médias locaux (`angersinfo.fr`, `charentelibre.fr`, `gazettemoselle.fr`, `honfleur-infos.com`…) ; 28 sur un département ou une région |
| dont `weak` | 84, dont 47 ancrés d'un seul côté. On y trouve encore des coïncidences (`sance`, `laires`, `vence`) et des communes qui sont aussi des mots (`ecole`, `brain`, `baby`, `ville`) |
| Motifs | 1 209 sans rien, 552 mot de presse seul, 301 lieu seul |

Lecture : 3,4 % des vrais médias reçoivent un signal `medium`. Exclure les médias connus (`known_media_domain`) supprime ces alertes en production, mais **un vrai média absent de la CPPAP déclenchera l'indice de la même façon**. D'où le statut de piste.

## 6. Limites et suite
- Pas de dictionnaire du français : les labels collés restent ambigus. Une liste de mots ouverte (par exemple Lexique 3) affinerait la segmentation ; licence à vérifier.
- Liste d'exclusion des communes-mots (`union`, `ecole`, `grand`…) : elle viendra de l'annotation (`geo_stoplist_v1.csv`).
- Lexique : remplacer `seed-v0` par `press_lexicon_v1` après annotation.
- Homonymes (Saint-Sauveur : 13 entités) : l'indice ne cherche pas à savoir de quelle commune il s'agit.
- Performance : environ 0,04 ms par domaine (≈ 40 s pour un million de domaines). Compatible avec le flux certstream après le filtrage de l'étage 1.
