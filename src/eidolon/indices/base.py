"""Convention commune à tous les indices (contrat : src/eidolon/contract.py, docs/data/contrat.md).

Chaque indice expose :

    NOM = "nom"           # identifiant court, repris dans Evidence.indice
    VERSION = "0.1.0"     # à changer quand la méthode change, repris dans Evidence.version_indice

    def evaluer_lot(candidats, contexte) -> list[Evidence]:
        ...

- Par lot, pas candidat par candidat : B01 doit tenir le flux certstream entier.
- Une Evidence par nom d'hôte observé du candidat : l'imitation est souvent dans le nom d'hôte
  (diplomatie.gouv.fm), pas dans le domaine enregistrable (gouv.fm).
- `contexte` est un dict : `calcule_le` (date ISO 8601 UTC du lot), `refs` (les référentiels chargés une fois par
  reference/charger.py) et ce dont l'indice a besoin en plus (commune_presse : `ressources` de cppap_lib).
- Un candidat que l'indice ne traite pas reçoit une Evidence « non_calculé » avec sa raison, jamais « absent ».
- Une erreur ne doit jamais arrêter le pipeline : le pipeline l'attrape et écrit Statut.ERREUR.
- Interdit : lire la vérité terrain (RRN, CopyCop, Portal Kombat, appartenance à la CPPAP comme étiquette).
  Elle sert à evaluation/ seulement.
"""
