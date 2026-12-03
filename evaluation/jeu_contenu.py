"""Tableau pour régler le score avec le CONTENU : jeu de domaines (jeu_score.py) + mesures tirées des pages archivées.

    python evaluation/jeu_contenu.py     # lancé automatiquement à la fin de collecte_wayback.py ; utilisable à tout moment

Sorties (data/, hors Git) :
    data/evaluation/jeu_contenu/jeu_contenu.csv      une ligne par domaine : indices + MESURES de contenu
    data/evaluation/jeu_contenu/jeu_contenu.jsonl    une ligne par PAGE archivée : le CONTENU lui-même (titre du site,
                                                    titres des articles, texte extrait), avec étiquette et partie

Champs de jeu_contenu.jsonl : domaine, groupe_collecte, etiquette, partie, origine, horodatage (AAAAMMJJhhmmss),
moment (« naissance » = première capture après la création, « active » = page la plus riche ; vrais médias :
« periode_copycop »), vide (parking, installation par défaut…), url_archive (lien Wayback), titre_site, description,
titres (titres d'articles h1-h4, 60 au plus), texte (20 000 caractères au plus), nb_caracteres, ids_suivi.
Règles : séparer entraînement et test PAR DOMAINE (jamais par page) ; contenu de vrais médias : usage d'évaluation
seulement, ni republication, ni Git, ni S3 public ; à effacer à la fin du hackathon (D05).

Colonnes reprises de jeu_score.csv : partie, origine, etiquette, jour, valeurs et statuts des indices (nom,
commune_presse, infra), nb_signaux, note_actuelle. Colonnes de contenu, calculées sans aucune étiquette :
    groupe_collecte      faux_rrn, faux_copycop, vrai_cppap, botte_signalee (pour information : ne JAMAIS en faire une feature)
    a_page               au moins une page archivée récupérée
    page_active          au moins une page avec du contenu (≥ 300 caractères, ni parking, ni installation par défaut,
                         ni avertissement Cloudflare, ni revendeur de domaines)
    nom_dans_page        une page active cite le nom du site (0 : page sans rapport, ex. domaine repris par un autre)
    nb_car_max           texte de la page la plus riche
    nait_vide            la première page après la création est vide, en parking ou une installation par défaut
                         (mise en sommeil ; n'a de sens que pour les domaines suivis depuis leur création)
    nb_ids_suivi         identifiants Google Analytics / Tag Manager / AdSense trouvés
    id_partage_nb        nombre d'AUTRES domaines collectés qui partagent un de ces identifiants
    traces_ia            nombre de formules typiques d'un texte d'IA publié tel quel

Réserves (à rappeler avec tout chiffre) :
- vrai_cppap : ces médias ne passent jamais dans la chaîne (A07 les écarte) ; leurs colonnes d'indices sont vides.
  Ce sont des références légitimes, NON vérifiées comme négatives (CLAUDE.md : la CPPAP n'est pas un ensemble de
  négatifs vérifiés ; ex. docseniors.com repris par du spam). Utiles pour le contenu, à signaler avec tout chiffre.
  Moitié entraînement, moitié test (tirage fixe par domaine).
- botte_signalee : domaines ordinaires des jours CopyCop signalés par eidolon, non vérifiés (« non étiquetés »).
- id_partage_nb dépend de ce qui a été collecté (les faux sites y sont surreprésentés) : indicatif.
- traces_ia : formules repérées en lisant PROPAGIA (CopyCop) → CopyCop n'est pas un test indépendant pour elles.
"""
from __future__ import annotations

import csv
import gzip
import json
import re
import zlib
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
WAYBACK = DATA / "evaluation" / "wayback"
JEU = DATA / "evaluation" / "jeu_score" / "jeu_score.csv"
SORTIE = DATA / "evaluation" / "jeu_contenu"

VIDE = re.compile(r"hello world|welcome to wordpress|sample page|parking|for sale|à vendre|index of /|not a robot|"
                  r"renew now|registered at|do you own this domain|site non publi|не опубликован|coming soon|"
                  r"under construction|en construction|"
                  r"my wordpress blog|just another wordpress site|suspected phishing|attention required|just a moment\.\.\.|checking your browser|cloudflare ray id|"
                  r"this domain (?:is|may be|has)|domain (?:name )?(?:is )?for sale|buy this domain|parked (?:free|domain)|"
                  r"sedo|dan\.com|afternic|godaddy|website (?:has been|is) (?:seized|suspended)|account suspended", re.I)
TRACES_IA = re.compile(r"je suis désolé, mais je ne peux|en tant qu.(?:ia|assistant|modèle)|voici (?:un|une|le|la) "
                       r"(?:article|version|texte|réécriture)|a été réécrit|réécrit dans un style|un titre :|"
                       r"\*\*titre|as an ai|i'm sorry, but i can", re.I)
COLONNES_CONTENU = ["groupe_collecte", "a_page", "page_active", "nom_dans_page", "nb_car_max", "nait_vide",
                    "nb_ids_suivi", "id_partage_nb", "traces_ia"]


class _Titres(HTMLParser):
    """Titres d'articles : texte des balises h1 à h4 (les thèmes WordPress y mettent les titres des articles)."""
    def __init__(self):
        super().__init__()
        self.titres, self._dans = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4"):
            self._dans += 1
            self.titres.append("")

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4") and self._dans:
            self._dans -= 1

    def handle_data(self, data):
        if self._dans and self.titres:
            self.titres[-1] += data


def titres_articles(html: str, maximum: int = 60) -> list[str]:
    p = _Titres()
    try:
        p.feed(html)
    except Exception:  # noqa: BLE001 — page cassée : ce qui a été lu suffit
        pass
    vus, out = set(), []
    for t in (" ".join(x.split()) for x in p.titres):
        if 15 <= len(t) <= 250 and t.lower() not in vus:
            vus.add(t.lower())
            out.append(t)
    return out[:maximum]


def _sans_accents(t: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


def nom_dans_page(domaine: str, p: dict) -> bool:
    """Le titre ou le début du texte cite-t-il le nom du site (ou l'un de ses mots d'au moins 4 lettres) ?
    Faux pour une page sans rapport : domaine repris par un autre (spam), modèle recopié d'un autre site."""
    label = domaine.split(".")[0]
    morceaux = [m for m in re.split(r"[-_0-9]", label) if len(m) >= 4] or [label]
    t = _sans_accents(f"{p['titre']} {p['texte'][:3000]}").replace(" ", "").replace("-", "")
    return label.replace("-", "") in t or any(m in t for m in morceaux)


def vide(p: dict) -> bool:
    return p["nb_caracteres"] < 300 or bool(VIDE.search(f"{p['titre']} {p['texte'][:600]}"))


def texte_complet(p: dict) -> str:
    """Texte de la page entière (l'index n'en garde que 20 000 caractères)."""
    f = DATA / p["fichier"]
    try:
        return gzip.decompress(f.read_bytes()).decode("utf-8", errors="replace")
    except (OSError, EOFError, zlib.error):
        return p["texte"]


def _jsonl(motif: str) -> list[dict]:
    """Lignes de cdx*.jsonl ou index*.jsonl ; une ligne incomplète (écriture en cours) est ignorée."""
    out = []
    for f in sorted(WAYBACK.glob(motif)):
        for l in f.read_text(encoding="utf-8").split("\n"):
            if l.strip():
                try:
                    out.append(json.loads(l))
                except json.JSONDecodeError:
                    pass
    return out


def mesures() -> dict[str, dict]:
    pages = defaultdict(list)
    if True:
        vus = set()
        for x in _jsonl("index*.jsonl"):
            if (x["domaine"], x["horodatage"]) not in vus:
                vus.add((x["domaine"], x["horodatage"]))
                pages[x["domaine"]].append(x)
    groupes = {x["domaine"]: x["groupe"] for x in _jsonl("cdx*.jsonl")}
    ids = {d: {i for p in ps for i in p["ids_suivi"]} for d, ps in pages.items()}
    porteurs = defaultdict(set)
    for d, s in ids.items():
        for i in s:
            porteurs[i].add(d)
    out = {}
    for d, g in groupes.items():
        ps = sorted(pages.get(d, []), key=lambda p: p["horodatage"])
        actives = [p for p in ps if not vide(p)]
        riche = max(ps, key=lambda p: p["nb_caracteres"]) if ps else None
        out[d] = {
            "groupe_collecte": g, "a_page": int(bool(ps)), "page_active": int(bool(actives)),
            "nom_dans_page": "" if not actives else int(any(nom_dans_page(d, x) for x in actives)),
            "nb_car_max": riche["nb_caracteres"] if riche else 0,
            "nait_vide": "" if not ps or g == "vrai_cppap" else int(vide(ps[0])),
            "nb_ids_suivi": len(ids.get(d, ())),
            "id_partage_nb": len({o for i in ids.get(d, ()) for o in porteurs[i]} - {d}),
            "traces_ia": len(TRACES_IA.findall(texte_complet(riche))) if riche else 0,
        }
    return out


def textes(bases: dict[str, dict]) -> int:
    """jeu_contenu.jsonl : une ligne par page archivée, avec son contenu, pour les domaines de jeu_contenu.csv."""
    pages = defaultdict(dict)
    for x in _jsonl("index*.jsonl"):
        pages[x["domaine"]][x["horodatage"]] = x
    n = 0
    with open(SORTIE / "jeu_contenu.jsonl", "w", encoding="utf-8") as out:
        for d, base in sorted(bases.items()):
            ps = [pages[d][t] for t in sorted(pages.get(d, {}))]
            if not ps:
                continue
            riche = max(ps, key=lambda p: p["nb_caracteres"])
            for k, p in enumerate(ps):
                if base["groupe_collecte"] == "vrai_cppap":
                    moment = "periode_copycop"
                else:
                    moment = "naissance" if k == 0 else ("active" if p is riche else "autre")
                out.write(json.dumps({
                    "domaine": d, "groupe_collecte": base["groupe_collecte"], "etiquette": int(base["etiquette"] or 0),
                    "partie": base["partie"], "origine": base["origine"], "horodatage": p["horodatage"], "moment": moment,
                    "vide": vide(p), "url_archive": f"https://web.archive.org/web/{p['horodatage']}/http://{d}/",
                    "titre_site": p["titre"], "description": p["description"], "titres": titres_articles(texte_complet(p)),
                    "texte": p["texte"], "nb_caracteres": p["nb_caracteres"], "ids_suivi": p["ids_suivi"],
                    "nom_dans_page": nom_dans_page(d, p),
                }, ensure_ascii=False) + "\n")
                n += 1
    return n


def main() -> None:
    m = mesures()
    jeu = {}
    with open(JEU, encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        colonnes = lecteur.fieldnames
        for l in lecteur:
            # Un domaine présent en entraînement ET en validation/test (recréé en 2026) : la ligne hors
            # entraînement l'emporte, sinon le contenu d'un faux site de test fuirait vers l'entraînement.
            if l["domaine"] in m and (l["domaine"] not in jeu or jeu[l["domaine"]]["partie"] == "entrainement"):
                jeu[l["domaine"]] = l
    lignes = []
    for d, c in sorted(m.items()):
        if d in jeu:
            base = jeu[d]
        elif c["groupe_collecte"] == "vrai_cppap":
            base = {k: "" for k in colonnes}
            base.update(domaine=d, etiquette=0, origine="vrai_cppap",
                        partie="entrainement" if zlib.crc32(d.encode()) % 2 == 0 else "test_vrais")
        else:
            continue  # domaine collecté mais absent du jeu de domaines (non daté, hors rejeu)
        lignes.append({**base, **c})
    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "jeu_contenu.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(colonnes) + COLONNES_CONTENU)
        w.writeheader()
        w.writerows(lignes)
    n_pages = textes({l["domaine"]: l for l in lignes})
    print(f"{n_pages} pages avec leur contenu → {SORTIE / 'jeu_contenu.jsonl'}")
    bilan = defaultdict(lambda: [0, 0, 0])
    for l in lignes:
        b = bilan[(l["partie"], l["groupe_collecte"])]
        b[0] += 1
        b[1] += int(l["page_active"])
        b[2] += 1 if l["nait_vide"] == 1 else 0
    print(f"\n{len(lignes)} domaines → {SORTIE / 'jeu_contenu.csv'}")
    print(f"  {'partie':<14}{'groupe':<16}{'domaines':>9}{'page active':>13}{'naît vide':>11}")
    for (p, g), (n, a, v) in sorted(bilan.items()):
        print(f"  {p:<14}{g:<16}{n:>9}{a:>13}{v:>11}")


if __name__ == "__main__":
    main()
