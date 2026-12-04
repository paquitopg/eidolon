"""D04 : lecture des publications Bluesky qui partagent un domaine de la watchlist. Aucun accès réseau ici.

Une même fonction sert les deux modes de collecte (collecte_bluesky.py) et les fixtures :
- Jetstream, protocole V2 (enveloppe {"$type": "message", "payload": {...}}, curseur `seq`) ou V1
  (champs `did`, `time_us`, `kind`, `commit`) ;
- searchPosts (PostView de l'AppView).

Règles (F02, docs/conformite-cnil.md, sections 2-4) :
- un événement hors périmètre (autre collection, aucun lien vers la watchlist) est jeté AVANT toute écriture :
  seul un compteur est incrémenté ;
- le DID (stable) est pseudonymisé par HMAC (D03) dès la lecture ; le handle n'est jamais lu ; aucun texte de
  publication n'est gardé ; aucun lien n'est résolu ni visité ;
- une URL compte si elle vient d'une facette de lien, d'un embed externe ou d'une URL explicite (http/https) du
  texte ; une simple mention « exemple.fr » sans lien n'est pas un partage (comptée à part) ;
- suppressions de publications et de comptes respectées : les partages correspondants sont retirés ;
- republications natives (`app.bsky.feed.repost`) et citations (`app.bsky.embed.record`) rattachées à la
  publication d'origine UNIQUEMENT si celle-ci est déjà dans le registre local (aucune requête de résolution) ;
  sinon comptées (`republication_non_rattachee`) et jetées.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit

from eidolon.conformite.pseudonymisation import pseudonymiser
from eidolon.sources.normalisation import normaliser_nom

VERSION = "d04-0.1.0"
COLLECTION = "app.bsky.feed.post"
REPOST = "app.bsky.feed.repost"
COLLECTIONS = (COLLECTION, REPOST)
PLATEFORME_TEXTE = "bluesky-texte"       # empreinte HMAC du texte (copier-coller exact), jamais le texte
# Types de partage. Seuls ORIGINAL et CITATION (citation qui porte elle-même le lien) entrent dans les tests de
# coordination : une republication native ou une citation sans lien reprend une publication déjà comptée.
ORIGINAL, CITATION, REPUBLICATION, CITATION_SANS_LIEN = "original", "citation", "republication", "citation_sans_lien"
TYPES_D02 = frozenset({ORIGINAL, CITATION})
PLATEFORME_COMPTE = "bluesky"
PLATEFORME_PUBLICATION = "bluesky-post"  # espace de pseudonymes distinct de celui des comptes
STATUTS_COMPTE_PURGES = frozenset({"deleted", "deactivated"})

# Paramètres de suivi ou d'identification retirés de l'URL (F02 : « retirer paramètres d'URL identifiants »).
# Les autres paramètres sont gardés (triés) : `?p=123` distingue deux articles WordPress d'un même domaine.
_SUIVI = re.compile(r"^(utm_.*|fbclid|gclid|dclid|gbraid|wbraid|msclkid|mc_cid|mc_eid|igshid|yclid|_ga|_gl|ref|"
                    r"ref_src|ref_url|referrer|source|src|share|shared|from|via|xtor|at_.*|wt_.*|cmpid|ncid|spm|"
                    r"s|si|t|cid|__twitter_impression|amp|output|ysclid|yclid|_openstat|utm_referrer|zanpid|ttclid|twclid|"
                    r"li_fat_id|epik|rb_clickid|srsltid|mkt_tok|oly_.*|vero_.*|hsa_.*|_hs.*|ref_.*)$", re.I)
_URL_TEXTE = re.compile(r"https?://[^\s<>\"'«»\[\]{}|\\^`]+", re.I)
_FIN = ".,;:!?)]}'\"…»"


def utc(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def lire_date(s) -> datetime | None:
    if not isinstance(s, str) or not s:
        return None
    try:
        t = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(timezone.utc) if t.utcoffset() is not None else None


def normaliser_url(brute, psl) -> dict | None:
    """URL de partage → {"url", "hote", "domaine"} ; None si ce n'est pas une URL web exploitable.

    Schéma http/https unifié en https, hôte en minuscules sans « www. », port par défaut et fragment retirés,
    barre finale retirée, paramètres de suivi retirés, autres paramètres triés. Le chemin est gardé : deux
    articles d'un même domaine restent deux contenus distincts.
    """
    if not isinstance(brute, str) or not brute or len(brute) > 2048:
        return None
    try:
        p = urlsplit(brute.strip())
        if p.scheme.lower() not in ("http", "https") or p.username or p.password or not p.hostname:
            return None
        if p.port not in (None, 80, 443):
            return None
    except ValueError:
        return None
    res = normaliser_nom(p.hostname, psl)
    if not isinstance(res, tuple):
        return None
    hote = res[0].removeprefix("www.")
    chemin = p.path or "/"
    if len(chemin) > 1:
        chemin = chemin.rstrip("/") or "/"
    params = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=False)
                    if not _SUIVI.match(k) and "@" not in v and len(v) <= 64)
    requete = urlencode(params)
    return {"url": f"https://{hote}{chemin}" + (f"?{requete}" if requete else ""), "hote": hote, "domaine": res[1]}


def id_contenu(url: str) -> str:
    """Identifiant d'un contenu = une URL normalisée (jamais le seul domaine)."""
    return "url:" + hashlib.sha256(url.encode()).hexdigest()[:20]


def extraire_liens(record: dict) -> tuple[list[tuple[str, str]], int]:
    """(liens [(uri brute, origine)], nombre d'URL du texte tronquées et donc ignorées)."""
    liens, tronquees = [], 0
    for f in record.get("facets") or []:
        for feat in (f or {}).get("features") or []:
            if (feat or {}).get("$type") == "app.bsky.richtext.facet#link" and isinstance(feat.get("uri"), str):
                liens.append((feat["uri"], "facette"))
    embed = record.get("embed") or {}
    for e in (embed, embed.get("media") or {}):  # recordWithMedia : le lien externe est dans `media`
        if isinstance(e, dict) and str(e.get("$type", "")).startswith("app.bsky.embed.external"):
            uri = (e.get("external") or {}).get("uri")
            if isinstance(uri, str):
                liens.append((uri, "embed"))
    texte = record.get("text") or ""
    for m in _URL_TEXTE.finditer(texte):
        brute = m.group(0)
        suite = texte[m.end():m.end() + 3]
        # Le client raccourcit l'affichage (« exemple.fr/arti... ») : l'URL complète est dans la facette.
        if brute.endswith(("...", "…")) or suite.startswith(("...", "…")):
            tronquees += 1
            continue
        liens.append((brute.rstrip(_FIN), "texte"))
    return liens, tronquees


def citation(record: dict) -> str | None:
    """URI de la publication citée (embed record ou recordWithMedia), sinon None."""
    e = record.get("embed") or {}
    t = str(e.get("$type", ""))
    if t.startswith("app.bsky.embed.recordWithMedia"):
        e = (e.get("record") or {})
        t = "app.bsky.embed.record"
    if t.startswith("app.bsky.embed.record"):
        return ((e.get("record") or {}).get("uri"))
    return None


class Registre:
    """Partages retenus d'une collecte, après dédoublonnage, mises à jour et suppressions. Rien d'autre.

    `traiter_brut(ligne)` pour Jetstream (V1 ou V2), `traiter_post_view(pv, observe_le)` pour searchPosts.
    """

    def __init__(self, domaines, psl, *, provenance: str, source: str, cle=None, memoire_dedoublonnage=200_000):
        if provenance not in ("réel", "fictif"):
            raise ValueError("Provenance obligatoire (réel ou fictif)")
        self.domaines = frozenset(domaines)
        if not self.domaines:
            raise ValueError("Watchlist vide : rien à collecter")
        self.psl, self.provenance, self.source, self.cle = psl, provenance, source, cle
        self.bilan: Counter = Counter()
        self.curseur: int | None = None
        self._partages: dict[str, dict[str, dict]] = {}  # publication → contenu → partage
        self._par_compte: dict[str, set] = {}
        self._supprimees: set[str] = set()                 # pseudonymes seulement
        self._derives: dict[str, set] = {}                 # publication → republications / citations sans lien
        self._vus: OrderedDict = OrderedDict()             # empreintes d'événements déjà traités (livraison au moins une fois)
        self._memoire = memoire_dedoublonnage
        # Préfiltre sur le texte brut : élimine sans même décoder le JSON l'immense majorité du flux.
        motifs = set(self.domaines)
        for d in self.domaines:
            try:
                motifs.add(d.encode("ascii").decode("idna"))
            except UnicodeError:
                pass
        self._prefiltre = re.compile("|".join(re.escape(m) for m in sorted(motifs, key=len, reverse=True)), re.I)

    # --- pseudonymes -----------------------------------------------------------------------------------------
    def _compte(self, did):
        return pseudonymiser(did, PLATEFORME_COMPTE, self.cle)

    def _publication(self, did, rkey, collection=COLLECTION):
        return pseudonymiser(f"{did}/{collection}/{rkey}", PLATEFORME_PUBLICATION, self.cle)

    def _reference(self, uri):
        """at://did/app.bsky.feed.post/rkey → pseudonyme de la publication, ou None."""
        m = (uri or "").removeprefix("at://").split("/") if isinstance(uri, str) else []
        return self._publication(m[0], m[2]) if len(m) == 3 and m[1] == COLLECTION and m[0] and m[2] else None

    def _empreinte_texte(self, texte):
        # Sans les URL ni l'affichage raccourci des liens (« exemple.fr/arti... ») : seul le texte rédigé compte.
        t = " ".join(m for m in _URL_TEXTE.sub(" ", texte or "").split() if not m.endswith(("...", "…"))).lower()
        return pseudonymiser(t, PLATEFORME_TEXTE, self.cle) if len(t) >= 20 else None

    def _deja_vu(self, cle: str) -> bool:
        h = hashlib.sha256(cle.encode()).hexdigest()[:24]
        if h in self._vus:
            return True
        self._vus[h] = None
        if len(self._vus) > self._memoire:
            self._vus.popitem(last=False)
        return False

    # --- entrées ---------------------------------------------------------------------------------------------
    def traiter_brut(self, brut) -> None:
        """Une ligne Jetstream (str ou bytes). Jetée immédiatement si hors périmètre."""
        self.bilan["messages_recus"] += 1
        if isinstance(brut, bytes):
            brut = brut.decode("utf-8", "replace")
        if ('"delete"' not in brut and '"account"' not in brut and '#account"' not in brut
                and REPOST not in brut and "app.bsky.embed.record" not in brut
                and not self._prefiltre.search(brut)):
            self.bilan["hors_perimetre"] += 1
            return
        try:
            msg = json.loads(brut)
        except ValueError:
            self.bilan["illisible"] += 1
            return
        self.traiter_message(msg)

    def traiter_message(self, msg: dict) -> None:
        ev = lire_jetstream(msg)
        if ev is None:
            self.bilan["illisible"] += 1
            return
        if ev["curseur"] is not None:
            self.curseur = max(self.curseur or 0, ev["curseur"])
        if ev["type"] == "account":
            if ev.get("statut_compte") in STATUTS_COMPTE_PURGES and ev["did"]:
                self._purger_compte(self._compte(ev["did"]))
            else:
                self.bilan["hors_perimetre"] += 1
            return
        if ev["type"] != "commit" or ev["collection"] not in COLLECTIONS:
            self.bilan["hors_perimetre"] += 1
            return
        self._commit(ev)

    def traiter_post_view(self, pv: dict, observe_le: str) -> None:
        """Un PostView de searchPosts, ramené à un commit « create »."""
        self.bilan["messages_recus"] += 1
        uri, did = pv.get("uri") or "", (pv.get("author") or {}).get("did")
        morceaux = uri.removeprefix("at://").split("/")
        if not did or len(morceaux) != 3 or morceaux[1] != COLLECTION or not isinstance(pv.get("record"), dict):
            self.bilan["illisible"] += 1
            return
        self._commit({"type": "commit", "did": did, "operation": "create", "collection": COLLECTION,
                      "rkey": morceaux[2], "cid": pv.get("cid"), "record": pv["record"],
                      "observe_le": observe_le, "curseur": None})

    # --- logique ---------------------------------------------------------------------------------------------
    def _commit(self, ev):
        op, did, rkey, coll = ev["operation"], ev["did"], ev["rkey"], ev.get("collection") or COLLECTION
        if not did or not rkey or op not in ("create", "update", "delete"):
            self.bilan["illisible"] += 1
            return
        pub = self._publication(did, rkey, coll)
        if self._deja_vu(f"{op}|{pub}|{ev.get('cid') or ''}"):
            self.bilan["doublon"] += 1
            return
        if op == "delete":
            self._supprimees.add(pub)
            if pub in self._partages:
                self.bilan["suppression_appliquee"] += len(self._partages[pub])
                self._retirer(pub)
            else:
                self.bilan["hors_perimetre"] += 1
            return
        if pub in self._supprimees:
            self.bilan["ignore_publication_supprimee"] += 1
            return
        record = ev.get("record") or {}
        if op == "update" and pub in self._partages:
            self.bilan["mise_a_jour_appliquee"] += 1
            self._retirer(pub)
        compte = self._compte(did)
        publie = lire_date(record.get("createdAt"))
        base = {"compte": compte, "publication": pub,
                "publie_le": utc(publie) if publie else None,   # déclaré par le client : falsifiable
                "observe_le": ev["observe_le"],                  # relais (Jetstream) ou heure de collecte (search)
                "operation": op, "source": self.source, "provenance": self.provenance}
        if coll == REPOST:
            orig = self._reference((record.get("subject") or {}).get("uri"))
            self._rattacher(orig, pub, base, REPUBLICATION, "republication")
            return
        liens, tronquees = extraire_liens(record)
        self.bilan["url_texte_tronquee"] += tronquees
        retenus: dict[str, dict] = {}
        for brute, origine in liens:
            n = normaliser_url(brute, self.psl)
            if n is None or n["domaine"] not in self.domaines:
                continue
            cid = id_contenu(n["url"])
            if cid in retenus:
                retenus[cid]["origine"] = "+".join(sorted(set(retenus[cid]["origine"].split("+")) | {origine}))
                continue
            retenus[cid] = {"url": n["url"], "domaine": n["domaine"], "origine": origine}
        cite = self._reference(citation(record))
        if not retenus:
            if cite is not None and cite in self._partages:
                self._rattacher(cite, pub, base, CITATION_SANS_LIEN, "citation")
                return
            texte = (record.get("text") or "").lower()
            if any(d in texte for d in self.domaines):
                self.bilan["mention_sans_lien"] += 1  # domaine cité en texte, sans URL : pas un partage
            else:
                self.bilan["hors_perimetre"] += 1
            return
        empreinte = self._empreinte_texte(record.get("text"))
        for cid, r in retenus.items():
            self._partages.setdefault(pub, {})[cid] = {
                **base, "content_id": cid, "url": r["url"], "domaine": r["domaine"], "origine_url": r["origine"],
                "type_partage": CITATION if cite else ORIGINAL, "reference": cite, "empreinte_texte": empreinte}
            self.bilan["partages_retenus"] += 1
            self.bilan[f"partage:{CITATION if cite else ORIGINAL}"] += 1
        self._par_compte.setdefault(compte, set()).add(pub)

    def _rattacher(self, orig, pub, base, type_, origine):
        """Republication ou citation sans lien : reprend les contenus d'une publication DÉJÀ dans le registre."""
        if orig is None or orig not in self._partages:
            self.bilan[f"{type_}_non_rattachee"] += 1
            return
        for cid, p in self._partages[orig].items():
            self._partages.setdefault(pub, {})[cid] = {
                **base, "content_id": cid, "url": p["url"], "domaine": p["domaine"], "origine_url": origine,
                "type_partage": type_, "reference": orig, "empreinte_texte": None}
            self.bilan["partages_retenus"] += 1
            self.bilan[f"partage:{type_}"] += 1
        self._derives.setdefault(orig, set()).add(pub)
        self._par_compte.setdefault(base["compte"], set()).add(pub)

    def _retirer(self, pub):
        # Une publication supprimée emporte ses republications et citations sans lien (contenu disparu).
        for d in self._derives.pop(pub, set()):
            if d in self._partages:
                self.bilan["suppression_derivee_appliquee"] += len(self._partages[d])
                self._retirer(d)
        parts = self._partages.pop(pub, {})
        for p in parts.values():
            s = self._par_compte.get(p["compte"])
            if s:
                s.discard(pub)

    def _purger_compte(self, compte):
        pubs = self._par_compte.pop(compte, set())
        for pub in pubs:
            self.bilan["suppression_compte_appliquee"] += len(self._partages.get(pub, {}))
            self._retirer(pub)
            self._supprimees.add(pub)

    def partages(self) -> list[dict]:
        return sorted((p for parts in self._partages.values() for p in parts.values()),
                      key=lambda p: (p["publie_le"] or "", p["compte"], p["content_id"]))


def lire_jetstream(msg: dict) -> dict | None:
    """Message Jetstream V2 (enveloppe `payload`, `seq`, `time`) ou V1 (`kind`, `time_us`, `commit`) → forme commune."""
    if not isinstance(msg, dict):
        return None
    if msg.get("$type") == "message" and isinstance(msg.get("payload"), dict):
        p = msg["payload"]
        type_ = str(p.get("$type", "")).rsplit("#", 1)[-1]
        c = p.get("commit") if isinstance(p.get("commit"), dict) else p
        t = lire_date(p.get("time"))
        curseur = p.get("seq")
        compte = p.get("account") if isinstance(p.get("account"), dict) else p
    elif "kind" in msg:
        type_ = msg["kind"]
        c = msg.get("commit") or {}
        us = msg.get("time_us")
        t = datetime.fromtimestamp(us / 1e6, timezone.utc) if isinstance(us, (int, float)) else None
        curseur = us
        compte = msg.get("account") or {}
    else:
        return None
    statut = compte.get("status") if compte.get("active") is False else None
    return {"type": type_, "did": p.get("did") if "payload" in msg else msg.get("did"),
            "operation": c.get("operation"), "collection": c.get("collection"), "rkey": c.get("rkey"),
            "cid": c.get("cid"), "record": c.get("record"), "observe_le": utc(t) if t else None,
            "curseur": curseur if isinstance(curseur, int) else None, "statut_compte": statut}
