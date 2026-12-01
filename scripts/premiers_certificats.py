"""Certificats TLS des domaines RRN, via crt.sh (plan : docs/plans/2026-12-01-1729-...).

Usage :
    python scripts/premiers_certificats.py collecter "data/viginum/202306 - RRN"
    python scripts/premiers_certificats.py resumer "data/viginum/202306 - RRN"

`collecter` garde tous les certificats de chaque domaine dans data/crtsh/<domaine>.json
(reprenable : un domaine déjà présent n'est pas réinterrogé ; les échecs vont dans
data/crtsh/echecs.log et sont retentés à la relance). `resumer` reconstruit
data/rrn_certificats.csv sans réseau. Domaines : NDD_RRN.csv + objets domain-name du
bundle STIX. Aucune dépendance hors bibliothèque standard.
"""

from __future__ import annotations

import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inventaire_donnees_viginum import defang  # noqa: E402

ESSAIS = 6
PAUSE = 2  # secondes entre requêtes, pour ne pas se faire bannir de crt.sh
CHAMPS = ("id", "not_before", "issuer_name", "name_value")
DOSSIER = Path("data/crtsh")
RESUME = Path("data/rrn_certificats.csv")


def domaines(dossier_rrn: Path) -> dict[str, dict]:
    """{domaine: {"source": "csv"|"stix"|"csv+stix", "cree_le": date | None}}"""
    res: dict[str, dict] = {}
    with (dossier_rrn / "NDD_RRN.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cree = datetime.strptime(r["created on"].strip(), "%d/%m/%Y").date()
            res[defang(r["domain name"])] = {"source": "csv", "cree_le": cree}
    for bundle in dossier_rrn.glob("*_full.json"):
        for o in json.loads(bundle.read_text(encoding="utf-8"))["objects"]:
            if o["type"] != "domain-name":
                continue
            d = defang(o["value"])
            if d in res:
                res[d]["source"] = "csv+stix"
            else:
                res[d] = {"source": "stix", "cree_le": None}
    return res


def certificats(domaine: str) -> list[dict] | None:
    """Liste des certificats, ou None si crt.sh reste injoignable."""
    url = "https://crt.sh/?" + urllib.parse.urlencode({"q": domaine, "output": "json"})
    for essai in range(ESSAIS):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return [{k: c[k] for k in CHAMPS} for c in json.load(r)]
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            attente = 5 * 2**essai
            print(f"  {domaine} : {e}, nouvel essai dans {attente} s", file=sys.stderr)
            time.sleep(attente)
    return None


def collecter(dossier_rrn: Path, dossier: Path = DOSSIER) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    tous = domaines(dossier_rrn)
    for i, d in enumerate(sorted(tous), 1):
        cible = dossier / f"{d}.json"
        if cible.exists():
            continue
        certs = certificats(d)
        if certs is None:
            with (dossier / "echecs.log").open("a", encoding="utf-8") as f:
                f.write(f"{datetime.now().isoformat(timespec='seconds')}\t{d}\n")
            print(f"[{i}/{len(tous)}] {d} : ÉCHEC")
            continue
        tmp = cible.with_suffix(".tmp")  # renommage : un arrêt brutal ne laisse pas de fichier tronqué
        tmp.write_text(json.dumps(certs, ensure_ascii=False), encoding="utf-8")
        tmp.replace(cible)
        print(f"[{i}/{len(tous)}] {d} : {len(certs)} certificats")
        time.sleep(PAUSE)


def ligne(domaine: str, info: dict, certs: list[dict] | None, en_echec: bool) -> dict:
    cree: date | None = info["cree_le"]
    out = {"domaine": domaine, "source": info["source"], "cree_le": cree or "",
           "nb_certificats": "", "premier_certificat": "", "premier_apres_creation": "",
           "emetteur_premier_apres_creation": ""}
    if certs is None:
        out["statut"] = "échec" if en_echec else "non collecté"
        return out
    out["nb_certificats"] = len(certs)
    out["statut"] = "certificats" if certs else "aucun certificat"
    if not certs:
        return out
    certs = sorted(certs, key=lambda c: c["not_before"])
    out["premier_certificat"] = certs[0]["not_before"]
    if cree:
        # Tolérance d'un jour : création au jour près, Let's Encrypt antidate d'une heure.
        seuil = (cree - timedelta(days=1)).isoformat()
        apres = [c for c in certs if c["not_before"] >= seuil]
        if apres:
            out["premier_apres_creation"] = apres[0]["not_before"]
            out["emetteur_premier_apres_creation"] = apres[0]["issuer_name"]
    return out


def resumer(dossier_rrn: Path, dossier: Path = DOSSIER, sortie: Path = RESUME) -> None:
    echecs_log = dossier / "echecs.log"
    echecs = {l.split("\t")[1].strip() for l in echecs_log.read_text(encoding="utf-8").splitlines()} \
        if echecs_log.exists() else set()
    lignes = []
    for d, info in sorted(domaines(dossier_rrn).items()):
        f = dossier / f"{d}.json"
        certs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        lignes.append(ligne(d, info, certs, d in echecs))
    with sortie.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} domaines -> {sortie}")


if __name__ == "__main__":
    {"collecter": collecter, "resumer": resumer}[sys.argv[1]](Path(sys.argv[2]))
