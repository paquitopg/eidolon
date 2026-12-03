"""Collecte Wayback Machine (Internet Archive) : pages archivées des faux sites connus et de vrais médias.

But : constituer un jeu de CONTENU cohérent (faux / vrais, mêmes périodes) et observer ce que les noms seuls
ne montrent pas : titre, texte, identifiants Google Analytics / Tag Manager partagés, date d'activation.

    python evaluation/collecte_wayback.py            # reprenable : ce qui est déjà téléchargé est sauté
    python evaluation/collecte_wayback.py --partie 0/2 & python evaluation/collecte_wayback.py --partie 1/2   # en parallèle
    python evaluation/collecte_wayback.py --bilan
    python evaluation/collecte_wayback.py --reextraire   # après une correction de l'extraction, sans réseau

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
import http.client
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import Counter
from html.parser import HTMLParser
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
SORTIE = DATA / "evaluation" / "wayback"
PAUSE = 1.5
TIMEOUT = 30  # secondes : une page plus lente échoue presque toujours de toute façon
AGENT = "eidolon-hackathon/0.1 (recherche, collecte lente)"
NB_VRAIS = 200
NB_BOTTE = 200
DATES_VRAIS = ("20251031",)  # période CopyCop (la date « période RRN », 20230615, a été retirée : la moins utile)
RE_GA = re.compile(r"\b(UA-\d{4,10}-\d{1,4}|G-[A-Z0-9]{8,12}|GTM-[A-Z0-9]{5,9}|ca-pub-\d{10,20})\b")


def journal(msg: str) -> None:
    ligne = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(ligne, flush=True)
    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "journal.log", "a", encoding="utf-8") as f:
        f.write(ligne + "\n")


class Abandon(Exception):
    """La Wayback Machine n'a pas répondu (panne, refus de débit) : on ne sait PAS si la page existe.
    Le domaine n'est pas marqué terminé : la prochaine collecte le retente."""


def obtenir(url: str, binaire: bool = False, avec_url: bool = False):
    """Une page de la Wayback Machine, ou None si elle n'existe pas (ou (None, None) avec avec_url).

    - 429 « trop de requêtes » : on attend le délai demandé (Retry-After, 60 s au plus par défaut), 4 essais :
      c'est le seul cas où insister est utile, et le seul qui protège d'un blocage ;
    - erreur de la page elle-même (5xx, délai dépassé, connexion coupée) : 2 essais courts, puis Abandon ;
    - 403 / 404 / 410 : None tout de suite (la page n'existe pas : c'est une réponse, pas un échec).
    """
    rien = (None, None) if avec_url else None
    essais_page, essais_debit = 0, 0
    while True:
        time.sleep(PAUSE)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read()
                if data[:2] == b"\x1f\x8b":  # page archivée encore compressée (gzip d'origine)
                    try:
                        data = gzip.decompress(data)
                    except (OSError, EOFError):
                        pass
                corps = data if binaire else data.decode("utf-8", errors="replace")
                return (corps, r.geturl()) if avec_url else corps
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                return rien
            if e.code == 429:
                essais_debit += 1
                if essais_debit > 4:
                    journal(f"  abandon après 4 refus de débit ({url[:80]})")
                    raise Abandon(url)
                ra = e.headers.get("Retry-After") or ""
                attente = min(int(ra) if ra.isdigit() else 60, 300)  # Retry-After peut aussi être une date
                journal(f"  429 : attente {attente} s ({url[:80]})")
                time.sleep(attente)
                continue
            raison = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, http.client.HTTPException, ValueError) as e:
            raison = type(e).__name__  # HTTPException : réponse mal formée (ex. plus de 100 en-têtes)
        essais_page += 1
        if essais_page >= 2:
            journal(f"  abandon ({raison}) : {url[:80]}")
            raise Abandon(url)
        journal(f"  {raison} : nouvel essai dans 10 s ({url[:80]})")
        time.sleep(10)


RE_TS = re.compile(r"/web/(\d{14})")
ECART_MAX_JOURS = 120  # une page « proche » plus éloignée de la date cible n'est pas gardée (période différente)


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


VIDES = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
EXCLUS = {"script", "style", "noscript", "nav", "footer"}


class Extraire(HTMLParser):
    """Titre, description et texte visible, sans scripts, menus (nav) ni pied de page (footer).
    Les éléments vides (img, br, hr, meta…) n'ont pas de fermeture : jamais empilés. Une fermeture referme aussi
    les balises restées ouvertes au-dessus d'elle (<p>, <li> sans fin)."""
    def __init__(self):
        super().__init__()
        self.titre, self.texte, self.description, self._pile, self._titre_en_cours = "", [], "", [], False

    def handle_starttag(self, tag, attrs):
        if tag not in VIDES:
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
        if tag in self._pile:
            while self._pile.pop() != tag:
                pass

    def handle_data(self, data):
        if self._titre_en_cours:
            self.titre += data
        elif not EXCLUS.intersection(self._pile):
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
    # Non étiquetés réalistes du contenu (non vérifiés) : domaines ordinaires des jours CopyCop qu'eidolon signale (au moins un indice).
    # En production, l'indice de contenu ne voit que des domaines signalés : c'est à eux qu'il faut comparer.
    jeu = DATA / "evaluation" / "jeu_score" / "jeu_score.csv"
    if jeu.exists():
        with open(jeu, encoding="utf-8") as f:
            botte = sorted((l["domaine"], l["jour"]) for l in csv.DictReader(f)
                           if l["origine"] == "copycop_botte" and int(l["nb_signaux"]) >= 1)
        for d, jour in random.Random(0).sample(botte, min(NB_BOTTE, len(botte))):
            out.append({"domaine": d, "groupe": "botte_signalee", "apres": (date.fromisoformat(jour) - timedelta(days=1)).strftime("%Y%m%d"),
                        "categorie": "non_etiquete"})
    # Ordre : le jeu de contenu (CopyCop, vrais, botte), puis RRN 2022 (ENTRAÎNEMENT de Dan, en entier), puis RRN 2023-2025.
    def rang(c):
        if c["groupe"] == "faux_rrn":
            return 3 if c["apres"][:4] == "2022" else 4
        return {"faux_copycop": 0, "vrai_cppap": 1, "botte_signalee": 2}[c["groupe"]]
    return sorted(out, key=rang)


SUFFIXE = ""  # « .part0 », « .part1 »… quand la collecte tourne en plusieurs parties (--partie i/n)


def lignes_jsonl(motif: str) -> list[dict]:
    """Toutes les lignes de cdx*.jsonl ou index*.jsonl (une collecte en plusieurs parties écrit plusieurs fichiers)."""
    out = []
    for f in sorted(SORTIE.glob(motif)):
        for l in f.read_text(encoding="utf-8").split("\n"):
            if l.strip():
                try:
                    out.append(json.loads(l))
                except json.JSONDecodeError:
                    pass  # ligne en cours d'écriture par une autre partie : elle sera lue au prochain passage
    return out


def _ligne_sure(x: dict) -> bool:
    """Une ligne cdx dont le résultat est sûr. Les lignes écrites depuis la gestion des abandons portent
    complet = True. Les plus anciennes ne distinguaient pas « rien d'archivé » de « Wayback en panne » : sans
    capture, ou avec une page retenue absente du disque, elles sont reprises."""
    if x.get("choix") != "v2":
        return False  # règle de choix antérieure à « première + plus riche »
    if x.get("complet"):
        return True
    return x["nb_captures"] > 0 and all((SORTIE / "pages" / x["domaine"] / f"{t}.html.gz").exists()
                                        for t in x["retenues"])


def deja_faits() -> set[str]:
    """Domaines terminés : au moins une ligne cdx sûre. Les autres sont repris ; les pages déjà sur le disque
    ne sont pas retéléchargées."""
    return {x["domaine"] for x in lignes_jsonl("cdx*.jsonl") if _ligne_sure(x)}


def lignes_cdx() -> list[dict]:
    """Une ligne cdx par domaine : la plus sûre (complète d'abord, puis celle qui a le plus de pages)."""
    par = {}
    for x in lignes_jsonl("cdx*.jsonl"):
        cle = (_ligne_sure(x), bool(x.get("complet")), len(x.get("retenues") or []))
        if x["domaine"] not in par or cle >= par[x["domaine"]][0]:
            par[x["domaine"]] = (cle, x)
    return [x for _, x in par.values()]


def deja_indexees() -> set[tuple[str, str]]:
    return {(x["domaine"], x["horodatage"]) for x in lignes_jsonl("index*.jsonl")}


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


def pages_proches(c: dict) -> tuple[list[str], int]:
    """Vrais médias : la Wayback Machine redirige vers la capture la plus proche d'une date ; une requête par date.
    Renvoie les horodatages gardés (écart ≤ ECART_MAX_JOURS) ; les pages sont écrites au passage."""
    gardes = []
    for cible in DATES_VRAIS:
        brut, url = obtenir(f"https://web.archive.org/web/{cible}id_/http://{c['domaine']}/", binaire=True, avec_url=True)
        m = RE_TS.search(url or "")
        if brut is None or not m:
            continue
        t = m.group(1)
        if abs((date(int(t[:4]), int(t[4:6]), int(t[6:8])) - date(int(cible[:4]), int(cible[4:6]), int(cible[6:8]))).days) > ECART_MAX_JOURS:
            continue
        f = SORTIE / "pages" / c["domaine"] / f"{t}.html.gz"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(gzip.compress(brut))
        gardes.append(t)
    return sorted(set(gardes)), len(gardes)


def collecter(partie: int = 0, parties: int = 1) -> None:
    global SUFFIXE
    SUFFIXE = f".part{partie}" if parties > 1 else ""
    tout, fait, indexees = cibles(), deja_faits(), deja_indexees()
    tout = [c for k, c in enumerate(tout) if k % parties == partie]  # répartition fixe : chaque domaine dans une seule partie
    journal(f"début : {len(tout)} domaines ({Counter(c['groupe'] for c in tout)}), {len(fait)} déjà faits")
    for k, c in enumerate(tout, 1):
        if c["domaine"] in fait:
            continue
        try:
            if c["groupe"] == "vrai_cppap":
                retenues, n = pages_proches(c)
                ts = [(t, 0) for t in retenues]
            else:
                ts = captures(c["domaine"])
                retenues = choisir(c, ts)
        except Exception as exc:  # noqa: BLE001 — un domaine fautif ne doit jamais arrêter la collecte
            journal(f"  domaine sauté, à retenter ({type(exc).__name__}) : {c['domaine']}")
            continue  # aucune ligne cdx : la prochaine collecte le reprend
        complet = True
        for t in retenues:
            fichier = SORTIE / "pages" / c["domaine"] / f"{t}.html.gz"
            if not fichier.exists():
                try:
                    brut = obtenir(f"https://web.archive.org/web/{t}id_/http://{c['domaine']}/", binaire=True)
                except Abandon:
                    complet = False
                    continue
                if brut is None:
                    continue
                fichier.parent.mkdir(parents=True, exist_ok=True)
                fichier.write_bytes(gzip.compress(brut))
            if (c["domaine"], t) in indexees:
                continue
            html = gzip.decompress(fichier.read_bytes()).decode("utf-8", errors="replace")
            with open(SORTIE / f"index{SUFFIXE}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({**c, "horodatage": t, "fichier": str(fichier.relative_to(DATA)), **extraire(html)},
                                   ensure_ascii=False) + "\n")
        with open(SORTIE / f"cdx{SUFFIXE}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({**c, "nb_captures": len(ts), "premiere": ts[0][0] if ts else None,
                                "derniere": ts[-1][0] if ts else None, "retenues": retenues, "choix": "v2",
                                "complet": complet}) + "\n")
        if k % 25 == 0:
            journal(f"{k}/{len(tout)} domaines traités")
    journal("TERMINÉ")
    bilan()
    _jeu_contenu()


def _jeu_contenu() -> None:
    """Le tableau pour régler le score, construit automatiquement à la fin (marche aussi avec python -I)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import jeu_contenu
    jeu_contenu.main()


def reextraire() -> None:
    """Recalcule titre, texte et identifiants de toutes les pages déjà téléchargées (après une correction de
    l'extraction), sans rien redemander à la Wayback Machine. Réécrit index*.jsonl, puis jeu_contenu."""
    for f in sorted(SORTIE.glob("index*.jsonl")):
        lignes, n = [], 0
        for l in f.read_text(encoding="utf-8").split("\n"):
            try:
                x = json.loads(l)
            except json.JSONDecodeError:
                continue  # ligne vide ou incomplète
            try:
                html = gzip.decompress((DATA / x["fichier"]).read_bytes()).decode("utf-8", errors="replace")
                x.update(extraire(html))
                n += 1
            except (OSError, EOFError, zlib.error):
                pass  # page illisible : ancienne extraction gardée
            lignes.append(json.dumps(x, ensure_ascii=False))
        tmp = f.with_suffix(".tmp")
        tmp.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        tmp.replace(f)
        print(f"{f.name} : {n} pages réextraites")
    bilan()
    _jeu_contenu()


def bilan() -> None:
    cdx, pages = lignes_cdx(), lignes_jsonl("index*.jsonl")
    print(f"\n{len(cdx)} domaines interrogés, {len(pages)} pages archivées récupérées")
    for g in ("faux_rrn", "faux_copycop", "vrai_cppap", "botte_signalee"):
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
    if "--bilan" in sys.argv:
        bilan()
    elif "--reextraire" in sys.argv:
        reextraire()
    else:
        i, n = 0, 1
        if "--partie" in sys.argv:  # ex. --partie 0/2 et --partie 1/2 : deux collectes en parallèle, sans conflit
            i, n = map(int, sys.argv[sys.argv.index("--partie") + 1].split("/"))
        collecter(i, n)
