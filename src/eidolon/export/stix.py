"""E07 : bundle STIX 2.1 (domain-name, indicator, infrastructure), importable dans OpenCTI.

Périmètre : HORS MVP (P1). Lit des `Alert`, leur `Candidate` et les `Evidence` de l'indice infra ;
écrit un bundle STIX. Aucune dépendance nouvelle : le format est un JSON documenté, pas besoin de
la bibliothèque `stix2` pour le produire (cohérent avec contract.py : bibliothèque standard).

Ce que le bundle porte, et ce qu'il ne porte jamais (CLAUDE.md : aucun verdict automatique) :
- un `indicator` par alerte, avec `x_opencti_score` = `indice_usurpation` (0 à 100) : une priorité
  d'examen, jamais un verdict. Pas de `indicator_types` (« malicious-activity »…) : ce serait un
  verdict automatique.
- un `domain-name` par candidat, et un `infrastructure` par groupe trouvé par l'indice infra (B03),
  relié aux domaines qu'il couvre par une relation `consists-of` — observé, pas « documenté » ni
  « inféré » (distinction que fera E05).
- `attack-pattern` (DISARM) : pas encore branché, en attente d'E08 (`export/disarm.csv`, vide pour
  l'instant). Rien à faire ici tant que cette table n'existe pas.

Identifiants déterministes (même entrée → même id) : rejouer l'export ne duplique pas les objets
déjà importés dans OpenCTI (utile pour T04, la démo hors ligne).

    from eidolon.export.stix import construire_bundle
    bundle = construire_bundle(alertes, candidats, evidence)
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from eidolon.contract import Alert, Candidate, Evidence, Statut

SPEC_VERSION = "2.1"
# Espace de noms fixe du projet (pas celui de la spec STIX, qui calcule l'id par propriété
# contributrice selon des règles propres à chaque type d'objet, plus complexes à reproduire ici).
_ESPACE_NOMS = uuid.UUID("c443e424-0e3c-4a0b-9e4b-9a0f6e2d8d8e")


def _id(type_stix: str, cle: str) -> str:
    return f"{type_stix}--{uuid.uuid5(_ESPACE_NOMS, f'{type_stix}:{cle}')}"


def _jour_en_instant(jour: str) -> str:
    """« 2026-11-30 » → « 2026-11-30T00:00:00Z » (même convention que les observations du contrat)."""
    return f"{jour}T00:00:00Z"


def domain_name(valeur: str) -> dict:
    """Objet observable (SCO) : un nom de domaine (domaine enregistrable, ou un nom d'hôte complet)."""
    return {"type": "domain-name", "spec_version": SPEC_VERSION, "id": _id("domain-name", valeur), "value": valeur}


def indicator_depuis_alerte(alerte: Alert, candidat: Candidate) -> dict:
    """Objet (SDO) indicator : la piste, jamais un verdict. `pattern` cible le domaine du candidat."""
    instant = _jour_en_instant(alerte.jour_alerte)
    obj = {
        "type": "indicator",
        "spec_version": SPEC_VERSION,
        "id": _id("indicator", alerte.id_alerte),
        "created": instant,
        "modified": instant,
        "name": f"eidolon : {candidat.domaine_enregistrable}",
        "description": alerte.explication or "Pas encore passé par le score.",
        "pattern": f"[domain-name:value = '{candidat.domaine_enregistrable}']",
        "pattern_type": "stix",
        "valid_from": instant,
        "revoked": False,
        "x_eidolon_alerte_levee": alerte.alerte,  # seuil franchi, pas « confirmé »
    }
    if alerte.indice_usurpation is not None:
        obj["x_opencti_score"] = round(alerte.indice_usurpation)
    return obj


def infrastructure_depuis_groupe(cle_groupe: str, membres: list[str], explication: str | None, instant: str) -> dict:
    """Objet (SDO) infrastructure : un groupe trouvé par l'indice infra (B03), observé — jamais
    qualifié de malveillant ici (`infrastructure_types` volontairement absent)."""
    return {
        "type": "infrastructure",
        "spec_version": SPEC_VERSION,
        "id": _id("infrastructure", cle_groupe),
        "created": instant,
        "modified": instant,
        "name": f"Groupe d'infrastructure (B03) : {len(membres)} domaine(s)",
        "description": explication or "Infrastructure partagée détectée par l'indice infra.",
    }


def relationship(type_relation: str, id_source: str, id_cible: str, instant: str) -> dict:
    return {
        "type": "relationship",
        "spec_version": SPEC_VERSION,
        "id": _id("relationship", f"{type_relation}:{id_source}:{id_cible}"),
        "created": instant,
        "modified": instant,
        "relationship_type": type_relation,
        "source_ref": id_source,
        "target_ref": id_cible,
    }


def construire_bundle(alertes: list[Alert], candidats: dict[str, Candidate], evidence: dict[str, Evidence]) -> dict:
    """Un bundle STIX 2.1 pour les alertes données. `candidats` et `evidence` : par id (comme
    `Donnees.candidats`/`Donnees.evidence` de l'API, ou les dict construits depuis les fixtures)."""
    objets: dict[str, dict] = {}  # par id : dédoublonne les domain-name et infrastructure partagés
    # Relie chaque candidat au(x) groupe(s) d'infrastructure dont il fait partie, une seule fois
    # chacun (même si plusieurs Evidence du même groupe apparaissent sur plusieurs alertes).
    relies: set[tuple[str, str]] = set()  # (id_infra, id_domain_name) déjà reliés

    for alerte in alertes:
        candidat = candidats.get(alerte.id_candidat)
        if candidat is None:
            continue  # signalé ailleurs (API : _incoherences) ; l'export ignore ce qu'il ne peut pas décrire
        dn = domain_name(candidat.domaine_enregistrable)
        objets[dn["id"]] = dn

        indicateur = indicator_depuis_alerte(alerte, candidat)
        objets[indicateur["id"]] = indicateur
        instant = indicateur["created"]
        rel = relationship("based-on", indicateur["id"], dn["id"], instant)
        objets[rel["id"]] = rel

        for id_ev in alerte.ids_evidence:
            ev = evidence.get(id_ev)
            if ev is None or ev.indice != "infra" or ev.statut != Statut.CALCULE.value or not ev.candidats_lies:
                continue
            groupe = frozenset([alerte.id_candidat, *ev.candidats_lies])
            cle_groupe = ":".join(sorted(groupe))
            infra = infrastructure_depuis_groupe(cle_groupe, sorted(groupe), ev.explication, instant)
            objets[infra["id"]] = infra  # même clé de groupe -> même id : écrase sans dupliquer
            if (infra["id"], dn["id"]) not in relies:
                relies.add((infra["id"], dn["id"]))
                rel_infra = relationship("consists-of", infra["id"], dn["id"], instant)
                objets[rel_infra["id"]] = rel_infra

    return {"type": "bundle", "id": f"bundle--{uuid.uuid4()}", "objects": list(objets.values())}


def ecrire_bundle(bundle: dict, chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None) -> None:
    import argparse

    from eidolon import config
    from eidolon.contract import lire_jsonl

    ap = argparse.ArgumentParser(prog="python -m eidolon.export.stix",
                                 description="E07 : bundle STIX 2.1 à partir d'un jour de data/out/")
    ap.add_argument("--jour", required=True, metavar="AAAA-MM-JJ", help="fichier AAAA-MM-JJ.jsonl.gz de data/out/")
    ap.add_argument("--sortie", type=Path, default=None, help="défaut : data/out/stix/<jour>.json")
    a = ap.parse_args(argv)

    alertes = lire_jsonl(config.SORTIES_ALERTES / f"{a.jour}.jsonl.gz", Alert)
    candidats = {c.id_candidat: c for c in lire_jsonl(config.SORTIES_CANDIDATS / f"{a.jour}.jsonl.gz", Candidate)}
    evidence = {e.id_evidence: e for e in lire_jsonl(config.SORTIES_EVIDENCE / f"{a.jour}.jsonl.gz", Evidence)}
    bundle = construire_bundle(alertes, candidats, evidence)
    sortie = a.sortie or config.SORTIES / "stix" / f"{a.jour}.json"
    ecrire_bundle(bundle, sortie)
    print(f"{len(bundle['objects'])} objet(s) STIX → {sortie}")


if __name__ == "__main__":
    main()
