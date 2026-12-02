"""Convention commune à tous les indices (la forme exacte sera fixée avec T01).

Chaque indice expose :

    NOM = "nom"           # identifiant court
    VERSION = "0.1.0"     # à changer quand la méthode change

    def evaluer_lot(candidats, contexte) -> list[Evidence]:
        ...

- Par lot, pas candidat par candidat : B01 doit tenir le flux certstream entier.
- Une erreur ne doit jamais arrêter le pipeline : le pipeline l'attrape et écrit Statut.ERREUR.
- Interdit : lire la vérité terrain (RRN, CopyCop, Portal Kombat). Elle sert à evaluation/ seulement.
"""
