"""Conformité (D03) : journal des passages de la chaîne et pseudonymisation des comptes (règles : F02).

- journal.py : une ligne par passage de `python -m eidolon.pipeline` dans <sortie>/journal.jsonl (schéma F02, sans
  nom de domaine) ;
- pseudonymisation.py : HMAC-SHA-256, clé dans EIDOLON_CLE_PSEUDO (.env, jamais dans Git), pour l'étage 2.
"""
