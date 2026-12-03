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
    assert s == {"statut": "ok", "pages": 2, "publications": 2, "hits_total_annonce": 2, "tronque": False}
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
def test_api_propagation(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from eidolon import config
    from app.api import propagation
    from app.api.main import app
    monkeypatch.setattr(config, "SORTIES", tmp_path)
    client = TestClient(app)
    r = client.get("/api/propagation").json()   # exemple fictif versionné, servi par défaut
    assert r["provenance"] == "fictif" and set(r["fenetres"]) == {"10", "30", "60", "300"}
    assert "did:" not in json.dumps(r)
    g = json.loads(propagation.EXEMPLE_FICTIF.read_text(encoding="utf-8"))
    chemin = tmp_path / "propagation" / "graphe_bluesky.json"
    chemin.parent.mkdir()
    g["provenance"] = "réel"
    chemin.write_text(json.dumps(g))
    monkeypatch.delenv("EIDOLON_D04_AFFICHER_REEL", raising=False)
    assert client.get("/api/propagation").status_code == 422
    g["provenance"] = "fictif"
    g["comptes"][0] = DID_A
    chemin.write_text(json.dumps(g))
    assert client.get("/api/propagation").status_code == 422
