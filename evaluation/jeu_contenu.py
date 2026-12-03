"""Tableau pour régler le score avec le CONTENU : jeu de domaines (jeu_score.py) + mesures tirées des pages archivées.

    python evaluation/jeu_contenu.py     # lancé automatiquement à la fin de collecte_wayback.py ; utilisable à tout moment

Sortie : data/evaluation/jeu_contenu/jeu_contenu.csv, une ligne par domaine collecté sur la Wayback Machine.

Colonnes reprises de jeu_score.csv : partie, origine, etiquette, jour, valeurs et statuts des indices (nom,
commune_presse, infra), nb_signaux, note_actuelle. Colonnes de contenu, calculées sans aucune étiquette :
    groupe_collecte      faux_rrn, faux_copycop, vrai_cppap, botte_signalee (pour information : ne JAMAIS en faire une feature)
    a_page               au moins une page archivée récupérée
    page_active          au moins une page avec du contenu (≥ 300 caractères, ni parking ni installation par défaut)
    nb_car_max           texte de la page la plus riche
    nait_vide            la première page après la création est vide, en parking ou une installation par défaut
                         (mise en sommeil ; n'a de sens que pour les domaines suivis depuis leur création)
    nb_ids_suivi         identifiants Google Analytics / Tag Manager / AdSense trouvés
    id_partage_nb        nombre d'AUTRES domaines collectés qui partagent un de ces identifiants
    traces_ia            nombre de formules typiques d'un texte d'IA publié tel quel

Réserves (à rappeler avec tout chiffre) :
- vrai_cppap : ces médias ne passent jamais dans la chaîne (A07 les écarte) ; leurs colonnes d'indices sont vides.
  Ils servent de négatifs DIFFICILES pour le contenu. Moitié entraînement, moitié test (tirage fixe par domaine).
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
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
WAYBACK = DATA / "evaluation" / "wayback"
JEU = DATA / "evaluation" / "jeu_score" / "jeu_score.csv"
SORTIE = DATA / "evaluation" / "jeu_contenu"

VIDE = re.compile(r"hello world|welcome to wordpress|sample page|parking|for sale|à vendre|index of /|not a robot|"
                  r"renew now|registered at|do you own this domain|site non publi|не опубликован|coming soon|"
                  r"under construction|en construction", re.I)
TRACES_IA = re.compile(r"je suis désolé, mais je ne peux|en tant qu.(?:ia|assistant|modèle)|voici (?:un|une|le|la) "
                       r"(?:article|version|texte|réécriture)|a été réécrit|réécrit dans un style|un titre :|"
                       r"\*\*titre|as an ai|i'm sorry, but i can", re.I)
COLONNES_CONTENU = ["groupe_collecte", "a_page", "page_active", "nb_car_max", "nait_vide", "nb_ids_suivi",
                    "id_partage_nb", "traces_ia"]


def vide(p: dict) -> bool:
    return p["nb_caracteres"] < 300 or bool(VIDE.search(f"{p['titre']} {p['texte'][:600]}"))


def texte_complet(p: dict) -> str:
    """Texte de la page entière (l'index n'en garde que 20 000 caractères)."""
    f = DATA / p["fichier"]
    try:
        return gzip.decompress(f.read_bytes()).decode("utf-8", errors="replace")
    except (OSError, EOFError, zlib.error):
        return p["texte"]


def mesures() -> dict[str, dict]:
    pages = defaultdict(list)
    if True:
        vus = set()
        for x in (json.loads(l) for f in sorted(WAYBACK.glob("index*.jsonl")) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()):
            if (x["domaine"], x["horodatage"]) not in vus:
                vus.add((x["domaine"], x["horodatage"]))
                pages[x["domaine"]].append(x)
    groupes = {x["domaine"]: x["groupe"] for f in sorted(WAYBACK.glob("cdx*.jsonl"))
               for x in (json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip())}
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
            "nb_car_max": riche["nb_caracteres"] if riche else 0,
            "nait_vide": "" if not ps or g == "vrai_cppap" else int(vide(ps[0])),
            "nb_ids_suivi": len(ids.get(d, ())),
            "id_partage_nb": len({o for i in ids.get(d, ()) for o in porteurs[i]} - {d}),
            "traces_ia": len(TRACES_IA.findall(texte_complet(riche))) if riche else 0,
        }
    return out


def main() -> None:
    m = mesures()
    jeu = {}
    with open(JEU, encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        colonnes = lecteur.fieldnames
        for l in lecteur:
            if l["domaine"] in m:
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
