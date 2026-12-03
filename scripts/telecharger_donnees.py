"""Télécharge et met à jour les données de l'équipe depuis s3://paquitop/eidolon/ vers data/, sans identifiants.

Chaque fichier revient à l'emplacement local où les scripts le produisent (inverse de
scripts/20_prepare_s3_export.py et de scripts/sync_s3.sh) : config.py, cppap_lib et les tests
le trouvent sans réglage. La Public Suffix List n'est pas sur le S3 : elle est reprise au commit
figé par le manifeste, via scripts/01_acquire_cppap.py.

Usage :
    python scripts/telecharger_donnees.py                         # référentiels, Afnic quotidien, crt.sh RRN, évaluation
    python scripts/telecharger_donnees.py --certstream 2026-12-02/12   # + une heure de certstream (~60 Mo)
    python scripts/telecharger_donnees.py --certstream tout       # + tout certstream (plus de 1 Go)
    python scripts/telecharger_donnees.py --afnic-mensuel         # + fichier mensuel Afnic (~130 Mo)

Mise à jour : un fichier absent est téléchargé ; un fichier présent est remplacé s'il a changé sur le S3
(taille ou empreinte MD5 différente). Exception : les fichiers que l'équipe édite à la main (le paquet
d'annotation du lexique) ne sont jamais écrasés ; le bilan signale s'ils diffèrent du S3.
Les référentiels sont vérifiés par SHA-256 contre reference/MANIFEST.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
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
MD5_MAX = 300_000_000  # au-delà, on ne recalcule pas l'empreinte locale (seule la taille compte)


def lister() -> list[tuple[str, int, str]]:
    """(clé relative à eidolon/, taille, ETag) de tous les objets, pages comprises."""
    objets: list[tuple[str, int, str]] = []
    marqueur = ""
    while True:
        url = f"{POINT_ACCES}/{SEAU}/?prefix={PREFIXE}&marker={urllib.parse.quote(marqueur)}"
        racine = ET.fromstring(urllib.request.urlopen(url, timeout=60).read())
        for c in racine.findall("s:Contents", NS):
            cle = c.find("s:Key", NS).text
            etag = (c.find("s:ETag", NS).text or "").strip('"')
            objets.append((cle[len(PREFIXE):], int(c.find("s:Size", NS).text), etag))
        if racine.find("s:IsTruncated", NS).text != "true":
            return objets
        marqueur = PREFIXE + objets[-1][0]


def destination(cle: str, certstream: list[str], afnic_mensuel: bool, data: Path = DATA) -> Path | None:
    """Emplacement local d'une clé S3, ou None si elle n'est pas demandée."""
    p = cle.split("/")
    if p[0] == "reference" and len(p) >= 2 and p[1] == "wordlists" and len(p) >= 3:
        return data / cle  # dictionnaires de B01 (et leurs licences) : data/reference/wordlists/…
    if len(p) < 3 and p[0] == "reference":
        return None  # MANIFEST.json, README.md du préfixe : lus en ligne, inutiles en local
    if p[0] == "reference" and p[1] == "cppap" and len(p) == 4 and p[3].split(".")[-1] in ("csv", "parquet"):
        return data / "processed" / "cppap" / p[2] / p[3]
    if p[0] == "reference" and p[1] == "cppap" and p[3:] == ["raw", "cppap_minimized.csv"]:
        return data / "raw" / "cppap" / p[2] / "cppap_minimized.csv"
    if p[0] == "reference" and p[1] == "cppap" and p[3:] == ["source_manifest.json"]:
        return data / "raw" / "cppap" / p[2] / "MANIFEST.json"
    if p[0] == "reference" and p[1] == "cog" and len(p) == 4 and p[3].split(".")[-1] in ("csv", "parquet"):
        return data / "processed" / "cog" / p[2] / p[3]
    if p[0] == "reference" and p[1] == "cog" and p[3:] == ["source_manifest.json"]:
        return data / "raw" / "cog" / p[2] / "MANIFEST.json"
    if p[0] == "reference" and p[1] == "lexicon" and p[-1].endswith(".csv"):
        return data / "interim" / "lexicon" / p[-1]
    if p[0] == "evaluation" and len(p) >= 2:
        return data / cle  # vérité terrain (PROPAGIA, CopyCop…) : lue seulement par evaluation/
    if p[:2] == ["afnic", "quotidien"] or (p[:2] == ["afnic", "mensuel"] and afnic_mensuel):
        return data / cle
    if p[0] == "crtsh" or cle == "rrn_certificats.csv":
        return data / cle
    if p[0] == "certstream" and ("tout" in certstream or any(cle[len("certstream/"):].startswith(h) for h in certstream)):
        return data / cle
    return None  # documentation S3, statistiques, manifestes d'export : inutiles en local


def _confine(cible: Path, base: Path = DATA) -> bool:
    """Le chemin résolu reste-t-il sous `base` ? Garde contre une clé S3 contenant « .. » (traversée
    de chemin) : le bucket est listable en anonyme, une clé altérée ne doit jamais faire écrire hors de data/."""
    return cible.resolve().is_relative_to(base.resolve())


def protege(cible: Path) -> bool:
    """Fichiers que l'équipe édite à la main dans data/ : jamais écrasés (annotations du lexique)."""
    return cible.parent.name == "lexicon" and "annotation" in cible.name


def _md5(chemin: Path) -> str:
    h = hashlib.md5()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def decider(cle: str, taille: int, etag: str, cible: Path) -> str | None:
    """« nouveau », « modifié », « protégé » (diffère mais n'est pas écrasé) ou None (déjà à jour)."""
    if not cible.exists():
        return "nouveau"
    different = cible.stat().st_size != taille
    # Les archives certstream ne changent plus une fois l'heure close : la taille suffit.
    if not different and not cle.startswith("certstream/") and re.fullmatch(r"[0-9a-f]{32}", etag) \
            and taille <= MD5_MAX:
        different = _md5(cible) != etag  # ETag = MD5 du contenu pour un envoi en une fois
    if not different:
        return None
    return "protégé" if protege(cible) else "modifié"


def telecharger(cle: str, cible: Path, sha256: str | None) -> None:
    if not _confine(cible):  # défense en profondeur : jamais d'écriture hors de data/
        raise RuntimeError(f"clé S3 hors de data/ refusée (traversée de chemin) : {cle}")
    tmp = cible.with_name(cible.name + ".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"{POINT_ACCES}/{SEAU}/{PREFIXE}{urllib.parse.quote(cle)}", timeout=300) as r:
        tmp.write_bytes(r.read())
    if sha256 and hashlib.sha256(tmp.read_bytes()).hexdigest() != sha256:
        tmp.unlink()
        raise RuntimeError(f"empreinte SHA-256 incorrecte : {cle}")
    tmp.replace(cible)  # remplacement d'un coup : jamais de fichier à moitié écrit


def psl(objets) -> None:
    """Public Suffix List au commit figé par le manifeste du référentiel CPPAP."""
    versions = sorted(o[0] for o in objets if o[0].startswith("reference/cppap/") and o[0].endswith("/psl_manifest.json"))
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
    if any(o[0] == "reference/MANIFEST.json" for o in objets):
        m = json.loads(urllib.request.urlopen(f"{POINT_ACCES}/{SEAU}/{PREFIXE}reference/MANIFEST.json", timeout=60).read())
        empreintes = {f["key"]: f["sha256"] for f in m.get("files", [])}

    plan = []
    for c, t, e in objets:
        d = destination(c, a.certstream, a.afnic_mensuel)
        if d is None:
            continue
        if not _confine(d):  # une clé avec « .. » est ignorée (et signalée), elle n'interrompt pas le reste
            print(f"  IGNORÉ (clé S3 hors de data/, traversée de chemin) : {c}")
            continue
        plan.append((c, t, e, d))
    etats = {c: decider(c, t, e, d) for c, t, e, d in plan}
    a_faire = [(c, t, d) for c, t, _, d in plan if etats[c] in ("nouveau", "modifié")]
    compte = {k: sum(1 for v in etats.values() if v == k) for k in ("nouveau", "modifié", "protégé")}
    print(f"{len(plan)} fichiers suivis : {compte['nouveau']} nouveaux, {compte['modifié']} modifiés sur le S3, "
          f"{len(plan) - len(a_faire) - compte['protégé']} déjà à jour"
          + (f", {compte['protégé']} protégés" if compte["protégé"] else "")
          + (f" ; à télécharger : {sum(t for _, t, _ in a_faire) / 1e6:.0f} Mo" if a_faire else ""))
    for c, v in sorted(etats.items()):
        if v == "modifié":
            print(f"  mis à jour : {c}")
        elif v == "protégé":
            print(f"  NON écrasé (édité à la main ici) : {c} — différent du S3, à comparer avant de le remplacer")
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
