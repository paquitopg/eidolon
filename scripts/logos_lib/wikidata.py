"""Rapprochement domaine officiel → entité Wikidata → fichiers logo.

Méthode (choisie après sondage : les requêtes « tous les médias français » expirent sur le service public) :
  1. pour chaque domaine, on génère les IRI exactes plausibles de l'URL officielle (P856) :
     {http, https} × {domaine, www.domaine, hostnames de la source} × {"", "/"} ;
  2. requête SPARQL par lots (VALUES) → entités dont P856 vaut exactement l'une de ces IRI ;
  3. seconde requête sur les QID trouvés : toutes les déclarations P154 (logo) et P8972 (petit logo / icône),
     avec rang et qualificatifs de période (P580/P582), ainsi que P10286 (URL de logo non libre : notée, jamais
     téléchargée).
Le rapprochement est exact sur le domaine, mais n'est PAS une preuve d'identité : un même domaine peut être
l'URL officielle d'un groupe, d'une émission ou d'un titre disparu → contrôles en aval (report.qc).
"""
from __future__ import annotations

import json
import urllib.parse

from .http import Fetcher

ENDPOINT = "https://query.wikidata.org/sparql"
LOGO_PROPS = {"P154": "logo", "P8972": "icon"}
NONFREE_PROP = "P10286"


def site_iris(domain: str, hostnames: list[str] | None = None) -> list[str]:
    hosts = {domain, f"www.{domain}", *[h for h in (hostnames or []) if h]}
    return sorted(f"{s}://{h}{t}" for s in ("http", "https") for h in hosts for t in ("", "/"))


def host_of(url: str) -> str:
    h = (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")
    return h


def qid_of(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def commons_title(file_uri: str) -> str:
    """http://commons.wikimedia.org/wiki/Special:FilePath/Le%20Monde.svg → 'File:Le Monde.svg'."""
    name = urllib.parse.unquote(file_uri.rsplit("/", 1)[-1]).replace("_", " ")
    return f"File:{name}"


def _sparql(fetcher: Fetcher, query: str) -> list[dict]:
    r = fetcher.post_form(ENDPOINT, {"query": query, "format": "json"},
                          headers={"Accept": "application/sparql-results+json"})
    if not r.ok:
        raise RuntimeError(f"SPARQL {r.status} {r.error}")
    return json.loads(r.body)["results"]["bindings"]


def match_query(iris: list[str]) -> str:
    values = " ".join(f"<{i}>" for i in iris)
    return f"""SELECT ?item ?site (SAMPLE(?lf) AS ?labelFr) (SAMPLE(?le) AS ?labelEn)
 (GROUP_CONCAT(DISTINCT ?p31; separator="|") AS ?inst)
 (GROUP_CONCAT(DISTINCT ?p17; separator="|") AS ?ctry)
 (COUNT(DISTINCT ?allsite) AS ?nsites) WHERE {{
  VALUES ?site {{ {values} }}
  ?item wdt:P856 ?site .
  ?item wdt:P856 ?allsite .
  OPTIONAL {{ ?item wdt:P31 ?p31 }}
  OPTIONAL {{ ?item wdt:P17 ?p17 }}
  OPTIONAL {{ ?item rdfs:label ?lf FILTER(LANG(?lf)="fr") }}
  OPTIONAL {{ ?item rdfs:label ?le FILTER(LANG(?le)="en") }}
}} GROUP BY ?item ?site"""


def logos_query(qids: list[str]) -> str:
    values = " ".join(f"wd:{q}" for q in qids)
    return f"""SELECT ?item ?prop ?value ?rank ?start ?end WHERE {{
  VALUES ?item {{ {values} }}
  VALUES (?prop ?p ?ps) {{ ("P154" p:P154 ps:P154) ("P8972" p:P8972 ps:P8972) ("P10286" p:P10286 ps:P10286) }}
  ?item ?p ?st . ?st ?ps ?value ; wikibase:rank ?rank .
  FILTER(?rank != wikibase:DeprecatedRank)
  OPTIONAL {{ ?st pq:P580 ?start }}
  OPTIONAL {{ ?st pq:P582 ?end }}
}}"""


def parse_matches(rows: list[dict], host_to_domains: dict[str, set[str]]) -> list[dict]:
    out = []
    for b in rows:
        site = b["site"]["value"]
        for dom in sorted(host_to_domains.get(host_of(site), ())):
            out.append({
                "domain": dom, "qid": qid_of(b["item"]["value"]), "matched_url": site,
                "label_fr": b.get("labelFr", {}).get("value"), "label_en": b.get("labelEn", {}).get("value"),
                "instance_of": sorted({qid_of(x) for x in b.get("inst", {}).get("value", "").split("|") if x}),
                "country": sorted({qid_of(x) for x in b.get("ctry", {}).get("value", "").split("|") if x}),
                "n_official_sites": int(b.get("nsites", {}).get("value", 0) or 0),
            })
    return out


def parse_logos(rows: list[dict]) -> list[dict]:
    out = []
    for b in rows:
        rank = b["rank"]["value"].rsplit("#", 1)[-1].rsplit("/", 1)[-1].replace("Rank", "").lower()  # preferred/normal
        prop = b["prop"]["value"]
        val = b["value"]["value"]
        out.append({"qid": qid_of(b["item"]["value"]), "property": prop,
                    "commons_file": commons_title(val) if prop in LOGO_PROPS else None,
                    "value": val, "rank": rank,
                    "start_time": (b.get("start") or {}).get("value", "")[:10] or None,
                    "end_time": (b.get("end") or {}).get("value", "")[:10] or None})
    return out


def find_matches(fetcher: Fetcher, seeds: list[dict], batch_size: int = 150) -> list[dict]:
    """seeds : [{'domain', 'hostnames'}] ; renvoie les correspondances (domaine, QID)."""
    out = []
    for i in range(0, len(seeds), batch_size):
        chunk = seeds[i:i + batch_size]
        host_to_domains: dict[str, set[str]] = {}
        iris = []
        for s in chunk:
            for iri in site_iris(s["domain"], s.get("hostnames")):
                iris.append(iri)
                host_to_domains.setdefault(host_of(iri), set()).add(s["domain"])
        out.extend(parse_matches(_sparql(fetcher, match_query(sorted(set(iris)))), host_to_domains))
    return out


def fetch_logos(fetcher: Fetcher, qids: list[str], batch_size: int = 200) -> list[dict]:
    out = []
    qids = sorted(set(qids))
    for i in range(0, len(qids), batch_size):
        out.extend(parse_logos(_sparql(fetcher, logos_query(qids[i:i + batch_size]))))
    return out
