"""Indices de détection : un fichier = un indice, déclaré dans pipeline.RAPIDES ou pipeline.COUTEUX.

Chaque indice expose (contrat : src/eidolon/contract.py) :

    NOM = "nom"           # identifiant court, repris dans Evidence.indice
    VERSION = "0.1.0"     # à changer quand la méthode change, repris dans Evidence.version_indice

    def evaluer_lot(candidats, contexte) -> list[Evidence]: ...

- Par lot, pas candidat par candidat : B01 doit tenir le flux certstream entier.
- Une Evidence par nom d'hôte observé du candidat : l'imitation est souvent dans le nom d'hôte
  (diplomatie.gouv.fm), pas dans le domaine enregistrable (gouv.fm).
- `contexte` est un dict : `calcule_le` (date ISO 8601 UTC du lot) et ce dont l'indice a besoin
  (pipeline.contexte_par_defaut).
- Un candidat que l'indice ne traite pas reçoit une Evidence « non_calculé » avec sa raison, jamais « absent ».
- Une erreur n'arrête jamais la chaîne : pipeline.lancer_indice l'attrape et écrit Statut.ERREUR.
- Interdit : lire la vérité terrain (RRN, CopyCop, Portal Kombat, appartenance à la CPPAP comme étiquette).
  Elle sert à evaluation/ seulement.
"""
