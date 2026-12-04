"""Test de bout en bout sur le jeu fictif : toute la chaîne (B01 à B05, S7, S8), sans lire aucun site réel.

    .venv/bin/python -I evaluation/jeu_fictif.py          # une fois : génère data/evaluation/fictif/
    .venv/bin/python -I evaluation/c03_fictif.py          # chaîne complète → evaluation/c03_fictif.md
    .venv/bin/python -I evaluation/c03_fictif.py --priorisation   # idem, avec la priorisation P
    .venv/bin/python -I evaluation/jeu_fictif.py --reel && \
    .venv/bin/python -I evaluation/c03_fictif.py --jeu data/evaluation/fictif_reel   # nos vraies références

Ce qui tourne : le code de la chaîne (pipeline.executer puis pipeline.ecrire), avec S7 (EIDOLON_SCORE=corroboration)
et S8 (EIDOLON_S8=1). Seules les entrées extérieures sont remplacées par le jeu fictif :
- B01 : références habituelles (CPPAP, A05, A06) + les six médias fictifs (references_fictives.csv) ;
- B04 : corpus = articles des médias fictifs ; lecture des sites = titres de sites.json (pipeline.lecteur_fictif) ;
- B05 : banque = logos fictifs ; capture = la page fictive ouverte en file:// dans le navigateur de B05
  (Chromium isolé, Playwright), modèle siamois de Phishpedia ; ni OCR ni juge (aucun envoi à un tiers).

Ce que ça dit : si chaque brique réagit comme prévu, scénario par scénario. Ce que ça ne dit pas : la détection sur de
vraies campagnes (les sites sont écrits par nous, en connaissant les indices).

Sorties : evaluation/c03_fictif.md (rapport) ; data/evaluation/fictif/sortie/ (Candidate, Evidence, Alert, S8 de la
chaîne, lisibles par l'application avec EIDOLON_SORTIES si besoin).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts"), str(RACINE / "evaluation")]

from jeu_fictif import CALCULE_LE, SORTIE as JEU  # noqa: E402

RAPPORT = RACINE / "evaluation" / "c03_fictif.md"
RAPPORT_REEL = RACINE / "evaluation" / "c03_fictif_reel.md"

# Écarts prévus par la conception (scénarios construits pour montrer une limite connue)
LECTURE = {
    "s8_muet_naissance": "aucun indice rapide ne signale le domaine, donc il n'est pas retenu et B04 ne lit jamais ses "
                         "articles copiés (contenu « filtré »). Limite de la règle « union des signalés » de T02 : ces "
                         "sites ne se voient que si un autre canal (D02, propagation) les fait entrer.",
    "limite_agregateur": "un agrégateur légitime au nom de presse locale reprend des titres : B02 + contenu font un dossier "
                         "S8. C'est voulu (S8 désigne des dossiers à approfondir, pas des faux sites) : l'analyste tranche.",
    "limite_protection_marque": "le média protège son propre nom sur une autre extension, avec son logo et ses articles : "
                                "S7 donne une alerte forte. Seul le domaine officiel est exclu ; les domaines défensifs du "
                                "même éditeur ne sont connus de personne. L'analyste tranche (titulaire du domaine).",
}


def univers(jeu: Path) -> dict:
    f = jeu / "univers.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"univers": "fictif", "calcule_le": CALCULE_LE}


def contexte_fictif(jeu: Path, nav) -> dict:
    """Contexte de la chaîne. Univers « reel » : nos références telles quelles (contexte_par_defaut : CPPAP, A05,
    A06, corpus data/rss/) et la banque A09 ; univers « fictif » : références inventées du jeu."""
    from eidolon import config, pipeline
    from eidolon.indices import nom, visuel
    u = univers(jeu)
    fictifs = pipeline.lire_fictifs(jeu / "candidats.jsonl")
    lire = pipeline.lecteur_fictif(json.loads((jeu / "sites.json").read_text(encoding="utf-8")), fictifs)

    def capturer(hote):
        return nav.capturer_url((jeu / "pages" / hote / "index.html").resolve().as_uri())

    if u["univers"] == "reel":
        ctx = pipeline.contexte_par_defaut(u["calcule_le"])
        ctx["lire_site"] = lire
        v = visuel.construire_contexte(visuel.LOGOS, ocr=False, juge=False)
        v.capturer = capturer
        ctx["visuel"] = v
        return ctx, fictifs
    ici = RACINE / "src" / "eidolon" / "reference"
    ctx = pipeline.contexte_par_defaut(CALCULE_LE, corpus_rss_dossier=jeu / "pas_de_rss")
    ctx["b01"] = nom.construire_contexte(config.RACINE, csv_complementaires={
        "institutions": ici / "institutions.csv", "medias_etrangers": ici / "medias_etrangers.csv",
        "fictifs": jeu / "references_fictives.csv"})
    ctx["corpus"] = [json.loads(l) for l in (jeu / "corpus.jsonl").read_text(encoding="utf-8").splitlines() if l]
    ctx["lire_site"] = lire
    v = visuel.construire_contexte(jeu / "logos", ocr=False, juge=False)
    v.capturer = capturer
    ctx["visuel"] = v
    return ctx, fictifs


def lancer(jeu: Path, priorisation: bool):
    os.environ["EIDOLON_SCORE"] = "corroboration"
    os.environ["EIDOLON_S8"] = "1"
    os.environ["EIDOLON_PRIORISATION"] = "1" if priorisation else "0"
    from eidolon import pipeline
    from eidolon.indices import visuel
    with visuel.Navigateur(robots=False) as nav:
        ctx, fictifs = contexte_fictif(jeu, nav)
        t0 = time.time()
        res = pipeline.executer(contexte=ctx, fictifs=fictifs)
        duree = time.time() - t0
    pipeline.ecrire(res, jeu / "sortie")
    return res, duree


# ---------------------------------------------------------------- lecture des résultats
def tableau_sites(res, jeu: Path) -> list[dict]:
    cle = {l["domaine"]: l for l in csv.DictReader(open(jeu / "cle.csv", encoding="utf-8"))}
    ev = defaultdict(dict)
    for e in res.evidences:
        d = e.id_candidat.removeprefix("cand:")
        ancien = ev[d].get(e.indice)
        if ancien is None or (e.valeur or 0) > (ancien.valeur or 0):
            ev[d][e.indice] = e
    s8 = {x["id_candidat"].removeprefix("cand:"): x for x in res.second_axe}
    lignes = []
    for a in res.alertes:
        d = a.id_candidat.removeprefix("cand:")
        k = cle[d]
        x = s8.get(d, {})
        voie = next((v for v in ("dossier corroboré", "preuve unique forte", "piste média inventé") if v in a.explication),
                    None)
        ligne = {"domaine": d, "cible": k.get("cible", ""), "scenario": k["scenario"], "attendu": k["attendu"], "explication_jeu": k["explication"],
                 "s7": a.indice_usurpation, "alerte_s7": a.alerte, "voie_s7": voie,
                 "s8": x.get("note", 0.0), "dossier_s8": bool(x.get("dossier", False))}
        for i in ("nom", "commune_presse", "infra", "contenu", "visuel"):
            e = ev[d].get(i)
            ligne[i] = "—" if e is None else (f"{e.valeur:.2f}" if e.statut == "calculé" else
                                              "0" if e.statut == "absent" else
                                              "filtré" if (e.raison == "filtré") else str(e.statut))
        ligne["obtenu"] = "S7" if a.alerte else "S8" if ligne["dossier_s8"] else "aucun"
        ligne["conforme"] = ligne["obtenu"] == k["attendu"]
        lignes.append(ligne)
    return lignes


def _num(x: str) -> float:
    try:
        return float(x)
    except ValueError:
        return 0.0


def expliquer(l: dict) -> str:
    """Pourquoi un site attendu en S7 ou S8 n'a pas eu la décision attendue (écart non prévu par le jeu)."""
    nom, vis, cont, b02, inf = (_num(l[k]) for k in ("nom", "visuel", "contenu", "commune_presse", "infra"))
    if l["attendu"] == "S7" and l["obtenu"] != "S7":
        if l["visuel"] not in ("—", "filtré") and vis == 0 and l["scenario"].endswith(("logo", "seul")):
            return ("logo copié non reconnu par B05 (aucune zone retenue ou similarité sous 0,87) ; sans visuel ni nom "
                    "≥ 0,90, S7 reste sous 75")
        return (f"nom {nom:.2f} (sous le seuil de preuve unique 0,90), visuel {vis:.2f} : S7 = {l['s7'] or 0:.0f}, sous 75 ; "
                f"S8 = {l['s8']:.0f} avec {sum(v > 0 for v in (b02, inf, cont))} famille(s) (il en faut deux)")
    if l["attendu"] == "S8" and l["obtenu"] == "S7":
        return "un indice principal de S7 (nom ou visuel) s'allume aussi : voir le détail"
    return "voir le détail"


def rapport(lignes: list[dict], res, duree: float, priorisation: bool, reel: bool = False) -> str:
    from eidolon.score import regles_corroboration, second_axe
    from eidolon.indices import contenu, visuel, nom, infra, commune_presse
    v = {m.NOM: m.VERSION for m in (nom, commune_presse, infra, contenu, visuel)}
    if reel:
        titre = "# C03 : test de bout en bout, sites fictifs comparés à nos vraies références"
        jeu = (f"({len(lignes)} sites, **tous fictifs** et jamais en ligne, dont une partie imite six de nos vrais médias "
               "de référence ; comparés à nos références réelles : CPPAP, A05, A06 pour B01, corpus RSS A08 pour B04, "
               "banque de logos A09 publique pour B05). ")
    else:
        titre = "# C03 : test de bout en bout sur des sites fictifs"
        jeu = f"({len(lignes)} sites, **tous fictifs** : médias de référence, logos, articles et sites inventés). "
    r = [titre, "",
         f"Produit par `evaluation/c03_fictif.py` le {date.today().isoformat()} sur le jeu de `evaluation/jeu_fictif.py` "
         + jeu +
         f"S7 `{regles_corroboration.charger_config()['version']}`, S8 `{second_axe.charger_config()['version']}`, "
         f"priorisation P {'activée' if priorisation else 'désactivée'}. Indices : "
         + ", ".join(f"{k} `{x}`" for k, x in v.items()) + f". Durée de la chaîne : {duree:.0f} s.", "",
         "**Ce test vérifie que le code fait ce qu'on attend, scénario par scénario.** Il ne mesure pas la détection "
         "sur de vraies campagnes : les sites ont été écrits en connaissant les indices.", "",
         ("Les pages des sites fictifs sont ouvertes en `file://` par le navigateur de B05 (sans OCR ni juge) et leurs "
          "titres servis à B04 : aucun site suspect n'est lu en ligne. Les domaines qui imitent un vrai média ne sont "
          "pas écrits dans ce rapport (« imitation de … ») : ce sont des noms inventés, qui peuvent exister par hasard."
          if reel else
          "Seules les entrées extérieures sont fictives (références de B01 complétées, corpus de B04, banque de logos "
          "de B05, pages ouvertes en `file://` par le navigateur de B05, sans OCR ni juge).")
         + " Tout le reste est le code de la chaîne : sources, indices, retenue des candidats, S7, S8, écriture des "
         "sorties.", "",
         "## Résultat par scénario", "",
         "| scénario | attendu | n | alerte S7 | dossier S8 | aucune décision | conformes |", "|---|---|---|---|---|---|---|"]
    par = defaultdict(list)
    for l in lignes:
        par[(l["scenario"], l["attendu"])].append(l)
    ordre = sorted(par, key=lambda k: ({"S7": 0, "S8": 1, "aucun": 2}[k[1]], k[0]))
    for k in ordre:
        g = par[k]
        n = len(g)
        r.append(f"| {k[0]} | {k[1]} | {n} | {sum(x['alerte_s7'] for x in g)} | {sum(x['dossier_s8'] for x in g)} | "
                 f"{sum(x['obtenu'] == 'aucun' for x in g)} | **{sum(x['conforme'] for x in g)}/{n}** |")
    tot = Counter((l["attendu"], l["obtenu"]) for l in lignes)
    r += ["", "## Matrice attendu × obtenu", "", "| attendu \\ obtenu | S7 | S8 | aucun |", "|---|---|---|---|"]
    for a in ("S7", "S8", "aucun"):
        r.append(f"| {a} | {tot[(a, 'S7')]} | {tot[(a, 'S8')]} | {tot[(a, 'aucun')]} |")
    ecarts = [l for l in lignes if not l["conforme"]]
    r += ["", "## Lecture des écarts", ""]
    for sc in sorted({l["scenario"] for l in ecarts}):
        n = sum(l["scenario"] == sc for l in ecarts)
        texte = LECTURE.get(sc) or " ; ".join(sorted({expliquer(l) for l in ecarts if l["scenario"] == sc}))
        r.append(f"- **{sc}** ({n}) : {texte}")
    if any(l["visuel"] not in ("—", "0", "filtré") and l["scenario"].startswith("s8") for l in ecarts):
        r.append("- **visuel sur un média inventé** : le modèle siamois rapproche deux logos-mots de même style "
                 "(similarité juste au-dessus du seuil 0,87). En production, l'OCR ou le juge écarte ces paires ; ils "
                 "sont désactivés ici (aucune image envoyée à un tiers). S7 additionne alors ce visuel et un contenu repris "
                 "d'un autre média : la cohérence des identités ne relie que nom et visuel, jamais le contenu.")
    r += ["", "## Détail (hors sites ordinaires)", "",
          "Valeurs des indices : nombre = calculé, 0 = absent, « filtré » = indice coûteux non lancé (candidat non retenu).",
          "", "| domaine | scénario | nom | B02 | infra | contenu | visuel | S7 | voie S7 | S8 | obtenu | attendu |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for l in sorted((l for l in lignes if l["scenario"] != "ordinaire"), key=lambda l: (l["attendu"], l["scenario"])):
        s7 = "—" if l["s7"] is None else f"{l['s7']:.0f}"
        marque = "" if l["conforme"] else " ✗"
        nom_site = (f"site officiel {l['cible']}" if l["scenario"] == "limite_media_officiel" else
                    f"imitation de {l['cible']}" if reel and l["cible"] else l["domaine"])
        r.append(f"| {nom_site} | {l['scenario']} | {l['nom']} | {l['commune_presse']} | {l['infra']} | "
                 f"{l['contenu']} | {l['visuel']} | {s7} | {l['voie_s7'] or ''} | {l['s8']:.0f} | "
                 f"{l['obtenu']}{marque} | {l['attendu']} |")
    ordinaires = [l for l in lignes if l["scenario"] == "ordinaire"]
    r += ["", f"Sites ordinaires : {len(ordinaires)}, dont {sum(l['obtenu'] != 'aucun' for l in ordinaires)} avec une "
          f"décision. Candidats retenus pour les indices coûteux : {res.bilan.get('retenus')}.", ""]
    return "\n".join(r)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jeu", type=Path, default=JEU)
    ap.add_argument("--priorisation", action="store_true", help="activer la priorisation P (EIDOLON_PRIORISATION=1)")
    a = ap.parse_args()
    if not (a.jeu / "candidats.jsonl").exists():
        sys.exit(f"{a.jeu} vide : lancer d'abord .venv/bin/python -I evaluation/jeu_fictif.py")
    res, duree = lancer(a.jeu, a.priorisation)
    lignes = tableau_sites(res, a.jeu)
    reel = univers(a.jeu)["univers"] == "reel"
    sortie = RAPPORT_REEL if reel else RAPPORT
    sortie.write_text(rapport(lignes, res, duree, a.priorisation, reel), encoding="utf-8")
    ok = sum(l["conforme"] for l in lignes)
    print(f"{ok}/{len(lignes)} sites conformes à l'attendu ; chaîne {duree:.0f} s → {sortie.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
