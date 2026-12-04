"""B04 : contenu reformulé. Les titres du site reprennent-ils des articles parus juste avant dans de vrais médias ?

Périmètre : P1, indice coûteux : la chaîne (T02) ne le lance que sur les candidats signalés par un indice
peu coûteux. Convention : indices/base.py ; contrat : docs/data/contrat.md.

Méthode de D3lta (VIGINUM), avec un modèle récent (D3lta 1.0.2 ne s'installe pas en Python 3.13) :
- **copier-coller** : titre quasi identique, caractère par caractère (rapidfuzz, ratio ≥ SEUIL_GRAPHEME) ;
- **reformulation** : sinon, même sens (cosinus de multilingual-e5-base ≥ SEUIL_SEMANTIQUE).
La traduction (reprise d'un article étranger) est reportée.

Corpus : titres du corpus RSS (A08, `reference.charger.corpus_rss`), publiés dans les FENETRE_JOURS avant
le calcul ; les articles du domaine du candidat lui-même sont écartés. Site : lecture minimale de
`/feed`, `/rss` puis `/` (titres seulement, jamais d'article entier), adresses privées refusées.

Sortie : `valeur` = part des titres du site qui reprennent un article de référence ; `cible` = le média
le plus repris ; `details` = les paires mises en regard. Les vrais médias se reprennent entre eux
(dépêches, même actualité) : sous PART_FAIBLE, part courante chez eux, l'indice est « absent ».
Site injoignable ou moins de TITRES_SITE_MIN titres : non calculé (entrée manquante).

    contexte = {"calcule_le": "…Z", "corpus": corpus_rss(calcule_le),     # sans corpus : non calculé
                "lire_site": fonction(domaine) -> list[str],             # facultatif (tests, démo)
                "encodeur": fonction(list[str]) -> matrice normalisée}  # facultatif ; défaut : e5
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from html.parser import HTMLParser

from eidolon.contract import Candidate, Evidence, Force, Raison, Statut

NOM = "contenu"
VERSION = "0.1.0"

MODELE = "intfloat/multilingual-e5-base"
# Seuils réglés sur les médias de référence eux-mêmes (evaluation/b04_seuils.md), jamais sur RRN ou CopyCop.
SEUIL_GRAPHEME = 0.90
SEUIL_SEMANTIQUE = 0.92   # au-dessus, les paires lues sont le même événement ; 7 reformulations sur 9 retrouvées
FENETRE_JOURS = 7
# Part des titres repris. Un média légitime en reprend déjà beaucoup (médiane 0,20, 90e centile 0,55, max 0,70) :
# l'indice ne signale qu'au-dessus de 9 médias sur 10, « moyenne » au-dessus de tous.
PART_FAIBLE, PART_MOYENNE, PART_FORTE = 0.55, 0.75, 0.85
TITRES_SITE_MIN = 5       # en dessous, une part ne veut rien dire
TITRE_MIN = 20          # caractères : « Accueil », « Politique » ne sont pas des titres d'article
MAX_TITRES = 50
MAX_PAIRES = 10
DELAI = 10              # secondes
TAILLE_MAX = 1_000_000  # octets
CHEMINS = ("/feed", "/rss", "/")
LECTURES_SIMULTANEES = 32
ATOM = "{http://www.w3.org/2005/Atom}"


# ------------------------------------------------------------------ lecture du site
def _adresse_publique(url: str) -> None:
    """Refuse ce qui n'est pas http(s) vers une adresse publique (pas de 127.0.0.1, 10.x, 169.254.x…)."""
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError(f"adresse refusée : {url}")
    for *_, sockaddr in socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(sockaddr[0].split("%")[0]).is_global:
            raise ValueError(f"adresse non publique refusée : {p.hostname} → {sockaddr[0]}")
    # Rejet précoce. La vérification qui compte est dans connect() ci-dessous : elle résout et se
    # connecte dans le MÊME appel, donc l'IP vérifiée est exactement celle contactée (pas de rebinding).


def _ip_publique(hote: str, port: int) -> str:
    """Résout `hote` une seule fois, exige que TOUTES ses IP soient publiques, et renvoie celle à
    contacter. Utilisée dans connect() pour que vérification et connexion partagent cette résolution."""
    ips = [sa[0].split("%")[0] for *_, sa in socket.getaddrinfo(hote, port, proto=socket.IPPROTO_TCP)]
    for ip in ips:
        if not ipaddress.ip_address(ip).is_global:
            raise ValueError(f"adresse non publique refusée : {hote} → {ip}")
    if not ips:
        raise ValueError(f"adresse introuvable : {hote}")
    return ips[0]


class _ConnexionVerifiee(http.client.HTTPSConnection):
    """HTTPS vers une IP résolue et vérifiée publique dans le même appel (ferme le rebinding DNS) ;
    SNI et validation du certificat gardés sur le nom d'hôte, pas sur l'IP."""
    def connect(self):
        self.sock = socket.create_connection((_ip_publique(self.host, self.port), self.port), self.timeout)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


class _ConnexionVerifieeHTTP(http.client.HTTPConnection):
    """HTTP (suivi d'une redirection http) : même garde atomique, sans TLS."""
    def connect(self):
        self.sock = socket.create_connection((_ip_publique(self.host, self.port), self.port), self.timeout)


class _HTTPSVerifie(urllib.request.HTTPSHandler):
    def https_open(self, req):
        # Python ≥ 3.12 : ni self._check_hostname ni check_hostname= ; le contexte TLS vérifie le nom d'hôte
        return self.do_open(_ConnexionVerifiee, req, context=self._context)


class _HTTPVerifie(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_ConnexionVerifieeHTTP, req)


class _Redirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _adresse_publique(newurl)  # chaque redirection est vérifiée comme l'adresse de départ
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OUVREUR = urllib.request.build_opener(_Redirection, _HTTPSVerifie, _HTTPVerifie)  # sans cookies, IP vérifiée


def telecharger(url: str) -> bytes:
    _adresse_publique(url)
    req = urllib.request.Request(url, headers={"User-Agent": "eidolon-contenu"})
    fin = time.monotonic() + DELAI  # délai TOTAL, pas seulement d'inactivité (un serveur lent ne bloque plus)
    donnees = bytearray()
    with _OUVREUR.open(req, timeout=DELAI) as r:
        while len(donnees) < TAILLE_MAX and time.monotonic() < fin:
            bloc = r.read(min(65536, TAILLE_MAX - len(donnees)))
            if not bloc:
                break
            donnees += bloc
    return bytes(donnees)  # tronqué au-delà de TAILLE_MAX ou du délai : on ne lit que les titres


class _Titres(HTMLParser):
    """Texte de <title> et des <h1> à <h3>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titres, self._pile = [], None

    def handle_starttag(self, tag, attrs):
        if tag in ("title", "h1", "h2", "h3"):
            self._pile = []

    def handle_endtag(self, tag):
        if tag in ("title", "h1", "h2", "h3") and self._pile is not None:
            self.titres.append(" ".join("".join(self._pile).split()))
            self._pile = None

    def handle_data(self, data):
        if self._pile is not None:
            self._pile.append(data)


def titres(contenu: bytes) -> list[str]:
    """Titres d'un flux RSS ou Atom, sinon d'une page HTML ; dédoublonnés, courts écartés, MAX_TITRES au plus."""
    try:
        racine = ET.fromstring(contenu)
        bruts = [i.findtext("title") for i in racine.iter("item")] + \
                [e.findtext(f"{ATOM}title") for e in racine.iter(f"{ATOM}entry")]
    except ET.ParseError:
        p = _Titres()
        p.feed(contenu.decode("utf-8", errors="replace"))
        bruts = p.titres
    vus = dict.fromkeys(" ".join((t or "").split()) for t in bruts)
    return [t for t in vus if len(t) >= TITRE_MIN][:MAX_TITRES]


def lire_site(domaine: str) -> list[str]:
    """Titres du premier chemin qui en donne ; [] si le site est injoignable ou vide."""
    for chemin in CHEMINS:
        try:
            t = titres(telecharger(f"https://{domaine}{chemin}"))
        except Exception:  # injoignable, refusé, illisible : chemin suivant
            continue
        if t:
            return t
    return []


# ------------------------------------------------------------------ encodeur
_MODELE = None


def encoder_e5(textes: list[str]):
    """Plongements normalisés de multilingual-e5-base (préfixe « query: »), modèle dans data/models/."""
    global _MODELE
    if _MODELE is None:
        import os

        import torch
        from sentence_transformers import SentenceTransformer  # pip install -e ".[contenu]"
        # torch prend un fil par cœur vu (104) alors que le service Onyxia en a ~15 : 3832 titres en 215 s au lieu de 45
        torch.set_num_threads(min(8, os.cpu_count() or 1))
        from eidolon.config import DATA
        _MODELE = SentenceTransformer(MODELE, device="cpu", cache_folder=str(DATA / "models"))
    return _MODELE.encode([f"query: {t}" for t in textes], normalize_embeddings=True, batch_size=64)


# ------------------------------------------------------------------ comparaison
class _Corpus:
    """Références de la fenêtre, encodées une fois par lot."""

    def __init__(self, corpus: list[dict], calcule_le: str, encodeur):
        fin = datetime.fromisoformat(calcule_le)
        debut = fin - timedelta(days=FENETRE_JOURS)
        self.refs = [a for a in corpus if debut <= datetime.fromisoformat(a["publie_le"]) <= fin]
        self.titres = [a["titre"] for a in self.refs]
        self.encodeur = encodeur
        self.vecteurs = encodeur(self.titres) if self.refs else None

    def paires(self, textes: list[str], exclu: str) -> list[dict]:
        """Pour chaque titre du site, sa meilleure reprise (copier-coller d'abord), s'il y en a une."""
        import numpy as np
        from rapidfuzz import fuzz, process, utils

        garde = np.array([a["domaine"] != exclu and not a["domaine"].endswith("." + exclu) for a in self.refs])
        if not garde.any():
            return []
        graphemes = process.cdist(textes, self.titres, scorer=fuzz.ratio, processor=utils.default_process,
                                  workers=-1) / 100
        cosinus = np.asarray(self.encodeur(textes)) @ np.asarray(self.vecteurs).T
        graphemes[:, ~garde], cosinus[:, ~garde] = -1, -1
        paires = []
        for i, texte in enumerate(textes):
            j = int(graphemes[i].argmax())
            if graphemes[i, j] >= SEUIL_GRAPHEME:
                type_, score = "copier-coller", graphemes[i, j]
            else:
                j = int(cosinus[i].argmax())
                if cosinus[i, j] < SEUIL_SEMANTIQUE:
                    continue
                type_, score = "reformulation", cosinus[i, j]
            a = self.refs[j]
            paires.append({"texte_site": texte, "type": type_, "score": round(float(score), 3),
                           "media": a["domaine"], "titre_origine": a["titre"], "url_origine": a["url"],
                           "publie_le": a["publie_le"]})
        return paires


def _evaluer(c: Candidate, textes: list[str], corpus: _Corpus, calcule_le: str) -> Evidence:
    rd = c.domaine_enregistrable
    base = dict(id_evidence=f"ev:{NOM}:{VERSION}:{rd}", id_candidat=c.id_candidat, nom_hote=rd, indice=NOM,
                version_indice=VERSION, calcule_le=calcule_le, provenance=c.provenance)
    if len(textes) < TITRES_SITE_MIN:
        return Evidence(statut=Statut.NON_CALCULE, raison=Raison.ENTREE_MANQUANTE, explication=(
            f"Site injoignable ou moins de {TITRES_SITE_MIN} titres d'article lisibles ({len(textes)})."), **base)
    paires = corpus.paires(textes, rd)
    details = {"nb_titres": len(textes), "nb_repris": len(paires), "paires": paires[:MAX_PAIRES],
               "modele": MODELE, "seuils": {"graphemes": SEUIL_GRAPHEME, "semantique": SEUIL_SEMANTIQUE},
               "nb_references": len(corpus.refs)}
    part = len(paires) / len(textes)
    if part < PART_FAIBLE:
        return Evidence(statut=Statut.ABSENT, force=Force.AUCUNE, valeur=0.0, details=details, explication=(
            f"{len(paires)} titres sur {len(textes)} reprennent un article des médias de référence des "
            f"{FENETRE_JOURS} derniers jours : une part courante chez les médias légitimes."), **base)
    force = Force.FORTE if part >= PART_FORTE else Force.MOYENNE if part >= PART_MOYENNE else Force.FAIBLE
    medias = Counter(p["media"] for p in paires)
    types = Counter(p["type"] for p in paires)
    media, n = medias.most_common(1)[0]
    explication = (f"{len(paires)} titres sur {len(textes)} reprennent des articles parus dans les "
                   f"{FENETRE_JOURS} derniers jours ({', '.join(f'{k} : {v}' for k, v in types.items())}), "
                   f"dont {n} de {media}. Les médias se reprennent aussi entre eux (dépêches) : à lire avec le nom.")
    return Evidence(statut=Statut.CALCULE, force=force, valeur=round(part, 3), cible=f"dom:{media}",
                    details=details, explication=explication, **base)


def evaluer_lot(candidats, contexte) -> list[Evidence]:
    calcule_le = contexte["calcule_le"]
    if not contexte.get("corpus"):
        return [Evidence(id_evidence=f"ev:{NOM}:{VERSION}:{c.domaine_enregistrable}", id_candidat=c.id_candidat,
                         nom_hote=c.domaine_enregistrable, indice=NOM, version_indice=VERSION, statut=Statut.NON_CALCULE,
                         calcule_le=calcule_le, provenance=c.provenance, raison=Raison.ENTREE_MANQUANTE,
                         explication="Corpus RSS des médias de référence non chargé (A08).")
                for c in candidats]
    if not candidats:
        return []
    corpus = _Corpus(contexte["corpus"], calcule_le, contexte.get("encodeur", encoder_e5))
    lire = contexte.get("lire_site", lire_site)
    # shortcut: domaine enregistrable seulement ; essayer les autres noms d'hôte si des sites manquent
    with ThreadPoolExecutor(LECTURES_SIMULTANEES) as ex:  # lectures réseau en parallèle, jusqu'à 30 s par site
        textes = list(ex.map(lire, [c.domaine_enregistrable for c in candidats]))
    return [_evaluer(c, t, corpus, calcule_le) for c, t in zip(candidats, textes)]
