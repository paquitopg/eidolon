"""C05 : fichier à annoter, pour estimer la précision d'eidolon sur les domaines qu'il signale.

    python evaluation/annotation_c05.py      # après collecte_wayback.py (groupe botte_signalee)

Qui est annoté : les domaines ordinaires des jours CopyCop qu'eidolon signale (groupe « botte_signalee » de la
collecte Wayback). Les faux sites (RRN, CopyCop) et les vrais médias (CPPAP) ont déjà leur étiquette par leur source.

Sorties (data/, hors Git) :
    data/evaluation/annotation/a_annoter.csv   à importer dans un tableur ; ordre mélangé (graine fixe)
    data/evaluation/annotation/cle.csv         numéro → domaine, origine, partie : NE PAS montrer aux annotateurs

À l'aveugle : le fichier à annoter ne contient ni la note d'eidolon, ni l'indice qui a signalé le domaine.
Double annotation : les N_COMMUN premiers numéros sont à annoter par les deux annotateurs (accord), le reste est
partagé (« A » ou « B »). Question et règles : voir QUESTION et REGLES ci-dessous (recopiées dans le fichier).
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
WAYBACK = DATA / "evaluation" / "wayback"
SORTIE = DATA / "evaluation" / "annotation"
N_COMMUN = 50

QUESTION = "Ce site se présente-t-il comme un média d'information sans en être un vrai ?"
REGLES = ("Répondre oui / non / je ne sais pas. Site vide, parking, en construction, page illisible : je ne sais pas. "
          "Vrai journal, même petit ou inconnu : non. Commerce, association, blog personnel : non. "
          "Juger d'abord sur la page archivée. S'il n'y en a pas (date_page = aucune capture), juger sur le site actuel "
          "(colonne site_actuel) et mettre « juge sur le site actuel » dans source_jugement. Ne jamais remplir de formulaire.")


def pages() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for f in sorted(WAYBACK.glob("index*.jsonl")):
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                x = json.loads(l)
                if x["groupe"] == "botte_signalee":
                    out.setdefault(x["domaine"], {})[x["horodatage"]] = x
    return {d: [v[t] for t in sorted(v)] for d, v in out.items()}


def main() -> None:
    cdx = {}
    for f in sorted(WAYBACK.glob("cdx*.jsonl")):
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.strip():
                x = json.loads(l)
                if x["groupe"] == "botte_signalee" and x.get("choix") == "v2":
                    cdx[x["domaine"]] = x
    p = pages()
    domaines = sorted(cdx)
    random.Random(0).shuffle(domaines)
    lignes, cle = [], []
    for k, d in enumerate(domaines, 1):
        ps = p.get(d, [])
        riche = max(ps, key=lambda x: x["nb_caracteres"]) if ps else None
        lien = (f"https://web.archive.org/web/{riche['horodatage']}/http://{d}/" if riche
                else f"https://web.archive.org/web/2025*/{d}")
        lignes.append({"numero": k, "annotateur_prevu": "A et B" if k <= N_COMMUN else ("A" if k % 2 else "B"),
                       "domaine": d, "page_archivee": lien,
                       "date_page": f"{riche['horodatage'][6:8]}/{riche['horodatage'][4:6]}/{riche['horodatage'][:4]}" if riche else "aucune capture",
                       "site_actuel": f"https://{d}/",
                       "source_jugement": "" if riche else "juge sur le site actuel",
                       "reponse_A": "", "reponse_B": "", "commentaire": ""})
        cle.append({"numero": k, "domaine": d, "jour_apparition": cdx[d]["apres"], "a_une_page": int(bool(ps))})
    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / "a_annoter.csv", "w", encoding="utf-8", newline="") as f:
        f.write(f"# QUESTION : {QUESTION}\n# RÈGLES : {REGLES}\n")
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    with open(SORTIE / "cle.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cle[0]))
        w.writeheader()
        w.writerows(cle)
    sans = sum(1 for c in cle if not c["a_une_page"])
    print(f"{len(lignes)} domaines à annoter → {SORTIE / 'a_annoter.csv'}")
    print(f"  {N_COMMUN} en double annotation (A et B), {len(lignes) - N_COMMUN} partagés ; {sans} sans page archivée "
          f"(lien vers la liste des captures : souvent « je ne sais pas »)")


if __name__ == "__main__":
    main()
