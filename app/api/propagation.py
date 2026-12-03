"""E06 / D04 : lecture seule de l'instantané « propagation Bluesky », sans collecte ni calcul.

Sert `data/out/propagation/graphe_bluesky.json` (écrit par `scripts/propagation_bluesky.py demo`) s'il existe,
sinon l'exemple FICTIF versionné. Un instantané réel n'est jamais servi par défaut : il faut
EIDOLON_D04_AFFICHER_REEL=1 (après validation F02), et tous les comptes doivent être pseudonymisés.
Aucun texte de publication n'existe dans l'instantané ; on ne renvoie que les champs utiles à l'affichage.
"""
import json
import os
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
from eidolon import config

router = APIRouter()
MAX_OCTETS = 8 * 1024 * 1024
EXEMPLE_FICTIF = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "demo" / "propagation_bluesky_fictif.json"
_PSEUDO = re.compile(r"^ps_bluesky_[0-9a-f]{20}$")
CHAMPS_LIEN = ("source", "target", "weight", "poids_observe", "poids_nul", "contenus_synchronises",
               "delai_moyen_secondes", "delai_median_secondes", "p_value_ajustee", "urls_communes", "contenus_communs",
               "textes_identiques", "explication")


def _lire(chemin):
    try:
        with chemin.open("rb") as f:
            brut = f.read(MAX_OCTETS + 1)
    except FileNotFoundError:
        return None
    except OSError:
        raise HTTPException(503, "Instantané de propagation inaccessible.")
    if len(brut) > MAX_OCTETS:
        raise HTTPException(422, "Instantané trop volumineux.")
    return brut


def _fenetre(f, comptes):
    ids = {n["id"] for n in f["nodes"]}
    if not ids <= comptes or any(e["source"] not in ids or e["target"] not in ids for e in f["edges"]):
        raise ValueError()
    return {"lecture": f["lecture"], "statut": f["statut"], "paires_testees": f["paires_testees"],
            "config": f["config"],
            "nodes": [{k: n.get(k) for k in ("id", "community", "degre", "force", "intermediarite")} for n in f["nodes"]],
            "edges": [{k: e.get(k) for k in CHAMPS_LIEN} for e in f["edges"]],
            "communities": [{k: c.get(k) for k in ("id", "size", "densite", "poids_total", "liens_internes",
                                                    "urls_distinctes")} for c in f["communities"]]}


@router.get("/api/propagation")
def propagation():
    brut = _lire(config.SORTIES / "propagation" / "graphe_bluesky.json") or _lire(EXEMPLE_FICTIF)
    if brut is None:
        return {"statut": "non_disponible"}
    try:
        g = json.loads(brut)
        if not isinstance(g, dict) or g.get("type") != "propagation_bluesky":
            raise ValueError()
        prov = g.get("provenance")
        if prov != "fictif" and not (prov == "réel" and os.environ.get("EIDOLON_D04_AFFICHER_REEL") == "1"):
            raise ValueError()
        comptes = set(g["comptes"])
        if not all(isinstance(c, str) and _PSEUDO.match(c) for c in comptes):
            raise ValueError()
        return {"statut": "disponible", "provenance": prov, "version": g["version"],
                "horodatage": g["horodatage"], "parametres": g["parametres"],
                "fenetre_affichee": str(g["fenetre_affichee"]), "resume": g["resume"],
                "fenetres": {w: _fenetre(f, comptes) for w, f in g["fenetres"].items()},
                "watchlist": g["watchlist"], "biparti": g["biparti"], "contenus": g["contenus"],
                "chronologie": [{k: c.get(k) for k in ("compte", "domaine", "content_id", "publie_le", "observe_le",
                                                        "operation", "origine_url", "source", "type_partage", "t_affiche",
                                                        "date_exclue")}
                                for c in g["chronologie"]],
                "types_partage": g.get("types_partage", {}),
                "exclusions": g.get("exclusions", {}), "limites": g.get("limites", [])}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(422, "Instantané de propagation invalide, non pseudonymisé ou réel non autorisé.")
