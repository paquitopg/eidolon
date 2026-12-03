# C03 : rappel à budget des axes S7 et S8 (étage 1, naissance)

Produit par `evaluation/c03_rappel.py` le 2026-12-03, avec `score-c1.0.0` (S7) et `s8-0.1.0` (S8). Protocole : [docs/evaluation-protocole.md](../docs/evaluation-protocole.md).

Étage 1 seulement : à la naissance, dans le rejeu, S7 classe par `nom` et S8 par `commune_presse` (visuel et contenu non calculés, infrastructure neutralisée). L'étage 2 (visuel, contenu) se mesure sur les pages annotées : [annotation_etage2.md](annotation_etage2.md).

## Découpage

| partie | faux sites | domaines ordinaires (non vérifiés) |
|---|---|---|
| entrainement | 533 | 122923 |
| test_rrn | 104 | 0 |
| test_copycop | 74 | 22496 |

Entraînement : RRN jusqu'au 2024-08-31, classé contre 30 journées Afnic de novembre 2026. test_rrn : RRN ensuite, classé contre les journées de la botte CopyCop. test_copycop : chaque faux site parmi les domaines de son jour.

## Décisions de la chaîne (sans budget)

| partie | faux sites | alerte S7 | dossier S8 | alertes S7 par journée ordinaire (médiane) | dossiers S8 par journée (médiane) |
|---|---|---|---|---|---|
| entrainement | 533 | 20 | 0 | 0 | 0 |
| test_rrn | 104 | 11 | 0 | — | — |
| test_copycop | 74 | 1 | 0 | 0 | 0 |

À la naissance, une alerte S7 ne peut venir que d'une « preuve unique forte » (nom ≥ 0,90) et un dossier S8 est impossible (il faut deux familles, or seul B02 est calculé). La file de l'analyste, triée par note, est donc ce qui compte à cet étage : d'où le rappel à budget.

## Réglage : partage du budget entre les files S7 et S8 (entraînement seulement)

Objectif : rappel à k = 25 domaines lus par jour. Validation croisée en 5 plis groupés par jour.

| part S7 | rappel@25 entraînement |
|---|---|
| 0.0 | 5 % |
| 0.1 | 9 % |
| 0.2 | 8 % |
| 0.3 | 8 % |
| 0.4 | 8 % |
| 0.5 | 7 % |
| 0.6 | 7 % |
| 0.7 | 7 % |
| 0.8 | 7 % |
| 0.9 | 6 % |
| 1.0 | 6 % |

| pli | faux sites | part S7 choisie sur les autres plis | rappel@25 du pli | S7 seul | S8 seul |
|---|---|---|---|---|---|
| 0 | 167 | 0.1 | 4 % | 3 % | 3 % |
| 1 | 62 | 0.1 | 11 % | 8 % | 5 % |
| 2 | 86 | 0.1 | 10 % | 10 % | 5 % |
| 3 | 90 | 0.1 | 13 % | 6 % | 9 % |
| 4 | 128 | 0.1 | 8 % | 6 % | 4 % |

**Part retenue : 0.1** du budget à la file S7, soit 2 domaines S7 et 23 domaines S8 sur 25 lus par jour.

## Mesure (tests)

Rappel espéré (ex aequo départagés au hasard), fourchette de Wilson à 95 %. Les tests ont été vus une première fois avec le score V0 (registre du protocole) ; cette mesure est la seconde, part figée sur l'entraînement avant de la lancer.

| file(s) lue(s) | jeu | catégorie | n | rappel@10 | rappel@25 | rappel@50 |
|---|---|---|---|---|---|---|
| S7 seule | test_rrn | toutes | 104 | 12 % (7 %–20 %) | 13 % (8 %–21 %) | 14 % (8 %–22 %) |
| S7 seule | test_rrn | média inventé | 74 | 1 % (0 %–7 %) | 2 % (0 %–8 %) | 3 % (1 %–9 %) |
| S7 seule | test_rrn | vraie marque sur extension exotique | 30 | 40 % (25 %–58 %) | 40 % (25 %–58 %) | 41 % (25 %–59 %) |
| S7 seule | test_copycop | toutes | 74 | 5 % (2 %–13 %) | 10 % (5 %–19 %) | 11 % (5 %–20 %) |
| S8 seule | test_rrn | toutes | 104 | 5 % (2 %–11 %) | 10 % (6 %–18 %) | 15 % (10 %–24 %) |
| S8 seule | test_rrn | média inventé | 74 | 5 % (2 %–12 %) | 8 % (3 %–16 %) | 11 % (5 %–20 %) |
| S8 seule | test_rrn | vraie marque sur extension exotique | 30 | 7 % (2 %–21 %) | 18 % (8 %–35 %) | 27 % (15 %–45 %) |
| S8 seule | test_copycop | toutes | 74 | 42 % (31 %–53 %) | 56 % (45 %–67 %) | 69 % (58 %–78 %) |
| S7 + S8 (part S7 0.1) | test_rrn | toutes | 104 | 14 % (9 %–22 %) | 17 % (11 %–25 %) | 20 % (13 %–28 %) |
| S7 + S8 (part S7 0.1) | test_rrn | média inventé | 74 | 5 % (2 %–12 %) | 7 % (3 %–15 %) | 11 % (6 %–20 %) |
| S7 + S8 (part S7 0.1) | test_rrn | vraie marque sur extension exotique | 30 | 38 % (23 %–56 %) | 40 % (25 %–58 %) | 40 % (25 %–58 %) |
| S7 + S8 (part S7 0.1) | test_copycop | toutes | 74 | 42 % (31 %–53 %) | 56 % (45 %–67 %) | 68 % (57 %–77 %) |

## Réserves

- Étage 1 seulement. Un faux site muet à la naissance (nom et commune + presse à 0) n'est trouvé qu'au hasard des ex aequo : c'est la limite de l'étage 1, pas un défaut du réglage.
- RRN n'a pas de botte de foin du jour : il est classé contre des journées .fr (Afnic), alors que RRN n'est presque jamais en .fr. Le rappel RRN dit « ce domaine serait-il sorti un jour ordinaire ».
- Les affixes de B01 ont été écrits en voyant CopyCop : le chiffre CopyCop de S7 n'est pas indépendant. Le lexique de B02 est à confirmer avec sa responsable (réserve sur le chiffre CopyCop de S8).
- Les domaines ordinaires ne sont pas vérifiés (C05) : la précision n'est pas mesurée ici.
- Infrastructure neutralisée : elle ne s'allume que sur RRN 2022, qui a servi à régler B03. Dans la chaîne réelle (certstream), elle corrobore S7 et compte comme famille de S8 : le rejeu ne peut pas la tester.
