"""Benchmark exploratoire D02. Depuis la racine: python scripts/benchmark_similarite.py
Aucune collecte, aucun changement des seuils de production.
"""
import argparse
import csv
import json
from pathlib import Path

from rapidfuzz import fuzz, utils
from eidolon.indices.contenu import encoder_e5
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def mesures(rows, pred):
    tp = fp = tn = fn = 0
    for r in rows:
        y, p = bool(r["label"]), bool(pred(r))
        tp += y and p
        fp += not y and p
        tn += not y and not p
        fn += y and not p
    precision = tp / (tp + fp) if tp + fp else 0
    rappel = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, precision=precision, rappel=rappel, f1=f1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("benchmark_d02_local"))
    parser.add_argument("--lexical-only", action="store_true")
    args = parser.parse_args()
    rows = json.loads((ROOT / "tests/fixtures/coordination/benchmark_similarite.json").read_text(encoding="utf-8"))["paires"]
    assert len(rows) == 100
    assert sum(r["label"] for r in rows) == 50
    assert not ({r["famille"] for r in rows if r["split"] == "calibration"} &
                {r["famille"] for r in rows if r["split"] == "validation"})
    textes = sorted({" ".join(r[k].split()) for r in rows for k in ("a", "b")})
    vecteurs = {}
    if not args.lexical_only:
        v = np.asarray(encoder_e5(textes), dtype=float)
        normes = np.linalg.norm(v, axis=1)
        if not np.isfinite(v).all() or (normes == 0).any():
            raise ValueError("Vecteurs invalides")
        vecteurs = dict(zip(textes, v / normes[:, None]))
    for r in rows:
        a, b = (" ".join(r[k].split()) for k in ("a", "b"))
        r["lexical"] = fuzz.ratio(a, b, processor=utils.default_process) / 100
        r["e5"] = float(vecteurs[a] @ vecteurs[b]) if vecteurs else None
    cal = [r for r in rows if r["split"] == "calibration"]
    val = [r for r in rows if r["split"] == "validation"]
    def decision(mode, l, s):
        return lambda r: ((mode in ("lexical", "ou", "et") and r["lexical"] >= l)
                          and (r["e5"] >= s if mode == "et" else True)) or (
                              mode in ("e5", "ou") and r["e5"] >= s)
    modes = ["lexical"] if args.lexical_only else ["lexical", "e5", "ou", "et"]
    grille = []
    rapport = {}
    for mode in modes:
        ls = [.90, .93, .95, .97, .99] if mode != "e5" else [.90]
        ss = [.90, .92, .94, .96, .98, .99] if mode != "lexical" else [.92]
        for l in ls:
            for s in ss:
                grille.append(dict(mode=mode, lexical=l, e5=s, **mesures(cal, decision(mode,l,s))))
        best = max((r for r in grille if r["mode"] == mode),
                   key=lambda r: (r["f1"], r["precision"], r["rappel"], r["lexical"], r["e5"]))
        pred = decision(mode, best["lexical"], best["e5"])
        rapport[mode] = dict(seuils_calibration=best, validation=mesures(val,pred))
    base = decision("lexical" if args.lexical_only else "ou", .90, .92)
    rapport["actuel"] = dict(calibration=mesures(cal,base), validation=mesures(val,base),
        validation_par_categorie={c: mesures([r for r in val if r["categorie"] == c],base)
                                  for c in sorted({r["categorie"] for r in val})})
    for r in rows:
        r["prediction_actuelle"] = int(base(r))
        r["erreur_actuelle"] = r["prediction_actuelle"] != r["label"]
    args.out.mkdir(parents=True, exist_ok=True)
    for nom, data in [("paires.csv",rows),("grille_calibration.csv",grille)]:
        with (args.out / nom).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    (args.out / "rapport.json").write_text(json.dumps(rapport,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(rapport,ensure_ascii=False,indent=2))
    print("Résultats:", args.out)


if __name__ == "__main__":
    main()
