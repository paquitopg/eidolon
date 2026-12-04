"""D04 (collecte Bluesky ciblée) → D02 (co-partage) → E06 (API). Entièrement hors ligne, fixtures FICTIVES."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from eidolon.contract import Alert, Provenance, lire_jsonl
from eidolon.coordination import collecte_bluesky as cb
from eidolon.coordination.bluesky import Registre, extraire_liens, id_contenu, lire_jetstream, normaliser_url
from eidolon.coordination.watchlist import construire_watchlist, lire_dossiers_s8, lire_liste_analyste

FIX = Path(__file__).parent / "fixtures" / "bluesky"
CLE = "cle-de-test-fictive-0123456789"
D = "fictif-veille-souveraine.fr"
DID_A, DID_B = "did:plc:fictiftestaaaaaaaaaaaaa", "did:plc:fictiftestbbbbbbbbbbbbb"


def msg(did, rkey, record=None, op="create", coll="app.bsky.feed.post", seq=1, t="2026-11-20T08:00:01.000Z"):
    p = {"$type": "network.bsky.jetstream.subscribeEvents#commit", "did": did, "seq": seq, "time": t,
         "operation": op, "collection": coll, "rkey": rkey, "cid": f"cid{seq}"}
    if record is not None:
        p["record"] = record
    return json.dumps({"$type": "message", "payload": p})


def post(url=None, texte="", t="2026-11-20T08:00:00.000Z", mode="embed"):
    r = {"$type": "app.bsky.feed.post", "text": texte, "createdAt": t}
    if url and mode == "embed":
        r["embed"] = {"$type": "app.bsky.embed.external", "external": {"uri": url}}
    if url and mode == "facette":
        r["facets"] = [{"features": [{"$type": "app.bsky.richtext.facet#link", "uri": url}]}]
    return r


@pytest.fixture
def reg(psl):
    return Registre([D], psl, provenance="fictif", source="test", cle=CLE)


# --- URL ---------------------------------------------------------------------------------------------------------
def test_normaliser_url(psl):
    a = normaliser_url(f"http://WWW.{D}/a/b/?utm_source=x&fbclid=y#frag", psl)
    assert a == {"url": f"https://{D}/a/b", "hote": D, "domaine": D}
    assert normaliser_url(f"https://{D}/?p=12&utm_medium=s", psl)["url"] == f"https://{D}/?p=12"
    assert normaliser_url(f"https://{D}/?p=12", psl)["url"] != normaliser_url(f"https://{D}/?p=13", psl)["url"]
    assert id_contenu(normaliser_url(f"https://{D}/a", psl)["url"]) != id_contenu(normaliser_url(f"https://{D}/b", psl)["url"])
    assert normaliser_url(f"https://sous.{D}/x", psl)["domaine"] == D
    for mauvaise in (f"ftp://{D}/x", f"https://{D}:8443/x", f"https://u:p@{D}/", "pas une url", None, f"{D}/x"):
        assert normaliser_url(mauvaise, psl) is None
    assert "@" not in normaliser_url(f"https://{D}/x?email=a@b.fr", psl)["url"]


def test_extraire_liens_sources_distinctes():
    r = {"text": f"voir https://{D}/a. et https://{D}/tronq...",
         "facets": [{"features": [{"$type": "app.bsky.richtext.facet#link", "uri": f"https://{D}/b"}]}],
         "embed": {"$type": "app.bsky.embed.recordWithMedia", "record": {},
                   "media": {"$type": "app.bsky.embed.external", "external": {"uri": f"https://{D}/c"}}}}
    liens, tronquees = extraire_liens(r)
    assert sorted(liens) == sorted([(f"https://{D}/b", "facette"), (f"https://{D}/c", "embed"), (f"https://{D}/a", "texte")])
    assert tronquees == 1


# --- registre ----------------------------------------------------------------------------------------------------
def test_hors_perimetre_et_mention_ne_sont_pas_des_partages(reg):
    reg.traiter_brut(msg(DID_A, "r1", post("https://autre-site.example.org/x")))
    reg.traiter_brut(msg(DID_A, "r2", post(texte=f"j'ai lu {D} hier"), seq=2))
    reg.traiter_brut(msg(DID_A, "r3", {"$type": "app.bsky.feed.like"}, coll="app.bsky.feed.like", seq=3))
    assert reg.partages() == []
    assert reg.bilan["mention_sans_lien"] == 1 and reg.bilan["hors_perimetre"] == 2


def test_partage_pseudonymise_sans_identifiant_brut(reg):
    reg.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/x", texte="un texte rédigé assez long")))
    [p] = reg.partages()
    assert p["compte"].startswith("ps_bluesky_") and p["publication"].startswith("ps_bluesky-post_")
    assert p["type_partage"] == "original" and p["publie_le"] == "2026-11-20T08:00:00.000Z"
    assert p["observe_le"] == "2026-11-20T08:00:01.000Z"
    brut = json.dumps(reg.partages()) + json.dumps(dict(reg.bilan))
    assert DID_A not in brut and "fictiftest" not in brut and "texte rédigé" not in brut


def test_meme_url_plusieurs_sources_un_seul_partage(reg):
    r = post(f"https://{D}/x?utm_source=a", mode="facette")
    r["embed"] = {"$type": "app.bsky.embed.external", "external": {"uri": f"https://www.{D}/x"}}
    reg.traiter_brut(msg(DID_A, "r1", r))
    [p] = reg.partages()
    assert p["origine_url"] == "embed+facette"


def test_doublon_mise_a_jour_suppression(reg):
    m = msg(DID_A, "r1", post(f"https://{D}/x"))
    reg.traiter_brut(m)
    reg.traiter_brut(m)  # rejeu après reconnexion
    assert reg.bilan["doublon"] == 1 and len(reg.partages()) == 1
    reg.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/y"), op="update", seq=2))
    assert [p["url"] for p in reg.partages()] == [f"https://{D}/y"]
    reg.traiter_brut(msg(DID_A, "r1", op="delete", seq=3))
    assert reg.partages() == []
    reg.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/y"), seq=4))  # création tardive d'une publication supprimée
    assert reg.partages() == []
    assert reg.curseur == 4


def test_suppression_de_compte(reg):
    reg.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/x")))
    reg.traiter_brut(json.dumps({"$type": "message", "payload": {
        "$type": "network.bsky.jetstream.subscribeEvents#account", "did": DID_A, "seq": 9, "time": "2026-11-20T09:00:00Z",
        "account": {"active": False, "status": "deleted"}}}))
    assert reg.partages() == []


def test_republication_et_citations(reg):
    reg.traiter_brut(msg(DID_A, "orig", post(f"https://{D}/x")))
    sujet = {"uri": f"at://{DID_A}/app.bsky.feed.post/orig", "cid": "c"}
    reg.traiter_brut(msg(DID_B, "rp1", {"$type": "app.bsky.feed.repost", "subject": sujet,
                                       "createdAt": "2026-11-20T08:00:03Z"}, coll="app.bsky.feed.repost", seq=2))
    reg.traiter_brut(msg(DID_B, "rp2", {"$type": "app.bsky.feed.repost", "createdAt": "2026-11-20T08:00:03Z",
                                       "subject": {"uri": f"at://{DID_A}/app.bsky.feed.post/inconnu"}},
                         coll="app.bsky.feed.repost", seq=3))
    citation = post(texte="je cite")
    citation["embed"] = {"$type": "app.bsky.embed.record", "record": sujet}
    reg.traiter_brut(msg(DID_B, "q1", citation, seq=4))
    types = sorted(p["type_partage"] for p in reg.partages())
    assert types == ["citation_sans_lien", "original", "republication"]
    assert reg.bilan["republication_non_rattachee"] == 1
    reg.traiter_brut(msg(DID_A, "orig", op="delete", seq=5))  # l'original emporte ses dérivés
    assert reg.partages() == []


def test_jetstream_v1_accepte(reg):
    v1 = {"did": DID_A, "time_us": 1763625601000000, "kind": "commit",
          "commit": {"operation": "create", "collection": "app.bsky.feed.post", "rkey": "r1", "cid": "c",
                     "record": post(f"https://{D}/x")}}
    assert lire_jetstream(v1)["observe_le"].startswith("2025-11-20T08:00:01")
    reg.traiter_brut(json.dumps(v1))
    assert len(reg.partages()) == 1 and reg.curseur == 1763625601000000


# --- watchlist ----------------------------------------------------------------------------------------------------
def test_watchlist_depuis_s7_s8_analyste(psl):
    alertes = lire_jsonl(FIX / "alertes_fictives.jsonl", Alert)
    wl = construire_watchlist(psl, provenance="fictif", alertes=alertes,
                              dossiers_s8=lire_dossiers_s8([FIX / "second_axe_fictif.jsonl"]),
                              liste_analyste=lire_liste_analyste(FIX / "liste_analyste_fictive.txt"))
    assert wl["domaines"] == sorted(["fictif-actu-continentale.fr", "fictif-gazette-sans-partage.fr",
                                     "fictif-journal-libre.fr", "fictif-quotidien-patriote.fr", D])
    assert wl["origines"][D] == ["s7", "analyste"]
    assert "fictif-non-leve.fr" not in wl["domaines"] and "fictif-sans-dossier.fr" not in wl["domaines"]
    with pytest.raises(ValueError):
        construire_watchlist(psl, provenance="réel", alertes=alertes)


# --- collecte : autorisation, Jetstream, searchPosts --------------------------------------------------------------
def test_collecte_reelle_bloquee_sans_f02(psl, monkeypatch):
    monkeypatch.delenv(cb.VARIABLE_AUTORISATION, raising=False)
    r = Registre([D], psl, provenance="réel", source="jetstream", cle=CLE)
    with pytest.raises(cb.CollecteNonAutorisee):
        cb.ecouter(r, provenance="réel", reference_f02="F02-x", connecter=lambda u: None)
    monkeypatch.setenv(cb.VARIABLE_AUTORISATION, "1")
    with pytest.raises(cb.CollecteNonAutorisee):
        cb.rechercher(r, D, depuis="a", jusqu_a="b", provenance="réel", reference_f02="", client=object())


class _Flux:
    def __init__(self, messages, erreur=None):
        self.messages, self.erreur = messages, erreur

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        yield from self.messages
        if self.erreur:
            raise self.erreur


def test_ecouter_reconnexion_avec_curseur(reg):
    urls = []
    sessions = [_Flux([msg(DID_A, "r1", post(f"https://{D}/x"), seq=10)], ConnectionError("coupure")),
                _Flux([msg(DID_A, "r1", post(f"https://{D}/x"), seq=10), msg(DID_B, "r2", post(f"https://{D}/x"), seq=11)])]

    def connecter(url):
        urls.append(url)
        return sessions.pop(0) if sessions else _Flux([])
    horloge = iter(range(0, 1000, 1))
    cb.ecouter(reg, provenance="fictif", reference_f02=None, duree_max_s=30, connecter=connecter,
               attendre=lambda s: None, horloge=lambda: next(horloge), reconnexions_max=2)
    assert "cursor" not in urls[0] and "cursor=10" in urls[1]
    assert "collections=app.bsky.feed.repost" in urls[0]
    assert len(reg.partages()) == 2 and reg.bilan["doublon"] == 1 and reg.bilan["reconnexions"] >= 1


def test_recherche_pagination_429_et_statuts(reg):
    httpx = pytest.importorskip("httpx")
    pv = lambda did, rk: {"uri": f"at://{did}/app.bsky.feed.post/{rk}", "cid": "c", "author": {"did": did, "handle": "x.test"},
                         "record": post(f"https://{D}/{rk}"), "indexedAt": "2026-11-20T08:00:02Z"}
    reponses = [httpx.Response(429, headers={"Retry-After": "1"}),
                httpx.Response(200, json={"posts": [pv(DID_A, "a")], "cursor": "p2", "hitsTotal": 2}),
                httpx.Response(200, json={"posts": [pv(DID_B, "b")]})]
    vus = []

    def gerer(requete):
        vus.append(dict(requete.url.params))
        return reponses.pop(0)
    client = httpx.Client(transport=httpx.MockTransport(gerer))
    pauses = []
    s = cb.rechercher(reg, D, depuis="2026-11-01T00:00:00Z", jusqu_a="2026-12-01T00:00:00Z", provenance="fictif",
                      reference_f02=None, client=client, attendre=pauses.append, maintenant=lambda: "2026-12-03T00:00:00Z")
    assert s == {"statut": "ok", "pages": 2, "publications": 2, "hits_total_annonce": 2, "tronque": False,
                 "termes": 1, "refus": 0}
    assert pauses == [1.0] and vus[0]["domain"] == D and vus[-1]["cursor"] == "p2"
    assert {p["source"] for p in reg.partages()} == {"test"} and len(reg.partages()) == 2
    assert "x.test" not in json.dumps(reg.partages())
    vide = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"posts": []})))
    assert cb.rechercher(reg, D, depuis="a", jusqu_a="b", provenance="fictif", reference_f02=None,
                         client=vide)["statut"] == "aucun_resultat"
    refuse = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403)))
    assert cb.rechercher(reg, D, depuis="a", jusqu_a="b", provenance="fictif", reference_f02=None,
                         client=refuse)["statut"] == "authentification_requise"


def test_journal_sans_domaine_ni_identifiant_et_purge(reg, tmp_path):
    reg.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/x")))
    wl = {"domaines": [D], "empreinte": "abc", "volumes": {"s7": 1}}
    t = datetime(2026, 12, 3, tzinfo=timezone.utc)
    j = cb.ligne_journal(debut=t, fin=t, mode="rejeu", registre=reg, watchlist=wl, reference_f02=None)
    texte = json.dumps(j)
    assert D not in texte and DID_A not in texte and "ps_bluesky" not in texte
    assert j["conservation_jours"] == 7 and j["partages_conserves"] == 1
    chemin = cb.ecrire_partages(reg.partages(), tmp_path, t)
    assert cb.purger(tmp_path, t + timedelta(days=6)) == []
    assert cb.purger(tmp_path, t + timedelta(days=8)) == [chemin.name] and not chemin.exists()


def test_plafond_f02_et_purge_des_graphes_derives(reg, tmp_path):
    from eidolon.coordination.propagation import analyser_propagation
    reg.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/x")))
    fin = datetime(2026, 12, 3, 22, tzinfo=timezone.utc)
    plafond = datetime(2026, 12, 5, tzinfo=timezone.utc)
    assert cb.expiration(fin, plafond) == plafond                      # fin du hackathon avant J+7
    j = cb.ligne_journal(debut=fin, fin=fin, mode="searchPosts", registre=reg, watchlist={"domaines": [D], "empreinte": "x"},
                         reference_f02="F02-D04 — test", plafond=plafond, jeu="A-PK")
    assert j["expiration_utc"] == "2026-12-05T00:00:00.000Z" and j["reference_f02"] == "F02-D04 — test"
    dossier = tmp_path / "reel" / "A-PK"
    dossier.mkdir(parents=True)
    parts = cb.ecrire_partages(reg.partages(), dossier, fin, plafond)
    g = analyser_propagation(reg.partages(), provenance="fictif", permutations=9, expiration_utc=j["expiration_utc"])
    (dossier / "graphe.json").write_text(json.dumps(g))
    assert cb.purger(tmp_path, plafond - timedelta(minutes=1)) == []
    supprimes = cb.purger(tmp_path, plafond)
    assert sorted(supprimes) == sorted([parts.name, "graphe.json"]) and not any(dossier.iterdir())


def test_termes_et_pagination_refusee(reg):
    httpx = pytest.importorskip("httpx")
    assert cb.termes_recherche("news-pravda.com") == ["news-pravda.com", "news", "pravda"]
    assert cb.termes_recherche("rt.com") == ["rt.com"]
    pv = lambda rk: {"uri": f"at://{DID_A}/app.bsky.feed.post/{rk}", "cid": "c", "author": {"did": DID_A},
                     "record": post(f"https://{D}/{rk}")}
    vus = []

    def gerer(r):
        vus.append(dict(r.url.params))
        if "cursor" in r.url.params:
            return httpx.Response(403)  # curseur refusé sans authentification (constaté le 3/12)
        return httpx.Response(200, json={"posts": [pv(r.url.params["q"].replace(".", ""))], "cursor": "p2"})
    s = cb.rechercher(reg, D, depuis="a", jusqu_a="b", provenance="fictif", reference_f02=None,
                      client=httpx.Client(transport=httpx.MockTransport(gerer)), termes=[D, "veille"], pages_max=3)
    assert s["statut"] == "pagination_refusee" and s["tronque"] and s["refus"] == 2 and s["publications"] == 2
    assert [v["q"] for v in vus] == [D, D, "veille", "veille"] and all(v["domain"] == D for v in vus)
    s1 = cb.rechercher(reg, D, depuis="a", jusqu_a="b", provenance="fictif", reference_f02=None,
                       client=httpx.Client(transport=httpx.MockTransport(gerer)), termes=[D], pages_max=1)
    assert s1["tronque"] and s1["refus"] == 0  # une seule page demandée, curseur présent : tronqué, sans refus


# --- D02 sur le scénario fictif -----------------------------------------------------------------------------------
def _scenario(psl, fichier):
    from eidolon.coordination.propagation import analyser_propagation
    alertes = lire_jsonl(FIX / "alertes_fictives.jsonl", Alert)
    wl = construire_watchlist(psl, provenance="fictif", alertes=alertes,
                              dossiers_s8=lire_dossiers_s8([FIX / "second_axe_fictif.jsonl"]),
                              liste_analyste=lire_liste_analyste(FIX / "liste_analyste_fictive.txt"))
    r = Registre(wl["domaines"], psl, provenance="fictif", source="fixture:jetstream", cle=CLE)
    with open(FIX / fichier, encoding="utf-8") as f:
        cb.rejouer(f, r)
    return r, analyser_propagation(r.partages(), provenance="fictif", watchlist=wl, permutations=499)


def test_scenario_fictif_reseaux_detectes(psl):
    pytest.importorskip("networkx")
    r, g = _scenario(psl, "jetstream_fictif.jsonl")
    f10, f300 = g["fenetres"]["10"], g["fenetres"]["300"]
    # G1 (5 comptes, 1-8 s) seul à 10 s ; G1 + G2 (4 comptes, 23-100 s) à 300 s ; G3 (actualité commune) jamais.
    assert f10["lecture"] == "liens_significatifs" and len(f10["edges"]) == 10
    assert [c["size"] for c in f10["communities"]] == [5]
    assert len(f300["edges"]) == 16 and sorted(c["size"] for c in f300["communities"]) == [4, 5]
    assert f300["paires_testees"] > 16  # des paires G3 ont été testées, et rejetées
    # Les républications (G4) ne créent aucun lien.
    reposteurs = {c["compte"] for c in g["chronologie"] if c["type_partage"] == "republication"}
    assert reposteurs and not reposteurs & {x for e in f300["edges"] for x in (e["source"], e["target"])}
    assert g["exclusions"]["republication_hors_test"] == g["types_partage"]["republication"]
    assert g["exclusions"]["date_declaree_trop_ancienne"] == 1
    e = f10["edges"][0]
    assert e["contenus_communs"] and "p ajustée" in e["explication"] and e["urls_communes"] >= e["contenus_synchronises"]
    assert all(n["degre"] == 4 for n in f10["nodes"] if n["community"] is not None)
    assert g["watchlist"]["sans_partage"] == ["fictif-gazette-sans-partage.fr"]
    assert "did:" not in json.dumps(g)


def test_scenario_donnees_insuffisantes(psl):
    pytest.importorskip("networkx")
    _, g = _scenario(psl, "jetstream_insuffisant.jsonl")
    assert {r["lecture"] for r in g["resume"].values()} == {"donnees_insuffisantes"}


def test_aucun_lien_significatif_actualite_commune():
    pytest.importorskip("networkx")
    from eidolon.coordination.propagation import analyser_propagation
    import random
    rng = random.Random(1)
    t0 = datetime(2026, 11, 20, 8, tzinfo=timezone.utc)
    parts = []
    for c in range(8):
        for k in range(4):
            t = t0 + timedelta(hours=2 * k, seconds=rng.expovariate(1 / 3000))
            parts.append({"compte": f"ps_bluesky_{c:020x}", "content_id": f"url:{k}", "url": f"https://{D}/{k}",
                          "domaine": D, "publie_le": t.isoformat(), "observe_le": t.isoformat(), "operation": "create",
                          "origine_url": "embed", "source": "fixture", "provenance": "fictif", "type_partage": "original"})
    g = analyser_propagation(parts, provenance="fictif", permutations=499)
    assert g["resume"]["10"]["lecture"] == "aucun_lien_significatif"
    assert g["resume"]["10"]["paires_testees"] == 28


def test_provenances_et_pseudonymes_controles():
    from eidolon.coordination.propagation import evenements_d02
    p = {"compte": "ps_bluesky_" + "0" * 20, "content_id": "url:x", "publie_le": None, "observe_le": None,
         "source": "x", "provenance": "réel"}
    with pytest.raises(ValueError):
        evenements_d02([p], provenance="fictif")
    with pytest.raises(ValueError):
        evenements_d02([dict(p, compte=DID_A)], provenance="réel")


# --- E06 : API ------------------------------------------------------------------------------------------------------
def _client(tmp_path, monkeypatch, reel=False):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from app.api.main import app
    monkeypatch.setenv("EIDOLON_D04_DOSSIER", str(tmp_path))
    if reel:
        monkeypatch.setenv("EIDOLON_D04_AFFICHER_REEL", "1")
    else:
        monkeypatch.delenv("EIDOLON_D04_AFFICHER_REEL", raising=False)
    return TestClient(app)


def _graphe_reel(tmp_path, jeu="A-PK", **champs):
    from app.api import propagation
    g = json.loads(propagation.EXEMPLE_FICTIF.read_text(encoding="utf-8"))
    g.update({"provenance": "réel", "jeu": {"id": jeu, "titre": "Jeu de test"}, "expiration_utc": "2999-01-01T00:00:00Z", **champs})
    chemin = tmp_path / "reel" / jeu / "graphe.json"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(g))
    return g, chemin


def test_api_demo_fictive_par_defaut(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/propagation").json()   # exemple fictif versionné
    assert r["provenance"] == "fictif" and r["jeu"] == "demo" and r["fenetre"] == r["fenetre_principale"] == "60"
    assert set(r["resume"]) == {"10", "30", "60", "300"} and r["graphe"]["edges"]
    assert client.get("/api/propagation?fenetre=10").json()["graphe"]["lecture"] == "liens_significatifs"
    assert client.get("/api/propagation?fenetre=7").status_code == 400
    assert client.get("/api/propagation/jeux").json() == {"jeux": [{"id": "demo", "titre": "Démonstration fictive (scénario inventé)", "nature": "fictif"}], "reel_autorise": False}
    assert "did:" not in json.dumps(r)


def test_api_filtre_domaine(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/propagation", params={"domaine": "fictif-quotidien-patriote.fr", "fenetre": "300"}).json()
    assert {l["domaine"] for l in r["biparti"]["liens"]} == {"fictif-quotidien-patriote.fr"}
    assert {c["domaine"] for c in r["chronologie"]} == {"fictif-quotidien-patriote.fr"}
    assert all(any(c["domaine"] == "fictif-quotidien-patriote.fr" for c in e["contenus_communs"]) for e in r["graphe"]["edges"])
    assert client.get("/api/propagation", params={"domaine": "inconnu.fr"}).status_code == 400


def test_api_reel_jamais_de_repli_fictif(tmp_path, monkeypatch):
    _graphe_reel(tmp_path)
    client = _client(tmp_path, monkeypatch)
    assert client.get("/api/propagation?jeu=A-PK").status_code == 403          # non autorisé : refus, pas la démo
    client = _client(tmp_path, monkeypatch, reel=True)
    assert [j["id"] for j in client.get("/api/propagation/jeux").json()["jeux"]] == ["demo", "A-PK"]
    r = client.get("/api/propagation?jeu=A-PK")
    assert r.status_code == 200 and r.json()["provenance"] == "réel"
    assert client.get("/api/propagation?jeu=B-EIDOLON").status_code == 404      # absent : erreur explicite
    assert client.get("/api/propagation?jeu=../x").status_code in (400, 404)
    _graphe_reel(tmp_path, "VIEUX", expiration_utc="2026-01-01T00:00:00Z")
    assert client.get("/api/propagation?jeu=VIEUX").status_code == 410         # expiré (purge F02)
    assert "VIEUX" not in [j["id"] for j in client.get("/api/propagation/jeux").json()["jeux"]]


def test_api_refuse_identifiants_bruts(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch, reel=True)
    g, chemin = _graphe_reel(tmp_path)
    g["comptes"][0] = DID_A
    chemin.write_text(json.dumps(g))
    assert client.get("/api/propagation?jeu=A-PK").status_code == 422
    g, chemin = _graphe_reel(tmp_path)
    g["limites"] = g["limites"] + [f"fuite at://{DID_A}/app.bsky.feed.post/x"]
    chemin.write_text(json.dumps(g))
    assert client.get("/api/propagation?jeu=A-PK").status_code == 422
    g, chemin = _graphe_reel(tmp_path, provenance="fictif")
    assert client.get("/api/propagation?jeu=A-PK").status_code == 422          # jeu réel non réel : refusé


# --- Authentification AT Protocol (lecture seule) --------------------------------------------------------------------
def _serveur_auth(httpx, etat):
    """Faux PDS : createSession, refreshSession, searchPosts paginé (le curseur exige un jeton valide)."""
    def gerer(r):
        chemin = r.url.path
        if chemin.endswith("createSession"):
            corps = json.loads(r.content)
            if corps["password"] != "mot-de-passe-app-test":
                return httpx.Response(401, json={"error": "AuthenticationRequired"})
            return httpx.Response(200, json={"accessJwt": "acces-1", "refreshJwt": "rafraichi-1", "did": "did:plc:compteequipe",
                                             "handle": "equipe.test", "didDoc": {"service": [{"id": "#atproto_pds",
                                             "serviceEndpoint": "https://pds.exemple.test"}]}})
        if chemin.endswith("refreshSession"):
            assert r.headers["Authorization"] == "Bearer rafraichi-1"
            etat["refresh"] += 1
            return httpx.Response(200, json={"accessJwt": "acces-2", "refreshJwt": "rafraichi-2", "did": "did:plc:compteequipe"})
        if chemin.endswith("app.bsky.feed.searchPosts"):
            assert r.headers["atproto-proxy"] == "did:web:api.bsky.app#bsky_appview"
            if r.headers["Authorization"] == "Bearer acces-1" and etat["expirer"]:
                etat["expirer"] = False
                return httpx.Response(400, json={"error": "ExpiredToken"})
            page = int(r.url.params.get("cursor", "0"))
            posts = [{"uri": f"at://{DID_A}/app.bsky.feed.post/p{page}", "cid": "c", "author": {"did": DID_A},
                      "record": post(f"https://{D}/article-{page}")}]
            return httpx.Response(200, json={"posts": posts, **({"cursor": str(page + 1)} if page < 2 else {})})
        return httpx.Response(404)
    return gerer


def test_session_sans_mot_de_passe_et_mode_600(tmp_path):
    httpx = pytest.importorskip("httpx")
    from eidolon.coordination import bluesky_auth as ba
    etat = {"refresh": 0, "expirer": False}
    client = httpx.Client(transport=httpx.MockTransport(_serveur_auth(httpx, etat)))
    with pytest.raises(ba.SessionInvalide) as e:
        ba.creer_session("equipe.test", "mauvais", client=client)
    assert "mauvais" not in str(e.value)
    s = ba.creer_session("@equipe.test", "mot-de-passe-app-test", client=client)
    chemin = tmp_path / "secrets" / "session.json"
    ba.ecrire_session(s, chemin)
    assert oct(chemin.stat().st_mode & 0o777) == "0o600" and oct(chemin.parent.stat().st_mode & 0o777) == "0o700"
    assert "mot-de-passe-app-test" not in chemin.read_text() and s["pds"] == "https://pds.exemple.test"
    chemin.chmod(0o644)
    with pytest.raises(ba.SessionInvalide):
        ba.lire_session(chemin)


def test_client_authentifie_lecture_seule_renouvellement_pagination(tmp_path, reg):
    httpx = pytest.importorskip("httpx")
    from eidolon.coordination import bluesky_auth as ba
    etat = {"refresh": 0, "expirer": True}
    http = httpx.Client(transport=httpx.MockTransport(_serveur_auth(httpx, etat)))
    chemin = tmp_path / "session.json"
    ba.ecrire_session(ba.creer_session("equipe.test", "mot-de-passe-app-test", client=http), chemin)
    c = ba.ClientAuthentifie(chemin, client=http, max_requetes=50)
    with pytest.raises(ba.MethodeInterdite):
        c.get(f"{c.hote}/xrpc/com.atproto.repo.createRecord")
    with pytest.raises(ba.MethodeInterdite):
        c.get(f"{c.hote}/xrpc/chat.bsky.convo.listConvos")
    with pytest.raises(ba.MethodeInterdite):
        c.post(f"{c.hote}/xrpc/com.atproto.repo.createRecord")
    s = cb.rechercher(reg, D, depuis="a", jusqu_a="b", provenance="fictif", reference_f02=None, client=c, hote=c.hote,
                      termes=[D], pages_max=10)
    assert s["statut"] == "ok" and s["pages"] == 3 and not s["tronque"] and len(reg.partages()) == 3  # pages suivantes
    assert etat["refresh"] == 1 and c.renouvellements == 1                        # jeton expiré → renouvelé une fois
    assert json.loads(chemin.read_text())["accessJwt"] == "acces-2"
    texte = json.dumps(reg.partages()) + json.dumps(s)
    assert "acces-" not in texte and "rafraichi" not in texte and "compteequipe" not in texte
    c2 = ba.ClientAuthentifie(chemin, client=http, max_requetes=1)
    s2 = cb.rechercher(reg, D, depuis="a", jusqu_a="b", provenance="fictif", reference_f02=None, client=c2, hote=c2.hote,
                       termes=[D], pages_max=10, attendre=lambda x: None)
    assert c2.plafond_atteint() and c2.requetes == 1 and s2["statut"].startswith("interrompu")  # plafond respecté


def test_identifiants_de_clic_retires(psl):
    u = normaliser_url(f"https://{D}/a.html?ysclid=ly0m8766f712234536&p=3&ttclid=x&srsltid=y", psl)["url"]
    assert u == f"https://{D}/a.html?p=3"


# --- Mode « en direct » -------------------------------------------------------------------------------------------
def test_ecouter_rappel_periodique_meme_sans_partage(reg):
    temps = iter(range(0, 10_000))
    vus = []
    flux = [msg(DID_A, f"x{i}", post("https://autre.example.org/a"), seq=i) for i in range(30)]  # hors périmètre

    def rappel(r, etat):
        vus.append((etat, r.bilan["messages_recus"], len(r.partages())))
    cb.ecouter(reg, provenance="fictif", reference_f02=None, duree_max_s=10_000, max_messages=30,
               connecter=lambda u: _Flux(flux), horloge=lambda: next(temps), rappel=rappel, intervalle_s=10)
    assert vus[-1] == ("terminee", 30, 0) and len(vus) >= 2 and all(p == 0 for _, _, p in vus)
    assert [m for _, m, _ in vus] == sorted(m for _, m, _ in vus)        # compteurs croissants


def test_direct_instantanes_atomiques_et_recalcul_d02_economise(psl, tmp_path):
    pytest.importorskip("networkx")
    from eidolon.coordination.direct import Direct
    h = [1000.0]
    r = Registre([D], psl, provenance="fictif", source="test", cle=CLE)
    d = Direct(tmp_path, provenance="fictif", watchlist={"domaines": [D]}, jeu={"id": "demo-live"}, expiration_utc=None,
               permutations=19, intervalle_graphe_s=60, horloge=lambda: h[0])
    d(r)                                                                # aucun partage : état et graphe écrits quand même
    e = json.loads((tmp_path / "etat.json").read_text())
    assert e["statut"] == "active" and e["partages"] == 0 and (tmp_path / "graphe.json").is_file() and d.recalculs_d02 == 1
    for i, c in enumerate((DID_A, DID_B)):
        r.traiter_brut(msg(c, f"r{i}", post(f"https://{D}/x"), seq=i + 1))
    h[0] += 5
    d(r)                                                                # nouveaux partages, < 60 s : diffusion seule
    g = json.loads((tmp_path / "graphe.json").read_text())
    assert len(g["chronologie"]) == 2 and d.recalculs_d02 == 1 and g["live"]["partages"] == 2
    h[0] += 5
    d(r)                                                                # rien de neuf : pas de réécriture du graphe
    assert d.ecritures_graphe == 2 and json.loads((tmp_path / "etat.json").read_text())["duree_s"] == 10
    h[0] += 60
    r.traiter_brut(msg(DID_A, "r9", post(f"https://{D}/y"), seq=9))
    d(r)                                                                # nouveaux partages et ≥ 60 s : recalcul D02
    assert d.recalculs_d02 == 2
    r.traiter_brut(msg(DID_B, "r1", op="delete", seq=10))               # suppression d'un compte du graphe
    d(r, "terminee")
    e = json.loads((tmp_path / "etat.json").read_text())
    assert e["statut"] == "terminee" and e["partages"] == 2 and d.recalculs_d02 == 3
    assert not list(tmp_path.glob(".*.tmp")) and "did:" not in (tmp_path / "graphe.json").read_text()


def test_api_live_statuts_et_lecture_seule(tmp_path, monkeypatch, psl):
    pytest.importorskip("networkx")
    from datetime import datetime as dt
    from eidolon.coordination.direct import Direct
    client = _client(tmp_path, monkeypatch)
    assert client.get("/api/propagation/live?jeu=demo-live").status_code == 404     # rien n'est lancé par l'API
    assert client.get("/api/propagation?jeu=demo-live").status_code == 404
    r = Registre([D], psl, provenance="fictif", source="test", cle=CLE)
    r.traiter_brut(msg(DID_A, "r1", post(f"https://{D}/x")))
    Direct(tmp_path / "live_fictif", provenance="fictif", watchlist={"domaines": [D]}, jeu={"id": "demo-live"},
           expiration_utc=None, permutations=9)(r)
    jeux = client.get("/api/propagation/jeux").json()["jeux"]
    assert {"id": "demo-live", "titre": "Jetstream — En direct · rejeu FICTIF", "nature": "fictif", "live": True} in jeux
    e = client.get("/api/propagation/live?jeu=demo-live").json()
    assert e["statut"] == "active" and e["provenance"] == "fictif" and e["partages"] == 1
    assert client.get("/api/propagation?jeu=demo-live").json()["provenance"] == "fictif"
    etat = json.loads((tmp_path / "live_fictif" / "etat.json").read_text())
    etat["maj_utc"] = "2026-01-01T00:00:00.000Z"
    (tmp_path / "live_fictif" / "etat.json").write_text(json.dumps(etat))
    assert client.get("/api/propagation/live?jeu=demo-live").json()["statut"] == "interrompue"
    etat["statut"] = "terminee"
    (tmp_path / "live_fictif" / "etat.json").write_text(json.dumps(etat))
    assert client.get("/api/propagation/live?jeu=demo-live").json()["statut"] == "terminee"
    assert client.get("/api/propagation/live?jeu=JETSTREAM-LIVE").status_code == 403    # réel non autorisé
