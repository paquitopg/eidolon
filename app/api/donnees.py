"""Lecture des sorties du pipeline pour l'interface. Ne calcule rien : lit, assemble, filtre.

Deux origines possibles, choisies par la variable d'environnement EIDOLON_DONNEES :
  - « sorties »  : data/out/ écrit par le pipeline (T02), un fichier par jour ;
  - « fixtures » : tests/fixtures/contract/, tant que T02 ne tourne pas (E03 se fait d'abord dessus).
Par défaut : « sorties » si data/out/alerts/ contient au moins un fichier, sinon « fixtures ».

Robustesse : une ligne invalide (au sens du contrat) ou un fichier illisible n'arrête pas l'interface.
La ligne ou le fichier est écarté et signalé dans `Donnees.problemes`, que l'API renvoie et que l'écran
affiche. Les lignes valides du même fichier restent affichées.
Rapidité : chaque fichier n'est relu que s'il a changé (date de modification et taille).

Ne lit jamais la vérité terrain (etiquettes.jsonl, RRN…) : l'interface n'en a pas besoin.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from eidolon import config
import gzip
import json
import zlib

from eidolon.contract import Alert, Candidate, Decision, Evidence, Revue, ecrire_jsonl, revues_courantes

FIXTURES = config.RACINE / "tests" / "fixtures" / "contract"
# Revues faites sur les fixtures : à part, pour ne jamais les mélanger aux revues de vraies alertes.
REVUES_FIXTURES = config.SORTIES / "revues_fixtures.jsonl"

A_EXAMINER = "à examiner"  # statut d'un domaine sans revue (pas une valeur du contrat : l'absence de Revue ; mot de la maquette E01)
# Sans revue et sous le seuil (ni alerte S7 levée, ni dossier S8) : affiché, mais rien ne demande de l'examiner.
SOUS_LE_SEUIL = "sous le seuil"
DECISIONS = [d.value for d in Decision]
STATUTS_REVUE = [A_EXAMINER, SOUS_LE_SEUIL, *DECISIONS]
A_APPROFONDIR = Decision.A_APPROFONDIR.value  # repris pour les cartes KPI de la file (E03)

# Second axe S8 (score/second_axe.py, expérimental) : fichier À CÔTÉ des alertes, hors contrat T01,
# data/out/second_axe/AAAA-MM-JJ.jsonl.gz, une ligne par candidat (docs/second_axe.md). Lu seulement s'il existe.
CHAMPS_S8 = ("id_candidat", "id_alerte", "jour_alerte", "version", "note", "dossier", "seuil", "familles",
             "contributions", "valeurs", "evaluees", "inconnues", "hors_chaine", "borne_haute")


class EnregistrementS8(dict):
    """Une ligne du second axe, validée comme un enregistrement du contrat (depuis_dict, erreurs)."""

    @classmethod
    def depuis_dict(cls, d: dict) -> "EnregistrementS8":
        if not isinstance(d, dict):
            raise TypeError("objet JSON attendu")
        return cls(d)

    def erreurs(self) -> list[str]:
        manquants = [k for k in CHAMPS_S8 if k not in self]
        if manquants:
            return [f"champs manquants : {', '.join(manquants)}"]
        if not isinstance(self["note"], (int, float)) or not 0 <= self["note"] <= 100:
            return [f"note hors de [0, 100] : {self['note']}"]
        if not isinstance(self["dossier"], bool):
            return ["dossier : booléen attendu"]
        return []


def dossier_second_axe() -> Path:
    return config.SORTIES_ALERTES.parent / "second_axe"


# Indices dont l'absence de calcul est signalée dans la file (« non calculé » n'est pas un négatif).
INDICES_PRINCIPAUX = ("nom", "commune_presse", "infra")


def _fichiers(dossier: Path) -> list[Path]:
    if not dossier.is_dir():
        return []
    return sorted(p for p in dossier.iterdir() if p.is_file() and p.name.endswith((".jsonl", ".jsonl.gz")))


def origine() -> str:
    choix = os.environ.get("EIDOLON_DONNEES")
    if choix in ("sorties", "fixtures"):
        return choix
    return "sorties" if _fichiers(config.SORTIES_ALERTES) else "fixtures"


MAX_PROBLEMES_PAR_FICHIER = 3

# Cache par fichier : (chemin, classe) -> (empreinte, enregistrements, problèmes)
_cache: dict[tuple[Path, type], tuple[tuple, list, list[str]]] = {}
_verrou = threading.Lock()


def _empreinte(chemin: Path) -> tuple:
    st = chemin.stat()
    return (st.st_mtime_ns, st.st_size)


def _lire_tolerant(chemin: Path, cls) -> tuple[list, list[str]]:
    """Comme contract.lire_jsonl, mais garde les lignes valides et liste les autres."""
    ouvrir = gzip.open if chemin.name.endswith(".gz") else open
    enregistrements, problemes = [], []
    try:
        with ouvrir(chemin, "rt", encoding="utf-8") as f:
            for n, ligne in enumerate(f, 1):
                if not ligne.strip():
                    continue
                try:
                    r = cls.depuis_dict(json.loads(ligne))
                    erreurs = r.erreurs()
                except (ValueError, TypeError, KeyError, AttributeError) as e:
                    erreurs = [f"{type(e).__name__} : {e}"]
                if erreurs:
                    problemes.append(f"ligne {n} : {erreurs[0]}")
                else:
                    enregistrements.append(r)
    except (OSError, EOFError, UnicodeDecodeError, zlib.error) as e:  # fichier absent, gzip tronqué ou abîmé, encodage
        problemes.append(f"lecture interrompue : {type(e).__name__} : {e}")
    if not enregistrements and not problemes and chemin.stat().st_size > 0:
        # Ex. fichier « déchargé » par un service de synchronisation (iCloud) : taille annoncée, contenu absent.
        problemes.append("fichier non vide sur le disque mais aucun enregistrement lu (contenu indisponible localement ?)")
    return enregistrements, problemes


def _lire(chemin: Path, cls) -> tuple[list, list[str], tuple | None]:
    """Enregistrements valides, problèmes, et l'empreinte du contenu renvoyé. L'empreinte DOIT provenir
    de la même lecture que le contenu : si `charger()` la relevait séparément (re-stat après lecture),
    un remplacement atomique du fichier entre les deux ferait associer, dans le cache de l'interface,
    l'ancien contenu à la nouvelle empreinte — et la file servirait indéfiniment des alertes périmées."""
    try:
        empreinte = _empreinte(chemin)
    except OSError as e:
        return [], [f"{_nom(chemin)} : {e.strerror or e}"], None
    with _verrou:
        en_cache = _cache.get((chemin, cls))
    if en_cache and en_cache[0] == empreinte:
        return en_cache[1], en_cache[2], empreinte
    enregistrements, details = _lire_tolerant(chemin, cls)
    problemes = []
    if details:
        resume = " ; ".join(details[:MAX_PROBLEMES_PAR_FICHIER])
        if len(details) > MAX_PROBLEMES_PAR_FICHIER:
            resume += f" ; et {len(details) - MAX_PROBLEMES_PAR_FICHIER} autres"
        problemes.append(f"{_nom(chemin)} : {len(details)} ligne(s) écartée(s) ({resume})")
    with _verrou:
        _cache[(chemin, cls)] = (empreinte, enregistrements, problemes)
    return enregistrements, problemes, empreinte


def _nom(chemin: Path) -> str:
    try:
        return str(chemin.relative_to(config.RACINE))
    except ValueError:
        return str(chemin)


@dataclass
class Donnees:
    origine: str
    chemin_revues: Path
    alertes: dict[str, Alert] = field(default_factory=dict)          # toutes, par id_alerte
    candidats: dict[str, Candidate] = field(default_factory=dict)
    evidence: dict[str, Evidence] = field(default_factory=dict)
    problemes: list[str] = field(default_factory=list)  # fichiers écartés, affichés par l'interface
    second_axe: dict[str, dict] = field(default_factory=dict)       # S8, par id_alerte (fichier à part, facultatif)
    # Empreinte de tous les fichiers lus (alertes, candidats, evidence, revues) : identique entre deux
    # appels de `charger()` tant que rien n'a changé sur disque. Sert à l'interface à mettre en cache
    # ce qu'elle calcule à partir de `Donnees` (la file complète), sans jamais relire les fichiers ici.
    empreinte: tuple = ()
    _revues: list[Revue] | None = None
    _empreintes_revues: tuple = ()  # empreintes des fichiers de revues réellement lus (pour d.empreinte)

    def revues(self) -> list[Revue]:
        """Toutes les revues (historique : on ajoute à la suite, on n'efface jamais)."""
        if self._revues is None:
            self._revues = []
            empreintes = []
            for chemin in chemins_revues(self.origine, self.chemin_revues):
                if chemin.exists():
                    revues, pbs, emp = _lire(chemin, Revue)
                    self._revues += revues
                    self.problemes += pbs
                    empreintes.append(emp)
                else:
                    empreintes.append(None)
            self._empreintes_revues = tuple(empreintes)
        return self._revues

    def revues_courantes(self) -> dict[str, Revue]:
        """La décision qui fait foi pour chaque candidat (contrat 0.4 : la revue juge le domaine)."""
        return revues_courantes(self.revues())

    def ajouter_revue(self, revue: Revue) -> None:
        with _verrou:
            # Si la dernière ligne n'a pas de fin de ligne (fichier tronqué ou édité à la main),
            # on la termine d'abord : sinon la nouvelle revue s'y collerait et les deux seraient perdues.
            chemin = self.chemin_revues
            if chemin.exists() and chemin.stat().st_size > 0:
                with open(chemin, "rb") as f:
                    f.seek(-1, os.SEEK_END)
                    fin = f.read(1)
                if fin != b"\n":
                    with open(chemin, "ab") as f:
                        f.write(b"\n")
            ecrire_jsonl(chemin, [revue], ajouter=True)
        self._revues = None


def charger(choix: str | None = None) -> Donnees:
    choix = choix or origine()
    if choix == "fixtures":
        sources = {Alert: [FIXTURES / "alertes.jsonl"], Candidate: [FIXTURES / "candidats.jsonl"],
                   Evidence: [FIXTURES / "evidence.jsonl"]}
        chemin_revues = Path(os.environ.get("EIDOLON_REVUES", REVUES_FIXTURES))
    else:
        sources = {Alert: _fichiers(config.SORTIES_ALERTES), Candidate: _fichiers(config.SORTIES_CANDIDATS),
                   Evidence: _fichiers(config.SORTIES_EVIDENCE)}
        chemin_revues = Path(os.environ.get("EIDOLON_REVUES", config.REVUES))
    d = Donnees(origine=choix, chemin_revues=chemin_revues)
    d.revues()  # charge les revues tout de suite : leurs problèmes éventuels sont signalés partout
    # Les empreintes viennent des lectures elles-mêmes (_lire), jamais d'un re-stat après coup : le
    # contenu de `d` et `d.empreinte` restent toujours cohérents, même si un fichier est remplacé pendant.
    empreintes = list(d._empreintes_revues)
    for cls, cible, cle in ((Alert, d.alertes, "id_alerte"), (Candidate, d.candidats, "id_candidat"),
                            (Evidence, d.evidence, "id_evidence")):
        for chemin in sources[cls]:
            enregistrements, pbs, emp = _lire(chemin, cls)
            d.problemes += pbs
            cible.update({getattr(r, cle): r for r in enregistrements})
            empreintes.append(emp)
    if choix != "fixtures":  # S8 : seulement les sorties du pipeline lancé avec EIDOLON_S8=1
        for chemin in _fichiers(dossier_second_axe()):
            enregistrements, pbs, emp = _lire(chemin, EnregistrementS8)
            d.problemes += pbs
            d.second_axe.update({r["id_alerte"]: dict(r) for r in enregistrements})
            empreintes.append(emp)
    d.empreinte = tuple(empreintes)
    return d


def chemins_revues(choix: str, chemin_revues: Path) -> list[Path]:
    return ([FIXTURES / "revues.jsonl"] if choix == "fixtures" else []) + [chemin_revues]


def maintenant_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def alertes_courantes(d: Donnees) -> list[Alert]:
    """Une alerte par domaine pour la file : la dernière lue (fichiers par date, lignes dans l'ordre).
    Un domaine re-scoré n'apparaît donc pas deux fois ; ses autres alertes restent visibles dans sa fiche."""
    par_candidat: dict[str, Alert] = {}
    for a in d.alertes.values():
        par_candidat.pop(a.id_candidat, None)  # réinsérée en fin : garde l'ordre de lecture
        par_candidat[a.id_candidat] = a
    return list(par_candidat.values())
