"""E07 : bundle STIX 2.1 (domain-name, indicator, infrastructure, attack-pattern), importable
dans OpenCTI.

Périmètre : HORS MVP (P1). Lit des `Alert`, leur `Candidate` et les `Evidence` ; écrit un bundle
STIX. Aucune dépendance nouvelle : le format est un JSON documenté, pas besoin de la bibliothèque
`stix2` pour le produire (cohérent avec contract.py : bibliothèque standard).

Ce que le bundle porte, et ce qu'il ne porte jamais (CLAUDE.md : aucun verdict automatique) :
- un `indicator` par alerte, avec `x_opencti_score` = `indice_usurpation` (0 à 100) : une priorité
  d'examen, jamais un verdict. Pas de `indicator_types` (« malicious-activity »…) : ce serait un
  verdict automatique.
- un `domain-name` par candidat, et un `infrastructure` par groupe trouvé par l'indice infra (B03),
  relié aux domaines qu'il couvre par une relation `consists-of` — observé, pas « documenté » ni
  « inféré » (distinction que fera E05).
- un `attack-pattern` par technique DISARM de `export/disarm.csv` (E08), relié par une relation
  `indicates`, seulement pour les indices réellement **calculés** (jamais pour un indice absent,
  non calculé ou en erreur). Une technique potentiellement associée, jamais un comportement confirmé
  (arbitrage Kays/Chiara du 3/12 : une ressemblance ou une infrastructure partagée ne suffit pas à
  établir une manipulation).
- un marquage `x_eidolon_fictif: true` (et un préfixe « [FICTIF] » dans le nom) sur tout objet issu
  d'un enregistrement de provenance fictive : le marquage fictif ne se perd jamais, pour qu'un domaine
  inventé (démo T04) ne soit pas présenté comme réel une fois importé dans OpenCTI. Les textes narratifs
  (`description`) sont neutralisés comme à l'écran ; seuls `value`/`pattern` gardent le domaine réel.

Identifiants déterministes (même entrée → même id) : rejouer l'export ne duplique pas les objets
déjà importés dans OpenCTI (utile pour T04, la démo hors ligne).

    from eidolon.export.stix import construire_bundle
    bundle = construire_bundle(alertes, candidats, evidence)
"""
from __future__ import annotations

import csv
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from eidolon.contract import Alert, Candidate, Evidence, Statut

SPEC_VERSION = "2.1"
DISARM_CSV = Path(__file__).with_name("disarm.csv")
# Espace de noms fixe du projet (pas celui de la spec STIX, qui calcule l'id par propriété
# contributrice selon des règles propres à chaque type d'objet, plus complexes à reproduire ici).
_ESPACE_NOMS = uuid.UUID("c443e424-0e3c-4a0b-9e4b-9a0f6e2d8d8e")


def _id(type_stix: str, cle: str) -> str:
    return f"{type_stix}--{uuid.uuid5(_ESPACE_NOMS, f'{type_stix}:{cle}')}"


def _jour_en_instant(jour: str) -> str:
    """« 2026-11-30 » → « 2026-11-30T00:00:00.000Z ». Le contrat écrit ses dates sans milliseconde,
    mais la norme STIX 2.1 l'exige pour `created`/`modified` (vérifié par le validateur OASIS,
    stix2-validator : sans elle, chaque objet est en erreur de format, pas juste un avis)."""
    return f"{jour}T00:00:00.000Z"


def _est_fictif(*enregistrements) -> bool:
    """Vrai si l'un des enregistrements (candidat, alerte, evidence) est de provenance « fictif ».
    Même règle que l'interface (app/api/main.py) : le marquage fictif ne se perd jamais, y compris à
    l'export — un domaine inventé ne doit pas devenir indiscernable d'un vrai une fois dans OpenCTI."""
    return any(e is not None and e.provenance.nature == "fictif" for e in enregistrements)


def _neutraliser_texte(texte: str | None) -> str:
    """Neutralise les domaines dans un texte narratif (explication) : un point entre un mot et une
    lettre devient [.] (liberation[.]fr), jamais une décimale (0.88) ni une fin de phrase. Même règle
    que neutraliserTexte côté front (app/web/src/commun.jsx). Le `value`/`pattern` du domain-name garde
    volontairement le domaine réel (observable STIX légitime) ; seul le texte narratif est neutralisé."""
    return re.sub(r"([\w-])\.(?=[a-zA-Z])", r"\1[.]", texte or "")


def domain_name(valeur: str, fictif: bool = False) -> dict:
    """Objet observable (SCO) : un nom de domaine (domaine enregistrable, ou un nom d'hôte complet)."""
    obj = {"type": "domain-name", "spec_version": SPEC_VERSION, "id": _id("domain-name", valeur), "value": valeur}
    if fictif:
        obj["x_eidolon_fictif"] = True
    return obj


def indicator_depuis_alerte(alerte: Alert, candidat: Candidate) -> dict:
    """Objet (SDO) indicator : la piste, jamais un verdict. `pattern` cible le domaine du candidat."""
    instant = _jour_en_instant(alerte.jour_alerte)
    fictif = _est_fictif(alerte, candidat)
    nom = f"eidolon : {candidat.domaine_enregistrable}"
    obj = {
        "type": "indicator",
        "spec_version": SPEC_VERSION,
        "id": _id("indicator", alerte.id_alerte),
        "created": instant,
        "modified": instant,
        "name": f"[FICTIF] {nom}" if fictif else nom,
        "description": _neutraliser_texte(alerte.explication) or "Pas encore passé par le score.",
        "pattern": f"[domain-name:value = '{candidat.domaine_enregistrable}']",
        "pattern_type": "stix",
        "valid_from": instant,
        "revoked": False,
        "x_eidolon_alerte_levee": alerte.alerte,  # seuil franchi, pas « confirmé »
    }
    if fictif:
        obj["x_eidolon_fictif"] = True
    if alerte.indice_usurpation is not None:
        obj["x_opencti_score"] = round(alerte.indice_usurpation)
    return obj


def infrastructure_depuis_groupe(cle_groupe: str, membres: list[str], explication: str | None, instant: str,
                                 fictif: bool = False) -> dict:
    """Objet (SDO) infrastructure : un groupe trouvé par l'indice infra (B03), observé — jamais
    qualifié de malveillant ici (`infrastructure_types` volontairement absent)."""
    nom = f"Groupe d'infrastructure (B03) : {len(membres)} domaine(s)"
    obj = {
        "type": "infrastructure",
        "spec_version": SPEC_VERSION,
        "id": _id("infrastructure", cle_groupe),
        "created": instant,
        "modified": instant,
        "name": f"[FICTIF] {nom}" if fictif else nom,
        "description": _neutraliser_texte(explication) or "Infrastructure partagée détectée par l'indice infra.",
    }
    if fictif:
        obj["x_eidolon_fictif"] = True
    return obj


def charger_mapping_disarm(chemin: Path = DISARM_CSV) -> dict[str, list[tuple[str, str, str]]]:
    """E08 : par indice, les (technique_id, intitule, source) de `export/disarm.csv`. Un indice
    absent du fichier (ex. commune_presse, volontairement sans mapping : signal contextuel, pas
    une technique de manipulation) donne simplement une liste vide."""
    mapping: dict[str, list[tuple[str, str, str]]] = {}
    with open(chemin, encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f):
            mapping.setdefault(ligne["indice"], []).append((ligne["technique_id"], ligne["intitule"], ligne["source"]))
    return mapping


def attack_pattern(technique_id: str, intitule: str, source: str, instant: str) -> dict:
    """Objet (SDO) attack-pattern : une technique DISARM potentiellement associée (E08), jamais un
    comportement confirmé."""
    return {
        "type": "attack-pattern",
        "spec_version": SPEC_VERSION,
        "id": _id("attack-pattern", technique_id),
        "created": instant,
        "modified": instant,
        "name": intitule,
        "external_references": [{"source_name": "disarm", "external_id": technique_id, "description": source}],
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


def construire_bundle(alertes: list[Alert], candidats: dict[str, Candidate], evidence: dict[str, Evidence],
                      mapping_disarm: dict[str, list[tuple[str, str, str]]] | None = None) -> dict:
    """Un bundle STIX 2.1 pour les alertes données. `candidats` et `evidence` : par id (comme
    `Donnees.candidats`/`Donnees.evidence` de l'API, ou les dict construits depuis les fixtures).
    `mapping_disarm` : par défaut, `export/disarm.csv` (E08) ; passer un dict pour les tests."""
    if mapping_disarm is None:
        mapping_disarm = charger_mapping_disarm()
    objets: dict[str, dict] = {}  # par id : dédoublonne les domain-name, infrastructure et attack-pattern partagés
    # Relie chaque candidat au(x) groupe(s) d'infrastructure, et chaque indicator à ses attack-pattern,
    # une seule fois chacun (même si la même Evidence ou le même indice revient sur plusieurs alertes).
    relies: set[tuple[str, str]] = set()  # (id_source, id_cible) déjà reliés

    # Pré-passe : composantes connexes des domaines liés par l'indice infra (B03). `candidats_lies` est
    # asymétrique d'un membre à l'autre (chacun liste les autres, tronqué à MAX_LIES), donc un même groupe
    # connexe atteint par des membres différents produisait plusieurs objets infrastructure, chacun relié à
    # un seul domaine. L'union-find donne une clé de groupe stable : mêmes membres → même id STIX (pas de
    # doublon au rejeu dans OpenCTI), et un seul infrastructure relié à tous les domaines du groupe.
    parent: dict[str, str] = {}

    def racine(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def unir(a: str, b: str) -> None:
        ra, rb = racine(a), racine(b)
        if ra != rb:
            parent[ra] = rb

    for alerte in alertes:
        for id_ev in alerte.ids_evidence:
            ev = evidence.get(id_ev)
            if ev is not None and ev.statut == Statut.CALCULE.value and ev.indice == "infra":
                for lie in ev.candidats_lies:
                    unir(alerte.id_candidat, lie)

    membres_par_racine: dict[str, list[str]] = {}
    for membre in list(parent):
        membres_par_racine.setdefault(racine(membre), []).append(membre)
    for membres in membres_par_racine.values():
        membres.sort()

    def groupe_fictif(membres: list[str]) -> bool:
        # Un groupe est fictif dès qu'un de ses membres connus l'est : le marquage ne se perd jamais.
        return any(_est_fictif(candidats.get(m)) for m in membres)

    for alerte in alertes:
        candidat = candidats.get(alerte.id_candidat)
        if candidat is None:
            continue  # signalé ailleurs (API : _incoherences) ; l'export ignore ce qu'il ne peut pas décrire
        # Chaque objet est marqué fictif selon ce qu'il représente : le domain-name est l'observable
        # (le domaine du candidat), l'indicator est l'alerte (fictif si l'alerte ou son candidat l'est).
        dn = domain_name(candidat.domaine_enregistrable, fictif=_est_fictif(candidat))
        objets[dn["id"]] = dn

        indicateur = indicator_depuis_alerte(alerte, candidat)
        objets[indicateur["id"]] = indicateur
        instant = indicateur["created"]
        rel = relationship("based-on", indicateur["id"], dn["id"], instant)
        objets[rel["id"]] = rel

        for id_ev in alerte.ids_evidence:
            ev = evidence.get(id_ev)
            if ev is None or ev.statut != Statut.CALCULE.value:
                continue  # jamais de technique pour un indice absent, non calculé ou en erreur (E08)

            if ev.indice == "infra" and ev.candidats_lies:
                membres = membres_par_racine[racine(alerte.id_candidat)]
                cle_groupe = ":".join(membres)
                infra = infrastructure_depuis_groupe(cle_groupe, membres, ev.explication, instant,
                                                     fictif=groupe_fictif(membres))
                objets.setdefault(infra["id"], infra)  # 1er membre rencontré fixe l'explication ; même id ensuite
                if (infra["id"], dn["id"]) not in relies:
                    relies.add((infra["id"], dn["id"]))
                    rel_infra = relationship("consists-of", infra["id"], dn["id"], instant)
                    objets[rel_infra["id"]] = rel_infra

            for technique_id, intitule, source in mapping_disarm.get(ev.indice, []):
                ap = attack_pattern(technique_id, intitule, source, instant)
                objets[ap["id"]] = ap
                if (indicateur["id"], ap["id"]) not in relies:
                    relies.add((indicateur["id"], ap["id"]))
                    rel_ap = relationship("indicates", indicateur["id"], ap["id"], instant)
                    objets[rel_ap["id"]] = rel_ap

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
    if not bundle["objects"]:
        # Un bundle STIX 2.1 sans objet est invalide (le schéma OASIS exige au moins un objet) : plutôt
        # qu'écrire un fichier rejeté par OpenCTI, on s'arrête proprement.
        print(f"aucune alerte exploitable pour {a.jour} : rien à exporter (bundle vide non écrit)")
        return
    sortie = a.sortie or config.SORTIES / "stix" / f"{a.jour}.json"
    ecrire_bundle(bundle, sortie)
    print(f"{len(bundle['objects'])} objet(s) STIX → {sortie}")


if __name__ == "__main__":
    main()
