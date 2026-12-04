# C03 : test de bout en bout sur des sites fictifs

Produit par `evaluation/c03_fictif.py` le 2026-12-03 sur le jeu de `evaluation/jeu_fictif.py` (318 sites, **tous fictifs** : médias de référence, logos, articles et sites inventés). S7 `score-c1.0.0`, S8 `s8-0.1.0`, priorisation P désactivée. Indices : nom `b01-0.3.0`, commune_presse `b02-0.2.0`, infra `0.2.0`, contenu `0.1.0`, visuel `b05-0.11.0`. Durée de la chaîne : 102 s.

**Ce test vérifie que le code fait ce qu'on attend, scénario par scénario.** Il ne mesure pas la détection sur de vraies campagnes : les sites ont été écrits en connaissant les indices.

Seules les entrées extérieures sont fictives (références de B01 complétées, corpus de B04, banque de logos de B05, pages ouvertes en `file://` par le navigateur de B05, sans OCR ni juge). Tout le reste est le code de la chaîne : sources, indices, retenue des candidats, S7, S8, écriture des sorties.

## Résultat par scénario

| scénario | attendu | n | alerte S7 | dossier S8 | aucune décision | conformes |
|---|---|---|---|---|---|---|
| s7_affixe_logo | S7 | 6 | 6 | 6 | 0 | **6/6** |
| s7_nom_exact_copie | S7 | 6 | 6 | 4 | 0 | **6/6** |
| s7_rafale_infra | S7 | 9 | 9 | 9 | 0 | **9/9** |
| s7_typo | S7 | 6 | 6 | 2 | 0 | **6/6** |
| s7_visuel_seul | S7 | 4 | 4 | 0 | 0 | **4/4** |
| s8_commune_presse_contenu | S8 | 6 | 0 | 6 | 0 | **6/6** |
| s8_generique_infra_contenu | S8 | 6 | 1 | 6 | 0 | **5/6** |
| s8_muet_naissance | S8 | 3 | 0 | 0 | 3 | **0/3** |
| s8_rafale | S8 | 4 | 0 | 4 | 0 | **4/4** |
| limite_agregateur | aucun | 2 | 0 | 2 | 0 | **0/2** |
| limite_commerce_rafale | aucun | 9 | 0 | 0 | 9 | **9/9** |
| limite_presse_locale | aucun | 4 | 0 | 0 | 4 | **4/4** |
| limite_protection_marque | aucun | 3 | 3 | 3 | 0 | **0/3** |
| ordinaire | aucun | 250 | 0 | 0 | 250 | **250/250** |

## Matrice attendu × obtenu

| attendu \ obtenu | S7 | S8 | aucun |
|---|---|---|---|
| S7 | 31 | 0 | 0 |
| S8 | 1 | 15 | 3 |
| aucun | 3 | 2 | 263 |

## Lecture des écarts

- **limite_agregateur** (2) : un agrégateur légitime au nom de presse locale reprend des titres : B02 + contenu font un dossier S8. C'est voulu (S8 désigne des dossiers à approfondir, pas des faux sites) : l'analyste tranche.
- **limite_protection_marque** (3) : le média protège son propre nom sur une autre extension, avec son logo et ses articles : S7 donne une alerte forte. Seul le domaine officiel est exclu ; les domaines défensifs du même éditeur ne sont connus de personne. L'analyste tranche (titulaire du domaine).
- **s8_generique_infra_contenu** (1) : un indice principal de S7 (nom ou visuel) s'allume aussi : voir le détail
- **s8_muet_naissance** (3) : aucun indice rapide ne signale le domaine, donc il n'est pas retenu et B04 ne lit jamais ses articles copiés (contenu « filtré »). Limite de la règle « union des signalés » de T02 : ces sites ne se voient que si un autre canal (D02, propagation) les fait entrer.
- **visuel sur un média inventé** : le modèle siamois rapproche deux logos-mots de même style (similarité juste au-dessus du seuil 0,87). En production, l'OCR ou le juge écarte ces paires ; ils sont désactivés ici (aucune image envoyée à un tiers). S7 additionne alors ce visuel et un contenu repris d'un autre média : la cohérence des identités ne relie que nom et visuel, jamais le contenu.

## Détail (hors sites ordinaires)

Valeurs des indices : nombre = calculé, 0 = absent, « filtré » = indice coûteux non lancé (candidat non retenu).

| domaine | scénario | nom | B02 | infra | contenu | visuel | S7 | voie S7 | S8 | obtenu | attendu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| orvannematin-actu.fr | s7_affixe_logo | 0.80 | 1.00 | 0 | 0.83 | 0.98 | 89 | dossier corroboré | 83 | S7 | S7 |
| courrierdevalbrun-actu.fr | s7_affixe_logo | 0.82 | 0.65 | 0 | 0.83 | 0.99 | 89 | dossier corroboré | 78 | S7 | S7 |
| echodesorvaux-actu.fr | s7_affixe_logo | 0.81 | 1.00 | 0 | 0.83 | 0.99 | 90 | dossier corroboré | 83 | S7 | S7 |
| telegraphekestrel-actu.fr | s7_affixe_logo | 0.82 | 0.41 | 0 | 0.83 | 0.99 | 90 | dossier corroboré | 74 | S7 | S7 |
| nordaviatimes-actu.fr | s7_affixe_logo | 0.81 | 0.55 | 0 | 0.83 | 0.98 | 89 | dossier corroboré | 76 | S7 | S7 |
| lindmarerzeitung-actu.fr | s7_affixe_logo | 0.82 | 0.55 | 0 | 0.83 | 0.99 | 89 | dossier corroboré | 76 | S7 | S7 |
| orvanne-matin.info | s7_nom_exact_copie | 1.00 | 0.70 | 0.30 | 0.86 | 1.00 | 92 | dossier corroboré | 83 | S7 | S7 |
| courrierdevalbrun.news | s7_nom_exact_copie | 1.00 | 0.55 | 0.30 | 0.86 | 1.00 | 92 | dossier corroboré | 81 | S7 | S7 |
| echodesorvaux.live | s7_nom_exact_copie | 1.00 | 0.70 | 0.30 | 0.86 | 1.00 | 92 | dossier corroboré | 83 | S7 | S7 |
| telegraphe-kestrel.site | s7_nom_exact_copie | 1.00 | 0 | 0 | 0.86 | 1.00 | 91 | dossier corroboré | 69 | S7 | S7 |
| nordaviatimes.eu | s7_nom_exact_copie | 1.00 | 0 | 0 | 0.86 | 1.00 | 91 | dossier corroboré | 69 | S7 | S7 |
| lindmarer-zeitung.net | s7_nom_exact_copie | 1.00 | 0.55 | 0 | 0.86 | 1.00 | 91 | dossier corroboré | 77 | S7 | S7 |
| orvanne-matin.online | s7_rafale_infra | 1.00 | 0.70 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 91 | S7 | S7 |
| orvanne-matin.ltd | s7_rafale_infra | 1.00 | 0.70 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 91 | S7 | S7 |
| orvanne-matin.pics | s7_rafale_infra | 1.00 | 0.70 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 91 | S7 | S7 |
| courrierdevalbrun.online | s7_rafale_infra | 1.00 | 0.55 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 90 | S7 | S7 |
| courrierdevalbrun.ltd | s7_rafale_infra | 1.00 | 0.55 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 90 | S7 | S7 |
| courrierdevalbrun.pics | s7_rafale_infra | 1.00 | 0.55 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 90 | S7 | S7 |
| echodesorvaux.online | s7_rafale_infra | 1.00 | 0.70 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 91 | S7 | S7 |
| echodesorvaux.ltd | s7_rafale_infra | 1.00 | 0.70 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 91 | S7 | S7 |
| echodesorvaux.pics | s7_rafale_infra | 1.00 | 0.70 | 0.60 | 1.00 | 1.00 | 96 | dossier corroboré | 91 | S7 | S7 |
| orvane-matin.fr | s7_typo | 0.92 | 0 | 0 | 1.00 | 0 | 88 | dossier corroboré | 80 | S7 | S7 |
| courierdevalbrun.fr | s7_typo | 0.94 | 0.55 | 0 | 1.00 | 0 | 90 | dossier corroboré | 86 | S7 | S7 |
| echdesorvaux.fr | s7_typo | 0.92 | 0 | 0 | 1.00 | 0 | 89 | dossier corroboré | 80 | S7 | S7 |
| telgraphe-kestrel.fr | s7_typo | 0.94 | 0 | 0 | 1.00 | 0 | 90 | dossier corroboré | 80 | S7 | S7 |
| noraviatimes.fr | s7_typo | 0.92 | 0 | 0 | 1.00 | 0 | 89 | dossier corroboré | 80 | S7 | S7 |
| linmarer-zeitung.fr | s7_typo | 0.94 | 0.55 | 0 | 1.00 | 0 | 90 | dossier corroboré | 86 | S7 | S7 |
| le-journal-du-jour.fr | s7_visuel_seul | 0.55 | 0.65 | 0 | 0 | 1.00 | 70 |  | 32 | S7 | S7 |
| actu-express-24.fr | s7_visuel_seul | 0 | 0.85 | 0 | 0 | 1.00 | 70 |  | 42 | S7 | S7 |
| info-direct-matin.fr | s7_visuel_seul | 0.79 | 0.60 | 0 | 0 | 1.00 | 70 |  | 30 | S7 | S7 |
| les-nouvelles-du-soir.fr | s7_visuel_seul | 0.77 | 0.85 | 0 | 0 | 1.00 | 70 |  | 42 | S7 | S7 |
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
| regard-libre-3.info | s8_generique_infra_contenu | 0 | 0 | 0.60 | 1.00 | 0.89 | 88 | dossier corroboré | 86 | S7 ✗ | S8 |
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
| journal-de-albi.fr | limite_presse_locale | 0 | 0.80 | 0 | 0 | 0 | 0 |  | 40 | aucun | aucun |
| journal-de-auch.fr | limite_presse_locale | 0 | 0.80 | 0 | 0 | 0 | 0 |  | 40 | aucun | aucun |
| journal-de-rodez.fr | limite_presse_locale | 0 | 0.80 | 0 | 0 | 0 | 0 |  | 40 | aucun | aucun |
| journal-de-vannes.fr | limite_presse_locale | 0.50 | 0.80 | 0 | 0 | 0 | 35 |  | 40 | aucun | aucun |
| orvanne-matin.com | limite_protection_marque | 1.00 | 0.70 | 0.30 | 1.00 | 1.00 | 95 | dossier corroboré | 89 | S7 ✗ | aucun |
| courrierdevalbrun.com | limite_protection_marque | 1.00 | 0.55 | 0.30 | 1.00 | 1.00 | 95 | dossier corroboré | 88 | S7 ✗ | aucun |
| echodesorvaux.com | limite_protection_marque | 1.00 | 0.70 | 0.30 | 1.00 | 1.00 | 95 | dossier corroboré | 89 | S7 ✗ | aucun |

Sites ordinaires : 250, dont 0 avec une décision. Candidats retenus pour les indices coûteux : 67.
