"""D02 : moteur hors ligne, indépendant de B04 et de la collecte.
Entrée : événements déjà rapprochés (entity_id, content_id, timestamp UTC).
Aucune requête réseau. Les seuils sont exploratoires, non calibrés.
"""
from collections import defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from itertools import combinations
from math import exp, isfinite
from random import Random

VERSION = "0.1.0"


@dataclass(frozen=True)
class Config:
    fenetre_secondes: float = 3600
    tau_secondes: float = 600
    minimum_contenus: int = 3
    permutations: int = 999
    alpha: float = 0.05
    resolution: float = 1.0
    seed: int = 42

    def __post_init__(self):
        if not all(isfinite(x) and x > 0 for x in
                   (self.fenetre_secondes, self.tau_secondes, self.resolution)):
            raise ValueError("Paramètres temporels/résolution invalides")
        if self.minimum_contenus < 1 or self.permutations < 1 or not 0 < self.alpha < 1:
            raise ValueError("Paramètres statistiques invalides")


def _poids(lignes, cfg):
    contenus = defaultdict(dict)
    for entite, contenu, date in lignes:
        # Une seule publication par entité et contenu : la première observée.
        d = contenus[contenu]
        d[entite] = min(d.get(entite, date), date)
    poids = defaultdict(float)
    delais = defaultdict(list)
    for contenu, dates in contenus.items():
        for a, b in combinations(sorted(dates), 2):
            dt = abs((dates[a] - dates[b]).total_seconds())
            if dt <= cfg.fenetre_secondes:
                poids[a, b] += exp(-dt / cfg.tau_secondes)
                delais[a, b].append(dt)
    return poids, delais


def _bh(p):
    ordre = sorted(p, key=p.get)
    q = {}
    courant = 1.0
    for i in range(len(ordre), 0, -1):
        cle = ordre[i-1]
        courant = min(courant, p[cle] * len(ordre) / i)
        q[cle] = courant
    return q


def construire_graphe(evenements, *, provenance, config=Config()):
    """Retour JSON sérialisable. Les comptes doivent être pseudonymisés en amont.
    Ne pas mélanger sites et comptes, ni données réelles et fictives.
    """
    import networkx as nx

    if provenance not in ("réel", "fictif"):
        raise ValueError("Provenance obligatoire")
    uniques = {}
    sans_date = 0
    for e in evenements:
        if e.get("provenance", provenance) != provenance:
            raise ValueError("Provenances mélangées")
        a, c = e["entity_id"], e["content_id"]
        if not isinstance(a, str) or not a.strip() or not isinstance(c, str) or not c.strip():
            raise ValueError("Identifiant vide ou invalide")
        if not e.get("timestamp"):
            sans_date += 1
            continue
        t = datetime.fromisoformat(e["timestamp"])
        if t.utcoffset() is None:
            raise ValueError("Horodatage sans fuseau")
        t = t.astimezone(timezone.utc)
        uniques[a, c] = min(uniques.get((a, c), t), t)
    lignes = [(a, c, t) for (a, c), t in sorted(uniques.items())]
    obs, delais = _poids(lignes, config)
    # Famille de tests fixée sans utiliser les écarts temporels observés.
    par_contenu = defaultdict(set)
    for a, c, t in lignes:
        par_contenu[c].add(a)
    communs = defaultdict(int)
    for entites in par_contenu.values():
        for paire in combinations(sorted(entites), 2):
            communs[paire] += 1
    paires = sorted(p for p, n in communs.items() if n >= config.minimum_contenus)
    blocs = defaultdict(list)
    for i, (a, c, t) in enumerate(lignes):
        blocs[a, t.date()].append(i)
    rng = Random(config.seed)
    sommes = dict.fromkeys(paires, 0.0)
    depassements = dict.fromkeys(paires, 0)
    for _ in range(config.permutations if paires else 0):
        sim = lignes.copy()
        for indices in blocs.values():
            dates = [lignes[i][2] for i in indices]
            rng.shuffle(dates)
            for i, t in zip(indices, dates):
                a, c, _ = lignes[i]
                sim[i] = (a, c, t)
        poids, _ = _poids(sim, config)
        for p in paires:
            v = poids.get(p, 0.0)
            sommes[p] += v
            depassements[p] += v >= obs.get(p, 0.0) - 1e-12
    q = _bh({p: (1 + depassements[p]) / (1 + config.permutations) for p in paires})
    g = nx.Graph()
    g.add_nodes_from(sorted({a for a, _, _ in lignes}))
    for p in paires:
        attendu = sommes[p] / config.permutations
        exces = obs.get(p, 0.0) - attendu
        ds = delais.get(p, [])
        if len(ds) >= config.minimum_contenus and q[p] <= config.alpha and exces > 0:
            g.add_edge(*p, weight=exces, poids_observe=obs[p], poids_nul=attendu,
                       contenus_synchronises=len(ds), delai_moyen_secondes=sum(ds)/len(ds),
                       p_value_ajustee=q[p])
    actifs = g.subgraph([n for n in g if g.degree(n)])
    groupes = nx.community.louvain_communities(actifs, weight="weight",
                resolution=config.resolution, seed=config.seed) if actifs.number_of_edges() else []
    groupes = sorted((sorted(gr) for gr in groupes))
    appartenance = {n: i for i, gr in enumerate(groupes) for n in gr}
    return {"version": VERSION, "provenance": provenance, "config": asdict(config),
            "statut": "calcule" if paires else "donnees_insuffisantes",
            "sans_date": sans_date, "evenements_uniques": len(lignes),
            "paires_testees": len(paires),
            "nodes": [{"id": n, "community": appartenance.get(n)} for n in g],
            "edges": [{"source": a, "target": b, **d} for a, b, d in g.edges(data=True)],
            "communities": [{"id": i, "size": len(gr)} for i, gr in enumerate(groupes)]}
