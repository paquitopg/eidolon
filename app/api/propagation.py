"""E06 / D04 : lecture seule des instantanés « propagation Bluesky », sans collecte ni calcul.

Deux natures de jeux, jamais mélangées et toujours choisies explicitement :
- `demo` : démonstration FICTIVE (`<dossier>/graphe_bluesky.json` écrit par `propagation_bluesky.py demo`, sinon
  l'exemple versionné `tests/fixtures/demo/propagation_bluesky_fictif.json`) ;
- jeux RÉELS : `<dossier>/reel/<jeu>/graphe.json` (écrits par `propagation_bluesky.py reel` / `jetstream-reel`).
  Servis seulement si `EIDOLON_D04_AFFICHER_REEL=1` (après validation F02), non expirés (`expiration_utc`,
  purge F02) et entièrement pseudonymisés. Un jeu réel absent, expiré ou non autorisé renvoie une erreur
  explicite : JAMAIS de repli vers les données fictives.

<dossier> = `EIDOLON_D04_DOSSIER` (dossier local restreint) ou, par défaut, `<sorties>/propagation`.
Taille : fichier lu ≤ 8 Mo (inchangé) ; réponse limitée à UNE fenêtre, chronologie et contenus communs plafonnés.
"""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from eidolon import config

router = APIRouter()
MAX_OCTETS = 8 * 1024 * 1024
MAX_CHRONOLOGIE = 4000
MAX_CONTENUS_PAR_LIEN = 60
EXEMPLE_FICTIF = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "demo" / "propagation_bluesky_fictif.json"
_PSEUDO = re.compile(r"^ps_bluesky_[0-9a-f]{20}$")
_JEU = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_BRUT = re.compile(r"did:(plc|web):|at://", re.I)
CHAMPS_LIEN = ("source", "target", "weight", "poids_observe", "poids_nul", "contenus_synchronises",
               "delai_moyen_secondes", "delai_median_secondes", "p_value_ajustee", "urls_communes",
               "textes_identiques", "explication")


def dossier() -> Path:
    return Path(os.environ.get("EIDOLON_D04_DOSSIER") or config.SORTIES / "propagation")


def reel_autorise() -> bool:
    return os.environ.get("EIDOLON_D04_AFFICHER_REEL") == "1"


def _lire(chemin):
    try:
        with chemin.open("rb") as f:
            brut = f.read(MAX_OCTETS + 1)
    except FileNotFoundError:
        return None
    except OSError:
        raise HTTPException(503, "Instantané de propagation inaccessible.")
    if len(brut) > MAX_OCTETS:
        raise HTTPException(422, "Instantané trop volumineux (> 8 Mo) : réduire le jeu, la limite n'est pas relevée.")
    return brut


def _expire(g) -> bool:
    e = g.get("expiration_utc")
    return bool(e) and datetime.fromisoformat(e.replace("Z", "+00:00")) <= datetime.now(timezone.utc)


LIVE_FICTIF = "demo-live"
DELAI_INTERRUPTION_S = 30   # sans actualisation depuis 30 s alors que l'écoute se dit active → « interrompue »


def _dossier_jeu(jeu: str) -> Path:
    return dossier() / "live_fictif" if jeu == LIVE_FICTIF else dossier() / "reel" / jeu


def _charger(jeu: str) -> dict:
    if jeu == LIVE_FICTIF:
        brut = _lire(_dossier_jeu(jeu) / "graphe.json")
        if brut is None:
            raise HTTPException(404, "Rejeu fictif en direct non lancé (propagation_bluesky.py live-fictif).")
        g = json.loads(brut)
        if g.get("provenance") != "fictif":
            raise HTTPException(422, "Le rejeu de démonstration doit être fictif.")
        return g
    if jeu == "demo":
        brut = _lire(dossier() / "graphe_bluesky.json") or _lire(EXEMPLE_FICTIF)
        if brut is None:
            raise HTTPException(404, "Démonstration fictive absente.")
        g = json.loads(brut)
        if g.get("provenance") != "fictif":
            raise HTTPException(422, "La démonstration doit être fictive.")
        return g
    if not _JEU.match(jeu):
        raise HTTPException(400, "Identifiant de jeu invalide.")
    if not reel_autorise():
        raise HTTPException(403, "Données réelles non autorisées sur ce serveur (EIDOLON_D04_AFFICHER_REEL=1 après F02).")
    brut = _lire(dossier() / "reel" / jeu / "graphe.json")
    if brut is None:
        raise HTTPException(404, f"Jeu réel « {jeu} » introuvable (aucune donnée fictive n'est servie à la place).")
    g = json.loads(brut)
    if g.get("provenance") != "réel":
        raise HTTPException(422, "Un jeu réel doit avoir la provenance « réel ».")
    if _expire(g):
        raise HTTPException(410, f"Jeu réel « {jeu} » expiré (conservation F02 dépassée) : à purger.")
    return g


def _indicateurs(g) -> dict:
    c = (g.get("jeu") or {}).get("collecte") or {}
    r = c.get("recherches") or {}
    w = str(g["fenetre_affichee"])
    return {"jeu": (g.get("jeu") or {}).get("id"), "publications": r.get("publications"),
            "partages": len(g["chronologie"]), "comptes": len(g["comptes"]), "url": len(g["contenus"]),
            "domaines_avec_partage": c.get("domaines_avec_partage"), "pages": r.get("requetes_pages"),
            "tronques": r.get("tronques"),
            "fenetres": {k: v for k, v in g["resume"].items()}, "fenetre_principale": w}


def _comparaison(g):
    ref = ((g.get("jeu") or {}).get("authentification") or {}).get("reference")
    if not ref or not _JEU.match(ref):
        return None
    brut = _lire(dossier() / "reel" / ref / "graphe.json")
    if brut is None:
        return None
    r = json.loads(brut)
    if r.get("provenance") != "réel" or _expire(r):
        return None
    return {"reference": _indicateurs(r), "actuel": _indicateurs(g)}


@router.get("/api/propagation/jeux")
def jeux():
    out = [{"id": "demo", "titre": "Démonstration fictive (scénario inventé)", "nature": "fictif"}]
    if (_dossier_jeu(LIVE_FICTIF) / "graphe.json").is_file():
        out.append({"id": LIVE_FICTIF, "titre": "Jetstream — En direct · rejeu FICTIF", "nature": "fictif", "live": True})
    if reel_autorise():
        racine = dossier() / "reel"
        for d in sorted(racine.iterdir()) if racine.is_dir() else []:
            f = d / "graphe.json"
            if not (f.is_file() and _JEU.match(d.name)) or f.stat().st_size > MAX_OCTETS:
                continue
            try:
                g = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if g.get("provenance") == "réel" and not _expire(g):
                j = g.get("jeu", {})
                out.append({"id": d.name, "titre": j.get("titre", d.name), "nature": "réel", "famille": j.get("famille"),
                            "mode": j.get("mode"), "expiration_utc": g.get("expiration_utc"),
                            "live": (d / "etat.json").is_file()})
    return {"jeux": out, "reel_autorise": reel_autorise()}


def _filtrer_domaine(g, f, domaine):
    comptes = {l["compte"] for l in g["biparti"]["liens"] if l["domaine"] == domaine}
    edges = [e for e in f["edges"] if any(c["domaine"] == domaine for c in e.get("contenus_communs", []))]
    garder = {x for e in edges for x in (e["source"], e["target"])} | comptes
    return comptes, edges, garder


@router.get("/api/propagation")
def propagation(jeu: str = "demo", fenetre: str | None = None, domaine: str | None = None):
    g = _charger(jeu)
    try:
        comptes = set(g["comptes"])
        if not all(isinstance(c, str) and _PSEUDO.match(c) for c in comptes):
            raise ValueError("compte non pseudonymisé")
        fenetre = fenetre or str(g["fenetre_affichee"])
        if fenetre not in g["fenetres"]:
            raise HTTPException(400, f"Fenêtre inconnue : {fenetre}")
        f = g["fenetres"][fenetre]
        if domaine and domaine not in g["biparti"]["domaines"]:
            raise HTTPException(400, "Domaine absent de ce jeu.")
        edges, nodes = f["edges"], f["nodes"]
        biparti, chrono = g["biparti"]["liens"], g["chronologie"]
        if domaine:
            cpt, edges, garder = _filtrer_domaine(g, f, domaine)
            nodes = [n for n in nodes if n["id"] in garder]
            biparti = [l for l in biparti if l["domaine"] == domaine]
            chrono = [c for c in chrono if c["domaine"] == domaine]
        ids = {n["id"] for n in nodes}
        if not ids <= comptes or any(e["source"] not in comptes or e["target"] not in comptes for e in edges):
            raise ValueError("lien vers un compte inconnu")
        if not {c["compte"] for c in chrono} <= comptes or not {l["compte"] for l in biparti} <= comptes:
            raise ValueError("compte inconnu")
        rep = {
            "statut": "disponible", "jeu": jeu, "provenance": g["provenance"], "infos_jeu": g.get("jeu", {}),
            "expiration_utc": g.get("expiration_utc"), "version": g["version"], "horodatage": g["horodatage"],
            "parametres": g["parametres"], "fenetre_principale": str(g["fenetre_affichee"]), "fenetre": fenetre,
            "resume": g["resume"], "domaine_filtre": domaine,
            "graphe": {"lecture": f["lecture"], "statut": f["statut"], "paires_testees": f["paires_testees"],
                       "config": f["config"],
                       "nodes": [{k: n.get(k) for k in ("id", "community", "degre", "force", "intermediarite")} for n in nodes],
                       "edges": [{**{k: e.get(k) for k in CHAMPS_LIEN},
                                  "contenus_communs": e.get("contenus_communs", [])[:MAX_CONTENUS_PAR_LIEN]} for e in edges],
                       "communities": [{k: c.get(k) for k in ("id", "size", "densite", "poids_total", "liens_internes",
                                                               "urls_distinctes")} for c in f["communities"]]},
            "watchlist": g["watchlist"],
            "biparti": {"comptes": sorted({l["compte"] for l in biparti}), "domaines": [domaine] if domaine else g["biparti"]["domaines"],
                        "liens": biparti},
            "domaines": g["biparti"]["domaines"],
            "contenus": {c: v for c, v in g["contenus"].items() if not domaine or v["domaine"] == domaine},
            "chronologie": [{k: c.get(k) for k in ("compte", "domaine", "content_id", "publie_le", "observe_le", "operation",
                                                    "origine_url", "source", "type_partage", "t_affiche", "date_exclue")}
                            for c in chrono[:MAX_CHRONOLOGIE]],
            "chronologie_total": len(chrono), "chronologie_tronquee": len(chrono) > MAX_CHRONOLOGIE,
            "comptes_total": len(comptes), "types_partage": g.get("types_partage", {}),
            "exclusions": g.get("exclusions", {}), "bilan_collecte": g.get("bilan_collecte", {}),
            "limites": g.get("limites", []),
            "comparaison": _comparaison(g) if g["provenance"] == "réel" else None,
        }
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(422, "Instantané de propagation invalide ou non pseudonymisé.")
    if _BRUT.search(json.dumps(rep, ensure_ascii=False)):  # dernier garde-fou : aucun DID ni URI at:// brut
        raise HTTPException(422, "Identifiant brut détecté : instantané refusé.")
    return rep


@router.get("/api/propagation/live")
def live(jeu: str):
    """État d'une écoute en direct (lecture seule ; l'API ne démarre JAMAIS de collecte)."""
    if jeu != LIVE_FICTIF:
        if not _JEU.match(jeu):
            raise HTTPException(400, "Identifiant de jeu invalide.")
        if not reel_autorise():
            raise HTTPException(403, "Données réelles non autorisées sur ce serveur.")
    brut = _lire(_dossier_jeu(jeu) / "etat.json")
    if brut is None:
        raise HTTPException(404, f"Aucune écoute en direct pour « {jeu} ».")
    try:
        e = json.loads(brut)
        attendu = "fictif" if jeu == LIVE_FICTIF else "réel"
        if e.get("provenance") != attendu:
            raise ValueError()
        exp = e.get("expiration_utc")
        if exp and datetime.fromisoformat(exp.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
            raise HTTPException(410, "Écoute expirée (purge F02).")
        maj = datetime.fromisoformat(e["maj_utc"].replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - maj).total_seconds()
        statut = e["statut"]
        if statut in ("active", "reconnexion") and age > DELAI_INTERRUPTION_S:
            statut = "interrompue"
        champs = ("provenance", "jeu", "debut_utc", "maj_utc", "duree_s", "messages_recus", "debit_moyen_msg_s",
                  "hors_perimetre", "partages", "partages_d02", "comptes", "domaines", "reconnexions", "doublons",
                  "suppressions", "expiration_utc", "intervalle_graphe_s", "coordination_calculee_utc", "recalculs_d02")
        return {"statut": statut, "statut_collecteur": e["statut"], "age_s": round(age, 1), **{k: e.get(k) for k in champs}}
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "État d'écoute invalide.")
