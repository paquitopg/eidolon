"""Logos et icônes déclarés par les sites officiels (source « site »).

Activée seulement avec `--enable-site-extraction` (GO du 2026-12-03, sous réserve du cadrage F02).
Cibles : uniquement des domaines issus d'un référentiel officiel (CPPAP inscrit au snapshot, A05, A06), jamais
un domaine issu des flux ni un domaine suspect.

Ce qui est extrait de la page d'accueil (une seule page HTML par site) :
  favicon      <link rel="icon|shortcut icon|mask-icon">, /favicon.ico
  app_icon     <link rel="apple-touch-icon">, icônes du manifeste web (<link rel="manifest">)
  logo         JSON-LD (Organization, NewsMediaOrganization, GovernmentOrganization...).logo, microdonnées
               itemprop="logo", <img> logo de l'en-tête (classe/id/alt/src contenant « logo », ou lien vers « / »),
               <svg> intégré dans un élément « logo » de l'en-tête (extrait tel quel, jamais rendu)
  other        og:image / twitter:image (image sociale : souvent sans rapport avec l'identité visuelle)
Le type `wordmark` n'est jamais déduit ici (impossible sans regarder l'image) : revue humaine.

Garde-fous : robots.txt (pour la page et pour chaque image, hôte par hôte) ; réserve de fouille TDM
(art. L122-5-3 CPI) : /.well-known/tdmrep.json, en-tête ou meta `tdm-reservation: 1`, `noai`/`noimageai`
dans X-Robots-Tag ou meta robots → arrêt, rien n'est conservé ; aucune redirection hors du domaine enregistrable ;
images servies par un autre hôte (CDN) acceptées mais marquées `host_is_official=0` → revue ;
au plus MAX_IMAGES images par site, 2 Mo par fichier, signature binaire d'image vérifiée.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.robotparser
from html.parser import HTMLParser

from .http import Fetcher
from .images import sniff_mime

MAX_ICON_BYTES = 2 * 1024 * 1024
MAX_IMAGES = 14
MAX_INLINE_SVG = 200_000
ORG_TYPES = {"Organization", "NewsMediaOrganization", "Corporation", "GovernmentOrganization", "PoliticalParty",
             "NGO", "EducationalOrganization", "WebSite", "Brand", "LocalBusiness"}
LOGO_HINT = re.compile(r"logo|brand|marque|site-?title|navbar-brand", re.I)
NOAI = re.compile(r"\bno(image)?ai\b", re.I)


def same_site(url: str, domain: str) -> bool:
    p = urllib.parse.urlsplit(url)
    h = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and (h == domain or h.endswith("." + domain))


def _largest_src(srcset: str | None) -> str | None:
    best, best_w = None, -1.0
    for part in (srcset or "").split(","):
        bits = part.strip().split()
        if not bits:
            continue
        w = 0.0
        if len(bits) > 1:
            m = re.match(r"([0-9.]+)[wx]", bits[1])
            w = float(m.group(1)) if m else 0.0
        if w > best_w:
            best, best_w = bits[0], w
    return best


class _PageParser(HTMLParser):
    """Collecte les liens d'icônes, metas, JSON-LD, images et SVG « logo » (en-tête et liens vers l'accueil)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[dict] = []
        self.metas: dict[str, str] = {}
        self.jsonld: list[str] = []
        self.imgs: list[dict] = []
        self.micro_logos: list[str] = []
        self.inline_svg_spans: list[tuple[int, int]] = []
        self._in_ld = False
        self._stack: list[tuple[str, bool]] = []  # (tag, contexte logo)
        self._header_depth = 0
        self._svg_start = None
        self._svg_depth = 0

    def _ctx(self) -> bool:
        return any(c for _, c in self._stack)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        hint = " ".join([a.get("class", ""), a.get("id", ""), a.get("aria-label", ""), a.get("title", "")])
        is_logo_ctx = bool(LOGO_HINT.search(hint)) or (tag == "a" and a.get("href", "").strip() in ("/", "./")
                                                         and self._header_depth > 0)
        if tag == "header" or a.get("role") == "banner":
            self._header_depth += 1
        if tag == "link" and a.get("href"):
            self.links.append({"rel": " ".join(a.get("rel", "").lower().split()), "href": a["href"],
                               "sizes": a.get("sizes"), "type": a.get("type")})
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("itemprop") or "").lower()
            if key == "logo" and a.get("content"):
                self.micro_logos.append(a["content"])
            elif key:
                self.metas[key] = a.get("content", "")
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_ld = True
            self.jsonld.append("")
        elif tag == "img":
            src = a.get("src") or a.get("data-src") or _largest_src(a.get("srcset") or a.get("data-srcset"))
            if src and not src.startswith("data:"):
                self.imgs.append({"src": src, "in_header": self._header_depth > 0,
                                  "logo_ctx": self._ctx() or is_logo_ctx,
                                  "hint": bool(LOGO_HINT.search(" ".join([hint, a.get("alt", ""), src]))),
                                  "itemprop_logo": a.get("itemprop", "").lower() == "logo",
                                  "srcset_best": _largest_src(a.get("srcset"))})
                if a.get("itemprop", "").lower() == "logo":
                    self.micro_logos.append(src)
        elif tag == "svg":
            if self._svg_start is None and (self._ctx() or is_logo_ctx) and self._header_depth > 0:
                self._svg_start = self.getpos()
                self._svg_depth = 0
            if self._svg_start is not None:
                self._svg_depth += 1
        if tag not in ("link", "meta", "img", "br", "hr", "input", "source", "path", "use", "rect", "circle",
                       "polygon", "ellipse", "line", "polyline", "stop"):
            self._stack.append((tag, is_logo_ctx))

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_ld = False
        if tag == "svg" and self._svg_start is not None:
            self._svg_depth -= 1
            if self._svg_depth == 0:
                self.inline_svg_spans.append((self._svg_start, self.getpos()))
                self._svg_start = None
        if tag == "header" and self._header_depth > 0:
            self._header_depth -= 1
        for i in range(len(self._stack) - 1, -1, -1):  # HTML tolérant : on dépile jusqu'à la balise
            if self._stack[i][0] == tag:
                del self._stack[i:]
                break

    def handle_data(self, data):
        if self._in_ld:
            self.jsonld[-1] += data


def _jsonld_logos(blobs: list[str]) -> list[str]:
    urls = []

    def walk(o):
        if isinstance(o, dict):
            t = o.get("@type")
            types = set(t if isinstance(t, list) else [t])
            if types & ORG_TYPES and o.get("logo"):
                lg = o["logo"]
                for x in (lg if isinstance(lg, list) else [lg]):
                    urls.append(x.get("url") or x.get("contentUrl") if isinstance(x, dict) else x)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for b in blobs:
        try:
            walk(json.loads(b.strip().removeprefix("<!--").removesuffix("-->")))
        except (ValueError, TypeError):
            continue
    return [u for u in urls if isinstance(u, str) and u]


def tdm_reserved_in_html(headers: dict, metas: dict) -> str | None:
    h = {k.lower(): v for k, v in headers.items()}
    if h.get("tdm-reservation", "").strip() == "1":
        return "header:tdm-reservation"
    if metas.get("tdm-reservation", "").strip() == "1":
        return "meta:tdm-reservation"
    if NOAI.search(h.get("x-robots-tag", "")):
        return "header:x-robots-tag-noai"
    if NOAI.search(metas.get("robots", "")):
        return "meta:robots-noai"
    return None


def tdm_reserved_in_tdmrep(body: bytes) -> bool:
    try:
        rules = json.loads(body)
    except ValueError:
        return False
    rules = rules if isinstance(rules, list) else [rules]
    return any(isinstance(r, dict) and str(r.get("tdm-reservation")) == "1"
               and r.get("location", "/") in ("/", "/*", "*", "") for r in rules)


def _lines_slice(text: str, start: tuple[int, int], end: tuple[int, int]) -> str:
    lines = text.split("\n")  # HTMLParser compte les lignes sur « \n » uniquement
    off = lambda pos: sum(len(l) + 1 for l in lines[: pos[0] - 1]) + pos[1]
    s, e = off(start), off(end)
    close = text.find(">", e)
    return text[s: close + 1 if close != -1 else e]


def extract_candidates(html_bytes: bytes, base_url: str, domain: str) -> tuple[list[dict], dict]:
    """Candidats (url ou svg intégré, type, origine) depuis la page d'accueil. Aucun accès réseau."""
    text = html_bytes[:1_500_000].decode("utf-8", "replace")
    p = _PageParser()
    try:
        p.feed(text)
    except Exception:
        pass
    out, seen = [], set()

    def add(url, image_type, origin, **kw):
        if not url or url.strip().startswith("data:"):
            return
        absu = urllib.parse.urljoin(base_url, url.strip())
        if urllib.parse.urlsplit(absu).scheme not in ("http", "https") or absu in seen:
            return
        seen.add(absu)
        out.append({"url": absu, "image_type": image_type, "origin": origin,
                    "host_is_official": int(same_site(absu, domain)), **kw})
    for l in p.links:
        rel = l["rel"]
        if rel in ("icon", "shortcut icon", "icon shortcut"):
            add(l["href"], "favicon", "link[rel=icon]", sizes=l["sizes"], declared_type=l["type"])
        elif rel == "mask-icon":
            add(l["href"], "favicon", "link[rel=mask-icon]", declared_type="image/svg+xml")
        elif rel in ("apple-touch-icon", "apple-touch-icon-precomposed"):
            add(l["href"], "app_icon", f"link[rel={rel}]", sizes=l["sizes"])
        elif rel == "manifest":
            out.append({"manifest": urllib.parse.urljoin(base_url, l["href"])})
    for u in _jsonld_logos(p.jsonld):
        add(u, "logo", "jsonld:logo")
    for u in p.micro_logos:
        add(u, "logo", "microdata:itemprop=logo")
    n_header = 0
    for im in p.imgs:
        if im["itemprop_logo"]:
            continue
        if (im["in_header"] and (im["hint"] or im["logo_ctx"])) or (im["logo_ctx"] and im["hint"]):
            if n_header < 3:
                add(im["srcset_best"] or im["src"], "logo", "header:img" if im["in_header"] else "body:img.logo")
                n_header += 1
    for i, (s, e) in enumerate(p.inline_svg_spans[:2]):
        svg = _lines_slice(text, s, e)
        if 200 < len(svg) <= MAX_INLINE_SVG:
            out.append({"inline_svg": svg.encode("utf-8"), "url": f"{base_url}#inline-svg-{i}",
                        "image_type": "logo", "origin": "header:inline-svg", "host_is_official": 1})
    for key in ("og:image", "twitter:image"):
        if p.metas.get(key):
            add(p.metas[key], "other", f"meta:{key}")
    add("/favicon.ico", "favicon", "default:/favicon.ico")
    return out, p.metas


def manifest_icons(body: bytes, manifest_url: str, domain: str) -> list[dict]:
    try:
        m = json.loads(body)
    except ValueError:
        return []
    out = []
    for ic in (m.get("icons") or [])[:6] if isinstance(m, dict) else []:
        if isinstance(ic, dict) and ic.get("src"):
            u = urllib.parse.urljoin(manifest_url, ic["src"])
            out.append({"url": u, "image_type": "app_icon", "origin": "manifest:icons", "sizes": ic.get("sizes"),
                        "host_is_official": int(same_site(u, domain))})
    return out


class RobotsCache:
    def __init__(self, fetcher: Fetcher):
        self.f, self.cache = fetcher, {}

    def allowed(self, url: str) -> bool:
        p = urllib.parse.urlsplit(url)
        key = f"{p.scheme}://{p.netloc}"
        if key not in self.cache:
            r = self.f.get(f"{key}/robots.txt", redirect_guard=lambda u, h=p.hostname: urllib.parse.urlsplit(u)
                           .hostname == h or (urllib.parse.urlsplit(u).hostname or "").endswith("." + (h or "")))
            rp = urllib.robotparser.RobotFileParser()
            if r.ok:
                rp.parse(r.body.decode("utf-8", "replace").splitlines())
            elif r.status in (401, 403):
                rp.disallow_all = True
            else:  # 404 ou injoignable : pas de règle
                rp.parse([])
            self.cache[key] = rp
        return self.cache[key].can_fetch(self.f.user_agent, url)


def collect_site(fetcher: Fetcher, domain: str, robots: RobotsCache | None = None) -> dict:
    """Politique du site → page d'accueil → candidats → téléchargement des images. Renvoie tout en mémoire
    (le pipeline écrit dans la base depuis le fil principal)."""
    robots = robots or RobotsCache(fetcher)
    guard = lambda u: same_site(u, domain)
    res = {"domain": domain, "robots_allows": None, "tdm_reserved": None, "tdm_policy": None, "x_robots": None,
           "final_url": None, "error": None, "candidates": [], "images": []}
    base = None
    for host in (f"www.{domain}", domain):
        r = fetcher.get(f"https://{host}/robots.txt", redirect_guard=guard)
        if r.ok or r.status in (404, 410, 401, 403):
            base = f"https://{host}/"
            break
        if r.error and r.error.startswith("redirect_refused"):
            res["error"] = r.error
            return res
    if base is None:
        res["error"] = "unreachable"
        return res
    res["robots_allows"] = int(robots.allowed(base))
    if not res["robots_allows"]:
        return res
    t = fetcher.get(urllib.parse.urljoin(base, "/.well-known/tdmrep.json"), redirect_guard=guard)
    if t.ok and tdm_reserved_in_tdmrep(t.body):
        res.update(tdm_reserved=1, tdm_policy="tdmrep.json")
        return res
    h = fetcher.get(base, redirect_guard=guard)
    if not h.ok:
        res["error"] = h.error or f"http_{h.status}"
        return res
    res["final_url"] = h.url
    res["x_robots"] = {k.lower(): v for k, v in h.headers.items()}.get("x-robots-tag")
    cands, metas = extract_candidates(h.body, h.url, domain)
    pol = tdm_reserved_in_html(h.headers, metas)
    if pol:
        res.update(tdm_reserved=1, tdm_policy=pol)
        return res
    res["tdm_reserved"] = 0
    final = []
    for c in cands:
        if "manifest" in c:
            if same_site(c["manifest"], domain) and robots.allowed(c["manifest"]):
                m = fetcher.get(c["manifest"], redirect_guard=guard)
                if m.ok:
                    final.extend(manifest_icons(m.body, m.url, domain))
        else:
            final.append(c)
    res["candidates"] = final[:MAX_IMAGES]
    for c in res["candidates"]:
        if c["image_type"] == "other":
            # minimisation (F02 §1, §3) : les images sociales sont souvent des photos d'articles ou de personnes ;
            # on garde l'URL (catégorie « other ») mais on ne télécharge pas le fichier
            res["images"].append({**c, "body": None, "status": "not_collected_minimization", "http_status": None})
            continue
        if "inline_svg" in c:
            res["images"].append({**c, "body": c.pop("inline_svg"), "status": "ok", "http_status": 200})
            continue
        if not robots.allowed(c["url"]):
            res["images"].append({**c, "body": None, "status": "robots_disallow", "http_status": None})
            continue
        img_host = urllib.parse.urlsplit(c["url"]).hostname or ""
        g = lambda u, hst=img_host: (urllib.parse.urlsplit(u).hostname or "") == hst or same_site(u, domain)
        r = fetcher.get(c["url"], redirect_guard=g)
        body = r.body if r.ok else None
        status = "ok" if r.ok else (r.error or f"http_{r.status}")
        if body is not None and not (sniff_mime(body) or "").startswith("image/"):
            body, status = None, "not_an_image"
        res["images"].append({**c, "body": body, "status": status, "http_status": r.status})
    return res
