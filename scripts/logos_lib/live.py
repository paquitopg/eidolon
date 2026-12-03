"""Étapes 0.2.0 : LogoTrust (local), BIMI (DNS), sites officiels (par vagues), purge F02, journal de collecte.

Éligibilité aux sources « vivantes » (BIMI, sites) — `eligible_live` :
  - A05 / A06 / référentiels complémentaires : tous (domaines vérifiés par leurs responsables) ;
  - CPPAP : seulement les domaines dont au moins une publication est INSCRITE au snapshot
    (`any_registered_at_snapshot`, 976 sur 2 222). Pour les 1 246 autres, toutes les inscriptions sont échues
    (de quelques mois à 14 ans) : rien ne garantit que le domaine appartient encore au média — un domaine de presse
    abandonné puis racheté est précisément un vecteur d'usurpation. Les visiter enfreindrait la règle « aucun
    domaine suspect », et un logo trouvé n'y serait pas une référence officielle.
Vagues (ordre de collecte demandé) :
  w1 : A05 + A06 + médias CPPAP prioritaires (inscrits, portée nationale ou indéterminée, connus de Wikidata)
  w2 : CPPAP inscrits de portée régionale (B02 : région / département dans le nom)
  w3 : CPPAP inscrits de portée locale (B02 : commune dans le nom)
  w4 : autres CPPAP inscrits (portée nationale ou indéterminée, sans élément Wikidata)
"""
from __future__ import annotations

import hashlib
import json
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from . import bimi, images, logotrust, rights, sitefav
from .http import Fetcher
from .store import Store, now

LOGOTRUST_REPO = "https://github.com/KOR-Labs/logo-trust.git"
SITE_UA = "logo-ref-collector/0.2 (research prototype; official logo reference for impersonation detection)"
WAVES = ("w1", "w2", "w3", "w4")
FILTER_VERSION = "logo-ref-0.2.0"


def cand_id(entity_id: str, source: str, ref: str) -> str:
    return hashlib.sha1(f"{entity_id}|{source}|{ref}".encode()).hexdigest()[:16]


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def entity_rows(st: Store) -> list[dict]:
    rows = st.q("""SELECT e.entity_id, e.entity_type, e.seed_source, e.attrs, d.domain FROM entities e
                   JOIN entity_domains d USING(entity_id)""")
    wd = {r["domain"] for r in st.q("SELECT DISTINCT domain FROM wikidata_matches")}
    out = []
    for r in rows:
        a = json.loads(r["attrs"] or "{}")
        out.append({"entity_id": r["entity_id"], "entity_type": r["entity_type"], "seed_source": r["seed_source"],
                    "domain": r["domain"], "registered": a.get("any_registered_at_snapshot"),
                    "scope": a.get("media_scope"), "wikidata": r["domain"] in wd})
    return out


def eligible_live(e: dict) -> bool:
    return e["seed_source"] != "cppap" or bool(e["registered"])


def wave_of(e: dict) -> str | None:
    if not eligible_live(e):
        return None
    if e["seed_source"] != "cppap":
        return "w1"
    if e["scope"] == "regional":
        return "w2"
    if e["scope"] == "local":
        return "w3"
    return "w1" if e["wikidata"] else "w4"


def targets(st: Store, waves: list[str], only_domains=None, limit=None) -> dict[str, list[str]]:
    """{domaine: [entity_id...]} pour les vagues demandées (ordre : vague puis domaine)."""
    by_dom: dict[str, tuple[str, list[str]]] = {}
    for e in entity_rows(st):
        w = wave_of(e)
        if w is None or w not in waves:
            continue
        cur = by_dom.setdefault(e["domain"], (w, []))
        by_dom[e["domain"]] = (min(cur[0], w), cur[1] + [e["entity_id"]])
    items = sorted(by_dom.items(), key=lambda kv: (kv[1][0], kv[0]))
    if only_domains:
        items = [kv for kv in items if kv[0] in set(only_domains)]
    if limit:
        items = items[:limit]
    return {d: (w, ents) for d, (w, ents) in items}


def journal(st: Store, run_id: str, source: str, wave: str, **kw) -> None:
    st.upsert("collection_journal", {"run_id": run_id, "source": source, "wave": wave,
                                     "filter_version": FILTER_VERSION, **kw}, ("run_id", "source", "wave"))
    st.commit()


def _link(st: Store, cid: str, eid: str, domain: str, source: str, prop: str, ref: str, url: str, itype: str,
          rights_class: str, expires: str | None, wave: str | None, extra: dict, run_id: str,
          sha: str | None, rendition: str = "original") -> None:
    prev = st.q("SELECT discovered_at FROM logo_candidates WHERE candidate_id=?", (cid,))
    st.upsert("logo_candidates", {
        "candidate_id": cid, "entity_id": eid, "domain": domain, "qid": None, "source": source,
        "source_property": prop, "source_ref": ref, "source_url": url, "image_type": itype, "statement_rank": None,
        "start_time": None, "end_time": None, "is_current": 1,
        "discovered_at": prev[0]["discovered_at"] if prev else now(), "run_id": run_id,
        "rights_class": rights_class, "expires_at": expires, "wave": wave, "extra": extra}, ("candidate_id",))
    if sha:
        st.upsert("logo_files", {"candidate_id": cid, "rendition": rendition, "url": url, "sha256": sha,
                                 "retrieved_at": now()}, ("candidate_id", "rendition"))


# --- LogoTrust ----------------------------------------------------------------------------------------------------
def stage_logotrust(st: Store, snapshot: Path, run_id: str) -> dict:
    idx = logotrust.load(snapshot)
    start = now()
    n_dom = n_files = 0
    rows = st.q("SELECT entity_id, domain FROM entity_domains")
    for r in rows:
        hits = idx.get(r["domain"]) or idx.get(f"www.{r['domain']}")
        if not hits:
            continue
        n_dom += 1
        for h in hits:
            for p in h["files"]:
                body = p.read_bytes()
                info = images.inspect(body, "image/svg+xml")
                sha = st.put_asset(body, info)
                ref = f"logotrust:{snapshot.name}/{h['brand']}/{p.name}"
                _link(st, cand_id(r["entity_id"], "logotrust", ref), r["entity_id"], r["domain"], "logotrust",
                      "bimi_vmc_dataset", ref, f"https://github.com/KOR-Labs/logo-trust/blob/{snapshot.name}/logos/"
                      f"{urllib.parse.quote(h['brand'])}/{urllib.parse.quote(p.name)}", "logo",
                      "dataset_cc_by_sa_logo_rights_owner", None, None,
                      {"license_short": logotrust.LICENSE, "license_url": logotrust.LICENSE_URL,
                       "artist": h["brand"], "restrictions": "trademarked", "origin": "logotrust:svg",
                       "host_is_official": None}, run_id, sha)
                n_files += 1
    st.commit()
    journal(st, run_id, "logotrust", "all", licence=logotrust.LICENSE, trigger="référentiels Eidolon",
            window_start_utc=start, window_end_utc=now(), n_targets=len(rows), n_received=n_files,
            n_retained=n_files, n_rejected=0, status="ok", expiration_utc=None)
    return {"domains_matched": n_dom, "files_linked": n_files, "snapshot": snapshot.name}


# --- BIMI ---------------------------------------------------------------------------------------------------------
def stage_bimi(st: Store, waves: list[str], args, run_id: str) -> dict:
    tg = targets(st, waves, args.only_domains, args.limit)
    fresh = {r["domain"] for r in st.q("SELECT domain FROM bimi_records WHERE checked_at >= ?",
                                       (_cutoff(args.max_age_days),))}
    todo = [d for d in tg if d not in fresh]
    log(f"bimi: {len(todo)} domaines à interroger (DNS) sur {len(tg)}")
    start = now()
    with ThreadPoolExecutor(8) as ex:
        res = dict(zip(todo, ex.map(bimi.lookup, todo)))
    f = Fetcher(min_interval=1.0, timeout=20, retries=1, max_bytes=512 * 1024)
    n_rec = n_ok = n_rej = 0
    exp = rights.expiry()
    for d in todo:
        rec, err = res[d]
        w, ents = tg[d]
        st.upsert("bimi_records", {"domain": d, "record": rec and rec["record"], "logo_url": rec and rec["l"],
                                   "vmc_url": rec and rec["a"], "verified": rec and int(rec["verified"]),
                                   "checked_at": now(), "error": err, "wave": w}, ("domain",))
        if not rec or not rec["l"]:
            continue
        n_rec += 1
        sha = st.fetched_ok(rec["l"])
        if not sha:
            r = f.get(rec["l"])
            info = images.inspect(r.body, "image/svg+xml") if r.ok else None
            if not r.ok or (info["mime"] or "") != "image/svg+xml":
                st.log_fetch(rec["l"], "bimi_svg", "error", r.status, r.error or "not_svg", None, run_id)
                n_rej += 1
                continue
            sha = st.put_asset(r.body, info)
            st.log_fetch(rec["l"], "bimi_svg", "ok", r.status, None, sha, run_id)
        n_ok += 1
        prop = "vmc" if rec["verified"] else "self_asserted"
        for eid in ents:
            _link(st, cand_id(eid, "bimi", rec["l"]), eid, d, "bimi", prop, rec["l"], rec["l"], "logo",
                  "internal_analysis_only", exp, w,
                  {"license_short": "Droits réservés (logo BIMI publié par le titulaire)", "origin": f"bimi:{prop}",
                   "host_is_official": int(sitefav.same_site(rec["l"], d)), "vmc_url": rec["a"],
                   "restrictions": "trademarked"}, run_id, sha)
        st.commit()
    st.commit()
    for w in sorted({tg[d][0] for d in todo}):
        dd = [d for d in todo if tg[d][0] == w]
        journal(st, run_id, "bimi", w, licence="DNS public ; logos droits réservés", trigger="domaines officiels",
                window_start_utc=start, window_end_utc=now(), n_targets=len(dd),
                n_received=sum(1 for d in dd if res[d][0]), n_retained=None, n_rejected=None, status="ok",
                expiration_utc=exp)
    return {"domains_queried": len(todo), "records": n_rec, "svg_ok": n_ok, "svg_rejected": n_rej}


def _cutoff(days: float) -> str:
    from datetime import timedelta, timezone
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- Sites --------------------------------------------------------------------------------------------------------
def _site_worker(domain: str) -> dict:
    f = Fetcher(min_interval=2.0, timeout=15, retries=1, max_bytes=sitefav.MAX_ICON_BYTES * 2, user_agent=SITE_UA)
    try:
        r = sitefav.collect_site(f, domain)
    except Exception as e:  # un site ne doit jamais interrompre la vague
        r = {"domain": domain, "error": f"{type(e).__name__}: {e}"[:200], "candidates": [], "images": [],
             "robots_allows": None, "tdm_reserved": None, "tdm_policy": None, "x_robots": None, "final_url": None}
    r["n_requests"] = f.n_requests
    return r


def stage_sites(st: Store, waves: list[str], args, run_id: str) -> dict:
    if not args.enable_site_extraction:
        log("sites: non activé (--enable-site-extraction absent) — rien n'est visité")
        return {"skipped": "not_enabled"}
    tg = targets(st, waves, args.only_domains, args.limit)
    fresh = {r["domain"] for r in st.q("SELECT domain FROM site_policy WHERE checked_at >= ?",
                                       (_cutoff(args.max_age_days),))}
    todo = [d for d in tg if d not in fresh]
    log(f"sites: {len(todo)} domaines à visiter sur {len(tg)} (vagues {waves})")
    exp = rights.expiry()
    stats = {w: {"targets": 0, "received": 0, "retained": 0, "rejected": 0, "start": now()} for w in waves}
    counts = {"domains": len(todo), "robots_disallow": 0, "tdm_reserved": 0, "errors": 0, "images_ok": 0,
              "images_rejected": 0, "requests": 0}
    with ThreadPoolExecutor(args.site_workers) as ex:
        futs = {ex.submit(_site_worker, d): d for d in todo}
        for i, fu in enumerate(as_completed(futs), 1):
            res = fu.result()
            d = res["domain"]
            w, ents = tg[d]
            s = stats[w]
            s["targets"] += 1
            counts["requests"] += res.get("n_requests", 0)
            st.upsert("site_policy", {"domain": d, "robots_allows": res["robots_allows"],
                                      "tdm_reserved": res["tdm_reserved"], "tdm_policy": res["tdm_policy"],
                                      "checked_at": now(), "error": res["error"], "x_robots": res["x_robots"],
                                      "final_url": res["final_url"], "wave": w, "run_id": run_id}, ("domain",))
            if res["robots_allows"] == 0:
                counts["robots_disallow"] += 1
            if res["tdm_reserved"]:
                counts["tdm_reserved"] += 1
            if res["error"]:
                counts["errors"] += 1
            for im in res["images"]:
                s["received"] += 1
                if im["status"] == "not_collected_minimization":
                    for eid in ents:  # candidat « other » conservé sans fichier (URL seulement)
                        _link(st, cand_id(eid, "site", im["url"]), eid, d, "site", im["origin"], im["url"],
                              im["url"], "other", "internal_analysis_only", exp, w,
                              {"origin": im["origin"], "host_is_official": im["host_is_official"],
                               "not_collected": "minimization"}, run_id, None)
                    continue
                if not im["body"]:
                    st.log_fetch(im["url"], "site_image", "error", im.get("http_status"), im["status"], None, run_id)
                    s["rejected"] += 1
                    counts["images_rejected"] += 1
                    continue
                info = images.inspect(im["body"])
                sha = st.put_asset(im["body"], info)
                st.log_fetch(im["url"], "site_image", "ok", im.get("http_status"), None, sha, run_id)
                s["retained"] += 1
                counts["images_ok"] += 1
                for eid in ents:
                    _link(st, cand_id(eid, "site", im["url"]), eid, d, "site", im["origin"], im["url"], im["url"],
                          im["image_type"], "internal_analysis_only", exp, w,
                          {"license_short": "Droits réservés (site officiel)", "origin": im["origin"],
                           "host_is_official": im["host_is_official"], "sizes": im.get("sizes"),
                           "page_url": res["final_url"], "restrictions": "trademarked"}, run_id, sha)
            st.commit()
            if i % 25 == 0:
                log(f"  {i}/{len(todo)} sites ; images ok={counts['images_ok']} rejetées={counts['images_rejected']}")
    for w, s in stats.items():
        if s["targets"]:
            journal(st, run_id, "site", w, licence="droits réservés ; exception TDM sans réserve détectée",
                    trigger="référentiels officiels (CPPAP inscrits, A05, A06)", window_start_utc=s["start"],
                    window_end_utc=now(), n_targets=s["targets"], n_received=s["received"],
                    n_retained=s["retained"], n_rejected=s["rejected"], status="ok", expiration_utc=exp)
    return counts


# --- Minimisation F02 ---------------------------------------------------------------------------------------------
def purge_minimization(st: Store, run_id: str) -> dict:
    """Retire les FICHIERS qui ne sont pas des éléments d'identité visuelle et peuvent montrer des personnes :
    images sociales (type `other`) et « logos » de sites de type photographie (drapeau `photo_like`).
    Les candidats restent (URL, origine, statut) pour la traçabilité ; seuls les fichiers sont supprimés."""
    rows = st.q("""SELECT c.candidate_id FROM logo_candidates c LEFT JOIN validation v USING(candidate_id)
                   WHERE c.source='site' AND (c.image_type='other' OR v.flags LIKE '%"photo_like"%')""")
    ids = [r["candidate_id"] for r in rows]
    for cid in ids:
        st.con.execute("DELETE FROM logo_files WHERE candidate_id=?", (cid,))
        st.con.execute("UPDATE logo_candidates SET extra=json_set(COALESCE(extra,'{}'), '$.not_collected', "
                       "'minimization') WHERE candidate_id=?", (cid,))
    removed = _delete_orphans(st)
    st.commit()
    result = {"candidates_stripped": len(ids), "files_removed": removed}
    journal(st, run_id, "minimization", "all", status="ok", window_start_utc=now(), window_end_utc=now(),
            n_targets=len(ids), n_rejected=removed, purge_result=json.dumps(result))
    return result


def _delete_orphans(st: Store) -> int:
    orphans = st.q("SELECT sha256, path FROM assets WHERE sha256 NOT IN (SELECT sha256 FROM logo_files "
                   "WHERE sha256 IS NOT NULL)")
    removed = 0
    for o in orphans:
        p = st.images_dir / o["path"]
        if p.exists():
            p.unlink()
            removed += 1
        st.con.execute("DELETE FROM assets WHERE sha256=?", (o["sha256"],))
        st.con.execute("UPDATE fetch_log SET status='purged', sha256=NULL WHERE sha256=?", (o["sha256"],))
    return removed


# --- Purge F02 ----------------------------------------------------------------------------------------------------
def purge_expired(st: Store, run_id: str, at: str | None = None) -> dict:
    at = at or now()
    cands = [r["candidate_id"] for r in st.q("SELECT candidate_id FROM logo_candidates WHERE expires_at IS NOT NULL "
                                             "AND expires_at < ?", (at,))]
    for cid in cands:
        for t in ("validation", "logo_files", "logo_candidates"):
            st.con.execute(f"DELETE FROM {t} WHERE candidate_id=?", (cid,))
    paths = [r["path"] for r in st.q("SELECT path FROM assets WHERE sha256 NOT IN (SELECT sha256 FROM logo_files "
                                     "WHERE sha256 IS NOT NULL)")]
    removed = _delete_orphans(st)
    st.commit()
    left = sum(1 for p in paths if (st.images_dir / p).exists())
    result = {"candidates_removed": len(cands), "files_removed": removed, "files_left": left, "at": at}
    journal(st, run_id, "purge", "all", status="ok" if left == 0 else "incomplete", window_start_utc=at,
            window_end_utc=now(), n_targets=len(cands), n_received=None, n_retained=None, n_rejected=removed,
            purge_result=json.dumps(result))
    return result
