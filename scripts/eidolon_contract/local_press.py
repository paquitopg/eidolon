"""Adaptateur : indice « commune + presse » (cppap_lib.local_press_index) → Evidence du contrat.

Traduit la sortie de assess_domain sans modifier l'indice. L'appartenance à la CPPAP
(known_media_domain) n'est jamais recopiée : c'est de la vérité terrain, que le score ne doit pas lire.
"""
from __future__ import annotations

from cppap_lib.local_press_index import DISCLAIMER, assess_domain

from .model import Candidate, Evidence, Reason, Status, Strength

INDICATOR = "local_press"
_KEPT = ["registrable_domain", "label", "label_compact", "pattern", "place_match", "place_geo_ids",
         "place_geo_types", "place_n_entities", "place_is_current", "press_match", "coverage",
         "lexicon_version", "geo_version"]
_NOT_COMPUTED = {
    "unparseable": (Reason.ERROR, "Nom illisible : encodage IDNA impossible."),
    "no_registrable_domain": (Reason.MISSING_INPUT, "Pas de domaine enregistrable : suffixe public inconnu."),
}


def local_press_evidence(candidate: Candidate, hostname: str, resources, computed_at: str) -> Evidence:
    if hostname not in candidate.hostnames:
        raise ValueError(f"« {hostname} » n'est pas un nom d'hôte de {candidate.candidate_id}")
    r = assess_domain(hostname, resources)
    value = {k: r[k] for k in _KEPT}
    value["flags"] = [f for f in r["flags"] if f != "known_media_domain"]
    base = dict(evidence_id=f"ev:{INDICATOR}:{r['index_version']}:{hostname}", candidate_id=candidate.candidate_id,
                hostname=hostname, indicator=INDICATOR, indicator_version=r["index_version"],
                computed_at=computed_at, provenance=candidate.provenance, value=value)
    if not r["parse_ok"]:
        reason, sentence = _NOT_COMPUTED[r["flags"][0]]
        return Evidence(status=Status.NOT_COMPUTED, reason=reason, explanation=sentence, **base)
    if r["signal"]:
        return Evidence(status=Status.PRESENT, strength=r["signal_strength"],
                        explanation=f"{r['evidence']}. {DISCLAIMER}", **base)
    sentence = {
        "place_only": f"Lieu « {r['place_match']} » reconnu, sans mot de presse.",
        "press_only": f"Mot de presse « {r['press_match']} », sans nom de lieu.",
    }.get(r["pattern"], "Aucun nom de lieu ni mot de presse reconnu.")
    return Evidence(status=Status.ABSENT, strength=Strength.NONE, explanation=sentence, **base)
