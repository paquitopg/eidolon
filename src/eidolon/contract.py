"""T01 : contrat commun entre toutes les briques (voir TODO.md, T01).

Toutes les briques échangent ces trois objets, et seulement eux :

    Candidate  un domaine à examiner (venu d'Afnic ou de certstream), normalisé par sources/
    Evidence   ce qu'un indice dit d'un candidat (une ligne par candidat et par indice)
    Alert      la synthèse pour l'analyste : score, contribution de chaque indice, statut de revue

SQUELETTE : les champs ne sont pas encore définis. C'est le livrable de T01.
En attendant T01, NE PAS ajouter de champs ici depuis une autre tâche : travailler avec
un dictionnaire local dans son propre fichier, et le signaler.
Une fois T01 livré, ce fichier ne change que par une PR relue (tout le monde en dépend).
"""
from __future__ import annotations

from enum import Enum


class Statut(str, Enum):
    """État d'un indice pour un candidat. Ne jamais confondre « absent » et « non calculé »."""

    CALCULE = "calculé"          # l'indice a tourné et a produit une valeur
    ABSENT = "absent"            # l'indice a tourné : rien trouvé
    NON_CALCULE = "non_calculé"  # l'indice n'a pas été lancé (filtré avant, hors budget, désactivé)
    ERREUR = "erreur"            # l'indice a planté : le score continue sans lui, l'interface l'affiche


class Candidate:
    """T01 : à définir (domaine enregistrable, source, date d'observation, provenance…)."""


class Evidence:
    """T01 : à définir (candidat, indice, statut, valeur, explication, version de l'indice…)."""


class Alert:
    """T01 : à définir (candidat, indice d'usurpation, contributions, statut de revue…)."""
