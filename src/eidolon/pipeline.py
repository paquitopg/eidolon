"""T02 : chaîne de bout en bout (voir TODO.md, T02). MVP.

    sources/  →  Candidate  →  indices/  →  Evidence  →  score/  →  Alert  →  data/out/

Calcul échelonné, score parallèle (docs/architecture.md, décidé le 2/12) :
  1. les indices peu coûteux tournent sur tout le flux : B01 (nom), B02 (commune + presse), B03 (infra) ;
  2. un candidat passe aux indices coûteux (B04 contenu, B05 visuel, hors MVP) si au moins un indice
     peu coûteux le signale (OU, pas le nom seul). Pour les autres, ces indices sont « non calculé »
     (raison « filtré »), jamais « absent » ;
  3. le score combine en parallèle tous les indices calculés (score/regles_v0.py).
B03 calcule ses groupes sur la fenêtre (contexte["fenetre"] = tous les candidats du jour).

Volumes à tenir : une journée Afnic ≈ 4 200 à 4 600 domaines ; certstream ≈ un million de
certificats par heure. Chronométrer B01 tôt. Démo : une journée Afnic, plus un extrait de certstream rejoué.

Un seul pipeline pour le rejeu hors ligne (démo) et le direct (même code, petits lots).
N'écrit jamais data/out/revues.jsonl (décisions de l'analyste, écrites par l'interface).
Pas encore implémenté.
"""
