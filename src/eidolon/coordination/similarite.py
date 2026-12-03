"""D02: rapprochement hors ligne des textes des domaines signalés.
Entrée provisoire: id_publication, domaine, texte, publie_le, provenance.
Même granularité de texte pour tout le lot; aucune collecte réseau.
"""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from itertools import combinations
import json


@dataclass(frozen=True)
class ConfigSimilarite:
    seuil_grapheme: float = .90
    seuil_semantique: float = .92
    longueur_min: int = 20

    def __post_init__(self):
        if not (0 < self.seuil_grapheme <= 1 and 0 < self.seuil_semantique <= 1):
            raise ValueError("Seuil invalide")
        if self.longueur_min < 1:
            raise ValueError("Longueur minimale invalide")


def rapprocher_publications(publications, *, domaines_signales, provenance,
                            config=ConfigSimilarite(), encodeur=None, contradiction=None):
    """Réutilise encoder_e5 de B04; encodeur=False pour un test lexical seul.
    Regroupement glouton à compatibilité complète, indépendant des dates.
    Retourne les événements pour construire_graphe et les preuves de rapprochement.
    """
    from rapidfuzz import fuzz, utils
    if provenance not in ("réel", "fictif"):
        raise ValueError("Provenance invalide")
    autorises = set(domaines_signales)
    lignes = {}
    exclusions = dict(hors_perimetre=0, texte_court=0, sans_date=0, contradictions=0)
    for p in publications:
        if p["provenance"] != provenance:
            raise ValueError("Provenances mélangées")
        if p["domaine"] not in autorises:
            exclusions["hors_perimetre"] += 1
            continue
        texte = " ".join(p["texte"].split())
        if len(texte) < config.longueur_min:
            exclusions["texte_court"] += 1
            continue
        ident = p["id_publication"]
        if not isinstance(ident, str) or not ident.strip():
            raise ValueError("Identifiant invalide")
        date = p.get("publie_le")
        if date and datetime.fromisoformat(date).utcoffset() is None:
            raise ValueError("Date sans fuseau")
        ligne = (p["domaine"], texte, date)
        if ident in lignes and lignes[ident] != ligne:
            raise ValueError("Identifiant conflictuel")
        lignes[ident] = ligne
    ids = sorted(lignes)
    textes = [lignes[i][1] for i in ids]
    vecteurs = None
    if textes and encodeur is not False:
        import numpy as np
        if encodeur is None:
            from eidolon.indices.contenu import encoder_e5
            encodeur = encoder_e5
        vecteurs = np.asarray(encodeur(textes), dtype=float)
        if vecteurs.ndim != 2 or len(vecteurs) != len(textes):
            raise ValueError("Dimensions encodeur invalides")
        normes = np.linalg.norm(vecteurs, axis=1)
        if not np.isfinite(vecteurs).all() or (normes == 0).any():
            raise ValueError("Vecteurs invalides")
        vecteurs = vecteurs / normes[:, None]
    scores = {}
    for i, j in combinations(range(len(ids)), 2):
        lexical = fuzz.ratio(textes[i], textes[j], processor=utils.default_process) / 100
        if lexical >= config.seuil_grapheme:
            scores[i, j] = (lexical, "copier-coller")
        elif vecteurs is not None:
            sem = float(vecteurs[i] @ vecteurs[j])
            if sem >= config.seuil_semantique:
                scores[i, j] = (min(1., sem), "reformulation")
    if contradiction is not None:
        for i, j in list(scores):
            if contradiction(textes[i], textes[j]):
                del scores[i, j]
                exclusions['contradictions'] += 1
    groupes = {i: {i} for i in range(len(ids))}
    racines = list(range(len(ids)))
    for (i, j), _ in sorted(scores.items(), key=lambda x: (-x[1][0], x[0])):
        a, b = racines[i], racines[j]
        if a != b and all(tuple(sorted((x, y))) in scores
                          for x in groupes[a] for y in groupes[b]):
            for x in groupes[b]:
                racines[x] = a
            groupes[a].update(groupes.pop(b))
    evenements, contenus = [], []
    for membres in sorted(groupes.values(), key=min):
        indices = sorted(membres)
        publications_ids = [ids[i] for i in indices]
        cid = "contenu:" + sha256(json.dumps(publications_ids, ensure_ascii=False).encode()).hexdigest()
        preuves = [{"a": ids[i], "b": ids[j], "score": scores[i,j][0],
                    "type": scores[i,j][1]} for i,j in combinations(indices,2)
                   if lignes[ids[i]][0] != lignes[ids[j]][0]]
        contenus.append({"content_id": cid, "publications": publications_ids, "preuves": preuves})
        for i in indices:
            domaine, _, date = lignes[ids[i]]
            exclusions["sans_date"] += not bool(date)
            evenements.append({"entity_id": domaine, "content_id": cid,
                               "timestamp": date, "provenance": provenance,
                               "publication_id": ids[i]})
    return {"evenements": evenements, "contenus": contenus, "exclusions": exclusions}
