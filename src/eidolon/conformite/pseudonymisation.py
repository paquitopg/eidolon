"""D03 : pseudonymisation des identifiants de comptes (étage 2), selon F02 (docs/conformite-cnil.md, section 3).

    from eidolon.conformite.pseudonymisation import pseudonymiser
    pseudonymiser("@Jean_Dupont", plateforme="telegram")   # → "ps_telegram_3f9a…" (même entrée → même code)

- HMAC-SHA-256 avec une clé secrète propre au projet, lue dans la variable d'environnement EIDOLON_CLE_PSEUDO
  (fichier .env, jamais dans Git). Sans clé : erreur explicite, jamais de clé par défaut.
- Le code dépend de la plateforme : un même pseudo sur deux réseaux donne deux codes différents (pas de
  rapprochement entre plateformes par défaut).
- Aucune table de correspondance n'est produite : le module ne permet pas de retrouver l'identifiant.
- Rappel F02 : la pseudonymisation n'est pas une anonymisation ; les données restent soumises au RGPD.
  À n'utiliser que sur des fixtures tant que la collecte réelle (D01) est suspendue.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import unicodedata

VARIABLE_CLE = "EIDOLON_CLE_PSEUDO"
LONGUEUR = 20  # caractères hexadécimaux gardés (80 bits) : assez pour éviter les collisions sur un projet


class CleAbsente(RuntimeError):
    """La clé de pseudonymisation n'est pas définie."""


def _cle(cle: str | bytes | None) -> bytes:
    cle = cle if cle is not None else os.environ.get(VARIABLE_CLE)
    if not cle:
        raise CleAbsente(f"clé de pseudonymisation absente : définir {VARIABLE_CLE} dans .env (jamais dans Git)")
    cle = cle.encode() if isinstance(cle, str) else cle
    if len(cle) < 16:
        raise CleAbsente(f"{VARIABLE_CLE} trop courte : au moins 16 caractères")
    return cle


def normaliser(identifiant: str) -> str:
    """« @Jean_Dupont » et « jean_dupont » désignent le même compte."""
    s = unicodedata.normalize("NFKC", identifiant).strip().lower()
    return s.removeprefix("@")


def pseudonymiser(identifiant: str, plateforme: str, cle: str | bytes | None = None) -> str:
    if not identifiant or not identifiant.strip():
        raise ValueError("identifiant vide")
    plateforme = plateforme.strip().lower()
    message = f"{plateforme}\x1f{normaliser(identifiant)}".encode()
    return f"ps_{plateforme}_{hmac.new(_cle(cle), message, hashlib.sha256).hexdigest()[:LONGUEUR]}"
