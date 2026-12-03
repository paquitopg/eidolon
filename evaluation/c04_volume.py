"""C04 : volumes de la chaîne T02 sur données réelles (Afnic, certstream), par indice, recouvrements et coût.

Ce script MESURE la chaîne telle qu'elle est sur `main` : il n'ajuste aucun seuil, ne modifie aucun indice
ni le score, et ne lit aucune vérité terrain pour les volumes (le rejeu historique d'A07b est lu à part,
par la sous-commande `historique`, pour la couverture des politiques de sélection).

    python evaluation/c04_volume.py afnic      --sortie DIR            # les journées Afnic de data/afnic/quotidien/
    python evaluation/c04_volume.py certstream --jour 2026-12-02 --sortie DIR [--agregats-seulement 14 20]
    python evaluation/c04_volume.py passage    --source certstream --fichier F --sortie DIR   # un passage (interne)
    python evaluation/c04_volume.py parite     --sortie DIR            # mode par lots == pipeline.analyser ?
    python evaluation/c04_volume.py historique --rejeu data/evaluation/rejeu --sortie DIR
    python evaluation/c04_volume.py synthese   --sortie DIR            # tableaux agrégés, politiques, budgets
    python evaluation/c04_volume.py c05        --sortie DIR            # échantillons masqués pour la revue C05
    python evaluation/c04_volume.py scores     --sortie DIR            # V0.9.0 / sans appoint / appoint monotone
    python evaluation/c04_volume.py chiffres   --sortie DIR            # chiffres clés + evaluation/c04_volume.md

Un passage = une journée Afnic ou une heure de certstream : c'est l'unité que la chaîne traite (la fenêtre de
B03 est le passage). Chaque passage tourne dans son propre processus (mémoire mesurée proprement) et écrit :
- `passages/<id>.parquet` : une ligne par candidat (statut, force et valeur de chaque indice, retenu, score,
  alerte levée) ; sans le nom de domaine pour un passage « agrégats seulement » (heure réservée) ;
- `passages/<id>.json`   : bilan A07, temps et mémoire par étape, avertissements, versions.

Garanties (voir COMPTE_RENDU_C04) :
- mode strict des ressources (EIDOLON_RESSOURCES_STRICTES=1) : un dictionnaire absent ou différent arrête tout ;
- aucun accès réseau : les sockets sont bloquées dans le processus ; B04 reçoit `corpus = None` (non calculé,
  « entrée manquante », comme dans evaluation/rejeu.py) et ne visite donc aucun site (F02) ;
- mode par lots : les indices peu coûteux tournent par lots de candidats, mais B03 voit toute la fenêtre du
  passage (contexte["fenetre"]) ; le résultat est identique à pipeline.analyser (sous-commande `parite`) ;
- un objet Alert n'est pas une alerte : `alerte_levee` = Alert.alerte (seuil franchi), `note` = indice calculé.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("EIDOLON_RESSOURCES_STRICTES", "1")  # avant tout import d'eidolon

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "src"), str(RACINE / "scripts")]

VERSION = "c04-0.1.2"
TAILLE_LOT = 50_000
SEL_CLE = b"eidolon-c04"  # clé de hachage des domaines : recouvrements sans exposer les noms

# Heures certstream à ne traiter qu'en agrégats : réservées (protocole B01, R3) ou déjà consommées par le test
# de B02 « en agrégats seulement ». Aucun nom de domaine n'en sort, aucun échantillon C05 n'y est tiré.
AGREGATS_SEULEMENT = {"2026-12-02/14": "B02-T2 (agrégats seulement)", "2026-12-01/22": "B02-T1 (agrégats seulement)"}
# Heures réservées à B01 : jamais ouvertes par C04, même en agrégats (décision de Rose, 2026-12-03 : R3 reste intacte ;
# la journée C04 porte donc sur 23 heures du 02/12).
INTERDITES = {"2026-12-02/20": "B01-R3", "2026-12-03/01": "B01-R5", "2026-12-03/04": "B01-R4", "2026-12-03/05": "B01-R6"}
DEVELOPPEMENT = {"2026-12-02/09", "2026-12-02/10", "2026-12-02/11", "2026-12-02/13"}  # examinées pendant B01/B02
CONSOMMEES_B01 = {"2026-12-02/03", "2026-12-02/16"}  # test unique de B01 v0.3.0 (R1, R2)


# ------------------------------------------------------------------ garde réseau
def bloquer_reseau() -> None:
    """Toute tentative de connexion lève une erreur : aucun site visité, aucun DNS."""
    import socket

    def refus(*_a, **_k):
        raise OSError("C04 : accès réseau interdit pendant l'évaluation (F02)")
    socket.socket.connect = refus
    socket.socket.connect_ex = refus
    socket.create_connection = refus
    socket.getaddrinfo = refus


# ------------------------------------------------------------------ mesure du temps et de la mémoire
class Mesure:
    """Temps (mur, CPU) et mémoire résidente (avant, après, pic échantillonné toutes les 20 ms) d'une étape."""

    def __init__(self):
        import psutil
        self.p = psutil.Process()
        self.etapes: dict[str, dict] = {}

    def __call__(self, nom: str):
        return _Etape(self, nom)


class _Etape:
    def __init__(self, m: Mesure, nom: str):
        self.m, self.nom = m, nom

    def __enter__(self):
        self.avant = self.m.p.memory_info().rss
        self.pic, self.fin = self.avant, False
        self.t, self.cpu = time.perf_counter(), time.process_time()

        def echantillonner():
            while not self.fin:
                self.pic = max(self.pic, self.m.p.memory_info().rss)
                time.sleep(0.02)
        self.th = threading.Thread(target=echantillonner, daemon=True)
        self.th.start()
        return self

    def __exit__(self, *exc):
        mur, cpu = time.perf_counter() - self.t, time.process_time() - self.cpu
        self.fin = True
        self.th.join()
        apres = self.m.p.memory_info().rss
        e = self.m.etapes.setdefault(self.nom, {"secondes": 0.0, "cpu_secondes": 0.0, "appels": 0,
                                                "rss_pic_mo": 0.0, "rss_apres_mo": 0.0})
        e["secondes"] += mur
        e["cpu_secondes"] += cpu
        e["appels"] += 1
        e["rss_pic_mo"] = max(e["rss_pic_mo"], max(self.pic, apres) / 2**20)
        e["rss_apres_mo"] = apres / 2**20
        return False


def pic_processus_mo() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 2**20 if platform.system() == "Darwin" else r / 2**10  # octets sur macOS, kio sous Linux


# ------------------------------------------------------------------ versions et empreinte
def sha(p: Path, n: int = 12) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:n]


def versions() -> dict:
    """Ce qui détermine les résultats : commit, fichiers des indices et du score, ressources, options."""
    from eidolon.contract import VERSION_CONTRAT
    from eidolon.indices import commune_presse, contenu, infra, nom
    from eidolon.reference import dictionnaires
    from eidolon.score.regles_v0 import charger_config
    src = RACINE / "src" / "eidolon"
    cfg = charger_config()
    try:
        commit = subprocess.run(["git", "-C", str(RACINE), "rev-parse", "HEAD"], capture_output=True, text=True,
                                check=True).stdout.strip()
        sale = bool(subprocess.run(["git", "-C", str(RACINE), "status", "--porcelain", "--", "src", "scripts"],
                                   capture_output=True, text=True).stdout.strip())
    except Exception:  # noqa: BLE001
        commit, sale = "inconnu", None
    fichiers = ["pipeline.py", "contract.py", "indices/nom.py", "indices/commune_presse.py", "indices/infra.py",
                "indices/contenu.py", "indices/visuel.py", "score/regles_v0.py", "score/regles_v0.toml",
                "sources/normalisation.py", "sources/afnic.py", "sources/certstream.py", "reference/charger.py",
                "reference/institutions.csv", "reference/medias_etrangers.csv",
                "indices/b02_ressources/modele_ml.json", "indices/b02_ressources/lexique_media.csv"]
    ressources = {"psl": sorted(p.name for p in (RACINE / "data" / "reference" / "psl").iterdir()),
                  "cppap": sorted(p.name for p in (RACINE / "data" / "processed" / "cppap").iterdir()),
                  "geo_variants": sha(RACINE / "data/processed/cog/2026/geo_variants.parquet"),
                  "dictionnaires": dictionnaires.etat(RACINE)}
    return {"c04": VERSION, "commit": commit, "src_modifie": sale, "contrat": VERSION_CONTRAT,
            "indices": {"nom": nom.VERSION, "commune_presse": commune_presse.VERSION, "infra": infra.VERSION,
                        "contenu": contenu.VERSION, "visuel": "pas-construit"},
            "score": {"version": cfg["version"], "seuil": cfg["seuil_alerte"], "poids": cfg["poids"],
                      "appoint": cfg["appoint"]},
            "b02_ml": os.environ.get("EIDOLON_B02_ML", "défaut (ML_PAR_DEFAUT=%s)" % commune_presse.ML_PAR_DEFAUT),
            "strict": os.environ.get("EIDOLON_RESSOURCES_STRICTES"),
            "fichiers": {f: sha(src / f) for f in fichiers}, "ressources": ressources,
            "python": platform.python_version()}


def empreinte(v: dict) -> str:
    """Résumé de ce qui rend deux résultats comparables (réutilisation d'un passage déjà calculé)."""
    cle = {k: v[k] for k in ("commit", "contrat", "indices", "score", "b02_ml", "strict", "fichiers", "ressources")}
    cle["c04"] = VERSION.rsplit(".", 1)[0]  # un correctif de C04 qui ne change pas les colonnes garde l'empreinte
    return hashlib.sha256(json.dumps(cle, sort_keys=True).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ une ligne par candidat
def cle_domaine(d: str) -> str:
    return hashlib.blake2b(d.encode(), digest_size=8, key=SEL_CLE).hexdigest()


def _sv(x):
    return None if x is None else getattr(x, "value", x)


def resumer(candidats, evidences, alertes, retenus_ids, agregats: bool) -> list[dict]:
    """Une ligne par candidat : l'Evidence retenue par le score (_par_indice) pour chaque indice, et l'alerte."""
    from collections import defaultdict

    from eidolon.contract import Statut
    from eidolon.score.regles_v0 import _par_indice
    par_c = defaultdict(list)
    for e in evidences:
        par_c[e.id_candidat].append(e)
    alerte_de = {a.id_candidat: a for a in alertes}
    lignes = []
    for c in candidats:
        evs = par_c.get(c.id_candidat, [])
        choix = _par_indice(evs)
        a = alerte_de[c.id_candidat]
        obs = c.observations
        r = {"cle": cle_domaine(c.domaine_enregistrable),
             "domaine": None if agregats else c.domaine_enregistrable,
             "suffixe": c.domaine_enregistrable.split(".", 1)[1] if "." in c.domaine_enregistrable else "",
             "premiere_obs": min(o.observe_le for o in obs), "jour_alerte": a.jour_alerte,
             "n_hotes": len(c.noms_hote), "n_obs": len(obs),
             "a_certificat": any(o.certificat and o.certificat.get("serie") for o in obs),
             "retenu": c.id_candidat in retenus_ids,
             "note": a.indice_usurpation, "alerte_levee": bool(a.alerte),
             "contrib_nom": (a.contributions or {}).get("nom"), "contrib_infra": (a.contributions or {}).get("infra"),
             "n_erreurs": sum(1 for e in evs if e.statut == Statut.ERREUR),
             "indices_en_erreur": ",".join(sorted({e.indice for e in evs if e.statut == Statut.ERREUR})) or None}
        for nom, court in (("nom", "nom"), ("commune_presse", "b02"), ("infra", "infra"),
                           ("contenu", "contenu"), ("visuel", "visuel")):
            e = choix.get(nom)
            r[f"{court}_statut"] = _sv(e.statut) if e else "sans_evidence"
            r[f"{court}_force"] = _sv(e.force) if e else None
            r[f"{court}_valeur"] = e.valeur if e else None
            r[f"{court}_raison"] = _sv(e.raison) if e else None
        e = choix.get("nom")
        d = (e.details or {}) if e else {}
        r["nom_type"] = d.get("type")
        r["nom_ambigue"] = d.get("ambigue")
        r["nom_cible"] = None if agregats else (e.cible if e else None)
        # B02 : variante « règles seules » (sans ML) déduite des détails de chaque nom d'hôte
        dets = [x.details or {} for x in evs if x.indice == "commune_presse" and x.statut in (Statut.CALCULE, Statut.ABSENT)]
        vd = [x.get("valeur_deterministe") for x in dets if x.get("valeur_deterministe") is not None]
        sm = [x.get("score_ml") for x in dets if x.get("score_ml") is not None]
        r["b02_valeur_det"] = max(vd) if vd else None
        r["b02_score_ml"] = max(sm) if sm else None
        r["b02_ml_seul"] = any("ml_seul" in (x.get("drapeaux") or []) for x in dets)
        r["b02_motif"] = (choix["commune_presse"].details or {}).get("motif") if "commune_presse" in choix else None
        e = choix.get("infra")
        faits = sorted({p["fait"] for p in ((e.details or {}).get("preuves", []) if e else [])})
        r["infra_faits"] = ",".join(faits) or None
        r["infra_nb_lies"] = (e.details or {}).get("nb_lies") if e else None
        lignes.append(r)
    return lignes


# ------------------------------------------------------------------ la chaîne, par lots
EVIDENCE_SCHEMA = None


def ecrire_evidence_compactes(writer_ref: list, chemin: Path, evidences) -> None:
    """Evidence compactes (une ligne par Evidence, tous statuts) : de quoi rejouer n'importe quel score qui lit
    statut, force et valeur, sans recalculer les indices. Ni nom de domaine ni nom d'hôte : des clés de hachage."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    t = pa.table({
        "cle": [cle_domaine(e.id_candidat.removeprefix("cand:")) for e in evidences],
        "cle_hote": [cle_domaine(e.nom_hote) for e in evidences],
        "indice": pa.array([e.indice for e in evidences]).dictionary_encode(),
        "version_indice": pa.array([e.version_indice for e in evidences]).dictionary_encode(),
        "statut": pa.array([_sv(e.statut) for e in evidences]).dictionary_encode(),
        "force": pa.array([_sv(e.force) for e in evidences], pa.string()).dictionary_encode(),
        "valeur": pa.array([e.valeur for e in evidences], pa.float64()),
        "raison": pa.array([_sv(e.raison) for e in evidences], pa.string()).dictionary_encode()})
    if not writer_ref:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        writer_ref.append(pq.ParquetWriter(chemin, t.schema, compression="zstd"))
    writer_ref[0].write_table(t)


def analyser_par_lots(candidats, contexte, mesure: Mesure, taille: int, agregats: bool, tenir_evidence=False,
                      evidence_vers: Path | None = None):
    """Même calcul que pipeline.analyser (indices peu coûteux, retenir, coûteux, score), lot par lot.
    B03 calcule ses groupes sur tout le passage : contexte["fenetre"] = tous les candidats.
    `evidence_vers` : fichier Parquet où garder les Evidence compactes (rejeu des méthodes de score)."""
    writer: list = []
    from eidolon import pipeline
    from eidolon.contract import Raison, Statut
    from eidolon.score.regles_v0 import scorer
    contexte = {**contexte, "fenetre": candidats}
    lignes, compte, gardes = [], Counter(), ([], [])
    for i in range(0, len(candidats), taille):
        lot = candidats[i:i + taille]
        evidences = []
        for nom in pipeline.RAPIDES:
            with mesure(f"indice:{nom}"):
                evidences += pipeline.lancer_indice(nom, lot, contexte)
        with mesure("retenir"):
            retenus = pipeline.retenir(lot, evidences)
            ids = {c.id_candidat for c in retenus}
            ecartes = [c for c in lot if c.id_candidat not in ids]
        for nom in pipeline.COUTEUX:
            with mesure(f"indice:{nom}"):
                evidences += pipeline.lancer_indice(nom, retenus, contexte)
                module = pipeline._module(nom)
                if module is not None:
                    evidences += pipeline._sans_calcul(nom, module.VERSION, ecartes, Statut.NON_CALCULE.value,
                                                       contexte["calcule_le"], raison=Raison.FILTRE.value,
                                                       explication="Écarté par les indices rapides : indice coûteux non lancé.")
                else:
                    evidences += pipeline.lancer_indice(nom, ecartes, contexte)
        with mesure("score"):
            alertes = scorer(evidences, lot)
        with mesure("resume"):
            lignes += resumer(lot, evidences, alertes, ids, agregats)
            for e in evidences:
                compte[f"{e.indice} : {_sv(e.statut)}"] += 1
            compte["evidence"] += len(evidences)
        if evidence_vers is not None:
            with mesure("ecriture_evidence"):
                ecrire_evidence_compactes(writer, evidence_vers, evidences)
        if tenir_evidence:
            gardes[0].extend(evidences)
            gardes[1].extend(alertes)
        del evidences, alertes
    if writer:
        writer[0].close()
    return lignes, compte, gardes


def contexte_c04() -> dict:
    from eidolon import pipeline
    from eidolon.reference import dictionnaires
    dictionnaires.controler(RACINE, strict=True, indice="C04")  # strict, quoi que dise l'environnement
    ctx = pipeline.contexte_par_defaut()
    ctx["corpus"] = None  # B04 : aucun site visité (F02) → « non calculé : entrée manquante »
    return ctx


# ------------------------------------------------------------------ un passage
def id_passage(source: str, fichier: Path) -> str:
    f = Path(fichier)
    if source == "afnic":
        return f"afnic_{f.name[:8]}"
    return f"certstream_{f.parent.name}_{f.name[:2]}"


def heure_de(fichier: Path) -> str:
    f = Path(fichier)
    return f"{f.parent.name}/{f.name[:2]}"


def passage(source: str, fichier: Path, sortie: Path, taille: int, agregats: bool) -> dict:
    import warnings
    if source == "certstream" and heure_de(fichier) in INTERDITES:  # avant toute lecture du fichier
        sys.exit(f"{heure_de(fichier)} est réservée ({INTERDITES[heure_de(fichier)]}) : C04 ne l'ouvre pas")

    import pandas as pd
    bloquer_reseau()
    from eidolon.sources import construire_candidats
    mesure = Mesure()
    pid = id_passage(source, fichier)
    debut = time.perf_counter()
    with mesure("contexte"):
        ctx = contexte_c04()
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        with mesure("a07_sources"):
            kw = {"afnic": [fichier]} if source == "afnic" else {"certstream": [fichier]}
            candidats, bilan = construire_candidats(**kw)
        with mesure("infra_index_fenetre_une_fois"):  # coût d'une construction des groupes de B03 (lots : une par lot)
            from eidolon.indices import infra
            infra._Index(candidats)
        lignes, compte, _ = analyser_par_lots(candidats, ctx, mesure, taille, agregats,
                                              evidence_vers=sortie / "evidence" / f"{pid}.parquet")
    total = time.perf_counter() - debut
    df = pd.DataFrame(lignes)
    df.insert(0, "passage", pid)
    df.insert(1, "source", source)
    df.insert(2, "heure", heure_de(fichier) if source == "certstream" else None)
    (sortie / "passages").mkdir(parents=True, exist_ok=True)
    df.to_parquet(sortie / "passages" / f"{pid}.parquet", index=False)
    v = versions()
    info = {"passage": pid, "source": source, "fichier": str(Path(fichier).relative_to(RACINE / "data"))
            if Path(fichier).is_relative_to(RACINE / "data") else Path(fichier).name,
            "fichier_octets": Path(fichier).stat().st_size, "fichier_sha256": sha(fichier, 64),
            "agregats_seulement": agregats, "taille_lot": taille,
            "bilan_a07": dict(bilan), "evidence": dict(compte), "candidats": len(candidats),
            "etapes": mesure.etapes, "secondes_total": total, "rss_pic_processus_mo": pic_processus_mo(),
            "avertissements": list(ctx.get("avertissements", [])) + sorted({f"{x.category.__name__} : {x.message}"
                                                                             for x in w})[:20],
            "versions": v, "empreinte": empreinte(v), "calcule_le": ctx["calcule_le"],
            "fini_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    (sortie / "passages" / f"{pid}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1, default=str))
    return info


def lancer_passages(source: str, fichiers: list[Path], sortie: Path, taille: int, agregats: set[str],
                    forcer: bool = False) -> None:
    """Un sous-processus par passage. Réutilise un passage déjà calculé avec la même empreinte."""
    bloquer_reseau()
    attendu = empreinte(versions())
    for f in fichiers:
        pid = id_passage(source, f)
        js = sortie / "passages" / f"{pid}.json"
        if js.exists() and not forcer:
            ancien = json.loads(js.read_text())
            if (ancien.get("empreinte") == attendu and (sortie / "passages" / f"{pid}.parquet").exists()
                    and (sortie / "evidence" / f"{pid}.parquet").exists()):
                print(f"{pid} : réutilisé (même empreinte {attendu})")
                continue
            print(f"{pid} : empreinte {ancien.get('empreinte')} (attendue {attendu}) ou Evidence absentes : recalcul")
        cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "passage", "--source", source, "--fichier", str(f),
               "--sortie", str(sortie), "--taille-lot", str(taille)]
        if source == "certstream" and heure_de(f) in agregats:
            cmd.append("--agregats")
            journaliser_acces(sortie, heure_de(f), attendu)
        t = time.time()
        r = subprocess.run(cmd, env={**os.environ, "PYTHONPATH": f"{RACINE / 'src'}:{RACINE / 'scripts'}"})
        if r.returncode:
            (sortie / "passages").mkdir(parents=True, exist_ok=True)
            (sortie / "passages" / f"{pid}.echec.json").write_text(json.dumps(
                {"passage": pid, "code_retour": r.returncode, "secondes": time.time() - t}))
            print(f"{pid} : ÉCHEC (code {r.returncode})")
            continue
        info = json.loads(js.read_text())
        print(f"{pid} : {info['candidats']} candidats en {info['secondes_total']:.0f} s, "
              f"pic {info['rss_pic_processus_mo']:.0f} Mo")


def journaliser_acces(sortie: Path, heure: str, emp: str) -> None:
    sortie.mkdir(parents=True, exist_ok=True)
    with open(sortie / "ACCES_HEURES_C04.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"heure": heure, "motif": AGREGATS_SEULEMENT.get(heure, "agrégats demandés"),
                            "acces_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "empreinte_c04": emp, "agregats_seulement": True,
                            "regle": "aucun nom de domaine écrit, aucun échantillon C05 tiré"}, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------ parité avec pipeline.analyser
def parite(sortie: Path, fichiers: list[tuple[str, Path]], taille: int) -> dict:
    """Le mode par lots donne-t-il exactement les mêmes Evidence et Alert que pipeline.analyser ?"""
    bloquer_reseau()
    from eidolon import pipeline
    from eidolon.contract import asdict
    from eidolon.sources import construire_candidats
    ctx = contexte_c04()
    res = []
    for source, f in fichiers:
        cands, _ = construire_candidats(**({"afnic": [f]} if source == "afnic" else {"certstream": [f]}))
        ref = pipeline.analyser(cands, ctx)
        _, _, (evs, als) = analyser_par_lots(cands, ctx, Mesure(), taille, True, tenir_evidence=True)

        def norm(xs):
            return sorted(json.dumps(asdict(x), sort_keys=True, default=str) for x in xs)
        ok_e, ok_a = norm(ref.evidences) == norm(evs), norm(ref.alertes) == norm(als)
        res.append({"source": source, "fichier": f.name, "candidats": len(cands), "taille_lot": taille,
                    "evidence_identiques": ok_e, "alertes_identiques": ok_a,
                    "n_evidence": len(ref.evidences), "n_alertes": len(ref.alertes)})
        print(res[-1])
    sortie.mkdir(parents=True, exist_ok=True)
    f = sortie / "parite_lots.json"
    anciens = json.loads(f.read_text()) if f.exists() else []
    garde = {(r["source"], r["fichier"], r["candidats"]) for r in res}
    res = [r for r in anciens if (r["source"], r["fichier"], r["candidats"]) not in garde] + res
    f.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    return res


# ------------------------------------------------------------------ ligne de commande
def main(argv=None) -> None:
    from eidolon import config
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("passage")
    p.add_argument("--source", choices=["afnic", "certstream"], required=True)
    p.add_argument("--fichier", type=Path, required=True)
    p.add_argument("--agregats", action="store_true")
    for nom in ("afnic", "certstream", "parite", "historique", "synthese", "c05", "c05-lot2", "scores", "chiffres", "b03-frontieres", "passage"):
        q = p if nom == "passage" else sp.add_parser(nom)
        q.add_argument("--sortie", type=Path, default=config.DATA / "evaluation" / "c04")
        q.add_argument("--taille-lot", type=int, default=TAILLE_LOT)
        if nom in ("afnic", "certstream"):
            q.add_argument("--forcer", action="store_true", help="recalculer même si l'empreinte est identique")
        if nom == "afnic":
            q.add_argument("--jours", nargs="*", help="AAAAMMJJ ; défaut : tous les fichiers de data/afnic/quotidien/")
        if nom == "certstream":
            q.add_argument("--jour", required=True, help="AAAA-MM-JJ")
            q.add_argument("--heures", nargs="*", help="HH ; défaut : 00 à 23")
            q.add_argument("--agregats-seulement", nargs="*", default=None,
                           help="HH à traiter sans aucun nom de domaine (défaut : la liste AGREGATS_SEULEMENT)")
        if nom == "parite":
            q.add_argument("--afnic", nargs="*", type=Path, default=[])
            q.add_argument("--certstream", nargs="*", type=Path, default=[])
        if nom == "b03-frontieres":
            q.add_argument("--heures-lots", nargs="*", help="HH : B03 relancé sans découpage sur ces heures entières")
        if nom == "historique":
            q.add_argument("--rejeu", type=Path, default=config.DATA / "evaluation" / "rejeu")
        if nom in ("c05", "c05-lot2"):
            q.add_argument("--graine", type=int, default=20261203)
            q.add_argument("--n", type=int, default=150, help="taille de chaque échantillon (retenus, non retenus)")
            q.add_argument("--heures-certstream", nargs="*", help="HH du 02/12 à échantillonner (défaut : toutes les admises)")
        if nom == "c05-lot2":
            q.add_argument("--lot", default="lot2", help="lot2a (heures disponibles), lot2b (heures suivantes), lot2")
    a = ap.parse_args(argv)

    if a.cmd == "passage":
        passage(a.source, a.fichier, a.sortie, a.taille_lot, a.agregats)
    elif a.cmd == "afnic":
        fichiers = sorted(config.AFNIC_QUOTIDIEN.glob("*_CREA_fr.txt"))
        if a.jours:
            fichiers = [f for f in fichiers if f.name[:8] in set(a.jours)]
        lancer_passages("afnic", fichiers, a.sortie, a.taille_lot, set(), a.forcer)
    elif a.cmd == "certstream":
        heures = a.heures or [f"{h:02d}" for h in range(24)]
        agregats = (set(AGREGATS_SEULEMENT) if a.agregats_seulement is None
                    else {f"{a.jour}/{h}" for h in a.agregats_seulement})
        fichiers, manquants = [], []
        for h in heures:
            cle = f"{a.jour}/{h}"
            if cle in INTERDITES:
                print(f"{cle} : réservée ({INTERDITES[cle]}), ignorée (jamais ouverte par C04)")
                continue
            f = config.CERTSTREAM / a.jour / f"{h}.jsonl.gz"
            (fichiers if f.exists() else manquants).append(f)
        if manquants:
            print(f"⚠ heures absentes de data/certstream : {[heure_de(m) for m in manquants]}")
        lancer_passages("certstream", fichiers, a.sortie, a.taille_lot, agregats, a.forcer)
    elif a.cmd == "parite":
        parite(a.sortie, [("afnic", f) for f in a.afnic] + [("certstream", f) for f in a.certstream], a.taille_lot)
    else:
        import c04_analyse  # tableaux, politiques, budgets, échantillons : evaluation/c04_analyse.py
        {"historique": c04_analyse.historique, "synthese": c04_analyse.synthese, "c05": c04_analyse.echantillons_c05,
         "scores": c04_analyse.scores, "chiffres": c04_analyse.chiffres, "c05-lot2": c04_analyse.c05_lot2,
         "b03-frontieres": c04_analyse.b03_frontieres}[
            a.cmd](a)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
