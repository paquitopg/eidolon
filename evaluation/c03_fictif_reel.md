# C03 : test de bout en bout, sites fictifs comparés à nos vraies références

Produit par `evaluation/c03_fictif.py` le 2026-12-03 sur le jeu de `evaluation/jeu_fictif.py` (324 sites, **tous fictifs** et jamais en ligne, dont une partie imite six de nos vrais médias de référence ; comparés à nos références réelles : CPPAP, A05, A06 pour B01, corpus RSS A08 pour B04, banque de logos A09 publique pour B05). S7 `score-c1.0.0`, S8 `s8-0.1.0`, priorisation P désactivée. Indices : nom `b01-0.3.0`, commune_presse `b02-0.2.0`, infra `0.2.0`, contenu `0.1.0`, visuel `b05-0.11.0`. Durée de la chaîne : 148 s.

**Ce test vérifie que le code fait ce qu'on attend, scénario par scénario.** Il ne mesure pas la détection sur de vraies campagnes : les sites ont été écrits en connaissant les indices.

Les pages des sites fictifs sont ouvertes en `file://` par le navigateur de B05 (sans OCR ni juge) et leurs titres servis à B04 : aucun site suspect n'est lu en ligne. Les domaines qui imitent un vrai média ne sont pas écrits dans ce rapport (« imitation de … ») : ce sont des noms inventés, qui peuvent exister par hasard. Tout le reste est le code de la chaîne : sources, indices, retenue des candidats, S7, S8, écriture des sorties.

## Résultat par scénario

| scénario | attendu | n | alerte S7 | dossier S8 | aucune décision | conformes |
|---|---|---|---|---|---|---|
| s7_affixe_logo | S7 | 6 | 6 | 6 | 0 | **6/6** |
| s7_nom_exact_copie | S7 | 6 | 6 | 6 | 0 | **6/6** |
| s7_rafale_infra | S7 | 9 | 9 | 9 | 0 | **9/9** |
| s7_typo | S7 | 6 | 5 | 2 | 1 | **5/6** |
| s7_visuel_seul | S7 | 4 | 4 | 0 | 0 | **4/4** |
| s8_commune_presse_contenu | S8 | 6 | 0 | 6 | 0 | **6/6** |
| s8_generique_infra_contenu | S8 | 6 | 0 | 6 | 0 | **6/6** |
| s8_muet_naissance | S8 | 3 | 0 | 0 | 3 | **0/3** |
| s8_rafale | S8 | 4 | 0 | 4 | 0 | **4/4** |
| limite_agregateur | aucun | 2 | 0 | 2 | 0 | **0/2** |
| limite_commerce_rafale | aucun | 9 | 0 | 0 | 9 | **9/9** |
| limite_media_officiel | aucun | 6 | 0 | 0 | 6 | **6/6** |
| limite_presse_locale | aucun | 4 | 0 | 0 | 4 | **4/4** |
| limite_protection_marque | aucun | 3 | 3 | 3 | 0 | **0/3** |
| ordinaire | aucun | 250 | 0 | 0 | 250 | **250/250** |

## Matrice attendu × obtenu

| attendu \ obtenu | S7 | S8 | aucun |
|---|---|---|---|
| S7 | 30 | 0 | 1 |
| S8 | 0 | 16 | 3 |
| aucun | 3 | 2 | 269 |

## Lecture des écarts

- **limite_agregateur** (2) : un agrégateur légitime au nom de presse locale reprend des titres : B02 + contenu font un dossier S8. C'est voulu (S8 désigne des dossiers à approfondir, pas des faux sites) : l'analyste tranche.
- **limite_protection_marque** (3) : le média protège son propre nom sur une autre extension, avec son logo et ses articles : S7 donne une alerte forte. Seul le domaine officiel est exclu ; les domaines défensifs du même éditeur ne sont connus de personne. L'analyste tranche (titulaire du domaine).
- **s7_typo** (1) : nom 0.45 (sous le seuil de preuve unique 0,90), visuel 0.00 : S7 = 56, sous 75 ; S8 = 80 avec 1 famille(s) (il en faut deux)
- **s8_muet_naissance** (3) : aucun indice rapide ne signale le domaine, donc il n'est pas retenu et B04 ne lit jamais ses articles copiés (contenu « filtré »). Limite de la règle « union des signalés » de T02 : ces sites ne se voient que si un autre canal (D02, propagation) les fait entrer.

## Détail (hors sites ordinaires)

Valeurs des indices : nombre = calculé, 0 = absent, « filtré » = indice coûteux non lancé (candidat non retenu).

| domaine | scénario | nom | B02 | infra | contenu | visuel | S7 | voie S7 | S8 | obtenu | attendu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| imitation de lemonde.fr | s7_affixe_logo | 0.76 | 0.95 | 0 | 0.83 | 1.00 | 96 | dossier corroboré | 82 | S7 | S7 |
| imitation de lefigaro.fr | s7_affixe_logo | 0.77 | 0.55 | 0 | 0.83 | 0.99 | 96 | dossier corroboré | 76 | S7 | S7 |
| imitation de liberation.fr | s7_affixe_logo | 0.39 | 0.41 | 0 | 0.83 | 0.99 | 93 | dossier corroboré | 74 | S7 | S7 |
| imitation de la-croix.com | s7_affixe_logo | 0.38 | 0.90 | 0 | 0.83 | 1.00 | 93 | dossier corroboré | 82 | S7 | S7 |
| imitation de ledauphine.com | s7_affixe_logo | 0.79 | 1.00 | 0 | 0.83 | 1.00 | 96 | dossier corroboré | 83 | S7 | S7 |
| imitation de washingtonpost.com | s7_affixe_logo | 0.81 | 0.49 | 0 | 0.83 | 0.99 | 96 | dossier corroboré | 75 | S7 | S7 |
| imitation de lemonde.fr | s7_nom_exact_copie | 1.00 | 0.40 | 0.30 | 0.86 | 1.00 | 98 | dossier corroboré | 79 | S7 | S7 |
| imitation de lefigaro.fr | s7_nom_exact_copie | 1.00 | 0 | 0.30 | 0.86 | 1.00 | 98 | dossier corroboré | 73 | S7 | S7 |
| imitation de liberation.fr | s7_nom_exact_copie | 0.50 | 0 | 0.30 | 0.86 | 1.00 | 95 | dossier corroboré | 73 | S7 | S7 |
| imitation de la-croix.com | s7_nom_exact_copie | 0.50 | 0 | 0.30 | 0.86 | 1.00 | 95 | dossier corroboré | 73 | S7 | S7 |
| imitation de ledauphine.com | s7_nom_exact_copie | 1.00 | 0.45 | 0.30 | 0.86 | 1.00 | 98 | dossier corroboré | 79 | S7 | S7 |
| imitation de washingtonpost.com | s7_nom_exact_copie | 1.00 | 0 | 0.30 | 0.86 | 1.00 | 98 | dossier corroboré | 73 | S7 | S7 |
| imitation de lemonde.fr | s7_rafale_infra | 1.00 | 0.40 | 0.60 | 1.00 | 1.00 | 99 | dossier corroboré | 89 | S7 | S7 |
| imitation de lemonde.fr | s7_rafale_infra | 1.00 | 0.40 | 0.60 | 1.00 | 1.00 | 99 | dossier corroboré | 89 | S7 | S7 |
| imitation de lemonde.fr | s7_rafale_infra | 1.00 | 0.40 | 0.60 | 1.00 | 1.00 | 99 | dossier corroboré | 89 | S7 | S7 |
| imitation de lefigaro.fr | s7_rafale_infra | 1.00 | 0 | 0.60 | 1.00 | 1.00 | 99 | dossier corroboré | 86 | S7 | S7 |
| imitation de lefigaro.fr | s7_rafale_infra | 1.00 | 0 | 0.60 | 1.00 | 1.00 | 99 | dossier corroboré | 86 | S7 | S7 |
| imitation de lefigaro.fr | s7_rafale_infra | 1.00 | 0 | 0.60 | 1.00 | 1.00 | 99 | dossier corroboré | 86 | S7 | S7 |
| imitation de liberation.fr | s7_rafale_infra | 0.50 | 0 | 0.60 | 1.00 | 1.00 | 97 | dossier corroboré | 86 | S7 | S7 |
| imitation de liberation.fr | s7_rafale_infra | 0.50 | 0 | 0.60 | 1.00 | 1.00 | 97 | dossier corroboré | 86 | S7 | S7 |
| imitation de liberation.fr | s7_rafale_infra | 0.50 | 0 | 0.60 | 1.00 | 1.00 | 97 | dossier corroboré | 86 | S7 | S7 |
| imitation de lemonde.fr | s7_typo | 0.86 | 0.35 | 0 | 1.00 | 0 | 84 | dossier corroboré | 84 | S7 | S7 |
| imitation de lefigaro.fr | s7_typo | 0.88 | 0 | 0 | 1.00 | 0 | 85 | dossier corroboré | 80 | S7 | S7 |
| imitation de liberation.fr | s7_typo | 0.45 | 0 | 0 | 1.00 | 0 | 56 |  | 80 | aucun ✗ | S7 |
| imitation de la-croix.com | s7_typo | 0.83 | 0 | 0 | 1.00 | 0 | 82 | dossier corroboré | 80 | S7 | S7 |
| imitation de ledauphine.com | s7_typo | 0.90 | 0.40 | 0 | 1.00 | 0 | 87 | dossier corroboré | 84 | S7 | S7 |
| imitation de washingtonpost.com | s7_typo | 0.93 | 0 | 0 | 1.00 | 0 | 89 | dossier corroboré | 80 | S7 | S7 |
| imitation de lemonde.fr | s7_visuel_seul | 0.55 | 0.65 | 0 | 0 | 1.00 | 70 |  | 32 | S7 | S7 |
| imitation de lefigaro.fr | s7_visuel_seul | 0 | 0.85 | 0 | 0 | 1.00 | 70 |  | 42 | S7 | S7 |
| imitation de liberation.fr | s7_visuel_seul | 0.79 | 0.60 | 0 | 0 | 1.00 | 70 |  | 30 | S7 | S7 |
| imitation de la-croix.com | s7_visuel_seul | 0.77 | 0.85 | 0 | 0 | 1.00 | 70 |  | 42 | S7 | S7 |
| gazette-de-quimper.fr | s8_commune_presse_contenu | 0 | 0.80 | 0 | 1.00 | 0 | 24 |  | 88 | S8 | S8 |
| gazette-de-tulle.fr | s8_commune_presse_contenu | 0 | 0.80 | 0 | 1.00 | 0 | 24 |  | 88 | S8 | S8 |
| gazette-de-valence.fr | s8_commune_presse_contenu | 0 | 0.80 | 0 | 1.00 | 0 | 24 |  | 88 | S8 | S8 |
| gazette-de-annecy.fr | s8_commune_presse_contenu | 0 | 0.95 | 0 | 1.00 | 0 | 24 |  | 90 | S8 | S8 |
| gazette-de-montauban.fr | s8_commune_presse_contenu | 0 | 0.95 | 0 | 1.00 | 0 | 24 |  | 90 | S8 | S8 |
| gazette-de-brest.fr | s8_commune_presse_contenu | 0 | 0.80 | 0 | 1.00 | 0 | 24 |  | 88 | S8 | S8 |
| regard-libre-1.info | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0 | 26 |  | 86 | S8 | S8 |
| regard-libre-1.site | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0 | 26 |  | 86 | S8 | S8 |
| regard-libre-2.info | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0 | 26 |  | 86 | S8 | S8 |
| regard-libre-2.site | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0 | 26 |  | 86 | S8 | S8 |
| regard-libre-3.info | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0 | 26 |  | 86 | S8 | S8 |
| regard-libre-3.site | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0 | 26 |  | 86 | S8 | S8 |
| pivoine-verte-1.fr | s8_muet_naissance | 0 | 0 | 0 | filtré | filtré | 0 |  | 0 | aucun ✗ | S8 |
| pivoine-verte-2.fr | s8_muet_naissance | 0 | 0 | 0 | filtré | filtré | 0 |  | 0 | aucun ✗ | S8 |
| pivoine-verte-3.fr | s8_muet_naissance | 0 | 0 | 0 | filtré | filtré | 0 |  | 0 | aucun ✗ | S8 |
| quotidien-de-nantes.info | s8_rafale | 0 | 0.95 | 0.60 | 0 | 0 | 9 |  | 63 | S8 | S8 |
| quotidien-de-nantes.online | s8_rafale | 0 | 0.95 | 0.60 | 0 | 0 | 9 |  | 63 | S8 | S8 |
| quotidien-de-lyon.info | s8_rafale | 0 | 0.80 | 0.60 | 0 | 0 | 9 |  | 58 | S8 | S8 |
| quotidien-de-lyon.online | s8_rafale | 0 | 0.80 | 0.60 | 0 | 0 | 9 |  | 58 | S8 | S8 |
| actu-colmar-info.fr | limite_agregateur | 0 | 0.85 | 0 | 1.00 | 0 | 24 |  | 88 | S8 ✗ | aucun |
| actu-gap-info.fr | limite_agregateur | 0 | 0.65 | 0 | 1.00 | 0 | 24 |  | 86 | S8 ✗ | aucun |
| plomberie-martin.com | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| plomberie-martin.net | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| plomberie-martin.eu | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| boulangerie-bernard.com | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| boulangerie-bernard.net | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| boulangerie-bernard.eu | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| garage-dubois.com | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| garage-dubois.net | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| garage-dubois.eu | limite_commerce_rafale | 0 | 0 | 0.60 | 0 | 0 | 9 |  | 30 | aucun | aucun |
| site officiel lemonde.fr | limite_media_officiel | 0 | 0.40 | 0.30 | 0 | 0 | 4 |  | 32 | aucun | aucun |
| site officiel lefigaro.fr | limite_media_officiel | 0 | 0 | 0.30 | 0 | 0 | 4 |  | 15 | aucun | aucun |
| site officiel liberation.fr | limite_media_officiel | 0 | 0 | 0.30 | 0 | 0 | 4 |  | 15 | aucun | aucun |
| site officiel la-croix.com | limite_media_officiel | 0 | 0 | 0.30 | 0 | 0 | 4 |  | 15 | aucun | aucun |
| site officiel ledauphine.com | limite_media_officiel | 0 | 0.45 | 0.30 | 0 | 0 | 4 |  | 34 | aucun | aucun |
| site officiel washingtonpost.com | limite_media_officiel | 0 | 0 | 0.30 | 0 | 0 | 4 |  | 15 | aucun | aucun |
| journal-de-albi.fr | limite_presse_locale | 0 | 0.80 | 0 | 0 | 0 | 0 |  | 40 | aucun | aucun |
| journal-de-auch.fr | limite_presse_locale | 0 | 0.80 | 0 | 0 | 0 | 0 |  | 40 | aucun | aucun |
| journal-de-rodez.fr | limite_presse_locale | 0 | 0.80 | 0 | 0 | 0 | 0 |  | 40 | aucun | aucun |
| journal-de-vannes.fr | limite_presse_locale | 0.50 | 0.80 | 0 | 0 | 0 | 35 |  | 40 | aucun | aucun |
| imitation de lemonde.fr | limite_protection_marque | 1.00 | 0.40 | 0.30 | 1.00 | 1.00 | 99 | dossier corroboré | 86 | S7 ✗ | aucun |
| imitation de lefigaro.fr | limite_protection_marque | 1.00 | 0 | 0.30 | 1.00 | 1.00 | 99 | dossier corroboré | 83 | S7 ✗ | aucun |
| imitation de liberation.fr | limite_protection_marque | 0.50 | 0 | 0.30 | 1.00 | 1.00 | 97 | dossier corroboré | 83 | S7 ✗ | aucun |

Sites ordinaires : 250, dont 0 avec une décision. Candidats retenus pour les indices coûteux : 73.
