"""D04 : sélection reproductible des domaines à interroger sur Bluesky, en deux jeux qui ne se mélangent pas.

    python -I evaluation/d04_jeux.py --portal-kombat <csv VIGINUM> --rrn <NDD_RRN.csv> \\
        --c04-run <eidolon-lab/data/interim/c04/run> --s8 <second_axe/*.jsonl.gz> --sortie <dossier restreint>

Jeu A, campagnes documentées (vérité terrain : lue ici seulement, dans evaluation/) :
- A-PK : TOUS les domaines enregistrables de la liste Portal Kombat de VIGINUM (pas de sélection) ;
- A-RRN : échantillon de 120 domaines RRN tirés par l'ordre de SHA-256(« d04-2026-12-03 | domaine »), fixé
  avant toute collecte (aucun choix selon les résultats).
Roska Bridge : aucune liste de domaines publiée (comptes passerelles Mastodon → Bluesky qui reprennent les
contenus Pravda, souvent SANS partager l'URL) : hors de portée d'une méthode fondée sur les URL partagées.

Jeu B, détections Eidolon (C04, S7/S8 recalculés sur les mêmes Evidence) :
- toutes les alertes S7 (`alerte_s7`) des passages C04 → échantillon de 150 par le même ordre de hachage ;
- tous les dossiers S8 fournis (`dossier is True`).
Chaque domaine garde son origine (historique:portal_kombat, historique:rrn, s7, s8).
"""
import argparse
import csv
import glob
import gzip
import hashlib
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts")]
GRAINE = "d04-2026-12-03"
N_RRN, N_S7 = 120, 150


def ordre(d):
    return hashlib.sha256(f"{GRAINE}|{d}".encode()).hexdigest()


def normaliser(liste, psl):
    from eidolon.sources.normalisation import normaliser_nom
    out, rejets = set(), 0
    for brut in liste:
        if not isinstance(brut, str):
            rejets += 1
            continue
        r = normaliser_nom(brut.replace("[.]", ".").strip(), psl)
        if isinstance(r, tuple):
            out.add(r[1])
        else:
            rejets += 1
    return sorted(out), rejets


def lire_csv(chemin, colonne):
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        return [l[colonne] for l in csv.DictReader(f) if l.get(colonne)]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--portal-kombat", type=Path, required=True)
    p.add_argument("--rrn", type=Path, required=True)
    p.add_argument("--c04-run", type=Path, required=True)
    p.add_argument("--s8", type=Path, nargs="*", default=[])
    p.add_argument("--sortie", type=Path, required=True)
    a = p.parse_args()
    import pandas as pd
    from eidolon.reference.charger import psl as charger_psl
    psl = charger_psl()
    jeux = {}
    pk, rej_pk = normaliser(lire_csv(a.portal_kombat, "domain"), psl)
    jeux["A-PK"] = {"titre": "Jeu A · Portal Kombat (VIGINUM, 2024)", "famille": "A", "origine": "historique:portal_kombat",
                    "regle": "tous les domaines enregistrables de la liste VIGINUM", "domaines": pk,
                    "source": a.portal_kombat.name, "rejets_normalisation": rej_pk,
                    "periode": {"depuis": "2024-02-01T00:00:00Z"}}
    rrn_tous, rej_rrn = normaliser(lire_csv(a.rrn, "domain name"), psl)
    rrn = sorted(sorted(rrn_tous, key=ordre)[:N_RRN])
    jeux["A-RRN"] = {"titre": "Jeu A · RRN / Doppelgänger (VIGINUM, 2023)", "famille": "A", "origine": "historique:rrn",
                     "regle": f"{N_RRN} domaines sur {len(rrn_tous)}, ordre SHA-256(« {GRAINE} | domaine »)",
                     "domaines": rrn, "source": a.rrn.name, "rejets_normalisation": rej_rrn,
                     "periode": {"depuis": "2024-02-01T00:00:00Z"}}
    # Jeu B : alertes S7 de C04 (mêmes Evidence), domaine par la clé du passage.
    s7 = set()
    for f in sorted(glob.glob(str(a.c04_run / "evidence" / "*.s7.parquet"))):
        passage = Path(f).name.removesuffix(".s7.parquet")
        al = pd.read_parquet(f, columns=["cle", "alerte_s7"])
        cles = set(al.loc[al["alerte_s7"], "cle"])
        if cles:
            dom = pd.read_parquet(a.c04_run / "passages" / f"{passage}.parquet", columns=["cle", "domaine"])
            s7 |= set(dom.loc[dom["cle"].isin(cles), "domaine"])
    s7_norm, _ = normaliser(s7, psl)
    s8 = set()
    for f in a.s8:
        with gzip.open(f, "rt", encoding="utf-8") as g:
            s8 |= {json.loads(l)["id_candidat"].removeprefix("cand:") for l in g if l.strip() and json.loads(l)["dossier"]}
    s8_norm, _ = normaliser(s8, psl)
    s7_ech = sorted(sorted(s7_norm, key=ordre)[:N_S7])
    jeux["B-EIDOLON"] = {"titre": "Jeu B · Détections Eidolon (C04, S7 et S8 réels)", "famille": "B",
                         "origine": "s7/s8", "regle": f"{N_S7} alertes S7 sur {len(s7_norm)} (même ordre de hachage) + tous les dossiers S8 ({len(s8_norm)})",
                         "domaines": sorted(set(s7_ech) | set(s8_norm)),
                         "origines": {d: [o for o, ens in (("s7", s7_ech), ("s8", s8_norm)) if d in ens] for d in sorted(set(s7_ech) | set(s8_norm))},
                         "source": "C04 run (evidence/*.s7.parquet + passages) ; S8 : " + ", ".join(Path(f).name for f in a.s8),
                         "periode": {"depuis": "2026-11-25T00:00:00Z"}}
    a.sortie.mkdir(parents=True, exist_ok=True)
    (a.sortie / "jeux.json").write_text(json.dumps(jeux, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, j in jeux.items():
        print(f"{k:10} {len(j['domaines']):4} domaines · {j['regle']}")


if __name__ == "__main__":
    main()
