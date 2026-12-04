"""D04 : session AT Protocol en LECTURE SEULE pour la recherche historique authentifiée (searchPosts).

    com.atproto.server.createSession (identifiant + mot de passe d'application) → accessJwt, refreshJwt
    com.atproto.server.refreshSession (refreshJwt) quand l'accessJwt expire
    requêtes app.bsky.* envoyées au PDS du compte, qui les relaie à l'AppView (en-tête atproto-proxy)

Règles :
- le mot de passe d'application n'est JAMAIS stocké : seule la session (jetons) l'est, dans un fichier hors Git
  en mode 600 ; si la session ne peut plus être renouvelée, il faut se reconnecter (scripts/connexion_bluesky.py) ;
- jetons et mot de passe ne sont jamais affichés, journalisés ni inclus dans un message d'erreur ;
- seules les méthodes de lecture listées dans METHODES_AUTORISEES passent : aucune publication, aucun like,
  aucun abonnement, aucun accès aux messages privés (`chat.bsky.*` refusé) ;
- un refus de l'API (401/403 après renouvellement) est renvoyé tel quel à l'appelant, jamais contourné.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ENTREE = "https://bsky.social"          # point d'entrée pour createSession (comptes hébergés par Bluesky)
PROXY_APPVIEW = "did:web:api.bsky.app#bsky_appview"
METHODES_AUTORISEES = frozenset({"app.bsky.feed.searchPosts"})


class SessionInvalide(RuntimeError):
    """Session absente, illisible ou non renouvelable : se reconnecter."""


class MethodeInterdite(PermissionError):
    pass


def _pds(session: dict) -> str:
    for s in (session.get("didDoc") or {}).get("service", []) or []:
        if s.get("id", "").endswith("#atproto_pds") and str(s.get("serviceEndpoint", "")).startswith("https://"):
            return s["serviceEndpoint"].rstrip("/")
    return ENTREE


def _publique(reponse: dict) -> dict:
    """Ce qui est gardé de la réponse createSession/refreshSession : jetons, PDS, compte (jamais le mot de passe)."""
    return {"accessJwt": reponse["accessJwt"], "refreshJwt": reponse["refreshJwt"], "did": reponse.get("did"),
            "handle": reponse.get("handle"), "pds": _pds(reponse), "cree_le": int(time.time())}


def ecrire_session(session: dict, chemin: Path) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(chemin.parent, 0o700)
    tmp = chemin.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(session, f)
    os.replace(tmp, chemin)
    os.chmod(chemin, 0o600)


def lire_session(chemin: Path) -> dict:
    chemin = Path(chemin)
    if not chemin.is_file():
        raise SessionInvalide("aucune session : lancer scripts/connexion_bluesky.py")
    if chemin.stat().st_mode & 0o077:
        raise SessionInvalide("fichier de session lisible par d'autres : chmod 600 requis")
    try:
        s = json.loads(chemin.read_text(encoding="utf-8"))
        assert s["accessJwt"] and s["refreshJwt"] and s["pds"].startswith("https://")
    except (ValueError, KeyError, AssertionError, AttributeError):
        raise SessionInvalide("session illisible : se reconnecter") from None
    return s


def creer_session(identifiant: str, mot_de_passe: str, *, client=None, entree: str = ENTREE) -> dict:
    """createSession. Le mot de passe ne sort pas de cette fonction ; l'erreur éventuelle ne le contient pas."""
    import httpx
    client = client or httpx.Client(timeout=20)
    r = client.post(f"{entree}/xrpc/com.atproto.server.createSession",
                    json={"identifier": identifiant.strip().lstrip("@"), "password": mot_de_passe})
    if r.status_code != 200:
        code = (r.json().get("error") if r.headers.get("content-type", "").startswith("application/json") else None)
        raise SessionInvalide(f"connexion refusée (HTTP {r.status_code}{', ' + code if code else ''})")
    return _publique(r.json())


class ClientAuthentifie:
    """Client HTTP de lecture : `get(url, params=..., headers=...)` comme httpx, pour `collecte_bluesky.rechercher`.

    L'hôte passé à `rechercher` doit être `client.hote` (le PDS). Compte les requêtes et respecte des plafonds.
    """

    def __init__(self, chemin_session: Path, *, client=None, max_requetes: int | None = None,
                 duree_max_s: float | None = None, horloge=time.monotonic):
        import httpx
        self.chemin = Path(chemin_session)
        self.session = lire_session(self.chemin)
        self.http = client or httpx.Client(timeout=30, headers={"User-Agent": "eidolon-d04/0.2 (lecture seule)"})
        self.hote = self.session["pds"]
        self.requetes = 0
        self.renouvellements = 0
        self.max_requetes, self.horloge = max_requetes, horloge
        self.fin = horloge() + duree_max_s if duree_max_s else None

    def plafond_atteint(self) -> bool:
        return bool((self.max_requetes and self.requetes >= self.max_requetes) or (self.fin and self.horloge() >= self.fin))

    def _renouveler(self) -> None:
        r = self.http.post(f"{self.hote}/xrpc/com.atproto.server.refreshSession",
                           headers={"Authorization": f"Bearer {self.session['refreshJwt']}"})
        if r.status_code != 200:
            raise SessionInvalide(f"renouvellement refusé (HTTP {r.status_code}) : se reconnecter")
        self.session = {**_publique(r.json()), "pds": self.hote}
        ecrire_session(self.session, self.chemin)
        self.renouvellements += 1

    @staticmethod
    def _expire(r) -> bool:
        if r.status_code == 401:
            return True
        if r.status_code == 400:
            try:
                return r.json().get("error") == "ExpiredToken"
            except ValueError:
                return False
        return False

    def get(self, url: str, params=None, headers=None):
        methode = url.rsplit("/xrpc/", 1)[-1].split("?")[0]
        if not url.startswith(self.hote + "/xrpc/") or methode not in METHODES_AUTORISEES:
            raise MethodeInterdite(f"méthode non autorisée en lecture D04 : {methode}")
        if self.plafond_atteint():
            raise PlafondAtteint("plafond de requêtes ou de durée atteint")
        h = {**(headers or {}), "atproto-proxy": PROXY_APPVIEW}
        h.pop("Authorization", None)
        for essai in range(2):
            self.requetes += 1
            r = self.http.get(url, params=params, headers={**h, "Authorization": f"Bearer {self.session['accessJwt']}"})
            if essai == 0 and self._expire(r):
                self._renouveler()
                continue
            return r
        return r

    def post(self, *a, **k):
        raise MethodeInterdite("aucune écriture : D04 est en lecture seule")


class PlafondAtteint(RuntimeError):
    pass
