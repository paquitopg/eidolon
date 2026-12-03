"""D04 : collecte Bluesky ciblée sur la watchlist (watchlist.py), en deux modes. Lecture seule, sans compte.

- Temps réel : Jetstream V2, `app.bsky.feed.post` et `app.bsky.feed.repost`, `kinds=commit` (+ événements de compte pour respecter les
  suppressions). Filtrage local immédiat (bluesky.Registre), reconnexion avec curseur `seq` (inclusif, livraison au
  moins une fois → dédoublonnage), durée et volume bornés.
- Historique : `app.bsky.feed.searchPosts` (filtres `domain`, `url`, `since`, `until`), pagination par curseur,
  429/5xx gérés. Résultats NON exhaustifs (index de recherche, tri et plafond de pages).

Vérifié le 3/12/2026 (requête vide, domaine inexistant) : `api.bsky.app` répond sans authentification (200),
`public.api.bsky.app` répond 403. Aucun compte n'est donc nécessaire aujourd'hui ; l'hôte reste paramétrable.

COLLECTE RÉELLE DÉSACTIVÉE (F02) : elle exige `EIDOLON_D04_COLLECTE_REELLE=1` ET une référence de validation F02.
Sans cela, seuls le rejeu de fixtures et des transports injectés (tests) fonctionnent.
"""
from __future__ import annotations

import gzip
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from eidolon.conformite.journal import ecrire
from eidolon.coordination.bluesky import VERSION, Registre, utc

JETSTREAM_V2 = "wss://jetstream.us-east.bsky.network/xrpc/network.bsky.jetstream.subscribeEvents"
APPVIEW = "https://api.bsky.app"
VARIABLE_AUTORISATION = "EIDOLON_D04_COLLECTE_REELLE"
CONSERVATION_JOURS = 7   # proposition : celle du « flux brut autorisé » de F02 (section 4) ; à valider par F02
LIMITES = [
    "Collecte non exhaustive : searchPosts dépend de l'index de l'AppView ; Jetstream ne voit que la période écoutée.",
    "Heure de publication déclarée par le client (createdAt), falsifiable ; heure d'observation gardée à part.",
    "Liens non résolus (aucune visite) : un raccourcisseur d'URL masque le domaine et n'est pas compté.",
    "Comptes pseudonymisés (HMAC) : la pseudonymisation n'est pas une anonymisation (RGPD applicable).",
]


class CollecteNonAutorisee(PermissionError):
    pass


def verifier_autorisation(provenance: str, reference_f02: str | None) -> None:
    if provenance == "fictif":
        return
    if os.environ.get(VARIABLE_AUTORISATION) != "1" or not (reference_f02 or "").strip():
        raise CollecteNonAutorisee(
            f"Collecte réelle D04 suspendue : validation F02 requise ({VARIABLE_AUTORISATION}=1 et référence F02).")


# --- Jetstream ------------------------------------------------------------------------------------------------
def url_jetstream(base: str = JETSTREAM_V2, curseur: int | None = None) -> str:
    params = [("collections", "app.bsky.feed.post"), ("collections", "app.bsky.feed.repost"),
              ("kinds", "commit"), ("kinds", "account")]
    if curseur is not None:
        params.append(("cursor", str(curseur)))
    return f"{base}?{urlencode(params)}"


def rejouer(lignes, registre: Registre) -> Registre:
    """Mode hors ligne : lignes Jetstream enregistrées (fixtures). Même traitement que le flux réel."""
    for brut in lignes:
        if brut.strip():
            registre.traiter_brut(brut)
    return registre


def _connecter_websocket(url):
    from websockets.sync.client import connect
    return connect(url, subprotocols=["xrpc.v1.json"], open_timeout=15, close_timeout=5, max_size=2 ** 21)


def ecouter(registre: Registre, *, provenance: str, reference_f02: str | None, base: str = JETSTREAM_V2,
            duree_max_s: float = 600, max_messages: int = 5_000_000, reconnexions_max: int = 20,
            connecter=None, attendre=time.sleep, horloge=time.monotonic) -> Registre:
    """Écoute bornée du flux public. `connecter(url)` renvoie un itérable de messages (injectable en test)."""
    verifier_autorisation(provenance, reference_f02)
    connecter = connecter or _connecter_websocket
    fin = horloge() + duree_max_s
    essais, attente = 0, 1.0
    while horloge() < fin and registre.bilan["messages_recus"] < max_messages:
        try:
            with connecter(url_jetstream(base, registre.curseur)) as flux:
                essais, attente = 0, 1.0
                for brut in flux:
                    registre.traiter_brut(brut)
                    if horloge() >= fin or registre.bilan["messages_recus"] >= max_messages:
                        return registre
            registre.bilan["fermeture_serveur"] += 1
        except Exception as e:  # réseau, fermeture, refus du curseur
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status == 400 and registre.curseur is not None:
                # Curseur hors de la fenêtre de reprise : on repart du direct, avec un trou documenté.
                registre.bilan["curseur_hors_fenetre"] += 1
                registre.curseur = None
            registre.bilan[f"erreur_reseau:{type(e).__name__}"] += 1
        essais += 1
        if essais > reconnexions_max:
            registre.bilan["abandon_apres_reconnexions"] += 1
            break
        registre.bilan["reconnexions"] += 1
        attendre(attente)
        attente = min(attente * 2, 30.0)
    return registre


# --- searchPosts ----------------------------------------------------------------------------------------------
def rechercher(registre: Registre, domaine: str, *, depuis: str, jusqu_a: str, provenance: str,
               reference_f02: str | None, client=None, hote: str = APPVIEW, url_exacte: str | None = None,
               pages_max: int = 10, jeton: str | None = None, attendre=time.sleep, maintenant=None) -> dict:
    """Une recherche historique par domaine (ou URL exacte). Retourne un statut sans nom de domaine."""
    verifier_autorisation(provenance, reference_f02)
    if client is None:
        import httpx
        client = httpx.Client(timeout=20, headers={"User-Agent": "eidolon-d04/0.1 (lecture seule)"})
    maintenant = maintenant or (lambda: utc(datetime.now(timezone.utc)))
    params = {"q": url_exacte or domaine, "domain": domaine, "since": depuis, "until": jusqu_a,
              "limit": 100, "sort": "latest"}
    if url_exacte:
        params["url"] = url_exacte
    entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
    statut = {"statut": "ok", "pages": 0, "publications": 0, "hits_total_annonce": None, "tronque": False}
    curseur, essais = None, 0
    while statut["pages"] < pages_max:
        q = dict(params, **({"cursor": curseur} if curseur else {}))
        erreur = None
        try:
            r = client.get(f"{hote}/xrpc/app.bsky.feed.searchPosts", params=q, headers=entetes)
        except Exception as e:
            r, erreur = None, type(e).__name__
        if r is None or r.status_code == 429 or r.status_code >= 500:
            essais += 1
            if essais > 3:
                statut["statut"] = "interrompu:" + (erreur if r is None else f"http_{r.status_code}")
                break
            pause = 2.0 ** essais
            if r is not None and r.headers.get("Retry-After", "").isdigit():
                pause = min(float(r.headers["Retry-After"]), 60.0)
            attendre(pause)
            continue
        if r.status_code in (401, 403):
            statut["statut"] = "authentification_requise"
            break
        if r.status_code != 200:
            statut["statut"] = f"refuse:http_{r.status_code}"
            break
        essais = 0
        corps = r.json()
        statut["pages"] += 1
        statut["hits_total_annonce"] = corps.get("hitsTotal", statut["hits_total_annonce"])
        posts = corps.get("posts") or []
        vu_le = maintenant()
        for pv in posts:
            registre.traiter_post_view(pv, vu_le)
        statut["publications"] += len(posts)
        curseur = corps.get("cursor")
        if not posts or not curseur:
            break
    else:
        statut["tronque"] = True
    if statut["statut"] == "ok" and statut["publications"] == 0:
        statut["statut"] = "aucun_resultat"
    return statut


# --- journal, stockage, purge (F02, sections 4-5) -------------------------------------------------------------
def ligne_journal(*, debut: datetime, fin: datetime, mode: str, registre: Registre, watchlist: dict,
                  reference_f02: str | None, statuts=(), erreur: Exception | None = None) -> dict:
    """Aucun nom de domaine, aucun identifiant de compte : des volumes, des versions et une empreinte."""
    parts = registre.partages()
    obs = sorted(p["observe_le"] for p in parts if p["observe_le"])
    return {
        "run_id": uuid.uuid4().hex[:12], "tache": "D04", "source": f"bluesky:{mode}", "version_filtre": VERSION,
        "provenance": registre.provenance, "reference_f02": reference_f02,
        "debut_utc": utc(debut), "fin_utc": utc(fin), "duree_s": round((fin - debut).total_seconds(), 1),
        "statut": "erreur" if erreur else "ok", "erreur": type(erreur).__name__ if erreur else None,
        "declencheur": {"watchlist_empreinte": watchlist["empreinte"], "domaines": len(watchlist["domaines"]),
                        "origines": watchlist.get("volumes", {})},
        "fenetre_utc": {"de": obs[0], "a": obs[-1]} if obs else None,
        "volumes": dict(registre.bilan), "partages_conserves": len(parts),
        "comptes_distincts": len({p["compte"] for p in parts}),
        "recherches": [dict(s) for s in statuts],
        "conservation_jours": CONSERVATION_JOURS,
        "expiration_utc": utc(fin + timedelta(days=CONSERVATION_JOURS)), "purge": None,
        "limites": LIMITES,
    }


def ecrire_partages(partages: list[dict], dossier: Path, fin: datetime) -> Path:
    """Fichier daté par son expiration : `purger` le supprime sans avoir à le lire."""
    exp = (fin + timedelta(days=CONSERVATION_JOURS)).strftime("%Y%m%d")
    chemin = Path(dossier) / f"partages_{fin.strftime('%Y%m%dT%H%M%S')}_exp{exp}.jsonl.gz"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(chemin, "wt", encoding="utf-8") as f:
        for p in partages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    return chemin


def lire_partages(chemins) -> list[dict]:
    out = []
    for c in chemins:
        with gzip.open(c, "rt", encoding="utf-8") as f:
            out += [json.loads(l) for l in f if l.strip()]
    return out


def purger(dossier: Path, maintenant: datetime | None = None) -> list[str]:
    maintenant = maintenant or datetime.now(timezone.utc)
    supprimes = []
    for c in sorted(Path(dossier).glob("partages_*_exp*.jsonl.gz")):
        exp = c.name.rsplit("_exp", 1)[1][:8]
        if exp.isdigit() and exp < maintenant.strftime("%Y%m%d"):
            c.unlink()
            supprimes.append(c.name)
    return supprimes


def journaliser(ligne: dict, dossier: Path) -> Path:
    return ecrire(ligne, dossier)
