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
    # Écoute réelle du 3/12 : 16 coupures « keepalive ping timeout » en 15 min avec le délai par défaut (20 s) ;
    # le flux (~230 messages/s) retarde la réponse au ping. Tolérance relevée ; la reprise par curseur reste en place.
    return connect(url, subprotocols=["xrpc.v1.json"], open_timeout=15, close_timeout=5, max_size=2 ** 21,
                   ping_interval=30, ping_timeout=90)


def ecouter(registre: Registre, *, provenance: str, reference_f02: str | None, base: str = JETSTREAM_V2,
            duree_max_s: float = 600, max_messages: int = 5_000_000, reconnexions_max: int = 20,
            connecter=None, attendre=time.sleep, horloge=time.monotonic, rappel=None, intervalle_s: float = 5.0) -> Registre:
    """Écoute bornée du flux public. `connecter(url)` renvoie un itérable de messages (injectable en test).

    `rappel(registre, etat)` (mode « en direct ») est appelé toutes les `intervalle_s` secondes pendant l'écoute et
    les reconnexions, puis une dernière fois avec `etat="terminee"` : il écrit des instantanés intermédiaires sans
    interrompre la collecte. Le registre (dédoublonnage, suppressions, curseur) est le même d'un appel à l'autre.
    """
    verifier_autorisation(provenance, reference_f02)
    connecter = connecter or _connecter_websocket
    fin = horloge() + duree_max_s
    prochain = [horloge() + intervalle_s]

    def tic(etat="active"):
        if rappel and horloge() >= prochain[0]:
            rappel(registre, etat)
            prochain[0] = horloge() + intervalle_s

    essais, attente = 0, 1.0
    while horloge() < fin and registre.bilan["messages_recus"] < max_messages:
        try:
            with connecter(url_jetstream(base, registre.curseur)) as flux:
                essais, attente = 0, 1.0
                for brut in flux:
                    registre.traiter_brut(brut)
                    tic()
                    if horloge() >= fin or registre.bilan["messages_recus"] >= max_messages:
                        break
                else:
                    registre.bilan["fermeture_serveur"] += 1
                if horloge() >= fin or registre.bilan["messages_recus"] >= max_messages:
                    break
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
        tic("reconnexion")
        attendre(attente)
        attente = min(attente * 2, 30.0)
    if rappel:
        rappel(registre, "terminee")
    return registre


# --- searchPosts ----------------------------------------------------------------------------------------------
def termes_recherche(domaine: str) -> list[str]:
    """Termes `q` envoyés avec le filtre `domain`, fixés a priori.

    Mesure du 3/12/2026 : `q=<domaine>` ne renvoie que les publications dont le TEXTE contient le domaine ; les
    publications où le lien n'est que dans une facette ou un embed ne sortent qu'avec un autre terme (`q=news`
    a ajouté 16 publications à 80 pour un domaine Portal Kombat). On interroge donc le domaine et chaque mot de
    son étiquette (≥ 3 lettres, hors suffixe public), puis on réunit (dédoublonnage par publication).
    """
    etiquette = domaine.split(".")[0]
    mots = [m for m in etiquette.split("-") if len(m) >= 3 and m.isalpha()]
    return list(dict.fromkeys([domaine, *mots]))


def rechercher(registre: Registre, domaine: str, *, depuis: str, jusqu_a: str, provenance: str,
               reference_f02: str | None, client=None, hote: str = APPVIEW, url_exacte: str | None = None,
               termes: list[str] | None = None, pages_max: int = 10, jeton: str | None = None,
               pause_s: float = 0.0, attendre=time.sleep, maintenant=None) -> dict:
    """Recherche historique d'un domaine (ou d'une URL exacte), un ou plusieurs termes `q`.

    Retourne un statut sans nom de domaine. Un refus (401/403) n'est jamais contourné : en page 1 →
    `authentification_requise` ; sur une page suivante (curseur refusé sans authentification, constaté le 3/12)
    → `pagination_refusee` et `tronque=True`.
    """
    verifier_autorisation(provenance, reference_f02)
    if client is None:
        import httpx
        client = httpx.Client(timeout=20, headers={"User-Agent": "eidolon-d04/0.1 (lecture seule)"})
    maintenant = maintenant or (lambda: utc(datetime.now(timezone.utc)))
    termes = [url_exacte] if url_exacte else (termes or [domaine])
    entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
    statut = {"statut": "ok", "pages": 0, "publications": 0, "hits_total_annonce": None, "tronque": False,
              "termes": len(termes), "refus": 0}
    for terme in termes:
        params = {"q": terme, "domain": domaine, "since": depuis, "until": jusqu_a, "limit": 100, "sort": "latest"}
        if url_exacte:
            params["url"] = url_exacte
        curseur, essais, page = None, 0, 0
        while page < pages_max:
            q = dict(params, **({"cursor": curseur} if curseur else {}))
            erreur = None
            try:
                r = client.get(f"{hote}/xrpc/app.bsky.feed.searchPosts", params=q, headers=entetes)
            except Exception as e:
                r, erreur = None, type(e).__name__
                if erreur in ("PlafondAtteint", "SessionInvalide", "MethodeInterdite"):
                    statut["statut"] = "interrompu:" + erreur   # arrêt net : ni nouvel essai, ni contournement
                    statut["tronque"] = True
                    break
            if pause_s:
                attendre(pause_s)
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
                statut["refus"] += 1
                if page == 0:
                    statut["statut"] = "authentification_requise"
                else:
                    statut["tronque"] = True
                    if statut["statut"] == "ok":
                        statut["statut"] = "pagination_refusee"
                break
            if r.status_code != 200:
                statut["statut"] = f"refuse:http_{r.status_code}"
                break
            essais = 0
            corps = r.json()
            page += 1
            statut["pages"] += 1
            if terme == termes[0]:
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
        if statut["statut"] == "authentification_requise" or statut["statut"].startswith("interrompu"):
            break
    if statut["statut"] == "ok" and statut["publications"] == 0:
        statut["statut"] = "aucun_resultat"
    return statut


# --- journal, stockage, purge (F02, sections 4-5) -------------------------------------------------------------
def expiration(fin: datetime, plafond: datetime | None = None) -> datetime:
    """Date de purge : CONSERVATION_JOURS après la collecte, ou plus tôt si F02 a fixé un plafond (fin du hackathon)."""
    e = fin + timedelta(days=CONSERVATION_JOURS)
    return min(e, plafond) if plafond else e


def ligne_journal(*, debut: datetime, fin: datetime, mode: str, registre: Registre, watchlist: dict,
                  reference_f02: str | None, statuts=(), erreur: Exception | None = None,
                  plafond: datetime | None = None, jeu: str | None = None) -> dict:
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
        "recherches": _resume_statuts(statuts),
        "jeu": jeu, "conservation_jours": CONSERVATION_JOURS,
        "plafond_conservation_utc": utc(plafond) if plafond else None,
        "expiration_utc": utc(expiration(fin, plafond)), "purge": None,
        "limites": LIMITES,
    }


def _resume_statuts(statuts) -> dict:
    """Agrégat des recherches pour le journal (aucun domaine)."""
    from collections import Counter
    statuts = list(statuts)
    return {"domaines": sum(1 for s in statuts if s.get("etape") != "url"),
            "recherches_url": sum(1 for s in statuts if s.get("etape") == "url"),
            "statuts": dict(Counter(s["statut"] for s in statuts)),
            "requetes_pages": sum(s["pages"] for s in statuts), "publications": sum(s["publications"] for s in statuts),
            "tronques": sum(bool(s["tronque"]) for s in statuts), "refus": sum(s.get("refus", 0) for s in statuts)}


def ecrire_atomique(chemin: Path, texte: str) -> None:
    """Écrit puis renomme : un lecteur (l'API) voit l'ancien fichier ou le nouveau, jamais un fichier incomplet."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(f".{chemin.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texte)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, chemin)


def ecrire_partages(partages: list[dict], dossier: Path, fin: datetime, plafond: datetime | None = None) -> Path:
    """Fichier daté par son expiration : `purger` le supprime sans avoir à le lire."""
    exp = expiration(fin, plafond).strftime("%Y%m%d%H%M")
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
    """Supprime, dans tout le dossier, les partages expirés ET les graphes dérivés expirés (`expiration_utc`)."""
    maintenant = maintenant or datetime.now(timezone.utc)
    supprimes = []
    for c in sorted(Path(dossier).rglob("partages_*_exp*.jsonl.gz")):
        exp = c.name.rsplit("_exp", 1)[1].split(".")[0]
        fmt = "%Y%m%d%H%M" if len(exp) == 12 else "%Y%m%d"
        try:
            limite = datetime.strptime(exp, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if len(exp) == 8:
            limite += timedelta(days=1)  # ancien format : expire à la fin du jour indiqué
        if limite <= maintenant:
            c.unlink()
            supprimes.append(c.name)
    for c in sorted(Path(dossier).rglob("*.json")):
        try:
            with open(c, encoding="utf-8") as f:
                tete = f.read(4096)
            if '"type": "propagation_bluesky"' not in tete and '"type":"propagation_bluesky"' not in tete:
                continue
            exp = json.loads(Path(c).read_text(encoding="utf-8")).get("expiration_utc")
        except (OSError, ValueError):
            continue
        if exp and datetime.fromisoformat(exp.replace("Z", "+00:00")) <= maintenant:
            c.unlink()
            supprimes.append(c.name)
    return supprimes


def journaliser(ligne: dict, dossier: Path) -> Path:
    return ecrire(ligne, dossier)
