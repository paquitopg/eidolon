"""Contrôle qualité, statut de validation, couverture, planches contact et rapport Markdown.

Statuts de validation (table `validation`, un par candidat) :
  auto_accepted   aucun signal d'alerte bloquant ou de revue
  needs_review    au moins un drapeau FLAGS_REVIEW → revue humaine (review_queue.csv + planches)
  rejected        drapeau FLAGS_REJECT : fichier inutilisable
  validated / rejected_manual   décision humaine importée (`--apply-review`) : jamais écrasée
  not_downloaded  candidat connu mais sans fichier (licence non libre, échec, source non collectée)

Ce contrôle est automatique : il trie, il ne certifie pas. La correspondance identité ↔ domaine ↔ logo n'est
« validée » qu'après revue humaine.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from .rights import REDISTRIBUTABLE
from .store import LOGO_INDEX_SQL, Store, now

FLAGS_REJECT = {"decode_error", "sha1_mismatch", "license_not_free", "svg_not_svg", "generic_image"}
FLAGS_REVIEW = {"domain_multi_qid", "qid_multi_domain", "shared_asset_other_domain", "tiny_raster", "low_resolution",
                "blank_raster", "item_is_human", "svg_no_dimensions", "commons_file_missing", "shared_group_unreviewed",
                "identity_label_mismatch", "svg_active_content", "rights_unknown", "bimi_self_asserted",
                "photo_like"}
FLAGS_INFO = {"historical_logo", "has_raster_only", "host_not_official", "duplicate_same_entity",
              "social_image_not_identity", "shared_family_logo"}
IDF = {"75", "77", "78", "91", "92", "93", "94", "95"}
HUMAN = "Q5"
USABLE = ("auto_accepted", "needs_review", "validated")
ACCEPTED = ("auto_accepted", "validated")
GENERIC_MIN_DOMAINS = 3   # même pHash (≤ 4 bits d'écart) sur ≥ 3 domaines → image générique (CMS, hébergeur...)
GENERIC_MAX_HAMMING = 4
STOP = {"le", "la", "les", "l", "de", "du", "des", "d", "et", "en", "the", "fr", "com", "info", "www", "media",
        "magazine", "journal", "groupe", "presse", "news", "net", "org"}


def _fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def identity_consistent(entity_name: str | None, domain: str, label: str | None) -> bool | None:
    """Le libellé Wikidata partage-t-il un élément distinctif avec le nom de l'entité ou le domaine ?"""
    if not label:
        return None
    lab = _fold(label)
    lab_c = lab.replace(" ", "")
    dom_label = _fold(domain.split(".")[0]).replace(" ", "")
    if dom_label and (dom_label in lab_c or (lab_c and lab_c in dom_label)):
        return True
    toks = {t for t in (_fold(entity_name).split() + _fold(domain.rsplit(".", 1)[0]).split())
            if len(t) >= 3 and t not in STOP}
    return bool(toks & {t for t in lab.split() if len(t) >= 3 and t not in STOP})


PHOTO_MIN_COLORS = 2500  # couleurs distinctes sur une vignette 128 px : photos 3 000–8 300, logos ~500 (médiane)
_COLORS: dict[str, int] = {}


def _n_colors(st: Store, sha: str, path: str) -> int:
    if sha not in _COLORS:
        from PIL import Image
        try:
            with Image.open(st.images_dir / path) as im:
                im = im.convert("RGBA")
                im.thumbnail((128, 128))
                _COLORS[sha] = len(im.getcolors(1 << 20) or [])
        except Exception:
            _COLORS[sha] = -1
    return _COLORS[sha]


# décisions de revue versionnées avec le code (petits CSV de domaines et d'empreintes, aucune image)
REVIEW_DIR = Path(__file__).resolve().parent / "review"
GROUPS_REVIEW = REVIEW_DIR / "shared_groups_review.csv"   # group_id, kind (family|generic), reason, decided_by, ...
DENYLIST = REVIEW_DIR / "generic_denylist.csv"            # phash, sha256_example, reason, decided_by, decided_at


def refresh_hashes(st: Store) -> int:
    """Recalcule pHash/dHash/pixel_std des fichiers dont l'empreinte date d'une version antérieure."""
    from .images import HASH_VERSION, inspect
    rows = st.q("SELECT sha256, path, mime FROM assets WHERE hash_version IS NULL OR hash_version < ?",
                (HASH_VERSION,))
    n = 0
    for r in rows:
        p = st.images_dir / r["path"]
        if r["mime"] != "image/svg+xml" and p.exists():
            info = inspect(p.read_bytes(), r["mime"])
            st.con.execute("UPDATE assets SET phash=?, dhash=?, pixel_std=?, hash_version=? WHERE sha256=?",
                           (info["phash"], info["dhash"], info["pixel_std"], HASH_VERSION, r["sha256"]))
        else:
            st.con.execute("UPDATE assets SET hash_version=? WHERE sha256=?", (HASH_VERSION, r["sha256"]))
        n += 1
    st.commit()
    return n


def _ham(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def _read_csv(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, dtype=str).fillna("") if p.exists() else pd.DataFrame()


def shared_groups(st: Store) -> pd.DataFrame:
    """Groupes d'images quasi identiques (pHash ≤ 4 bits) rattachées à ≥ 2 domaines différents.

    Un logo partagé n'identifie pas UNE entité mais un ensemble de domaines légitimes (groupe de presse, Marque de
    l'État...). Chaque groupe reçoit une nature : `family` (même organisation : correspondance valable pour tout le
    groupe), `generic` (image par défaut d'un CMS ou d'un hébergeur : exclue) ou `unreviewed` (revue humaine).
    La nature vient de logos_lib/review/shared_groups_review.csv (décisions tracées) ; à défaut, unreviewed.
    Les images vides (pixel_std < 2) sont ignorées ici (elles sont déjà signalées `blank_raster`)."""
    rows = st.q("""SELECT DISTINCT a.sha256, a.phash, c.domain, c.entity_id FROM assets a
                   JOIN logo_files f USING(sha256) JOIN logo_candidates c USING(candidate_id)
                   WHERE a.phash IS NOT NULL AND COALESCE(a.pixel_std, 99) >= 2""")
    if not rows:
        return pd.DataFrame(columns=["group_id", "sha256", "phash", "n_domains", "n_entities", "domains",
                                     "entity_ids", "kind", "reason", "decided_by"])
    df = pd.DataFrame([dict(r) for r in rows])
    hashes = sorted(df.phash.unique())
    parent = {h: h for h in hashes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    ints = [int(h, 16) for h in hashes]
    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            if bin(ints[i] ^ ints[j]).count("1") <= GENERIC_MAX_HAMMING:
                parent[find(hashes[i])] = find(hashes[j])
    df["root"] = df.phash.map(find)
    gid = df.groupby("root").phash.min().map(lambda h: f"g_{h}")
    df["group_id"] = df.root.map(gid)
    agg = df.groupby("group_id").agg(n_domains=("domain", "nunique"), n_entities=("entity_id", "nunique"),
                                     domains=("domain", lambda x: sorted(set(x))),
                                     entity_ids=("entity_id", lambda x: sorted(set(x))))
    agg = agg[agg.n_domains >= 2]
    rev = _read_csv(GROUPS_REVIEW)
    decided = rev.set_index("group_id").to_dict("index") if len(rev) else {}
    out = df[df.group_id.isin(agg.index)][["group_id", "sha256", "phash"]].drop_duplicates("sha256")
    out = out.merge(agg, left_on="group_id", right_index=True)
    out["kind"] = out.group_id.map(lambda g: decided.get(g, {}).get("kind") or "unreviewed")
    out["reason"] = out.group_id.map(lambda g: decided.get(g, {}).get("reason", ""))
    out["decided_by"] = out.group_id.map(lambda g: decided.get(g, {}).get("decided_by", ""))
    return out


def denylisted_shas(st: Store) -> dict[str, str]:
    """Images génériques isolées (ex. icône Joomla par défaut) : pHash ≤ 4 bits d'une entrée de la liste."""
    dl = _read_csv(DENYLIST)
    if dl.empty:
        return {}
    out = {}
    for r in st.q("SELECT sha256, phash FROM assets WHERE phash IS NOT NULL"):
        for d in dl.itertuples(index=False):
            if d.phash and _ham(r["phash"], d.phash) <= GENERIC_MAX_HAMMING:
                out[r["sha256"]] = d.reason
                break
    return out


def run_qc(st: Store) -> Counter:
    refresh_hashes(st)
    dom_qids = defaultdict(set)
    qid_doms = defaultdict(set)
    inst, labels = {}, {}
    for r in st.q("SELECT domain, qid, instance_of, label_fr, label_en FROM wikidata_matches"):
        dom_qids[r["domain"]].add(r["qid"])
        qid_doms[r["qid"]].add(r["domain"])
        inst[r["qid"]] = json.loads(r["instance_of"] or "[]")
        labels[r["qid"]] = r["label_fr"] or r["label_en"]
    logo_qids = defaultdict(set)
    for r in st.q("SELECT DISTINCT domain, qid FROM logo_candidates WHERE qid IS NOT NULL"):
        logo_qids[r["domain"]].add(r["qid"])
    sha_domains = defaultdict(set)
    sha_entity_sources = defaultdict(set)
    for r in st.q("SELECT f.sha256, c.domain, c.entity_id, c.source FROM logo_files f JOIN logo_candidates c "
                  "USING(candidate_id)"):
        sha_domains[r["sha256"]].add(r["domain"])
        sha_entity_sources[(r["sha256"], r["entity_id"])].add(r["source"])
    groups = shared_groups(st)
    st.con.execute("DROP TABLE IF EXISTS shared_logo_groups")
    if len(groups):
        g2 = groups.copy()
        g2["domains"] = g2.domains.map(json.dumps)
        g2["entity_ids"] = g2.entity_ids.map(json.dumps)
        g2.to_sql("shared_logo_groups", st.con, index=False)
    group_kind = dict(zip(groups.sha256, groups.kind)) if len(groups) else {}
    deny = denylisted_shas(st)
    names = {r["entity_id"]: r["entity_name"] for r in st.q("SELECT entity_id, entity_name FROM entities")}
    manual = {r["candidate_id"] for r in st.q("SELECT candidate_id FROM validation WHERE reviewed_by IS NOT NULL")}
    counts = Counter()
    cands = st.q("""SELECT c.*, cf.is_free, cf.sha1 AS cf_sha1, cf.missing AS cf_missing,
                           cf.width AS cf_w, cf.height AS cf_h FROM logo_candidates c
                    LEFT JOIN commons_files cf ON cf.commons_file = c.source_ref""")
    for c in cands:
        if c["candidate_id"] in manual:
            counts["manual_kept"] += 1
            continue
        flags = set()
        extra = json.loads(c["extra"] or "{}") if "extra" in c.keys() else {}
        files = st.q("""SELECT f.rendition, a.* FROM logo_files f JOIN assets a USING(sha256)
                        WHERE f.candidate_id=?""", (c["candidate_id"],))
        if c["source"].startswith("wikidata") and c["source_property"] != "P10286":
            if c["cf_missing"]:
                flags.add("commons_file_missing")
            elif c["is_free"] == 0:
                flags.add("license_not_free")
            if identity_consistent(names.get(c["entity_id"]), c["domain"], labels.get(c["qid"])) is False:
                flags.add("identity_label_mismatch")
        if not c["rights_class"] or c["rights_class"] == "unknown":
            flags.add("rights_unknown")
        if c["qid"] and len(logo_qids[c["domain"]]) > 1:
            flags.add("domain_multi_qid")
        if c["qid"] and len(qid_doms[c["qid"]]) > 2:
            flags.add("qid_multi_domain")
        if c["qid"] and HUMAN in inst.get(c["qid"], []):
            flags.add("item_is_human")
        if c["end_time"]:
            flags.add("historical_logo")
        if extra.get("host_is_official") == 0:
            flags.add("host_not_official")
        if c["source"] == "bimi" and c["source_property"] == "self_asserted":
            flags.add("bimi_self_asserted")
        if c["image_type"] == "other":
            flags.add("social_image_not_identity")
        renditions = {f["rendition"] for f in files}
        for f in files:
            is_svg = f["mime"] == "image/svg+xml"
            if f["decode_error"]:
                flags.add("decode_error")
            if c["source"] in ("bimi", "logotrust") and not is_svg:
                flags.add("svg_not_svg")
            if f["rendition"] == "original" and c["cf_sha1"] and f["sha1"] and f["sha1"] != c["cf_sha1"]:
                flags.add("sha1_mismatch")
            if is_svg and not ((f["width"] and f["height"]) or (c["cf_w"] and c["cf_h"])):
                flags.add("svg_no_dimensions")
            if is_svg:
                p = st.images_dir / f["path"]
                if p.exists() and re.search(rb"<script|\bon[a-z]+\s*=|javascript:|<foreignObject",
                                            p.read_bytes()[:500_000], re.I):
                    flags.add("svg_active_content")
            if not is_svg and f["width"]:
                m = max(f["width"], f["height"])
                if m < 16:
                    flags.add("tiny_raster")
                elif m < 64 and c["image_type"] in ("logo", "wordmark"):
                    flags.add("low_resolution")
            if not is_svg and c["image_type"] in ("logo", "wordmark") and _n_colors(st, f["sha256"], f["path"]) \
                    > PHOTO_MIN_COLORS:
                flags.add("photo_like")
            if f["pixel_std"] is not None and f["pixel_std"] < 2:
                flags.add("blank_raster")
            kind = group_kind.get(f["sha256"])
            if f["sha256"] in deny or kind == "generic":
                flags.add("generic_image")
            elif kind == "family":
                flags.add("shared_family_logo")
            elif kind == "unreviewed":
                flags.add("shared_group_unreviewed")
            elif len(sha_domains[f["sha256"]] - {c["domain"]}) > 0:
                flags.add("shared_asset_other_domain")
            if len(sha_entity_sources[(f["sha256"], c["entity_id"])]) > 1:
                flags.add("duplicate_same_entity")
        if renditions and "original" not in renditions:
            flags.add("has_raster_only")
        if not files:
            status = "not_downloaded"
        elif flags & FLAGS_REJECT:
            status = "rejected"
        elif flags & FLAGS_REVIEW:
            status = "needs_review"
        else:
            status = "auto_accepted"
        counts[status] += 1
        for fl in flags:
            counts[f"flag:{fl}"] += 1
        st.upsert("validation", {"candidate_id": c["candidate_id"], "status": status, "flags": sorted(flags),
                                 "notes": None, "reviewed_by": None, "updated_at": now()}, ("candidate_id",))
    st.commit()
    return counts


def apply_review(st: Store, csv_path: Path) -> int:
    """CSV : candidate_id, decision (validated|rejected), reviewer, notes."""
    df = pd.read_csv(csv_path, dtype=str).fillna("")
    n = 0
    for r in df.itertuples(index=False):
        dec = r.decision.strip().lower()
        if dec not in ("validated", "rejected"):
            continue
        st.upsert("validation", {"candidate_id": r.candidate_id,
                                 "status": "validated" if dec == "validated" else "rejected_manual",
                                 "flags": None, "notes": getattr(r, "notes", "") or None,
                                 "reviewed_by": r.reviewer or "unknown", "updated_at": now()}, ("candidate_id",))
        n += 1
    st.commit()
    return n


# --- planches contact ---------------------------------------------------------------------------------------------
def contact_sheet(st: Store, rows: pd.DataFrame, out: Path, title: str = "", thumb: int = 96,
                  cols: int = 10) -> Path | None:
    """Vignettes raster sur damier (transparence visible) ; les SVG sont figurés par un cadre « SVG » (jamais
    rendus localement : B05 utilisera le rendu PNG Commons ou un rendu en bac à sable)."""
    from PIL import Image, ImageDraw
    if rows.empty:
        return None
    n = len(rows)
    cell_w, cell_h = thumb + 8, thumb + 40
    head = 24
    sheet = Image.new("RGB", (cols * cell_w, head + ((n + cols - 1) // cols) * cell_h), "white")
    d = ImageDraw.Draw(sheet)
    d.text((4, 6), title[:160], fill="black")
    checker = Image.new("RGBA", (thumb, thumb), (150, 150, 150, 255))  # gris : logos blancs et noirs visibles
    cd = ImageDraw.Draw(checker)
    for y in range(0, thumb, 8):
        for x in range(0, thumb, 8):
            if (x + y) // 8 % 2:
                cd.rectangle([x, y, x + 7, y + 7], fill=(185, 185, 185, 255))
    for i, r in enumerate(rows.itertuples(index=False)):
        x, y = (i % cols) * cell_w, head + (i // cols) * cell_h
        if r.mime == "image/svg+xml":
            d.rectangle([x + 4, y + 2, x + 4 + thumb, y + 2 + thumb], outline="steelblue")
            d.text((x + 30, y + 40), "SVG", fill="steelblue")
        else:
            try:
                with Image.open(st.images_dir / r.local_path) as im:
                    im = im.convert("RGBA")
                    im.thumbnail((thumb, thumb))
                    bg = checker.copy()
                    bg.alpha_composite(im, ((thumb - im.width) // 2, (thumb - im.height) // 2))
                    sheet.paste(bg.convert("RGB"), (x + 4, y + 2))
            except Exception:
                d.rectangle([x + 4, y + 2, x + 4 + thumb, y + 2 + thumb], outline="red")
                d.text((x + 10, y + 40), "ERREUR", fill="red")
        d.text((x + 4, y + thumb + 4), str(r.official_domain)[:17], fill="black")
        d.text((x + 4, y + thumb + 15), f"{r.image_type}·{r.source[:9]}", fill="dimgray")
        w = f"{int(r.width)}x{int(r.height)}" if pd.notna(r.width) and pd.notna(r.height) else "?"
        d.text((x + 4, y + thumb + 26), f"{w}·{str(r.validation_status)[:6]}", fill="gray")
    sheet.save(out, optimize=True)
    return out


def contact_sheets(st: Store, idx: pd.DataFrame, out_dir: Path, per_sheet: int = 150) -> list[str]:
    """Une série de planches par (statut, source), un fichier par candidat (rendu raster préféré)."""
    out_dir = out_dir / "contact_sheets"
    out_dir.mkdir(exist_ok=True)
    for p in out_dir.glob("*.png"):
        p.unlink()
    pref = idx.assign(_r=idx["rendition"].map({"png_raster": 0, "original": 1}))
    one = pref.sort_values(["candidate_id", "_r"]).drop_duplicates("candidate_id")
    files = []
    for (status, source), g in one.groupby(["validation_status", "source"]):
        if status not in USABLE:
            continue
        g = g.sort_values(["official_domain", "image_type"])
        for k in range(0, len(g), per_sheet):
            part = g.iloc[k:k + per_sheet]
            name = f"{status}__{source}__{k // per_sheet + 1:02d}.png"
            p = contact_sheet(st, part, out_dir / name, f"{status} · {source} · {k + 1}–{k + len(part)} / {len(g)}")
            if p:
                files.append(f"contact_sheets/{name}")
    return files


# --- couverture ---------------------------------------------------------------------------------------------------
SOURCE_ORDER = ["wikidata_p154", "wikidata_p8972", "logotrust", "bimi", "site"]
LOGO_TYPES = ("logo", "wordmark")
ICON_TYPES = ("favicon", "app_icon", "icon")


def coverage(st: Store) -> dict:
    ents = pd.read_sql_query("SELECT entity_id, entity_type, seed_source, attrs FROM entities", st.con)
    idx = pd.read_sql_query(LOGO_INDEX_SQL, st.con)
    usable = idx[idx["validation_status"].isin(USABLE)]
    accepted = idx[idx["validation_status"].isin(ACCEPTED)]
    matched = {r["domain"] for r in st.q("SELECT DISTINCT domain FROM wikidata_matches")}
    ed = pd.read_sql_query("SELECT entity_id, domain FROM entity_domains", st.con)
    ents = ents.merge(ed, on="entity_id", how="left")
    attrs = ents["attrs"].map(lambda a: json.loads(a or "{}"))
    ents["registered"] = attrs.map(lambda a: a.get("any_registered_at_snapshot"))
    ents["scope"] = attrs.map(lambda a: a.get("media_scope"))
    ents["seat"] = attrs.map(lambda a: "inconnu" if not a.get("departements") else
                             ("idf" if set(a["departements"]) <= IDF else "hors_idf"))
    ents["wd_match"] = ents["domain"].isin(matched)
    ents["has_file"] = ents["entity_id"].isin(set(usable["entity_id"]))
    ents["has_accepted"] = ents["entity_id"].isin(set(accepted["entity_id"]))
    ents["has_full_logo"] = ents["entity_id"].isin(set(usable[usable.image_type.isin(LOGO_TYPES)]["entity_id"]))
    ents["has_any_icon"] = ents["entity_id"].isin(set(usable[usable.image_type.isin(ICON_TYPES)]["entity_id"]))
    for t in ("logo", "wordmark", "icon", "favicon", "app_icon", "other"):
        ents[f"has_{t}"] = ents["entity_id"].isin(set(usable[usable["image_type"] == t]["entity_id"]))
    for s in SOURCE_ORDER:
        ents[f"src_{s}"] = ents["entity_id"].isin(set(usable[usable["source"] == s]["entity_id"]))

    def block(g):
        return {"n": int(len(g)), "domains": int(g["domain"].nunique()), "wikidata_match": int(g.wd_match.sum()),
                "with_usable_file": int(g.has_file.sum()), "with_auto_accepted": int(g.has_accepted.sum()),
                "with_full_logo": int(g.has_full_logo.sum()), "with_any_icon": int(g.has_any_icon.sum()),
                **{f"with_{t}": int(g[f"has_{t}"].sum()) for t in ("logo", "wordmark", "favicon", "app_icon")}}
    cp = ents[ents.seed_source == "cppap"]
    out = {"overall": block(ents),
           "unique_domains": {"referenced": int(ents["domain"].nunique()),
                              "with_usable_file": int(ents[ents.has_file]["domain"].nunique()),
                              "with_full_logo": int(ents[ents.has_full_logo]["domain"].nunique())},
           "by_referential": {k: block(g) for k, g in ents.groupby("seed_source")},
           "by_entity_type": {k: block(g) for k, g in ents.groupby("entity_type")},
           "cppap_by_registered": {str(k): block(g) for k, g in cp.groupby("registered", dropna=False)},
           "cppap_by_scope": {str(k): block(g) for k, g in cp.groupby("scope", dropna=False)},
           "cppap_registered_by_scope": {str(k): block(g) for k, g in cp[cp.registered == True]  # noqa: E712
                                         .groupby("scope", dropna=False)},
           "cppap_by_seat": {k: block(g) for k, g in cp.groupby("seat")}}
    # apport de chaque source : entités couvertes, couvertes par elle seule, et gain marginal dans l'ordre
    contrib, seen = {}, set()
    for s in SOURCE_ORDER:
        has = set(ents[ents[f"src_{s}"]]["entity_id"])
        others = set().union(*[set(ents[ents[f"src_{o}"]]["entity_id"]) for o in SOURCE_ORDER if o != s])
        full = set(usable[(usable.source == s) & usable.image_type.isin(LOGO_TYPES)]["entity_id"])
        contrib[s] = {"entities": len(has), "only_this_source": len(has - others),
                      "marginal_in_order": len(has - seen), "entities_full_logo": len(full),
                      "files": int(usable[usable.source == s]["sha256"].nunique())}
        seen |= has
    out["source_contribution"] = contrib
    one = usable.drop_duplicates(["candidate_id"])
    files = usable.drop_duplicates("sha256")
    out["images"] = {
        "usable_candidates": int(len(one)),
        "usable_distinct_files": int(files.sha256.nunique()),
        "full_logo_candidates": int(one.image_type.isin(LOGO_TYPES).sum()),
        "favicon_or_icon_candidates": int(one.image_type.isin(ICON_TYPES).sum()),
        "other_candidates": int((one.image_type == "other").sum()),
        "by_image_type": one["image_type"].value_counts().to_dict(),
        "by_source": one["source"].value_counts().to_dict(),
        "by_format": files["format"].fillna("?").value_counts().to_dict(),
        "by_rights_class_files": files["rights_class"].fillna("?").value_counts().to_dict(),
        "redistributable_files": int(files["rights_class"].isin(REDISTRIBUTABLE).sum()),
        "redistributable_full_logo_files": int(files[files.image_type.isin(LOGO_TYPES)]["rights_class"]
                                               .isin(REDISTRIBUTABLE).sum()),
        "historical_logo_candidates": int(one["end_time"].notna().sum()),
        "current_or_undated_candidates": int(one["end_time"].isna().sum()),
        "bytes_total": int(pd.read_sql_query("SELECT SUM(bytes) s FROM assets", st.con)["s"].iloc[0] or 0)}
    out["validation"] = dict(Counter(r["status"] for r in st.q("SELECT status FROM validation")))
    out["flags"] = dict(Counter(fl for r in st.q("SELECT flags FROM validation WHERE flags IS NOT NULL")
                                for fl in json.loads(r["flags"] or "[]")))
    out["site_policy"] = {
        "checked": len(st.q("SELECT 1 FROM site_policy")),
        "robots_disallow": len(st.q("SELECT 1 FROM site_policy WHERE robots_allows=0")),
        "tdm_reserved": dict(Counter(r["tdm_policy"] for r in st.q("SELECT tdm_policy FROM site_policy "
                                                                    "WHERE tdm_reserved=1"))),
        "errors": dict(Counter((r["error"] or "")[:40] for r in st.q("SELECT error FROM site_policy "
                                                                      "WHERE error IS NOT NULL")).most_common(8)),
        "collected": len(st.q("SELECT 1 FROM site_policy WHERE tdm_reserved=0 AND error IS NULL"))}
    out["bimi"] = {"checked": len(st.q("SELECT 1 FROM bimi_records")),
                   "records": len(st.q("SELECT 1 FROM bimi_records WHERE record IS NOT NULL")),
                   "verified_vmc": len(st.q("SELECT 1 FROM bimi_records WHERE verified=1"))}
    out["fetch_failures"] = dict(Counter(f'{r["kind"]}:{(r["error"] or "")[:30]}' for r in
                                         st.q("SELECT kind, error FROM fetch_log WHERE status NOT IN "
                                              "('ok','purged')")).most_common(12))
    out["_ents"] = ents
    out["_idx"] = idx
    return out


def _pct(a, b):
    return f"{a} / {b} ({100 * a / b:.1f} %)" if b else "—"


def render_markdown(run_id: str, version: str, cov: dict, run_counts: dict, exp: str, sheets: list[str]) -> str:
    L = [f"# Référentiel de logos — couverture ({run_id})", "",
         f"Pipeline `{version}` · exports `{exp}` · base `data/processed/logos/logo_ref.sqlite`", "",
         f"Domaines uniques : {cov['unique_domains']['referenced']} référencés, "
         f"**{cov['unique_domains']['with_usable_file']} avec ≥ 1 image utilisable**, "
         f"{cov['unique_domains']['with_full_logo']} avec un logo complet.", "",
         "## Couverture par entité", "",
         "| Périmètre | Entités | Match Wikidata | ≥ 1 image utilisable | ≥ 1 auto-acceptée | logo complet | favicon / icône |",
         "|---|---:|---:|---:|---:|---:|---:|"]

    def row(name, b):
        n = b["n"]
        L.append(f"| {name} | {n} | {_pct(b['wikidata_match'], n)} | {_pct(b['with_usable_file'], n)} | "
                 f"{_pct(b['with_auto_accepted'], n)} | {_pct(b['with_full_logo'], n)} | {_pct(b["with_any_icon"], n)} |")
    row("**Total**", cov["overall"])
    for k, b in cov["by_referential"].items():
        row(f"référentiel **{k.upper()}**", b)
    for k, b in cov["by_entity_type"].items():
        row(f"type `{k}`", b)
    for k, b in cov["cppap_by_registered"].items():
        row(f"CPPAP inscrit au snapshot = {k}", b)
    for k, b in cov["cppap_by_scope"].items():
        row(f"CPPAP portée `{k}`", b)
    for k, b in cov["cppap_registered_by_scope"].items():
        row(f"CPPAP inscrit · portée `{k}`", b)
    for k, b in cov["cppap_by_seat"].items():
        row(f"CPPAP siège `{k}`", b)
    L += ["", "« Utilisable » = auto_accepted, needs_review ou validated. « Logo complet » = logo ou wordmark ; "
          "« favicon / icône » = favicon, icône d'application ou P8972. Portée CPPAP : nom de lieu dans le domaine "
          "(indice B02) — indicateur, pas une classification éditoriale.", "",
          "## Apport de chaque source", "",
          "| Source | Entités couvertes | dont uniquement par elle | gain marginal (ordre du tableau) | entités avec logo complet | fichiers |",
          "|---|---:|---:|---:|---:|---:|"]
    for s, c in cov["source_contribution"].items():
        L.append(f"| `{s}` | {c['entities']} | {c['only_this_source']} | {c['marginal_in_order']} | "
                 f"{c['entities_full_logo']} | {c['files']} |")
    im = cov["images"]
    L += ["", "## Images", "",
          f"- candidats utilisables : {im['usable_candidates']} ; fichiers distincts : {im['usable_distinct_files']} ; "
          f"volume total stocké : {im['bytes_total'] / 1e6:.1f} Mo",
          f"- logos complets : {im['full_logo_candidates']} ; favicons / icônes : {im['favicon_or_icon_candidates']} ; "
          f"autres (images sociales) : {im['other_candidates']}",
          f"- par type : {im['by_image_type']}", f"- par source : {im['by_source']}",
          f"- formats : {im['by_format']}",
          f"- classes de droits (fichiers) : {im['by_rights_class_files']}",
          f"- **redistribution autorisée (droit d'auteur) : {im['redistributable_files']} fichiers**, dont "
          f"{im['redistributable_full_logo_files']} logos complets — sous réserve du droit des marques",
          f"- logos historiques (date de fin) : {im['historical_logo_candidates']} ; actuels ou non datés : "
          f"{im['current_or_undated_candidates']}", "",
          "## Contrôle qualité", "", f"- statuts : {cov['validation']}", f"- drapeaux : {cov['flags']}", "",
          "## Sites officiels et BIMI", "", f"- sites : {cov['site_policy']}", f"- BIMI : {cov['bimi']}", "",
          "## Échecs de téléchargement (principaux)", "", f"- {cov['fetch_failures'] or 'aucun'}", "",
          "## Compteurs du run", "", "```json", json.dumps(run_counts, ensure_ascii=False, indent=1, default=str),
          "```", "", f"Planches contact ({len(sheets)}) : `{exp}/contact_sheets/`", ""]
    return "\n".join(L)
