"""EID-VISUAL-DATA-01 — Collecte du référentiel de logos (pipeline incrémental et reproductible).

Étapes (--stages, dans cet ordre) :
  seeds     référentiels d'entrée : CPPAP (+ portée B02), A05 institutions, A06 médias étrangers
            (instantanés data/raw/eidolon_reference/<commit>/), + --seed-csv pour toute liste complémentaire
  wikidata  rapproche domaine → QID par URL officielle P856 exacte ; liste les logos P154 / icônes P8972
  commons   récupère licence, auteur, catégories et URL des fichiers Commons
  download  télécharge les fichiers libres : original (SVG/PNG...) + rendu PNG 512 px fourni par Commons
  logotrust rattache les logos du jeu LogoTrust (instantané local data/raw/logotrust/<commit>/)
  bimi      DNS `default._bimi.<domaine>` des domaines éligibles + SVG désigné
  sites     logos/icônes déclarés par les sites officiels, par vagues (--waves) ; exige --enable-site-extraction
  purge     supprime les images arrivées à expiration (F02 §4) et journalise la purge
  qc        contrôle qualité → statut de validation par candidat, puis minimisation F02 (fichiers des images
            sociales et des photos extraites des sites supprimés ; URL et métadonnées conservées)
  report    exports (CSV/Parquet), planches contact, rapport de couverture Markdown

Incrémental : un domaine déjà interrogé il y a moins de --max-age-days jours n'est pas réinterrogé ; un fichier
déjà téléchargé avec succès (journal `fetch_log`, fichier présent) n'est pas retéléchargé ; les échecs sont
retentés au run suivant. Les décisions humaines (--apply-review) ne sont jamais écrasées.

Usage :
  .venv/bin/python -I scripts/50_collect_logos.py                       # toutes les étapes ouvertes, CPPAP
  .venv/bin/python -I scripts/50_collect_logos.py --limit 50            # essai sur 50 domaines
  .venv/bin/python -I scripts/50_collect_logos.py --seed-csv a06.csv --seed-type media_foreign
  .venv/bin/python -I scripts/50_collect_logos.py --stages qc,report --apply-review review.csv
Sorties : data/processed/logos/logo_ref.sqlite, data/processed/logos/images/, data/processed/logos/exports/<run_id>/,
          reports/LOGOS_COVERAGE_<run_id>.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

from logos_lib import VERSION, commons, images, live, report, rights, seeds, wikidata  # noqa: E402
from logos_lib.http import Fetcher  # noqa: E402
from logos_lib.store import LOGO_INDEX_SQL, Store, now  # noqa: E402

LAB = HERE.parent
OUT = LAB / "data" / "processed" / "logos"
ALL_STAGES = ["seeds", "wikidata", "commons", "download", "logotrust", "bimi", "sites", "purge", "qc", "report"]
DEFAULT_STAGES = ["seeds", "wikidata", "commons", "download", "logotrust", "bimi", "qc", "report"]


def cand_id(entity_id: str, source: str, ref: str) -> str:
    return hashlib.sha1(f"{entity_id}|{source}|{ref}".encode()).hexdigest()[:16]


def latest(p: Path) -> Path:
    return sorted(x for x in p.iterdir() if x.is_dir())[-1]


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


# --- étapes ---------------------------------------------------------------------------------------------------
def stage_seeds(st: Store, args) -> dict:
    loaded = []
    if not args.no_cppap:
        b02 = sorted((LAB / "data" / "interim" / "local_press_index").glob("cppap_media_*/results.parquet"))
        loaded.append(seeds.load_cppap(args.cppap_dir or latest(LAB / "data" / "processed" / "cppap"),
                                       b02[-1] if b02 else None))
    if not args.no_eidolon_refs:
        ref_dir, label = eidolon_reference_dir(args)
        for kind, fname in (("a05", "institutions.csv"), ("a06", "medias_etrangers.csv")):
            if ref_dir and (ref_dir / fname).exists():
                loaded.append(seeds.load_eidolon_reference(ref_dir / fname, kind, label))
    for p in args.seed_csv or []:
        loaded.append(seeds.load_generic_csv(Path(p), args.seed_type))
    n = 0
    for rows, version in loaded:
        src = version.split(":", 1)[0]
        for r in rows:
            st.upsert("entities", {"entity_id": r["entity_id"], "entity_name": r["entity_name"],
                                   "entity_type": r["entity_type"], "country": r["country"], "seed_source": src,
                                   "seed_version": version, "attrs": r["attrs"], "updated_at": now()},
                      ("entity_id",))
            st.upsert("entity_domains", {"entity_id": r["entity_id"], "domain": r["domain"],
                                         "hostnames": r["hostnames"], "seed_source": src}, ("entity_id", "domain"))
            n += 1
    st.commit()
    return {"seed_rows": n, "seed_versions": [v for _, v in loaded]}


def eidolon_reference_dir(args) -> tuple[Path | None, str]:
    """A05/A06 : --eidolon-ref-dir, sinon src/eidolon/reference/ (dans le repo), sinon le dernier instantané
    data/raw/eidolon_reference/<commit>/ (espace de travail hors repo)."""
    if args.eidolon_ref_dir:
        return args.eidolon_ref_dir, args.eidolon_ref_dir.name
    src = LAB / "src" / "eidolon" / "reference"
    if (src / "institutions.csv").exists():
        try:
            rev = subprocess.run(["git", "-C", str(LAB), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                                 text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            rev = ""
        return src, rev or "worktree"
    snap = LAB / "data" / "raw" / "eidolon_reference"
    return (latest(snap), latest(snap).name) if snap.is_dir() and any(snap.iterdir()) else (None, "")


def logotrust_dir(args) -> Path | None:
    """Instantané LogoTrust : --logotrust-dir, sinon le dernier de data/raw/logotrust/ ; --acquire-logotrust le
    clone (dépôt public KOR-Labs/logo-trust, 16 Mo, CC BY-SA 4.0) s'il est absent."""
    if args.logotrust_dir:
        return args.logotrust_dir
    base = LAB / "data" / "raw" / "logotrust"
    if (not base.is_dir() or not any(base.iterdir())) and args.acquire_logotrust:
        tmp = base / "_clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", live.LOGOTRUST_REPO, str(tmp)], check=True, timeout=300)
        commit = subprocess.run(["git", "-C", str(tmp), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                                text=True, check=True).stdout.strip()
        shutil.rmtree(tmp / ".git")
        tmp.rename(base / commit)
    return latest(base) if base.is_dir() and any(base.iterdir()) else None


def _domains(st: Store, args) -> list[dict]:
    rows = st.q("SELECT domain, hostnames FROM entity_domains ORDER BY domain")
    seen, out = set(), []
    for r in rows:
        if r["domain"] in seen:
            continue
        seen.add(r["domain"])
        out.append({"domain": r["domain"], "hostnames": json.loads(r["hostnames"] or "[]")})
    if args.only_domains:
        keep = set(args.only_domains)
        out = [d for d in out if d["domain"] in keep]
    return out[: args.limit] if args.limit else out


def stage_wikidata(st: Store, f: Fetcher, args, run_id: str) -> dict:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=args.max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    fresh = {r["domain"] for r in st.q("SELECT domain FROM wikidata_queries WHERE queried_at >= ?", (cutoff,))}
    todo = [d for d in _domains(st, args) if d["domain"] not in fresh]
    log(f"wikidata: {len(todo)} domaines à interroger ({len(fresh)} à jour)")
    matches = wikidata.find_matches(f, todo, batch_size=args.sparql_batch)
    ts = now()
    by_dom = {}
    for m in matches:
        by_dom.setdefault(m["domain"], []).append(m)
    n_stale = 0
    for d in todo:
        st.con.execute("DELETE FROM wikidata_matches WHERE domain=?", (d["domain"],))
        # candidats Wikidata d'un QID qui ne correspond plus à ce domaine : retirés (fichiers conservés sur disque)
        keep = {m["qid"] for m in by_dom.get(d["domain"], [])}
        for c in st.q("SELECT candidate_id, qid FROM logo_candidates WHERE domain=? AND source LIKE 'wikidata%'",
                      (d["domain"],)):
            if c["qid"] not in keep:
                for t in ("validation", "logo_files", "logo_candidates"):
                    st.con.execute(f"DELETE FROM {t} WHERE candidate_id=?", (c["candidate_id"],))
                n_stale += 1
        for m in by_dom.get(d["domain"], []):
            st.upsert("wikidata_matches", {**m, "retrieved_at": ts}, ("domain", "qid"))
        st.upsert("wikidata_queries", {"domain": d["domain"], "queried_at": ts,
                                       "n_items": len(by_dom.get(d["domain"], [])), "run_id": run_id}, ("domain",))
    st.commit()
    # logos : pour tous les QID des domaines traités dans ce run
    qids = sorted({m["qid"] for m in matches})
    logos = wikidata.fetch_logos(f, qids) if qids else []
    log(f"wikidata: {len(matches)} correspondances, {len(qids)} QID, {len(logos)} déclarations logo")
    by_qid = {}
    for lg in logos:
        by_qid.setdefault(lg["qid"], []).append(lg)
    # déclarations retirées de Wikidata depuis le run précédent → candidats retirés
    live = {(lg["qid"], lg["commons_file"] or lg["value"]) for lg in logos}
    for q in qids:
        for c in st.q("SELECT candidate_id, source_ref FROM logo_candidates WHERE qid=? AND source LIKE 'wikidata%'",
                      (q,)):
            if (q, c["source_ref"]) not in live:
                for t in ("validation", "logo_files", "logo_candidates"):
                    st.con.execute(f"DELETE FROM {t} WHERE candidate_id=?", (c["candidate_id"],))
                n_stale += 1
    dom_ents = {}
    for r in st.q("SELECT entity_id, domain FROM entity_domains"):
        dom_ents.setdefault(r["domain"], []).append(r["entity_id"])
    n = 0
    for m in matches:
        for lg in by_qid.get(m["qid"], []):
            src = f"wikidata_{lg['property'].lower()}"
            ref = lg["commons_file"] or lg["value"]
            itype = wikidata.LOGO_PROPS.get(lg["property"], "logo")
            for eid in dom_ents.get(m["domain"], []):
                cid = cand_id(eid, src, ref)
                prev = st.q("SELECT discovered_at, image_type FROM logo_candidates WHERE candidate_id=?", (cid,))
                st.upsert("logo_candidates", {
                    "candidate_id": cid, "entity_id": eid, "domain": m["domain"], "qid": m["qid"], "source": src,
                    "source_property": lg["property"], "source_ref": ref, "source_url": lg["value"],
                    "image_type": prev[0]["image_type"] if prev else itype, "statement_rank": lg["rank"],
                    "start_time": lg["start_time"], "end_time": lg["end_time"], "is_current": int(not lg["end_time"]),
                    "discovered_at": prev[0]["discovered_at"] if prev else now(), "run_id": run_id}, ("candidate_id",))
                n += 1
    st.commit()
    return {"domains_queried": len(todo), "matches": len(matches), "qids": len(qids), "stale_removed": n_stale,
            "logo_statements": len(logos), "candidates_upserted": n}


def stage_commons(st: Store, f: Fetcher, args) -> dict:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=args.max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    titles = [r["source_ref"] for r in st.q(
        """SELECT DISTINCT c.source_ref FROM logo_candidates c LEFT JOIN commons_files cf ON cf.commons_file=c.source_ref
           WHERE c.source IN ('wikidata_p154','wikidata_p8972') AND (cf.fetched_at IS NULL OR cf.fetched_at < ?)""",
        (cutoff,))]
    log(f"commons: {len(titles)} fichiers à décrire")
    infos = commons.fetch_file_info(f, titles) if titles else []
    for i in infos:
        st.upsert("commons_files", {**i, "fetched_at": now()}, ("commons_file",))
    st.commit()
    # affinage du type (wordmark) une fois les catégories connues
    for r in st.q("""SELECT c.candidate_id, c.source_property, cf.categories, cf.commons_file FROM logo_candidates c
                     JOIN commons_files cf ON cf.commons_file=c.source_ref WHERE cf.missing=0"""):
        t = commons.classify(r["source_property"], json.loads(r["categories"] or "[]"), r["commons_file"])
        st.con.execute("UPDATE logo_candidates SET image_type=? WHERE candidate_id=?", (t, r["candidate_id"]))
    # classe de droits (stockage / analyse / redistribution) d'après la licence Commons du fichier
    for r in st.q("""SELECT c.candidate_id, cf.license_code, cf.license_short, cf.missing FROM logo_candidates c
                     LEFT JOIN commons_files cf ON cf.commons_file=c.source_ref WHERE c.source LIKE 'wikidata%'"""):
        rc = "unknown" if (r["missing"] or r["missing"] is None) else rights.commons_class(r["license_code"],
                                                                                            r["license_short"])
        st.con.execute("UPDATE logo_candidates SET rights_class=? WHERE candidate_id=?", (rc, r["candidate_id"]))
    st.commit()
    return {"files_described": len(infos), "missing": sum(i.get("missing", 0) for i in infos),
            "not_free": sum(1 for i in infos if not i.get("missing") and not i.get("is_free"))}


def _download(st: Store, f: Fetcher, url: str, kind: str, run_id: str, guard=None) -> str | None:
    sha = st.fetched_ok(url)
    if sha:
        return sha
    r = f.get(url, redirect_guard=guard) if guard else f.get(url)
    if not r.ok:
        st.log_fetch(url, kind, "error", r.status, r.error or f"http_{r.status}", None, run_id)
        return None
    info = images.inspect(r.body, (r.headers.get("Content-Type") or "").split(";")[0].strip() or None)
    if not info["mime"] or not info["mime"].startswith("image/"):
        st.log_fetch(url, kind, "error", r.status, "not_an_image", None, run_id)
        return None
    sha = st.put_asset(r.body, info)
    st.log_fetch(url, kind, "ok", r.status, None, sha, run_id)
    return sha


def stage_download(st: Store, f: Fetcher, args, run_id: str) -> dict:
    rows = st.q("""SELECT c.candidate_id, cf.original_url, cf.raster_url FROM logo_candidates c
                   JOIN commons_files cf ON cf.commons_file=c.source_ref
                   WHERE cf.missing=0 AND cf.is_free=1 ORDER BY c.candidate_id""")
    urls = {}
    for r in rows:
        urls.setdefault(r["original_url"], []).append((r["candidate_id"], "original"))
        if r["raster_url"]:
            urls.setdefault(r["raster_url"], []).append((r["candidate_id"], "png_raster"))
    todo = [u for u in urls if not st.fetched_ok(u)]
    log(f"download: {len(urls)} URL distinctes, {len(todo)} à télécharger")
    ok = err = consecutive_429 = 0
    throttled = False
    for i, u in enumerate(sorted(urls)):
        sha = _download(st, f, u, "commons_image", run_id)
        if not sha:
            last = st.q("SELECT http_status FROM fetch_log WHERE url=?", (u,))
            consecutive_429 = consecutive_429 + 1 if last and last[0][0] == 429 else 0
            if consecutive_429 >= args.max_consecutive_429:
                # coupe-circuit : on ne s'acharne pas sur un serveur qui nous limite ; reprise au run suivant
                log(f"download: {consecutive_429} refus 429 consécutifs → arrêt de l'étape (reprise incrémentale)")
                throttled = True
                err += 1
                break
        else:
            consecutive_429 = 0
        if sha:
            ok += 1
            for cid, rend in urls[u]:
                st.upsert("logo_files", {"candidate_id": cid, "rendition": rend, "url": u, "sha256": sha,
                                         "retrieved_at": st.q("SELECT fetched_at FROM fetch_log WHERE url=?", (u,))[0][0]},
                          ("candidate_id", "rendition"))
        else:
            err += 1
        st.commit()  # transaction courte : la base peut être partagée avec un autre processus (WAL)
        if i % 50 == 0:
            log(f"  {i}/{len(urls)} (ok={ok}, échecs={err})")
    st.commit()
    remaining = sum(1 for u in urls if not st.fetched_ok(u))
    return {"urls": len(urls), "to_download_at_start": len(todo), "ok": ok, "errors": err,
            "remaining": remaining, "throttled": throttled}


def stage_report(st: Store, run_id: str, run_counts: dict) -> dict:
    exp = OUT / "exports" / run_id
    exp.mkdir(parents=True, exist_ok=True)
    cov = report.coverage(st)
    idx, ents = cov.pop("_idx"), cov.pop("_ents")
    idx.to_parquet(exp / "logo_index.parquet", index=False)
    idx.to_csv(exp / "logo_index.csv", index=False)
    ents.drop(columns=["attrs"]).to_csv(exp / "entity_coverage.csv", index=False)
    for name, sql in {"wikidata_matches": "SELECT * FROM wikidata_matches ORDER BY domain",
                      "failures": "SELECT * FROM fetch_log WHERE status NOT IN ('ok','purged') ORDER BY kind, url",
                      "site_policy": "SELECT * FROM site_policy ORDER BY wave, domain",
                      "bimi_records": "SELECT * FROM bimi_records WHERE record IS NOT NULL ORDER BY domain",
                      "collection_journal": "SELECT * FROM collection_journal ORDER BY run_id, source, wave"}.items():
        pd.read_sql_query(sql, st.con).to_csv(exp / f"{name}.csv", index=False)
    rq = idx[idx.validation_status == "needs_review"].drop_duplicates("candidate_id")[
        ["candidate_id", "entity_id", "entity_name", "official_domain", "qid", "source", "extraction_origin",
         "image_type", "image_url", "local_path", "validation_flags"]].copy()
    for c in ("decision", "reviewer", "notes"):
        rq[c] = ""
    rq.to_csv(exp / "review_queue.csv", index=False)
    sheets = report.contact_sheets(st, idx, exp)
    manifest = {"run_id": run_id, "pipeline_version": VERSION, "generated_at": now(),
                "db": str((OUT / "logo_ref.sqlite").relative_to(LAB)),
                "images_dir": str((OUT / "images").relative_to(LAB)), "run_counts": run_counts,
                "coverage": cov, "files": sorted(p.name for p in exp.iterdir())}
    (exp / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str))
    md = report.render_markdown(run_id, VERSION, cov, run_counts, str(exp.relative_to(LAB)), sheets)
    (LAB / "reports" / f"LOGOS_COVERAGE_{run_id}.md").write_text(md)
    return {"exports": str(exp.relative_to(LAB)), "contact_sheets": len(sheets)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stages", default=",".join(DEFAULT_STAGES))
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--cppap-dir", type=Path, default=None)
    ap.add_argument("--no-cppap", action="store_true")
    ap.add_argument("--no-eidolon-refs", action="store_true", help="ne pas charger A05/A06")
    ap.add_argument("--eidolon-ref-dir", type=Path, default=None)
    ap.add_argument("--logotrust-dir", type=Path, default=None)
    ap.add_argument("--acquire-logotrust", action="store_true", help="cloner LogoTrust s'il est absent")
    ap.add_argument("--seed-csv", action="append")
    ap.add_argument("--seed-type", default=None)
    ap.add_argument("--limit", type=int, default=None, help="n premiers domaines (essai)")
    ap.add_argument("--only-domains", nargs="*")
    ap.add_argument("--max-age-days", type=float, default=30)
    ap.add_argument("--sparql-batch", type=int, default=150)
    ap.add_argument("--min-interval", type=float, default=1.0, help="secondes entre requêtes vers un même hôte")
    ap.add_argument("--max-consecutive-429", type=int, default=3)
    ap.add_argument("--http-retries", type=int, default=1, help="reprises sur 429/5xx (attente exponentielle)")
    ap.add_argument("--waves", default="w1", help="vagues BIMI/sites : w1,w2,w3,w4 (voir logos_lib/live.py)")
    ap.add_argument("--enable-site-extraction", action="store_true")
    ap.add_argument("--site-workers", type=int, default=8, help="sites traités en parallèle (1 requête/2 s par hôte)")
    ap.add_argument("--purge-at", default=None, help="date UTC de référence pour la purge (tests)")
    ap.add_argument("--apply-review", type=Path, default=None)
    ap.add_argument("--db", type=Path, default=OUT / "logo_ref.sqlite")
    ap.add_argument("--images-dir", type=Path, default=OUT / "images")
    args = ap.parse_args()
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    bad = set(stages) - set(ALL_STAGES)
    if bad:
        ap.error(f"étapes inconnues : {bad}")
    waves = [w.strip() for w in args.waves.split(",") if w.strip()]
    if set(waves) - set(live.WAVES):
        ap.error(f"vagues inconnues : {set(waves) - set(live.WAVES)}")
    run_id = args.run_id or f"{VERSION}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    st = Store(args.db, args.images_dir)
    f = Fetcher(min_interval=args.min_interval, retries=args.http_retries)
    counts = {}
    started = now()
    try:
        for s in ALL_STAGES:
            if s not in stages:
                continue
            log(f"== {s}")
            if s == "seeds":
                counts[s] = stage_seeds(st, args)
            elif s == "wikidata":
                counts[s] = stage_wikidata(st, f, args, run_id)
            elif s == "commons":
                counts[s] = stage_commons(st, f, args)
            elif s == "download":
                counts[s] = stage_download(st, f, args, run_id)
            elif s == "logotrust":
                lt = logotrust_dir(args)
                counts[s] = live.stage_logotrust(st, lt, run_id) if lt else \
                    {"skipped": "instantané LogoTrust absent (option --acquire-logotrust)"}
            elif s == "bimi":
                counts[s] = live.stage_bimi(st, waves, args, run_id)
            elif s == "sites":
                counts[s] = live.stage_sites(st, waves, args, run_id)
            elif s == "purge":
                counts[s] = live.purge_expired(st, run_id, args.purge_at)
            elif s == "qc":
                if args.apply_review:
                    counts["review_applied"] = report.apply_review(st, args.apply_review)
                counts[s] = dict(report.run_qc(st))
                # minimisation F02 : fichiers « other » et photos de sites retirés, puis QC recalculé
                counts["minimization"] = live.purge_minimization(st, run_id)
                if counts["minimization"]["candidates_stripped"]:
                    counts[s] = dict(report.run_qc(st))
            elif s == "report":
                counts["http_requests"] = f.n_requests
                counts[s] = stage_report(st, run_id, counts)
            log(f"   {counts.get(s)}")
    finally:
        st.upsert("runs", {"run_id": run_id, "pipeline_version": VERSION, "started_at": started,
                           "finished_at": now(), "stages": stages,
                           "params": {k: str(v) for k, v in vars(args).items()}, "counts": counts}, ("run_id",))
        st.close()
    print(json.dumps(counts, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
