"""Coordination entre domaines signalés (src/eidolon/coordination/) : corpus RSS, similarité, graphe, chaîne.
Données fictives uniquement."""
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace
from xml.etree.ElementTree import Element, SubElement, tostring

import numpy as np
import pytest

from eidolon.contract import Alert, Provenance, ecrire_jsonl, lire_jsonl
from eidolon.coordination.collecte_rss import construire_corpus, extraire_flux
from eidolon.coordination.graphe import Config, construire_graphe
from eidolon.coordination.pipeline import analyser
from eidolon.coordination.similarite import rapprocher_publications


def publication(i, domaine, texte, date="2026-12-03T10:00:00Z"):
    return dict(id_publication=i, domaine=domaine, texte=texte, publie_le=date, provenance="fictif")


# ------------------------------------------------------------------ corpus RSS
NOW="2026-12-03T12:00:00Z"
RSS=b"""<rss version="2.0"><channel><item><title>Une nouvelle bibliotheque ouvre samedi</title><link>https://a.test/article</link><pubDate>Thu, 03 Dec 2026 11:00:00 +0100</pubDate></item></channel></rss>"""
def alert(d,flag,nature="fictif"):
    return SimpleNamespace(id_candidat="cand:"+d,alerte=flag,provenance=SimpleNamespace(nature=nature))
def test_perimetre():
    appels=[]
    def lire(d):
        appels.append(d)
        return RSS
    c=construire_corpus([alert("a.test",True),alert("b.test",False),alert("c.test",True,"réel")],lire,collecte_le=NOW)
    assert appels==["a.test"]
    assert c["publications"][0]["publie_le"]=="2026-12-03T10:00:00Z"
def test_atom_sans_publication():
    atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Une nouvelle bibliotheque ouvre samedi</title><link href="/article"/><updated>2026-12-03T10:00:00Z</updated></entry></feed>'
    assert extraire_flux(atom,"a.test",NOW)[0]["publie_le"] is None
def test_refus():
    with pytest.raises(PermissionError):
        extraire_flux(RSS,"a.test",NOW,"réel")
    with pytest.raises(ValueError):
        extraire_flux(b'<!DOCTYPE rss><rss/>',"a.test",NOW)
    assert not extraire_flux(RSS.replace(b"a.test",b"b.test"),"a.test",NOW)
def test_date_future():
    assert extraire_flux(RSS.replace(b"11:00:00",b"23:00:00"),"a.test",NOW)[0]["publie_le"] is None


# ------------------------------------------------------------------ similarité
def test_lexical_et_perimetre():
    texte = "Une nouvelle réforme des transports publics est annoncée."
    pubs = [publication("a", "a.example", texte),
            publication("b", "b.example", texte),
            publication("c", "c.example", texte)]
    r = rapprocher_publications(pubs, domaines_signales=["a.example", "b.example"],
                                provenance="fictif", encodeur=False)
    assert len(r["evenements"]) == 2
    assert len(r["contenus"]) == 1
    assert r["exclusions"]["hors_perimetre"] == 1
    assert r["contenus"][0]["preuves"][0]["type"] == "copier-coller"


def test_semantique_sans_transitivite():
    pubs = [publication("a", "a.example", "Le conseil adopte une nouvelle mesure."),
            publication("b", "b.example", "Une décision est prise par les élus locaux."),
            publication("c", "c.example", "Les habitants assistent à une réunion publique.")]
    angles = np.array([0., .3, .6])
    def encodeur(textes):
        return np.column_stack([np.cos(angles), np.sin(angles)])
    r = rapprocher_publications(pubs, domaines_signales=[p["domaine"] for p in pubs],
                                provenance="fictif", encodeur=encodeur)
    assert sorted(len(c["publications"]) for c in r["contenus"]) == [1, 2]
    assert any(p["type"] == "reformulation" for c in r["contenus"] for p in c["preuves"])


def test_pipeline_synthetique():
    pubs = []
    debut = datetime(2026, 12, 3, tzinfo=timezone.utc)
    textes = ["Le conseil municipal annonce une réforme des transports.",
              "Une tempête traverse le littoral et provoque des inondations.",
              "Les chercheurs découvrent une nouvelle espèce marine.",
              "Le musée inaugure une exposition de sculptures anciennes.",
              "Les agriculteurs présentent leurs récoltes au marché régional.",
              "Une équipe remporte la finale du championnat de basket."]
    for k, texte in enumerate(textes):
        for domaine in ("a.example", "b.example"):
            pubs.append(publication(f"{domaine}-{k}", domaine, texte,
                        (debut + timedelta(hours=3*k)).isoformat()))
    r = rapprocher_publications(pubs, domaines_signales=["a.example", "b.example"],
                                provenance="fictif", encodeur=False)
    assert len(r["contenus"]) == 6
    g = construire_graphe(r["evenements"], provenance="fictif",
                          config=Config(permutations=999))
    assert len(g["nodes"]) == 2
    assert len(g["edges"]) == 1
    assert len(g["communities"]) == 1


# ------------------------------------------------------------------ graphe
def events():
    start = datetime(2026,12,1,tzinfo=timezone.utc)
    return [dict(entity_id=d,content_id=str(i),
                 timestamp=(start+timedelta(hours=3*i,seconds=offset)).isoformat(),
                 provenance="fictif")
            for i in range(6) for d,offset in [("a",0),("b",20),("c",7200)]]

def test_reproductible_et_doublons():
    e = events()
    g = construire_graphe(e,provenance="fictif")
    assert g == construire_graphe(list(reversed(e))+e,provenance="fictif")
    assert {(x["source"],x["target"]) for x in g["edges"]} == {("a","b")}

def test_dates_absentes():
    g = construire_graphe([dict(entity_id="a",content_id="x",timestamp=None)],
                           provenance="fictif")
    assert g["sans_date"] == 1
    assert g["statut"] == "donnees_insuffisantes"
    assert not g["edges"]

def test_provenance_et_fuseau():
    e = events()[0]
    with pytest.raises(ValueError):
        construire_graphe([dict(e,provenance="réel")],provenance="fictif")
    with pytest.raises(ValueError):
        construire_graphe([dict(e,timestamp="2026-12-01T10:00:00")],provenance="fictif")

def test_bloc_degenere():
    e = [dict(entity_id=d,content_id=str(i),timestamp=f"2026-12-0{i+1}T10:00:00Z")
         for i in range(3) for d in ("a","b")]
    g = construire_graphe(e,provenance="fictif",config=Config(permutations=99))
    assert g["paires_testees"] == 1
    assert not g["edges"]


# ------------------------------------------------------------------ chaîne
def test_veto():
    p = [publication("a","a.test","Le prix augmente de cinq pour cent.",None),
         publication("b","b.test","Le prix diminue de cinq pour cent.",None)]
    r = rapprocher_publications(p,domaines_signales=["a.test","b.test"],
        provenance="fictif",encodeur=lambda t: np.ones((len(t),2)),
        contradiction=lambda a,b: True)
    assert len(r["contenus"]) == 2
    assert r["exclusions"]["contradictions"] == 1

def test_pipeline():
    p = []
    sujets = ["Une bibliothèque ouvre ses portes au public.",
              "Un train traverse le viaduc des montagnes.",
              "Des chercheurs observent une étoile lointaine.",
              "Le musée expose une sculpture ancienne.",
              "Une équipe remporte le tournoi régional.",
              "Les agriculteurs récoltent des pommes rouges."]
    debut = datetime(2026,12,1,tzinfo=timezone.utc)
    for i, texte in enumerate(sujets):
        for d, delta in [("a.test",0),("b.test",20)]:
            p.append(publication(f"{d}-{i}",d,texte,(debut+timedelta(hours=3*i,seconds=delta)).isoformat()))
    g = analyser(p,domaines_signales=["a.test","b.test","c.test"],
                 provenance="fictif",encodeur=False)
    assert len(g["edges"]) == 1
    assert g["communities"][0]["size"] == 2
    assert g["communities"][0]["densite"] == 1
    assert next(n for n in g["nodes"] if n["id"]=="c.test")["statut"] == "sans_publication_exploitable"


# ------------------------------------------------------------------ intégration hors ligne : contrat Alert, XML RSS, corpus, graphe
SUJETS = [
    "Une bibliothèque ouvre ses portes au public.",
    "Un train traverse le viaduc des montagnes.",
    "Des chercheurs observent une étoile lointaine.",
    "Le musée expose une sculpture ancienne.",
    "Une équipe remporte le tournoi régional.",
    "Les agriculteurs récoltent des pommes rouges.",
    "Un observatoire mesure la température marine.",
    "La piscine municipale accueille des nageurs.",
    "Une chorale répète un concert de printemps.",
    "Des ingénieurs restaurent une turbine hydraulique.",
    "Le jardin botanique présente des orchidées rares.",
    "Une association organise une randonnée forestière.",
]
def flux(d, textes, decalage):
    racine=Element("rss",version="2.0")
    canal=SubElement(racine,"channel")
    for i, texte in enumerate(textes):
        item=SubElement(canal,"item")
        SubElement(item,"title").text=texte
        SubElement(item,"link").text=f"https://{d}/article-{i}"
        date=datetime(2026,12,2,tzinfo=timezone.utc)+timedelta(hours=3*i,seconds=decalage)
        SubElement(item,"pubDate").text=format_datetime(date)
    return tostring(racine,encoding="utf-8")

def test_alertes_rss_graphe(tmp_path):
    domaines=[f"{x}.test" for x in "abcdefgh"]
    alertes=[Alert(id_alerte=f"alert:{d}:none",id_candidat=f"cand:{d}",
                   jour_alerte="2026-12-02",alerte=d!="h.test",ids_evidence=[],
                   provenance=Provenance(nature="fictif",note="Test D02")) for d in domaines]
    chemin=tmp_path/"alertes.jsonl.gz"
    ecrire_jsonl(chemin,alertes)
    for i,d in enumerate(domaines):
        textes=SUJETS[:6] if i<3 else SUJETS[6:] if i<6 else [
            "Un atelier fabrique des instruments de musique.",
            "Le phare côtier retrouve sa lentille historique.",
            "Des bénévoles nettoient les berges du fleuve."]
        (tmp_path/(d+".xml")).write_bytes(flux(d,textes,20*(i%3)))
    appels=[]
    def lire(d):
        appels.append(d)
        return (tmp_path/(d+".xml")).read_bytes()
    corpus=construire_corpus(lire_jsonl(chemin,Alert),lire,
                              collecte_le="2026-12-03T12:00:00Z")
    assert appels==domaines[:7]
    assert len(corpus["publications"])==39
    g=analyser(corpus["publications"],domaines_signales=corpus["domaines_signales"],
               provenance=corpus["provenance"],encodeur=False)
    assert len(g["nodes"])==7
    assert len(g["edges"])==6
    groupes={}
    for n in g["nodes"]:
        if n["community"] is not None:
            groupes.setdefault(n["community"],set()).add(n["id"])
    assert {frozenset(x) for x in groupes.values()}=={
        frozenset(domaines[:3]),frozenset(domaines[3:6])}
    assert next(n for n in g["nodes"] if n["id"]=="g.test")["community"] is None
