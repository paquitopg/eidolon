"""Pipeline D02 hors ligne sur corpus autorisés, sans collecte.
Le contrôle NLI est optionnel et expérimental, jamais une vérification de vérité.
"""
from dataclasses import asdict
from collections import defaultdict
from eidolon.coordination.similarite import rapprocher_publications, ConfigSimilarite
from eidolon.coordination.graphe import construire_graphe, Config


class ControleNLI:
    """Contradiction dans les deux sens; modèle téléchargé au premier usage."""
    def __init__(self, modele="MoritzLaurer/mDeBERTa-v3-base-mnli-xnli", seuil=.8):
        if not 0 < seuil <= 1:
            raise ValueError("Seuil NLI invalide")
        from transformers import pipeline
        self.modele = modele
        self.seuil = seuil
        self.classifier = pipeline("text-classification", model=modele, device=-1)

    def __call__(self, a, b):
        sorties = self.classifier(
            [{"text": a, "text_pair": b}, {"text": b, "text_pair": a}],
            top_k=None, truncation=True)
        scores = []
        for sortie in sorties:
            labels = {x["label"].lower(): x["score"] for x in sortie}
            if "contradiction" not in labels:
                raise ValueError("Modèle NLI sans label contradiction explicite")
            scores.append(labels["contradiction"])
        return max(scores) >= self.seuil


def analyser(publications, *, domaines_signales, provenance,
             similarite=ConfigSimilarite(seuil_grapheme=.99, seuil_semantique=.96),
             graphe=Config(), encodeur=None, contradiction=None):
    """Les publications suivent le contrat provisoire D02, pas le score B04.
    contradiction(a,b) retourne True pour exclure une paire du regroupement.
    """
    publications = list(publications)
    domaines_signales = sorted(set(domaines_signales))
    r = rapprocher_publications(publications, domaines_signales=domaines_signales,
                               provenance=provenance, config=similarite,
                               encodeur=encodeur, contradiction=contradiction)
    g = construire_graphe(r["evenements"], provenance=provenance, config=graphe)
    g["similarite"] = asdict(similarite)
    g["controle_contradiction"] = contradiction is not None
    g["exclusions"] = r["exclusions"]
    g["contenus"] = r["contenus"]
    g["evenements"] = r["evenements"]
    # Domaines sans publication datée: visibles, mais non évaluables.
    presents = {n["id"] for n in g["nodes"]}
    for n in g["nodes"]:
        n["statut"] = "observe"
    g["nodes"].extend({"id": d, "community": None, "statut": "sans_publication_exploitable"}
                      for d in domaines_signales if d not in presents)
    for c in g["communities"]:
        membres = {n["id"] for n in g["nodes"] if n["community"] == c["id"]}
        liens = [e for e in g["edges"] if e["source"] in membres and e["target"] in membres]
        c["liens_internes"] = len(liens)
        c["poids_total"] = sum(e["weight"] for e in liens)
        c["densite"] = 2 * len(liens) / (len(membres)*(len(membres)-1)) if len(membres)>1 else 0
    return g
