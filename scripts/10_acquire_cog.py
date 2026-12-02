"""EID-DATA-01 — Acquisition du Code officiel géographique (COG) Insee, millésime 2026.

Source : data.gouv.fr, jeu Insee 58c984b088ee386cdb1261f3 (Licence Ouverte). Aucune donnée personnelle.
Écrit data/raw/cog/<millesime>/<fichier>.csv (lecture seule) + MANIFEST.json ; n'écrase jamais.

Usage : .venv/bin/python -I scripts/10_acquire_cog.py
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
UA = "eidolon-data-prep/0.3 (research; open data)"
DATASET_ID = "58c984b088ee386cdb1261f3"
MILLESIME = "2026"
RESOURCES = {  # id data.gouv.fr → rôle
    "c5800591-813b-4ce2-9a3f-739a9c5d9558": "communes (COM, COMD, COMA, ARM) au 01/01/2026",
    "e5f32177-5841-4a46-9c17-f8ff94bd38fc": "départements au 01/01/2026",
    "f7057d4e-0078-45de-95b7-2a0ce6594807": "régions au 01/01/2026",
    "f47969be-310d-4871-b6c4-6005dbf46a00": "communes des collectivités d'outre-mer au 01/01/2026",
    "eb836ef4-8be2-4a55-bfdb-eb1ad041933e": "couples code-libellé des communes depuis 1943 (historique)",
}


def get(url: str) -> tuple[bytes, dict]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(), dict(r.headers)


def main() -> None:
    meta = json.loads(get(f"https://www.data.gouv.fr/api/1/datasets/{DATASET_ID}/")[0])
    res_by_id = {r["id"]: r for r in meta["resources"]}
    out = LAB / "data" / "raw" / "cog" / MILLESIME
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for rid, role in RESOURCES.items():
        r = res_by_id[rid]
        name = r["url"].rsplit("/", 1)[-1]
        dst = out / name
        if dst.exists():
            sys.exit(f"ERREUR : {dst} existe déjà — on n'écrase pas un snapshot.")
        body, headers = get(r["url"])
        if body[:15].lower().startswith((b"<!doctype", b"<html")):
            sys.exit(f"ERREUR : {r['url']} a renvoyé du HTML, pas un CSV.")
        dst.write_bytes(body)
        dst.chmod(0o444)
        files[name] = {
            "role": role, "resource_id": rid, "url": r["url"], "resource_last_modified": r["last_modified"],
            "http_last_modified": headers.get("Last-Modified"), "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "n_lines": body.count(b"\n"),
        }
        print(f"{name} : {len(body)} octets, {files[name]['n_lines']} lignes")
    manifest = {
        "source": "Insee — Code officiel géographique", "dataset_id": DATASET_ID, "dataset_page": meta["page"],
        "license": meta["license"], "attribution": "Insee, Code officiel géographique",
        "millesime": MILLESIME, "validity_date": f"{MILLESIME}-01-01",
        "retrieved_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "files": files,
    }
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
