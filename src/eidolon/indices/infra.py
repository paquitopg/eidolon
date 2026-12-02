"""B03 : infrastructure. Relie un candidat aux autres domaines de la même fenêtre.

Périmètre : MVP (P0). Convention : indices/base.py ; contrat : docs/data/contrat.md.

Deux faits de groupe, tirés des certificats déjà collectés (A01, A07) :
- **certificat partagé** : un même certificat (même émetteur, même numéro de série) couvre plusieurs
  domaines enregistrables. Un certificat qui en couvre plus de CERTIFICAT_MUTUALISE est un
  certificat d'hébergeur (CDN, plateforme) : compté dans les détails, pas comme indice ;
- **même nom sur plusieurs extensions** : même étiquette (`spiegel` dans `spiegel.ltd`, `spiegel.pics`),
  le schéma de RRN. Ignoré pour les étiquettes de moins de ETIQUETTE_MIN lettres (collisions fortuites).

Ces faits sont fréquents et souvent légitimes (une heure de certstream : ~33 000 domaines dans un
certificat partagé, ~23 000 sur plusieurs extensions ; marques qui se protègent, hébergeurs). L'indice
n'a de sens que sur les candidats retenus par le filtre de nom (B01) : la chaîne (T02) ne lui passe
qu'eux, et le score ne doit le compter que si B01 a trouvé quelque chose.

Force : un fait → faible ; les deux, ou le même nom sur une autre extension vu à moins d'une heure
d'écart (rafale) → moyenne. « forte » est réservée au jour où B01 sera branché (autres membres du
groupe ressemblant eux aussi à un média).

    contexte = {"calcule_le": "2026-12-02T12:00:00Z", "fenetre": tous_les_candidats_du_jour}

Les groupes se calculent sur `fenetre` (par défaut : les candidats passés) ; une Evidence n'est écrite
que pour les candidats passés. Bibliothèque standard uniquement. Pas de RDAP ni de DNS (P1).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from eidolon.contract import Candidate, Evidence, Force, Statut

NOM = "infra"
VERSION = "0.2.0"

# Seuils réglés sur RRN 2022 seulement (evaluation/b03_reglage.md) ; RRN 2023-2025 reste réservé à la mesure.
CERTIFICAT_MUTUALISE = 5    # au-delà, certificat d'hébergeur : pas un indice
ETIQUETTE_MIN = 4           # étiquettes plus courtes ignorées pour « même nom sur plusieurs extensions »
RAFALE_SECONDES = 3600      # même nom vu sur une autre extension à moins d'une heure d'écart
VALEURS = {Force.FAIBLE: 0.3, Force.MOYENNE: 0.6}
MAX_LIES = 50               # candidats_lies et preuves bornés ; le nombre total reste dans details
MAX_VUS = 20


def _secondes(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


class _Index:
    """Groupes de la fenêtre, calculés une fois par lot."""

    def __init__(self, fenetre):
        self.vu_le: dict[str, str] = {}
        self.par_certificat: dict[tuple, set[str]] = defaultdict(set)
        self.certificat_info: dict[tuple, dict] = {}
        self.par_etiquette: dict[str, set[str]] = defaultdict(set)
        for c in fenetre:
            rd = c.domaine_enregistrable
            premier = min(o.observe_le for o in c.observations)
            self.vu_le[rd] = min(premier, self.vu_le.get(rd, premier))
            for o in c.observations:
                cert = o.certificat or {}
                if cert.get("emetteur") and cert.get("serie"):
                    cle = (cert["emetteur"], cert["serie"])
                    self.par_certificat[cle].add(rd)
                    self.certificat_info.setdefault(cle, cert)
            etiquette = rd.split(".", 1)[0]  # un domaine enregistrable = une étiquette + un suffixe public
            if len(etiquette) >= ETIQUETTE_MIN:
                self.par_etiquette[etiquette].add(rd)

    def vus(self, domaines) -> dict[str, str]:
        return {d: self.vu_le[d] for d in sorted(domaines)[:MAX_VUS]}


def _evaluer(c: Candidate, idx: _Index, calcule_le: str) -> Evidence:
    rd = c.domaine_enregistrable
    lies: set[str] = set()
    preuves, mutualises = [], 0
    cles = {(o.certificat["emetteur"], o.certificat["serie"]) for o in c.observations
            if o.certificat and o.certificat.get("emetteur") and o.certificat.get("serie")}
    for cle in sorted(cles):
        membres = idx.par_certificat[cle]
        if len(membres) > CERTIFICAT_MUTUALISE:
            mutualises += 1
        elif len(membres) > 1:
            lies |= membres
            info = idx.certificat_info[cle]
            preuves.append({"fait": "certificat_partage", "emetteur": cle[0], "serie": cle[1],
                            "valide_des": info.get("valide_des"), "vus": idx.vus(membres)})
    certificat_partage = bool(preuves)

    etiquette = rd.split(".", 1)[0]
    meme_nom = idx.par_etiquette.get(etiquette, set()) if len(etiquette) >= ETIQUETTE_MIN else set()
    rafale = False
    if len(meme_nom) > 1:
        lies |= meme_nom
        t = _secondes(idx.vu_le[rd])
        ecarts = [abs(_secondes(idx.vu_le[d]) - t) for d in meme_nom if d != rd]
        rafale = min(ecarts) <= RAFALE_SECONDES
        preuves.append({"fait": "meme_etiquette", "etiquette": etiquette, "vus": idx.vus(meme_nom),
                        "ecart_minimal_minutes": round(min(ecarts) / 60)})
    lies.discard(rd)

    details = {"preuves": preuves, "nb_lies": len(lies), "certificats_mutualises": mutualises}
    base = dict(id_evidence=f"ev:{NOM}:{VERSION}:{rd}", id_candidat=c.id_candidat, nom_hote=rd, indice=NOM,
                version_indice=VERSION, calcule_le=calcule_le, provenance=c.provenance, details=details)
    if not lies:
        if not cles:
            phrase = "Aucun certificat observé pour ce domaine, et même nom sur aucune autre extension."
        else:
            phrase = "Aucun certificat partagé avec un autre domaine, et même nom sur aucune autre extension."
        return Evidence(statut=Statut.ABSENT, force=Force.AUCUNE, valeur=0.0, explication=phrase, **base)

    force = Force.MOYENNE if (certificat_partage and len(meme_nom) > 1) or rafale else Force.FAIBLE
    phrases = []
    for p in preuves:
        autres = [d for d in p["vus"] if d != rd]
        liste = ", ".join(autres[:3]) + ("…" if len(autres) > 3 else "")
        if p["fait"] == "certificat_partage":
            phrases.append(f"même certificat (série {p['serie']}) que {liste}")
        else:
            quand = " en moins d'une heure" if rafale else ""
            phrases.append(f"même nom « {p['etiquette']} » sur d'autres extensions{quand} : {liste}")
    explication = ("Infrastructure : " + " ; ".join(phrases)).rstrip("…") + \
        ". Fréquent chez des sites légitimes : à lire avec la ressemblance du nom."
    return Evidence(statut=Statut.CALCULE, force=force, valeur=VALEURS[force], explication=explication,
                    candidats_lies=[f"cand:{d}" for d in sorted(lies)[:MAX_LIES]], **base)


def evaluer_lot(candidats, contexte) -> list[Evidence]:
    idx = _Index(contexte.get("fenetre") or candidats)
    return [_evaluer(c, idx, contexte["calcule_le"]) for c in candidats]
