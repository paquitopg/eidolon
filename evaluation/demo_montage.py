"""Monte la sortie de démo : 400 vrais domaines .fr du 1er décembre (Afnic, déjà scorés, SANS alerte ni dossier)
en fond, plus les 6 faux fictifs de la campagne (demo_dec1/sortie). Écrit data/evaluation/demo_dec1/front/.

Seuls les 6 faux (fictifs) sont signalés : aucun domaine réel n'est présenté comme suspect (règle CLAUDE.md).
"""
import gzip
import json
import random
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
REELS = RACINE / "data/out_reel/afnic-2026-12-01"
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


# 1. vrais : garder ceux sans alerte et sans dossier S8
alertes_reel = {a["id_candidat"]: a for a in lire(REELS, "alerts")}
s8_reel = {s["id_candidat"]: s for s in lire(REELS, "second_axe")}
propres = [i for i, a in alertes_reel.items()
           if not a.get("alerte") and not (s8_reel.get(i, {}).get("dossier"))]
garde = set(r.sample(propres, min(400, len(propres))))
print(f"{len(alertes_reel)} vrais scorés, {len(propres)} sans alerte ni dossier, {len(garde)} gardés")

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
