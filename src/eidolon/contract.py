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

VERSION_CONTRAT = "contrat-0.5.0"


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
    """Qualification proposée par l'analyste, jamais un verdict sur la véracité ni une attribution.
    Un candidat sans revue est « à examiner » (maquette E01) : ce n'est pas une valeur, c'est l'absence de Revue."""

    CONFIRME = "confirmé"
    A_APPROFONDIR = "à approfondir"  # 0.5 : piste à creuser, il manque des éléments (voir elements_manquants)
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
    domaine_unicode: str | None = None  # forme lisible quand le domaine a des accents (xn--…)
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
    force: str | None = None       # catégorie lisible par l'analyste
    valeur: float | None = None    # de 0 à 1, lue par le score
    cible: str | None = None       # la référence imitée, avec son identifiant du référentiel (dom:lemonde.fr)
    raison: str | None = None
    explication: str | None = None
    details: dict = field(default_factory=dict)              # libre, propre à l'indice ; le score ne le lit pas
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
        if self.statut == Statut.CALCULE and not (isinstance(self.valeur, (int, float)) and 0 <= self.valeur <= 1):
            errs.append(f"valeur : « {self.valeur} », nombre de 0 à 1 obligatoire quand statut vaut calculé")
        if self.statut == Statut.ABSENT and self.valeur not in (None, 0):
            errs.append(f"valeur : « {self.valeur} » incompatible avec statut « absent » (vide ou 0)")
        if self.statut in (Statut.NON_CALCULE, Statut.ERREUR) and self.valeur is not None:
            errs.append("valeur : doit rester vide quand l'indice n'a rien calculé")
        if self.statut in (Statut.CALCULE, Statut.ABSENT, Statut.ERREUR) and not self.explication:
            errs.append("explication : phrase obligatoire (pour une erreur : le message d'erreur)")
        return errs + self.provenance.erreurs()


@dataclass(frozen=True)
class Alert(_Enregistrement):
    id_alerte: str                 # alert:<domaine>:<versions["score"]>, ou :none avant le score
    id_candidat: str
    jour_alerte: str               # jour UTC de la première observation : voir jour_alerte()
    alerte: bool                   # le score a-t-il franchi le seuil ?
    ids_evidence: list[str]
    provenance: Provenance
    indice_usurpation: float | None = None  # de 0 à 100 ; « indice », pour ne pas confondre avec Vigiscore
    contributions: dict = field(default_factory=dict)  # part de chaque indice dans le total
    explication: str | None = None  # résumé lisible, jamais « faux média »
    versions: dict = field(default_factory=dict)       # score, indices, référentiels : pour reproduire
    version_contrat: str = VERSION_CONTRAT

    def erreurs(self) -> list[str]:
        try:
            datetime.strptime(self.jour_alerte, "%Y-%m-%d")
            errs = []
        except (TypeError, ValueError):
            errs = [f"jour_alerte : « {self.jour_alerte} » (AAAA-MM-JJ)"]
        if not isinstance(self.alerte, bool):
            errs.append("alerte : booléen")
        if self.indice_usurpation is not None:
            if not (isinstance(self.indice_usurpation, (int, float)) and 0 <= self.indice_usurpation <= 100):
                errs.append(f"indice_usurpation : « {self.indice_usurpation} », nombre de 0 à 100")
            if "score" not in self.versions:
                errs.append("versions : « score » obligatoire dès qu'il y a un indice_usurpation")
            if not self.explication:
                errs.append("explication : obligatoire dès qu'il y a un indice_usurpation")
        return errs + self.provenance.erreurs()


@dataclass(frozen=True)
class Revue(_Enregistrement):
    """Décision de l'analyste sur un domaine. Un candidat sans revue n'a pas été revu.

    L'analyste juge un domaine, pas une version du score : la revue se rattache au candidat
    (id_candidat) et garde l'alerte qu'il avait sous les yeux (id_alerte)."""

    id_alerte: str
    id_candidat: str
    decision: str
    auteur: str
    revu_le: str
    note: str = ""                 # justification courte
    elements_manquants: str = ""   # 0.5 : ce qu'il faudrait pour trancher (maquette E01)
    version_contrat: str = VERSION_CONTRAT

    def erreurs(self) -> list[str]:
        errs = _erreur_enum("decision", self.decision, Decision) + _erreur_utc("revu_le", self.revu_le)
        domaine = self.id_alerte.split(":")[1] if self.id_alerte.count(":") >= 2 else None
        if self.id_candidat != f"cand:{domaine}":
            errs.append(f"id_candidat : « {self.id_candidat} » ne correspond pas à l'alerte « {self.id_alerte} »")
        return errs + ([] if self.auteur else ["auteur : obligatoire"])


def revues_courantes(revues) -> dict[str, Revue]:
    """La décision qui fait foi pour chaque candidat : la plus récente (revu_le), quelle que soit l'alerte."""
    courantes: dict[str, Revue] = {}
    for r in sorted(revues, key=lambda r: r.revu_le):
        courantes[r.id_candidat] = r
    return courantes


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
