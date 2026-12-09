"""Archive les données ouvertes Afnic utiles à eidolon (voir README.md, « Données »).

Usage :
    python scripts/archiver_afnic.py [jours]   # jours en arrière à tenter (défaut 3 ; 90 pour rattraper)

- Listes quotidiennes des `.fr` créés (AAAAMMJJ_CREA_fr.txt) -> data/afnic/quotidien/.
  L'Afnic ne les garde que ~2 mois : un jour absent (404) est simplement ignoré.
- Dernier fichier mensuel « A » (tous les `.fr`, dates de création et de retrait)
  -> data/afnic/mensuel/. Le plus récent contient déjà les domaines retirés depuis 2014.
Ne retélécharge jamais un fichier déjà présent. Aucune dépendance hors bibliothèque standard.
"""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

BASE = "https://www.afnic.fr"
PAGE = BASE + "/produits-services/services-associes/donnees-partagees/"
QUOTIDIEN = Path("data/afnic/quotidien")
MENSUEL = Path("data/afnic/mensuel")


def telecharger(url: str) -> bytes | None:
    """Contenu, ou None si le fichier n'existe pas (404)."""
    req = urllib.request.Request(url, headers={"User-Agent": "eidolon-archive"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def ecrire(cible: Path, contenu: bytes) -> None:
    cible.parent.mkdir(parents=True, exist_ok=True)
    tmp = cible.with_suffix(cible.suffix + ".tmp")  # un arrêt brutal ne laisse pas de fichier tronqué
    tmp.write_bytes(contenu)
    tmp.replace(cible)


def liste_complete(contenu: bytes) -> bool:
    # Les listes finissent par « #EOF » : écarte une page d'erreur ou un téléchargement coupé.
    return contenu.rstrip().endswith(b"#EOF")


def quotidien(jours: int, aujourdhui: date | None = None, dossier: Path = QUOTIDIEN) -> None:
    aujourdhui = aujourdhui or date.today()
    for k in range(1, jours + 1):
        nom = f"{(aujourdhui - timedelta(days=k)):%Y%m%d}_CREA_fr.txt"
        if (dossier / nom).exists():
            continue
        contenu = telecharger(f"{BASE}/wp-media/ftp/domaineTLD_Afnic/{nom}")
        if contenu is None:
            continue
        if not liste_complete(contenu):
            print(f"{nom} : incomplet, ignoré", file=sys.stderr)
            continue
        ecrire(dossier / nom, contenu)
        print(f"{nom} : {contenu.count(b'\n')} lignes")


def dernier_mensuel(page: str) -> str | None:
    liens = re.findall(r'href="([^"]*/(\d{6})_OPENDATA_A-NomsDeDomaineEnPointFr\.zip)"', page)
    return max(liens, key=lambda l: l[1])[0] if liens else None


def mensuel(dossier: Path = MENSUEL) -> None:
    lien = dernier_mensuel(telecharger(PAGE).decode("utf-8", "replace"))
    if lien is None:
        print("fichier mensuel A introuvable sur la page Afnic", file=sys.stderr)
        return
    cible = dossier / lien.rsplit("/", 1)[1]
    if cible.exists():
        return
    contenu = telecharger(lien if lien.startswith("http") else BASE + lien)
    if contenu is None or not contenu.startswith(b"PK"):
        print(f"{cible.name} : pas un ZIP, ignoré", file=sys.stderr)
        return
    ecrire(cible, contenu)
    print(f"{cible.name} : {len(contenu) // 1_000_000} Mo")


if __name__ == "__main__":
    quotidien(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    mensuel()
