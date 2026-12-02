"""EID-DATA-01 — Préparation (locale) de l'export vers le S3 de l'équipe. AUCUN upload.

Copie dans export_s3/ les datasets validés (CPPAP v0.3.0, COG 2026), le lexique à annoter et
leurs manifestes, selon l'arborescence des clés S3 proposées sous s3://paquitop/eidolon/reference/.
Contrôles : licences documentées, colonnes personnelles absentes, recherche de motifs personnels
(e-mails, téléphones, SIRET/SIREN) dans tous les fichiers texte. Échec si un contrôle échoue.

Le préfixe S3 eidolon/ est LISIBLE EN ANONYME : tout fichier exporté doit être publiable.

Usage : .venv/bin/python -I scripts/20_prepare_s3_export.py [--with-raw-cppap]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
OUT = LAB / "export_s3"
S3_PREFIX = "s3://paquitop/eidolon/"
CPPAP_V = "20261130T160807Z"
FORBIDDEN_COLUMNS = {"editeur", "siret", "siren", "email", "telephone", "nom", "prenom"}
PATTERNS = {
    "email": re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    # les suites collées à des caractères hexadécimaux (empreintes, identifiants tc:…) ne sont pas des numéros
    "phone_fr": re.compile(rb"(?<![0-9A-Fa-f])(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?![0-9A-Fa-f])"),
    "siret_like_14_digits": re.compile(rb"(?<![0-9A-Fa-f])\d{14}(?![0-9A-Fa-f])"),
}
# Exceptions examinées une par une (préfixe en minuscules → justification). Toute autre occurrence bloque.
REVIEWED = {
    b"l@cfdt.com": "Titre de presse « L@CFDT.COM.TÉ » (cppap:2507693), publication d'une organisation "
                   "syndicale inscrite au registre public ; pas une adresse de personne physique.",
}
LICENSES = {
    "cppap": ("Licence Ouverte / Open Licence v2.0 (Etalab)",
              "https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf",
              "Ministère de la Culture – CPPAP, « Liste des publications de presse et des services de presse en ligne », data.gouv.fr, version du 30/11/2026"),
    "cog": ("Licence Ouverte (Etalab) — identifiant data.gouv.fr « fr-lo »",
            "https://www.data.gouv.fr/datasets/code-officiel-geographique-1",
            "Insee, Code officiel géographique, millésime 2026"),
    "lexicon": ("Licence Ouverte v2.0 (dérivé des titres CPPAP)", "", "Dérivé de : Ministère de la Culture – CPPAP, version du 30/11/2026"),
}


def plan(with_raw: bool) -> list[tuple[Path, str, str]]:
    """(source locale, clé S3 relative à eidolon/, famille de licence)."""
    items: list[tuple[Path, str, str]] = []
    pc = LAB / "data" / "processed" / "cppap" / CPPAP_V
    for name in ["media_reference", "media_domains", "media_domain_links", "hard_negative_candidates", "cppap_clean"]:
        for ext in ("parquet", "csv"):
            items.append((pc / f"{name}.{ext}", f"reference/cppap/{CPPAP_V}/{name}.{ext}", "cppap"))
    items.append((LAB / "reports" / f"stats_before_after_{CPPAP_V}.json", f"reference/cppap/{CPPAP_V}/stats_before_after.json", "cppap"))
    items.append((LAB / "data" / "raw" / "cppap" / CPPAP_V / "MANIFEST.json", f"reference/cppap/{CPPAP_V}/source_manifest.json", "cppap"))
    psl = sorted((LAB / "data" / "reference" / "psl").iterdir())[-1]
    items.append((psl / "MANIFEST.json", f"reference/cppap/{CPPAP_V}/psl_manifest.json", "cppap"))
    if with_raw:
        items.append((LAB / "data" / "raw" / "cppap" / CPPAP_V / "cppap_minimized.csv",
                      f"reference/cppap/{CPPAP_V}/raw/cppap_minimized.csv", "cppap"))
    gc = LAB / "data" / "processed" / "cog" / "2026"
    for name in ["geo_names", "geo_variants"]:
        for ext in ("parquet", "csv"):
            items.append((gc / f"{name}.{ext}", f"reference/cog/2026/{name}.{ext}", "cog"))
    items.append((LAB / "reports" / "stats_geo_names_2026.json", "reference/cog/2026/stats_geo_names.json", "cog"))
    items.append((LAB / "data" / "raw" / "cog" / "2026" / "MANIFEST.json", "reference/cog/2026/source_manifest.json", "cog"))
    items.append((LAB / "data" / "interim" / "lexicon" / "press_lexicon_annotation_v1.csv",
                  "reference/lexicon/v1/press_lexicon_annotation_v1.csv", "lexicon"))
    guide = next((g for g in (LAB / "docs" / "data" / "lexicon-annotation-guide.md",  # emplacement dans le dépôt
                              LAB / "docs" / "LEXICON_ANNOTATION_GUIDE.md") if g.exists()),     # emplacement dans le lab
                 LAB / "docs" / "data" / "lexicon-annotation-guide.md")
    items.append((guide, "reference/lexicon/v1/LEXICON_ANNOTATION_GUIDE.md", "lexicon"))
    return items


def scan(path: Path) -> dict:
    data = path.read_bytes()
    res: dict = {}
    if path.suffix in (".csv", ".json", ".md"):
        reviewed = []
        for k, p in PATTERNS.items():
            n = 0
            for m in p.finditer(data):
                hit = m.group().lower()
                why = next((v for pre, v in REVIEWED.items() if hit.startswith(pre)), None)
                if why:
                    reviewed.append({"pattern": k, "value": m.group().decode("utf-8", "replace"), "reason": why})
                else:
                    n += 1
            res[k] = n
        if reviewed:
            res["reviewed_exceptions"] = reviewed
    if path.suffix == ".csv":
        header = data.split(b"\n", 1)[0].decode("utf-8").lower().split(",")
        res["forbidden_columns"] = sorted(FORBIDDEN_COLUMNS & {h.strip('"') for h in header})
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq
        res["forbidden_columns"] = sorted(FORBIDDEN_COLUMNS & set(pq.read_schema(path).names))
    return res


README = """# eidolon — référentiels (EID-DATA-01)

Préfixe public : tout ce dossier est lisible en anonyme. Aucune donnée personnelle (contrôles dans `MANIFEST_EXPORT.json`).

| Dossier | Contenu | Licence et mention obligatoire |
|---|---|---|
| `cppap/{v}/` | Référentiel CPPAP v0.3.0 : `media_reference` (références textuelles), `media_domains` (références de domaines), `media_domain_links`, `hard_negative_candidates` (**candidats non vérifiés, aucun label**), `cppap_clean` ; CSV + Parquet ; manifestes source, PSL et statistiques | {l_cppap} — « {a_cppap} » |
| `cog/2026/` | Noms de lieux du COG : `geo_names` (40 503 entités), `geo_variants` (67 099 variantes) | {l_cog} — « {a_cog} » |
| `lexicon/v1/` | Paquet d'annotation du lexique journalistique (400 items, catégories vides) + guide | {l_lex} — « {a_lex} » |

Documentation : `docs/data/cppap.md` du dépôt. Colonnes `editeur` et `siret` de la source exclues avant toute écriture.
CSV : séparateur `,`, UTF-8, listes jointes par `|`. Parquet : types natifs.
"""


def main(with_raw: bool) -> dict:
    if OUT.exists():
        sys.exit(f"ERREUR : {OUT} existe déjà — supprimer ou renommer avant de régénérer.")
    items = plan(with_raw)
    missing = [str(s) for s, _, _ in items if not s.exists()]
    if missing:
        sys.exit(f"ERREUR : fichiers manquants : {missing}")
    files, problems = [], []
    for src, key, fam in items:
        dst = OUT / key
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        sc = scan(dst)
        hits = {k: v for k, v in sc.items() if k != "reviewed_exceptions" and (v if isinstance(v, int) else len(v))}
        if hits:
            problems.append({"key": key, "hits": hits})
        files.append({"local_path": str(dst), "source_path": str(src.relative_to(LAB)), "s3_key": S3_PREFIX + key,
                      "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
                      "license": LICENSES[fam][0], "attribution": LICENSES[fam][2], "pii_scan": sc})
    readme = OUT / "reference" / "README.md"
    readme.write_text(README.format(v=CPPAP_V, l_cppap=LICENSES["cppap"][0], a_cppap=LICENSES["cppap"][2],
                                    l_cog=LICENSES["cog"][0], a_cog=LICENSES["cog"][2],
                                    l_lex=LICENSES["lexicon"][0], a_lex=LICENSES["lexicon"][2]), encoding="utf-8")
    files.append({"local_path": str(readme), "source_path": "(généré)", "s3_key": S3_PREFIX + "reference/README.md",
                  "bytes": readme.stat().st_size, "sha256": hashlib.sha256(readme.read_bytes()).hexdigest(),
                  "license": "—", "attribution": "—", "pii_scan": scan(readme)})
    manifest = {"s3_prefix": S3_PREFIX + "reference/", "public_read": True, "files": files,
                "total_bytes": sum(f["bytes"] for f in files), "pii_problems": problems}
    (OUT / "MANIFEST_EXPORT.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    # Manifeste PUBLIC (uploadé) : sans aucun chemin local.
    public = {"s3_prefix": manifest["s3_prefix"], "pii_problems": problems,
              "files": [{"key": f["s3_key"].replace(S3_PREFIX, ""), "bytes": f["bytes"], "sha256": f["sha256"],
                         "license": f["license"], "attribution": f["attribution"],
                         "pii_scan": {k: v for k, v in f["pii_scan"].items()}} for f in files]}
    (OUT / "reference" / "MANIFEST.json").write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding="utf-8")
    leak = [p for p in (OUT / "reference").rglob("*") if p.is_file() and p.suffix in (".json", ".md", ".csv")
            and str(LAB).encode() in p.read_bytes()]
    if leak:
        sys.exit(f"ERREUR : chemin local présent dans {leak}")
    print(json.dumps({"files": len(files), "total_bytes": manifest["total_bytes"], "pii_problems": problems},
                     ensure_ascii=False, indent=1))
    if problems:
        sys.exit("ATTENTION : motifs à examiner avant tout upload (voir MANIFEST_EXPORT.json).")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-raw-cppap", action="store_true",
                    help="inclure le snapshot brut minimisé (seule copie de la version gelée du 30/11)")
    main(ap.parse_args().with_raw_cppap)
