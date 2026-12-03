"""Collecte Wayback Machine (Internet Archive) : pages archivées des faux sites connus et de vrais médias.

But : constituer un jeu de CONTENU cohérent (faux / vrais, mêmes périodes) et observer ce que les noms seuls
ne montrent pas : titre, texte, identifiants Google Analytics / Tag Manager partagés, date d'activation.

    python evaluation/collecte_wayback.py            # reprenable : ce qui est déjà téléchargé est sauté
    python evaluation/collecte_wayback.py --bilan

Cibles
- faux sites : RRN (evaluation/rrn_categories.csv, 637) et CopyCop (PROPAGIA, 84) ; pour chacun, jusqu'à
  2 captures après la création : la PREMIÈRE (le site à sa naissance : vide ou déjà rempli ?) et la DERNIÈRE ;
- vrais médias : échantillon fixe (graine 0) de domaines CPPAP, une capture proche de chacune des dates
  cibles (période RRN et période CopyCop), pour comparer à période égale.

Politesse : une requête toutes les PAUSE secondes, reprises espacées sur 429 / 5xx, agent sans donnée personnelle.
Source à citer : Internet Archive, Wayback Machine. Sorties dans data/ (hors Git) :
    data/evaluation/wayback/pages/<domaine>/<horodatage>.html.gz   page brute archivée
    data/evaluation/wayback/index.jsonl                            une ligne par page : titre, texte, ids GA…
    data/evaluation/wayback/cdx.jsonl                              captures disponibles par domaine
Vérité terrain : lue ici, en évaluation seulement ; le champ « groupe » (faux_rrn, faux_copycop, vrai_cppap)
ne doit jamais devenir une feature.
"""
from __future__ import annotations

import csv
import glob
import gzip
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
SORTIE = DATA / "evaluation" / "wayback"
PAUSE = 1.5
AGENT = "eidolon-hackathon/0.1 (recherche, collecte lente)"
NB_VRAIS = 200
DATES_VRAIS = ("20230615", "20251031")  # période RRN, période CopyCop
RE_GA = re.compile(r"\b(UA-\d{4,10}-\d{1,4}|G-[A-Z0-9]{8,12}|GTM-[A-Z0-9]{5,9}|ca-pub-\d{10,20})\b")


def journal(msg: str) -> None:
    ligne = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(ligne, flush=True)
    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "journal.log", "a", encoding="utf-8") as f:
        f.write(ligne + "\n")


def obtenir(url: str, binaire: bool = False):
    for essai in range(5):
        time.sleep(PAUSE)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                if data[:2] == b"\x1f\x8b":  # page archivée encore compressée (gzip d'origine)
                    try:
                        data = gzip.decompress(data)
                    except (OSError, EOFError):
                        pass
                return data if binaire else data.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code in (404, 403):
                return None
            attente = 30 * (essai + 1)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            attente = 20 * (essai + 1)
        journal(f"  attente {attente} s ({url[:90]})")
        time.sleep(attente)
    return None


def captures(domaine: str, debut: str = "", fin: str = "") -> list[tuple[str, int]]:
    """(horodatage, taille archivée) des captures HTML valides (200), une par contenu distinct."""
    q = {"url": domaine, "output": "json", "fl": "timestamp,length",
         "filter": ["statuscode:200", "mimetype:text/html"], "collapse": "digest", "limit": "5000"}
    if debut:
        q["from"] = debut
    if fin:
        q["to"] = fin
    t = obtenir("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(q, doseq=True))
    if not t:
        return []
    try:
        lignes = json.loads(t)
    except json.JSONDecodeError:
        return []
    return [(l[0], int(l[1]) if str(l[1]).isdigit() else 0) for l in lignes[1:]]


class Extraire(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titre, self.texte, self.description, self._pile, self._titre_en_cours = "", [], "", [], False

    def handle_starttag(self, tag, attrs):
        self._pile.append(tag)
        if tag == "title":
            self._titre_en_cours = True
        if tag == "meta":
            a = dict(attrs)
            if (a.get("name") or a.get("property") or "").lower() in ("description", "og:description"):
                self.description = self.description or (a.get("content") or "")

    def handle_endtag(self, tag):
        if tag == "title":
            self._titre_en_cours = False
        if self._pile and self._pile[-1] == tag:
            self._pile.pop()

    def handle_data(self, data):
        if self._titre_en_cours:
            self.titre += data
        elif not any(t in ("script", "style", "noscript", "nav", "footer") for t in self._pile[-3:]):
            s = data.strip()
            if len(s) > 2:
                self.texte.append(s)


def extraire(html: str) -> dict:
    p = Extraire()
    try:
        p.feed(html)
    except Exception:  # noqa: BLE001 — page cassée : on garde ce qui a été lu
        pass
    texte = " ".join(p.texte)
    return {"titre": p.titre.strip()[:300], "description": p.description.strip()[:500],
            "texte": texte[:20000], "nb_caracteres": len(texte), "ids_suivi": sorted(set(RE_GA.findall(html)))}


def cibles() -> list[dict]:
    out = []
    with open(RACINE / "evaluation" / "rrn_categories.csv", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            out.append({"domaine": l["domain"], "groupe": "faux_rrn", "apres": l["created_on"].replace("-", ""),
                        "categorie": l["category"]})
    prop = json.load(open(DATA / "evaluation" / "propagia" / "propagia.json", encoding="utf-8"))
    for d in sorted({a["url"].split("/")[2].removeprefix("www.") for a in prop}):
        out.append({"domaine": d, "groupe": "faux_copycop", "apres": "20241101", "categorie": "copycop"})
    import pandas as pd
    md = pd.read_parquet(sorted(glob.glob(str(DATA / "processed" / "cppap" / "*" / "media_domains.parquet")))[-1],
                         columns=["registrable_domain", "use_as_domain_reference"])
    vrais = sorted(md.loc[md["use_as_domain_reference"], "registrable_domain"])
    for d in random.Random(0).sample(vrais, NB_VRAIS):
        out.append({"domaine": d, "groupe": "vrai_cppap", "apres": "", "categorie": "media_cppap"})
    ordre = {"faux_copycop": 0, "vrai_cppap": 1, "faux_rrn": 2}  # le jeu de contenu d'abord (CopyCop + vrais médias)
    return sorted(out, key=lambda c: ordre[c["groupe"]])


def deja_faits() -> set[str]:
    """Domaines terminés. Les faux sites traités avant la règle « première + plus riche » (sans le champ
    choix = v2) sont repris : seules les pages manquantes sont téléchargées."""
    f = SORTIE / "cdx.jsonl"
    if not f.exists():
        return set()
    lignes = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]
    return {x["domaine"] for x in lignes if x.get("choix") == "v2" or x["groupe"] == "vrai_cppap"}


def deja_indexees() -> set[tuple[str, str]]:
    f = SORTIE / "index.jsonl"
    if not f.exists():
        return set()
    return {(x["domaine"], x["horodatage"]) for x in map(json.loads, f.read_text(encoding="utf-8").splitlines())}


def choisir(c: dict, caps: list[tuple[str, int]]) -> list[str]:
    """Vrais médias : la capture la plus proche de chaque date cible.
    Faux sites : la PREMIÈRE après la création (le site à sa naissance) et la PLUS RICHE (la plus grosse page
    archivée, c'est-à-dire le site actif : la dernière tombe souvent après la fermeture, sur un parking)."""
    ts = [t for t, _ in caps]
    if c["groupe"] == "vrai_cppap":
        choix = []
        for cible in DATES_VRAIS:
            proches = [t for t in ts if t[:4] == cible[:4]]
            if proches:
                choix.append(min(proches, key=lambda t: abs(int(t[:8]) - int(cible))))
        return sorted(set(choix))
    apres = [(t, n) for t, n in caps if t[:8] >= c["apres"]]
    if not apres:
        return []
    return sorted({apres[0][0], max(apres, key=lambda x: x[1])[0]})


def collecter() -> None:
    tout, fait, indexees = cibles(), deja_faits(), deja_indexees()
    journal(f"début : {len(tout)} domaines ({Counter(c['groupe'] for c in tout)}), {len(fait)} déjà faits")
    for k, c in enumerate(tout, 1):
        if c["domaine"] in fait:
            continue
        ts = captures(c["domaine"])
        retenues = choisir(c, ts)
        for t in retenues:
            fichier = SORTIE / "pages" / c["domaine"] / f"{t}.html.gz"
            if not fichier.exists():
                brut = obtenir(f"https://web.archive.org/web/{t}id_/http://{c['domaine']}/", binaire=True)
                if brut is None:
                    continue
                fichier.parent.mkdir(parents=True, exist_ok=True)
                fichier.write_bytes(gzip.compress(brut))
            if (c["domaine"], t) in indexees:
                continue
            html = gzip.decompress(fichier.read_bytes()).decode("utf-8", errors="replace")
            with open(SORTIE / "index.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({**c, "horodatage": t, "fichier": str(fichier.relative_to(DATA)), **extraire(html)},
                                   ensure_ascii=False) + "\n")
        with open(SORTIE / "cdx.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({**c, "nb_captures": len(ts), "premiere": ts[0][0] if ts else None,
                                "derniere": ts[-1][0] if ts else None, "retenues": retenues, "choix": "v2"}) + "\n")
        if k % 25 == 0:
            journal(f"{k}/{len(tout)} domaines traités")
    journal("TERMINÉ")
    bilan()


def bilan() -> None:
    cdx = [json.loads(l) for l in (SORTIE / "cdx.jsonl").read_text(encoding="utf-8").splitlines()]
    pages = [json.loads(l) for l in (SORTIE / "index.jsonl").read_text(encoding="utf-8").splitlines()] \
        if (SORTIE / "index.jsonl").exists() else []
    print(f"\n{len(cdx)} domaines interrogés, {len(pages)} pages archivées récupérées")
    for g in ("faux_rrn", "faux_copycop", "vrai_cppap"):
        dg = [x for x in cdx if x["groupe"] == g]
        pg = [x for x in pages if x["groupe"] == g]
        if dg:
            print(f"  {g:<13} {sum(bool(x['retenues']) for x in dg):>4}/{len(dg)} domaines avec au moins une page ; "
                  f"{len(pg)} pages ; texte médian {sorted(x['nb_caracteres'] for x in pg)[len(pg)//2] if pg else 0} car. ; "
                  f"{sum(bool(x['ids_suivi']) for x in pg)} pages avec identifiant de suivi")
    ids = Counter(i for x in pages if x["groupe"].startswith("faux") for i in set(x["ids_suivi"]))
    partages = {i: n for i, n in ids.items() if n > 1}
    print(f"  identifiants de suivi partagés entre pages de faux sites : {len(partages)} {list(partages.items())[:8]}")


if __name__ == "__main__":
    bilan() if "--bilan" in sys.argv else collecter()
