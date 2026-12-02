"""Indice « commune + vocabulaire de presse » — interface et implémentation de référence v0.

STATUT : piste de détection pour orienter un analyste. Ce n'est JAMAIS une preuve de malveillance :
un vrai journal local porte, par construction, ce type de nom (ex. lejournaldemontreuil.fr).

Contrat d'interface
-------------------
    resources = load_resources(lexicon="seed" | "<chemin press_lexicon_v1.csv>")
    result    = assess_domain("exemple-journal.fr", resources)  -> dict (voir RESULT_FIELDS)

Entrée : un nom de domaine ou un hostname (ASCII/punycode ou Unicode).
Sortie : dict plat, sérialisable, sans effet de bord ni accès réseau.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import idna

from .geo import compact
from .normalize import folded_title
from .psl import PublicSuffixList

INDEX_VERSION = "local-press-index-0.1.0"
DISCLAIMER = "Piste de détection, pas une preuve : de vrais médias locaux ont ce type de nom."
MIN_PLACE_LEN = 4   # variantes de lieux plus courtes ignorées (gap, pin, son…)
MIN_PRESS_LEN = 3   # mag, actu…
RESULT_FIELDS = [
    "input", "registrable_domain", "label", "label_compact", "parse_ok",
    "signal", "signal_strength", "pattern",
    "place_match", "place_geo_ids", "place_geo_types", "place_n_entities", "place_is_current",
    "press_match", "coverage", "flags", "known_media_domain", "evidence",
    "index_version", "lexicon_version", "geo_version", "disclaimer",
]
LAB = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Resources:
    press_terms: frozenset
    lexicon_version: str
    geo: dict                      # variante compacte → (geo_ids, geo_types, n_entities, any_current)
    geo_version: str
    psl: PublicSuffixList
    geo_stoplist: frozenset = frozenset()
    known_media_domains: frozenset = frozenset()
    max_place_len: int = 60
    extra: dict = field(default_factory=dict)


def load_resources(lexicon: str = "seed", geo_stoplist: str | None = None, lab: Path = LAB) -> Resources:
    import pandas as pd
    from .lexicon import load_lexicon
    terms, lex_v = load_lexicon(lexicon)
    gv = pd.read_parquet(lab / "data" / "processed" / "cog" / "2026" / "geo_variants.parquet")
    gv = gv[~gv["hyphenated"] & (gv["variant_len"] >= MIN_PLACE_LEN)]
    geo = {r.variant: (tuple(r.geo_ids), tuple(r.geo_types), int(r.n_entities), bool(r.any_current))
           for r in gv.itertuples()}
    stop = frozenset()
    if geo_stoplist:
        stop = frozenset(compact(t) for t in pd.read_csv(geo_stoplist, dtype=str)["item"])
    psl_dir = sorted((lab / "data" / "reference" / "psl").iterdir())[-1]
    md_dir = sorted((lab / "data" / "processed" / "cppap").iterdir())[-1]
    known = frozenset(pd.read_parquet(md_dir / "media_domains.parquet", columns=["registrable_domain"])["registrable_domain"])
    return Resources(press_terms=terms, lexicon_version=lex_v, geo=geo, geo_version=str(gv["geo_version"].iloc[0]),
                     psl=PublicSuffixList(psl_dir / "public_suffix_list.dat"), geo_stoplist=stop,
                     known_media_domains=known, max_place_len=int(gv["variant_len"].max()))


FUNCTION_WORDS = frozenset("le la les l de du des d et en au aux the of sur".split())
MIN_ORPHAN = 5  # fragment inconnu < 5 lettres accolé à un lieu = coupure suspecte (« ison », « assu »)


def _occurrences(s: str, words) -> list[tuple[int, int]]:
    occ = []
    for w in words:
        start = s.find(w)
        while start != -1:
            occ.append((start, start + len(w)))
            start = s.find(w, start + 1)
    return occ


def _anchors(s: str, bounds: frozenset, press_terms: frozenset) -> tuple[frozenset, frozenset]:
    """Points de coupure. Retourne (A, B) :
    - B (bloquants) : bords, tirets, bords des mots de presse qui touchent un point de coupure
      (propagation dans les deux sens). Une correspondance de lieu ne peut pas traverser B.
    - A (tous) : B + fins des mots-outils commençant sur un point de coupure (l', d', de, la…,
      vers l'avant seulement). Ils délimitent un lieu mais ne le bloquent pas de l'intérieur
      (sinon « et » couperait « etienne », « l » couperait « loire »).
    Objectif : rejeter « arles » dans « revuecharles », « lama » dans « delamaison »."""
    B = set(bounds) | {0, len(s)}
    A = set(B)
    press_occ = _occurrences(s, press_terms)
    fw_occ = _occurrences(s, FUNCTION_WORDS)
    changed = True
    while changed:  # point fixe commun : « le » ancre « journal », qui ancre « de », qui ancre le lieu
        changed = False
        for i, j in press_occ:
            touches_anchor = i in A or j in A
            if touches_anchor and not {i, j} <= B and not any(i < b < j for b in bounds):
                A.update((i, j))
                B.update((i, j))
                changed = True
        for i, j in fw_occ:
            if i in A and j not in A and not any(i < b < j for b in B):
                A.add(j)
                changed = True
    return frozenset(A), frozenset(B)


def _place_anchor_status(i: int, j: int, anchors: tuple[frozenset, frozenset],
                         bounds: frozenset = frozenset()) -> str | None:
    """'both' si les deux bords sont ancrés ; 'half' si un seul l'est et que l'autre côté laisse un
    fragment d'au moins MIN_ORPHAN lettres ; None sinon (correspondance rejetée).
    Un tiret interne est permis si la correspondance couvre des segments entiers (saint-etienne)."""
    A, B = anchors
    whole_segments = i in bounds and j in bounds
    if any(i < b < j and not (whole_segments and b in bounds) for b in B):
        return None
    li, lj = i in A, j in A
    if li and lj:
        return "both"
    if li:
        nxt = min(a for a in A if a > j)
        return "half" if nxt - j >= MIN_ORPHAN else None
    if lj:
        prv = max(a for a in A if a < i)
        return "half" if i - prv >= MIN_ORPHAN else None
    return None


def _span_ok(i: int, j: int, bounds: frozenset) -> bool:
    """Une correspondance reste dans un segment (entre tirets) ou couvre des segments entiers."""
    if not any(i < b < j for b in bounds):
        return True
    return i in bounds and j in bounds


def _longest(s: str, vocab, min_len: int, max_len: int, banned: frozenset = frozenset(),
             forbid: tuple[int, int] | None = None, bounds: frozenset = frozenset(),
             accept=None) -> tuple[str, int, int] | None:
    best = None
    n = len(s)
    for i in range(n):
        for j in range(min(n, i + max_len), i + min_len - 1, -1):
            if best and (j - i) <= (best[2] - best[1]):
                break
            if forbid and not (j <= forbid[0] or i >= forbid[1]):
                continue
            if bounds and not _span_ok(i, j, bounds):
                continue
            sub = s[i:j]
            if sub in vocab and sub not in banned and (accept is None or accept(i, j)):
                best = (sub, i, j)
                break
    return best


def assess_domain(domain: str, res: Resources) -> dict:
    out = dict.fromkeys(RESULT_FIELDS)
    out.update(input=domain, index_version=INDEX_VERSION, lexicon_version=res.lexicon_version,
               geo_version=res.geo_version, disclaimer=DISCLAIMER, signal=False, signal_strength="none",
               pattern="none", flags=[], parse_ok=False, known_media_domain=False)
    host = (domain or "").strip().lower().rstrip(".")
    if "://" in host:
        host = host.split("://", 1)[1]
    host = host.split("/", 1)[0].split(":", 1)[0]
    try:
        ascii_host = idna.encode(host, uts46=True).decode("ascii")
    except (idna.IDNAError, UnicodeError):
        out["flags"] = ["unparseable"]
        return out
    rd = res.psl.registrable_domain(ascii_host)
    suffix, section = res.psl.public_suffix(ascii_host)
    if not rd or section is None:
        out["flags"] = ["no_registrable_domain"]
        return out
    label = rd[: -(len(suffix) + 1)]
    label_u = idna.decode(label) if label.startswith("xn--") or ".xn--" in label else label
    segs = [compact(folded_title(x)) for x in label_u.split("-")]
    segs = [x for x in segs if x]
    s = "".join(segs)
    pos, cuts = 0, {0}
    for x in segs:
        pos += len(x)
        cuts.add(pos)
    bounds = frozenset(cuts)
    out.update(registrable_domain=rd, label=label, label_compact=s, parse_ok=True,
               known_media_domain=rd in res.known_media_domains)

    A = _anchors(s, bounds, res.press_terms)
    place = _longest(s, res.geo, MIN_PLACE_LEN, res.max_place_len, banned=res.geo_stoplist, bounds=bounds,
                     accept=lambda i, j: _place_anchor_status(i, j, A, bounds) is not None)
    press = _longest(s, res.press_terms, MIN_PRESS_LEN, 30, forbid=(place[1], place[2]) if place else None,
                     bounds=bounds)
    flags = []
    anchor = _place_anchor_status(place[1], place[2], A, bounds) if place else None
    if anchor == "half":
        flags.append("place_half_anchored")
    if place:
        ids, types, n_ent, current = res.geo[place[0]]
        out.update(place_match=place[0], place_geo_ids=list(ids), place_geo_types=list(types),
                   place_n_entities=n_ent, place_is_current=current)
        if len(place[0]) <= MIN_PLACE_LEN:
            flags.append("short_place")
        if n_ent > 1:
            flags.append("homonym_place")
        if not current:
            flags.append("historic_place_only")
        if set(types) <= {"departement", "region"}:
            flags.append("place_is_department_or_region")
    if press:
        out["press_match"] = press[0]
    covered = (place[2] - place[1] if place else 0) + (press[2] - press[1] if press else 0)
    out["coverage"] = round(covered / len(s), 3) if s else 0.0
    if out["known_media_domain"]:
        flags.append("known_media_domain")
    if place and press:
        out["pattern"] = "press+place" if press[1] < place[1] else "place+press"
        out["signal"] = True
        strong = (len(place[0]) >= 6 and out["coverage"] >= 0.6 and anchor == "both"
                  and "short_place" not in flags)
        out["signal_strength"] = "medium" if strong else "weak"
        out["evidence"] = (f"« {place[0]} » ({', '.join(ids[:3])}{'…' if len(ids) > 3 else ''}) + « {press[0]} »"
                           f", couverture {out['coverage']:.0%}")
    elif place:
        out["pattern"] = "place_only"
    elif press:
        out["pattern"] = "press_only"
    out["flags"] = flags
    return out


def to_json_row(r: dict) -> dict:
    """Sérialisation plate (listes jointes par |) pour CSV."""
    return {k: ("|".join(v) if isinstance(v, list) else v) for k, v in r.items()}


if __name__ == "__main__":
    import sys
    res = load_resources()
    for d in sys.argv[1:]:
        print(json.dumps(assess_domain(d, res), ensure_ascii=False))
