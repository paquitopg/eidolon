from datetime import datetime, timedelta, timezone
from eidolon.coordination.pipeline import analyser
from eidolon.coordination.similarite import rapprocher_publications

def publication(i, d, texte, date):
    return dict(id_publication=i,domaine=d,texte=texte,publie_le=date,provenance="fictif")

def test_veto():
    p = [publication("a","a.test","Le prix augmente de cinq pour cent.",None),
         publication("b","b.test","Le prix diminue de cinq pour cent.",None)]
    import numpy as np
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
