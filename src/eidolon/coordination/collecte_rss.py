"""Collecte D02 sur flux fournis hors ligne. Aucun accès réseau avant validation F02."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from urllib.parse import urlsplit, urljoin, urlunsplit
import re
import xml.etree.ElementTree as ET

ATOM = "{http://www.w3.org/2005/Atom}"
MAX_OCTETS = 1_000_000
MAX_ARTICLES = 50

def domaine_valide(d):
    return isinstance(d,str) and len(d)<=253 and "." in d and all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", x)
        for x in d.split(".")) and not d.split(".")[-1].isdigit()

def domaines_alertes(alertes, provenance):
    if provenance not in ("réel","fictif"):
        raise ValueError("Provenance invalide")
    domaines = set()
    for a in alertes:
        if a.alerte is not True or a.provenance.nature != provenance:
            continue
        d = a.id_candidat.removeprefix("cand:")
        if a.id_candidat != "cand:"+d or not domaine_valide(d):
            raise ValueError("Domaine d'alerte invalide")
        domaines.add(d)
    return sorted(domaines)

def utc(t):
    return t.astimezone(timezone.utc).isoformat().replace("+00:00","Z")

def date_publication(s, maintenant):
    if not s:
        return None
    try:
        try:
            t = datetime.fromisoformat(s.strip())
        except ValueError:
            t = parsedate_to_datetime(s.strip())
        if t.utcoffset() is None or t > maintenant:
            return None
        return utc(t)
    except (ValueError,TypeError,OverflowError,AttributeError):
        return None

def url_article(s,d):
    try:
        p = urlsplit(urljoin("https://"+d+"/",s or ""))
        if not s or p.scheme not in ("http","https") or p.username or p.password:
            return None
        if p.hostname != d and not (p.hostname or "").endswith("."+d):
            return None
        if p.port not in (None,80,443):
            return None
        return urlunsplit((p.scheme,p.hostname,p.path or "/","",""))
    except ValueError:
        return None

def extraire_flux(brut, domaine, collecte_le, provenance="fictif"):
    if provenance != "fictif":
        raise PermissionError("Collecte réelle D02 suspendue par F02")
    if not domaine_valide(domaine):
        raise ValueError("Domaine invalide")
    maintenant = datetime.fromisoformat(collecte_le)
    if maintenant.utcoffset() is None:
        raise ValueError("Date de collecte sans fuseau")
    if len(brut)>MAX_OCTETS or re.search(br"<!\s*(DOCTYPE|ENTITY)",brut,re.I):
        raise ValueError("Flux trop volumineux ou DTD interdite")
    # UTF-8 seulement pour empêcher le contournement du filtre DTD par encodage.
    racine = ET.fromstring(brut.decode("utf-8-sig"))
    if racine.tag == "rss":
        items = racine.findall("./channel/item")
        atom = False
    elif racine.tag == ATOM+"feed":
        items = racine.findall(ATOM+"entry")
        atom = True
    else:
        raise ValueError("Flux RSS/Atom non reconnu")
    pubs = {}
    for i in items[:MAX_ARTICLES]:
        titre = " ".join((i.findtext(ATOM+"title" if atom else "title") or "").split())
        if len(titre)<20 or len(titre)>500:
            continue
        if atom:
            lien = next((x.get("href") for x in i.findall(ATOM+"link")
                         if x.get("rel","alternate")=="alternate"),None)
            date = i.findtext(ATOM+"published")
        else:
            lien = i.findtext("link")
            date = i.findtext("pubDate")
        url = url_article(lien,domaine)
        if not url:
            continue
        t = date_publication(date,maintenant)
        if t and datetime.fromisoformat(t)<maintenant-timedelta(days=7):
            continue
        ident = "pub:"+sha256((domaine+"|"+url).encode()).hexdigest()
        ligne = dict(id_publication=ident,domaine=domaine,texte=titre,url=url,
                     publie_le=t,collecte_le=utc(maintenant),
                     source_date=("atom:published" if atom else "rss:pubDate") if t else None,
                     provenance=provenance)
        if ident not in pubs:
            pubs[ident] = ligne
        elif pubs[ident]["publie_le"] != t:
            pubs[ident]["publie_le"] = None
            pubs[ident]["source_date"] = None
    return list(pubs.values())

def construire_corpus(alertes, lire_flux, *, collecte_le, provenance="fictif"):
    """lire_flux(domaine) -> bytes ou None; injecter uniquement des fixtures."""
    if provenance != "fictif":
        raise PermissionError("Collecte réelle D02 suspendue par F02")
    domaines = domaines_alertes(alertes,provenance)
    publications, journal = [], []
    for d in domaines:
        try:
            brut = lire_flux(d)
            p = extraire_flux(brut,d,collecte_le,provenance) if brut is not None else []
            publications.extend(p)
            journal.append(dict(domaine=d,statut="lu" if brut is not None else "indisponible",
                                publications=len(p),sans_date=sum(x["publie_le"] is None for x in p)))
        except (ValueError,ET.ParseError,UnicodeError,OSError):
            journal.append(dict(domaine=d,statut="erreur",publications=0))
    return dict(provenance=provenance,domaines_signales=domaines,
                publications=publications,journal=journal)
