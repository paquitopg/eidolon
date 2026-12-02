"""A07 : normalisation commune des entrées et regroupement en Candidate (contrat T01).

Périmètre : MVP (P0).

    vues brutes (afnic.py, certstream.py)  →  normaliser_nom  →  regrouper  →  list[Candidate]

- Le nettoyage d'un nom d'hôte (majuscules, point final, IP, accents → punycode, étiquettes invalides,
  suffixe public inconnu) est celui de `cppap_lib.urls.parse_url` : on l'appelle, on ne le réécrit pas.
- Le joker `*.` est conservé tel qu'observé dans `noms_hote` (contrat) ; le domaine enregistrable se
  calcule sans lui.
- Un domaine vu par plusieurs sources donne un seul Candidate (contrat, section 3).
- Les domaines officiels (médias de référence, institutions) sont écartés ici, avant tout indice :
  ils n'apparaissent dans aucun champ. Seul le bilan les compte.
- Fonction pure : mêmes vues en entrée, mêmes Candidate en sortie, quel que soit leur ordre.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import idna
from cppap_lib.psl import PublicSuffixList
from cppap_lib.urls import _LABEL, parse_url

from eidolon.contract import Candidate, Observation, Provenance

JOKER = "*."


@dataclass(frozen=True)
class Vue:
    """Un nom d'hôte tel qu'une source l'a montré, avant normalisation."""

    nom_brut: str
    source: str            # valeur de contract.Source
    observe_le: str        # ISO 8601 UTC
    precision_date: str    # valeur de contract.Precision
    ref_brute: str         # fichier relatif à data/ et numéro de ligne
    certificat: dict | None = None


def _rapide(hote: str, psl: PublicSuffixList) -> tuple[str, str] | None:
    """Raccourci pour les noms ASCII ordinaires, l'immense majorité du flux certstream.

    Donne exactement le résultat de `parse_url` (vérifié par tests/test_sources.py sur de vrais noms),
    sans la conversion IDNA qui coûte ~60 µs par nom. Tout cas inhabituel (accents, punycode, IP, « _ »,
    « -- » en 3e position, étiquette invalide, suffixe inconnu) renvoie None et passe par `parse_url`.
    """
    h = hote.lower()
    if h.endswith("."):
        h = h[:-1]
    if not h.isascii() or "xn--" in h or "_" in h or len(h) > 253:
        return None
    etiquettes = h.split(".")
    if len(etiquettes) < 2 or any(e.isdigit() or e[2:4] == "--" or not _LABEL.match(e) for e in etiquettes):
        return None
    _, section = psl.public_suffix(h)
    rd = psl.registrable_domain(h)
    return (h, rd) if section is not None and rd is not None else None


def normaliser_nom(brut: str, psl: PublicSuffixList) -> tuple[str, str] | str:
    """(nom d'hôte normalisé, domaine enregistrable), ou la raison du rejet (str).

    Le nom d'hôte garde son joker éventuel : « *.Exemple.FR. » donne (« *.exemple.fr », « exemple.fr »).
    """
    nom = brut.strip()
    joker = nom.startswith(JOKER)
    nom = nom[len(JOKER):] if joker else nom
    rapide = _rapide(nom, psl)
    if rapide:
        return (JOKER + rapide[0] if joker else rapide[0]), rapide[1]
    r = parse_url(nom, psl)
    if r["url_parse_status"] not in ("ok", "ok_with_fixes"):
        # la dernière anomalie est la cause du rejet (ip_host, idn_error, unknown_suffix…)
        return r["url_issues"][-1] if r["url_issues"] else "invalide"
    hote = r["hostname"]
    return (JOKER + hote if joker else hote), r["registrable_domain"]


def _unicode(domaine: str) -> str | None:
    if "xn--" not in domaine:
        return None
    try:
        return idna.decode(domaine)
    except (idna.IDNAError, UnicodeError):
        return None


def _cle_observation(o: Observation) -> tuple:
    c = o.certificat or {}
    return (o.observe_le, o.source, o.nom_hote, o.ref_brute, c.get("serie", ""))


def regrouper(vues, psl: PublicSuffixList, officiels: frozenset[str] = frozenset()) -> tuple[list[Candidate], Counter]:
    """Normalise les vues et les regroupe par domaine enregistrable.

    Renvoie les Candidate (triés par domaine) et un bilan : vues lues, rejetées par raison,
    écartées car officielles, doublons, candidats produits.
    """
    bilan: Counter = Counter()
    par_domaine: dict[str, dict[tuple, Observation]] = {}
    for v in vues:
        bilan["vues"] += 1
        res = normaliser_nom(v.nom_brut, psl)
        if isinstance(res, str):
            bilan[f"rejet : {res}"] += 1
            continue
        hote, domaine = res
        if domaine in officiels:
            bilan["écarté : domaine officiel"] += 1
            continue
        o = Observation(source=str(v.source), observe_le=v.observe_le, precision_date=str(v.precision_date),
                        nom_hote=hote, ref_brute=v.ref_brute, certificat=v.certificat)
        obs = par_domaine.setdefault(domaine, {})
        cle = _cle_observation(o)
        if cle in obs:
            bilan["doublon"] += 1
        obs[cle] = o

    candidats = []
    for domaine in sorted(par_domaine):
        observations = [par_domaine[domaine][k] for k in sorted(par_domaine[domaine])]
        noms = list(dict.fromkeys(o.nom_hote for o in observations))  # ordre de première observation
        sources = sorted({o.source for o in observations})
        candidats.append(Candidate(
            id_candidat=f"cand:{domaine}", domaine_enregistrable=domaine, noms_hote=noms,
            observations=observations, domaine_unicode=_unicode(domaine),
            provenance=Provenance(nature="réel", note=f"Observations réelles : {', '.join(sources)}."),
        ))
    bilan["candidats"] = len(candidats)
    return candidats, bilan
