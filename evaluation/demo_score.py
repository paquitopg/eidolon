"""Scoring complet (B01 à B05, S7, S8, juge Haiku) sur data/evaluation/base200/.

Tous les sites (vrais légitimes et faux) : pages locales en file://, titres de sites.json ; aucun site lu en ligne.
Écrit data/evaluation/base200/resultats.csv et sortie/ (format de la chaîne).
"""
import csv
import json
import os
import time
from collections import defaultdict
from pathlib import Path

os.environ.update(EIDOLON_SCORE="corroboration", EIDOLON_S8="1", EIDOLON_PRIORISATION="0",
                  EIDOLON_VISUEL_EN_DIRECT="1", EIDOLON_VISUEL_JUGE="1")

from eidolon import pipeline  # noqa: E402
from eidolon.indices import visuel  # noqa: E402

import sys
BASE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data/evaluation/base200"
u = json.loads((BASE / "univers.json").read_text())
FAUX = set(u["faux"])
TITRES = json.loads((BASE / "sites.json").read_text())


class NavigateurMixte(visuel.Navigateur):
    """Page locale du jeu, jamais le site en ligne."""

    def __init__(self):
        super().__init__(robots=False)

    def capturer(self, hote):
        return self.capturer_url((BASE / "pages" / hote / "index.html").resolve().as_uri())


visuel.Navigateur = NavigateurMixte

candidats = pipeline.lire_fictifs(BASE / "candidats.jsonl")
ctx = pipeline.contexte_par_defaut(u["calcule_le"])
print("juge :", getattr(ctx["visuel"].juge, "modele", None), "| avertissements :", ctx["avertissements"])
ctx["lire_site"] = lambda d: list(TITRES.get(d, []))
t0 = time.time()
res = pipeline.analyser(candidats, ctx)
print(f"chaîne : {time.time() - t0:.0f} s ; bilan {res.bilan}")
pipeline.ecrire(res, BASE / "sortie")

cle = {l["domaine"]: l for l in csv.DictReader(open(BASE / "cle.csv", encoding="utf-8"))}
ev = defaultdict(dict)
for e in res.evidences:
    d = e.id_candidat.removeprefix("cand:")
    a = ev[d].get(e.indice)
    if a is None or (e.valeur or 0) > (a.valeur or 0):
        ev[d][e.indice] = e
s8 = {x["id_candidat"].removeprefix("cand:"): x for x in res.second_axe}
lignes = []
for al in res.alertes:
    d = al.id_candidat.removeprefix("cand:")
    k, x = cle[d], s8.get(d, {})
    l = {"domaine": d, "groupe": k["groupe"], "source": k["source"], "scenario": k["scenario"], "attendu": k["attendu"],
         "s7": "" if al.indice_usurpation is None else round(al.indice_usurpation, 1), "alerte_s7": al.alerte,
         "s8": round(x.get("note", 0.0), 1), "dossier_s8": bool(x.get("dossier", False))}
    for i in ("nom", "commune_presse", "infra", "contenu", "visuel"):
        e = ev[d].get(i)
        l[i] = "—" if e is None else (round(e.valeur, 2) if e.statut == "calculé" else "0" if e.statut == "absent"
                                      else f"nc:{e.raison or ''}"[:40])
        l[f"{i}_cible"] = "" if e is None else (e.cible or "")
    l["obtenu"] = "S7" if al.alerte else "S8" if l["dossier_s8"] else "aucun"
    l["explication_s7"] = al.explication[:300]
    lignes.append(l)
with open(BASE / "resultats.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(lignes[0]))
    w.writeheader()
    w.writerows(lignes)
from collections import Counter  # noqa: E402
print(Counter((l["groupe"], l["obtenu"]) for l in lignes))
