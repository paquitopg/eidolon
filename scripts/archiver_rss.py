"""A08 : archive les flux RSS des médias de référence, corpus de l'indice de contenu (B04).

Usage :
    python scripts/archiver_rss.py [src/eidolon/reference/flux_rss.csv] [data/rss]

Pour chaque flux de la liste : URL, titre, chapô (HTML retiré, 500 caractères au plus), date de
publication (UTC), domaine et langue de chaque article. Jamais l'article entier, jamais de contournement
de paywall (docs/conformite-cnil.md). Un fichier par jour de publication, data/rss/AAAA-MM-JJ.jsonl.gz,
dédoublonné par URL ; les articles et fichiers de plus de CONSERVATION_JOURS sont supprimés.
Un flux en échec est signalé et n'arrête rien. Bibliothèque standard uniquement.
"""

from __future__ import annotations

import csv
import gzip
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

LISTE = Path("src/eidolon/reference/flux_rss.csv")
DOSSIER = Path("data/rss")
CONSERVATION_JOURS = 7   # délai d'une reprise ; nécessité documentée dans docs/conformite-cnil.md
CHAPO_MAX = 500
TAILLE_MAX = 5_000_000   # octets : un flux plus gros est une erreur, pas un flux
ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"


def telecharger(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "eidolon-archive"})
    with urllib.request.urlopen(req, timeout=30) as r:
        contenu = r.read(TAILLE_MAX + 1)
    if len(contenu) > TAILLE_MAX:
        raise ValueError(f"flux de plus de {TAILLE_MAX // 1_000_000} Mo")
    return contenu


def texte(fragment: str | None, limite: int | None = None) -> str:
    """HTML retiré, entités décodées, espaces réduits."""
    t = re.sub(r"<[^>]+>", " ", html.unescape(fragment or ""))
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return t[:limite].rstrip() if limite else t


def _date(valeur: str | None) -> datetime | None:
    if not valeur:
        return None
    valeur = valeur.strip()
    try:
        d = parsedate_to_datetime(valeur)  # RSS : RFC 822
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(valeur.replace("Z", "+00:00"))  # Atom, dc:date : ISO 8601
        except ValueError:
            return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def lire_flux(contenu: bytes) -> list[dict]:
    """Articles d'un flux RSS 2.0 ou Atom : url, titre, chapo, publie_le (datetime UTC ou None)."""
    racine = ET.fromstring(contenu)
    articles = []
    for item in racine.iter("item"):  # RSS 2.0
        articles.append({"url": (item.findtext("link") or "").strip(), "titre": texte(item.findtext("title")),
                         "chapo": texte(item.findtext("description"), CHAPO_MAX),
                         "publie_le": _date(item.findtext("pubDate") or item.findtext(f"{DC}date"))})
    for entree in racine.iter(f"{ATOM}entry"):  # Atom
        lien = next((l.get("href") for l in entree.findall(f"{ATOM}link") if l.get("rel", "alternate") == "alternate"), "")
        articles.append({"url": (lien or "").strip(), "titre": texte(entree.findtext(f"{ATOM}title")),
                         "chapo": texte(entree.findtext(f"{ATOM}summary"), CHAPO_MAX),
                         "publie_le": _date(entree.findtext(f"{ATOM}published") or entree.findtext(f"{ATOM}updated"))})
    return [a for a in articles if a["url"].startswith(("http://", "https://")) and a["titre"]]


def _lire_jour(f: Path) -> dict[str, dict]:
    if not f.exists():
        return {}
    with gzip.open(f, "rt", encoding="utf-8") as g:
        return {a["url"]: a for a in map(json.loads, g)}


def _ecrire_jour(f: Path, articles: dict[str, dict]) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f.suffix + ".tmp")  # un arrêt brutal ne laisse pas de fichier tronqué
    with gzip.open(tmp, "wt", encoding="utf-8") as g:
        for a in sorted(articles.values(), key=lambda a: (a["publie_le"], a["url"])):
            g.write(json.dumps(a, ensure_ascii=False) + "\n")
    tmp.replace(f)


def archiver(flux: list[dict], dossier: Path = DOSSIER, maintenant: datetime | None = None,
             telecharger=telecharger) -> dict:
    """Ajoute les nouveaux articles, purge les anciens. Renvoie un bilan par flux."""
    maintenant = maintenant or datetime.now(timezone.utc)
    debut = (maintenant - timedelta(days=CONSERVATION_JOURS)).date()
    vus = {url for f in dossier.glob("*.jsonl.gz") for url in _lire_jour(f)}
    nouveaux: dict[str, dict[str, dict]] = {}
    bilan = {}
    for f in flux:
        try:
            articles = lire_flux(telecharger(f["url_flux"]))
        except Exception as e:  # un flux en panne n'arrête pas les autres
            bilan[f["url_flux"]] = f"échec : {type(e).__name__} : {e}"
            continue
        n = 0
        for a in articles:
            publie = a["publie_le"] or maintenant  # sans date : date d'archivage
            if publie.date() < debut or a["url"] in vus:
                continue
            vus.add(a["url"])
            jour = publie.date().isoformat()
            nouveaux.setdefault(jour, {})[a["url"]] = {
                "url": a["url"], "titre": a["titre"], "chapo": a["chapo"],
                "publie_le": publie.strftime("%Y-%m-%dT%H:%M:%SZ"), "date_approchee": a["publie_le"] is None,
                "domaine": f["domaine"], "langue": f["langue"], "flux": f["url_flux"]}
            n += 1
        bilan[f["url_flux"]] = n
    for jour, articles in nouveaux.items():
        fichier = dossier / f"{jour}.jsonl.gz"
        _ecrire_jour(fichier, {**_lire_jour(fichier), **articles})
    for f in dossier.glob("*.jsonl.gz"):  # purge
        if f.name[:10] < debut.isoformat():
            f.unlink()
    return bilan


def lire_liste(chemin: Path = LISTE) -> list[dict]:
    with chemin.open(encoding="utf-8", newline="") as f:
        return [l for l in csv.DictReader(f) if l.get("url_flux")]


if __name__ == "__main__":
    liste = Path(sys.argv[1]) if len(sys.argv) > 1 else LISTE
    dossier = Path(sys.argv[2]) if len(sys.argv) > 2 else DOSSIER
    bilan = archiver(lire_liste(liste), dossier)
    echecs = {u: b for u, b in bilan.items() if isinstance(b, str)}
    print(f"{len(bilan)} flux, {sum(b for b in bilan.values() if isinstance(b, int))} nouveaux articles, "
          f"{len(echecs)} en échec")
    for u, b in echecs.items():
        print(f"  {u} : {b}", file=sys.stderr)
