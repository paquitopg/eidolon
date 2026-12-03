"""E06 : lecture seule d'un instantané D02 fictif, sans collecte ni calcul."""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from eidolon import config

router = APIRouter()
MAX_OCTETS = 5 * 1024 * 1024
# Exemple fictif tout prêt (sites et textes inventés), servi quand aucun instantané n'a été calculé :
# l'onglet Coordination marche sans étape ni dépendance en plus. Généré depuis coordination_fictif.json.
EXEMPLE_FICTIF = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "demo" / "graphe_coordination_fictif.json"


def _lire(chemin):
    """Octets du fichier, None s'il n'existe pas ; 503 si illisible, 422 s'il est trop gros."""
    try:
        with chemin.open("rb") as f:
            brut = f.read(MAX_OCTETS + 1)
    except FileNotFoundError:
        return None
    except OSError:
        raise HTTPException(503, "Instantané de coordination inaccessible.")
    if len(brut) > MAX_OCTETS:
        raise HTTPException(422, "Instantané trop volumineux.")
    return brut


@router.get("/api/coordination")
def graphe():
    # Vrai instantané calculé (démo) s'il existe, sinon l'exemple fictif par défaut.
    brut = _lire(config.SORTIES / "coordination" / "graphe.json") or _lire(EXEMPLE_FICTIF)
    if brut is None:
        return {"statut": "non_disponible"}
    try:
        g = json.loads(brut)
        if not isinstance(g, dict) or g.get("provenance") != "fictif":
            raise ValueError()
        nodes, edges, communities = (g[k] for k in ("nodes", "edges", "communities"))
        if not all(isinstance(v, list) for v in (nodes, edges, communities)):
            raise ValueError()
        ids = {n["id"] for n in nodes}
        if len(ids) != len(nodes) or not all(isinstance(i, str) for i in ids):
            raise ValueError()
        if any(e["source"] not in ids or e["target"] not in ids for e in edges):
            raise ValueError()
        # Ne pas exposer les textes, URL ou événements bruts.
        return {"statut": g["statut"], "provenance": "fictif",
                "nodes": [{k: n.get(k) for k in ("id", "community", "statut")} for n in nodes],
                "edges": [{k: e.get(k) for k in ("source", "target", "weight", "contenus_synchronises",
                          "delai_moyen_secondes", "p_value_ajustee")} for e in edges],
                "communities": [{k: c.get(k) for k in ("id", "size", "densite", "poids_total")} for c in communities]}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(422, "Instantané D02 invalide ou non fictif.")
