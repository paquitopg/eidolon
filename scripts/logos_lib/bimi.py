"""BIMI (Brand Indicators for Message Identification) : logo publié par le titulaire du domaine dans son DNS.

Enregistrement TXT `default._bimi.<domaine>` : `v=BIMI1; l=<URL du SVG Tiny PS>; a=<URL du certificat VMC/CMC>`.
- a= présent : logo adossé à un certificat de marque délivré par une autorité de certification (DigiCert,
  Entrust...) → identité vérifiée par un tiers (`bimi_vmc`). C'est la méthode du jeu LogoTrust.
- a= absent : logo auto-déclaré par le titulaire du domaine (`bimi_self_asserted`).
On n'interroge que le DNS des domaines officiels du référentiel, puis on télécharge le seul fichier SVG désigné
(hôte de l'autorité de certification ou du titulaire). Le certificat (.pem) n'est pas téléchargé.
Droits : logo de marque publié pour affichage dans les messageries → analyse interne, pas de redistribution.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import urllib.parse

DIG = shutil.which("dig")


def parse_record(txt: str) -> dict | None:
    txt = txt.strip().strip('"').replace('" "', "")
    if not re.match(r"(?i)\s*v\s*=\s*BIMI1", txt):
        return None
    tags = {}
    for part in txt.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            tags[k.strip().lower()] = v.strip()
    l, a = tags.get("l") or None, tags.get("a") or None
    return {"record": txt, "l": l if _valid_https(l) else None, "a": a, "verified": _valid_https(a)}


def _valid_https(u: str | None) -> bool:
    if not u or not u.startswith("https://"):
        return False
    try:
        return bool(urllib.parse.urlsplit(u).hostname)
    except ValueError:
        return False


def lookup(domain: str, timeout: int = 3) -> tuple[dict | None, str | None]:
    """Renvoie (enregistrement, erreur). Utilise `dig` (pas de dépendance Python supplémentaire)."""
    if not DIG:
        return None, "dig_unavailable"
    try:
        out = subprocess.run([DIG, "+short", f"+time={timeout}", "+tries=2", "TXT", f"default._bimi.{domain}"],
                             capture_output=True, text=True, timeout=timeout * 3 + 2)
    except subprocess.TimeoutExpired:
        return None, "dns_timeout"
    for line in out.stdout.splitlines():
        rec = parse_record(line)
        if rec:
            return rec, None
    return None, None
