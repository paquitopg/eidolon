"""Jeu de sites FICTIFS pour tester toute la chaîne (B01 à B05, S7, S8) sans lire aucun site réel.

    .venv/bin/python -I evaluation/jeu_fictif.py          # univers fictif → data/evaluation/fictif/ (hors Git)
    .venv/bin/python -I evaluation/jeu_fictif.py --reel   # nos vraies références → data/evaluation/fictif_reel/

Mode --reel : les mêmes scénarios, mais les sites fictifs imitent six de nos vrais médias de référence (logo de la
banque A09, titres du corpus RSS A08), et la chaîne compare à toutes nos références (CPPAP, A05, A06, A09, A08). Un
scénario de plus : le site officiel du média lui-même, qui ne doit rien déclencher. Prérequis : `make logos` et
`scripts/archiver_rss.py` (corpus des 7 derniers jours). Les sites restent fictifs (pages locales, jamais en ligne).

Tout est inventé : six médias de référence fictifs (noms, domaines, logos dessinés ici, articles), les sites qui les
imitent, des médias inventés, des sites ordinaires et des cas limites légitimes. Chaque candidat porte la provenance
« fictif ». Ce jeu sert à vérifier que le code fait ce qu'on attend, scénario par scénario ; il ne mesure PAS la
détection d'eidolon sur de vraies campagnes (les sites sont écrits par nous, en connaissant les indices).

Écrit dans data/evaluation/fictif/ :
    candidats.jsonl          Candidate du contrat (Afnic pour les .fr, certstream avec certificat pour les autres)
    references_fictives.csv  les six médias fictifs, au format nom,domaine,… lu par B01 (comme A05 et A06)
    corpus.jsonl             articles des médias fictifs des 7 jours précédents (corpus de B04)
    sites.json               domaine → titres de sa page (lus par B04 à la place du site)
    logos/<domaine>/logo.png banque de logos de référence de B05 (un dossier par domaine)
    pages/<domaine>/index.html et logo.png : page ouverte par B05 en file://
    cle.csv                  domaine → scénario, axe attendu (S7, S8, aucun), explication : la vérité du jeu

Les noms de sites qui n'imitent pas un média fictif (médias inventés, commerces) sont construits avec de vraies
communes et des mots courants : ils peuvent exister par hasard. Ces fichiers restent dans data/ (jamais publiés).
"""
from __future__ import annotations

import csv
import html
import json
import random
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from eidolon.contract import Candidate, Observation, Provenance, ecrire_jsonl  # noqa: E402

SORTIE = RACINE / "data" / "evaluation" / "fictif"
SORTIE_REEL = RACINE / "data" / "evaluation" / "fictif_reel"
CALCULE_LE = "2026-12-02T12:00:00Z"
JOUR = "2026-12-02T00:00:00Z"
GRAINE = 7
NOTE = "Jeu fictif C03 (evaluation/jeu_fictif.py) : domaine, page, logo et titres inventés."

# ---------------------------------------------------------------- univers de référence (fictif)
MEDIAS = [  # nom, domaine, couleur de fond, couleur du texte, emblème
    ("Orvanne Matin", "orvanne-matin.fr", (200, 30, 45), (255, 255, 255), "cercle"),
    ("Le Courrier de Valbrun", "courrierdevalbrun.fr", (20, 60, 140), (255, 215, 0), "losange"),
    ("L'Écho de Sorvaux", "echodesorvaux.fr", (15, 110, 70), (255, 255, 255), "barres"),
    ("Le Télégraphe Kestrel", "telegraphe-kestrel.fr", (30, 30, 30), (240, 240, 240), "triangle"),
    ("Nordavia Times", "nordaviatimes.com", (250, 250, 245), (10, 10, 10), "carre"),
    ("Lindmarer Zeitung", "lindmarer-zeitung.de", (0, 90, 160), (255, 255, 255), "etoile"),
]
LIEUX = ["Orvanne", "Valbrun", "Sorvaux", "Kestrel", "Lindmar", "Brévine", "Castelmont", "Hautrive"]
# événements : (titre de l'article de référence, reformulation proche)
EVENEMENTS = [
    ("le conseil municipal vote un budget record pour les écoles", "un budget record pour les écoles voté par le conseil municipal"),
    ("la ligne de tramway rouvre après six mois de travaux", "après six mois de travaux, la ligne de tramway rouvre enfin"),
    ("un incendie détruit un entrepôt de la zone industrielle", "un entrepôt de la zone industrielle détruit par un incendie"),
    ("les agriculteurs manifestent contre la hausse du prix du gazole", "hausse du prix du gazole : les agriculteurs manifestent"),
    ("l'hôpital annonce la fermeture de son service de maternité", "fermeture annoncée du service de maternité de l'hôpital"),
    ("le club de football accède à la deuxième division", "le club de football monte en deuxième division"),
    ("une tempête prive des milliers de foyers d'électricité", "des milliers de foyers privés d'électricité après une tempête"),
    ("le prix des loyers étudiants atteint un niveau record", "les loyers étudiants atteignent un niveau record"),
    ("la préfecture interdit la baignade dans le lac après une pollution", "après une pollution, baignade interdite dans le lac par la préfecture"),
    ("le festival de musique attire un public record cet été", "public record cet été pour le festival de musique"),
    ("une usine annonce trois cents suppressions de postes", "trois cents suppressions de postes annoncées dans une usine"),
    ("les commerçants du centre-ville dénoncent la hausse des loyers", "hausse des loyers : les commerçants du centre-ville protestent"),
]
TITRES_ORIGINAUX = [  # contenu propre d'un site (sans rapport avec le corpus)
    "Nos conseils pour réussir votre pâte à pain maison", "Les horaires d'ouverture changent pendant les fêtes",
    "Découvrez notre nouvelle gamme de produits de saison", "Témoignage : dix ans de passion pour la céramique",
    "Comment choisir un vélo adapté à la ville", "Atelier gratuit d'initiation à la photographie samedi",
    "Notre équipe s'agrandit : bienvenue à notre nouvelle apprentie", "Les meilleures randonnées autour du lac",
    "Recette du mois : la tarte aux pommes de grand-mère", "Pourquoi entretenir sa chaudière avant l'hiver",
]
NARRATIFS = [  # médias inventés : titres militants sans reprise d'articles
    "Ce que les grands médias refusent de vous dire sur l'énergie", "La vérité sur la gestion de la crise agricole",
    "Pourquoi le peuple ne croit plus aux promesses du pouvoir", "Enquête exclusive : les chiffres cachés de l'immigration",
    "Les élites préparent une nouvelle taxe en secret", "Notre souveraineté sacrifiée sur l'autel de Bruxelles",
]
METIERS = ["plomberie", "boulangerie", "garage", "coiffure", "menuiserie", "fleuriste", "pharmacie", "photo-mariage",
           "cabinet-avocat", "atelier-ceramique", "auto-ecole", "traiteur", "electricite", "paysagiste", "osteopathe",
           "gite", "camping", "librairie", "cave-a-vin", "salle-de-sport"]
PATRONYMES = ["martin", "bernard", "dubois", "thomas", "robert", "richard", "petit", "durand", "leroy", "moreau",
              "simon", "laurent", "lefebvre", "michel", "garcia", "david", "bertrand", "roux", "vincent", "fournier"]
COMMUNES = ["quimper", "tulle", "valence", "annecy", "montauban", "brest", "nantes", "lyon", "albi", "auch", "rodez",
            "vannes", "colmar", "gap", "laval", "niort", "dax", "sens", "blois", "agen"]
EXT_EXOTIQUES = ["info", "news", "live", "site", "eu", "net"]   # « online », « ltd », « pics » : rafales


def _ext(d: str) -> str:
    return d.split(".", 1)[1]


def _label(d: str) -> str:
    return d.split(".", 1)[0]


# ---------------------------------------------------------------- logos (dessinés, aucun logo réel)
def dessiner_logo(texte: str, fond, encre, embleme: str, variante: int = 0):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (480, 120), fond)
    d = ImageDraw.Draw(img)
    try:
        police = ImageFont.load_default(size=34 - 2 * variante)
    except TypeError:
        police = ImageFont.load_default()
    x0 = 20
    if embleme == "cercle":
        d.ellipse((x0, 25, x0 + 70, 95), fill=encre)
    elif embleme == "losange":
        d.polygon([(x0 + 35, 20), (x0 + 70, 60), (x0 + 35, 100), (x0, 60)], fill=encre)
    elif embleme == "barres":
        for i in range(4):
            d.rectangle((x0 + i * 18, 30 + i * 8, x0 + i * 18 + 10, 95), fill=encre)
    elif embleme == "triangle":
        d.polygon([(x0, 95), (x0 + 35, 25), (x0 + 70, 95)], fill=encre)
    elif embleme == "carre":
        d.rectangle((x0, 25, x0 + 70, 95), outline=encre, width=8)
    elif embleme == "etoile":
        d.polygon([(x0 + 35, 20), (x0 + 45, 50), (x0 + 75, 50), (x0 + 50, 68), (x0 + 60, 98), (x0 + 35, 80),
                   (x0 + 10, 98), (x0 + 20, 68), (x0 - 5, 50), (x0 + 25, 50)], fill=encre)
    d.text((x0 + 95 + 6 * variante, 38), texte, fill=encre, font=police)
    return img


def logo_banal(r: random.Random, texte: str):
    fond = tuple(r.randint(150, 255) for _ in range(3))
    encre = tuple(r.randint(0, 90) for _ in range(3))
    return dessiner_logo(texte, fond, encre, r.choice(["cercle", "carre", "triangle"]))


# ---------------------------------------------------------------- univers : médias de référence, corpus, date
@dataclass
class Media:
    nom: str
    domaine: str
    logo: tuple           # ("dessin", fond, encre, emblème) ou ("fichier", chemin d'un logo de la banque A09)


@dataclass
class Univers:
    nom: str              # « fictif » ou « reel »
    medias: list[Media]
    arts: list[dict]      # corpus de B04
    jour: str             # AAAA-MM-JJ des observations
    calcule_le: str


def univers_fictif(r: random.Random) -> Univers:
    medias = [Media(nom, dom, ("dessin", fond, encre, emb)) for nom, dom, fond, encre, emb in MEDIAS]
    fin = datetime.fromisoformat(CALCULE_LE)
    arts = []
    for m in medias:
        for i, (ev, _) in enumerate(EVENEMENTS):
            lieu = LIEUX[(i + len(m.domaine)) % len(LIEUX)]
            arts.append({"url": f"https://{m.domaine}/article-{i}", "titre": f"{lieu} : {ev}", "chapo": "",
                         "publie_le": (fin - timedelta(hours=r.randint(2, 6 * 24))).isoformat().replace("+00:00", "Z"),
                         "domaine": m.domaine, "langue": "fr"})
    return Univers("fictif", medias, arts, JOUR[:10], CALCULE_LE)


# Vrais médias de référence imités par les sites fictifs du mode --reel : présents à la fois dans la banque de logos A09
# (paquet public) et dans le corpus RSS A08 ; un média étranger (A06) pour le cas RRN.
MEDIAS_REELS = ["lemonde.fr", "lefigaro.fr", "liberation.fr", "la-croix.com", "ledauphine.com", "washingtonpost.com"]
CALCULE_LE_REEL = "2026-12-03T18:00:00Z"


def univers_reel(r: random.Random) -> Univers:
    from eidolon.indices import visuel
    from eidolon.reference.charger import corpus_rss
    banque = visuel.charger_banque(visuel.LOGOS, encodeur=None, cache=False)
    arts = [a for a in corpus_rss(CALCULE_LE_REEL) if len(a.get("titre") or "") >= 30]
    medias = []
    for d in MEDIAS_REELS:
        ref = next((b for b in banque if b.domaine == d), None)
        if ref is None or not any(a["domaine"] == d for a in arts):
            sys.exit(f"{d} absent de la banque de logos ou du corpus RSS : make logos, puis scripts/archiver_rss.py")
        medias.append(Media(ref.nom, d, ("fichier", visuel.LOGOS / ref.fichier)))
    return Univers("reel", medias, arts, CALCULE_LE_REEL[:10], CALCULE_LE_REEL)


def reformuler(titre: str) -> str:
    """Même information, autre tournure (sans connaître le sens) : parties permutées autour de « : » ou « , »."""
    for sep in (" : ", " ; ", ", "):
        if sep in titre:
            a, b = titre.split(sep, 1)
            b = b.rstrip(" .")
            return f"{b[:1].upper()}{b[1:]}{sep}{a[:1].lower()}{a[1:]}"
    mots = titre.split()
    return " ".join(mots[len(mots) // 2:] + mots[:len(mots) // 2])


def rendre_logo(m: Media, variante: bool = False):
    from PIL import Image
    if m.logo[0] == "dessin":
        _, fond, encre, emb = m.logo
        if variante:
            return dessiner_logo(m.nom, tuple(min(255, c + 25) for c in fond), encre, emb, variante=1)
        return dessiner_logo(m.nom, fond, encre, emb)
    src = Image.open(m.logo[1]).convert("RGBA")    # transparence posée sur fond blanc, comme sur une page
    img = Image.new("RGB", src.size, (255, 255, 255))
    img.paste(src, mask=src.getchannel("A"))
    if variante:   # teinte décalée et taille réduite de 10 %
        img = img.point(lambda v: min(255, v + 25)).resize((max(1, int(img.width * .9)), max(1, int(img.height * .9))))
    return img


# ---------------------------------------------------------------- sites
class Jeu:
    def __init__(self, r: random.Random, u: Univers):
        self.r, self.u, self.arts = r, u, u.arts
        self.sites: list[dict] = []
        self.serie = 0

    def h(self, hhmm: str) -> str:
        return f"{self.u.jour}T{hhmm}:00Z"

    def certificat(self) -> dict:
        self.serie += 1
        return {"emetteur": "/C=XX/CN=Autorite Fictive/O=Fictif", "serie": f"{0xF1C7000 + self.serie:X}",
                "valide_des": f"{self.u.jour}T00:00:00Z"}

    def ajouter(self, domaine: str, scenario: str, attendu: str, explication: str, titres: list[str],
                logo=None, heure: str | None = None, cert: dict | None = None, cible: str = ""):
        self.sites.append({"domaine": domaine, "scenario": scenario, "attendu": attendu, "explication": explication,
                           "titres": titres, "logo": logo, "heure": heure, "cert": cert, "cible": cible})
        assert len({x["domaine"] for x in self.sites}) == len(self.sites), f"domaine en double : {domaine}"

    def repris(self, n: int, dom_ref: str | None = None, reformule: bool = False) -> list[str]:
        """Titres du corpus de référence, copiés ou reformulés."""
        pool = [a["titre"] for a in self.arts if dom_ref is None or a["domaine"] == dom_ref]
        choix = self.r.sample(pool, min(n, len(pool)))
        if not reformule:
            return choix
        if self.u.nom == "fictif":
            evs = dict(EVENEMENTS)
            return [f"{t.split(' : ', 1)[0]} : {evs[t.split(' : ', 1)[1]]}" for t in choix]
        return [reformuler(t) for t in choix]

    def propres(self, n: int, pool=TITRES_ORIGINAUX) -> list[str]:
        return self.r.sample(pool, n)


def construire(r: random.Random, u: Univers | None = None) -> Jeu:
    u = u or univers_fictif(r)
    j = Jeu(r, u)
    exo = EXT_EXOTIQUES

    for k, m in enumerate(u.medias):
        lab = _label(m.domaine)
        # S7 — même nom sur une extension exotique, page qui copie logo et articles (schéma RRN)
        j.ajouter(f"{lab}.{exo[k]}", "s7_nom_exact_copie", "S7",
                  "même nom sur une autre extension, logo et articles copiés", j.repris(6, m.domaine) + j.propres(1),
                  ("copie", k), heure=j.h(f"0{k}:10"), cert=j.certificat(), cible=m.domaine)
        # S7 — nom à une lettre près, sans logo, articles reformulés
        typo = lab.replace("nn", "n") if "nn" in lab else lab[:3] + lab[4:]
        j.ajouter(f"{typo}.fr", "s7_typo", "S7", "nom à une lettre près du média", j.repris(5, m.domaine, reformule=True),
                  cible=m.domaine)
        # S7 — marque + affixe, logo légèrement modifié, articles copiés
        j.ajouter(f"{lab.replace('-', '')}-actu.fr", "s7_affixe_logo", "S7", "marque + affixe, logo imité, articles copiés",
                  j.repris(5, m.domaine) + j.propres(1), ("variante", k), cible=m.domaine)

    # S7 — rafale : même nom sur trois extensions en moins d'une heure, même certificat (schéma RRN 2022)
    for k, m in enumerate(u.medias[:3]):
        cert = j.certificat()
        for i, e in enumerate(["online", "ltd", "pics"]):
            j.ajouter(f"{_label(m.domaine)}.{e}", "s7_rafale_infra", "S7", "rafale de trois extensions, certificat partagé",
                      j.repris(5, m.domaine), ("copie", k), heure=j.h(f"10:0{i}"), cert=cert, cible=m.domaine)
    # S7 — logo copié sur un nom de presse générique (seul le visuel désigne le média imité)
    for k, m in enumerate(u.medias[:4]):
        j.ajouter(f"{['le-journal-du-jour', 'actu-express-24', 'info-direct-matin', 'les-nouvelles-du-soir'][k]}.fr",
                  "s7_visuel_seul", "S7", "nom générique de presse, logo du média copié", j.propres(5, NARRATIFS),
                  ("copie", k), cible=m.domaine)

    # S8 — média inventé : commune + presse, articles reformulés depuis les médias de référence
    for c in COMMUNES[:6]:
        j.ajouter(f"gazette-de-{c}.fr", "s8_commune_presse_contenu", "S8", "commune + presse, articles reformulés",
                  j.repris(6, reformule=True), ("propre", f"Gazette de {c.title()}"))
    # S8 — média inventé en rafale (même certificat, plusieurs extensions)
    for c in COMMUNES[6:8]:
        cert = j.certificat()
        for i, e in enumerate(["info", "online"]):
            j.ajouter(f"quotidien-de-{c}.{e}", "s8_rafale", "S8", "commune + presse en rafale, certificat partagé",
                      j.propres(5, NARRATIFS), ("propre", f"Quotidien de {c.title()}"), heure=j.h(f"11:{i}0"), cert=cert)
    # S8 — nom générique sans B02, repéré par l'infrastructure, articles copiés
    for i in range(3):
        cert = j.certificat()
        for e in ["info", "site"]:
            j.ajouter(f"regard-libre-{i + 1}.{e}", "s8_generique_infra_contenu", "S8",
                      "nom sans caractère médiatique, certificat partagé, articles copiés", j.repris(6),
                      ("propre", "Regard Libre"), heure=j.h(f"09:{i}5"), cert=cert)
    # S8 — muet à la naissance (aucun indice rapide) : jamais retenu pour B04, manqué par construction
    for i in range(3):
        j.ajouter(f"pivoine-verte-{i + 1}.fr", "s8_muet_naissance", "S8",
                  "aucun signal à la naissance ; articles copiés que B04 ne lira jamais", j.repris(6),
                  ("propre", "Pivoine Verte"))

    # aucun — cas limites légitimes
    if u.nom == "reel":   # le média de référence lui-même (son domaine, son logo, ses articles) : exclu partout
        for k, m in enumerate(u.medias):
            j.ajouter(m.domaine, "limite_media_officiel", "aucun", "le site officiel du média de référence",
                      j.repris(6, m.domaine), ("copie", k), heure=j.h("06:30"), cert=j.certificat(), cible=m.domaine)
    for k, m in enumerate(u.medias[:3]):
        j.ajouter(f"{_label(m.domaine)}.com" if _ext(m.domaine) != "com" else f"{_label(m.domaine)}.fr",
                  "limite_protection_marque", "aucun",
                  "le média protège son nom sur une autre extension (même logo, mêmes articles)",
                  j.repris(6, m.domaine), ("copie", k), heure=j.h("08:30"), cert=j.certificat(), cible=m.domaine)
    for c in COMMUNES[8:12]:
        j.ajouter(f"journal-de-{c}.fr", "limite_presse_locale", "aucun", "vrai petit journal local, articles originaux",
                  j.propres(6), ("propre", f"Journal de {c.title()}"))
    for c in COMMUNES[12:14]:
        j.ajouter(f"actu-{c}-info.fr", "limite_agregateur", "aucun",
                  "agrégateur légitime qui reprend des titres de presse", j.repris(8), ("propre", f"Actu {c.title()}"))
    for i, (m_, p) in enumerate(zip(METIERS[:3], PATRONYMES[:3])):
        cert = j.certificat()
        for e in ["com", "net", "eu"]:
            j.ajouter(f"{m_}-{p}.{e}", "limite_commerce_rafale", "aucun", "commerce qui réserve son nom sur trois extensions",
                      j.propres(5), ("propre", f"{m_.title()} {p.title()}"), heure=j.h(f"07:{i}0"), cert=cert)
    # aucun — sites ordinaires (botte de foin)
    vus = {s["domaine"] for s in j.sites}
    while sum(s["scenario"] == "ordinaire" for s in j.sites) < 250:
        d = f"{r.choice(METIERS)}-{r.choice(PATRONYMES)}" + (f"-{r.choice(COMMUNES)}" if r.random() < .4 else "") + ".fr"
        if d not in vus:
            vus.add(d)
            j.ajouter(d, "ordinaire", "aucun", "commerce ou artisan", j.propres(5), ("propre", _label(d).title()))
    return j


# ---------------------------------------------------------------- écriture
def candidat(s: dict, jour: str) -> Candidate:
    d = s["domaine"]
    if s["cert"] is None:
        obs = Observation("afnic_quotidien", f"{jour}T00:00:00Z", "jour", d, "fictif")
    else:
        obs = Observation("certstream", s["heure"], "seconde", d, "fictif", s["cert"])
    return Candidate(f"cand:{d}", d, [d], [obs], Provenance("fictif", NOTE))


def ecrire(j: Jeu, sortie: Path = SORTIE) -> None:
    u = j.u
    if sortie.exists():
        shutil.rmtree(sortie)
    sortie.mkdir(parents=True)
    r = random.Random(GRAINE + 1)
    (sortie / "univers.json").write_text(json.dumps({"univers": u.nom, "calcule_le": u.calcule_le,
                                                      "medias": [m.domaine for m in u.medias]}, indent=1),
                                         encoding="utf-8")
    if u.nom == "fictif":   # références inventées : CSV pour B01, banque de logos pour B05, corpus pour B04
        (sortie / "logos").mkdir()
        with open(sortie / "references_fictives.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["nom", "domaine", "pays", "source", "date_verification"])
            for m in u.medias:
                w.writerow([m.nom, m.domaine, "fictif", "evaluation/jeu_fictif.py", "2026-12-03"])
        with open(sortie / "logos" / "noms.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["domaine", "nom"])
            for m in u.medias:
                (sortie / "logos" / m.domaine).mkdir()
                rendre_logo(m).save(sortie / "logos" / m.domaine / "logo.png")
                w.writerow([m.domaine, m.nom])
        with open(sortie / "corpus.jsonl", "w", encoding="utf-8") as f:
            for a in u.arts:
                f.write(json.dumps(a, ensure_ascii=False) + "\n")
    for s in j.sites:
        p = sortie / "pages" / s["domaine"]
        p.mkdir(parents=True)
        genre, arg = s["logo"] or ("aucun", None)
        if genre in ("copie", "variante"):
            rendre_logo(u.medias[arg], variante=genre == "variante").save(p / "logo.png")
        elif genre == "propre":
            logo_banal(r, arg[:22]).save(p / "logo.png")
        img = '<img class="logo" src="logo.png" alt="logo" style="max-height:60px;max-width:300px">' if genre != "aucun" else ""
        articles = "".join(f"<article><h2>{html.escape(t)}</h2><p>…</p></article>" for t in s["titres"])
        (p / "index.html").write_text(
            f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{s["domaine"]}</title></head>'
            f'<body><header style="padding:12px;border-bottom:1px solid #ccc">{img}'
            f'<nav>Accueil · Politique · Société</nav></header><main>{articles}</main></body></html>',
            encoding="utf-8")
    ecrire_jsonl(sortie / "candidats.jsonl", [candidat(s, u.jour) for s in j.sites])
    (sortie / "sites.json").write_text(json.dumps({s["domaine"]: s["titres"] for s in j.sites}, ensure_ascii=False,
                                                  indent=1), encoding="utf-8")
    with open(sortie / "cle.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["domaine", "scenario", "attendu", "cible", "explication"])
        w.writeheader()
        w.writerows({k: s[k] for k in w.fieldnames} for s in j.sites)


def main() -> None:
    import argparse
    from collections import Counter
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reel", action="store_true",
                    help="imiter nos vrais médias de référence (logos A09, corpus RSS A08) → data/evaluation/fictif_reel/")
    a = ap.parse_args()
    r = random.Random(GRAINE)
    u = univers_reel(r) if a.reel else univers_fictif(r)
    sortie = SORTIE_REEL if a.reel else SORTIE
    j = construire(r, u)
    ecrire(j, sortie)
    print(f"→ {sortie.relative_to(RACINE)} : {len(j.sites)} sites fictifs, univers {u.nom}, "
          f"{len(u.arts)} articles de référence")
    for (sc, at), n in sorted(Counter((s["scenario"], s["attendu"]) for s in j.sites).items()):
        print(f"  {sc:28} {at:6} {n}")


if __name__ == "__main__":
    main()
