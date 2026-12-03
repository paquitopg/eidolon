"""T02 : chaîne de bout en bout (voir TODO.md, T02). MVP.

    sources/  →  Candidate  →  indices/  →  Evidence  →  score/  →  Alert  →  data/out/

Calcul échelonné, score parallèle (docs/architecture.md, décidé en équipe le 2/12) :
  1. les indices peu coûteux tournent sur tout le flux : B01 (nom), B02 (commune + presse), B03 (infra) ;
  2. un candidat passe aux indices coûteux (B04 contenu, B05 visuel, hors MVP) si au moins un indice
     peu coûteux le signale (OU, pas le nom seul). Pour les autres, ces indices sont « non calculé »
     (raison « filtré »), jamais « absent » ;
  3. le score combine en parallèle tous les indices calculés (score/regles_v0.py par défaut ;
     score/regles_corroboration.py avec EIDOLON_SCORE=corroboration).
B03 calcule ses groupes sur la fenêtre : contexte["fenetre"] = tous les candidats du passage.
Priorisation P (priorisation.py, désactivée par défaut, EIDOLON_PRIORISATION=1) : B04 et B05 ont chacun un budget
par heure ; les retenus au-delà sont différés (« non calculé », raison « filtré », rang dans details["priorisation"]).

Règles (contrat T01, docs/data/contrat.md) :
- Un indice dont le fichier existe mais n'a pas encore `evaluer_lot` donne « non_calculé : pas_construit ».
- Un indice qui plante donne « erreur » avec son message, et la chaîne continue. Si tout un lot plante,
  l'indice est relancé domaine par domaine : seuls les domaines fautifs sont en erreur.
- Aucun score n'est inventé : sans indice pondéré calculé, l'alerte reste sans indice d'usurpation.
"""
from __future__ import annotations

import gzip
import importlib
import json
import shutil
import tempfile
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

from eidolon import config, priorisation
from eidolon.contract import Alert, Candidate, Evidence, Raison, Statut, ecrire_jsonl, jour_alerte, lire_jsonl
from eidolon.score import scorer  # EIDOLON_SCORE : v0 (défaut) ou corroboration
from eidolon.sources import construire_candidats

# Ordre de passage. Ajouter un indice = ajouter son nom ici (et son fichier dans indices/).
RAPIDES = ("nom", "commune_presse", "infra")   # peu coûteux : sur tout le flux
COUTEUX = ("contenu", "visuel")                # coûteux : seulement sur les candidats retenus (hors MVP)


@dataclass
class Resultat:
    """Ce que produit un passage de la chaîne."""

    candidats: list[Candidate]
    evidences: list[Evidence]
    alertes: list[Alert]
    bilan: dict = field(default_factory=dict)
    second_axe: list[dict] = field(default_factory=list)  # S8 (EIDOLON_S8=1) : score/second_axe.py, hors contrat T01


def maintenant_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ les indices, avec leurs protections
def _module(nom: str):
    """Le module de l'indice, ou None s'il n'est pas encore construit (pas de evaluer_lot)."""
    m = importlib.import_module(f"eidolon.indices.{nom}")
    return m if hasattr(m, "evaluer_lot") else None


def _sans_calcul(nom: str, version: str, candidats, statut: str, calcule_le: str,
                 raison: str | None = None, explication: str | None = None) -> list[Evidence]:
    """Une Evidence « non_calculé » ou « erreur » par nom d'hôte, sans force ni valeur (contrat)."""
    return [Evidence(id_evidence=f"ev:{nom}:{version}:{h}", id_candidat=c.id_candidat, nom_hote=h, indice=nom,
                     version_indice=version, statut=statut, calcule_le=calcule_le, provenance=c.provenance,
                     raison=raison, explication=explication)
            for c in candidats for h in c.noms_hote]


def _differes(nom: str, version: str, differes, decisions: dict, cfg_p: dict, calcule_le: str) -> list[Evidence]:
    """Candidats retenus mais différés par P : « non calculé » (raison « filtré »), jamais « absent », avec leur
    rang dans la file d'attente (details["priorisation"])."""
    out = []
    for c in differes:
        d = decisions[c.id_candidat]
        out += [replace(e, details=priorisation.details(d, cfg_p, nom)) for e in _sans_calcul(
            nom, version, [c], Statut.NON_CALCULE.value, calcule_le, raison=Raison.FILTRE.value,
            explication=priorisation.explication_differe(d, cfg_p, nom))]
    return out


def _erreur(nom, version, candidats, calcule_le, exc: Exception) -> list[Evidence]:
    message = f"{type(exc).__name__} : {exc}"[:300]
    return _sans_calcul(nom, version, candidats, Statut.ERREUR.value, calcule_le, explication=message)


def lancer_indice(nom: str, candidats: list[Candidate], contexte: dict) -> list[Evidence]:
    """Fait tourner un indice sur un lot, sans jamais laisser une erreur arrêter la chaîne."""
    calcule_le = contexte["calcule_le"]
    module = _module(nom)
    if module is None:
        return _sans_calcul(nom, "pas-construit", candidats, Statut.NON_CALCULE.value, calcule_le,
                            raison=Raison.PAS_CONSTRUIT.value,
                            explication=f"L'indice « {nom} » n'est pas encore construit.")
    version = getattr(module, "VERSION", "inconnue")
    try:
        return module.evaluer_lot(candidats, contexte)
    except Exception:
        # Le lot a planté : on isole les domaines fautifs en relançant un par un.
        evidences = []
        for c in candidats:
            try:
                evidences += module.evaluer_lot([c], contexte)
            except Exception as exc:
                evidences += _erreur(nom, version, [c], calcule_le, exc)
        return evidences


def retenir(candidats: list[Candidate], evidences: list[Evidence]) -> list[Candidate]:
    """Candidats qui passent aux indices coûteux : ceux qu'au moins un indice peu coûteux signale
    (une Evidence « calculé », quel que soit l'indice). Décision d'équipe du 2/12 : un OU, pas le nom
    seul, car médias inventés, slogans déformés et faux journaux locaux n'imitent aucun nom."""
    signales = {e.id_candidat for e in evidences if e.indice in RAPIDES and e.statut == Statut.CALCULE}
    return [c for c in candidats if c.id_candidat in signales]


# ------------------------------------------------------------------ la chaîne
# Ressources facultatives : sans elles, les indices tournent en mode dégradé, sans rien dire.
# La chaîne le signale (bilan), pour que « ça marche chez moi » ne passe plus inaperçu.
RESSOURCES_FACULTATIVES = {
    "data/reference/wordlists/web2/words.txt":
        "B01 sans dictionnaire anglais : les noms de médias qui sont des mots courants ne sont pas marqués ambigus",
    "data/reference/wordlists/lexique383/mots_courants_fr.txt":
        "B01 sans dictionnaire français : idem pour les mots français courants",
}


def ressources_manquantes(racine: Path = config.RACINE) -> list[str]:
    """Avertissements pour les ressources facultatives absentes de data/ (à récupérer avec make donnees)."""
    return [f"{explication} ({chemin} absent : make donnees)"
            for chemin, explication in RESSOURCES_FACULTATIVES.items() if not (racine / chemin).exists()]


def contexte_par_defaut(calcule_le: str | None = None, corpus_rss_dossier: Path | None = None) -> dict:
    """Ce que les indices reçoivent, chargé une fois par passage : l'heure du calcul et leurs ressources.

    `calcule_le` et `corpus_rss_dossier` figent un passage pour le rejouer à l'identique (démo) :
    par défaut, l'heure courante et data/rss/.

    - « ressources » : commune + presse (B02), noms de lieux, lexique de presse v1 et stoplist des lieux v1 (A04) ;
    - « b01 » : références de l'indice de nom (B01), avec les institutions (A05) et les médias étrangers (A06) ;
    - « corpus » : titres des médias de référence des 7 derniers jours (A08), pour le contenu (B04) ;
    - « fenetre » : ajoutée par analyser() (tous les candidats du passage, pour les groupes de B03).
    """
    from cppap_lib.local_press_index import load_resources
    from eidolon.indices import nom
    from eidolon.reference.charger import corpus_rss
    ici = Path(__file__).resolve().parent / "reference"
    calcule_le = calcule_le or maintenant_utc()
    ressources = load_resources(lexicon=str(ici / "lexique_presse_v1.csv"),        # A04 (Arthur, Chiara)
                                geo_stoplist=str(ici / "stoplist_lieux_v1.csv"))
    contexte = {"calcule_le": calcule_le, "ressources": ressources,
                "corpus": corpus_rss(calcule_le, dossier=corpus_rss_dossier),
                "b01": nom.construire_contexte(config.RACINE, csv_complementaires={
                    "institutions": ici / "institutions.csv", "medias_etrangers": ici / "medias_etrangers.csv"}),
                "avertissements": ressources_manquantes()}
    visuel, avertissements = contexte_visuel()
    if visuel is not None:  # B05 construit : sinon rien ne change (« pas_construit » comme avant)
        contexte["visuel"] = visuel
    contexte["avertissements"] += avertissements
    return contexte


# ------------------------------------------------------------------ B05 : contexte visuel, sans réseau par défaut
class _CaptureRefusee:
    """Capteur par défaut : AUCUNE visite. Les captures en direct de sites candidats exigent l'autorisation F02
    (EIDOLON_VISUEL_EN_DIRECT=1) ; sans elle, l'indice visuel est « non calculé » avec cette raison."""

    def __init__(self, exc):
        self.exc = exc

    def __call__(self, hote: str):
        raise self.exc(f"Captures en direct désactivées : autorisation F02 requise (EIDOLON_VISUEL_EN_DIRECT=1), "
                       f"ou captures locales (EIDOLON_VISUEL_CAPTURES)")


def captures_locales(dossier: Path, visuel):
    """Capteur hors ligne sur des images locales AUTORISÉES : <dossier>/<nom_hote>/en_tete.png (obligatoire),
    zone_*.png (zones de logo ; à défaut, l'en-tête entier est la seule zone), favicon.ico (facultatif).
    Un nom d'hôte sans dossier → CaptureImpossible : l'indice est « non calculé », jamais « absent »."""
    dossier = Path(dossier)

    def capturer(hote: str):
        d = dossier / hote
        if not (d / "en_tete.png").is_file():
            raise visuel.CaptureImpossible(f"Aucune capture locale pour {hote} ({d})")
        en_tete = visuel.vers_rgb((d / "en_tete.png").read_bytes())
        zones = [visuel.vers_rgb(f.read_bytes()) for f in sorted(d.glob("zone_*.png"))] or [en_tete]
        fav = d / "favicon.ico"
        return visuel.Capture(url=f"file://{d}/", en_tete=en_tete, logos=zones,
                              favicon=fav.read_bytes() if fav.is_file() else None, source_en_tete="capture_locale")
    return capturer


def contexte_visuel(environ=None) -> tuple[object | None, list[str]]:
    """Contexte de B05 (indices/visuel.py) : banque de logos A09, modèle siamois, et capteur.
    (None, []) si B05 n'est pas construit. Variables d'environnement :
      EIDOLON_VISUEL_CAPTURES=<dossier>  captures locales autorisées (voir captures_locales) ;
      EIDOLON_VISUEL_EN_DIRECT=1         navigateur réel (bac à sable, autorisation F02 obligatoire) ;
      EIDOLON_VISUEL_JUGE=1              juge et OCR (appels à des modèles distants, selon .env) ; défaut : non.
    Sans référentiel A09 ou sans poids du modèle, B05 dit lui-même « non calculé » ; la chaîne l'annonce ici."""
    import os
    environ = os.environ if environ is None else environ
    visuel = _module("visuel")
    if visuel is None or not hasattr(visuel, "construire_contexte"):
        return None, []
    juge = environ.get("EIDOLON_VISUEL_JUGE") == "1"
    try:
        ctx = visuel.construire_contexte(ocr=juge, juge=juge)
    except Exception as exc:  # référentiel illisible, poids corrompus… : B05 restera « non calculé »
        return None, [f"B05 : contexte visuel non chargé ({type(exc).__name__} : {exc})"[:300]]
    avertissements = []
    if not ctx.banque:
        avertissements.append("B05 sans référentiel de logos (data/reference/logos/ : make logos) : visuel non calculé")
    if ctx.encodeur is None:
        avertissements.append("B05 sans modèle siamois (python -m eidolon.indices.visuel --telecharger-poids) : "
                              "visuel non calculé")
    if environ.get("EIDOLON_VISUEL_CAPTURES"):
        ctx.capturer = captures_locales(Path(environ["EIDOLON_VISUEL_CAPTURES"]), visuel)
    elif environ.get("EIDOLON_VISUEL_EN_DIRECT") != "1":
        ctx.capturer = _CaptureRefusee(visuel.CaptureImpossible)
    return ctx, avertissements


def analyser(candidats: list[Candidate], contexte: dict, bilan: dict | None = None) -> Resultat:
    """② indices puis ③ score, sur des Candidate déjà construits (testable sans données brutes)."""
    # ② INDICES : peu coûteux sur tous, coûteux sur les retenus
    contexte = {**contexte, "fenetre": candidats}  # B03 : groupes calculés sur tout le passage
    evidences, durees = [], {}
    for nom in RAPIDES:
        debut = time.time()
        evidences += lancer_indice(nom, candidats, contexte)
        durees[nom] = time.time() - debut
    retenus = retenir(candidats, evidences)
    ids_retenus = {c.id_candidat for c in retenus}
    ecartes = [c for c in candidats if c.id_candidat not in ids_retenus]
    # P (priorisation.py) : désactivée par défaut, la chaîne reste alors « union des signalés → indices coûteux »
    cfg_p = priorisation.charger_config()
    p_active = priorisation.active(cfg_p)
    valeurs = priorisation.valeurs_rapides(evidences) if p_active else {}
    bilan_p = {}
    for nom in COUTEUX:
        servis, differes, decisions = retenus, [], {}
        if p_active and nom in cfg_p["voies"]:
            decisions = priorisation.selectionner(nom, retenus, valeurs, cfg_p)
            servis = [c for c in retenus if decisions[c.id_candidat].choisi]
            differes = [c for c in retenus if not decisions[c.id_candidat].choisi]
            bilan_p[nom] = {"servis": len(servis), "differes": len(differes),
                            "budget_par_heure": cfg_p["budget_par_heure"][nom]}
        evidences += lancer_indice(nom, servis, contexte)
        if _module(nom) is not None:  # pas construit : déjà « pas_construit » pour tous, rien de filtré
            evidences += _sans_calcul(nom, _module(nom).VERSION, ecartes, Statut.NON_CALCULE.value,
                                      contexte["calcule_le"], raison=Raison.FILTRE.value,
                                      explication="Écarté par les indices rapides : indice coûteux non lancé.")
            evidences += _differes(nom, _module(nom).VERSION, differes, decisions, cfg_p, contexte["calcule_le"])
        else:
            evidences += lancer_indice(nom, ecartes + differes, contexte)

    # ③ SCORE (B06) : les Evidence d'un candidat → une Alert
    alertes = scorer(evidences, candidats)
    # S8 (score/second_axe.py), expérimental, désactivé par défaut (EIDOLON_S8=1) : complète l'explication,
    # sans toucher à indice_usurpation, alerte ni contributions
    from eidolon.score import second_axe
    cfg_s8 = second_axe.charger_config()
    s8 = []
    if second_axe.active(cfg_s8):
        s8 = second_axe.enregistrements(alertes, evidences, cfg_s8)
        alertes = second_axe.annoter(alertes, evidences, cfg_s8)

    bilan = dict(bilan or {})
    bilan["avertissements"] = list(contexte.get("avertissements", []))
    bilan["durees"] = durees  # secondes par indice peu coûteux (le TODO demande de chronométrer B01)
    bilan["retenus"] = len(retenus)
    if p_active:
        bilan["priorisation"] = {"version": cfg_p["version"], **bilan_p}
    for nom in RAPIDES + COUTEUX:
        for statut, n in Counter(e.statut for e in evidences if e.indice == nom).items():
            bilan[f"{nom} : {statut}"] = n
    if s8:
        bilan["second_axe"] = {"version": cfg_s8["version"], "notes": len(s8), "dossiers": sum(x["dossier"] for x in s8)}
    return Resultat(candidats, evidences, alertes, bilan, s8)


def executer(afnic=(), certstream=(), contexte: dict | None = None, fictifs=()) -> Resultat:
    """Fait passer des fichiers bruts dans toute la chaîne. `fictifs` : candidats inventés ajoutés au passage (démo)."""
    # ① SOURCES (A07) : fichiers bruts → un Candidate par domaine
    candidats, bilan_sources = construire_candidats(afnic=afnic, certstream=certstream)
    candidats += list(fictifs)
    return analyser(candidats, contexte or contexte_par_defaut(), bilan_sources)


# ------------------------------------------------------------------ démo : contenu inventé, étiqueté « fictif »
def lire_fictifs(chemin: Path) -> list[Candidate]:
    """Candidats inventés (JSONL du contrat). Refuse le fichier si l'un d'eux n'est pas « fictif »."""
    candidats = lire_jsonl(chemin, Candidate)
    reels = [c.id_candidat for c in candidats if c.provenance.nature != "fictif"]
    if reels:
        raise ValueError(f"{chemin} : candidats sans provenance « fictif » : {', '.join(reels)}")
    return candidats


def lecteur_fictif(titres: dict[str, list[str]], fictifs: list[Candidate]):
    """Remplace la lecture des sites (B04) : titres inventés servis aux seuls candidats fictifs, jamais
    à un domaine réel (son Evidence serait « réel ») ; liste vide pour les autres, donc aucun réseau."""
    servis = {c.domaine_enregistrable for c in fictifs}
    return lambda domaine: list(titres.get(domaine, [])) if domaine in servis else []


# ------------------------------------------------------------------ écriture dans data/out/
def ecrire(resultat: Resultat, sortie: Path = config.SORTIES) -> list[Path]:
    """Écrit un fichier par jour d'alerte : <sortie>/{candidates,evidence,alerts}/AAAA-MM-JJ.jsonl.gz, et, si S8 est
    actif, <sortie>/second_axe/AAAA-MM-JJ.jsonl.gz (hors contrat T01 ; voir docs/second_axe.md).

    - Le jour est celui de la plus ancienne observation du candidat (contrat, section 3).
    - Les fichiers des jours traités sont remplacés (régénérés à partir du brut) ; les autres jours,
      et le fichier des revues de l'analyste, ne sont jamais touchés.
    - Écriture atomique : chaque fichier est écrit à part puis mis en place d'un coup, pour que
      l'interface ne lise jamais un fichier à moitié écrit. Les alertes sont écrites en dernier.
    """
    jour_de = {c.id_candidat: jour_alerte(c) for c in resultat.candidats}
    lots = {"candidates": defaultdict(list), "evidence": defaultdict(list), "alerts": defaultdict(list)}
    for c in resultat.candidats:
        lots["candidates"][jour_de[c.id_candidat]].append(c)
    for e in resultat.evidences:
        lots["evidence"][jour_de[e.id_candidat]].append(e)
    for a in resultat.alertes:
        lots["alerts"][a.jour_alerte].append(a)
    s8 = defaultdict(list)
    for x in resultat.second_axe:
        s8[x["jour_alerte"]].append(x)

    # Dossier temporaire UNIQUE par passage : deux passages concurrents (une heure certstream qui déborde
    # sur la suivante, ou un rejeu manuel pendant un passage automatique) ne doivent pas partager le même
    # « .en-cours » et effacer mutuellement leurs fichiers provisoires. mkdtemp sous `sortie` garde le même
    # système de fichiers (replace atomique). Le « . » initial reste caché pour l'interface.
    Path(sortie).mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=sortie, prefix=".en-cours-"))
    ecrits = []
    for jour in sorted(lots["alerts"]):  # S8 : un jour traité sans S8 ne garde pas un fichier S8 périmé
        final = Path(sortie) / "second_axe" / f"{jour}.jsonl.gz"
        if s8.get(jour):
            from eidolon.score import second_axe
            fautifs = [e for x in s8[jour] for e in second_axe.erreurs(x)]
            if fautifs:
                raise ValueError(f"second_axe {jour} : {fautifs[:3]}")
            provisoire = tmp / "second_axe" / f"{jour}.jsonl.gz"
            provisoire.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(provisoire, "wt", encoding="utf-8") as f:
                f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in s8[jour])
            final.parent.mkdir(parents=True, exist_ok=True)
            provisoire.replace(final)
            ecrits.append(final)
        elif final.exists():
            final.unlink()
    for dossier in ("candidates", "evidence", "alerts"):  # alertes en dernier
        for jour, lot in sorted(lots[dossier].items()):
            provisoire = tmp / dossier / f"{jour}.jsonl.gz"
            ecrire_jsonl(provisoire, lot)  # refuse d'écrire un enregistrement invalide
            final = Path(sortie) / dossier / f"{jour}.jsonl.gz"
            final.parent.mkdir(parents=True, exist_ok=True)
            provisoire.replace(final)
            ecrits.append(final)
    shutil.rmtree(tmp, ignore_errors=True)
    return ecrits


def afficher_bilan(resultat: Resultat, duree: float) -> None:
    b, a = resultat.bilan, resultat.alertes
    for avertissement in b.get("avertissements", []):
        print(f"⚠ {avertissement}")
    print(f"{len(resultat.candidats)} candidats, {len(resultat.evidences)} Evidence, {len(a)} alertes en {duree:.1f} s")
    print(f"  sources : {b.get('vues', 0)} noms lus" + "".join(
        f", {n} {k}" for k, n in sorted(b.items()) if k.startswith(("rejet", "écarté", "doublon"))))
    for nom in RAPIDES + COUTEUX:
        detail = ", ".join(f"{n} {k.split(' : ')[1]}" for k, n in sorted(b.items()) if k.startswith(f"{nom} : "))
        duree = b.get("durees", {}).get(nom)
        print(f"  {nom:<15} {detail}" + (f"  ({duree:.1f} s)" if duree is not None else ""))
        if nom == RAPIDES[-1]:
            print(f"  → {b.get('retenus', 0)} candidats signalés par au moins un indice peu coûteux (passent aux coûteux)")
    notees = sum(x.indice_usurpation is not None for x in a)
    print(f"  alertes : {notees} notées, {sum(x.alerte for x in a)} levées (seuil franchi)")


# ------------------------------------------------------------------ en ligne de commande
def _heure_utc(texte: str) -> str:
    try:
        datetime.strptime(texte, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        import argparse
        raise argparse.ArgumentTypeError(f"« {texte} » : attendu AAAA-MM-JJTHH:MM:SSZ (UTC)") from None
    return texte


def main(argv=None) -> None:
    import argparse
    import json

    ap = argparse.ArgumentParser(prog="python -m eidolon.pipeline",
                                 description="T02 : fichiers bruts → Candidate → indices → score → data/out/")
    ap.add_argument("--jour", action="append", default=[], metavar="AAAA-MM-JJ",
                    help="liste Afnic quotidienne de ce jour (data/afnic/quotidien/AAAAMMJJ_CREA_fr.txt) ; répétable")
    ap.add_argument("--afnic", nargs="*", default=[], type=Path, help="listes Afnic quotidiennes (chemins)")
    ap.add_argument("--certstream", nargs="*", default=[], type=Path, help="archives certstream HH.jsonl.gz")
    ap.add_argument("--sortie", type=Path, default=config.SORTIES, help=f"dossier de sortie (défaut : {config.SORTIES})")
    ap.add_argument("--calcule-le", type=_heure_utc, metavar="AAAA-MM-JJTHH:MM:SSZ",
                    help="heure de calcul figée (rejeu à l'identique) ; défaut : maintenant")
    ap.add_argument("--corpus-rss", type=Path, metavar="DOSSIER", help=f"corpus RSS de B04 (défaut : {config.RSS})")
    ap.add_argument("--fictifs", type=Path, metavar="FICHIER",
                    help="candidats inventés (JSONL du contrat, provenance « fictif » obligatoire) ajoutés au passage")
    ap.add_argument("--sites", type=Path, metavar="FICHIER",
                    help="JSON domaine → titres, servi à B04 pour les seuls candidats de --fictifs (aucune lecture de site)")
    a = ap.parse_args(argv)
    afnic = list(a.afnic) + [config.AFNIC_QUOTIDIEN / f"{j.replace('-', '')}_CREA_fr.txt" for j in a.jour]
    manquants = [f for f in afnic + list(a.certstream) if not Path(f).exists()]
    if manquants:
        ap.error(f"fichiers absents : {', '.join(map(str, manquants))} (lancer `make donnees`)")
    if not afnic and not a.certstream:
        ap.error("donner au moins --jour, --afnic ou --certstream")
    if a.sites and not a.fictifs:
        ap.error("--sites ne sert que les candidats de --fictifs")
    try:
        fictifs = lire_fictifs(a.fictifs) if a.fictifs else []
    except ValueError as exc:
        ap.error(str(exc))

    from eidolon.conformite import journal

    debut, t0 = journal.maintenant(), time.time()
    sources = afnic + list(a.certstream)
    declencheur = "python -m eidolon.pipeline " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    try:
        contexte = contexte_par_defaut(a.calcule_le, a.corpus_rss)
        if a.sites:
            contexte["lire_site"] = lecteur_fictif(json.loads(a.sites.read_text(encoding="utf-8")), fictifs)
        resultat = executer(afnic=afnic, certstream=a.certstream, contexte=contexte, fictifs=fictifs)
        ecrits = ecrire(resultat, a.sortie)
    except Exception as exc:  # le passage échoué est journalisé, puis l'erreur remonte
        journal.ecrire(journal.entree(debut, journal.maintenant(), declencheur, sources, erreur=exc, sortie=a.sortie), a.sortie)
        raise
    ligne = journal.entree(debut, journal.maintenant(), declencheur, sources, resultat=resultat, sortie=a.sortie)
    chemin = journal.ecrire(ligne, a.sortie)
    afficher_bilan(resultat, time.time() - t0)
    for f in ecrits:
        print(f"  → {f}")
    print(f"  journal : {chemin} (passage {ligne['run_id']}, à effacer après le {ligne['expiration_utc'][:10]})")


if __name__ == "__main__":
    main()
