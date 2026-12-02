"""T02 : chaîne de bout en bout (voir TODO.md, T02). MVP.

    sources/  →  Candidate  →  indices/  →  Evidence  →  score/  →  Alert  →  data/out/

Filtrage séquentiel (docs/architecture.md) :
  1. les indices rapides tournent sur tout le flux : B01 (nom), B02 (commune + presse) ;
  2. les indices coûteux ne tournent que sur les candidats retenus : B03 (infra), puis B04, B05 hors MVP.
     Pour les autres candidats, ces indices sont « non calculé », jamais « absent ».

Volumes à tenir : une journée Afnic ≈ 4 200 à 4 600 domaines ; certstream ≈ un million de
certificats par heure. Chronométrer B01 tôt. Démo : une journée Afnic, plus un extrait de certstream rejoué.

Un seul pipeline pour le rejeu hors ligne (démo) et le direct (même code, petits lots).
N'écrit jamais data/out/revues.jsonl (décisions de l'analyste, écrites par l'interface).
Pas encore implémenté.
"""
