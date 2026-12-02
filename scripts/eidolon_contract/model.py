"""Contrat de données de l'étage 1 : Candidate → Evidence → Alert.

Un Candidate est un domaine enregistrable et toutes ses observations. Une Evidence est le résultat
d'un indice, dans une version, sur un nom d'hôte du Candidate. Une Alert rassemble les Evidence
d'un Candidate passé par le score, avec la décision de revue de l'analyste. Aucun champ ne porte
de verdict : ce sont des pistes pour un analyste.

Bibliothèque standard uniquement, pour que les collecteurs puissent l'importer sans dépendance.
Documentation : docs/data/contrat.md.
"""
from __future__ import annotations

import gzip
import json
from dataclasses import MISSING, asdict, dataclass, field, fields
from datetime import datetime, timedelta
from enum import StrEnum
from functools import cache
from pathlib import Path

CONTRACT_VERSION = "contract-0.1.0"


class Source(StrEnum):
    CERTSTREAM = "certstream"
    AFNIC_DAILY = "afnic_daily"
    AFNIC_MONTHLY = "afnic_monthly"
    CRTSH = "crtsh"


class Precision(StrEnum):
    SECOND = "second"
    DAY = "day"


class Status(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    NOT_COMPUTED = "not_computed"


class Reason(StrEnum):
    FILTERED_OUT = "filtered_out"        # écarté par le filtre de nom, indices coûteux non lancés
    MISSING_INPUT = "missing_input"      # l'entrée nécessaire manque (pas d'heure, pas de page…)
    ERROR = "error"
    NOT_IMPLEMENTED = "not_implemented"


class Strength(StrEnum):
    NONE = "none"
    WEAK = "weak"
    MEDIUM = "medium"
    STRONG = "strong"


class Decision(StrEnum):
    UNREVIEWED = "unreviewed"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    UNDETERMINED = "undetermined"


def _enum_error(name: str, value, enum) -> list[str]:
    return [] if value in set(enum) else [f"{name} : valeur « {value} » hors de {[e.value for e in enum]}"]


def _utc_error(name: str, value) -> list[str]:
    """ISO 8601 en UTC, suffixe Z obligatoire (« 2026-12-02T09:19:32Z »)."""
    ok = isinstance(value, str) and value.endswith("Z") and "T" in value
    if ok:
        try:
            ok = datetime.fromisoformat(value).utcoffset() == timedelta(0)
        except ValueError:
            ok = False
    return [] if ok else [f"{name} : « {value} » n'est pas une date ISO 8601 UTC (AAAA-MM-JJTHH:MM:SSZ)"]


class _Record:
    """Lecture et écriture en dictionnaire JSON, communes aux enregistrements du contrat."""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict):
        """Construit l'enregistrement ; refuse les champs inconnus ou manquants."""
        names, required = _schema(cls)
        unknown, missing = set(data) - names, required - set(data)
        if unknown or missing:
            raise ValueError(f"{cls.__name__} : champs inconnus {sorted(unknown)}, manquants {sorted(missing)}")
        kw = dict(data)
        for k, sub in (("provenance", Provenance), ("review", Review)):
            if k in kw:
                if not isinstance(kw[k], dict):
                    raise ValueError(f"{k} : objet attendu, pas {kw[k]!r}")
                kw[k] = sub.from_dict(kw[k])
        if cls is Candidate:
            if not isinstance(kw["observations"], list) or not all(isinstance(o, dict) for o in kw["observations"]):
                raise ValueError("observations : liste d'objets attendue")
            kw["observations"] = [Observation.from_dict(o) for o in kw["observations"]]
        return cls(**kw)


@cache
def _schema(cls) -> tuple[set, set]:
    names = {f.name for f in fields(cls)}
    return names, {f.name for f in fields(cls) if f.default is MISSING and f.default_factory is MISSING}


@dataclass(frozen=True)
class Provenance(_Record):
    kind: str                      # « real » : tous les champs viennent d'un enregistrement réel ; sinon « synthetic »
    note: str = ""

    def errors(self) -> list[str]:
        errs = [] if self.kind in ("real", "synthetic") else [f"provenance.kind : « {self.kind} » (real ou synthetic)"]
        if self.kind == "synthetic" and not self.note:
            errs.append("provenance.note : obligatoire pour un enregistrement fictif")
        return errs


@dataclass(frozen=True)
class Observation(_Record):
    source: str
    observed_at: str               # quand la source a rendu le domaine visible
    date_precision: str
    hostname: str
    raw_ref: str                   # fichier et ligne, ou identifiant de l'enregistrement brut
    cert: dict | None = None       # issuer, serial, not_before : identité du certificat partagé

    def errors(self) -> list[str]:
        errs = _enum_error("source", self.source, Source) + _enum_error("date_precision", self.date_precision, Precision)
        errs += _utc_error("observed_at", self.observed_at)
        if not errs and self.date_precision == Precision.DAY and not self.observed_at.endswith("T00:00:00Z"):
            errs.append(f"date_precision : « day » exige minuit UTC, pas {self.observed_at}")
        if not self.hostname or not self.raw_ref:
            errs.append("hostname et raw_ref : obligatoires")
        return errs


@dataclass(frozen=True)
class Candidate(_Record):
    candidate_id: str
    registrable_domain: str
    hostnames: list[str]
    observations: list[Observation]
    provenance: Provenance
    contract_version: str = CONTRACT_VERSION

    def errors(self) -> list[str]:
        errs = [] if self.candidate_id == f"cand:{self.registrable_domain}" else [
            f"candidate_id : attendu « cand:{self.registrable_domain} »"]
        if not self.observations:
            errs.append("observations : au moins une")
        hosts = set(self.hostnames)
        for i, o in enumerate(self.observations):
            errs += [f"observations[{i}].{e}" for e in o.errors()]
            if o.hostname not in hosts:
                errs.append(f"hostnames : il manque « {o.hostname} », vu dans observations[{i}]")
        return errs + self.provenance.errors()


@dataclass(frozen=True)
class Evidence(_Record):
    evidence_id: str               # une par Candidate, nom d'hôte, indice et version
    candidate_id: str
    hostname: str
    indicator: str
    indicator_version: str
    status: str
    computed_at: str
    provenance: Provenance
    strength: str | None = None
    reason: str | None = None
    explanation: str | None = None
    value: dict = field(default_factory=dict)              # propre à l'indice ; le score lit status et strength
    related_candidates: list[str] = field(default_factory=list)  # faits de groupe : même certificat, rafale
    contract_version: str = CONTRACT_VERSION

    def errors(self) -> list[str]:
        errs = _enum_error("status", self.status, Status) + _utc_error("computed_at", self.computed_at)
        if self.status == Status.NOT_COMPUTED:
            errs += (["reason : obligatoire quand status vaut not_computed"] if self.reason is None
                     else _enum_error("reason", self.reason, Reason))
            if self.strength is not None:
                errs.append("strength : doit rester vide quand l'indice n'a pas été calculé")
        elif self.status in set(Status):
            if self.reason is not None:
                errs.append("reason : réservé au statut not_computed")
            expected = {Strength.NONE} if self.status == Status.ABSENT else {Strength.WEAK, Strength.MEDIUM, Strength.STRONG}
            if self.strength not in expected:
                errs.append(f"strength : « {self.strength} » incompatible avec status « {self.status} »")
            if not self.explanation:
                errs.append("explanation : phrase obligatoire pour un indice calculé")
        return errs + self.provenance.errors()


@dataclass(frozen=True)
class Review(_Record):
    decision: str = Decision.UNREVIEWED.value
    reviewer: str | None = None
    reviewed_at: str | None = None
    note: str = ""

    def errors(self) -> list[str]:
        errs = _enum_error("review.decision", self.decision, Decision)
        if self.decision != Decision.UNREVIEWED:
            if not self.reviewer:
                errs.append("review.reviewer : obligatoire une fois la revue faite")
            errs += _utc_error("review.reviewed_at", self.reviewed_at)
        return errs


@dataclass(frozen=True)
class Alert(_Record):
    alert_id: str                  # une par Candidate et version du score
    candidate_id: str
    alert_day: str                 # jour UTC de la première observation : voir alert_day()
    alerted: bool
    evidence_ids: list[str]
    provenance: Provenance
    score: float | None = None     # vide tant que le score n'existe pas
    score_version: str | None = None
    contributions: dict = field(default_factory=dict)
    review: Review = field(default_factory=Review)
    contract_version: str = CONTRACT_VERSION

    def errors(self) -> list[str]:
        try:
            datetime.strptime(self.alert_day, "%Y-%m-%d")
            errs = []
        except (TypeError, ValueError):
            errs = [f"alert_day : « {self.alert_day} » (AAAA-MM-JJ)"]
        if not isinstance(self.alerted, bool):
            errs.append("alerted : booléen")
        if (self.score is None) != (self.score_version is None):
            errs.append("score et score_version : tous deux remplis ou tous deux vides")
        return errs + self.review.errors() + self.provenance.errors()


def alert_day(candidate: Candidate) -> str:
    """Jour UTC qui compte pour les alertes par jour : celui de la plus ancienne observation."""
    return min(o.observed_at for o in candidate.observations)[:10]


def _open(path: Path, mode: str):
    return gzip.open(path, mode + "t", encoding="utf-8") if str(path).endswith(".gz") else open(path, mode, encoding="utf-8")


def read_jsonl(path, cls) -> list:
    """Lit et valide un fichier JSONL (gzip si l'extension est .gz). Toutes les erreurs, avec leur ligne."""
    records, problems = [], []
    with _open(Path(path), "r") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                r = cls.from_dict(json.loads(line))
                problems += [f"ligne {n} : {e}" for e in r.errors()]
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                problems.append(f"ligne {n} : {type(e).__name__} : {e}")
                continue
            records.append(r)
    if problems:
        raise ValueError(f"{path} :\n" + "\n".join(problems))
    return records


def write_jsonl(path, records) -> None:
    """Écrit des enregistrements valides ; n'écrit rien si l'un d'eux est invalide."""
    problems = [f"enregistrement {i} : {e}" for i, r in enumerate(records) for e in r.errors()]
    if problems:
        raise ValueError("\n".join(problems))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _open(path, "w") as f:
        for r in records:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
