"""E02 : API de l'interface analyste (FastAPI). Lancement : `make app` (voir app/README.md).

Routes (format des objets : le contrat T01, docs/data/contrat.md) :
    GET  /api/sante                      origine des données (sorties du pipeline ou fixtures)
    GET  /api/alertes                    file d'alertes, filtrable (E03) ; dossiers S8 (second axe) si présents
    GET  /api/alertes/{id_alerte}        fiche domaine : alerte, candidat, indices, revues (E04)
    POST /api/alertes/{id_alerte}/revue  décision de l'analyste, ajoutée à data/out/revues*.jsonl (E04)

L'API lit, elle ne calcule rien. Les données sont relues à chaque requête : relancer le pipeline
suffit, sans redémarrer l'application.
"""
from __future__ import annotations

import threading
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from eidolon import config
from eidolon.contract import Revue

from . import donnees as D
from .coordination import router as coordination_router
from .propagation import router as propagation_router

WEB = Path(__file__).resolve().parents[1] / "web" / "dist"  # front React construit (npm run build)

# La file résumée (_resume de chaque alerte) ne change que si un fichier change (nouveau passage du
# pipeline, ou une revue écrite) : recalculer pour 200 000+ alertes à chaque requête HTTP, même pour
# changer de page, a mesuré 11-13 s par requête (trouvé en explorant la chaîne à grande échelle). Un
# seul jeu vivant à la fois : la mémoire ne grossit pas au fil des passages du pipeline.
_toutes_cache: tuple[tuple, list[dict]] | None = None
_toutes_verrou = threading.Lock()

app = FastAPI(title="Eidolon : interface analyste", docs_url="/api/docs", openapi_url="/api/openapi.json")


app.include_router(coordination_router)
app.include_router(propagation_router)


def _motifs(evs) -> list[dict]:
    """Principaux motifs d'une alerte : les indices calculés, puis les indices principaux qui n'ont pas
    tourné ou ont échoué (affichés à part : ce n'est pas un résultat négatif)."""
    par_indice: dict[str, set[str]] = {}
    for e in evs:
        par_indice.setdefault(e.indice, set()).add(e.statut)
    calcules = [{"indice": i, "statut": "calculé"} for i in sorted(par_indice) if "calculé" in par_indice[i]]
    manquants = [{"indice": i, "statut": "erreur" if "erreur" in par_indice[i] else "non_calculé"}
                 for i in D.INDICES_PRINCIPAUX
                 if i in par_indice and not par_indice[i] & {"calculé", "absent"}]
    return calcules + manquants


def _resume(d: D.Donnees, alerte, revue) -> dict:
    """Une ligne de la file d'alertes."""
    cand = d.candidats.get(alerte.id_candidat)
    evs = [d.evidence[i] for i in alerte.ids_evidence if i in d.evidence]
    provenances = [alerte.provenance, *([cand.provenance] if cand else []), *(e.provenance for e in evs)]
    s8 = _s8_court(d.second_axe.get(alerte.id_alerte))
    au_dessus = alerte.alerte or bool(s8 and s8["dossier"])
    return {
        "id_alerte": alerte.id_alerte,
        "id_candidat": alerte.id_candidat,
        "domaine": cand.domaine_enregistrable if cand else alerte.id_candidat.removeprefix("cand:"),
        "domaine_unicode": cand.domaine_unicode if cand else None,
        "jour_alerte": alerte.jour_alerte,
        # Première observation, toutes sources confondues (« Observé le » de la maquette).
        "observe_le": min((o.observe_le for o in cand.observations), default=None) if cand else None,
        # Références imitées citées par les indices calculés (« Référence rapprochée »).
        "references": sorted({e.cible for e in evs if e.statut == "calculé" and e.cible}),
        "motifs": _motifs(evs),
        "alerte": alerte.alerte,
        "indice_usurpation": alerte.indice_usurpation,
        "explication": alerte.explication,
        "indices": sorted({e.indice for e in evs if e.statut == "calculé"}),
        "sources": sorted({o.source for o in cand.observations}) if cand else [],
        "statut_revue": revue.decision if revue else D.A_EXAMINER if au_dessus else D.SOUS_LE_SEUIL,
        # Fictif dès qu'un des enregistrements affichés l'est (alerte, candidat ou un indice) : règle de CLAUDE.md.
        "fictif": any(p.nature == "fictif" for p in provenances),
        "notes_provenance": sorted({p.note for p in provenances if p.nature == "fictif" and p.note}),
        # Second axe S8 (expérimental, distinct de l'indice d'usurpation) : None sans fichier second_axe/.
        "second_axe": s8,
    }


def _s8_court(x: dict | None) -> dict | None:
    if not x:
        return None
    return {"note": x["note"], "dossier": x["dossier"], "version": x["version"], "contributions": x["contributions"]}


@app.get("/api/sante")
def sante() -> dict:
    d = D.charger()
    observations = [l["observe_le"] for l in _toutes_les_alertes_resumees(d) if l["observe_le"]]
    return {"origine": d.origine, "alertes": len(d.alertes), "revues": _chemin_affichable(d.chemin_revues),
            "provenances": dict(Counter(a.provenance.nature for a in d.alertes.values())),
            # Donnée la plus récente lue (première observation des domaines), pas l'heure d'une collecte en direct.
            "derniere_observation": max(observations, default=None),
            "problemes": d.problemes + _incoherences(d)}


def _chemin_affichable(chemin: Path) -> str:
    """Chemin relatif au dépôt, sinon le seul nom : l'adresse peut être ouverte hors de l'équipe (démo jury)."""
    try:
        return chemin.resolve().relative_to(config.RACINE.resolve()).as_posix()
    except ValueError:
        return chemin.name


def _incoherences(d: D.Donnees) -> list[str]:
    """Alertes dont le candidat ou des Evidence manquent : signalées, jamais cachées."""
    sans_candidat = sum(a.id_candidat not in d.candidats for a in d.alertes.values())
    evidence_manquantes = sum(i not in d.evidence for a in d.alertes.values() for i in a.ids_evidence)
    msgs = []
    if sans_candidat:
        msgs.append(f"{sans_candidat} alerte(s) sans leur candidat (domaine déduit de l'identifiant)")
    if evidence_manquantes:
        msgs.append(f"{evidence_manquantes} Evidence citée(s) par des alertes mais introuvable(s)")
    return msgs


def _cle_tri(tri: str):
    if tri == "observe_le":
        return lambda l: l["observe_le"]
    if tri == "domaine":  # forme lisible (accents) : c'est celle que l'écran affiche
        return lambda l: (l["domaine_unicode"] or l["domaine"]).casefold()
    if tri == "note_s8":  # sans note S8 : à la fin, comme une alerte non scorée
        return lambda l: l["second_axe"]["note"] if l["second_axe"] else None
    return lambda l: l["indice_usurpation"]


def _toutes_les_alertes_resumees(d: D.Donnees) -> list[dict]:
    """`_resume` de chaque alerte, mis en cache tant que `d.empreinte` ne change pas."""
    global _toutes_cache
    cle = (d.origine, d.empreinte)
    with _toutes_verrou:
        if _toutes_cache is not None and _toutes_cache[0] == cle:
            return _toutes_cache[1]
    revues = d.revues_courantes()
    toutes = [_resume(d, a, revues.get(a.id_candidat)) for a in D.alertes_courantes(d)]
    with _toutes_verrou:
        _toutes_cache = (cle, toutes)
    return toutes


def _compter(lignes: list[dict], champ: str) -> dict[str, int]:
    compte: dict[str, int] = {}
    for l in lignes:
        valeurs = l[champ] if isinstance(l[champ], list) else [l[champ]]
        for v in valeurs:
            compte[v] = compte.get(v, 0) + 1
    return dict(sorted(compte.items()))


@app.get("/api/alertes")
def lister_alertes(
    indice: str | None = Query(None, description="nom d'un indice calculé : nom, commune_presse, infra…"),
    source: str | None = Query(None, description="certstream, afnic_quotidien…"),
    statut: str | None = Query(None, description="à revoir, confirmé, écarté, indéterminé"),
    seulement_levees: bool = Query(False, description="seulement les alertes dont le score a franchi le seuil"),
    dossiers_s8: bool = Query(False, description="seulement les dossiers à approfondir du second axe S8"),
    depuis: date | None = Query(None, description="première observation à partir de ce jour (AAAA-MM-JJ, UTC)"),
    jusqu_a: date | None = Query(None, description="première observation jusqu'à ce jour inclus (AAAA-MM-JJ, UTC)"),
    recherche: str | None = Query(None, max_length=253, description="texte cherché dans le domaine et les noms d'hôte"),
    tri: Literal["indice_usurpation", "observe_le", "domaine", "note_s8"] = Query("indice_usurpation"),
    ordre: Literal["desc", "asc"] = Query("desc"),
    page: int = Query(1, ge=1),
    par_page: int = Query(50, ge=1, le=500),
) -> dict:
    """File d'alertes (E03). Les compteurs `facettes` portent sur toutes les alertes, avant filtres :
    l'écran s'en sert pour proposer les valeurs de filtre qui existent vraiment."""
    if statut is not None and statut not in D.STATUTS_REVUE:
        raise HTTPException(422, f"statut « {statut} » inconnu : {D.STATUTS_REVUE}")
    d = D.charger()
    toutes = _toutes_les_alertes_resumees(d)
    facettes = {"indices": _compter(toutes, "indices"), "sources": _compter(toutes, "sources"),
                "statuts": {s: 0 for s in D.STATUTS_REVUE} | _compter(toutes, "statut_revue")}
    # Cartes KPI de la file (E03, maquette V0.6) : comme les facettes, portent sur toutes les
    # alertes avant filtres — ce sont des chiffres de pilotage, pas une conséquence du tri en cours.
    kpi = {
        "analysees": len(toutes),
        "levees": sum(1 for l in toutes if l["alerte"]),
        "a_examiner": facettes["statuts"][D.A_EXAMINER],
        "a_approfondir": facettes["statuts"][D.A_APPROFONDIR],
        "dossiers_s8": sum(1 for l in toutes if l["second_axe"] and l["second_axe"]["dossier"]),
        "dossiers_s8_sans_alerte": sum(1 for l in toutes if l["second_axe"] and l["second_axe"]["dossier"] and not l["alerte"]),
    }

    lignes = toutes
    if indice:
        lignes = [l for l in lignes if indice in l["indices"]]
    if source:
        lignes = [l for l in lignes if source in l["sources"]]
    if statut:
        lignes = [l for l in lignes if l["statut_revue"] == statut]
    if seulement_levees:
        lignes = [l for l in lignes if l["alerte"]]
    if dossiers_s8:
        lignes = [l for l in lignes if l["second_axe"] and l["second_axe"]["dossier"]]
    if depuis:
        lignes = [l for l in lignes if l["observe_le"] and l["observe_le"][:10] >= depuis.isoformat()]
    if jusqu_a:
        lignes = [l for l in lignes if l["observe_le"] and l["observe_le"][:10] <= jusqu_a.isoformat()]
    if recherche and recherche.strip():
        texte = recherche.strip().casefold()
        lignes = [l for l in lignes if any(texte in n.casefold() for n in _noms(d, l))]

    # Tri stable en deux temps : d'abord le domaine (départage), puis la clé choisie.
    # Les valeurs absentes (alerte pas encore scorée) restent toujours à la fin, quel que soit l'ordre.
    lignes = sorted(lignes, key=lambda l: (l["domaine"], l["id_alerte"]))
    cle = _cle_tri(tri)
    presentes = [l for l in lignes if cle(l) is not None]
    absentes = [l for l in lignes if cle(l) is None]
    presentes.sort(key=cle, reverse=(ordre == "desc"))
    lignes = presentes + absentes

    total = len(lignes)
    pages = max(1, -(-total // par_page))
    debut = (page - 1) * par_page
    return {"origine": d.origine, "total": total, "page": page, "par_page": par_page, "pages": pages,
            "alertes": lignes[debut:debut + par_page], "facettes": facettes, "kpi": kpi,
            "problemes": d.problemes + _incoherences(d)}


def _noms(d: D.Donnees, ligne: dict) -> list[str]:
    cand = d.candidats.get(ligne["id_candidat"])
    return [ligne["domaine"], ligne["domaine_unicode"] or "", *(cand.noms_hote if cand else [])]


@app.get("/api/alertes/{id_alerte:path}")
def fiche(id_alerte: str) -> dict:
    d = D.charger()
    alerte = d.alertes.get(id_alerte)
    if alerte is None:
        raise HTTPException(404, f"alerte inconnue : {id_alerte}")
    cand = d.candidats.get(alerte.id_candidat)
    # Toutes les revues du domaine, quelle que soit la version du score qui a levé l'alerte.
    historique = sorted((r for r in d.revues() if r.id_candidat == alerte.id_candidat), key=lambda r: r.revu_le)
    return {
        "origine": d.origine,
        "resume": _resume(d, alerte, historique[-1] if historique else None),
        "alerte": alerte.vers_dict(),
        "candidat": cand.vers_dict() if cand else None,
        "evidence": [d.evidence[i].vers_dict() for i in alerte.ids_evidence if i in d.evidence],
        "evidence_manquantes": [i for i in alerte.ids_evidence if i not in d.evidence],
        "domaines_lies": _domaines_lies(d, alerte),
        "revues": [r.vers_dict() for r in historique],
        "second_axe": d.second_axe.get(id_alerte),  # S8 complet : note, dossier, contributions, couverture
        # Les autres alertes du même domaine (autres versions du score), plus récentes en dernier.
        "autres_alertes": [a.id_alerte for a in d.alertes.values()
                           if a.id_candidat == alerte.id_candidat and a.id_alerte != id_alerte],
        "problemes": d.problemes,
    }


def _domaines_lies(d: D.Donnees, alerte) -> list[dict]:
    """E05 : domaines liés par l'infrastructure (B03), avec l'alerte à ouvrir quand il y en a une."""
    lies = sorted({l for i in alerte.ids_evidence if i in d.evidence for l in d.evidence[i].candidats_lies})
    if not lies:
        return []
    alerte_de = {a.id_candidat: a.id_alerte for a in d.alertes.values() if a.id_candidat in lies}
    return [{"id_candidat": l, "domaine": l.removeprefix("cand:"), "id_alerte": alerte_de.get(l)} for l in lies]


class DemandeRevue(BaseModel):
    decision: str = Field(max_length=40)  # valeurs du contrat (Decision), vérifiées par Revue.erreurs()
    auteur: str = Field(max_length=100)
    note: str = Field("", max_length=4000)
    elements_manquants: str = Field("", max_length=4000)  # 0.5 : surtout avec decision = « à approfondir »


@app.post("/api/alertes/{id_alerte:path}/revue", status_code=201)
def revoir(id_alerte: str, demande: DemandeRevue) -> dict:
    d = D.charger()
    alerte = d.alertes.get(id_alerte)
    if alerte is None:
        raise HTTPException(404, f"alerte inconnue : {id_alerte}")
    revue = Revue(id_alerte=id_alerte, id_candidat=alerte.id_candidat, decision=demande.decision, auteur=demande.auteur.strip(),
                  revu_le=D.maintenant_utc(), note=demande.note, elements_manquants=demande.elements_manquants)
    erreurs = revue.erreurs()
    if erreurs:
        raise HTTPException(422, erreurs)
    d.ajouter_revue(revue)
    return revue.vers_dict()


# Le front construit est servi à la racine ; sans lui, la racine explique comment le construire.
if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{chemin:path}", include_in_schema=False)
    def front(chemin: str):
        if chemin == "api" or chemin.startswith("api/"):  # une route d'API inconnue reste une 404, pas l'écran
            raise HTTPException(404, f"route inconnue : /{chemin}")
        return FileResponse(WEB / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def accueil() -> dict:
        return {"message": "Front non construit : lancer `make app` (ou `cd app/web && npm install && npm run build`). "
                           "API : /api/alertes, documentation : /api/docs"}
