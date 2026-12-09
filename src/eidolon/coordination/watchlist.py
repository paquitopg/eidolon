"""D04 : liste des domaines à investiguer sur Bluesky (watchlist), construite à partir de l'étage 1.

Entrées, et seulement elles :
- les alertes S7 levées (`Alert.alerte is True`) ;
- éventuellement une liste historique AUTORISÉE (campagnes documentées : Portal Kombat, RRN ; origine « historique »)
  ou une sélection de l'analyste (origine « analyste ») : un domaine par ligne, `#` = commentaire.

Jamais l'ensemble des candidats certstream : un candidat sans alerte S7 levée n'entre pas.
Les scores S7 sont lus, jamais modifiés. La normalisation est celle d'A07 (`normaliser_nom`, PSL figée) :
« WWW.Exemple.FR. » et « exemple.fr » donnent la même entrée.
"""
from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from eidolon.sources.normalisation import normaliser_nom

ORIGINES = ("s7", "historique", "analyste")


def _domaine(brut: str, psl) -> str | None:
    brut = (brut or "").strip().removeprefix("cand:")
    if not brut or brut.startswith("*"):
        return None
    res = normaliser_nom(brut, psl)
    return res[1] if isinstance(res, tuple) else None


def lire_liste_analyste(chemin) -> list[str]:
    lignes = Path(chemin).read_text(encoding="utf-8").splitlines()
    return [l.split("#", 1)[0].strip() for l in lignes if l.split("#", 1)[0].strip()]


def construire_watchlist(psl, *, provenance: str, alertes=(), liste_analyste=(),
                         liste_historique=()) -> dict:
    """Retour : {"domaines": [...triés], "origines": {domaine: [s7, analyste]}, "rejets": Counter, ...}.

    `alertes` : objets `Alert` (contrat T01) ; `liste_analyste` : chaînes. Provenance unique : réel et fictif ne se mélangent jamais.
    """
    if provenance not in ("réel", "fictif"):
        raise ValueError("Provenance obligatoire (réel ou fictif)")
    origines: dict[str, set] = {}
    rejets: Counter = Counter()

    def ajouter(brut, origine):
        d = _domaine(brut, psl)
        if d is None:
            rejets[f"{origine} : domaine invalide"] += 1
            return
        origines.setdefault(d, set()).add(origine)

    for a in alertes:
        if a.provenance.nature != provenance:
            raise ValueError("Provenances mélangées dans les alertes")
        if a.alerte is True:
            ajouter(a.id_candidat, "s7")
        else:
            rejets["s7 : alerte non levée (ignorée)"] += 1
    for brut in liste_historique:
        ajouter(brut, "historique")
    for brut in liste_analyste:
        ajouter(brut, "analyste")

    domaines = sorted(origines)
    return {
        "provenance": provenance,
        "domaines": domaines,
        "origines": {d: [o for o in ORIGINES if o in origines[d]] for d in domaines},
        "volumes": dict(Counter(o for d in domaines for o in origines[d])),
        "rejets": dict(rejets),
        # Empreinte pour le journal : le journal ne contient aucun nom de domaine (F02, section 5).
        "empreinte": hashlib.sha256("\n".join(domaines).encode()).hexdigest()[:16],
    }

