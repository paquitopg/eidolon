"""Référentiels d'entrée du référentiel de logos.

1. CPPAP (défaut) : `media_domains` (2 222 domaines `use_as_domain_reference`) joint à `media_reference`
   pour récupérer titres, identifiants CPPAP et départements. Unité = domaine de référence (`dom:<domaine>`),
   car c'est la clé commune avec B01 et les flux de domaines ; les `media_ids` CPPAP sont conservés en attributs.
2. CSV générique (A05 institutions, A06 médias étrangers, ou toute liste future) :
   colonnes obligatoires `entity_id, entity_name, entity_type, domain` ; facultatives `country`, `hostnames`
   (séparés par « | »), `notes`. Le domaine doit être un domaine enregistrable en minuscules ASCII (punycode).
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd

ENTITY_TYPES = {"media_fr", "media_foreign", "institution_fr", "institution_foreign", "political_party",
                "other"}
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$")


def _as_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, float) and pd.isna(v):
        return []
    return [x for x in list(v) if x is not None]


A05_TYPES = {"parti_politique": "political_party", "coalition_politique": "political_party"}


def media_scope_from_b02(results_parquet: Path | None) -> dict[str, dict]:
    """Portée géographique approchée d'un domaine CPPAP, d'après l'indice commune + presse (B02, seed-v0).

    regional : le libellé du domaine contient un nom de région ou de département (signal B02 faible ou moyen)
    local    : il contient un nom de commune (signal B02 faible ou moyen)
    national_ou_indetermine : aucun signal géographique (inclut des médias locaux au nom non géographique)
    Indicateur de couverture, pas une classification éditoriale.
    """
    if not results_parquet or not results_parquet.exists():
        return {}
    r = pd.read_parquet(results_parquet, columns=["registrable_domain", "signal_strength", "place_geo_types",
                                                  "place_match"])
    out = {}
    for x in r.itertuples(index=False):
        types = set(_as_list(x.place_geo_types))
        scope = "national_ou_indetermine"
        if x.signal_strength in ("weak", "medium") and types:
            scope = "regional" if types & {"region", "departement"} else "local"
        out[x.registrable_domain] = {"scope": scope, "place": x.place_match if scope != "national_ou_indetermine"
                                     else None, "b02_signal": x.signal_strength}
    return out


def load_cppap(processed_dir: Path, b02_results: Path | None = None) -> tuple[list[dict], str]:
    scopes = media_scope_from_b02(b02_results)
    hn = pd.read_parquet(processed_dir / "hard_negative_candidates.parquet",
                         columns=["registrable_domain", "review_priority"]) \
        if (processed_dir / "hard_negative_candidates.parquet").exists() else None
    prio = dict(zip(hn.registrable_domain, hn.review_priority)) if hn is not None else {}
    md = pd.read_parquet(processed_dir / "media_domains.parquet")
    md = md[md["use_as_domain_reference"]].copy()
    mr = pd.read_parquet(processed_dir / "media_reference.parquet",
                         columns=["media_id", "original_title", "departement", "publication_type"])
    by_id = mr.set_index("media_id")
    version = str(md["source_version"].iloc[0]) if len(md) else ""
    out = []
    for r in md.itertuples(index=False):
        mids = _as_list(r.media_ids)
        sub = by_id.reindex([m for m in mids if m in by_id.index])
        titles = [t for t in sub["original_title"].dropna().tolist()]
        deps = sorted({str(d) for d in sub["departement"].dropna().tolist()})
        out.append({
            "entity_id": r.domain_ref_id,
            "entity_name": titles[0] if titles else r.registrable_domain,
            "entity_type": "media_fr",
            "country": "FR",
            "domain": r.registrable_domain,
            "hostnames": _as_list(r.hostnames),
            "attrs": {"cppap_media_ids": mids, "titles": titles, "departements": deps,
                      "publication_types": sorted(set(sub["publication_type"].dropna())),
                      "any_registered_at_snapshot": bool(r.any_registered_at_snapshot),
                      "latest_expiration_date": str(r.latest_expiration_date) if pd.notna(r.latest_expiration_date) else None,
                      "years_since_latest_expiration": None if pd.isna(r.years_since_latest_expiration)
                      else float(r.years_since_latest_expiration),
                      "review_priority": prio.get(r.registrable_domain),
                      "media_scope": scopes.get(r.registrable_domain, {}).get("scope", "non_calcule"),
                      "scope_place": scopes.get(r.registrable_domain, {}).get("place"),
                      "n_records": int(r.n_records)},
        })
    return out, f"cppap:{version}|{processed_dir.name}"


def load_eidolon_reference(path: Path, kind: str, commit: str) -> tuple[list[dict], str]:
    """Référentiels du repo Eidolon : A05 `institutions.csv` (nom,domaine,type,source,date_verification)
    et A06 `medias_etrangers.csv` (nom,domaine,pays,source,date_verification). Lecture d'un instantané local."""
    out, errors = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            dom = (row.get("domaine") or "").strip().lower().removeprefix("www.")
            if not DOMAIN_RE.match(dom):
                errors.append(f"ligne {i}: domaine={dom!r}")
                continue
            if kind == "a05":
                et = A05_TYPES.get((row.get("type") or "").strip(), "institution_fr")
                country, prefix = "FR", "a05"
            else:
                et, country, prefix = "media_foreign", (row.get("pays") or "").strip().upper() or None, "a06"
            out.append({"entity_id": f"{prefix}:{dom}", "entity_name": (row.get("nom") or dom).strip(),
                        "entity_type": et, "country": country, "domain": dom, "hostnames": [f"www.{dom}"],
                        "attrs": {"a05_type": row.get("type"), "source_url": row.get("source"),
                                  "date_verification": row.get("date_verification")}})
    if errors:
        raise ValueError(f"{path}: {len(errors)} ligne(s) invalide(s) :\n  " + "\n  ".join(errors[:20]))
    return out, f"{prefix if out else kind}:{commit}|{path.name}"


def load_generic_csv(path: Path, default_type: str | None = None) -> tuple[list[dict], str]:
    """Charge un référentiel complémentaire ; lève ValueError sur une ligne invalide (jamais d'import silencieux)."""
    out, errors = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            et = (row.get("entity_type") or default_type or "").strip()
            dom = (row.get("domain") or "").strip().lower().removeprefix("www.")
            eid = (row.get("entity_id") or "").strip()
            if not eid or et not in ENTITY_TYPES or not DOMAIN_RE.match(dom):
                errors.append(f"ligne {i}: entity_id={eid!r} entity_type={et!r} domain={dom!r}")
                continue
            hosts = [h.strip().lower() for h in (row.get("hostnames") or "").split("|") if h.strip()]
            out.append({"entity_id": eid, "entity_name": (row.get("entity_name") or "").strip() or dom,
                        "entity_type": et, "country": (row.get("country") or "").strip().upper() or None,
                        "domain": dom, "hostnames": hosts or [f"www.{dom}"],
                        "attrs": {"notes": row.get("notes")} if row.get("notes") else {}})
    if errors:
        raise ValueError(f"{path}: {len(errors)} ligne(s) invalide(s) :\n  " + "\n  ".join(errors[:20]))
    return out, f"csv:{path.name}"
