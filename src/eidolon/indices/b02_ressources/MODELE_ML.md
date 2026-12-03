# Modèle n-grammes de B02 (`modele_ml.json`) : carte

**Ce qu'il prédit.** Le caractère médiatique d'un nom de domaine : ressemble-t-il à un nom de média de la CPPAP plutôt qu'à un nom quelconque ? **Ce n'est pas une probabilité de malveillance.** Le score n'est pas calibré.

| | |
|---|---|
| Version | `b02-ml-tfidf-0.1.0` · SHA-256 `c6a08a8a6e41fecc90a2005cd11b088c4fc4fb8441445d3a1fec5c056701e02a` · 63761 n-grammes · 1.65 Mo |
| Texte d'entrée | segments du label du domaine enregistrable (PSL), repliés (minuscules, sans accents), tirets → espaces, chiffres conservés |
| TF-IDF | `char_wb`, n-grammes 2 à 5, `min_df=2`, `sublinear_tf=True`, `lowercase=False`, norme L2, idf lissé |
| Régression logistique | `C=3.0` (choisi par AP de validation parmi 0,3 / 1 / 3 / 10), `class_weight=balanced`, `liblinear`, `max_iter=3000` |
| Seuil | **0.8799**. Seuil retenu sur la validation : 0,5 % des négatifs faibles sont retenus. Il n'a été choisi ni sur le test, ni sur RRN, ni sur CopyCop |
| Usage dans B02 | union avec les règles ; un nom retenu par le ML seul est toujours en force **faible** (valeur de 0,25 à 0,49, drapeau `ml_seul`) ; jamais en contexte commercial |
| Inférence | Python pur (`nom_media.score_ml`), sans scikit-learn. Parité vérifiée sur 250 noms, écart maximal 2.4e-07 (`modele_ml_parite.json`, test du dépôt) |
| Option | `charger_ressources(ml=False)`, `contexte["b02_ml"] = False` ou `EIDOLON_B02_ML=0` : règles seules, noté dans `details.versions_ressources`. Un modèle demandé mais absent est une erreur |

## Données d'entraînement

| Lot | n | Statut | Version et empreinte | Licence |
|---|---|---|---|---|
| CPPAP, domaines de médias | 2219 | positifs du caractère médiatique | 20261130T160807Z ; `media_domains.parquet` `7666525fd26f7dc5…` | Licence Ouverte v2.0, « Ministère de la Culture – CPPAP » |
| Afnic quotidien, octobre 2026 | 15000 | négatifs **faibles** (non vérifiés) | 31 fichiers, empreinte combinée `b39f56c252aa45b0…` | Afnic Open Data, mention de la source |
| certstream 2026-12-02 13h | 14999 | négatifs **faibles** | `0111c7bdcc00a651…` | journaux CT publics ; redistribution à confirmer (F02) |

- Les domaines et les labels CPPAP sont retirés des négatifs.
- Séparation par familles de noms (label sans chiffres, domaines d'un même média), 70/15/15, graine 20261202. Le TF-IDF est ajusté sur le train seulement. `jeu.parquet` : `84d0de486619d1f3…`.
- **Jamais en entraînement :** RRN, C01, CopyCop, PROPAGIA, Afnic de novembre, certstream 09–11h, heures réservées. Aucune appartenance à une liste n'est une feature.

**Procédure** (eidolon-lab) : `scripts/72_b02_ml.py` (jeu de données, comparaison de 4 modèles, export JSON, contrôle de parité). Versions : scikit-learn 1.5.2, numpy 2.5.5, Python 3.12.7.

## Résultats (test, familles jamais vues ; labels faibles)

- AP 0.5088, AUC 0.8506.
- Au seuil : rappel CPPAP 0.2853, avec 0.69% des négatifs faibles retenus.
- En union avec les règles : rappel CPPAP 0,297 → 0,378, avec +43 % de volume sur Afnic.

## Licence et diffusion

**Contenu.** Le fichier contient des fragments de 2 à 5 caractères (chacun présent dans au moins 2 domaines d'entraînement), leurs idf et leurs coefficients. Il ne contient **aucun nom de domaine complet**.

**Licence proposée.** Licence Ouverte v2.0, avec attribution CPPAP et Afnic. **À confirmer par F02 (Chiara)**, en particulier pour la part certstream.

## Limites

- **Biais thématique** : il reconnaît les sujets fréquents dans la CPPAP (foot, agriculture, finance).
- Sa précision est faible quand il retient un nom seul (Afnic : 3 noms « média » sur 60 dans l'échantillon annoté).
- Les négatifs sont présumés, non vérifiés.
- Le modèle est entraîné sur des noms surtout français.
