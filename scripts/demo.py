"""T04 : démo hors ligne reproductible. Mode d'emploi : docs/demo.md.

    python -I scripts/demo.py preparer   # la veille, avec le réseau : calcule l'instantané dans data/demo/
    python -I scripts/demo.py lancer     # le jour J, sans réseau : sert cet instantané dans l'interface

`preparer` fige tout ce qui change d'un passage à l'autre : l'heure de calcul, le corpus RSS (copié),
l'extrait de certstream (les N premières minutes d'une heure archivée) et la lecture des sites pour
l'indice de contenu (titres servis aux seuls candidats fictifs). Deux préparations avec les mêmes
entrées donnent les mêmes sorties une fois décompressées.

Rien n'est lu ni écrit dans data/out/ : la démo a ses sorties (data/demo/out/) et ses revues
(data/demo/revues.jsonl, vidées à chaque lancement).
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hmac
import json
import os
import shutil
import socket
import subprocess
import zlib
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data"
DEMO = DATA / "demo"
PY = sys.executable
FIXTURES = RACINE / "tests" / "fixtures" / "demo"
DIST = RACINE / "app" / "web" / "dist" / "index.html"

JOUR = "2026-12-01"
HEURE = "2026-12-02/12"
MINUTES = 10  # une préparation de 5 min ; une heure entière en prendrait environ 30
CALCULE_LE = "2026-12-02T13:00:00Z"
PORT = 8000
TITRES_REPRIS = 8  # titres du corpus copiés sur chaque site fictif, en plus de ses titres inventés


class Arret(Exception):
    """Une condition manquante : message clair, code de sortie 1."""


IDENTIFIANT_JURY = "jury"


def mot_de_passe_jury(fichier_env: Path = RACINE / ".env") -> str | None:
    """EIDOLON_DEMO_MOT_DE_PASSE : variable d'environnement, sinon ligne du .env (jamais versionné)."""
    if os.environ.get("EIDOLON_DEMO_MOT_DE_PASSE"):
        return os.environ["EIDOLON_DEMO_MOT_DE_PASSE"]
    if fichier_env.exists():
        for ligne in fichier_env.read_text(encoding="utf-8").splitlines():
            cle, _, valeur = ligne.strip().partition("=")
            if cle.strip() == "EIDOLON_DEMO_MOT_DE_PASSE" and valeur.strip():
                return valeur.strip().strip("'\"")
    return None


def avec_mot_de_passe(app, identifiant: str, mot_de_passe: str):
    """Toute l'interface (page, fichiers, API) derrière un identifiant et un mot de passe (HTTP Basic), pour
    l'ouvrir au jury sur l'adresse publique du service sans donner l'accès au service VSCode lui-même."""
    attendu = b"Basic " + base64.b64encode(f"{identifiant}:{mot_de_passe}".encode())

    async def asgi(scope, receive, send):
        if scope["type"] == "http":
            recu = next((v for k, v in scope["headers"] if k == b"authorization"), b"")
            if not hmac.compare_digest(recu, attendu):
                await send({"type": "http.response.start", "status": 401, "headers": [
                    (b"www-authenticate", b'Basic realm="eidolon", charset="UTF-8"'),
                    (b"content-type", b"text/plain; charset=utf-8")]})
                await send({"type": "http.response.body", "body": "Identifiant et mot de passe requis.".encode()})
                return
        await app(scope, receive, send)
    return asgi


# ------------------------------------------------------------------ préparer (la veille)
def extraire_certstream(source: Path, cible: Path, minutes: int) -> int:
    """Garde les lignes reçues pendant les `minutes` premières minutes de l'heure. Renvoie leur nombre.
    Tolère une archive tronquée ou une ligne corrompue, comme la chaîne : l'enregistreur peut laisser un
    .gz tronqué ou une dernière ligne JSON partielle, et la préparation de la démo du jury ne doit jamais
    planter là-dessus (sinon la veille, plus de démo)."""
    limite, n = None, 0
    cible.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(source, "rb") as f, gzip.GzipFile(cible, "wb", mtime=0) as extrait:
        try:
            for ligne in f:
                try:
                    recu = json.loads(ligne)["recu"]
                except (ValueError, KeyError, TypeError):
                    continue  # ligne vide ou JSON partiel (enregistreur arrêté en plein vol) : ignorée
                limite = limite or (recu // 3600 * 3600 + minutes * 60)
                if recu < limite:
                    extrait.write(ligne)
                    n += 1
        except (EOFError, gzip.BadGzipFile, zlib.error):
            pass  # archive tronquée : on garde ce qui a pu être lu avant la coupure
    return n


def copier_rss(source: Path, cible: Path, calcule_le: str, jours: int = 7) -> int:
    """Copie figée des fichiers du corpus RSS dans la fenêtre de l'indice de contenu, faite une seule fois :
    l'archiveur complète encore les jours passés (articles en retard), une nouvelle copie changerait la démo."""
    if cible.exists():
        return len(list(cible.glob("*.jsonl.gz")))
    en_cours = cible.with_name(cible.name + ".en-cours")  # une copie interrompue n'est jamais figée
    shutil.rmtree(en_cours, ignore_errors=True)
    en_cours.mkdir(parents=True)
    fin = datetime.fromisoformat(calcule_le)
    copies = 0
    for k in range(jours + 1):
        f = source / f"{(fin - timedelta(days=k)).date().isoformat()}.jsonl.gz"
        if f.exists():
            shutil.copyfile(f, en_cours / f.name)
            copies += 1
    if not copies:
        shutil.rmtree(en_cours)
        raise Arret(f"aucun fichier du corpus RSS dans les {jours} jours avant {calcule_le} ({source})")
    en_cours.rename(cible)
    return copies


def sites_par_defaut(corpus: list[dict], fictifs: dict[str, list[str]]) -> dict[str, list[str]]:
    """Sites fictifs : titres inventés des fixtures plus des titres du corpus recopiés à l'identique.
    Choix déterministe (titres triés) ; jamais versionné, car il contient des titres de presse."""
    titres = sorted({a["titre"] for a in corpus if len(a["titre"]) >= 40})
    k = max(len(fictifs), 1)
    return {d: titres[i::k][:TITRES_REPRIS] + inventes for i, (d, inventes) in enumerate(sorted(fictifs.items()))}


def verifier_encodeur() -> None:
    """Le modèle de l'indice de contenu doit se charger sans réseau, sinon chaque candidat retenu
    échouerait un par un (relance domaine par domaine de la chaîne)."""
    code = ("from eidolon.indices.contenu import encoder_e5; "
            "assert encoder_e5(['essai']).shape[0] == 1")
    r = subprocess.run([PY, "-c", code], env={**os.environ, "HF_HUB_OFFLINE": "1"}, capture_output=True, text=True)
    if r.returncode:
        cause = (r.stderr.strip().splitlines() or [""])[-1]
        raise Arret("le modèle de l'indice de contenu ne se charge pas hors ligne. Installer `pip install -e \".[contenu]\"`,"
                    f" puis le télécharger une fois avec le réseau (voir src/eidolon/indices/README.md). {cause}")


def preparer(a) -> dict:
    afnic = DATA / "afnic" / "quotidien" / f"{a.jour.replace('-', '')}_CREA_fr.txt"
    heure = DATA / "certstream" / f"{a.heure}.jsonl.gz"
    if not heure.exists():
        # scripts/sync_s3.sh déplace vers le S3 les heures certstream fermées : on la reprend juste avant l'extrait.
        subprocess.run([PY, "-I", str(RACINE / "scripts" / "telecharger_donnees.py"), "--certstream", a.heure], cwd=RACINE)
    for f, commande in ((afnic, "make donnees"), (heure, f"make donnees CERTSTREAM={a.heure}"),
                        (DATA / "rss", "le corpus RSS (préfixe privé du S3, voir docs/demo.md)")):
        if not f.exists():
            raise Arret(f"{f.relative_to(RACINE)} absent : lancer {commande}")
    verifier_encodeur()

    # Calcul à part, puis remplacement de l'instantané précédent seulement si la chaîne a réussi :
    # une préparation ratée laisse la dernière démo intacte, une réussie ne laisse aucun jour en trop.
    sortie, en_cours = DEMO / "out", DEMO / "out.en-cours"
    shutil.rmtree(en_cours, ignore_errors=True)
    # L'extrait garde le chemin AAAA-MM-JJ/HH.jsonl.gz : les références brutes restent celles de l'archive.
    extrait = DEMO / "certstream" / a.heure.split("/")[0] / heure.name
    shutil.rmtree(DEMO / "certstream", ignore_errors=True)
    try:
        lignes = extraire_certstream(heure, extrait, a.minutes)
    except FileNotFoundError:
        raise Arret(f"{heure.relative_to(RACINE)} déplacée entre-temps par scripts/sync_s3.sh : relancer") from None
    nb_rss = copier_rss(DATA / "rss", DEMO / "rss", a.calcule_le)

    sites = DEMO / "sites.json"
    if not sites.exists():
        from eidolon.reference.charger import corpus_rss
        inventes = json.loads((FIXTURES / "sites_fictifs.json").read_text(encoding="utf-8"))
        sites.write_text(json.dumps(sites_par_defaut(corpus_rss(a.calcule_le, dossier=DEMO / "rss"), inventes),
                                    ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{sites.relative_to(RACINE)} écrit (titres du corpus recopiés) : le modifier puis relancer pour des reformulations")

    commande = [PY, "-m", "eidolon.pipeline", "--afnic", str(afnic), "--certstream", str(extrait),
                "--sortie", str(en_cours), "--calcule-le", a.calcule_le, "--corpus-rss", str(DEMO / "rss"),
                "--fictifs", str(FIXTURES / "candidats_fictifs.jsonl"), "--sites", str(sites)]
    debut = datetime.now(timezone.utc)
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "EIDOLON_SORTIES": str(en_cours)}
    if subprocess.run(commande, env=env, cwd=RACINE).returncode:
        raise Arret("la chaîne a échoué (message ci-dessus) ; l'instantané précédent est conservé")
    shutil.rmtree(sortie, ignore_errors=True)
    en_cours.rename(sortie)
    alertes = []
    for f in sorted((sortie / "alerts").glob("*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as g:
            alertes += map(json.loads, g)
    manifeste = {
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=RACINE, capture_output=True, text=True).stdout.strip(),
        "jour_afnic": a.jour, "heure_certstream": a.heure, "minutes_extraites": a.minutes,
        "lignes_certstream": lignes, "fichiers_rss": nb_rss, "calcule_le": a.calcule_le,
        "alertes": len(alertes), "alertes_levees": sum(x["alerte"] for x in alertes),
        "alertes_fictives": sum(x["provenance"]["nature"] == "fictif" for x in alertes),
        "prepare_le": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duree_s": round((datetime.now(timezone.utc) - debut).total_seconds()),
    }
    (DEMO / "manifeste.json").write_text(json.dumps(manifeste, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(manifeste, ensure_ascii=False, indent=1))
    return manifeste


# ------------------------------------------------------------------ lancer (le jour J)
def controler(port: int, host: str, sorties: Path = DEMO / "out") -> None:
    if not any((sorties / "alerts").glob("*.jsonl.gz")):
        raise Arret(f"aucune alerte de démo dans {sorties}/alerts/ : lancer d'abord make demo-preparer (avec le réseau)"
                    " ou, pour le jeu de faux sites, la chaîne de evaluation/README.md")
    if not DIST.exists():
        raise Arret("front non construit (app/web/dist/index.html absent) : le construire avec le réseau,"
                    " par make demo-preparer ou make app")
    try:
        import fastapi, uvicorn  # noqa: F401
    except ImportError:
        raise Arret("fastapi ou uvicorn absent de .venv : pip install -e \".[app]\" (avec le réseau)") from None
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # comme uvicorn : relancer juste après Ctrl-C
        try:
            s.bind((host, port))
        except OSError:
            raise Arret(f"port {port} déjà pris : arrêter l'autre serveur ou choisir un autre port (make demo PORT=8001)") from None


def lancer(a) -> None:
    mot_de_passe = mot_de_passe_jury()
    if a.host not in ("127.0.0.1", "localhost", "::1") and not mot_de_passe:
        raise Arret(f"--host {a.host} ouvre la démo hors du service : EIDOLON_DEMO_MOT_DE_PASSE=… dans .env d'abord")
    controler(a.port, a.host, a.sorties)
    revues = DEMO / "revues.jsonl"
    revues.write_text("", encoding="utf-8")
    os.environ.update({"EIDOLON_SORTIES": str(a.sorties), "EIDOLON_DONNEES": "sorties",
                       "EIDOLON_REVUES": str(revues), "HF_HUB_OFFLINE": "1"})
    servir(a.host, a.port, mot_de_passe)


def servir(host: str, port: int, mot_de_passe: str | None = None) -> None:
    """Lit l'instantané avant d'ouvrir le port (une à deux minutes pour une journée entière) : le jury ne
    voit jamais ce temps de chargement, il ne se paie qu'une fois par processus."""
    import uvicorn
    from fastapi.testclient import TestClient
    sys.path.insert(0, str(RACINE))  # app/ n'est pas un paquet installé
    from app.api.main import app

    debut = time.time()
    print("Lecture de l'instantané de démo (une à deux minutes)…", flush=True)
    reponse = TestClient(app).get("/api/alertes")
    if reponse.status_code != 200:
        raise Arret(f"l'API ne lit pas l'instantané : {reponse.text[:300]}")
    print(f"{reponse.json()['total']} alertes lues en {time.time() - debut:.0f} s. Démo sur http://{host}:{port}"
          " (Ctrl-C pour arrêter)", flush=True)
    if mot_de_passe:
        print(f"Accès protégé : identifiant « {IDENTIFIANT_JURY} », mot de passe EIDOLON_DEMO_MOT_DE_PASSE.", flush=True)
    uvicorn.run(avec_mot_de_passe(app, IDENTIFIANT_JURY, mot_de_passe) if mot_de_passe else app, host=host, port=port)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/demo.py", description=__doc__.split("\n")[0])
    sous = ap.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("preparer", help="calcule l'instantané de démo dans data/demo/ (la veille, avec le réseau)")
    p.add_argument("--jour", default=JOUR, help=f"journée Afnic (défaut : {JOUR})")
    p.add_argument("--heure", default=HEURE, help=f"heure certstream AAAA-MM-JJ/HH (défaut : {HEURE})")
    p.add_argument("--minutes", type=int, default=MINUTES, help=f"minutes gardées de cette heure (défaut : {MINUTES})")
    p.add_argument("--calcule-le", default=CALCULE_LE, help=f"heure de calcul figée (défaut : {CALCULE_LE})")
    p.set_defaults(action=preparer)
    l = sous.add_parser("lancer", help="sert l'instantané dans l'interface (le jour J, sans réseau)")
    l.add_argument("--port", type=int, default=PORT)
    l.add_argument("--host", default="127.0.0.1")
    l.add_argument("--sorties", type=lambda x: Path(x).resolve(), default=DEMO / "out",
                   help="sorties à servir (défaut : data/demo/out ; faux sites : data/evaluation/demo_dec1/front)")
    l.set_defaults(action=lancer)
    a = ap.parse_args(argv)
    try:
        a.action(a)
    except Arret as e:
        print(f"Démo impossible : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
