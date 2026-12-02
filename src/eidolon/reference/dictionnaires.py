"""Dictionnaires partagés par B01 (indice nom) et B02 (commune + presse) : chemins, empreintes, contrôle.

Les deux listes servent à repérer les mots courants (une marque « marianne », un mot « magasin »).
Sans elles, les indices tournent, mais leurs résultats diffèrent de ceux qui ont été évalués.

- `lexique383/mots_courants_fr.txt` : S3 public `reference/wordlists/` (CC BY-SA 4.0), récupéré par make donnees ;
- `web2/words.txt` : non republié (droits non établis), reconstruit par scripts/recuperer_ressources_b01.py.

Deux modes de contrôle :
- dégradé (défaut) : un dictionnaire absent ou différent → RuntimeWarning, l'indice tourne quand même ;
- strict (variable EIDOLON_RESSOURCES_STRICTES=1, ou strict=True) → RessourcesNonConformes.
  À utiliser pour tout benchmark ou toute mesure comparée à une évaluation de référence.
"""
from __future__ import annotations

import hashlib
import os
import warnings
from pathlib import Path

VARIABLE_STRICTE = "EIDOLON_RESSOURCES_STRICTES"
INSTALLER = "python -I scripts/recuperer_ressources_b01.py"

# nom → (chemin relatif à la racine du dépôt, SHA-256 de la version évaluée : B01 v0.3.0, B02)
DICTIONNAIRES = {
    "web2": ("data/reference/wordlists/web2/words.txt",
             "be41ad97963bf8dabedd5871d5d691596175269d540956b0f9965a885c2bbab9"),
    "lexique383": ("data/reference/wordlists/lexique383/mots_courants_fr.txt",
                   "481dd8eba9fb159fce182b2a410cd58d5ba1f0bdb7be7b570db87fd6af9a1313"),
}


class RessourcesNonConformes(RuntimeError):
    """Mode strict : un dictionnaire manque ou n'est pas la version évaluée."""


def mode_strict() -> bool:
    return os.environ.get(VARIABLE_STRICTE, "").strip() not in ("", "0")


def etat(racine: Path) -> dict[str, str]:
    """nom → « ok », « absent » ou « différent »."""
    out = {}
    for nom, (rel, attendu) in DICTIONNAIRES.items():
        p = Path(racine) / rel
        out[nom] = ("absent" if not p.exists()
                    else "ok" if hashlib.sha256(p.read_bytes()).hexdigest() == attendu else "différent")
    return out


def controler(racine: Path, strict: bool | None = None, indice: str = "B01") -> dict[str, str]:
    """Contrôle les deux dictionnaires sous `racine`. Strict : exception ; sinon avertissement (une fois)."""
    e = etat(racine)
    problemes = [f"{nom} {v} ({DICTIONNAIRES[nom][0]})" for nom, v in e.items() if v != "ok"]
    if problemes:
        msg = (f"{indice} : dictionnaire(s) non conforme(s) : {' ; '.join(problemes)}. Les résultats diffèrent "
               f"de la configuration évaluée. Installer : {INSTALLER}")
        if mode_strict() if strict is None else strict:
            raise RessourcesNonConformes(msg)
        warnings.warn(msg, RuntimeWarning, stacklevel=3)
    return e
