# Guide d'annotation — lexique journalistique v1

> **Document historique (état au 2/12).** L'annotation A04 est faite, mais pas selon ce guide : annotation de Chiara assistée par IA, retenue avec Arthur, kappa non calculé. Le lexique v1 est dans `src/eidolon/reference/lexique_presse_v1.csv` et `stoplist_lieux_v1.csv`. Pour l'état actuel : [etat-projet.md](../etat-projet.md) et [TODO.md](../../TODO.md).

Fichier : `data/interim/lexicon/press_lexicon_annotation_v1.csv` (400 items : 300 mots, 100 bigrammes, tirés des titres CPPAP).
Deux annotateurs, **indépendamment** : chacun remplit sa colonne (`annotator_1_category` ou `annotator_2_category`) sans regarder l'autre. Durée estimée : 45 à 60 min par personne.

## Question à se poser
« Dans un **nom de média**, ce mot sert-il à dire que c'est de la presse ? »

## Catégories (une seule par item)

| Code | Définition | Exemples |
|---|---|---|
| `press_genre` | Mot qui désigne un média, un format ou une périodicité de presse | journal, gazette, écho, hebdo, mag, infos, actu, lettre, revue, quotidien, courrier, mensuel, édition |
| `place` | Nom de lieu ou adjectif de lieu | paris, loire, bretagne, normandie, nord, sud, france, francaise |
| `organisation` | Type d'émetteur, institution, mouvement | cfdt, cgt, union, syndicat, paroisse, association, chambre |
| `topic` | Thème éditorial | santé, droit, histoire, école, sport, immobilier, agriculture |
| `generic` | Mot vide de sens propre dans un titre | nouvelle, grand, vie, nous, petit |
| `other` | Aucune des catégories précédentes | |
| `unsure` | Impossible de trancher : expliquer dans `notes` | |

## Règles
1. Se fier aux **exemples** de la colonne `examples` (vrais titres CPPAP), pas à son intuition seule.
2. Un mot peut être un nom de commune (`is_geo_name = True`) **et** un mot courant (`union`, `ecole`). Coder son **sens dominant dans les titres**. Si le sens dominant n'est pas un lieu, le terme rejoindra la liste des communes à ignorer dans l'indice.
3. Bigrammes : coder le bigramme entier. `le journal`, `la lettre` → `press_genre` ; `bulletin de` → `press_genre`.
4. Ne jamais s'aider de domaines suspects ou des positifs du benchmark.

## Après annotation
`.venv/bin/python -I scripts/13_lexicon_agreement.py` calcule l'accord (kappa de Cohen, global et par catégorie) et liste les désaccords à arbitrer. Il produit ensuite :
- `press_lexicon_v1.csv` : items `press_genre` retenus par les deux annotateurs, ou après arbitrage (`adjudicated_category`) ;
- `geo_stoplist_v1.csv` : noms de lieux du COG dont le sens dominant dans les titres n'est pas un lieu.

Seuil indicatif : kappa ≥ 0,7. En dessous, revoir les définitions avant d'utiliser le lexique.
