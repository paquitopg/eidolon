"""D04 : instantanés « en direct » d'une écoute Jetstream bornée (rappel de `collecte_bluesky.ecouter`).

À chaque rappel (toutes les ~5 s) :
- `etat.json` : statut de la connexion, durée, messages reçus, débit moyen, partages, comptes, domaines, reconnexions,
  dernière actualisation — écrit même si aucun partage de la watchlist n'est arrivé ;
- `graphe.json` (si les partages ont changé) : diffusion observée (biparti, chronologie) à jour ; la coordination
  D02 n'est recalculée que si de nouveaux partages éligibles sont arrivés ET qu'au moins `intervalle_graphe_s` s'est
  écoulé (ou en fin d'écoute, ou si une suppression a retiré un compte). Mêmes fenêtres, seuils et permutations.
Écritures atomiques (fichier temporaire puis renommage). Rien du flux hors watchlist n'est conservé.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from eidolon.coordination.bluesky import TYPES_D02, utc
from eidolon.coordination.collecte_bluesky import ecrire_atomique
from eidolon.coordination.propagation import FENETRES, analyser_propagation


class Direct:
    def __init__(self, dossier: Path, *, provenance: str, watchlist: dict, jeu: dict, expiration_utc: str,
                 fenetres=FENETRES, permutations: int = 999, minimum_contenus: int = 3, intervalle_graphe_s: float = 60,
                 horloge=time.time):
        self.dossier, self.provenance, self.watchlist, self.jeu = Path(dossier), provenance, watchlist, jeu
        self.expiration_utc, self.fenetres = expiration_utc, list(fenetres)
        self.permutations, self.minimum, self.intervalle_graphe_s = permutations, minimum_contenus, intervalle_graphe_s
        self.horloge = horloge
        self.debut = horloge()
        self._sig_parts = None
        self._sig_d02 = None
        self._coord = None          # (fenetres, resume, calculé_le)
        self.recalculs_d02 = 0
        self.ecritures_graphe = 0

    @staticmethod
    def _signature(parts):
        h = hashlib.sha256()
        for p in parts:
            h.update(f"{p['publication']}|{p['content_id']}|{p['publie_le']}|{p.get('type_partage')}\n".encode())
        return h.hexdigest()

    def __call__(self, registre, etat: str = "active") -> None:
        maintenant = self.horloge()
        parts = registre.partages()
        b = registre.bilan
        duree = max(maintenant - self.debut, 1e-9)
        comptes = {p["compte"] for p in parts}
        etat_json = {
            "statut": etat, "provenance": self.provenance, "jeu": self.jeu.get("id"),
            "debut_utc": utc(datetime.fromtimestamp(self.debut, timezone.utc)),
            "maj_utc": utc(datetime.fromtimestamp(maintenant, timezone.utc)), "duree_s": round(duree, 1),
            "messages_recus": b["messages_recus"], "debit_moyen_msg_s": round(b["messages_recus"] / duree, 1),
            "hors_perimetre": b["hors_perimetre"], "partages": len(parts),
            "partages_d02": sum(p.get("type_partage", "original") in TYPES_D02 for p in parts),
            "comptes": len(comptes), "domaines": len({p["domaine"] for p in parts}),
            "reconnexions": b["reconnexions"], "doublons": b["doublon"],
            "suppressions": b["suppression_appliquee"] + b["suppression_compte_appliquee"],
            "expiration_utc": self.expiration_utc, "intervalle_graphe_s": self.intervalle_graphe_s,
            "coordination_calculee_utc": self._coord[2] if self._coord else None,
            "recalculs_d02": self.recalculs_d02,
        }
        sig = self._signature(parts)
        if sig != self._sig_parts or self._coord is None or etat == "terminee":
            eligibles = [p for p in parts if p.get("type_partage", "original") in TYPES_D02]
            sig_d02 = self._signature(eligibles)
            noeuds_ok = self._coord is not None and all(
                n["id"] in comptes for f in self._coord[0].values() for n in f["nodes"])
            recalcul = (self._coord is None or not noeuds_ok
                        or (sig_d02 != self._sig_d02 and (etat == "terminee" or
                            maintenant - self._coord[3] >= self.intervalle_graphe_s)))
            jeu = {**self.jeu, "collecte": {
                "debut_utc": etat_json["debut_utc"], "fin_utc": etat_json["maj_utc"],
                "domaines_interroges": len(self.watchlist.get("domaines", [])),
                "domaines_avec_partage": etat_json["domaines"], "filtrage": dict(b)}}
            g = analyser_propagation(parts, provenance=self.provenance, watchlist=self.watchlist, fenetres=self.fenetres,
                                     permutations=self.permutations if recalcul else 1, minimum_contenus=self.minimum,
                                     bilan_collecte=dict(b), jeu=jeu, expiration_utc=self.expiration_utc)
            if recalcul:
                self._coord = (g["fenetres"], g["resume"], etat_json["maj_utc"], maintenant)
                self._sig_d02 = sig_d02
                self.recalculs_d02 += 1
            else:  # diffusion à jour, coordination de la dernière évaluation complète (permutations réelles)
                g["fenetres"], g["resume"] = self._coord[0], self._coord[1]
            etat_json["coordination_calculee_utc"] = self._coord[2]
            etat_json["recalculs_d02"] = self.recalculs_d02
            g["live"] = etat_json
            ecrire_atomique(self.dossier / "graphe.json", json.dumps(g, ensure_ascii=False, separators=(",", ":")))
            self._sig_parts = sig
            self.ecritures_graphe += 1
        ecrire_atomique(self.dossier / "etat.json", json.dumps(etat_json, ensure_ascii=False))
