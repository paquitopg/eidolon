"""Score V0 de la sentinelle : somme pondérée, seuil et poids dans score_v0.toml.

STATUT : indice pour prioriser l'examen d'un analyste. Ce n'est JAMAIS une preuve,
et aucune action n'est déclenchée automatiquement.

Les sous-scores sont calculés ailleurs ; `None` ou absent = non calculé. Ce module ne fait que décider.
- `name`    : ressemblance du nom, note de 1 à 3 ;
- `visual`  : ressemblance visuelle, dans [0, 1] ;
- `content` : contenu reformulé, dans [0, 1].

Décision
--------
- Domaine de la liste de référence (vrai média, institution)            → « référence ».
- score = w_nom · (note - 1) / (3 - 1) + w_visuel · visuel + w_contenu · contenu
  score ≥ suspect_at_or_above (0,90)                                    → « suspect », sinon « non suspect ».
- Un indice de poids > 0 non fourni                                     → « incomplet » (à compléter).

Contrat d'interface
-------------------
    cfg = load_config()                       # ou load_config("autre.toml")
    r = decide("exemple.info", {"name": 2, "visual": 0.95, "content": 0.67},
               evidence={"name": "proche de exemple.fr"}, cfg=cfg)
    r["decision"], r["score"], r["contributions"], explain(r)
"""
from __future__ import annotations

import tomllib
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).with_name("score_v0.toml")
DISCLAIMER = "Indice pour prioriser l'examen, pas une preuve : la décision revient à l'analyste."

INDICES = ("name", "visual", "content")
LABELS = {
    "name": "Ressemblance du nom",
    "visual": "Ressemblance visuelle",
    "content": "Contenu reformulé",
}


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict:
    """Lit et vérifie la configuration. Erreur explicite si elle est incohérente."""
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    if not cfg["name_min"] < cfg["name_max"]:
        raise ValueError("il faut name_min < name_max")
    if not 0 <= cfg["suspect_at_or_above"] <= 1:
        raise ValueError("suspect_at_or_above doit être dans [0, 1]")
    w = cfg["weights"]
    if set(w) - set(INDICES):
        raise ValueError(f"weights : indices inconnus {sorted(set(w) - set(INDICES))}")
    if any(v < 0 for v in w.values()) or abs(sum(w.values()) - 1) > 1e-9:
        raise ValueError(f"weights doivent être ≥ 0 et sommer à 1 (somme = {sum(w.values())})")
    return cfg


_DEFAULT: dict | None = None


def _cfg(cfg: dict | None) -> dict:
    global _DEFAULT
    if cfg is not None:
        return cfg
    if _DEFAULT is None:
        _DEFAULT = load_config()
    return _DEFAULT


def _check_scores(scores: dict, cfg: dict) -> dict[str, float | None]:
    unknown = set(scores) - set(INDICES)
    if unknown:
        raise ValueError(f"indices inconnus : {sorted(unknown)}")
    bounds = {"name": (cfg["name_min"], cfg["name_max"]), "visual": (0.0, 1.0), "content": (0.0, 1.0)}
    out = {}
    for k in INDICES:
        v = scores.get(k)
        lo, hi = bounds[k]
        if v is not None and not lo <= v <= hi:
            raise ValueError(f"sous-score {k} hors de [{lo}, {hi}] : {v}")
        out[k] = None if v is None else float(v)
    return out


def decide(domain: str, scores: dict[str, float | None], evidence: dict[str, str] | None = None,
           is_reference_domain: bool = False, cfg: dict | None = None) -> dict:
    """Calcule le score combiné et la décision.

    - `scores` : `name` (1 à 3), `visual` et `content` (dans [0, 1]).
    - `evidence` : facultatif, une phrase par indice, reprise telle quelle pour l'analyste.
    - `is_reference_domain` : le domaine EST un média ou une institution de la liste de référence.
    """
    cfg = _cfg(cfg)
    raw = _check_scores(scores, cfg)
    evidence = evidence or {}
    out = {"domain": domain, "decision": None, "reason": "", "score": None, "threshold": cfg["suspect_at_or_above"],
           "raw_scores": raw, "contributions": [], "missing": [],
           "config_version": cfg.get("version"), "disclaimer": DISCLAIMER}

    def done(decision, reason):
        out.update(decision=decision, reason=reason)
        return out

    if is_reference_domain:
        return done("référence", "le domaine figure dans la liste de référence (média ou institution)")

    subs = dict(raw)
    if raw["name"] is not None:
        subs["name"] = round((raw["name"] - cfg["name_min"]) / (cfg["name_max"] - cfg["name_min"]), 3)
    contributions = [{"indice": k, "label": LABELS[k], "weight": w, "raw": raw[k], "sub_score": subs[k],
                      "contribution": round(w * subs[k], 3) if subs[k] is not None else None,
                      "evidence": evidence.get(k, "")}
                     for k in INDICES if (w := cfg["weights"].get(k, 0.0)) > 0]
    missing = [c["label"] for c in contributions if c["sub_score"] is None]
    score = round(sum(c["contribution"] or 0 for c in contributions), 3)
    out.update(score=score, contributions=contributions, missing=missing)
    t = cfg["suspect_at_or_above"]
    if missing:
        return done("incomplet", f"à fournir : {', '.join(missing)}")
    if score >= t:
        return done("suspect", f"score combiné {score:.0%} ≥ {t:.0%}")
    return done("non suspect", f"score combiné {score:.0%} < {t:.0%}")


def explain(r: dict) -> str:
    """Rendu texte pour la fiche domaine et le terminal."""
    lines = [f"{r['domain']} : {r['decision'].upper()} — {r['reason']}"]
    for c in r["contributions"]:
        sub = "  —  " if c["sub_score"] is None else f"{c['sub_score']:.2f}"
        pts = "   —  " if c["contribution"] is None else f"{c['contribution']:.3f}"
        note = f" (note {c['raw']:g})" if c["indice"] == "name" and c["raw"] is not None else ""
        lines.append(f"  {c['label'] + note:<31} {sub:>5} × {c['weight']:.2f} = {pts}   {c['evidence']}".rstrip())
    if r["contributions"]:
        lines.append(f"  score combiné {r['score']:.3f} / seuil {r['threshold']:.2f}")
    lines.append(f"  ({r['disclaimer']})")
    return "\n".join(lines)


if __name__ == "__main__":
    # Démonstration sur des cas fictifs.
    cases = [
        ("journalexemple.ltd", {"name": 3, "visual": 0.95, "content": 1.0},
         {"name": "changement d'extension de journalexemple.fr", "visual": "logo imité",
          "content": "4 articles reformulés depuis Journal Exemple"}),
        ("jour-nal-exemple.info", {"name": 2, "visual": 0.95, "content": 0.67},
         {"name": "proche de journalexemple.fr", "visual": "logo imité"}),
        ("jour-nal-exemple.net", {"name": 3, "visual": 0.9}, {}),
        ("exemple-voyages.com", {"name": 1, "visual": 0.1, "content": 0.0}, {}),
    ]
    for d, sc, ev in cases:
        print(explain(decide(d, sc, ev)), end="\n\n")
