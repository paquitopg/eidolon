# Qualité du référentiel CPPAP

Mesures sur la version du 30/11/2026 (voir [cppap.md](cppap.md)).

## Structure

- 26 796 lignes × 18 colonnes ; schéma identique à la version du 29/11.
- 0 doublon exact.
- `numero_cppap` : 26 682 valeurs, toutes uniques, à 7 chiffres (nouvelle nomenclature 2026). 114 manquants, tous « Non inscrit » et sans dates.
- Dates : 100 % au format ISO.

## Valeurs manquantes

| Colonne | Manquants |
|---|---|
| titre, type de presse, statut, régime dérogatoire | 0 |
| numéro CPPAP, AJL, dates d'échéance et de décision | 114 |
| département | 2 860 |
| forme juridique | 13 532 |
| URL du SPEL | 24 379 (dont 6 SPEL) |
| qualification | 25 394 |
| demande en cours | 26 138 |
| catégorie et sous-catégorie | 26 645 (aucun SPEL n'est catégorisé) |

## Cohérence

- 0 titre « Inscrit » avec une échéance passée.
- 6 titres « Non inscrit » avec une échéance future : anomalie conservée, non corrigée.
- Ancienneté de l'échéance des SPEL non inscrits : ≤ 1 an 324 · 1–2 ans 120 · 2–5 ans 300 · 5–10 ans 404 · > 10 ans 164.

## URL des services de presse en ligne

| Statut | Nombre |
|---|---|
| URL valide | 2 248 |
| URL valide après correction | 18 (17 schémas absents, 1 `https:/`) |
| Pas une URL (« Nom – Newsletter », « App' … ») | 151 |
| Absente | 6 |
| Invalide | 0 |

Signalements : 7 chemins significatifs (`actu.fr/la-vie-quercynoise`, `youtube.com/@…`), 1 domaine internationalisé (`çameditsport.com`), 1 suffixe privé (`eu.com`). 3 SPEL n'ont une URL que dans leur titre : elle n'est pas utilisée.

L'audit initial annonçait 2 411 « hôtes uniques ». Le nombre mesuré est de **2 263 hostnames** : l'écart vient vraisemblablement des 151 valeurs qui ne sont pas des URL (2 417 − 151 = 2 266 URL).

## Titres

| Type | `name` | `domain_like` | `url` |
|---|---|---|---|
| Imprimé | 24 356 | 17 | 0 |
| En ligne | 182 | 2 226 | 15 |

Quand le titre d'un SPEL est un nom de domaine, il est égal au hostname (sans `www.`) dans 2 208 cas sur 2 226.

## Doublons sémantiques

- 231 titres (après normalisation) apparaissent plusieurs fois, sur 502 enregistrements : surtout des réinscriptions successives de titres imprimés (70 clusters mêlent inscrits et non inscrits), et 3 titres à la fois imprimés et en ligne. Tous sont regroupés, rien n'est fusionné.
- 17 domaines portent plusieurs titres ; aucun titre n'a plusieurs domaines.

## Contrôles automatisés

81 tests (normalisation, URL, domaines internationalisés, vecteurs de test officiels de la Public Suffix List, conservation des lignes, absence de données personnelles, provenance, aucun label négatif, cohérence CSV/Parquet). Deux exécutions donnent des fichiers identiques au bit près.
