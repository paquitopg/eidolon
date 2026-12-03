"""D04 : propagation sur Bluesky des domaines signalés par l'étage 1 (watchlist → collecte → graphe D02).

Démonstration hors ligne (fixtures FICTIVES, aucun réseau) :
    python -I scripts/propagation_bluesky.py demo [--sortie data/out]

Collecte réelle : DÉSACTIVÉE tant que F02 ne l'a pas validée. Exige EIDOLON_D04_COLLECTE_REELLE=1,
EIDOLON_CLE_PSEUDO (.env, hors Git) et --f02 <référence de validation> :
    python -I scripts/propagation_bluesky.py jetstream --alertes data/out/alerts/2026-12-03.jsonl.gz \\
        --s8 data/out/second_axe/2026-12-03.jsonl.gz --duree 600 --f02 F02-D04-xxxx
    python -I scripts/propagation_bluesky.py recherche --alertes … --depuis 2026-11-01T00:00:00Z \\
        --jusqu-a 2026-12-03T00:00:00Z --f02 F02-D04-xxxx
Analyse de partages déjà collectés :
    python -I scripts/propagation_bluesky.py analyser data/out/propagation/partages_*.jsonl.gz --provenance réel
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts")]

from eidolon import config  # noqa: E402
from eidolon.contract import Alert, lire_jsonl  # noqa: E402
from eidolon.coordination import collecte_bluesky as cb  # noqa: E402
from eidolon.coordination.bluesky import Registre  # noqa: E402
from eidolon.coordination.propagation import FENETRES, analyser_propagation  # noqa: E402
from eidolon.coordination.watchlist import construire_watchlist, lire_dossiers_s8, lire_liste_analyste  # noqa: E402

FIXTURES = RACINE / "tests" / "fixtures" / "bluesky"
# Clé PUBLIQUE, réservée aux données fictives (le scénario de démo est inventé). Jamais pour du réel.
CLE_DEMO_FICTIVE = "cle-demo-fictive-d04-non-secrete"


def _psl():
    from eidolon.reference.charger import psl
    return psl()


def _cle(provenance):
    cle = os.environ.get("EIDOLON_CLE_PSEUDO")
    if provenance == "fictif":
        return CLE_DEMO_FICTIVE
    if not cle:
        sys.exit("EIDOLON_CLE_PSEUDO absente (.env, jamais dans Git) : pas de collecte réelle sans pseudonymisation.")
    return cle


def _watchlist(a, provenance):
    alertes = [x for c in a.alertes for x in lire_jsonl(c, Alert)]
    return construire_watchlist(_psl(), provenance=provenance, alertes=alertes,
                                dossiers_s8=lire_dossiers_s8(a.s8),
                                liste_analyste=[d for c in a.analyste for d in lire_liste_analyste(c)])


def _analyser_et_ecrire(partages, watchlist, a, provenance, bilan, journal):
    g = analyser_propagation(partages, provenance=provenance, watchlist=watchlist, fenetres=a.fenetres,
                             permutations=a.permutations, minimum_contenus=a.minimum, bilan_collecte=bilan)
    dossier = a.sortie / "propagation"
    dossier.mkdir(parents=True, exist_ok=True)
    nom = "graphe_bluesky.json" if provenance == "fictif" else "graphe_bluesky_reel.json"
    (dossier / nom).write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
    if journal is not None:
        cb.journaliser(journal, dossier)
    print(f"Provenance : {provenance} · watchlist : {len(watchlist['domaines'])} domaines · "
          f"{len(partages)} partages · {len(g['comptes'])} comptes pseudonymisés")
    for w, r in g["resume"].items():
        print(f"  fenêtre {w:>3} s : {r['lecture']:<24} paires testées {r['paires_testees']:>3} · "
              f"liens {r['liens']:>3} · communautés {r['communautes']}")
    print(f"→ {dossier / nom}")
    return g


def demo(a):
    debut = datetime.now(timezone.utc)
    a.alertes = a.alertes or [FIXTURES / "alertes_fictives.jsonl"]
    a.s8 = a.s8 or [FIXTURES / "second_axe_fictif.jsonl"]
    a.analyste = a.analyste or [FIXTURES / "liste_analyste_fictive.txt"]
    wl = _watchlist(a, "fictif")
    reg = Registre(wl["domaines"], _psl(), provenance="fictif", source="fixture:jetstream", cle=_cle("fictif"))
    with open(a.fixture or FIXTURES / "jetstream_fictif.jsonl", encoding="utf-8") as f:
        cb.rejouer(f, reg)
    parts = reg.partages()
    journal = cb.ligne_journal(debut=debut, fin=datetime.now(timezone.utc), mode="rejeu-fixture", registre=reg,
                               watchlist=wl, reference_f02=None)
    print("Bilan du filtrage :", json.dumps(dict(reg.bilan), ensure_ascii=False))
    return _analyser_et_ecrire(parts, wl, a, "fictif", dict(reg.bilan), journal)


def jetstream(a):
    cb.verifier_autorisation("réel", a.f02)
    debut = datetime.now(timezone.utc)
    wl = _watchlist(a, "réel")
    reg = Registre(wl["domaines"], _psl(), provenance="réel", source="jetstream", cle=_cle("réel"))
    erreur = None
    try:
        cb.ecouter(reg, provenance="réel", reference_f02=a.f02, duree_max_s=a.duree)
    except Exception as e:  # journaliser l'échec, sans identifiant
        erreur = e
    fin = datetime.now(timezone.utc)
    dossier = a.sortie / "propagation"
    cb.purger(dossier, fin)
    chemin = cb.ecrire_partages(reg.partages(), dossier, fin)
    j = cb.ligne_journal(debut=debut, fin=fin, mode="jetstream", registre=reg, watchlist=wl, reference_f02=a.f02,
                         erreur=erreur)
    cb.journaliser(j, dossier)
    print(f"{len(reg.partages())} partages → {chemin}")
    if erreur:
        raise erreur


def recherche(a):
    cb.verifier_autorisation("réel", a.f02)
    debut = datetime.now(timezone.utc)
    wl = _watchlist(a, "réel")
    reg = Registre(wl["domaines"], _psl(), provenance="réel", source="searchPosts", cle=_cle("réel"))
    statuts = [cb.rechercher(reg, d, depuis=a.depuis, jusqu_a=a.jusqu_a, provenance="réel", reference_f02=a.f02,
                             hote=a.hote, pages_max=a.pages_max) for d in wl["domaines"]]
    fin = datetime.now(timezone.utc)
    dossier = a.sortie / "propagation"
    cb.purger(dossier, fin)
    chemin = cb.ecrire_partages(reg.partages(), dossier, fin)
    cb.journaliser(cb.ligne_journal(debut=debut, fin=fin, mode="searchPosts", registre=reg, watchlist=wl,
                                    reference_f02=a.f02, statuts=statuts), dossier)
    print(f"{len(reg.partages())} partages → {chemin} ; statuts : "
          + ", ".join(f"{k}={v}" for k, v in sorted(__import__('collections').Counter(s['statut'] for s in statuts).items())))


def analyser(a):
    parts = cb.lire_partages(a.partages)
    wl = {"domaines": sorted({p["domaine"] for p in parts}), "origines": {}}
    _analyser_et_ecrire(parts, wl, a, a.provenance, {}, None)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="commande", required=True)
    for nom in ("demo", "jetstream", "recherche", "analyser"):
        s = sp.add_parser(nom)
        s.add_argument("--sortie", type=Path, default=config.SORTIES)
        s.add_argument("--fenetres", type=float, nargs="+", default=list(FENETRES))
        s.add_argument("--permutations", type=int, default=999)
        s.add_argument("--minimum", type=int, default=3)
        if nom != "analyser":
            s.add_argument("--alertes", type=Path, nargs="*", default=[])
            s.add_argument("--s8", type=Path, nargs="*", default=[])
            s.add_argument("--analyste", type=Path, nargs="*", default=[])
        if nom in ("jetstream", "recherche"):
            s.add_argument("--f02", required=True, help="référence de la validation F02 (tracée au journal)")
    sp.choices["demo"].add_argument("--fixture", type=Path)
    sp.choices["jetstream"].add_argument("--duree", type=float, default=600)
    sp.choices["recherche"].add_argument("--depuis", required=True)
    sp.choices["recherche"].add_argument("--jusqu-a", required=True)
    sp.choices["recherche"].add_argument("--hote", default=cb.APPVIEW)
    sp.choices["recherche"].add_argument("--pages-max", type=int, default=10)
    sp.choices["analyser"].add_argument("partages", type=Path, nargs="+")
    sp.choices["analyser"].add_argument("--provenance", choices=["réel", "fictif"], required=True)
    a = p.parse_args()
    a.fenetres = [int(w) if float(w).is_integer() else w for w in a.fenetres]
    {"demo": demo, "jetstream": jetstream, "recherche": recherche, "analyser": analyser}[a.commande](a)


if __name__ == "__main__":
    main()
