"""Base SQLite du référentiel de logos + stockage des fichiers adressé par contenu.

Fichiers : <images_dir>/<sha256[:2]>/<sha256>.<ext> (un même fichier partagé par plusieurs entités n'est stocké
qu'une fois). La base est la source de vérité ; les exports CSV/Parquet sont des vues (`logo_index`).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, pipeline_version TEXT, started_at TEXT, finished_at TEXT,
  stages TEXT, params TEXT, counts TEXT
);
-- Entités de référence (médias CPPAP, médias étrangers A06, institutions A05, ...)
CREATE TABLE IF NOT EXISTS entities (
  entity_id TEXT PRIMARY KEY, entity_name TEXT, entity_type TEXT NOT NULL, country TEXT,
  seed_source TEXT NOT NULL, seed_version TEXT, attrs TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS entity_domains (
  entity_id TEXT NOT NULL REFERENCES entities(entity_id), domain TEXT NOT NULL,
  hostnames TEXT, seed_source TEXT, PRIMARY KEY (entity_id, domain)
);
-- Rapprochement Wikidata (URL officielle P856 exacte)
CREATE TABLE IF NOT EXISTS wikidata_queries (
  domain TEXT PRIMARY KEY, queried_at TEXT, n_items INTEGER, run_id TEXT
);
CREATE TABLE IF NOT EXISTS wikidata_matches (
  domain TEXT NOT NULL, qid TEXT NOT NULL, matched_url TEXT, label_fr TEXT, label_en TEXT,
  instance_of TEXT, country TEXT, n_official_sites INTEGER, retrieved_at TEXT,
  PRIMARY KEY (domain, qid)
);
-- Un candidat = (entité, image proposée par une source). Plusieurs rendus possibles par candidat.
CREATE TABLE IF NOT EXISTS logo_candidates (
  candidate_id TEXT PRIMARY KEY, entity_id TEXT NOT NULL, domain TEXT NOT NULL, qid TEXT,
  source TEXT NOT NULL, source_property TEXT, source_ref TEXT NOT NULL, source_url TEXT,
  image_type TEXT NOT NULL, statement_rank TEXT, start_time TEXT, end_time TEXT, is_current INTEGER,
  discovered_at TEXT, run_id TEXT
);
CREATE TABLE IF NOT EXISTS commons_files (
  commons_file TEXT PRIMARY KEY, description_url TEXT, original_url TEXT, raster_url TEXT,
  mime TEXT, width INTEGER, height INTEGER, bytes INTEGER, sha1 TEXT, file_timestamp TEXT,
  license_short TEXT, license_code TEXT, license_url TEXT, usage_terms TEXT, attribution_required TEXT,
  artist TEXT, credit TEXT, restrictions TEXT, categories TEXT, is_free INTEGER, missing INTEGER,
  fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS assets (
  sha256 TEXT PRIMARY KEY, path TEXT NOT NULL, mime TEXT, format TEXT, width INTEGER, height INTEGER,
  bytes INTEGER, sha1 TEXT, phash TEXT, dhash TEXT, pixel_std REAL, has_alpha INTEGER, decode_error TEXT,
  first_seen TEXT
);
CREATE TABLE IF NOT EXISTS logo_files (
  candidate_id TEXT NOT NULL REFERENCES logo_candidates(candidate_id), rendition TEXT NOT NULL,
  url TEXT NOT NULL, sha256 TEXT REFERENCES assets(sha256), retrieved_at TEXT,
  PRIMARY KEY (candidate_id, rendition)
);
-- Journal de toutes les requêtes de téléchargement (succès et échecs) : base de l'incrémental et du rapport
CREATE TABLE IF NOT EXISTS fetch_log (
  url TEXT PRIMARY KEY, kind TEXT, status TEXT, http_status INTEGER, error TEXT, sha256 TEXT,
  fetched_at TEXT, run_id TEXT, attempts INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS validation (
  candidate_id TEXT PRIMARY KEY, status TEXT NOT NULL, flags TEXT, notes TEXT, reviewed_by TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS site_policy (
  domain TEXT PRIMARY KEY, robots_allows INTEGER, tdm_reserved INTEGER, tdm_policy TEXT, checked_at TEXT,
  error TEXT
);
CREATE TABLE IF NOT EXISTS bimi_records (
  domain TEXT PRIMARY KEY, record TEXT, logo_url TEXT, vmc_url TEXT, verified INTEGER, checked_at TEXT,
  error TEXT, wave TEXT
);
-- Journal de collecte (F02 §5) : un enregistrement par (run, source, vague)
CREATE TABLE IF NOT EXISTS collection_journal (
  run_id TEXT NOT NULL, source TEXT NOT NULL, wave TEXT NOT NULL, licence TEXT, trigger TEXT,
  window_start_utc TEXT, window_end_utc TEXT, n_targets INTEGER, n_received INTEGER, n_retained INTEGER,
  n_rejected INTEGER, filter_version TEXT, status TEXT, expiration_utc TEXT, purge_result TEXT,
  PRIMARY KEY (run_id, source, wave)
);
CREATE INDEX IF NOT EXISTS ix_cand_entity ON logo_candidates(entity_id);
CREATE INDEX IF NOT EXISTS ix_cand_ref ON logo_candidates(source_ref);
CREATE INDEX IF NOT EXISTS ix_files_sha ON logo_files(sha256);
"""

# Vue d'export : une ligne par fichier image effectivement stocké et rattaché à une entité.
LOGO_INDEX_SQL = """
SELECT c.entity_id, e.entity_name, e.entity_type, e.country, c.domain AS official_domain, c.qid,
       c.source, c.source_property, c.source_ref, c.image_type, f.rendition,
       f.url AS image_url, cf.description_url AS provenance_url,
       a.format, a.mime, COALESCE(a.width, cf.width) AS width, COALESCE(a.height, cf.height) AS height,
       a.bytes, f.retrieved_at,
       COALESCE(cf.license_short, json_extract(c.extra, '$.license_short')) AS license_short,
       cf.license_code, COALESCE(cf.license_url, json_extract(c.extra, '$.license_url')) AS license_url,
       cf.attribution_required, COALESCE(cf.artist, json_extract(c.extra, '$.artist')) AS artist, cf.credit,
       COALESCE(cf.restrictions, json_extract(c.extra, '$.restrictions')) AS legal_restrictions,
       c.rights_class, c.expires_at, c.wave, json_extract(c.extra, '$.origin') AS extraction_origin,
       json_extract(c.extra, '$.host_is_official') AS host_is_official,
       a.sha256, a.phash, a.dhash, a.pixel_std, a.decode_error,
       a.path AS local_path, c.statement_rank, c.start_time, c.end_time, c.is_current,
       v.status AS validation_status, v.flags AS validation_flags, c.candidate_id
FROM logo_files f
JOIN logo_candidates c USING (candidate_id)
JOIN entities e ON e.entity_id = c.entity_id
JOIN assets a ON a.sha256 = f.sha256
LEFT JOIN commons_files cf ON cf.commons_file = c.source_ref AND c.source LIKE 'wikidata%'
LEFT JOIN validation v ON v.candidate_id = c.candidate_id
ORDER BY c.entity_id, c.source, c.candidate_id, f.rendition
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    def __init__(self, db_path: str | Path, images_dir: str | Path):
        self.db_path = Path(db_path)
        self.images_dir = Path(images_dir)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.db_path, timeout=300)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        try:  # WAL : lectures et écritures concurrentes entre processus (ex. reprise Commons + sites)
            self.con.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError:
            pass
        self.con.executescript(SCHEMA)
        self._migrate()

    # colonnes ajoutées en 0.2.0 (bases 0.1.0 migrées en place, sans perte)
    MIGRATIONS = {
        "logo_candidates": {"rights_class": "TEXT", "expires_at": "TEXT", "wave": "TEXT", "extra": "TEXT"},
        "site_policy": {"x_robots": "TEXT", "final_url": "TEXT", "wave": "TEXT", "run_id": "TEXT"},
        "assets": {"hash_version": "INTEGER"},
    }

    def _migrate(self) -> None:
        for table, cols in self.MIGRATIONS.items():
            have = {r[1] for r in self.con.execute(f"PRAGMA table_info({table})")}
            for c, t in cols.items():
                if c not in have:
                    self.con.execute(f"ALTER TABLE {table} ADD COLUMN {c} {t}")
        self.con.commit()

    def close(self) -> None:
        self.con.commit()
        self.con.close()

    # --- génériques -------------------------------------------------------------------------------------
    def upsert(self, table: str, row: dict, keys: tuple[str, ...]) -> None:
        cols = list(row)
        upd = [c for c in cols if c not in keys]
        sql = (f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) "
               f"ON CONFLICT ({','.join(keys)}) DO " +
               (f"UPDATE SET {','.join(f'{c}=excluded.{c}' for c in upd)}" if upd else "NOTHING"))
        self.con.execute(sql, [json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                               for v in row.values()])

    def q(self, sql: str, params=()) -> list[sqlite3.Row]:
        return self.con.execute(sql, params).fetchall()

    def commit(self) -> None:
        self.con.commit()

    # --- fichiers ----------------------------------------------------------------------------------------
    def put_asset(self, body: bytes, info: dict) -> str:
        """Écrit le fichier (s'il est nouveau) et enregistre ses métadonnées ; renvoie le SHA-256."""
        sha = info["sha256"]
        ext = info.get("format") or "bin"
        rel = Path(sha[:2]) / f"{sha}.{ext}"
        path = self.images_dir / rel
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".part")
            tmp.write_bytes(body)
            tmp.replace(path)
        row = {k: info.get(k) for k in ("sha256", "mime", "format", "width", "height", "bytes", "sha1",
                                         "phash", "dhash", "pixel_std", "has_alpha", "decode_error",
                                         "hash_version")}
        row["path"] = rel.as_posix()
        existing = self.q("SELECT first_seen FROM assets WHERE sha256=?", (sha,))
        row["first_seen"] = existing[0]["first_seen"] if existing else now()
        self.upsert("assets", row, ("sha256",))
        return sha

    def log_fetch(self, url: str, kind: str, status: str, http_status: int | None, error: str | None,
                  sha: str | None, run_id: str) -> None:
        prev = self.q("SELECT attempts FROM fetch_log WHERE url=?", (url,))
        self.upsert("fetch_log", {"url": url, "kind": kind, "status": status, "http_status": http_status,
                                  "error": error, "sha256": sha, "fetched_at": now(), "run_id": run_id,
                                  "attempts": (prev[0]["attempts"] + 1) if prev else 1}, ("url",))

    def fetched_ok(self, url: str) -> str | None:
        r = self.q("SELECT sha256 FROM fetch_log WHERE url=? AND status='ok'", (url,))
        if r and r[0]["sha256"] and (self.images_dir / self._asset_path(r[0]["sha256"])).exists():
            return r[0]["sha256"]
        return None

    def _asset_path(self, sha: str) -> str:
        r = self.q("SELECT path FROM assets WHERE sha256=?", (sha,))
        return r[0]["path"] if r else f"__missing__/{sha}"
