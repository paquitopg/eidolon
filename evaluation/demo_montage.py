"""Monte la sortie de démo : 400 vrais domaines .fr de l'instantané de démo (data/demo/out, écrit par
make demo-preparer : Afnic du 1er décembre et certstream du 2, déjà scorés, SANS alerte ni dossier) en fond, plus les 6 faux fictifs de la campagne (demo_dec1/sortie). Écrit data/evaluation/demo_dec1/front/.

À servir avec : make demo-jury SORTIES=data/evaluation/demo_dec1/front
Seuls les 6 faux (fictifs) sont signalés : aucun domaine réel n'est présenté comme suspect (règle CLAUDE.md).
"""
import gzip
import json
import random
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
REELS = RACINE / "data/demo/out"
FAUX = RACINE / "data/evaluation/demo_dec1/sortie"
FRONT = RACINE / "data/evaluation/demo_dec1/front"
TYPES = ["candidates", "evidence", "alerts", "second_axe"]
r = random.Random(1)


def lire(dossier, typ):
    lignes = []
    d = dossier / typ
    if d.is_dir():
        for f in sorted(d.glob("*.jsonl*")):
            ouvrir = gzip.open if f.name.endswith(".gz") else open
            with ouvrir(f, "rt", encoding="utf-8") as g:
                lignes += [json.loads(x) for x in g if x.strip()]
    return lignes


# 1. vrais : .fr, de provenance réelle (l'instantané a aussi ses propres fictifs), sans alerte ni dossier S8
alertes_reel = {a["id_candidat"]: a for a in lire(REELS, "alerts")
                if a["id_candidat"].endswith(".fr") and a["provenance"]["nature"] == "réel"}
s8_reel = {s["id_candidat"]: s for s in lire(REELS, "second_axe")}
propres = [i for i, a in alertes_reel.items()
           if not a.get("alerte") and not (s8_reel.get(i, {}).get("dossier"))]
garde = set(r.sample(propres, min(400, len(propres))))
print(f"{len(alertes_reel)} vrais .fr scorés, {len(propres)} sans alerte ni dossier, {len(garde)} gardés")

# 2. faux : tous
faux_ids = {c["id_candidat"] for c in lire(FAUX, "candidates")}

# 3. écriture : réels filtrés + faux, par type
FRONT.mkdir(parents=True, exist_ok=True)
for typ in TYPES:
    (FRONT / typ).mkdir(exist_ok=True)
    reel = [x for x in lire(REELS, typ) if x["id_candidat"] in garde]
    faux = lire(FAUX, typ)
    lignes = reel + faux
    with gzip.open(FRONT / typ / "2026-12-01.jsonl.gz", "wt", encoding="utf-8") as g:
        for x in lignes:
            g.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"{typ:12} : {len(reel)} vrais + {len(faux)} faux = {len(lignes)}")
print(f"→ {FRONT}")
