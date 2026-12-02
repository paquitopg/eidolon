"""Télécharge les données de l'équipe depuis s3://paquitop/eidolon/ vers data/, sans identifiants.

Chaque fichier revient à l'emplacement local où les scripts le produisent (inverse de
scripts/20_prepare_s3_export.py et de scripts/sync_s3.sh) : config.py, cppap_lib et les tests
le trouvent sans réglage. La Public Suffix List n'est pas sur le S3 : elle est reprise au commit
figé par le manifeste, via scripts/01_acquire_cppap.py.

Usage :
    python scripts/telecharger_donnees.py                         # référentiels, Afnic quotidien, crt.sh RRN (~100 Mo)
    python scripts/telecharger_donnees.py --certstream 2026-12-02/12   # + une heure de certstream (~60 Mo)
    python scripts/telecharger_donnees.py --certstream tout       # + tout certstream (plus de 1 Go)
    python scripts/telecharger_donnees.py --afnic-mensuel         # + fichier mensuel Afnic (~130 Mo)

Un fichier local déjà présent n'est jamais écrasé (le lexique annoté, par exemple, reste intact).
Les référentiels sont vérifiés par SHA-256 contre reference/MANIFEST.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
POINT_ACCES = "https://minio.lab.sspcloud.fr"
SEAU, PREFIXE = "paquitop", "eidolon/"
NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}


def lister() -> list[tuple[str, int]]:
    """(clé relative à eidolon/, taille) de tous les objets, pages comprises."""
    objets: list[tuple[str, int]] = []
    marqueur = ""
    while True:
        url = f"{POINT_ACCES}/{SEAU}/?prefix={PREFIXE}&marker={urllib.parse.quote(marqueur)}"
        racine = ET.fromstring(urllib.request.urlopen(url, timeout=60).read())
        for c in racine.findall("s:Contents", NS):
            cle = c.find("s:Key", NS).text
            objets.append((cle[len(PREFIXE):], int(c.find("s:Size", NS).text)))
        if racine.find("s:IsTruncated", NS).text != "true":
            return objets
        marqueur = PREFIXE + objets[-1][0]


def destination(cle: str, certstream: list[str], afnic_mensuel: bool) -> Path | None:
    """Emplacement local d'une clé S3, ou None si elle n'est pas demandée."""
    p = cle.split("/")
    if p[0] == "reference" and p[1] == "cppap" and len(p) == 4 and p[3].split(".")[-1] in ("csv", "parquet"):
        return DATA / "processed" / "cppap" / p[2] / p[3]
    if p[0] == "reference" and p[1] == "cppap" and p[3:] == ["raw", "cppap_minimized.csv"]:
        return DATA / "raw" / "cppap" / p[2] / "cppap_minimized.csv"
    if p[0] == "reference" and p[1] == "cppap" and p[3:] == ["source_manifest.json"]:
        return DATA / "raw" / "cppap" / p[2] / "MANIFEST.json"
    if p[0] == "reference" and p[1] == "cog" and len(p) == 4 and p[3].split(".")[-1] in ("csv", "parquet"):
        return DATA / "processed" / "cog" / p[2] / p[3]
    if p[0] == "reference" and p[1] == "cog" and p[3:] == ["source_manifest.json"]:
        return DATA / "raw" / "cog" / p[2] / "MANIFEST.json"
    if p[0] == "reference" and p[1] == "lexicon" and p[3].endswith(".csv"):
        return DATA / "interim" / "lexicon" / p[3]
    if p[:2] == ["afnic", "quotidien"] or (p[:2] == ["afnic", "mensuel"] and afnic_mensuel):
        return DATA / cle
    if p[0] == "crtsh" or cle == "rrn_certificats.csv":
        return DATA / cle
    if p[0] == "certstream" and ("tout" in certstream or any(cle[len("certstream/"):].startswith(h) for h in certstream)):
        return DATA / cle
    return None  # documentation S3, statistiques, manifestes d'export : inutiles en local


def telecharger(cle: str, cible: Path, sha256: str | None) -> None:
    tmp = cible.with_name(cible.name + ".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"{POINT_ACCES}/{SEAU}/{PREFIXE}{urllib.parse.quote(cle)}", timeout=300) as r:
        tmp.write_bytes(r.read())
    if sha256 and hashlib.sha256(tmp.read_bytes()).hexdigest() != sha256:
        tmp.unlink()
        raise RuntimeError(f"empreinte SHA-256 incorrecte : {cle}")
    tmp.replace(cible)


def psl(objets: list[tuple[str, int]]) -> None:
    """Public Suffix List au commit figé par le manifeste du référentiel CPPAP."""
    versions = sorted(c for c, _ in objets if c.startswith("reference/cppap/") and c.endswith("/psl_manifest.json"))
    if not versions:
        print("PSL : manifeste introuvable sur le S3, rien à faire")
        return
    manifeste = json.loads(urllib.request.urlopen(f"{POINT_ACCES}/{SEAU}/{PREFIXE}{versions[-1]}", timeout=60).read())
    commit = manifeste["commit"]
    if (DATA / "reference" / "psl" / commit[:12] / "public_suffix_list.dat").exists():
        print(f"PSL {commit[:12]} : déjà présente")
        return
    subprocess.run([sys.executable, str(RACINE / "scripts" / "01_acquire_cppap.py"),
                    "--skip-cppap", "--psl-commit", commit], check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--certstream", nargs="*", default=[], metavar="AAAA-MM-JJ/HH",
                    help="heures certstream à télécharger (préfixes), ou « tout »")
    ap.add_argument("--afnic-mensuel", action="store_true", help="inclure le fichier mensuel Afnic (~130 Mo)")
    ap.add_argument("--sans-psl", action="store_true", help="ne pas récupérer la Public Suffix List")
    a = ap.parse_args()

    objets = lister()
    empreintes = {}
    if any(c == "reference/MANIFEST.json" for c, _ in objets):
        m = json.loads(urllib.request.urlopen(f"{POINT_ACCES}/{SEAU}/{PREFIXE}reference/MANIFEST.json", timeout=60).read())
        empreintes = {f["key"]: f["sha256"] for f in m.get("files", [])}

    plan = [(c, t, d) for c, t in objets if (d := destination(c, a.certstream, a.afnic_mensuel))]
    a_faire = [(c, t, d) for c, t, d in plan if not d.exists()]
    print(f"{len(plan)} fichiers demandés, {len(plan) - len(a_faire)} déjà présents, "
          f"{len(a_faire)} à télécharger ({sum(t for _, t, _ in a_faire) / 1e6:.0f} Mo)")
    for i, (cle, _, cible) in enumerate(a_faire, 1):
        telecharger(cle, cible, empreintes.get(cle))
        if i % 50 == 0 or i == len(a_faire):
            print(f"  {i}/{len(a_faire)}")
    if not a.sans_psl:
        psl(objets)
    print(f"Données dans {DATA.relative_to(RACINE)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
