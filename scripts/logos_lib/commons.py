"""Métadonnées Wikimedia Commons : licence, auteur, mentions, catégories, URL d'origine et rendu PNG.

Politique de stockage : on ne télécharge un fichier que si sa licence est reconnue comme libre ou domaine public
(`is_free`). Commons n'héberge en principe que des fichiers libres, mais la vérification est faite fichier par
fichier. Les logos restent des marques (« trademarked ») : libre au sens du droit d'auteur ≠ libre usage de
la marque. Pour notre usage (détection d'usurpation, analyse interne), c'est compatible ; une redistribution
devrait conserver licence et attribution, et ne jamais suggérer une affiliation.
"""
from __future__ import annotations

import html
import json
import re

from .http import Fetcher, strip_tracking

API = "https://commons.wikimedia.org/w/api.php"
RASTER_WIDTH = 512
EXT_FIELDS = ("LicenseShortName", "License", "LicenseUrl", "UsageTerms", "Artist", "Credit",
              "AttributionRequired", "Copyrighted", "Restrictions")
FREE_LICENSE = re.compile(r"^(pd|cc0|cc-by(-sa)?(-\d(\.\d)?)?.*|gfdl.*|fal|attribution|public domain)$", re.I)
# CC BY-NC* (non commercial) et BY-ND* (sans modification) ne sont JAMAIS redistribuables, même si le
# motif « libre » les avale (le « .* » après cc-by). À exclure avant toute conclusion « libre ».
NON_REDISTRIBUABLE = re.compile(r"-(nc|nd)(-|\d|\b)", re.I)
# « PD textlogo » est une catégorie de LICENCE (logo trop simple pour être protégé), appliquée aussi aux logos
# graphiques simples : elle ne suffit pas à conclure « wordmark ». On ne retient que des indices explicites.
WORDMARK_CATS = re.compile(r"(\bwordmarks?\b|\blogotypes?\b|\bSVG text logos\b)", re.I)
TAG_RE = re.compile(r"<[^>]+>")


def clean_html(v: str | None) -> str | None:
    if v is None:
        return None
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub("", v))).strip() or None


def is_free(license_code: str | None, license_short: str | None) -> bool:
    code = (license_code or "").strip()
    short = (license_short or "").strip()
    if NON_REDISTRIBUABLE.search(code) or NON_REDISTRIBUABLE.search(short):
        return False  # -nc / -nd : exclu avant tout, pour ne pas finir dans le paquet public
    if code and FREE_LICENSE.match(code):
        return True
    return bool(short) and bool(re.match(r"^(public domain|cc0|cc by(-sa)?\b|pd\b)", short, re.I))


def classify(prop: str | None, categories: list[str], title: str) -> str:
    """Type d'image : icon (P8972), wordmark (logo purement typographique selon Commons), sinon logo."""
    if prop == "P8972":
        return "icon"
    hay = " | ".join(c for c in categories if not re.search(r"\bPD[ -]textlogo\b", c, re.I)) + " | " + title
    return "wordmark" if WORDMARK_CATS.search(hay) else "logo"


def parse_page(page: dict) -> dict:
    title = page.get("title")
    if "missing" in page or not page.get("imageinfo"):
        return {"commons_file": title, "missing": 1}
    ii = page["imageinfo"][0]
    em = {k: (ii.get("extmetadata", {}).get(k) or {}).get("value") for k in EXT_FIELDS}
    cats = [c["title"].removeprefix("Category:") for c in page.get("categories", [])]
    raster = ii.get("thumburl") if ii.get("mime") == "image/svg+xml" or (ii.get("width") or 0) > 2000 else None
    return {
        "commons_file": title, "missing": 0,
        "description_url": ii.get("descriptionurl"),
        "original_url": strip_tracking(ii["url"]),
        "raster_url": strip_tracking(raster) if raster else None,
        "mime": ii.get("mime"), "width": ii.get("width"), "height": ii.get("height"), "bytes": ii.get("size"),
        "sha1": ii.get("sha1"), "file_timestamp": ii.get("timestamp"),
        "license_short": clean_html(em["LicenseShortName"]), "license_code": clean_html(em["License"]),
        "license_url": clean_html(em["LicenseUrl"]), "usage_terms": clean_html(em["UsageTerms"]),
        "attribution_required": clean_html(em["AttributionRequired"]),
        "artist": clean_html(em["Artist"]), "credit": clean_html(em["Credit"]),
        "restrictions": clean_html(em["Restrictions"]), "categories": cats,
        "is_free": int(is_free(em["License"], em["LicenseShortName"])),
    }


def fetch_file_info(fetcher: Fetcher, titles: list[str], batch_size: int = 50) -> list[dict]:
    out = []
    titles = sorted(set(titles))
    for i in range(0, len(titles), batch_size):
        chunk = titles[i:i + batch_size]
        params = {"action": "query", "format": "json", "formatversion": "2", "redirects": "1",
                  "prop": "imageinfo|categories", "cllimit": "max",
                  "iiprop": "url|size|mime|sha1|extmetadata|timestamp", "iiurlwidth": str(RASTER_WIDTH),
                  "iiextmetadatafilter": "|".join(EXT_FIELDS), "titles": "|".join(chunk)}
        pages: dict[str, dict] = {}
        alias: dict[str, str] = {}
        cont: dict = {}
        for _ in range(20):  # pagination des catégories (limite globale par requête)
            r = fetcher.post_form(API, {**params, **cont})
            if not r.ok:
                raise RuntimeError(f"Commons API {r.status} {r.error}")
            data = json.loads(r.body)
            q = data.get("query", {})
            # redirections / normalisations : on garde le titre demandé comme clé
            for kind in ("normalized", "redirects"):
                for n in q.get(kind, []):
                    alias[n["to"]] = alias.get(n["from"], n["from"])
            for page in q.get("pages", []):
                prev = pages.get(page["title"])
                if prev is None:
                    pages[page["title"]] = page
                else:
                    prev.setdefault("categories", []).extend(page.get("categories", []))
                    if not prev.get("imageinfo") and page.get("imageinfo"):
                        prev["imageinfo"] = page["imageinfo"]
            if "continue" not in data:
                break
            cont = data["continue"]
        for title, page in pages.items():
            row = parse_page(page)
            row["commons_file"] = alias.get(title, title)
            out.append(row)
    return out
