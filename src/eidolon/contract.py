"""T01 : contrat commun entre toutes les briques. Documentation : docs/data/contrat.md.

Toutes les briques échangent ces enregistrements, et seulement eux :

    Candidate  un domaine enregistrable et toutes ses observations (venues d'Afnic, de certstream…)
    Evidence   ce qu'un indice dit d'un nom d'hôte du candidat (une ligne par indice et par version)
    Alert      la synthèse pour l'analyste : score, contribution de chaque indice
    Revue      la décision de l'analyste, écrite par l'interface dans un fichier séparé (config.REVUES)

Aucun champ ne porte de verdict : ce sont des pistes pour un analyste. La vérité terrain
(RRN, CPPAP…) n'apparaît dans aucun champ qu'un indice ou le score peut lire.

Bibliothèque standard uniquement, pour que les collecteurs puissent l'importer sans dépendance.
Ce fichier ne change que par une PR relue : tout le monde en dépend.
"""
from __future__ import annotations

import gzip
import json
from dataclasses import MISSING, asdict, dataclass, field, fields
from datetime import datetime, timedelta
from enum import Enum
from functools import cache
from pathlib import Path

VERSION_CONTRAT = "contrat-0.2.0"


class _Valeurs(str, Enum):
    def __str__(self) -> str:
        return self.value


class Source(_Valeurs):
    CERTSTREAM = "certstream"
    AFNIC_QUOTIDIEN = "afnic_quotidien"
    AFNIC_MENSUEL = "afnic_mensuel"
    CRTSH = "crtsh"


class Precision(_Valeurs):
    SECONDE = "seconde"
    JOUR = "jour"


class Statut(_Valeurs):
    """État d'un indice pour un candidat. Ne jamais confondre « absent » et « non calculé »."""

    CALCULE = "calculé"          # l'indice a tourné et a trouvé quelque chose
    ABSENT = "absent"            # l'indice a tourné : rien trouvé
    NON_CALCULE = "non_calculé"  # l'indice n'a pas tourné ; la raison dit pourquoi
    ERREUR = "erreur"            # l'indice a planté : le score continue sans lui, l'interface l'affiche


class Raison(_Valeurs):
    """Pourquoi un indice est « non calculé »."""

    FILTRE = "filtré"                      # écarté par le filtre de nom, indices coûteux non lancés
    ENTREE_MANQUANTE = "entrée_manquante"  # l'entrée nécessaire manque (pas de suffixe connu, pas de page…)
    ENTREE_INVALIDE = "entrée_invalide"    # l'entrée est illisible (nom non encodable…)
    PAS_CONSTRUIT = "pas_construit"        # l'indice n'existe pas encore


class Force(_Valeurs):
    AUCUNE = "aucune"
    FAIBLE = "faible"
    MOYENNE = "moyenne"
    FORTE = "forte"


class Decision(_Valeurs):
    CONFIRME = "confirmé"
    ECARTE = "écarté"
    INDETERMINE = "indéterminé"


def _erreur_enum(nom: str, valeur, enum) -> list[str]:
    return [] if valeur in {e.value for e in enum} else [f"{nom} : valeur « {valeur} » hors de {[e.value for e in enum]}"]


def _erreur_utc(nom: str, valeur) -> list[str]:
    ok = isinstance(valeur, str) and valeur.endswith("Z") and "T" in valeur
    if ok:
        try:
            ok = datetime.fromisoformat(valeur).utcoffset() == timedelta(0)
        except ValueError:
            ok = False
    return [] if ok else [f"{nom} : « {valeur} » n'est pas une date ISO 8601 UTC (AAAA-MM-JJTHH:MM:SSZ)"]


class _Enregistrement:
    """Lecture et écriture en dictionnaire JSON, communes aux enregistrements du contrat."""

    def vers_dict(self) -> dict:
        return json.loads(json.dumps(asdict(self), default=str))

    @classmethod
    def depuis_dict(cls, donnees: dict):
        """Construit l'enregistrement ; refuse les champs inconnus ou manquants."""
        noms, requis = _schema(cls)
        inconnus, manquants = set(donnees) - noms, requis - set(donnees)
        if inconnus or manquants:
            raise ValueError(f"{cls.__name__} : champs inconnus {sorted(inconnus)}, manquants {sorted(manquants)}")
        kw = dict(donnees)
        if "provenance" in kw:
            if not isinstance(kw["provenance"], dict):
                raise ValueError(f"provenance : objet attendu, pas {kw['provenance']!r}")
            kw["provenance"] = Provenance.depuis_dict(kw["provenance"])
        if cls is Candidate:
            if not isinstance(kw["observations"], list) or not all(isinstance(o, dict) for o in kw["observations"]):
                raise ValueError("observations : liste d'objets attendue")
            kw["observations"] = [Observation.depuis_dict(o) for o in kw["observations"]]
        return cls(**kw)


@cache
def _schema(cls) -> tuple[set, set]:
    noms = {f.name for f in fields(cls)}
    return noms, {f.name for f in fields(cls) if f.default is MISSING and f.default_factory is MISSING}


@dataclass(frozen=True)
class Provenance(_Enregistrement):
    nature: str                    # « réel » : tous les champs viennent d'un enregistrement réel ; sinon « fictif »
    note: str = ""

    def erreurs(self) -> list[str]:
        errs = [] if self.nature in ("réel", "fictif") else [f"provenance.nature : « {self.nature} » (réel ou fictif)"]
        if self.nature == "fictif" and not self.note:
            errs.append("provenance.note : obligatoire pour un enregistrement fictif")
        return errs


@dataclass(frozen=True)
class Observation(_Enregistrement):
    source: str
    observe_le: str                # quand la source a rendu le domaine visible
    precision_date: str
    nom_hote: str
    ref_brute: str                 # fichier et ligne, ou identifiant de l'enregistrement brut
    certificat: dict | None = None  # emetteur, serie, valide_des : identité du certificat partagé

    def erreurs(self) -> list[str]:
        errs = _erreur_enum("source", self.source, Source) + _erreur_enum("precision_date", self.precision_date, Precision)
        errs += _erreur_utc("observe_le", self.observe_le)
        if not errs and self.precision_date == Precision.JOUR and not self.observe_le.endswith("T00:00:00Z"):
            errs.append(f"precision_date : « jour » exige minuit UTC, pas {self.observe_le}")
        if not self.nom_hote or not self.ref_brute:
            errs.append("nom_hote et ref_brute : obligatoires")
        return errs


@dataclass(frozen=True)
class Candidate(_Enregistrement):
    id_candidat: str
    domaine_enregistrable: str
    noms_hote: list[str]
    observations: list[Observation]
    provenance: Provenance
    version_contrat: str = VERSION_CONTRAT

    def erreurs(self) -> list[str]:
        errs = [] if self.id_candidat == f"cand:{self.domaine_enregistrable}" else [
            f"id_candidat : attendu « cand:{self.domaine_enregistrable} »"]
        if not self.observations:
            errs.append("observations : au moins une")
        noms = set(self.noms_hote)
        for i, o in enumerate(self.observations):
            errs += [f"observations[{i}].{e}" for e in o.erreurs()]
            if o.nom_hote not in noms:
                errs.append(f"noms_hote : il manque « {o.nom_hote} », vu dans observations[{i}]")
        return errs + self.provenance.erreurs()


_FORCES_CALCULE = {Force.FAIBLE.value, Force.MOYENNE.value, Force.FORTE.value}


@dataclass(frozen=True)
class Evidence(_Enregistrement):
    id_evidence: str               # ev:<indice>:<version>:<nom d'hôte>
    id_candidat: str
    nom_hote: str
    indice: str
    version_indice: str
    statut: str
    calcule_le: str
    provenance: Provenance
    force: str | None = None
    raison: str | None = None
    explication: str | None = None
    valeur: dict = field(default_factory=dict)              # propre à l'indice ; le score lit statut et force
    candidats_lies: list[str] = field(default_factory=list)  # faits de groupe : même certificat, rafale
    version_contrat: str = VERSION_CONTRAT

    def erreurs(self) -> list[str]:
        errs = _erreur_enum("statut", self.statut, Statut) + _erreur_utc("calcule_le", self.calcule_le)
        if self.statut == Statut.NON_CALCULE:
            errs += (["raison : obligatoire quand statut vaut non_calculé"] if self.raison is None
                     else _erreur_enum("raison", self.raison, Raison))
        elif self.raison is not None:
            errs.append("raison : réservée au statut non_calculé")
        if self.statut in (Statut.NON_CALCULE, Statut.ERREUR) and self.force is not None:
            errs.append("force : doit rester vide quand l'indice n'a rien calculé")
        if self.statut == Statut.ABSENT and self.force != Force.AUCUNE:
            errs.append(f"force : « {self.force} » incompatible avec statut « absent » (aucune)")
        if self.statut == Statut.CALCULE and self.force not in _FORCES_CALCULE:
            errs.append(f"force : « {self.force} » incompatible avec statut « calculé » (faible, moyenne, forte)")
        if self.statut in (Statut.CALCULE, Statut.ABSENT, Statut.ERREUR) and not self.explication:
            errs.append("explication : phrase obligatoire (pour une erreur : le message d'erreur)")
        return errs + self.provenance.erreurs()


@dataclass(frozen=True)
class Alert(_Enregistrement):
    id_alerte: str                 # alert:<domaine>:<version du score>
    id_candidat: str
    jour_alerte: str               # jour UTC de la première observation : voir jour_alerte()
    alerte: bool                   # le score a-t-il franchi le seuil ?
    ids_evidence: list[str]
    provenance: Provenance
    score: float | None = None     # vide tant que le score n'existe pas
    version_score: str | None = None
    contributions: dict = field(default_factory=dict)
    version_contrat: str = VERSION_CONTRAT

    def erreurs(self) -> list[str]:
        try:
            datetime.strptime(self.jour_alerte, "%Y-%m-%d")
            errs = []
        except (TypeError, ValueError):
            errs = [f"jour_alerte : « {self.jour_alerte} » (AAAA-MM-JJ)"]
        if not isinstance(self.alerte, bool):
            errs.append("alerte : booléen")
        if (self.score is None) != (self.version_score is None):
            errs.append("score et version_score : tous deux remplis ou tous deux vides")
        return errs + self.provenance.erreurs()


@dataclass(frozen=True)
class Revue(_Enregistrement):
    """Décision de l'analyste sur une alerte. Une alerte sans revue n'a pas été revue."""

    id_alerte: str
    decision: str
    auteur: str
    revu_le: str
    note: str = ""
    version_contrat: str = VERSION_CONTRAT

    def erreurs(self) -> list[str]:
        errs = _erreur_enum("decision", self.decision, Decision) + _erreur_utc("revu_le", self.revu_le)
        return errs + ([] if self.auteur else ["auteur : obligatoire"])


def jour_alerte(candidat: Candidate) -> str:
    """Jour UTC qui compte pour les alertes par jour : celui de la plus ancienne observation."""
    return min(o.observe_le for o in candidat.observations)[:10]


def _ouvrir(chemin: Path, mode: str):
    if str(chemin).endswith(".gz"):
        return gzip.open(chemin, mode + "t", encoding="utf-8")
    return open(chemin, mode, encoding="utf-8")


def lire_jsonl(chemin, cls) -> list:
    """Lit et valide un fichier JSONL (gzip si l'extension est .gz). Toutes les erreurs, avec leur ligne."""
    enregistrements, problemes = [], []
    with _ouvrir(Path(chemin), "r") as f:
        for n, ligne in enumerate(f, 1):
            if not ligne.strip():
                continue
            try:
                r = cls.depuis_dict(json.loads(ligne))
                problemes += [f"ligne {n} : {e}" for e in r.erreurs()]
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                problemes.append(f"ligne {n} : {type(e).__name__} : {e}")
                continue
            enregistrements.append(r)
    if problemes:
        raise ValueError(f"{chemin} :\n" + "\n".join(problemes))
    return enregistrements


def ecrire_jsonl(chemin, enregistrements, ajouter: bool = False) -> None:
    """Écrit des enregistrements valides ; n'écrit rien si l'un d'eux est invalide.
    `ajouter=True` complète le fichier au lieu de le remplacer (revues de l'analyste)."""
    problemes = [f"enregistrement {i} : {e}" for i, r in enumerate(enregistrements) for e in r.erreurs()]
    if problemes:
        raise ValueError("\n".join(problemes))
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with _ouvrir(chemin, "a" if ajouter else "w") as f:
        for r in enregistrements:
            f.write(json.dumps(r.vers_dict(), ensure_ascii=False) + "\n")
