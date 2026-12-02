"""B02 : commune + mot de presse.

Périmètre : MVP (P0).

Adaptateur de cppap_lib.local_press_index.assess_domain → Evidence, sans modifier l'indice.
L'appartenance à la CPPAP (known_media_domain) n'est jamais recopiée, ni comme champ ni comme
drapeau : c'est de la vérité terrain, que le score ne doit pas lire.

    contexte = {"calcule_le": "2026-12-02T10:00:00Z", "ressources": load_resources(...)}
"""
from __future__ import annotations

from cppap_lib.local_press_index import DISCLAIMER, INDEX_VERSION, assess_domain

from eidolon.contract import Candidate, Evidence, Force, Raison, Statut

NOM = "commune_presse"
VERSION = INDEX_VERSION

_GARDES = ["registrable_domain", "label", "label_compact", "pattern", "place_match", "place_geo_ids",
           "place_geo_types", "place_n_entities", "place_is_current", "press_match", "coverage",
           "lexicon_version", "geo_version"]
_FORCES = {"weak": Force.FAIBLE, "medium": Force.MOYENNE}
_NON_CALCULE = {
    "unparseable": (Raison.ENTREE_INVALIDE, "Nom illisible : encodage IDNA impossible."),
    "no_registrable_domain": (Raison.ENTREE_MANQUANTE, "Pas de domaine enregistrable : suffixe public inconnu."),
}


def evaluer(candidat: Candidate, nom_hote: str, ressources, calcule_le: str) -> Evidence:
    if nom_hote not in candidat.noms_hote:
        raise ValueError(f"« {nom_hote} » n'est pas un nom d'hôte de {candidat.id_candidat}")
    r = assess_domain(nom_hote, ressources)
    details = {k: r[k] for k in _GARDES}
    details["flags"] = [f for f in r["flags"] if f != "known_media_domain"]
    base = dict(id_evidence=f"ev:{NOM}:{VERSION}:{nom_hote}", id_candidat=candidat.id_candidat, nom_hote=nom_hote,
                indice=NOM, version_indice=VERSION, calcule_le=calcule_le, provenance=candidat.provenance,
                details=details)
    if not r["parse_ok"]:
        raison, phrase = _NON_CALCULE[r["flags"][0]]
        return Evidence(statut=Statut.NON_CALCULE, raison=raison, explication=phrase, **base)
    if r["signal"]:
        # valeur : part du nom couverte par le lieu et le mot de presse
        return Evidence(statut=Statut.CALCULE, force=_FORCES[r["signal_strength"]], valeur=r["coverage"],
                        explication=f"{r['evidence']}. {DISCLAIMER}", **base)
    phrase = {
        "place_only": f"Lieu « {r['place_match']} » reconnu, sans mot de presse.",
        "press_only": f"Mot de presse « {r['press_match']} », sans nom de lieu.",
    }.get(r["pattern"], "Aucun nom de lieu ni mot de presse reconnu.")
    return Evidence(statut=Statut.ABSENT, force=Force.AUCUNE, valeur=0.0, explication=phrase, **base)


def evaluer_lot(candidats, contexte) -> list[Evidence]:
    return [evaluer(c, h, contexte["ressources"], contexte["calcule_le"]) for c in candidats for h in c.noms_hote]
