# Annotation de l'étage 2 : visuel et contenu

Protocole pour annoter à la main les indices visuel (B05) et contenu (B04) sur les pages archivées des faux sites et
des sites de comparaison. Outil : `evaluation/annotation_etage2.py`. Protocole général : [docs/evaluation-protocole.md](../docs/evaluation-protocole.md).

Il existe deux annotations différentes, à ne pas mélanger :

| | Question | Sert à | Outil |
|---|---|---|---|
| **C05** | « Ce site se présente-t-il comme un média sans en être un vrai ? » | estimer la **précision** sur les domaines ordinaires signalés | `annotation_c05.py` |
| **Étage 2** (ce document) | « Copie-t-il l'apparence d'un média réel ? Reprend-il ses articles ? » | **mesurer** ce que visuel (S7) et contenu (S7 et S8) ajoutent | `annotation_etage2.py`, `c03_etage2.py` |

## Pourquoi à la main

On ne peut pas calculer B05 ni B04 sur le passé : B05 n'est pas fusionné, la livraison n'a pas de captures d'écran, et
B04 compare au corpus RSS de 2026. Les valeurs annotées représentent donc ce qu'un indice **parfait** apporterait. C'est
une **borne haute**, à présenter comme telle : le poids appris suppose que B04 et B05 jugeront un jour comme un humain.

## Ce qu'on annote

`.venv/bin/python -I evaluation/annotation_etage2.py` → `data/evaluation/annotation_etage2/` (hors Git) :

- **une ligne par domaine**, celle de sa page active la plus riche (au moins 300 caractères, ni vide ni parking) ;
- **lot 1** (169 domaines : 94 faux sites RRN d'entraînement, 75 vrais médias CPPAP) : sert à **vérifier** le comportement des paramètres ;
- **lot 2** (255 domaines : RRN test, CopyCop, botte de foin CopyCop, CPPAP test) : sert à **mesurer**, une seule fois ;
- dans chaque lot, faux sites et sites ordinaires sont mélangés (graine fixe). L'étiquette, l'origine et les notes
  d'eidolon sont dans `cle.csv`, **à ne jamais ouvrir pendant l'annotation**.

## Les questions

| Colonne | Valeurs | Règle |
|---|---|---|
| `media_imite` | domaine du média réel, ou vide | le nom ou la page évoque-t-il un média réel précis ? |
| `url_media_imite_archive` | adresse Wayback | ce média, à la date de la page annotée |
| `visuel` | 0 / 0,5 / 1, vide | **seulement si `media_imite` est rempli**. 0 = aucune ressemblance ; 0,5 = nom ou logo repris, mise en page différente ; 1 = logo, couleurs et mise en page copiés |
| `contenu` | 0 / 0,5 / 1, vide | chercher 2 titres entre guillemets (puis traduits en anglais). 0 = articles originaux ou hors actualité ; 0,5 = reformulation probable d'un article d'un vrai média ; 1 = copie ou traduction quasi littérale. Vide si la page n'a pas d'articles |
| `preuve_contenu` | adresse | l'article source trouvé, s'il y en a un |
| `commentaire` | texte libre | toute hésitation |

Règles :

1. **Juger chaque critère seul**, jamais « propagande ou pas ». Un site propagandiste peut avoir visuel = 0 et contenu = 0.
2. Entre deux valeurs, prendre **la plus basse** et l'écrire dans `commentaire`.
3. N'ouvrir que les archives (Wayback), **jamais le site actuel** ; ne jamais remplir de formulaire.
4. Annoter le **lot 1 d'abord**.

## Accord entre annotateurs

- Les numéros 1 à 50 (dans le lot 1) sont annotés par A **et** B, chacun dans sa propre copie, sans regarder l'autre.
- On calcule le **kappa de Cohen pondéré** (l'échelle 0 / 0,5 / 1 est ordonnée), séparément pour visuel et contenu.
- Si le kappa est sous 0,6, on revoit les définitions sur les désaccords avant de continuer. Sinon, les désaccords
  sont arbitrés à deux et le reste est partagé (colonne `annotateur_prevu`).

Comptez environ 2 minutes par domaine : ~6 h pour le lot 1 (double annotation comprise), ~8 h pour le lot 2.

## Après l'annotation

1. Enregistrer le fichier rempli et arbitré sous `data/evaluation/annotation_etage2/annotations.csv` (colonnes
   `numero`, `visuel`, `contenu` au moins ; virgule ou point décimal).
2. `.venv/bin/python -I evaluation/c03_etage2.py` : décisions S7 (usurpation) et S8 (média inventé) sur le lot 1,
   avant et après visuel et contenu. Puis `--test`, une seule fois, pour le lot 2.

Les paramètres de S7 et S8 (β, seuils) **ne sont pas réglés** sur ces annotations, et c'est voulu :
- S7 : avec le visuel pour seul indice principal, l'indice plafonne à 70 ; l'alerte vient alors de la « preuve unique
  forte » (visuel ≥ 0,90), qui ne dépend d'aucun β ;
- S8 : les seuls négatifs du lot 1 avec une page sont des CPPAP, qui n'ont jamais de B02 : ils ne peuvent pas faire de
  dossier, donc un β réglé sur eux serait biaisé.

Le lot 1 dit si les paramètres posés a priori se comportent comme prévu ; le lot 2 le mesure. Le partage du budget
entre les files S7 et S8 est réglé à l'étage 1 ([c03_rappel.md](c03_rappel.md)).

## Limites connues

- **L'aveugle n'est pas parfait** : les annotateurs reconnaîtront souvent la propagande, et la date de la page
  (2022-2024 pour RRN, 2025 pour CPPAP et CopyCop) laisse deviner l'origine. Le signaler avec le chiffre.
- **Peu de négatifs avec une page** en entraînement : 75 CPPAP, qui sont des négatifs difficiles et non représentatifs
  (ils n'entrent jamais dans la chaîne). Aucun domaine Afnic d'entraînement n'a de page archivée.
- **Le visuel n'a de sens que pour les sites qui imitent une marque** (catégorie C01 « vraie marque sur extension
  exotique »). Pour les médias inventés et pour CopyCop, il reste vide.
