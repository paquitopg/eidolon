"""Client HTTP minimal et poli (bibliothèque standard uniquement).

- User-Agent générique, configurable par la variable d'environnement LOGO_REF_UA (on peut y ajouter un contact,
  comme le recommande la politique User-Agent de Wikimedia) ; aucune donnée personnelle par défaut.
- Délai minimal entre deux requêtes vers un même hôte, reprises avec attente exponentielle sur 429/5xx
  (en respectant Retry-After), plafond de taille de réponse.
- `Fetcher` est injectable : les tests passent un faux client et n'accèdent jamais au réseau.
"""
from __future__ import annotations

import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

DEFAULT_UA = "logo-ref-collector/0.1 (research prototype; python-urllib)"
MAX_BYTES = 10 * 1024 * 1024


@dataclass
class Response:
    url: str
    status: int
    headers: dict
    body: bytes
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and 200 <= self.status < 300


@dataclass
class Fetcher:
    min_interval: float = 1.0          # secondes entre deux requêtes vers le même hôte
    timeout: float = 60.0
    retries: int = 3
    max_bytes: int = MAX_BYTES
    user_agent: str = field(default_factory=lambda: os.environ.get("LOGO_REF_UA", DEFAULT_UA))
    _last: dict = field(default_factory=dict)
    n_requests: int = 0

    def _wait(self, host: str) -> None:
        dt = time.monotonic() - self._last.get(host, 0.0)
        if dt < self.min_interval:
            time.sleep(self.min_interval - dt)
        self._last[host] = time.monotonic()

    def request(self, url: str, data: bytes | None = None, headers: dict | None = None,
                redirect_guard=None) -> Response:
        """`redirect_guard(url) -> bool` : refuse toute redirection vers une URL non autorisée (sites tiers)."""
        try:
            parts = urllib.parse.urlsplit(url)
            host = parts.hostname or ""
        except ValueError as e:
            return Response(url, 0, {}, b"", f"invalid_url: {e}"[:200])
        if parts.scheme not in ("http", "https") or not host:
            return Response(url, 0, {}, b"", "invalid_url")
        hdrs = {"User-Agent": self.user_agent, **(headers or {})}
        opener = urllib.request.build_opener(_GuardedRedirect(redirect_guard)) if redirect_guard else None
        err = "unknown"
        for attempt in range(self.retries + 1):
            self._wait(host)
            self.n_requests += 1
            try:
                req = urllib.request.Request(url, data=data, headers=hdrs)
                with (opener.open(req, timeout=self.timeout) if opener
                      else urllib.request.urlopen(req, timeout=self.timeout)) as r:
                    body = r.read(self.max_bytes + 1)
                    if len(body) > self.max_bytes:
                        return Response(r.geturl(), r.status, dict(r.headers), b"", "too_large")
                    return Response(r.geturl(), r.status, dict(r.headers), body)
            except RedirectRefused as e:
                return Response(url, 0, {}, b"", f"redirect_refused: {e}"[:200])
            except urllib.error.HTTPError as e:
                err = f"http_{e.code}"
                if e.code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    ra = e.headers.get("Retry-After") if e.headers else None
                    time.sleep(min(float(ra), 120) if ra and ra.isdigit() else 2 ** (attempt + 1))
                    continue
                return Response(url, e.code, dict(e.headers or {}), b"", err)
            except Exception as e:  # réseau, TLS, délai dépassé
                err = f"{type(e).__name__}: {e}"[:200]
                if attempt < self.retries:
                    time.sleep(2 ** (attempt + 1))
                    continue
        return Response(url, 0, {}, b"", err)

    def get(self, url: str, headers: dict | None = None, redirect_guard=None) -> Response:
        return self.request(url, headers=headers, redirect_guard=redirect_guard)

    def post_form(self, url: str, form: dict, headers: dict | None = None) -> Response:
        data = urllib.parse.urlencode(form).encode()
        h = {"Content-Type": "application/x-www-form-urlencoded", **(headers or {})}
        return self.request(url, data=data, headers=h)


class RedirectRefused(Exception):
    pass


class _GuardedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, guard):
        self.guard = guard

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.guard(newurl):
            raise RedirectRefused(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def strip_tracking(url: str) -> str:
    """Retire les paramètres utm_* ajoutés par l'API Commons (URL canonique stable pour l'incrémental)."""
    parts = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if not k.startswith("utm_")]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q)))
