"""Integration hors ligne : contrat Alert, XML RSS, corpus, graphe."""
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from eidolon.contract import Alert, Provenance, ecrire_jsonl, lire_jsonl
from eidolon.coordination.collecte_rss import construire_corpus
from eidolon.coordination.pipeline import analyser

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
