"""Construit mots_courants_fr.txt (dictionnaire français de B01) à partir de Lexique 3.83.

Recette figée, celle utilisée pour l'évaluation de B01 v0.3.0 (02/12/2026) :
  1. source : Lexique383.tsv (http://www.lexique.org/databases/Lexique383/Lexique383.tsv),
     SHA-256 637ba37a767a66679c48371d673ece50cbf541b49a4e40e598963d4f3fbce52b ;
  2. une ligne est retenue si max(freqfilms2, freqlivres) >= 1,0 occurrence par million
     (valeur vide = 0 ; ligne ignorée si une fréquence n'est pas un nombre) ;
  3. la forme `ortho` est normalisée comme les noms de domaine dans B01 :
     cppap_lib.normalize.folded_title (minuscules, sans accents ni ligatures, ponctuation → espace)
     puis cppap_lib.geo.compact (suppression de tout ce qui n'est pas [a-z0-9]) ;
  4. on garde les formes d'au moins 3 caractères, sans doublon, triées (ordre Python des chaînes) ;
  5. écriture UTF-8, une forme par ligne, séparateur « \\n », SANS saut de ligne final.

Résultat attendu : 32 980 formes, SHA-256 481dd8eba9fb159fce182b2a410cd58d5ba1f0bdb7be7b570db87fd6af9a1313.

Usage (dans le dépôt eidolon, après pip install -e . ; ou dans eidolon-lab) :
    python -I scripts/66_construire_mots_courants_fr.py CHEMIN/Lexique383.tsv SORTIE/mots_courants_fr.txt
Le script refuse une source dont l'empreinte diffère, sauf --source-libre (le résultat ne sera alors plus
celui de l'évaluation, ce qui est signalé).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path

SHA_SOURCE = "637ba37a767a66679c48371d673ece50cbf541b49a4e40e598963d4f3fbce52b"
SHA_SORTIE = "481dd8eba9fb159fce182b2a410cd58d5ba1f0bdb7be7b570db87fd6af9a1313"
SEUIL_PAR_MILLION = 1.0
LONGUEUR_MIN = 3


def _cppap_lib():
    try:
        from cppap_lib.geo import compact
        from cppap_lib.normalize import folded_title
    except ImportError:  # exécution depuis eidolon-lab/scripts sans installation
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from cppap_lib.geo import compact
        from cppap_lib.normalize import folded_title
    return compact, folded_title


def construire(source: Path) -> str:
    compact, folded_title = _cppap_lib()
    mots: set[str] = set()
    with open(source, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            try:
                freq = max(float(row["freqfilms2"] or 0), float(row["freqlivres"] or 0))
            except ValueError:
                continue
            if freq >= SEUIL_PAR_MILLION:
                w = compact(folded_title(row["ortho"]))
                if len(w) >= LONGUEUR_MIN:
                    mots.add(w)
    return "\n".join(sorted(mots))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path, help="Lexique383.tsv")
    ap.add_argument("sortie", type=Path, help="mots_courants_fr.txt à écrire")
    ap.add_argument("--source-libre", action="store_true", help="accepter une autre version de Lexique383.tsv")
    a = ap.parse_args()
    sha_src = hashlib.sha256(a.source.read_bytes()).hexdigest()
    if sha_src != SHA_SOURCE and not a.source_libre:
        print(f"Source inattendue (SHA-256 {sha_src[:16]}…, attendu {SHA_SOURCE[:16]}…)", file=sys.stderr)
        return 2
    texte = construire(a.source)
    a.sortie.parent.mkdir(parents=True, exist_ok=True)
    a.sortie.write_text(texte, encoding="utf-8")
    sha = hashlib.sha256(texte.encode("utf-8")).hexdigest()
    n = texte.count("\n") + 1 if texte else 0
    ok = sha == SHA_SORTIE
    print(f"{n} formes → {a.sortie} ; SHA-256 {sha[:16]}… {'= configuration B01 v0.3.0' if ok else '≠ configuration B01 v0.3.0'}")
    return 0 if ok or a.source_libre else 1


if __name__ == "__main__":
    sys.exit(main())
