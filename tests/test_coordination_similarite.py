from datetime import datetime, timedelta, timezone

from eidolon.coordination.similarite import rapprocher_publications
from eidolon.coordination.graphe import construire_graphe, Config


def publication(i, domaine, texte, date="2026-12-03T10:00:00Z"):
    return dict(id_publication=i, domaine=domaine, texte=texte,
                publie_le=date, provenance="fictif")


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
    import numpy as np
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
