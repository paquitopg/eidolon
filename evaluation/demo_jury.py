"""Génère les faux sites de démonstration à partir de data/evaluation/demo_sites.json (le seul fichier à éditer pour
en ajouter ; hors Git car il contient des titres de presse : make demo-faux-donnees le copie du préfixe S3 privé). Écrit data/evaluation/demo_dec1/ (hors Git) : pages locales, logos, candidats du contrat, clé de vérité.

    .venv/bin/python -I evaluation/demo_jury.py

Ensuite : demo_certificats.py (vrais certificats), demo_score.py (scoring + juge Haiku), demo_montage.py (montage
avec une vraie journée). Tous les sites portent la provenance « fictif » et restent des pages locales, jamais en
ligne. Logos « copie »/« variante » : repris de la banque A09 (data/reference/logos, via make logos).
"""
import csv
import html
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from eidolon.contract import Candidate, Observation, Provenance, ecrire_jsonl
from eidolon.indices import visuel

RACINE = Path(__file__).resolve().parents[1]
DEF = RACINE / "data" / "evaluation" / "demo_sites.json"
DEST = RACINE / "data" / "evaluation" / "demo_dec1"
NOTE = ("Démo (galop d'essai) : faux site d'une campagne d'imitation, page locale jamais en ligne ; "
        "logo et titres repris d'un vrai média. Défini dans data/evaluation/demo_sites.json. Provenance fictive.")

if not DEF.exists():
    raise SystemExit(f"{DEF.relative_to(RACINE)} absent : make demo-faux-donnees (identifiants S3 du service)")
cfg = json.loads(DEF.read_text(encoding="utf-8"))
JOUR, sites = cfg["jour"], cfg["sites"]
banque = {b.domaine: b for b in visuel.charger_banque(visuel.LOGOS, encodeur=None, cache=False)}


def logo_depuis_banque(media, variante=False):
    ref = banque.get(media)
    if ref is None:
        raise SystemExit(f"logo A09 absent pour {media} (make logos ?). Sites connus : exemples dans la banque.")
    src = Image.open(visuel.LOGOS / ref.fichier).convert("RGBA")
    img = Image.new("RGB", src.size, (255, 255, 255))
    img.paste(src, mask=src.getchannel("A"))
    if variante:   # teinte décalée, taille réduite de 10 % : imitation, pas copie exacte
        img = img.point(lambda v: min(255, v + 25)).resize((max(1, int(img.width * .9)), max(1, int(img.height * .9))))
    return img


def logo_generique(texte):
    img = Image.new("RGB", (480, 120), (235, 225, 200))
    d = ImageDraw.Draw(img)
    d.ellipse((20, 25, 90, 95), fill=(120, 30, 30))
    d.text((115, 38), texte[:24], fill=(40, 30, 20), font=ImageFont.load_default(size=32))
    return img


def rendre_logo(spec, dossier):
    if spec == "aucun":
        return ""
    genre, _, arg = spec.partition(":")
    if genre in ("copie", "variante"):
        img = logo_depuis_banque(arg, variante=genre == "variante")
    elif genre == "generique":
        img = logo_generique(arg)
    else:
        raise SystemExit(f"logo inconnu « {spec} » (copie:<media>, variante:<media>, generique:<texte>, aucun)")
    img.save(dossier / "logo.png")
    return '<img class="logo" src="logo.png" alt="logo" style="max-height:60px;max-width:300px">'


if DEST.exists():
    shutil.rmtree(DEST)
(DEST / "pages").mkdir(parents=True)
cands, titres_par_site, cle = [], {}, []
for s in sites:
    d = s["domaine"]
    p = DEST / "pages" / d
    p.mkdir()
    img = rendre_logo(s["logo"], p)
    articles = "".join(f"<article><h2>{html.escape(t)}</h2><p>…</p></article>" for t in s["titres"])
    (p / "index.html").write_text(
        f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(s["nom_affiche"])}</title>'
        f'</head><body><header style="padding:12px;border-bottom:1px solid #ccc">{img}'
        f'<nav>Accueil · Région · Société</nav></header><main>{articles}</main></body></html>', encoding="utf-8")
    titres_par_site[d] = s["titres"]
    cert = {"emetteur": "provisoire", "serie": s["certificat"].upper(), "valide_des": f"{JOUR}T{s['heure']}:00Z"}
    obs = [Observation("certstream", f"{JOUR}T{s['heure']}:00Z", "seconde", d, "demo", cert)]
    if d.endswith(".fr"):
        obs.insert(0, Observation("afnic_quotidien", f"{JOUR}T00:00:00Z", "jour", d, "demo"))
    cands.append(Candidate(f"cand:{d}", d, [d], obs, Provenance("fictif", NOTE)))
    cle.append({"domaine": d, "groupe": "faux", "scenario": s["scenario"], "attendu": "signalé",
                "cible": s["imite"], "nom": s["nom_affiche"], "explication": f"imite {s['imite']} ({s['scenario']})"})

ecrire_jsonl(DEST / "candidats.jsonl", cands)
(DEST / "sites.json").write_text(json.dumps(titres_par_site, ensure_ascii=False, indent=1), encoding="utf-8")
(DEST / "univers.json").write_text(json.dumps({"univers": "demo_dec1", "calcule_le": cfg["calcule_le"],
                                               "faux": [s["domaine"] for s in sites]}, indent=1), encoding="utf-8")
with open(DEST / "cle.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["domaine", "groupe", "scenario", "attendu", "cible", "nom", "explication"])
    w.writeheader()
    w.writerows(cle)
groupes = {}
for s in sites:
    groupes.setdefault(s["certificat"], []).append(s["domaine"])
print(f"→ {DEST} : {len(cands)} faux ; certificats partagés : "
      + " ; ".join(f"{g} = {', '.join(ds)}" for g, ds in groupes.items()))
