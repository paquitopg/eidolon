"""EID-DATA-01 — Acquisition du référentiel CPPAP et de la Public Suffix List.

- Télécharge la ressource CSV officielle CPPAP (data.gouv.fr), vérifie le SHA-1 publié,
  calcule le SHA-256, puis écrit une projection **minimisée** (sans `editeur` ni `siret`)
  dans data/raw/cppap/<version>/. Le fichier complet n'est jamais écrit sur disque.
- Fige la Public Suffix List à un commit GitHub précis (+ vecteurs de test officiels).
- Écrit un manifeste JSON de provenance.

Usage : .venv/bin/python -I scripts/01_acquire_cppap.py [--psl-commit SHA]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
UA = "eidolon-data-prep/0.2 (research; open data)"
DATASET_API = "https://www.data.gouv.fr/api/1/datasets/5bb834e89ce2e7693d2456a5/"
RESOURCE_ID = "a98cced2-babe-45b4-95dd-ce5336155dbc"
EXCLUDED_COLUMNS = ["editeur", "siret"]  # minimisation RGPD (voir docs/data/cppap.md, « Méthode »)
EXPECTED_COLUMNS = [
    "editeur", "siret", "forme_juridique", "departement", "type_de_presse",
    "nom_du_titre_de_presse", "statut_inscription", "demande_en_cours",
    "date_depot_derniere_demande", "numero_cppap", "date_expiration_inscription",
    "date_derniere_decision", "qualification", "regime_derogatoire", "ajl", "url_spel",
    "categorie_publication", "sous_categorie_publication",
]
PSL_REPO = "publicsuffix/list"


def http_get(url: str) -> tuple[bytes, dict]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(), dict(r.headers)


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def acquire_cppap() -> dict:
    meta_bytes, _ = http_get(DATASET_API)
    meta = json.loads(meta_bytes)
    res = next(r for r in meta["resources"] if r["id"] == RESOURCE_ID)
    version = res["last_modified"]  # ex. 2026-11-30T16:08:07+00:00
    # Le champ `checksum` de data.gouv.fr peut rester figé sur une version antérieure
    # (constaté le 2026-12-01) ; l'empreinte `analysis:checksum` est recalculée à chaque
    # analyse. On l'utilise si sa date d'analyse correspond à la version courante.
    extras = res.get("extras") or {}
    published_sha1 = (res.get("checksum") or {}).get("value")
    analysis_sha1 = extras.get("analysis:checksum")
    analysis_date = (extras.get("analysis:last-modified-at") or "").replace("Z", "+00:00")
    if analysis_sha1 and analysis_date[:19] == version[:19]:
        expected_sha1, sha1_ref = analysis_sha1, "analysis:checksum"
    else:
        expected_sha1, sha1_ref = published_sha1, "checksum"
    version_tag = version[:19].replace(":", "").replace("-", "") + "Z"

    raw, headers = http_get(res["latest"])
    retrieved_at = now_utc()
    sha1 = hashlib.sha1(raw).hexdigest()
    sha256 = hashlib.sha256(raw).hexdigest()
    if expected_sha1 and sha1 != expected_sha1:
        sys.exit(f"ERREUR : SHA-1 {sha1} ≠ SHA-1 publié {expected_sha1} — arrêt, rien n'est écrit.")

    text = raw.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";")
    header = next(reader)
    if header != EXPECTED_COLUMNS:
        sys.exit(f"ERREUR : schéma inattendu {header}")
    keep_idx = [i for i, c in enumerate(header) if c not in EXCLUDED_COLUMNS]
    rows = [[row[i] for i in keep_idx] for row in reader]
    bad = [len(r) for r in rows if len(r) != len(keep_idx)]
    if bad:
        sys.exit(f"ERREUR : {len(bad)} lignes de largeur inattendue")

    out_dir = LAB / "data" / "raw" / "cppap" / version_tag
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "cppap_minimized.csv"
    if out_csv.exists():
        sys.exit(f"ERREUR : {out_csv} existe déjà — on n'écrase pas un snapshot.")
    buf = io.StringIO(newline="")
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow([header[i] for i in keep_idx])
    w.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    out_csv.write_bytes(data)
    out_csv.chmod(0o444)

    manifest = {
        "source": "CPPAP",
        "dataset_id": meta["id"],
        "dataset_page": meta["page"],
        "resource_id": RESOURCE_ID,
        "resource_url": res["url"],
        "download_url": res["latest"],
        "license": meta["license"],
        "license_url": "https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf",
        "attribution": "Ministère de la Culture – CPPAP",
        "source_version": version,
        "retrieved_at": retrieved_at,
        "http_headers": {k: headers.get(k) for k in ("Last-Modified", "Content-Length", "ETag", "Content-Type")},
        "original_file": {
            "bytes": len(raw), "sha1": sha1, "sha1_expected": expected_sha1,
            "sha1_expected_field": sha1_ref, "sha1_checksum_field": published_sha1,
            "sha1_analysis_field": analysis_sha1, "analysis_last_modified_at": extras.get("analysis:last-modified-at"),
            "sha1_match": sha1 == expected_sha1, "sha256": sha256,
            "n_rows": len(rows), "n_columns": len(header), "columns": header,
            "persisted": False,
            "note": "Fichier complet non conservé (minimisation) ; seule la projection ci-dessous est écrite.",
        },
        "minimized_file": {
            "path": str(out_csv.relative_to(LAB)), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "columns": [header[i] for i in keep_idx], "excluded_columns": EXCLUDED_COLUMNS,
        },
    }
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"CPPAP {version} : {len(rows)} lignes, SHA-1 vérifié={manifest['original_file']['sha1_match']} → {out_csv}")
    return manifest


def acquire_psl(commit: str | None) -> dict:
    if commit is None:
        api = f"https://api.github.com/repos/{PSL_REPO}/commits?path=public_suffix_list.dat&per_page=1"
        info = json.loads(http_get(api)[0])[0]
        commit, commit_date = info["sha"], info["commit"]["committer"]["date"]
    else:
        info = json.loads(http_get(f"https://api.github.com/repos/{PSL_REPO}/commits/{commit}")[0])
        commit_date = info["commit"]["committer"]["date"]
    out_dir = LAB / "data" / "reference" / "psl" / commit[:12]
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, path in (("public_suffix_list.dat", "public_suffix_list.dat"), ("test_psl.txt", "tests/test_psl.txt")):
        dst = out_dir / name
        if not dst.exists():
            body, _ = http_get(f"https://raw.githubusercontent.com/{PSL_REPO}/{commit}/{path}")
            dst.write_bytes(body)
            dst.chmod(0o444)
        files[name] = {"sha256": hashlib.sha256(dst.read_bytes()).hexdigest(), "bytes": dst.stat().st_size}
    manifest = {
        "source": "Public Suffix List", "repo": f"https://github.com/{PSL_REPO}",
        "commit": commit, "commit_date": commit_date, "license": "MPL-2.0",
        "retrieved_at": now_utc(), "files": files,
        "version_label": f"{commit[:12]}@{commit_date}",
    }
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"PSL commit {commit[:12]} ({commit_date}) → {out_dir}")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--psl-commit", default=None, help="commit PSL à figer (défaut : dernier commit)")
    ap.add_argument("--skip-cppap", action="store_true")
    a = ap.parse_args()
    if not a.skip_cppap:
        acquire_cppap()
    acquire_psl(a.psl_commit)
