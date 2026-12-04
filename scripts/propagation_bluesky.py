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
    if provenance != "fictif":
        dossier = dossier / "reel" / (getattr(a, "jeu", None) or "analyse")
    dossier.mkdir(parents=True, exist_ok=True)
    nom = "graphe_bluesky.json" if provenance == "fictif" else "graphe.json"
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


# --- Collecte réelle par jeu (jeux.json de evaluation/d04_jeux.py) ---------------------------------------------
def _cle_fichier(chemin):
    """Lit EIDOLON_CLE_PSEUDO dans un fichier hors Git, sans jamais l'afficher."""
    for l in Path(chemin).read_text(encoding="utf-8").splitlines():
        if l.startswith("EIDOLON_CLE_PSEUDO="):
            return l.split("=", 1)[1].strip()
    sys.exit("EIDOLON_CLE_PSEUDO absente du fichier de clé")


def _jeu(a, ident):
    jeux = json.loads(Path(a.jeux).read_text(encoding="utf-8"))
    j = jeux[ident]
    origines = j.get("origines") or {d: [j["origine"]] for d in j["domaines"]}
    import hashlib
    wl = {"provenance": "réel", "domaines": j["domaines"], "origines": origines,
          "volumes": dict(__import__("collections").Counter(o for d in j["domaines"] for o in origines[d])),
          "empreinte": hashlib.sha256("\n".join(j["domaines"]).encode()).hexdigest()[:16]}
    return j, wl


def _ecrire_reel(a, ident, j, wl, reg, statuts, debut, fin, mode, plafond, erreur=None):
    dossier = a.dossier / "reel" / ident
    dossier.mkdir(parents=True, exist_ok=True)
    for rep in (a.dossier, a.dossier / "reel", dossier):  # dossiers restreints : propriétaire seul
        os.chmod(rep, 0o700)
    cb.purger(a.dossier, fin)
    parts = reg.partages()
    cb.ecrire_partages(parts, dossier, fin, plafond)
    jl = cb.ligne_journal(debut=debut, fin=fin, mode=mode, registre=reg, watchlist=wl, reference_f02=a.f02,
                          statuts=statuts, erreur=erreur, plafond=plafond, jeu=ident)
    cb.journaliser(jl, a.dossier)
    res = cb._resume_statuts(statuts) if statuts else None
    meta = {"id": ident, "titre": j["titre"], "famille": j.get("famille"), "nature": "réel", "mode": mode,
            "regle_selection": j["regle"], "source_domaines": j.get("source"),
            "periode_demandee": {"depuis": j["periode"]["depuis"] if mode.startswith("searchPosts") else None,
                                 "jusqu_a": j["periode"].get("jusqu_a") or (cb.utc(fin) if mode.startswith("searchPosts") else None)},
            "authentification": j.get("authentification"),
            "collecte": {"debut_utc": cb.utc(debut), "fin_utc": cb.utc(fin), "domaines_interroges": len(wl["domaines"]),
                         "domaines_avec_partage": len({p["domaine"] for p in parts}),
                         "recherches": res, "filtrage": dict(reg.bilan)},
            "reference_f02": a.f02, "limites_collecte": cb.LIMITES + ([
                "searchPosts sans authentification : seule la première page (100 publications au plus) de chaque "
                "terme est accessible, le curseur est refusé (403, non contourné) : collecte tronquée."] if mode == "searchPosts" else [])
                + (["searchPosts authentifié (lecture seule, via le PDS du compte) : pagination jusqu'au plafond de pages "
                    "et de requêtes indiqué ; au-delà, collecte tronquée."] if mode == "searchPosts-auth" else [])}
    g = analyser_propagation(parts, provenance="réel", watchlist=wl, fenetres=a.fenetres, permutations=a.permutations,
                             minimum_contenus=a.minimum, bilan_collecte=dict(reg.bilan), jeu=meta,
                             expiration_utc=jl["expiration_utc"])
    (dossier / "graphe.json").write_text(json.dumps(g, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for f in [*dossier.iterdir(), a.dossier / "journal.jsonl"]:
        os.chmod(f, 0o600)
    print(f"{ident} · {mode} · {len(wl['domaines'])} domaines · {len(parts)} partages · {len(g['comptes'])} comptes · "
          f"{len(g['contenus'])} URL · expiration {jl['expiration_utc']}")
    for w, r in g["resume"].items():
        print(f"  fenêtre {w:>3} s : {r['lecture']:<24} paires testées {r['paires_testees']:>4} · liens {r['liens']:>4} · "
              f"communautés {r['communautes']}")
    return g


def reel(a):
    """Collecte historique searchPosts d'un jeu, puis graphes D02. Réel : F02, clé hors Git, dossier restreint.

    Avec `--session` : requêtes authentifiées via le PDS du compte (lecture seule), pagination jusqu'à `--pages-max`,
    plafonds `--max-requetes` et `--duree-max` ; le jeu de sortie prend le suffixe `--suffixe` (ex. A-PK-AUTH) pour
    garder le premier jeu réel comme référence. `--meme-periode` reprend la date de fin de la collecte de référence.
    """
    cb.verifier_autorisation("réel", a.f02)
    plafond = datetime.fromisoformat(a.plafond.replace("Z", "+00:00"))
    cle = _cle_fichier(a.cle_fichier)
    client, hote = None, cb.APPVIEW
    if a.session:
        from eidolon.coordination.bluesky_auth import ClientAuthentifie
        client = ClientAuthentifie(a.session, max_requetes=a.max_requetes, duree_max_s=a.duree_max)
        hote = client.hote
    for ident in a.jeu:
        j, wl = _jeu(a, ident)
        sortie = ident + (a.suffixe or "")
        debut = datetime.now(timezone.utc)
        jusqu_a = cb.utc(debut)
        if a.meme_periode:
            ref = json.loads((a.dossier / "reel" / ident / "graphe.json").read_text(encoding="utf-8"))
            jusqu_a = ref["jeu"]["collecte"]["debut_utc"]
        reg = Registre(wl["domaines"], _psl(), provenance="réel", source="searchPosts" + ("-auth" if client else ""), cle=cle)
        statuts = []
        for i, d in enumerate(wl["domaines"], 1):
            if client and client.plafond_atteint():
                statuts.append({"statut": "plafond_atteint", "pages": 0, "publications": 0, "tronque": True, "refus": 0})
                continue
            statuts.append(cb.rechercher(reg, d, depuis=j["periode"]["depuis"], jusqu_a=jusqu_a, provenance="réel",
                                         reference_f02=a.f02, termes=cb.termes_recherche(d), pages_max=a.pages_max,
                                         pause_s=a.pause, client=client, hote=hote))
            if i % 25 == 0:
                print(f"  {sortie} : {i}/{len(wl['domaines'])} domaines, {reg.bilan['partages_retenus']} partages"
                      + (f", {client.requetes} requêtes" if client else ""), flush=True)
        if a.etendre_urls:
            # Méthode CooRnet : pour chaque URL déjà trouvée, chercher les autres comptes qui ont partagé CETTE URL
            # (filtre documenté `url`, dans le périmètre : URL des domaines de la watchlist). Ordre de hachage fixe.
            import hashlib
            urls = sorted({(p["url"], p["domaine"]) for p in reg.partages()},
                          key=lambda x: hashlib.sha256(x[0].encode()).hexdigest())[:a.etendre_urls]
            for k, (u, d) in enumerate(urls, 1):
                if client and client.plafond_atteint():
                    statuts.append({"statut": "plafond_atteint", "pages": 0, "publications": 0, "tronque": True,
                                    "refus": 0, "etape": "url"})
                    continue
                s_ = cb.rechercher(reg, d, depuis=j["periode"]["depuis"], jusqu_a=jusqu_a, provenance="réel",
                                   reference_f02=a.f02, url_exacte=u, pages_max=a.pages_max, pause_s=a.pause,
                                   client=client, hote=hote)
                s_["etape"] = "url"
                statuts.append(s_)
                if k % 100 == 0:
                    print(f"  {sortie} : extension URL {k}/{len(urls)}, {reg.bilan['partages_retenus']} partages", flush=True)
            j = dict(j, regle=j["regle"] + f" ; extension : recherche par URL exacte des {len(urls)} URL trouvées")
        j = dict(j, titre=j["titre"] + (" · authentifié" if client else ""),
                 periode={**j["periode"], "jusqu_a": jusqu_a})
        if client:
            j["authentification"] = {"requetes": client.requetes, "renouvellements_session": client.renouvellements,
                                     "pages_max": a.pages_max, "max_requetes": a.max_requetes, "duree_max_s": a.duree_max,
                                     "reference": ident}
        _ecrire_reel(a, sortie, j, wl, reg, statuts, debut, datetime.now(timezone.utc),
                     "searchPosts" + ("-auth" if client else ""), plafond)


def jetstream_reel(a):
    """Écoute Jetstream bornée sur la réunion des jeux demandés ; jeu de sortie distinct « JETSTREAM »."""
    cb.verifier_autorisation("réel", a.f02)
    plafond = datetime.fromisoformat(a.plafond.replace("Z", "+00:00"))
    cle = _cle_fichier(a.cle_fichier)
    domaines, origines = set(), {}
    for ident in a.jeu:
        j, wl = _jeu(a, ident)
        domaines |= set(wl["domaines"])
        for d, o in wl["origines"].items():
            origines.setdefault(d, set()).update(o)
    import hashlib
    from collections import Counter
    wl = {"provenance": "réel", "domaines": sorted(domaines), "origines": {d: sorted(o) for d, o in origines.items()},
          "volumes": dict(Counter(o for os_ in origines.values() for o in os_)),
          "empreinte": hashlib.sha256("\n".join(sorted(domaines)).encode()).hexdigest()[:16]}
    j = {"titre": "Jetstream temps réel · écoute bornée (jeux " + " + ".join(a.jeu) + ")", "famille": "J",
         "regle": f"réunion des jeux {', '.join(a.jeu)} ; écoute de {a.duree:g} s", "periode": {"depuis": None}}
    reg = Registre(wl["domaines"], _psl(), provenance="réel", source="jetstream", cle=cle)
    sessions = {"n": 0}
    # Arrêt automatique avant l'échéance F02 (purge), quelle que soit la durée demandée.
    restant = (plafond - datetime.now(timezone.utc)).total_seconds() - 120
    if restant <= 0:
        sys.exit("Échéance F02 atteinte : aucune écoute possible.")
    duree = min(a.duree, restant)
    ident_sortie = "JETSTREAM-LIVE" if a.live else "JETSTREAM"
    rappel = None
    if a.live:
        from eidolon.coordination.direct import Direct
        dossier_live = a.dossier / "reel" / ident_sortie
        dossier_live.mkdir(parents=True, exist_ok=True)
        for rep in (a.dossier, a.dossier / "reel", dossier_live):
            os.chmod(rep, 0o700)
        j = dict(j, id=ident_sortie, titre="Jetstream — En direct (écoute bornée, jeux " + " + ".join(a.jeu) + ")",
                 nature="réel", mode="jetstream-live", reference_f02=a.f02,
                 regle_selection=f"réunion des jeux {', '.join(a.jeu)} ; écoute de {duree:g} s au plus",
                 source_domaines=Path(a.jeux).name)
        rappel = Direct(dossier_live, provenance="réel", watchlist=wl, jeu=j,
                        expiration_utc=cb.utc(cb.expiration(datetime.now(timezone.utc), plafond)),
                        fenetres=a.fenetres, permutations=a.permutations, minimum_contenus=a.minimum,
                        intervalle_graphe_s=a.intervalle_graphe)

    def connecter(url):  # vérification réelle du curseur : la 1re session est coupée après N messages
        from eidolon.coordination.collecte_bluesky import _connecter_websocket
        sessions["n"] += 1
        ws = _connecter_websocket(url)
        if sessions["n"] == 1 and a.couper_apres:
            class Coupe:
                def __enter__(s):
                    return s

                def __exit__(s, *e):
                    ws.close()
                    return False

                def __iter__(s):
                    for k, m in enumerate(ws):
                        yield m
                        if k + 1 >= a.couper_apres:
                            raise ConnectionError("coupure volontaire (test du curseur)")
            reg.bilan["coupure_volontaire_test"] += 1
            return Coupe()
        return ws
    debut = datetime.now(timezone.utc)
    erreur = None
    try:
        cb.ecouter(reg, provenance="réel", reference_f02=a.f02, duree_max_s=duree, connecter=connecter,
                   rappel=rappel, intervalle_s=a.intervalle)
    except Exception as e:
        erreur = e
    reg.bilan["sessions_websocket"] = sessions["n"]
    if a.live:
        # Instantané final (statut « terminee ») déjà écrit par le rappel ; partages et journal F02 ici.
        dossier_live = a.dossier / "reel" / ident_sortie
        fin = datetime.now(timezone.utc)
        cb.purger(a.dossier, fin)
        cb.ecrire_partages(reg.partages(), dossier_live, fin, plafond)
        cb.journaliser(cb.ligne_journal(debut=debut, fin=fin, mode="jetstream-live", registre=reg, watchlist=wl,
                                        reference_f02=a.f02, erreur=erreur, plafond=plafond, jeu=ident_sortie), a.dossier)
        for f in dossier_live.iterdir():
            os.chmod(f, 0o600)
        print(f"{ident_sortie} · {reg.bilan['messages_recus']} messages · {len(reg.partages())} partages · "
              f"{rappel.recalculs_d02} calculs D02 · {rappel.ecritures_graphe} instantanés")
        return
    _ecrire_reel(a, ident_sortie, j, wl, reg, [], debut, datetime.now(timezone.utc), "jetstream", plafond, erreur)


def live_fictif(a):
    """Rejeu PROGRESSIF des fixtures Jetstream FICTIVES, avec les mêmes instantanés que le direct réel.
    Écrit dans <dossier>/live_fictif/ (jamais dans reel/). Aucun réseau."""
    import time as _t
    from eidolon.coordination.direct import Direct
    a.alertes, a.s8, a.analyste = [FIXTURES / "alertes_fictives.jsonl"], [FIXTURES / "second_axe_fictif.jsonl"], \
        [FIXTURES / "liste_analyste_fictive.txt"]
    wl = _watchlist(a, "fictif")
    lignes = [l for l in (a.fixture or FIXTURES / "jetstream_fictif.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    lignes.sort(key=lambda l: json.loads(l)["payload"]["time"])   # ordre chronologique, comme le flux réel
    temps = [json.loads(l)["payload"]["time"] for l in lignes]
    t0 = datetime.fromisoformat(temps[0].replace("Z", "+00:00"))
    etendue = (datetime.fromisoformat(max(temps).replace("Z", "+00:00")) - t0).total_seconds() or 1
    reg = Registre(wl["domaines"], _psl(), provenance="fictif", source="fixture:jetstream-live", cle=_cle("fictif"))
    dossier = a.dossier / "live_fictif"
    j = {"id": "demo-live", "titre": "Jetstream — En direct · REJEU FICTIF (scénario inventé)", "nature": "fictif",
         "mode": "jetstream-live", "regle_selection": f"rejeu progressif de {len(lignes)} messages fictifs en {a.duree:g} s",
         "source_domaines": "fixtures fictives (tests/fixtures/bluesky)"}
    direct = Direct(dossier, provenance="fictif", watchlist=wl, jeu=j, expiration_utc=None, fenetres=a.fenetres,
                    permutations=a.permutations, minimum_contenus=a.minimum, intervalle_graphe_s=a.intervalle_graphe)

    class Rejeu:
        def __enter__(s):
            return s

        def __exit__(s, *e):
            return False

        def __iter__(s):
            depart = _t.monotonic()
            for ligne, t in zip(lignes, temps):
                cible = (datetime.fromisoformat(t.replace("Z", "+00:00")) - t0).total_seconds() / etendue * a.duree
                attente = cible - (_t.monotonic() - depart)
                if attente > 0:
                    _t.sleep(attente)
                yield ligne
    cb.ecouter(reg, provenance="fictif", reference_f02=None, duree_max_s=a.duree + 30, max_messages=len(lignes),
               connecter=lambda url: Rejeu(), rappel=direct, intervalle_s=a.intervalle)
    print(f"demo-live (FICTIF) · {reg.bilan['messages_recus']} messages · {len(reg.partages())} partages · "
          f"{direct.recalculs_d02} calculs D02 · {direct.ecritures_graphe} instantanés → {dossier}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="commande", required=True)
    for nom in ("reel", "jetstream-reel"):
        s = sp.add_parser(nom)
        s.add_argument("--jeux", type=Path, required=True, help="jeux.json (evaluation/d04_jeux.py)")
        s.add_argument("--jeu", nargs="+", required=True)
        s.add_argument("--dossier", type=Path, required=True, help="dossier local restreint (chmod 700), hors Git")
        s.add_argument("--cle-fichier", type=Path, required=True, help="fichier hors Git contenant EIDOLON_CLE_PSEUDO")
        s.add_argument("--f02", required=True)
        s.add_argument("--plafond", required=True, help="date limite de conservation validée par F02 (ISO UTC)")
        s.add_argument("--fenetres", type=float, nargs="+", default=list(FENETRES))
        s.add_argument("--permutations", type=int, default=999)
        s.add_argument("--minimum", type=int, default=3)
    sp.choices["reel"].add_argument("--pause", type=float, default=0.5)
    sp.choices["reel"].add_argument("--session", type=Path, help="session Bluesky (scripts/connexion_bluesky.py), hors Git")
    sp.choices["reel"].add_argument("--pages-max", type=int, default=1, help="pages de 100 par terme (1 sans authentification)")
    sp.choices["reel"].add_argument("--max-requetes", type=int, default=None)
    sp.choices["reel"].add_argument("--duree-max", type=float, default=None, help="secondes")
    sp.choices["reel"].add_argument("--suffixe", default="", help="suffixe du jeu de sortie, ex. -AUTH")
    sp.choices["reel"].add_argument("--meme-periode", action="store_true", help="même date de fin que le jeu de référence")
    sp.choices["reel"].add_argument("--etendre-urls", type=int, default=0, help="nombre maximal d'URL à rechercher une à une")
    sp.choices["jetstream-reel"].add_argument("--duree", type=float, default=900)
    sp.choices["jetstream-reel"].add_argument("--couper-apres", type=int, default=0)
    sp.choices["jetstream-reel"].add_argument("--live", action="store_true", help="instantanés en direct (jeu JETSTREAM-LIVE)")
    for nom in ("jetstream-reel",):
        sp.choices[nom].add_argument("--intervalle", type=float, default=5, help="secondes entre deux instantanés")
        sp.choices[nom].add_argument("--intervalle-graphe", type=float, default=60, help="secondes min. entre deux calculs D02")
    s = sp.add_parser("live-fictif")
    s.add_argument("--dossier", type=Path, required=True)
    s.add_argument("--duree", type=float, default=120, help="durée du rejeu progressif (s)")
    s.add_argument("--intervalle", type=float, default=5)
    s.add_argument("--intervalle-graphe", type=float, default=30)
    s.add_argument("--fixture", type=Path)
    s.add_argument("--fenetres", type=float, nargs="+", default=list(FENETRES))
    s.add_argument("--permutations", type=int, default=999)
    s.add_argument("--minimum", type=int, default=3)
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
    {"demo": demo, "jetstream": jetstream, "recherche": recherche, "analyser": analyser, "reel": reel,
     "jetstream-reel": jetstream_reel, "live-fictif": live_fictif}[a.commande](a)


if __name__ == "__main__":
    main()
