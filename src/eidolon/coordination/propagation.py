"""D04 → D02 : co-partage synchronisé de comptes Bluesky (pseudonymisés) sur les URL des domaines signalés.

Ne réécrit pas le moteur : convertit les partages (bluesky.Registre) au format générique de
`graphe.construire_graphe` (entity_id = compte pseudonymisé, content_id = URL normalisée, timestamp = heure de
publication) et l'appelle tel quel : modèle nul par permutations (entité × jour UTC), minimum de contenus communs,
Benjamini-Hochberg, Louvain. Population distincte de D02 « domaines » : jamais mélangées.

Fenêtres exploratoires 10, 30, 60, 300 s, fixées AVANT de voir les données ; tau = fenêtre / 6 (même rapport que
D02 : 600 / 3600). Chaque fenêtre est une analyse séparée (BH dans la fenêtre, pas entre fenêtres).

Trois lectures, jamais une conclusion de malveillance :
- « donnees_insuffisantes » : aucune paire de comptes n'a assez de contenus communs pour être testée ;
- « aucun_lien_significatif » : des paires testées, aucune au-dessus du modèle nul après correction ;
- « liens_significatifs » : des liens observés, à examiner par un analyste (actualité commune possible).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime

from eidolon.coordination.bluesky import TYPES_D02, VERSION as VERSION_COLLECTE
from eidolon.coordination.graphe import VERSION as VERSION_GRAPHE, Config, construire_graphe

VERSION = "d04-propagation-0.1.0"
FENETRES = (10, 30, 60, 300)
FENETRE_AFFICHEE = 60
ECART_MAX_DECLARATION_S = 3600   # Jetstream : createdAt antérieur de plus d'1 h à l'observation → date non fiable
AVANCE_MAX_DECLARATION_S = 60    # createdAt postérieur à l'observation (horloge client) → date non fiable
LIMITES = [
    "Un lien statistique n'est pas une preuve de coordination, encore moins de malveillance : actualité commune, "
    "robots de veille, reprises d'un même compte source.",
    "Heure de publication déclarée (createdAt) : falsifiable ; les dates incohérentes avec l'observation sont exclues.",
    "Collecte non exhaustive (index searchPosts, période d'écoute Jetstream) : absence de lien ≠ absence de coordination.",
    "Plusieurs fenêtres testées : analyses exploratoires, pas de correction entre fenêtres.",
    "Permutations par compte et jour UTC : ne préservent pas les rythmes d'activité intra-journaliers.",
    "Republications natives et citations sans lien : affichées, exclues des tests (pas des partages indépendants) ; "
    "rattachées seulement si la publication d'origine est dans les données locales.",
    "Copier-coller : égalité exacte d'empreintes HMAC du texte (sans URL), pas de similarité approchée ; "
    "le texte n'est pas conservé.",
    "Centralités : descriptives, sur le graphe des liens retenus de la fenêtre ; pas un score de coordination.",
    "Dates de création des comptes non utilisées (non collectées ; jamais déduites de la première publication).",
]


def _t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def date_d02(p, horodatage="publie"):
    """(horodatage retenu pour D02 ou None, raison d'exclusion de la date déclarée ou None)."""
    t = p["publie_le"] if horodatage == "publie" else p["observe_le"]
    if horodatage == "publie" and t and p.get("observe_le"):
        ecart = (_t(p["observe_le"]) - _t(t)).total_seconds()
        if ecart < -AVANCE_MAX_DECLARATION_S:
            return None, "date_declaree_posterieure_a_l_observation"
        if p["source"].endswith("jetstream") and ecart > ECART_MAX_DECLARATION_S:
            return None, "date_declaree_trop_ancienne"
    return t, None


def evenements_d02(partages, *, provenance: str, horodatage: str = "publie"):
    """Partages → événements génériques D02, et exclusions comptées (dates non fiables)."""
    if horodatage not in ("publie", "observe"):
        raise ValueError("horodatage : publie ou observe")
    evenements, exclusions = [], Counter()
    for p in partages:
        if p["provenance"] != provenance:
            raise ValueError("Provenances mélangées")
        if not str(p["compte"]).startswith("ps_bluesky_"):
            raise ValueError("Compte non pseudonymisé")
        type_ = p.get("type_partage", "original")
        if type_ not in TYPES_D02:
            # Une republication native ou une citation sans lien n'est pas un partage indépendant.
            exclusions[f"{type_}_hors_test"] += 1
            continue
        t, raison = date_d02(p, horodatage)
        if raison:
            exclusions[raison] += 1
        if not t:
            exclusions["sans_date_exploitable"] += 1
        evenements.append({"entity_id": p["compte"], "content_id": p["content_id"], "timestamp": t,
                           "provenance": provenance})
    return evenements, exclusions


def _premiers(evenements):
    """Première publication par (compte, contenu), comme le moteur."""
    premiers = {}
    for e in evenements:
        if e["timestamp"]:
            k, t = (e["entity_id"], e["content_id"]), _t(e["timestamp"])
            premiers[k] = min(premiers.get(k, t), t)
    return premiers


def lecture(g) -> str:
    if g["statut"] == "donnees_insuffisantes":
        return "donnees_insuffisantes"
    return "liens_significatifs" if g["edges"] else "aucun_lien_significatif"


def _expliquer(g, premiers, contenus, fenetre, empreintes):
    """Pour chaque lien : contenus communs, délais observés, résultat statistique, textes identiques."""
    par_compte = defaultdict(dict)
    for (a, c), t in premiers.items():
        par_compte[a][c] = t
    for e in g["edges"]:
        a, b = par_compte[e["source"]], par_compte[e["target"]]
        communs = []
        for c in sorted(set(a) & set(b)):
            dt = abs((a[c] - b[c]).total_seconds())
            fa, fb = empreintes.get((e["source"], c)), empreintes.get((e["target"], c))
            communs.append({"content_id": c, "url": contenus[c]["url"], "domaine": contenus[c]["domaine"],
                            "delai_secondes": dt, "dans_fenetre": dt <= fenetre,
                            "texte_identique": bool(fa and fa == fb)})
        e["textes_identiques"] = sum(x["texte_identique"] for x in communs)
        e["urls_communes"] = len(communs)
        e["contenus_communs"] = communs
        e["delai_median_secondes"] = sorted(x["delai_secondes"] for x in communs if x["dans_fenetre"])[
            (e["contenus_synchronises"] - 1) // 2] if e["contenus_synchronises"] else None
        e["explication"] = (f"{e['contenus_synchronises']} URL partagées à moins de {fenetre:g} s d'écart sur "
                            f"{len(communs)} URL communes (délai moyen {e['delai_moyen_secondes']:.1f} s) ; "
                            f"poids observé {e['poids_observe']:.2f} contre {e['poids_nul']:.2f} attendu sous le "
                            f"modèle nul ; p ajustée (BH) {e['p_value_ajustee']:.3g}"
                            + (f" ; texte identique sur {e['textes_identiques']} de ces URL (empreinte HMAC)" if e["textes_identiques"] else "")
                            + ".")


def _centralites(g):
    """Degré, force (somme des poids) et intermédiarité sur le graphe des liens retenus. Indicateurs descriptifs."""
    import networkx as nx
    h = nx.Graph()
    h.add_nodes_from(n["id"] for n in g["nodes"])
    for e in g["edges"]:
        h.add_edge(e["source"], e["target"], weight=e["weight"], distance=1 / e["weight"] if e["weight"] else 1e9)
    inter = nx.betweenness_centrality(h, weight="distance", normalized=True) if h.number_of_edges() else {}
    for n in g["nodes"]:
        n["degre"] = h.degree(n["id"])
        n["force"] = round(h.degree(n["id"], weight="weight"), 6)
        n["intermediarite"] = round(inter.get(n["id"], 0.0), 6)


def analyser_propagation(partages, *, provenance: str, watchlist: dict | None = None, fenetres=FENETRES,
                         minimum_contenus: int = 3, permutations: int = 999, alpha: float = .05, seed: int = 42,
                         horodatage: str = "publie", bilan_collecte: dict | None = None,
                         jeu: dict | None = None, expiration_utc: str | None = None) -> dict:
    """`jeu` : description du jeu (id, titre, nature, période, origine des domaines…), affichée telle quelle.
    `expiration_utc` : date de purge du graphe dérivé, la même que celle des partages (F02)."""
    partages = list(partages)
    evenements, exclusions = evenements_d02(partages, provenance=provenance, horodatage=horodatage)
    contenus = {}
    for p in partages:
        c = contenus.setdefault(p["content_id"], {"url": p["url"], "domaine": p["domaine"], "comptes": set()})
        c["comptes"].add(p["compte"])
    premiers = _premiers(evenements)
    empreintes = {}   # (compte, contenu) → empreinte HMAC du texte de la première publication
    for p in sorted(partages, key=lambda p: p["publie_le"] or "~"):
        if p.get("empreinte_texte") and p.get("type_partage", "original") in TYPES_D02:
            empreintes.setdefault((p["compte"], p["content_id"]), p["empreinte_texte"])
    par_fenetre = {}
    for w in fenetres:
        cfg = Config(fenetre_secondes=w, tau_secondes=w / 6, minimum_contenus=minimum_contenus,
                     permutations=permutations, alpha=alpha, seed=seed)
        g = construire_graphe(evenements, provenance=provenance, config=cfg)
        g["lecture"] = lecture(g)
        _expliquer(g, premiers, contenus, w, empreintes)
        _centralites(g)
        for c in g["communities"]:
            membres = {n["id"] for n in g["nodes"] if n["community"] == c["id"]}
            liens = [e for e in g["edges"] if e["source"] in membres and e["target"] in membres]
            c["liens_internes"] = len(liens)
            c["poids_total"] = sum(e["weight"] for e in liens)
            c["densite"] = 2 * len(liens) / (len(membres) * (len(membres) - 1)) if len(membres) > 1 else 0
            c["urls_distinctes"] = len({x["content_id"] for e in liens for x in e["contenus_communs"]})
        par_fenetre[str(w)] = g

    # Biparti comptes ↔ domaines (partages observés, datés ou non).
    biparti = defaultdict(lambda: {"partages": 0, "urls": set(), "types": Counter()})
    for p in partages:
        b = biparti[p["compte"], p["domaine"]]
        b["partages"] += 1
        b["urls"].add(p["content_id"])
        b["types"][p.get("type_partage", "original")] += 1
    chronologie = sorted(({"compte": p["compte"], "domaine": p["domaine"], "content_id": p["content_id"],
                           "publie_le": p["publie_le"], "observe_le": p["observe_le"], "operation": p["operation"],
                           "origine_url": p["origine_url"], "source": p["source"],
                           "type_partage": p.get("type_partage", "original"),
                           # Abscisse de la chronologie : date retenue par D02, sinon l'observation (date exclue).
                           "t_affiche": date_d02(p, horodatage)[0] or p["observe_le"],
                           "date_exclue": date_d02(p, horodatage)[1] is not None} for p in partages),
                         key=lambda x: (x["t_affiche"] or "", x["compte"]))
    domaines = sorted({p["domaine"] for p in partages})
    return {
        "type": "propagation_bluesky", "version": VERSION,
        "jeu": jeu or {}, "expiration_utc": expiration_utc,
        "versions": {"collecte": VERSION_COLLECTE, "graphe": VERSION_GRAPHE},
        "provenance": provenance, "horodatage": horodatage,
        "parametres": {"fenetres": list(fenetres), "tau": "fenetre/6", "minimum_contenus": minimum_contenus,
                       "permutations": permutations, "alpha": alpha, "seed": seed,
                       "modele_nul": "permutation des horodatages par compte et jour UTC (D02)"},
        "fenetre_affichee": FENETRE_AFFICHEE if FENETRE_AFFICHEE in fenetres else fenetres[0],
        "resume": {str(w): {"lecture": g["lecture"], "paires_testees": g["paires_testees"],
                            "liens": len(g["edges"]), "communautes": len(g["communities"])}
                   for w, g in ((w, par_fenetre[str(w)]) for w in fenetres)},
        "fenetres": par_fenetre,
        "watchlist": {"domaines": (watchlist or {}).get("domaines", domaines),
                      "origines": (watchlist or {}).get("origines", {}),
                      "sans_partage": sorted(set((watchlist or {}).get("domaines", [])) - set(domaines))},
        "comptes": sorted({p["compte"] for p in partages}),
        "biparti": {"comptes": sorted({p["compte"] for p in partages}), "domaines": domaines,
                    "liens": [{"compte": a, "domaine": d, "partages": v["partages"], "urls": len(v["urls"]),
                               "types": dict(v["types"])}
                              for (a, d), v in sorted(biparti.items())]},
        "contenus": {c: {"url": v["url"], "domaine": v["domaine"], "comptes": len(v["comptes"])}
                     for c, v in sorted(contenus.items())},
        "chronologie": chronologie,
        "exclusions": dict(exclusions),
        "types_partage": dict(Counter(p.get("type_partage", "original") for p in partages)),
        "bilan_collecte": bilan_collecte or {},
        "limites": LIMITES,
    }


def parametres_graphe(fenetre, **kw) -> dict:
    return asdict(Config(fenetre_secondes=fenetre, tau_secondes=fenetre / 6, **kw))
