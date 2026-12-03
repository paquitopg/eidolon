# Protocole d'évaluation

Comment mesurer eidolon sans se tromper soi-même : quelles données servent à régler, lesquelles servent à mesurer, et ce qu'on a le droit d'annoncer. À relire par Data science (C03, B06) avant de figer un chiffre.

> **Mise à jour du 3/12 au soir.** Les faits ci-dessous ont été recalés sur `main` (versions, registre). Trois points de méthode restent **à trancher par Data science** : voir § 9. Aucun chiffre de rappel du produit (C03) n'existe encore.

## 1. Ce qu'on évalue

L'unité est **un domaine, le jour où eidolon le voit** (liste Afnic du jour, ou premier certificat). La question : parmi tous les domaines d'un jour, les faux sites connus ressortent-ils en tête ?

Deux étages, à ne pas confondre :

| Étage | Quand | Ce qu'on observe | Indices |
|---|---|---|---|
| **1. Naissance** | jour 0, site souvent vide | nom, certificat, registrar | B01 nom, B02 commune + presse, B03 infrastructure |
| **2. Activation** | quand le site publie | contenu, apparence, liens techniques | B04 contenu, B05 visuel, identifiants de suivi |

Le banc d'essai A07b (`evaluation/rejeu.py`) ne mesure que **l'étage 1**. L'étage 2 se mesure sur des pages archivées (`evaluation/collecte_wayback.py`).

## 2. Les étiquettes disponibles

| Type | Données | Statut |
|---|---|---|
| **Faux sites** | RRN (VIGINUM, 637 dans `NDD_RRN.csv`, catégories C01 ; 648 avec les 11 domaines vus seulement dans le bundle STIX, base du rejeu crt.sh), CopyCop (PROPAGIA, 84 ; liste Insikt ~141 à extraire ; [indice-nom.md](indice-nom.md) et [indice-commune-presse.md](indice-commune-presse.md) comptent 102 sites et 37 « miroirs » : cette liste n'est ni dans le dépôt, ni sur le S3 public, et PROPAGIA compte exactement 84 sites (vérifié le 3/12 sur les sources et les noms d'hôte) ; origine à documenter par la responsable de B01 et B02 avant de citer ces chiffres) | vérifiés par la source |
| **Vrais sites difficiles** | médias français hors CPPAP (A06, ~77 avec site selon la collecte d'Arthur ; **`medias_etrangers.csv` n'a que son en-tête dans le dépôt**), institutions (A05, 87 domaines) | vrais, et ressemblants : les meilleurs négatifs |
| **Médias de référence** | CPPAP (échantillon de 200, pages Wayback) | légitimes mais **non vérifiés comme négatifs** (un domaine peut avoir été repris) : à signaler avec tout chiffre |
| **Non étiquetés** | les autres domaines Afnic et certstream des mêmes jours (la « botte de foin ») | **présumés** ordinaires, jamais vérifiés : à ne pas appeler « négatifs » |
| **Relus à la main** | échantillon des premiers de chaque jour (C05) | seule estimation fiable de la précision |

## 3. Cinq règles

1. **Séparer par campagne et par date, jamais au hasard.** Les sites d'une campagne se ressemblent (mêmes mots, même registrar, articles recopiés entre eux) : un découpage au hasard met des jumeaux des deux côtés.
2. **Régler sur le passé, mesurer sur la suite.**
3. **Le test le plus parlant est une autre campagne** : régler sur RRN, mesurer sur CopyCop (autre époque, autre langue, autre extension).
4. **Faux sites et non étiquetés viennent des mêmes sources et des mêmes jours** (botte de foin du même jour). Sinon le modèle apprend « .fr contre .com » ou « 2025 contre 2026 ».
5. **Tout ce qui a servi à construire un indice est exclu du test de cet indice** (registre ci-dessous). Un test se regarde **une seule fois**, à la fin.

## 4. Registre « qui a vu quoi »

| Donnée | A servi à | Conséquence |
|---|---|---|
| RRN 2022 | régler B03 (`evaluation/b03_reglage.py`) | entraînement seulement |
| RRN 2023-2025 | justifier la règle « infra = indice d'appoint » du score v0.8.0 (toujours en vigueur en v0.9.0) | fuite légère à signaler |
| RRN 2023 | choisir le seuil du score (partie validation) | ne compte pas dans le chiffre annoncé : seuls RRN 2024-2025 et CopyCop mesurent |
| Afnic octobre 2026, certstream 2/12 13 h | négatifs faibles de la partie apprentissage de B02 | exclus de toute mesure |
| Extrait de CopyCop | écrire les affixes de B01 (`indices/nom.py`) | CopyCop ne teste pas cette règle de façon indépendante |
| PROPAGIA (vue d'ensemble) | repérer le signal registrar (73/84 chez deux registrars) | CopyCop ne teste pas ce signal : le valider sur la liste Insikt hors PROPAGIA |
| Lexique de B02 (`hexagone`, `patriote`…) | **à confirmer** avec sa responsable | réserve sur le chiffre CopyCop de B02 |
| Titres des médias de référence (corpus RSS, 2/12) | régler les seuils de B04 ([b04_seuils.md](../evaluation/b04_seuils.md)) | aucune donnée de faux site ; B04 reste mesurable sur RRN et CopyCop |
| Phishpedia (Logo2K+, 277 marques) | poids du modèle siamois de B05, seuils posés a priori ([indice-visuel.md](indice-visuel.md)) | pas de calibrage sur nos données ; aucune fuite de nos jeux de test |
| Cas fictifs lisibles | paramètres du score par corroboration (plafond 0,7, β, seuils 75 et 0,90) | posés a priori, rien de réglé sur RRN ou CopyCop |
| certstream 2/12 (00 h à 02 h) | audit qui motive le score par corroboration ([score.md](score.md)) | heures à exclure d'une mesure de bruit comparant V0 et la corroboration |
| certstream 2/12 (14 h, puis 23 h dans la PR #88) | mesure de volume C04 ([c04_volume.md](../evaluation/c04_volume.md)) | mesure, pas réglage ; l'heure 20 h est réservée (jamais ouverte) |
| RRN jusqu'au 31/08/2024, Afnic novembre 2026 | régler le partage du budget de l'analyste entre les files S7 et S8 (C03, `evaluation/c03_rappel.py`) | entraînement seulement |
| test_rrn, test_copycop | vus une première fois le 3/12 avec le score V0 (variante « nom + commune + presse », abandonnée pour l'architecture S7/S8), puis une seconde fois avec S7/S8, part figée sur l'entraînement avant | fuite légère : deux regards au lieu d'un, à dire avec le chiffre ; plus aucun autre |
| Botte de foin CopyCop | journées de référence pour classer RRN 2024-2025 (C03), sans rien régler | reste un jeu de test |
| Pages archivées du lot 1 (`evaluation/annotation_etage2.py`) | régler visuel et contenu (valeurs annotées à la main) | entraînement seulement ; le lot 2 mesure |

À compléter à chaque nouvelle règle ou nouveau réglage.

## 5. Le découpage

| Partie | Faux sites | Autres domaines | Usage |
|---|---|---|---|
| **entrainement** | RRN jusqu'au 31/08/2024 (2022, 2023, début 2024 : 533) | journées Afnic novembre 2026 | régler les poids, validation croisée groupée par jour |
| **test_rrn** | RRN à partir du 01/09/2024 (104) | journées de la botte CopyCop, comme référence | « eidolon suit-il une campagne qui évolue ? » |
| **test_copycop** | CopyCop (hors domaines réenregistrés) | botte de foin des mêmes jours (2025) | « eidolon repère-t-il une campagne inconnue ? » |

Découpage C03 du 3/12 (`evaluation/c03_rappel.py`), qui remplace la colonne `partie` de la livraison. Il mesure les deux axes de l'architecture : **S7** (usurpation, `score/regles_corroboration.py`) et **S8** (média inventé, `score/second_axe.py`). À la naissance, S7 classe par `nom` et S8 par commune + presse : le seul paramètre réglé est le partage du budget de l'analyste entre les deux files. RRN 2022 seul (~350 faux sites, `nom` et commune + presse presque muets) ne suffisait pas à régler. La partie **validation** (RRN 2023) disparaît : elle passe en entraînement et la validation croisée **groupée par jour** la remplace. La coupure reste chronologique (régler sur le passé, mesurer sur la suite). L'infrastructure est exclue du réglage : elle ne s'allume que sur RRN 2022, qui a réglé B03, et vaut 0 ailleurs dans le rejeu (pas de certificats dans le fichier Afnic, pas de rafales après 2022). Biais connu : RRN 2022 est surtout fait de slogans allemands vus par l'infrastructure, CopyCop de médias génériques français vus par le vocabulaire. Un poids appris sur l'un peut mal se transposer : le dire avec le chiffre.

Jeu de domaines prêt à l'emploi : `python evaluation/jeu_score.py` → `data/evaluation/jeu_score/jeu_score.csv` (une ligne par domaine : valeurs des indices, étiquette, partie).

## 6. Les mesures

- **Rappel à budget** : nombre de faux sites parmi les *k* premiers domaines de chaque jour (k = 10, 25, 50). Il ne dépend d'aucun seuil arbitraire et correspond au travail réel de l'analyste. Exemple (CopyCop, score v0.8.0, mesure antérieure à la v0.9.0 actuelle) : un faux site est en médiane au 45ᵉ rang sur ~2 300 domaines de sa journée.
- **Fausses alertes sur les vrais sites difficiles** (A06) : combien de vrais petits médias passent devant les faux sites.
- **Précision** : uniquement par relecture manuelle (C05).
- **Toujours une fourchette** : 57/72, c'est 68 % à 87 % (intervalle de Wilson à 95 %).

## 7. Le contenu (étage 2)

Mêmes règles, avec deux points en plus :

- séparer **par site**, jamais par article (8 160 paires d'articles quasi identiques entre sites CopyCop) ;
- comparer à **format et période égaux** : PROPAGIA (2025, texte complet) contre RSS (2026, titre + chapô) mélange la période et le format. Les pages archivées de vrais médias aux mêmes dates (Wayback Machine) corrigent ce biais.

Observations sur PROPAGIA, à présenter comme une analyse de la campagne et non comme un chiffre de rappel : articles recopiés entre sites, réponses d'IA publiées telles quelles (« Je suis désolé, mais je ne peux pas générer ce contenu… »), pics de publication simultanés. Exemple de mise en sommeil : `agorahexagone.fr` est un WordPress vide le 23/02/2025 (« Hello world! ») et publie de la propagande le 05/11/2025.

## 8. Ce qu'on annonce

> « En rejouant les journées où sont nés les faux sites, eidolon place X % des sites CopyCop parmi les k premiers domaines de leur journée (fourchette …), pour k domaines lus par jour ; sur RRN 2024-2025, Y %. »

Toujours préciser : étage 1 seulement, fourchette, et les réserves du registre.

## 9. À trancher par Data science (relevé le 3/12)

Ces points sont relevés en relisant `main`. Ils ne sont pas tranchés ici.

1. **Rôle de RRN 2023.** Le § 5, `evaluation/jeu_score.py` et la règle du [README de `evaluation/`](../evaluation/README.md) en font la partie « validation » qui choisit le seuil. Mais la ligne `rejeu.py` du même README (« 2022 réglage / 2023-2025 test ») et [TODO.md](../TODO.md) (« mesure du rappel sur 2023-2025 seulement ») le comptent encore dans la mesure. Il faut confirmer la règle et aligner ces deux mentions : le chiffre C03 en dépend.
2. **« Négatifs faibles » tirés d'Afnic et de certstream** (registre, ligne B02). CLAUDE.md interdit de traiter Afnic comme une population bénigne. Il faut dire comment B02 s'en sert (non étiquetés, apprentissage positif et non étiqueté ?) et le formuler ainsi.
3. **Jeu de contenu (`pages.jsonl`, PR #67).** La revue de code a confirmé qu'un domaine de test CopyCop recréé dans Afnic en 2026 peut être rangé en entraînement, avec l'étiquette 0. Elle a aussi confirmé que des pages Wayback en échec ne sont jamais retentées, et que l'extraction perd du texte après des balises vides. Ne tirer aucun chiffre de contenu de ce jeu avant correction.
