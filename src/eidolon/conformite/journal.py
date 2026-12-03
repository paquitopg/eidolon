"""D03 : journal des passages de la chaîne (schéma minimal de F02, docs/conformite-cnil.md, section 5).

Une ligne JSON par passage dans <sortie>/journal.jsonl, ajoutée à la suite :
    run_id, debut_utc, fin_utc, statut (ok | erreur), erreur, declencheur, sources (fichier, taille, empreinte),
    fenetre_utc (plus ancienne et plus récente observation), volumes (noms reçus, rejetés par raison, écartés,
    candidats retenus, Evidence par indice et statut, alertes), versions (contrat, score, indices), expiration_utc,
    purge.

Règle F02 : aucun texte de publication ni identifiant de personne. Le journal ne contient donc AUCUN nom de
domaine : seulement des noms de fichiers, des comptes et des versions.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

CONSERVATION_JOURS = 30  # plafond F02 pour les candidats et preuves (section 4) : date d'expiration du lot

# Un message d'erreur (validation du contrat, panne d'un indice) peut contenir un nom de domaine
# (« id_candidat : attendu « cand:exemple.fr » »). Le journal est conservé 30 jours justement parce
# qu'il n'en contient AUCUN (F02) : on masque tout ce qui ressemble à un domaine. Sur-redaction assumée
# (mieux vaut masquer un nom de fichier qu'un domaine fuie).
_DOMAINE = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.I)


def _sans_domaine(texte: str) -> str:
    return _DOMAINE.sub("<domaine>", texte)


def _utc(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _source(chemin) -> dict:
    p = Path(chemin)
    try:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for bloc in iter(lambda: f.read(1 << 20), b""):
                h.update(bloc)
        return {"fichier": p.name, "dossier": p.parent.name, "octets": p.stat().st_size, "sha256": h.hexdigest()[:16]}
    except OSError:
        return {"fichier": p.name, "dossier": p.parent.name, "octets": None, "sha256": None}


def entree(debut: datetime, fin: datetime, declencheur: str, sources, resultat=None, erreur: Exception | None = None,
           sortie: Path | None = None) -> dict:
    """Ligne de journal d'un passage (réussi : `resultat` ; échoué : `erreur`)."""
    e = {
        "run_id": uuid.uuid4().hex[:12], "debut_utc": _utc(debut), "fin_utc": _utc(fin),
        "duree_s": round((fin - debut).total_seconds(), 1),
        "statut": "erreur" if erreur else "ok",
        "erreur": _sans_domaine(f"{type(erreur).__name__} : {erreur}")[:300] if erreur else None,
        "declencheur": declencheur, "sources": [_source(s) for s in sources],
        "sortie": str(sortie) if sortie else None,
        "expiration_utc": _utc(fin + timedelta(days=CONSERVATION_JOURS)), "purge": None,
    }
    if resultat is not None:
        b = resultat.bilan
        obs = [o.observe_le for c in resultat.candidats for o in c.observations]
        e["fenetre_utc"] = {"de": min(obs), "a": max(obs)} if obs else None
        e["volumes"] = {
            "noms_recus": b.get("vues"),
            "rejets": {k: v for k, v in b.items() if isinstance(k, str) and k.startswith(("rejet", "doublon"))},
            "ecartes_officiels": b.get("écarté : domaine officiel", 0),
            "candidats": len(resultat.candidats),
            "retenus_pour_indices_couteux": b.get("retenus"),
            "evidence": {f"{i} : {s}": n for (i, s), n in sorted(Counter((e.indice, str(e.statut)) for e in resultat.evidences).items())},
            "alertes": len(resultat.alertes),
            "alertes_levees": sum(a.alerte for a in resultat.alertes),
        }
        versions = {"contrat": resultat.candidats[0].version_contrat if resultat.candidats else None}
        if resultat.alertes:
            versions.update(resultat.alertes[0].versions)
        e["versions"] = versions
        e["avertissements"] = [_sans_domaine(str(a)) for a in b.get("avertissements", [])]
    return e


def ecrire(ligne: dict, sortie: Path) -> Path:
    chemin = Path(sortie) / "journal.jsonl"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False, default=str) + "\n")
    return chemin


def maintenant() -> datetime:
    return datetime.now(timezone.utc)
