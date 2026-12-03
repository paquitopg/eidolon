"""Diagnostic synthétique avec E5 et NLI réels. Aucun téléchargement de flux.
Exécuter depuis la racine : python scripts/diagnostic_coordination_modeles.py
Les modèles peuvent être téléchargés au premier usage.
"""
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from eidolon.contract import Alert, Provenance
from eidolon.coordination.collecte_rss import construire_corpus
from eidolon.coordination.pipeline import analyser, ControleNLI
from eidolon.indices.contenu import encoder_e5

def main():
    paires=json.loads(Path("tests/fixtures/coordination/benchmark_similarite.json").read_text())["paires"]
    positifs=[p for p in paires if p["categorie"]=="reformulation"]
    negatifs={p["famille"]:p["b"] for p in paires if p["categorie"]=="contradiction"}
    domaines=[f"{x}.test" for x in "abcdef"]
    flux={}
    for d in domaines:
        root=Element("rss",version="2.0")
        canal=SubElement(root,"channel")
        for i,p in enumerate(positifs):
            item=SubElement(canal,"item")
            texte=negatifs[p["famille"]] if d=="d.test" else p["b"] if d in ("b.test","f.test") else p["a"]
            SubElement(item,"title").text=texte
            SubElement(item,"link").text=f"https://{d}/article-{i}"
            date=datetime(2026,12,1,tzinfo=timezone.utc)+timedelta(hours=3*i,seconds=20 if d=="b.test" else 40 if d=="c.test" else 7200 if d=="e.test" else 0)
            if d!="f.test":
                SubElement(item,"pubDate").text=format_datetime(date)
        flux[d]=tostring(root,encoding="utf-8")
    alertes=[Alert(id_alerte=f"alert:{d}:none",id_candidat=f"cand:{d}",jour_alerte="2026-12-01",
                   alerte=True,ids_evidence=[],provenance=Provenance(nature="fictif",note="Diagnostic modèles")) for d in domaines]
    corpus=construire_corpus(alertes,flux.get,collecte_le="2026-12-03T12:00:00Z")
    nli=ControleNLI()
    g=analyser(corpus["publications"],domaines_signales=domaines,provenance="fictif",encodeur=encoder_e5,contradiction=nli)
    attendu={("a.test","b.test"),("a.test","c.test"),("b.test","c.test")}
    obtenu={tuple(sorted((e["source"],e["target"]))) for e in g["edges"]}
    rapport=dict(provenance="fictif",publications=len(corpus["publications"]),
                 sans_date=g["sans_date"],contradictions=g["exclusions"]["contradictions"],
                 liens_attendus=sorted(attendu),liens_obtenus=sorted(obtenu),
                 liens_manquants=sorted(attendu-obtenu),liens_inattendus=sorted(obtenu-attendu),
                 communautes=g["communities"],statuts=g["nodes"],
                 succes=obtenu==attendu and g["sans_date"]==len(positifs) and g["exclusions"]["contradictions"]>0)
    sortie=Path("benchmark_d02_local")
    sortie.mkdir(exist_ok=True)
    (sortie/"graphe_modeles.json").write_text(json.dumps(g,ensure_ascii=False,indent=2))
    (sortie/"rapport_integration.json").write_text(json.dumps(rapport,ensure_ascii=False,indent=2))
    print(json.dumps(rapport,ensure_ascii=False,indent=2))
    if not rapport["succes"]:
        raise SystemExit(1)
if __name__=="__main__":
    main()
