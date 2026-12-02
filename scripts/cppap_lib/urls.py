"""Parsing des valeurs `url_spel` : URL → hostname → IDN → domaine enregistrable.

Principe : on ne devine jamais. Une valeur qui n'est pas une URL (ex. « Nom - Newsletter »)
est classée `not_a_url` et ne produit aucun domaine. Les corrections appliquées sont
déterministes, minimales et toujours signalées dans `url_issues`.

url_parse_status : ok · ok_with_fixes · missing · not_a_url · invalid
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit

import idna

from .psl import PublicSuffixList

# Domaines de plateformes tierces (réseaux sociaux, hébergeurs, stores) : le domaine
# n'appartient pas au média. Liste générique, a priori — jamais dérivée des positifs du benchmark.
PLATFORM_DOMAINS = frozenset({
    "youtube.com", "youtu.be", "facebook.com", "fb.com", "instagram.com", "twitter.com", "x.com",
    "linkedin.com", "tiktok.com", "threads.net", "bsky.app", "t.me", "telegram.me", "whatsapp.com",
    "substack.com", "medium.com", "wordpress.com", "blogspot.com", "blogger.com", "over-blog.com",
    "wixsite.com", "wix.com", "squarespace.com", "webflow.io", "github.io", "gitlab.io",
    "google.com", "sites.google.com", "apple.com", "apps.apple.com", "play.google.com",
    "soundcloud.com", "dailymotion.com", "vimeo.com", "twitch.tv", "spotify.com", "deezer.com",
    "podcasts.apple.com", "anchor.fm", "ausha.co", "calameo.com", "issuu.com", "canalblog.com",
    "hautetfort.com", "jimdo.com", "jimdofree.com", "e-monsite.com", "ghost.io", "beehiiv.com",
    "mailchimp.com", "sendinblue.com", "kessel.media", "ulule.com", "patreon.com", "tipeee.com",
})
FIX_ISSUES = {"whitespace_trimmed", "scheme_added", "scheme_malformed_fixed", "trailing_dot"}
_LABEL = re.compile(r"^(?!-)[a-z0-9_-]{1,63}(?<!-)$")
_DOMAIN_LIKE = re.compile(r"\b[a-z0-9-]+\.(?:[a-z]{2,24})\b", re.I)
_LANG_PATH = re.compile(r"^[a-z]{2}(?:[-_][a-z]{2})?$")


def _service_kind(s: str) -> str:
    low = s.lower()
    if "newsletter" in low or "lettre" in low:
        return "newsletter"
    if re.search(r"\bapp(?:lication)?s?\b|\bapp'", low):
        return "application"
    return "other"


def _scripts(label: str) -> set[str]:
    out = set()
    for c in label:
        if c.isalpha():
            name = unicodedata.name(c, "")
            out.add(name.split(" ")[0] if name else "UNKNOWN")
    return out


def empty_result(original: str | None) -> dict:
    return {
        "original_url": original, "url_parse_status": None, "url_issues": [],
        "service_kind": None, "scheme": None, "hostname": None, "hostname_unicode": None,
        "url_path": None, "public_suffix": None, "psl_section": None,
        "registrable_domain": None, "tld": None, "platform_hosted": False,
        "domain_identifies_media": False,
    }


def parse_url(original: str | None, psl: PublicSuffixList) -> dict:
    r = empty_result(original)
    issues: list[str] = r["url_issues"]
    if original is None or original.strip() == "":
        r["url_parse_status"] = "missing"
        return r
    s = original.strip()
    if s != original:
        issues.append("whitespace_trimmed")

    # Plusieurs URL dans une cellule : signalé, non découpé (0 cas observé dans CPPAP 2026-11-30).
    toks = [t for t in re.split(r"[\s;,|]+", s) if t]
    if len(toks) > 1 and all(re.match(r"^(?:https?://|www\.)", t, re.I) for t in toks):
        r["url_parse_status"] = "invalid"
        issues.append("multiple_urls_not_split")
        return r

    # Valeur descriptive (espaces internes) : pas une URL, aucun domaine extrait.
    if re.search(r"\s", s):
        r["url_parse_status"] = "not_a_url"
        r["service_kind"] = _service_kind(s)
        issues.append("descriptor_not_url")
        if _DOMAIN_LIKE.search(s):
            issues.append("domain_like_token_not_extracted")
        return r

    if re.match(r"^https?:/(?!/)", s, re.I):
        s = re.sub(r"^(https?):/", r"\1://", s, count=1, flags=re.I)
        issues.append("scheme_malformed_fixed")
    elif "://" not in s:
        if re.match(r"^[a-z][a-z0-9+.-]*:(?!\d)", s, re.I):
            r["url_parse_status"] = "invalid"
            issues.append("unsupported_scheme")
            return r
        s = "http://" + s
        issues.append("scheme_added")

    try:
        parts = urlsplit(s)
        _ = parts.port  # lève ValueError si port invalide
    except ValueError:
        r["url_parse_status"] = "invalid"
        issues.append("unparseable")
        return r
    r["scheme"] = parts.scheme.lower()
    if r["scheme"] not in ("http", "https"):
        r["url_parse_status"] = "invalid"
        issues.append("unsupported_scheme")
        return r
    host = parts.hostname or ""
    if host.endswith("."):
        host = host.rstrip(".")
        issues.append("trailing_dot")
    if not host:
        r["url_parse_status"] = "invalid"
        issues.append("empty_host")
        return r
    try:
        ipaddress.ip_address(host)
        r["url_parse_status"] = "invalid"
        issues.append("ip_host")
        return r
    except ValueError:
        pass

    try:
        ascii_host = idna.encode(host, uts46=True).decode("ascii")
        unicode_host = idna.decode(ascii_host)
    except (idna.IDNAError, UnicodeError):
        r["url_parse_status"] = "invalid"
        issues.append("idn_error")
        return r
    if ascii_host != host:
        issues.append("idn")
    labels = ascii_host.split(".")
    if len(labels) < 2:
        r["url_parse_status"] = "invalid"
        issues.append("single_label_host")
        return r
    if len(ascii_host) > 253 or not all(_LABEL.match(l) for l in labels):
        r["url_parse_status"] = "invalid"
        issues.append("invalid_label")
        return r
    for ul in unicode_host.split("."):
        if len(_scripts(ul) - {"DIGIT"}) > 1:
            issues.append("mixed_script")
            break

    suffix, section = psl.public_suffix(ascii_host)
    rd = psl.registrable_domain(ascii_host)
    if section is None or rd is None:
        r.update(hostname=ascii_host, hostname_unicode=unicode_host)
        r["url_parse_status"] = "invalid"
        issues.append("unknown_suffix" if section is None else "no_registrable_domain")
        return r

    path = parts.path or ""
    seg = path.strip("/")
    if seg:
        issues.append("path_lang_only" if _LANG_PATH.match(seg.lower()) else "path_significant")
    if parts.query:
        issues.append("query_present")
    if section == "private":
        issues.append("private_suffix")  # ex. eu.com, blogspot.com : signal, pas une exclusion en soi
    platform = rd in PLATFORM_DOMAINS or suffix in PLATFORM_DOMAINS or ascii_host in PLATFORM_DOMAINS
    if platform:
        issues.append("platform_hosted")

    r.update(
        hostname=ascii_host, hostname_unicode=unicode_host, url_path=path or None,
        public_suffix=suffix, psl_section=section, registrable_domain=rd,
        tld=labels[-1], platform_hosted=platform,
        domain_identifies_media=not platform and "path_significant" not in issues,
    )
    r["url_parse_status"] = "ok_with_fixes" if FIX_ISSUES & set(issues) else "ok"
    return r
