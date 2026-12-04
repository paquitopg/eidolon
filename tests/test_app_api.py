"""E02 : l'API de l'interface lit les fixtures du contrat et enregistre les revues à part."""
import pytest

fastapi = pytest.importorskip("fastapi")  # dépendances de requirements-app.txt
from fastapi.testclient import TestClient

from eidolon.contract import Revue, lire_jsonl


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EIDOLON_DONNEES", "fixtures")
    monkeypatch.setenv("EIDOLON_REVUES", str(tmp_path / "revues.jsonl"))
    from app.api.main import app
    return TestClient(app), tmp_path / "revues.jsonl"


def test_file_d_alertes_triee_et_filtrable(client):
    c, _ = client
    r = c.get("/api/alertes").json()
    assert r["origine"] == "fixtures" and r["total"] == 17
    scores = [l["indice_usurpation"] for l in r["alertes"] if l["indice_usurpation"] is not None]
    assert scores == sorted(scores, reverse=True)
    assert all(l["alerte"] for l in c.get("/api/alertes?seulement_levees=true").json()["alertes"])
    assert all("nom" in l["indices"] for l in c.get("/api/alertes?indice=nom").json()["alertes"])
    confirmes = c.get("/api/alertes?statut=confirmé").json()["alertes"]
    assert [l["domaine"] for l in confirmes] == ["gouv.fm"]


def test_fiche_domaine(client):
    c, _ = client
    f = c.get("/api/alertes/alert:gouv.fm:score-exemple-0").json()
    assert f["candidat"]["domaine_enregistrable"] == "gouv.fm"
    assert f["evidence"] and not f["evidence_manquantes"]
    assert f["resume"]["fictif"] is True  # observation fictive : l'interface doit l'afficher
    assert c.get("/api/alertes/alert:inconnu.fr:none").status_code == 404


def test_fiche_domaines_lies_par_l_infrastructure(client):
    c, _ = client
    ids = {l["domaine"]: l["id_alerte"] for l in c.get("/api/alertes?par_page=100").json()["alertes"]}
    f = c.get(f"/api/alertes/{ids['presse-a-fictif.fr']}").json()
    assert f["domaines_lies"] == [{"id_candidat": "cand:presse-b-fictif.fr", "domaine": "presse-b-fictif.fr",
                                   "id_alerte": ids["presse-b-fictif.fr"]}]
    assert c.get("/api/alertes/alert:gouv.fm:score-exemple-0").json()["domaines_lies"] == []


def test_revue_ajoutee_au_fichier_a_part(client):
    c, chemin = client
    r = c.post("/api/alertes/alert:liberation.xyz:score-exemple-0/revue",
               json={"decision": "écarté", "auteur": "analyste-test", "note": "site du titre"})
    assert r.status_code == 201
    assert [x.decision for x in lire_jsonl(chemin, Revue)] == ["écarté"]
    ligne = [l for l in c.get("/api/alertes").json()["alertes"] if l["domaine"] == "liberation.xyz"][0]
    assert ligne["statut_revue"] == "écarté"
    assert c.post("/api/alertes/alert:liberation.xyz:score-exemple-0/revue",
                  json={"decision": "faux", "auteur": "x"}).status_code == 422


def test_pagination_et_facettes(client):
    c, _ = client
    r = c.get("/api/alertes?par_page=5&page=2").json()
    assert (r["total"], r["page"], r["pages"], len(r["alertes"])) == (17, 2, 4, 5)
    assert c.get("/api/alertes?par_page=5&page=4").json()["alertes"]  # dernière page partielle
    assert c.get("/api/alertes?par_page=5&page=9").json()["alertes"] == []
    assert c.get("/api/alertes?page=0").status_code == 422
    assert c.get("/api/alertes?par_page=1000").status_code == 422
    f = r["facettes"]
    assert set(f["statuts"]) == {"à examiner", "sous le seuil", "confirmé", "à approfondir", "écarté", "indéterminé"}
    assert sum(f["statuts"].values()) == 17 and f["indices"]["nom"] > 0 and "certstream" in f["sources"]


def test_cartes_kpi_portent_sur_tout_avant_filtres(client):
    c, _ = client
    r = c.get("/api/alertes").json()
    kpi, f = r["kpi"], r["facettes"]
    assert kpi["analysees"] == 17 == sum(f["statuts"].values())
    assert kpi["a_examiner"] == f["statuts"]["à examiner"]
    assert kpi["a_approfondir"] == f["statuts"]["à approfondir"]
    assert kpi["levees"] == len(c.get("/api/alertes?seulement_levees=true&par_page=100").json()["alertes"])
    # Un filtre change le total affiché, jamais les cartes KPI (comme les facettes).
    assert c.get("/api/alertes?indice=nom").json()["kpi"] == kpi


def test_tri_les_non_scorees_restent_a_la_fin(client):
    c, _ = client
    for ordre in ("asc", "desc"):
        lignes = c.get(f"/api/alertes?tri=indice_usurpation&ordre={ordre}&par_page=500").json()["alertes"]
        scores = [l["indice_usurpation"] for l in lignes]
        presents = [s for s in scores if s is not None]
        assert scores[:len(presents)] == presents  # aucun « pas encore scoré » au milieu
        assert presents == sorted(presents, reverse=(ordre == "desc"))
    domaines = [l["domaine"] for l in c.get("/api/alertes?tri=domaine&ordre=asc&par_page=500").json()["alertes"]]
    assert domaines == sorted(domaines)
    assert c.get("/api/alertes?tri=n_importe_quoi").status_code == 422


def test_recherche_et_filtres_combines(client):
    c, _ = client
    # Recherche dans les noms d'hôte, pas seulement le domaine enregistrable ; sans tenir compte de la casse.
    assert [l["domaine"] for l in c.get("/api/alertes?recherche=DIPLOMATIE").json()["alertes"]] == ["gouv.fm"]
    assert c.get("/api/alertes?recherche=aucun-domaine-ainsi").json()["total"] == 0
    r = c.get("/api/alertes?indice=nom&seulement_levees=true&statut=à examiner").json()
    assert r["total"] > 0
    assert all("nom" in l["indices"] and l["alerte"] and l["statut_revue"] == "à examiner" for l in r["alertes"])
    assert c.get("/api/alertes?statut=faux").status_code == 422


@pytest.fixture
def sorties(tmp_path, monkeypatch):
    """Faux dossier data/out/ construit à partir des fixtures, pour tester le mode « sorties »."""
    import shutil
    from eidolon import config
    from app.api import donnees
    fx = donnees.FIXTURES
    for nom, dossier in (("alertes", "alerts"), ("candidats", "candidates"), ("evidence", "evidence")):
        (tmp_path / dossier).mkdir()
        shutil.copy(fx / f"{nom}.jsonl", tmp_path / dossier / "2026-12-02.jsonl")
    monkeypatch.setattr(config, "SORTIES_ALERTES", tmp_path / "alerts")
    monkeypatch.setattr(config, "SORTIES_CANDIDATS", tmp_path / "candidates")
    monkeypatch.setattr(config, "SORTIES_EVIDENCE", tmp_path / "evidence")
    monkeypatch.delenv("EIDOLON_DONNEES", raising=False)
    monkeypatch.setenv("EIDOLON_REVUES", str(tmp_path / "revues.jsonl"))
    from app.api.main import app
    return TestClient(app), tmp_path


def test_mode_sorties_et_ligne_invalide_ecartee_sans_tout_casser(sorties):
    c, dossier = sorties
    r = c.get("/api/alertes").json()
    assert r["origine"] == "sorties" and r["total"] == 17 and r["problemes"] == []
    # Les revues d'exemple ne sont pas lues en mode sorties.
    st = r["facettes"]["statuts"]
    assert st["à examiner"] + st["sous le seuil"] == 17
    # Sans revue : « à examiner » seulement au-dessus du seuil (alerte levée, ou dossier S8), sinon « sous le seuil ».
    for l in r["alertes"]:
        au_dessus = l["alerte"] or bool(l["second_axe"] and l["second_axe"]["dossier"])
        assert l["statut_revue"] == ("à examiner" if au_dessus else "sous le seuil")
    assert st["à examiner"] == r["kpi"]["a_examiner"] and 0 < st["à examiner"] < 17
    with open(dossier / "alerts" / "2026-12-02.jsonl", "a", encoding="utf-8") as f:
        f.write('{"id_alerte": "cassée"}\n')
        f.write("pas du json\n")
    r = c.get("/api/alertes").json()
    assert r["total"] == 17  # les lignes valides restent affichées
    assert len(r["problemes"]) == 1 and "2 ligne(s) écartée(s)" in r["problemes"][0]


def test_fichier_gzip_tronque_signale(sorties):
    import gzip
    c, dossier = sorties
    contenu = gzip.compress((dossier / "alerts" / "2026-12-02.jsonl").read_bytes())
    (dossier / "alerts" / "2026-12-03.jsonl.gz").write_bytes(contenu[: len(contenu) // 2])
    r = c.get("/api/alertes").json()
    assert r["total"] == 17 and any("2026-12-03.jsonl.gz" in p for p in r["problemes"])


def test_revue_ajoutee_meme_si_le_fichier_ne_finit_pas_par_une_fin_de_ligne(client):
    c, chemin = client
    precedente = Revue(id_alerte="alert:gouv.fm:score-exemple-0", id_candidat="cand:gouv.fm", decision="écarté",
                       auteur="a", revu_le="2026-12-02T13:00:00Z")
    chemin.write_text(__import__("json").dumps(precedente.vers_dict(), ensure_ascii=False), encoding="utf-8")
    assert c.post("/api/alertes/alert:liberation.xyz:score-exemple-0/revue",
                  json={"decision": "indéterminé", "auteur": "b"}).status_code == 201
    assert [r.decision for r in lire_jsonl(chemin, Revue)] == ["écarté", "indéterminé"]
    assert c.get("/api/sante").json()["problemes"] == []


def test_revue_trop_longue_refusee(client):
    c, _ = client
    r = c.post("/api/alertes/alert:liberation.xyz:score-exemple-0/revue",
               json={"decision": "écarté", "auteur": "a", "note": "x" * 5000})
    assert r.status_code == 422


def test_gzip_abime_ne_fait_pas_tomber_l_api(sorties):
    import gzip
    c, dossier = sorties
    contenu = bytearray(gzip.compress((dossier / "alerts" / "2026-12-02.jsonl").read_bytes()))
    for i in range(30, 50):  # octets inversés au milieu du flux compressé
        contenu[i] ^= 0xFF
    (dossier / "alerts" / "2026-12-03.jsonl.gz").write_bytes(bytes(contenu))
    r = c.get("/api/alertes")
    assert r.status_code == 200 and any("2026-12-03.jsonl.gz" in p for p in r.json()["problemes"])


def test_revues_illisibles_signalees_par_sante(sorties):
    c, dossier = sorties
    (dossier / "revues.jsonl").write_text("pas du json\n", encoding="utf-8")
    assert any("revues.jsonl" in p for p in c.get("/api/sante").json()["problemes"])


def test_empreinte_stable_puis_suit_le_contenu(sorties):
    """L'empreinte (clé du cache de l'interface) est stable tant que rien ne change sur disque, et
    change dès que le contenu change : elle est bâtie à partir des lectures, jamais d'un re-stat après
    coup (sinon un remplacement de fichier figerait la file sur des alertes périmées)."""
    from app.api import donnees as D
    _, dossier = sorties
    e1 = D.charger().empreinte
    assert e1 and D.charger().empreinte == e1  # rien n'a changé → même empreinte, cache interface valide
    f = dossier / "alerts" / "2026-12-02.jsonl"
    f.write_text(f.read_text(encoding="utf-8") + "\n", encoding="utf-8")  # contenu modifié → empreinte différente
    assert D.charger().empreinte != e1


def test_domaine_re_score_affiche_une_seule_fois(sorties):
    import json
    c, dossier = sorties
    ligne = next(l for l in (dossier / "alerts" / "2026-12-02.jsonl").read_text(encoding="utf-8").splitlines()
                 if '"cand:gouv.fm"' in l)
    nouvelle = json.loads(ligne) | {"id_alerte": "alert:gouv.fm:score-v1", "indice_usurpation": 90,
                                    "versions": {"score": "score-v1"}}
    (dossier / "alerts" / "2026-12-03.jsonl").write_text(json.dumps(nouvelle, ensure_ascii=False) + "\n",
                                                          encoding="utf-8")
    r = c.get("/api/alertes?par_page=500").json()
    gouv = [l for l in r["alertes"] if l["domaine"] == "gouv.fm"]
    assert r["total"] == 17 and [l["id_alerte"] for l in gouv] == ["alert:gouv.fm:score-v1"]
    assert sum(r["facettes"]["statuts"].values()) == 17
    assert c.get("/api/alertes/alert:gouv.fm:score-v1").json()["autres_alertes"] == ["alert:gouv.fm:score-exemple-0"]


def test_provenance_fictive_visible(client):
    c, _ = client
    gouv = c.get("/api/alertes?recherche=gouv.fm").json()["alertes"][0]
    assert gouv["fictif"] and gouv["notes_provenance"]


def test_colonnes_de_la_maquette_et_periode(client):
    c, _ = client
    lib = c.get("/api/alertes?recherche=liberation.xyz").json()["alertes"][0]
    assert lib["observe_le"].startswith("2026-12-02") and lib["motifs"][0] == {"indice": "nom", "statut": "calculé"}
    toutes = c.get("/api/alertes?par_page=500").json()["alertes"]
    assert any(l["references"] for l in toutes)
    jours = {l["observe_le"][:10] for l in toutes if l["observe_le"]}
    j = max(jours)
    r = c.get(f"/api/alertes?depuis={j}&par_page=500").json()["alertes"]
    assert r and all(l["observe_le"][:10] >= j for l in r)
    assert c.get(f"/api/alertes?jusqu_a={min(jours)}&depuis={j}").json()["total"] == (len(r) if min(jours) == j else 0)
    assert c.get("/api/alertes?depuis=pas-une-date").status_code == 422
    tri = [l["observe_le"] for l in c.get("/api/alertes?tri=observe_le&ordre=asc&par_page=500").json()["alertes"]]
    presents = [t for t in tri if t]
    assert presents == sorted(presents)


def test_sante_donne_la_derniere_observation_et_un_chemin_de_revues_sans_le_serveur(client, monkeypatch):
    c, _ = client
    s = c.get("/api/sante").json()
    observations = [l["observe_le"] for l in c.get("/api/alertes?par_page=500").json()["alertes"] if l["observe_le"]]
    assert s["derniere_observation"] == max(observations)
    # Hors du dépôt (ici un dossier temporaire) : le seul nom du fichier, jamais le chemin du serveur.
    assert s["revues"] == "revues.jsonl"
    from eidolon import config
    monkeypatch.setenv("EIDOLON_REVUES", str(config.RACINE / "data" / "demo" / "revues.jsonl"))
    assert c.get("/api/sante").json()["revues"] == "data/demo/revues.jsonl"


def test_sante_sans_alerte(tmp_path, monkeypatch):
    from eidolon import config
    (tmp_path / "alerts").mkdir()
    monkeypatch.setattr(config, "SORTIES_ALERTES", tmp_path / "alerts")
    monkeypatch.setenv("EIDOLON_DONNEES", "sorties")
    monkeypatch.setenv("EIDOLON_REVUES", str(tmp_path / "revues.jsonl"))
    from app.api.main import app
    r = TestClient(app).get("/api/sante")
    assert r.status_code == 200 and r.json()["derniere_observation"] is None
