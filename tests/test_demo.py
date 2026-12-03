"""T04 : démo hors ligne. Options de rejeu de la chaîne (pipeline.py) et scripts/demo.py, sans réseau ni torch."""
import gzip
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import demo
from eidolon import pipeline
from eidolon.contract import Candidate, lire_jsonl
from eidolon.indices import contenu
from eidolon.score.regles_v0 import scorer

LAB = Path(__file__).resolve().parents[1]
FICTIFS = LAB / "tests" / "fixtures" / "demo" / "candidats_fictifs.jsonl"
SITES = LAB / "tests" / "fixtures" / "demo" / "sites_fictifs.json"
CALCULE_LE = "2026-12-02T13:00:00Z"


# ------------------------------------------------------------------ chaîne : dossier, heure et corpus figés
def test_eidolon_sorties_deplace_sorties_et_revues(tmp_path):
    code = "from eidolon import config; print(config.SORTIES_ALERTES); print(config.REVUES)"
    sortie = subprocess.run([sys.executable, "-c", code], env={**os.environ, "EIDOLON_SORTIES": str(tmp_path)},
                            capture_output=True, text=True, check=True).stdout.split()
    assert sortie == [str(tmp_path / "alerts"), str(tmp_path / "revues.jsonl")]


def test_calcule_le_et_corpus_figes(tmp_path):
    (tmp_path / "2026-12-02.jsonl.gz").write_bytes(gzip.compress(json.dumps(
        {"url": "https://media.fr/1", "titre": "Titre", "chapo": "", "publie_le": "2026-12-02T08:00:00Z",
         "domaine": "media.fr", "langue": "fr"}).encode()))
    a, b = (pipeline.contexte_par_defaut(CALCULE_LE, tmp_path) for _ in range(2))
    assert a["calcule_le"] == b["calcule_le"] == CALCULE_LE
    assert a["corpus"] == b["corpus"] and len(a["corpus"]) == 1


def test_calcule_le_mal_forme_refuse(capsys):
    with pytest.raises(SystemExit):
        pipeline.main(["--jour", "2026-12-01", "--calcule-le", "2026-12-02 13:00"])
    assert "AAAA-MM-JJTHH:MM:SSZ" in capsys.readouterr().err


def test_options_de_rejeu_transmises_a_la_chaine(tmp_path, monkeypatch, capsys):
    afnic = tmp_path / "20261201_CREA_fr.txt"
    afnic.write_text("x\n")
    recu = {}
    monkeypatch.setattr(pipeline, "contexte_par_defaut",
                        lambda calcule_le, dossier: recu.update(calcule_le=calcule_le, dossier=dossier) or {})

    def fausse_execution(afnic, certstream, contexte, fictifs):
        recu.update(contexte=contexte, fictifs=fictifs)
        return pipeline.Resultat([], [], [])
    monkeypatch.setattr(pipeline, "executer", fausse_execution)
    monkeypatch.setattr(pipeline, "ecrire", lambda resultat, sortie: [])
    pipeline.main(["--afnic", str(afnic), "--sortie", str(tmp_path / "out"), "--calcule-le", CALCULE_LE,
                   "--corpus-rss", str(tmp_path), "--fictifs", str(FICTIFS), "--sites", str(SITES)])
    assert (recu["calcule_le"], recu["dossier"]) == (CALCULE_LE, tmp_path)
    assert [c.id_candidat for c in recu["fictifs"]] == [c.id_candidat for c in lire_jsonl(FICTIFS, Candidate)]
    lire = recu["contexte"]["lire_site"]
    assert lire("lemonde-actu-info.fr") and lire("media-reel.fr") == []
    with pytest.raises(SystemExit):  # titres sans candidats fictifs : refusé
        pipeline.main(["--afnic", str(afnic), "--sites", str(SITES)])
    assert "--fictifs" in capsys.readouterr().err


# ------------------------------------------------------------------ contenu inventé : toujours « fictif »
def test_fixtures_fictives_et_vocabulaire():
    assert all(c.provenance.nature == "fictif" for c in lire_jsonl(FICTIFS, Candidate))
    texte = (FICTIFS.read_text(encoding="utf-8") + SITES.read_text(encoding="utf-8")).lower()
    assert "faux média" not in texte and "verdict" not in texte


def test_fictifs_reels_refuses(tmp_path):
    ligne = json.loads(FICTIFS.read_text(encoding="utf-8").splitlines()[0])
    ligne["provenance"] = {"nature": "réel", "note": ""}
    f = tmp_path / "f.jsonl"
    f.write_text(json.dumps(ligne, ensure_ascii=False) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=ligne["id_candidat"]):
        pipeline.lire_fictifs(f)


def _encodeur(textes):  # un mot-clé commun = même sens
    sens = ["hôpitaux", "tempête", "pain", "permis", "loyers"]
    m = np.array([[1.0 if s in t.lower() else 0.0 for s in sens] + [0.01] for t in textes])
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def test_titres_servis_aux_seuls_fictifs(monkeypatch):
    monkeypatch.setattr(contenu, "lire_site", lambda d: pytest.fail("lecture réseau d'un site"))
    fictifs = lire_jsonl(FICTIFS, Candidate)
    titres = json.loads(SITES.read_text(encoding="utf-8"))
    reel = Candidate.depuis_dict({**fictifs[0].vers_dict(), "provenance": {"nature": "réel", "note": ""}, "id_candidat": "cand:media-reel.fr",
                                  "domaine_enregistrable": "media-reel.fr", "noms_hote": ["media-reel.fr"],
                                  "observations": [{**fictifs[0].vers_dict()["observations"][0], "nom_hote": "media-reel.fr"}]})
    titres["media-reel.fr"] = titres["lemonde-actu-info.fr"]  # même titres, mais domaine réel : jamais servis
    corpus = [{"url": f"https://media.fr/{i}", "titre": t + " selon nos informations", "chapo": "",
               "publie_le": "2026-12-02T08:00:00Z", "domaine": "media.fr", "langue": "fr"}
              for i, t in enumerate(titres["lemonde-actu-info.fr"])]
    ctx = {"calcule_le": CALCULE_LE, "corpus": corpus, "encodeur": _encodeur,
           "lire_site": pipeline.lecteur_fictif(titres, fictifs)}
    ev = {e.id_candidat: e for e in contenu.evaluer_lot([fictifs[0], reel], ctx)}
    assert ev["cand:lemonde-actu-info.fr"].statut == "calculé"
    assert ev["cand:lemonde-actu-info.fr"].provenance.nature == "fictif"
    assert (ev["cand:media-reel.fr"].statut, ev["cand:media-reel.fr"].raison) == ("non_calculé", "entrée_manquante")
    [alerte] = scorer([ev["cand:lemonde-actu-info.fr"]], [fictifs[0]])
    assert alerte.provenance.nature == "fictif"


# ------------------------------------------------------------------ scripts/demo.py
def test_extrait_certstream(tmp_path):
    debut = 1796212800  # 2026-12-02T12:00:00Z
    lignes = [json.dumps({"recu": debut + s, "domaines": [f"d{s}.fr"]}) + "\n" for s in (5, 70, 119, 120, 170)]
    source = tmp_path / "12.jsonl.gz"
    source.write_bytes(gzip.compress("".join(lignes).encode()))
    assert demo.extraire_certstream(source, tmp_path / "x" / "12.jsonl.gz", minutes=2) == 3
    gardees = gzip.open(tmp_path / "x" / "12.jsonl.gz", "rt").read()
    assert gardees == "".join(lignes[:3])


def test_extrait_certstream_tolere_une_ligne_corrompue(tmp_path):
    """Enregistreur arrêté en plein vol : dernière ligne JSON partielle et ligne vide. La préparation
    de la démo garde les bonnes lignes au lieu de planter la veille du jury."""
    debut = 1796212800  # 2026-12-02T12:00:00Z
    bonnes = [json.dumps({"recu": debut + s, "domaines": [f"d{s}.fr"]}) + "\n" for s in (5, 70)]
    corps = "".join(bonnes) + "\n" + '{"recu": 17962'  # ligne vide + JSON partiel
    source = tmp_path / "12.jsonl.gz"
    source.write_bytes(gzip.compress(corps.encode()))
    assert demo.extraire_certstream(source, tmp_path / "x" / "12.jsonl.gz", minutes=2) == 2


def test_corpus_rss_copie_une_seule_fois(tmp_path):
    (tmp_path / "rss").mkdir()
    (tmp_path / "rss" / "2026-12-02.jsonl.gz").write_bytes(b"premier")
    assert demo.copier_rss(tmp_path / "rss", tmp_path / "demo", CALCULE_LE) == 1
    (tmp_path / "rss" / "2026-12-02.jsonl.gz").write_bytes(b"article en retard")
    demo.copier_rss(tmp_path / "rss", tmp_path / "demo", CALCULE_LE)
    assert (tmp_path / "demo" / "2026-12-02.jsonl.gz").read_bytes() == b"premier"


def test_sites_par_defaut_deterministe():
    corpus = [{"titre": f"Un titre de presse assez long pour être gardé, numéro {i:02d}"} for i in range(30)]
    inventes = {"b.fr": ["inventé b"], "a.fr": ["inventé a"]}
    s = demo.sites_par_defaut(corpus, inventes)
    assert s == demo.sites_par_defaut(list(reversed(corpus)), inventes)
    assert len(s["a.fr"]) == demo.TITRES_REPRIS + 1 and s["a.fr"][-1] == "inventé a"
    assert not set(s["a.fr"]) & set(s["b.fr"])


@pytest.fixture
def bac(tmp_path, monkeypatch):
    """data/ et data/demo/ dans un dossier temporaire ; la chaîne est remplacée par une fausse qui écrit
    une alerte au jour de la liste Afnic reçue."""
    data = tmp_path / "data"
    for jour in ("20261201", "20261130"):
        (data / "afnic" / "quotidien").mkdir(parents=True, exist_ok=True)
        (data / "afnic" / "quotidien" / f"{jour}_CREA_fr.txt").write_text("x\n")
    (data / "certstream" / "2026-12-02").mkdir(parents=True)
    (data / "certstream" / "2026-12-02" / "12.jsonl.gz").write_bytes(
        gzip.compress(b'{"recu": 1796212805, "domaines": ["a.fr"]}\n'))
    (data / "rss").mkdir()
    (data / "rss" / "2026-12-02.jsonl.gz").write_bytes(gzip.compress(b""))
    monkeypatch.setattr(demo, "DATA", data)
    monkeypatch.setattr(demo, "DEMO", data / "demo")
    monkeypatch.setattr(demo, "RACINE", tmp_path)
    monkeypatch.setattr(demo, "verifier_encodeur", lambda: None)
    vrai_run = subprocess.run

    def fausse_chaine(commande, **kw):
        if any(str(x).endswith("telecharger_donnees.py") for x in commande):
            return subprocess.CompletedProcess(commande, 1)  # pas de réseau dans les tests
        if "eidolon.pipeline" not in commande:
            return vrai_run(commande, **kw)
        afnic = Path(commande[commande.index("--afnic") + 1]).name
        jour = f"{afnic[:4]}-{afnic[4:6]}-{afnic[6:8]}"
        if jour == "2026-11-29":
            return subprocess.CompletedProcess(commande, 1)  # chaîne en échec
        sortie = Path(commande[commande.index("--sortie") + 1]) / "alerts"
        sortie.mkdir(parents=True, exist_ok=True)
        (sortie / f"{jour}.jsonl.gz").write_bytes(gzip.compress(
            b'{"alerte": true, "provenance": {"nature": "fictif"}}\n'))
        return subprocess.CompletedProcess(commande, 0)
    monkeypatch.setattr(demo.subprocess, "run", fausse_chaine)
    return data


def test_preparer_ne_laisse_que_la_derniere_journee(bac):
    assert demo.main(["preparer", "--jour", "2026-11-30"]) == 0
    assert demo.main(["preparer", "--jour", "2026-12-01"]) == 0
    assert [f.name for f in (bac / "demo" / "out" / "alerts").iterdir()] == ["2026-12-01.jsonl.gz"]
    m = json.loads((bac / "demo" / "manifeste.json").read_text())
    assert (m["jour_afnic"], m["alertes"], m["alertes_fictives"], m["lignes_certstream"]) == ("2026-12-01", 1, 1, 1)
    assert (bac / "demo" / "sites.json").exists() and not (bac / "out").exists()


def test_preparation_ratee_garde_l_instantane_precedent(bac, capsys):
    (bac / "afnic" / "quotidien" / "20261129_CREA_fr.txt").write_text("x\n")
    assert demo.main(["preparer", "--jour", "2026-12-01"]) == 0
    assert demo.main(["preparer", "--jour", "2026-11-29"]) == 1
    assert [f.name for f in (bac / "demo" / "out" / "alerts").iterdir()] == ["2026-12-01.jsonl.gz"]
    assert "conservé" in capsys.readouterr().err


def test_corpus_rss_vide_jamais_fige(tmp_path):
    (tmp_path / "rss").mkdir()
    with pytest.raises(demo.Arret, match="corpus RSS"):
        demo.copier_rss(tmp_path / "rss", tmp_path / "demo", CALCULE_LE)
    assert not (tmp_path / "demo").exists()


def test_preparer_sans_heure_certstream(bac, capsys):
    assert demo.main(["preparer", "--heure", "2026-12-02/13"]) == 1
    assert "make donnees CERTSTREAM=2026-12-02/13" in capsys.readouterr().err


@pytest.fixture
def lancement(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "DEMO", tmp_path / "demo")
    monkeypatch.setattr(demo, "DIST", tmp_path / "index.html")
    monkeypatch.setattr(demo, "servir", lambda *a: (_ for _ in ()).throw(SystemExit("uvicorn")))
    for variable in ("EIDOLON_SORTIES", "EIDOLON_DONNEES", "EIDOLON_REVUES", "HF_HUB_OFFLINE"):
        monkeypatch.delenv(variable, raising=False)  # lancer() les pose : rendues après le test
    (tmp_path / "demo" / "out" / "alerts").mkdir(parents=True)
    (tmp_path / "demo" / "out" / "alerts" / "2026-12-01.jsonl.gz").write_bytes(b"")
    (tmp_path / "index.html").write_text("")
    return tmp_path


def _port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_lancer_vide_les_revues_de_demo(lancement):
    (lancement / "demo" / "revues.jsonl").write_text("une revue de la répétition\n")
    with pytest.raises(SystemExit, match="uvicorn"):
        demo.main(["lancer", "--port", str(_port_libre())])
    assert (lancement / "demo" / "revues.jsonl").read_text() == ""
    # l'interface lit les sorties et les revues de démo, jamais data/out/
    assert os.environ["EIDOLON_SORTIES"] == str(lancement / "demo" / "out")
    assert os.environ["EIDOLON_REVUES"] == str(lancement / "demo" / "revues.jsonl")
    assert os.environ["EIDOLON_DONNEES"] == "sorties"


@pytest.mark.parametrize("manque, message", [("alertes", "make demo-preparer"), ("front", "front non construit")])
def test_lancer_sans_instantane_ou_sans_front(lancement, capsys, manque, message):
    if manque == "alertes":
        (lancement / "demo" / "out" / "alerts" / "2026-12-01.jsonl.gz").unlink()
    else:
        (lancement / "index.html").unlink()
    assert demo.main(["lancer", "--port", str(_port_libre())]) == 1
    assert message in capsys.readouterr().err


def test_lancer_port_occupe(lancement, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        assert demo.main(["lancer", "--port", str(s.getsockname()[1])]) == 1
    assert "PORT=" in capsys.readouterr().err


def test_demo_jury_protegee_par_mot_de_passe():
    """L'adresse publique ne sert rien sans l'identifiant et le mot de passe du jury, page et API comprises."""
    import base64
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app = FastAPI()
    app.get("/api/sante")(lambda: {"ok": True})
    client = TestClient(demo.avec_mot_de_passe(app, "jury", "sésame"))
    assert client.get("/api/sante").status_code == 401
    assert client.get("/api/sante").headers["www-authenticate"].startswith("Basic")
    assert client.get("/api/sante", auth=("jury", "mauvais")).status_code == 401
    juste = "Basic " + base64.b64encode("jury:sésame".encode()).decode()
    assert client.get("/api/sante", headers={"Authorization": juste}).json() == {"ok": True}


def test_demo_publique_refusee_sans_mot_de_passe(monkeypatch, tmp_path):
    monkeypatch.delenv("EIDOLON_DEMO_MOT_DE_PASSE", raising=False)
    monkeypatch.setattr(demo, "mot_de_passe_jury", lambda: None)
    with pytest.raises(demo.Arret, match="EIDOLON_DEMO_MOT_DE_PASSE"):
        demo.lancer(type("A", (), {"host": "0.0.0.0", "port": 5000})())
    (tmp_path / ".env").write_text("AUTRE=1\nEIDOLON_DEMO_MOT_DE_PASSE='abc'\n", encoding="utf-8")
    monkeypatch.undo()
    monkeypatch.delenv("EIDOLON_DEMO_MOT_DE_PASSE", raising=False)
    assert demo.mot_de_passe_jury(tmp_path / ".env") == "abc"
