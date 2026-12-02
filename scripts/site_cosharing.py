"""D02 exploratoire : graphe de coordination éditoriale entre domaines.

Entrée : iterable de mappings domain, content_id, timestamp (ISO 8601 avec
fuseau). Les domaines sont déjà normalisés et sélectionnés en amont.
Les content_id sont attribués par un rapprochement de contenus externe.
Aucune collecte, écriture disque ou connexion réseau.
Dépendance locale : networkx >= 3.2, < 4.
"""
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations
from math import exp, isfinite, sqrt
from statistics import mean, median

import networkx as nx


def build_cosharing_graph(
    publications,
    *,
    tau_minutes=10.0,
    max_delay_minutes=60.0,
    min_shared_contents=2,
    min_weight=0.0,
    normalization="none",
    resolution=1.0,
    seed=42,
):
    """Retourne un Graph NetworkX pondéré, avec cluster par domaine.

    Les paramètres sont exploratoires, non calibrés.
    Une seule contribution par paire de sites et contenu : première
    publication observée de chaque site. Les isolés ont cluster=None.
    """
    for name, value in (
        ("tau_minutes", tau_minutes),
        ("max_delay_minutes", max_delay_minutes),
        ("resolution", resolution),
    ):
        if not isfinite(value) or value <= 0:
            raise ValueError(f"{name} doit être strictement positif")
    if not isinstance(min_shared_contents, int) or min_shared_contents < 1:
        raise ValueError("min_shared_contents doit être un entier positif")
    if not isfinite(min_weight) or min_weight < 0:
        raise ValueError("min_weight doit être positif ou nul")
    if normalization not in {"none", "cosine"}:
        raise ValueError("normalization doit être none ou cosine")

    groups = defaultdict(dict)
    counts = defaultdict(set)
    for row in publications:
        domain = row["domain"]
        content = row["content_id"]
        if not isinstance(domain, str) or not domain.strip():
            raise ValueError("domain manquant ou invalide")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content_id manquant ou invalide")
        timestamp = row["timestamp"]
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
            raise ValueError("timestamp doit inclure un fuseau horaire")
        timestamp = timestamp.astimezone(timezone.utc)
        counts[domain].add(content)
        previous = groups[content].get(domain)
        if previous is None or timestamp < previous:
            groups[content][domain] = timestamp

    graph = nx.Graph(
        method="site-cosharing-v0",
        tau_minutes=tau_minutes,
        max_delay_minutes=max_delay_minutes,
        min_shared_contents=min_shared_contents,
        min_weight=min_weight,
        normalization=normalization,
        resolution=resolution,
        seed=seed,
    )
    for domain in sorted(counts):
        graph.add_node(domain, n_contents=len(counts[domain]), cluster=None)

    tau = tau_minutes * 60
    cutoff = max_delay_minutes * 60
    for content, sites in sorted(groups.items()):
        for (a, ta), (b, tb) in combinations(sorted(sites.items()), 2):
            delay = abs((ta - tb).total_seconds())
            if delay > cutoff:
                continue
            contribution = exp(-delay / tau)
            if contribution == 0:
                continue
            if not graph.has_edge(a, b):
                graph.add_edge(a, b, raw_weight=0.0, evidence=[])
            edge = graph[a][b]
            edge["raw_weight"] += contribution
            edge["evidence"].append({
                "content_id": content,
                "timestamp_a": ta.isoformat(),
                "timestamp_b": tb.isoformat(),
                "delay_seconds": delay,
                "contribution": contribution,
            })

    for a, b, edge in list(graph.edges(data=True)):
        delays = [item["delay_seconds"] for item in edge["evidence"]]
        edge["n_shared"] = len(delays)
        edge["mean_delay_seconds"] = mean(delays)
        edge["median_delay_seconds"] = median(delays)
        weight = edge["raw_weight"]
        if normalization == "cosine":
            weight /= sqrt(len(counts[a]) * len(counts[b]))
        edge["weight"] = weight
        if len(delays) < min_shared_contents or weight < min_weight:
            graph.remove_edge(a, b)

    active = graph.subgraph([n for n in graph if graph.degree(n) > 0])
    if active.number_of_edges():
        communities = nx.community.louvain_communities(
            active, weight="weight", resolution=resolution, seed=seed
        )
        for cluster, members in enumerate(sorted(communities, key=lambda c: sorted(c))):
            for domain in members:
                graph.nodes[domain]["cluster"] = cluster
    return graph
