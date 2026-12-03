"""Après benchmark_similarite.py : python scripts/benchmark_nli.py"""
import argparse
import csv
import json
from pathlib import Path
from benchmark_similarite import mesures
from eidolon.coordination.pipeline import ControleNLI

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dossier", type=Path, default=Path("benchmark_d02_local"))
    a = p.parse_args()
    with (a.dossier / "paires.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    controle = ControleNLI()
    for r in rows:
        r["label"] = int(r["label"])
        r["base"] = float(r["lexical"]) >= .99 or float(r["e5"]) >= .96
        r["veto"] = r["base"] and controle(r["a"], r["b"])
    rapport = {}
    for split in ("calibration","validation"):
        lot = [r for r in rows if r["split"] == split]
        rapport[split] = {"sans_nli": mesures(lot,lambda r:r["base"]),
                          "avec_nli": mesures(lot,lambda r:r["base"] and not r["veto"])}
    (a.dossier / "rapport_nli.json").write_text(json.dumps(rapport,indent=2),encoding="utf-8")
    with (a.dossier / "paires_nli.csv").open("w",encoding="utf-8",newline="") as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(rapport,indent=2))

if __name__ == "__main__":
    main()
