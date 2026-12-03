"""A09 — Récupère le référentiel visuel (paquets B05) dans data/reference/logos/<livraison>/ et vérifie le SHA-256.

Paquet PUBLIC : lu sans identifiants sur s3://paquitop/eidolon/reference/logos/<livraison>/ (comme
scripts/telecharger_donnees.py), chaque fichier contrôlé contre SHA256SUMS avant d'être mis en place.

Paquet RESTREINT : jamais lu sans identifiants. Il se copie avec la fonction S3 de l'équipe (eidolon_s3, voir
docs/data/logos.md) depuis le préfixe privé, puis CE script le vérifie :
    python scripts/recuperer_logos.py --verifier data/reference/logos/<livraison>/restricted

Usage :
    python scripts/recuperer_logos.py                       # dernière livraison publique
    python scripts/recuperer_logos.py --livraison <id>      # livraison donnée
    python scripts/recuperer_logos.py --verifier <dossier>  # contrôle SHA-256 + manifeste d'un paquet déjà copié
Code retour non nul si une empreinte, un fichier ou le manifeste ne correspond pas.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DEST = RACINE / "data" / "reference" / "logos"
POINT_ACCES = "https://minio.lab.sspcloud.fr"
SEAU, PREFIXE = "paquitop", "eidolon/reference/logos/"
NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
DROITS_PUBLICS = {"free_pd", "free_attribution"}


def lister(prefixe: str) -> list[str]:
    cles, marqueur = [], ""
    while True:
        url = f"{POINT_ACCES}/{SEAU}/?prefix={urllib.parse.quote(prefixe)}&marker={urllib.parse.quote(marqueur)}"
        racine = ET.fromstring(urllib.request.urlopen(url, timeout=60).read())
        page = [c.find("s:Key", NS).text for c in racine.findall("s:Contents", NS)]
        cles += page
        if racine.find("s:IsTruncated", NS).text != "true" or not page:
            return cles
        marqueur = page[-1]


def lire(cle: str) -> bytes:
    with urllib.request.urlopen(f"{POINT_ACCES}/{SEAU}/{urllib.parse.quote(cle)}", timeout=300) as r:
        return r.read()


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _confine(cible: Path, base: Path) -> bool:
    """Le chemin résolu reste-t-il sous `base` ? Garde contre un chemin « .. » dans une clé S3 ou dans
    SHA256SUMS (bucket listable en anonyme) : ni écriture ni lecture hors du dossier de la livraison."""
    return cible.resolve().is_relative_to(base.resolve())


def lire_sommes(texte: str) -> dict[str, str]:
    out = {}
    for ligne in texte.splitlines():
        if ligne.strip():
            h, chemin = ligne.split(maxsplit=1)
            out[chemin.strip()] = h
    return out


def verifier(dossier: Path) -> list[str]:
    """Erreurs (vide = paquet conforme) : SHA256SUMS complet et exact, aucun fichier en trop, manifeste cohérent."""
    erreurs = []
    sommes_f = dossier / "SHA256SUMS"
    if not sommes_f.exists():
        return [f"{dossier} : SHA256SUMS absent"]
    sommes = lire_sommes(sommes_f.read_text(encoding="utf-8"))
    for chemin, h in sommes.items():
        p = dossier / chemin
        if not _confine(p, dossier):  # un « ../ » dans SHA256SUMS ne doit jamais faire lire hors du paquet
            erreurs.append(f"chemin hors du paquet (traversée) : {chemin}")
        elif not p.is_file():
            erreurs.append(f"manquant : {chemin}")
        elif sha256(p.read_bytes()) != h:
            erreurs.append(f"empreinte incorrecte : {chemin}")
    presents = {str(p.relative_to(dossier)) for p in dossier.rglob("*") if p.is_file()} - {"SHA256SUMS"}
    erreurs += [f"fichier non listé : {c}" for c in sorted(presents - set(sommes))]
    try:
        m = json.loads((dossier / "MANIFEST.json").read_text(encoding="utf-8"))
        droits = set(m["counts"]["by_rights_class_files"])
        if m["package"] == "public" and not droits <= DROITS_PUBLICS:
            erreurs.append(f"paquet public avec des droits non redistribuables : {sorted(droits - DROITS_PUBLICS)}")
        if m["counts"]["files"] != sum(1 for c in sommes if c.startswith("images/")):
            erreurs.append("nombre d'images différent du manifeste")
    except (OSError, KeyError, ValueError) as e:
        erreurs.append(f"MANIFEST.json illisible : {e}")
    return erreurs


def recuperer_public(livraison: str | None) -> Path:
    if not livraison:
        ids = sorted({c[len(PREFIXE):].split("/")[0] for c in lister(PREFIXE) if c.count("/") > 3})
        if not ids:
            raise SystemExit(f"aucune livraison publique sous s3://{SEAU}/{PREFIXE}")
        livraison = ids[-1]
    base = f"{PREFIXE}{livraison}/"
    cible = DEST / livraison
    sommes = lire_sommes(lire(base + "public/SHA256SUMS").decode("utf-8"))
    attendus = {"public/SHA256SUMS"} | {f"public/{c}" for c in sommes}
    n_new = 0
    for cle in sorted(set(lister(base)) | {base + c for c in attendus}):
        rel = cle[len(base):]
        if not (rel.startswith("public/") or rel.startswith("examples/") or rel == "COVERAGE.md"):
            continue  # le préfixe public ne doit rien contenir d'autre ; on ne prend rien d'autre
        p = cible / rel
        if not _confine(p, cible):  # une clé S3 avec « .. » ne doit jamais faire écrire hors de la livraison
            raise SystemExit(f"clé S3 hors de la livraison (traversée de chemin) : {rel}")
        h = sommes.get(rel[len("public/"):]) if rel.startswith("public/") else None
        if p.exists() and h and sha256(p.read_bytes()) == h:
            continue
        b = lire(cle)
        if h and sha256(b) != h:
            raise SystemExit(f"empreinte SHA-256 incorrecte après téléchargement : {rel}")
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_bytes(b)
        tmp.replace(p)
        n_new += 1
    print(f"livraison {livraison} : {n_new} fichier(s) mis à jour dans {cible.relative_to(RACINE)}")
    return cible


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--livraison", default=None)
    ap.add_argument("--verifier", type=Path, default=None, help="vérifier un paquet déjà copié (public ou restreint)")
    a = ap.parse_args(argv)
    if a.verifier:
        dossiers = [a.verifier]
    else:
        cible = recuperer_public(a.livraison)
        dossiers = [cible / "public"] + ([cible / "restricted"] if (cible / "restricted").is_dir() else [])
    rc = 0
    for d in dossiers:
        err = verifier(d)
        print(f"{d.relative_to(RACINE) if d.is_relative_to(RACINE) else d} : " +
              ("conforme" if not err else f"{len(err)} erreur(s)"))
        for e in err[:20]:
            print("  -", e)
        rc |= bool(err)
    return rc


if __name__ == "__main__":
    sys.exit(main())
