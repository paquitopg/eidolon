# Réglage de B03 sur RRN 2022, mesure sur RRN 2023-2025

Généré par `evaluation/b03_reglage.py` le 2026-12-02. Règle de choix et simulation : voir l'en-tête du script.

## Résultat

- **Réglage choisi sur 2022 :** certificat mutualisé au-delà de 5 domaines, étiquettes de 4 lettres et plus, fenêtre de 3 jour(s) avant le jour vu. Bruit de fond : 4.81 % des candidats d'une heure de certstream.
- **Rappel de B03 seul sur RRN 2023-2025 (jamais vu pendant le réglage) :** 1 / 285 (0,4 %). Avec les seuils a priori : 0 / 285 (0,0 %).
- Sur 2022, le réglage choisi atteint 291 / 352 (82,7 %). Ce chiffre est optimiste par construction : il ne doit pas être présenté comme une performance.

## Limites

- B03 seul : c'est la part des domaines RRN qu'un fait de groupe relie à un autre domaine RRN de la fenêtre. Le rappel du produit (C03) combinera les indices.
- Simulation à partir de crt.sh, pas du flux : un domaine est « vu » à son premier certificat après création.
- Bruit de fond mesuré sur une seule heure de certstream, non étiquetée : un majorant du taux de fausses alertes, pas un taux mesuré.
- La fenêtre de plusieurs jours ne change pas le bruit mesuré sur une heure, mais en ajouterait sur une vraie fenêtre plus longue.

## Grille (réglage sur 2022)

| Certificat mutualisé au-delà de | Étiquette min. | Fenêtre (jours) | Rappel 2022 | Bruit de fond |
|---|---|---|---|---|
| 5 | 3 | 0 | 286 / 352 (81,2 %) | 5,01 % |
| 5 | 3 | 1 | 288 / 352 (81,8 %) | 5,01 % |
| 5 | 3 | 3 | 291 / 352 (82,7 %) | 5,01 % |
| 5 | 4 | 0 | 286 / 352 (81,2 %) | 4,81 % |
| 5 | 4 | 1 | 288 / 352 (81,8 %) | 4,81 % |
| 5 | 4 | 3 | 291 / 352 (82,7 %) | 4,81 % | **choisi**
| 5 | 5 | 0 | 280 / 352 (79,5 %) | 4,57 % |
| 5 | 5 | 1 | 281 / 352 (79,8 %) | 4,57 % |
| 5 | 5 | 3 | 284 / 352 (80,7 %) | 4,57 % |
| 5 | 6 | 0 | 274 / 352 (77,8 %) | 4,29 % |
| 5 | 6 | 1 | 275 / 352 (78,1 %) | 4,29 % |
| 5 | 6 | 3 | 278 / 352 (79,0 %) | 4,29 % |
| 10 | 3 | 0 | 286 / 352 (81,2 %) | 5,55 % |
| 10 | 3 | 1 | 288 / 352 (81,8 %) | 5,55 % |
| 10 | 3 | 3 | 291 / 352 (82,7 %) | 5,55 % |
| 10 | 4 | 0 | 286 / 352 (81,2 %) | 5,35 % |
| 10 | 4 | 1 | 288 / 352 (81,8 %) | 5,35 % |
| 10 | 4 | 3 | 291 / 352 (82,7 %) | 5,35 % |
| 10 | 5 | 0 | 280 / 352 (79,5 %) | 5,11 % |
| 10 | 5 | 1 | 281 / 352 (79,8 %) | 5,11 % |
| 10 | 5 | 3 | 284 / 352 (80,7 %) | 5,11 % |
| 10 | 6 | 0 | 274 / 352 (77,8 %) | 4,84 % |
| 10 | 6 | 1 | 275 / 352 (78,1 %) | 4,84 % |
| 10 | 6 | 3 | 278 / 352 (79,0 %) | 4,84 % |
| 20 | 3 | 0 | 286 / 352 (81,2 %) | 5,77 % |
| 20 | 3 | 1 | 288 / 352 (81,8 %) | 5,77 % |
| 20 | 3 | 3 | 291 / 352 (82,7 %) | 5,77 % |
| 20 | 4 | 0 | 286 / 352 (81,2 %) | 5,58 % |
| 20 | 4 | 1 | 288 / 352 (81,8 %) | 5,58 % |
| 20 | 4 | 3 | 291 / 352 (82,7 %) | 5,58 % |
| 20 | 5 | 0 | 280 / 352 (79,5 %) | 5,34 % |
| 20 | 5 | 1 | 281 / 352 (79,8 %) | 5,34 % |
| 20 | 5 | 3 | 284 / 352 (80,7 %) | 5,34 % |
| 20 | 6 | 0 | 274 / 352 (77,8 %) | 5,07 % |
| 20 | 6 | 1 | 275 / 352 (78,1 %) | 5,07 % |
| 20 | 6 | 3 | 278 / 352 (79,0 %) | 5,07 % |
