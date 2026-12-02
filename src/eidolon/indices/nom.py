"""B01 v0.3.0 — Indice de ressemblance du nom : générateur de candidats orienté RAPPEL.

STATUT : indice de présélection. Une ressemblance n'est jamais une preuve d'usurpation ni une
probabilité de malveillance. `valeur` (0 à 1) mesure la force du RAPPROCHEMENT avec une référence.
Ne lit aucune vérité terrain (RRN, CopyCop, PROPAGIA). Cible dans le dépôt : src/eidolon/indices/nom.py.

Évolutions depuis v0.2.0 (gelée dans scripts/b01/nom.py, inchangée) — chacune activable via `Options` :
  A. `ambigus_edition`  : la distance d'édition revient pour les marques ambiguës de ≥ 5 lettres (mots du
                          dictionnaire, lieux, termes de presse) : l'ambiguïté devient un drapeau et baisse
                          la valeur (×0,5), au lieu d'exclure (libreation.fr ~ liberation.fr).
  B. `alias`            : titres officiels des médias (CPPAP) et noms des institutions (A05) comme alias
                          de leur domaine (lejournaldudimanche ~ lejdd.fr).
     `affixes`          : marque entière accompagnée de préfixes/suffixes (bref-france24, lemonde-actu, lepointnumerique).
                          Pas de sous-chaîne naïve : la marque doit être alignée sur des segments (tirets), ou
                          le reste du nom doit se découper entièrement en affixes reconnus (vocabulaire générique,
                          lexique de presse, lieux COG, articles, nombres). Marque courte (< 4) ou terme de presse :
                          jamais ; marque ambiguë : seulement si tout le reste est affixe (valeur ×0,5) ; marque
                          distinctive en segment entier avec reste inconnu : accepté, valeur ×0,70 (priorité basse).
  Dictionnaires : anglais web2 + français courant (Lexique 3.83, CC BY-SA 4.0, fréquence ≥ 1/million).
  C. `homoglyphes`      : confusables Unicode (cyrillique, grec, latin exotique) ramenés au latin AVANT repli
                          (sinon « lеmonde » cyrillique devenait « lmonde ») ; squelette ASCII (rn→m, vv→w, 0→o, 1→l).
                          La forme originale est conservée (hote, drapeau `homoglyphes`).
  D. distance normalisée : `distance_normalisee` = distance / longueur de la référence, fournie en détail ;
                          seuils de déclenchement inchangés (≤1 pour 5–8 lettres, ≤2 au-delà).
  E. `valeur` ∈ [0,1] et force dérivée de la valeur (forte ≥ 0,85 ; moyenne ≥ 0,60 ; faible sinon).
  F. Quand le domaine officiel ENTIER est reproduit (nom + extension, domaine en sous-domaine, suffixe à plusieurs
     niveaux comme diplomatie.gouv.fm), l'ambiguïté du mot seul ne s'applique pas.

Convention de valeur (fixée a priori, non calibrée ; documentée pour B06) :
  nom identique sur autre extension / nom+extension / domaine officiel en sous-domaine / homoglyphe = 1,00
  même nom autre graphie (tirets, accents) = 0,80 ; distance d'édition = 1 − d / longueur(réf.)
  marque + affixes reconnus = 0,50 + 0,40 × couverture ; marque en segment entier sans affixe reconnu = ×0,70
  titre identique = 0,55 ; titre à 1 modification = 0,50 ; nom en sous-domaine = 0,55
  × 0,5 si la référence est ambiguë (court, lieu, terme de presse, mot du dictionnaire, liste fournie)
  × 0,5 si seuls des chiffres diffèrent ; × 0,9 si la correspondance passe par un alias.
"""
from __future__ import annotations

import csv
import hashlib
import re
import warnings
from collections import defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping

import idna
import numpy as np
from rapidfuzz import fuzz, process
from rapidfuzz.distance import DamerauLevenshtein, JaroWinkler, Levenshtein

from cppap_lib.geo import compact
from cppap_lib.normalize import folded_title, tokens
from cppap_lib.psl import PublicSuffixList
from cppap_lib.urls import parse_url

NOM = "nom"
VERSION = "b01-0.3.0"

MIN_LABEL = 3
MIN_EDIT_LABEL = 5
MIN_TITLE_LEN, MAX_TITLE_LEN = 10, 30
MIN_ALIAS_LEN = 6
MIN_MARQUE_AFFIXE = 4          # marque la plus courte cherchée avec affixes (alignée + affixes reconnus)
MIN_MARQUE_DISTINCTIVE = 6     # en dessous, ou si ambiguë : affixes reconnus ET alignement exigés
MAX_MATCHES = 5
CHUNK = 20_000

TYPES = ["meme_nom_autre_extension", "nom_plus_extension", "domaine_officiel_en_sous_domaine", "homoglyphe",
         "meme_nom_autre_graphie", "distance_edition", "marque_avec_affixe", "nom_en_sous_domaine",
         "titre_identique", "titre_distance_edition"]
FORCES = ["forte", "moyenne", "faible"]
STATUTS = ("calculé", "absent", "non_calculé", "erreur")
FUNCTION_WORDS = frozenset("le la les l de du des d et en au aux the of sur un une".split())
AMBIGU = frozenset({"court", "nom_de_lieu", "terme_presse", "marque_ambigue", "mot_du_dictionnaire"})
SEUIL_FORTE, SEUIL_MOYENNE = 0.85, 0.60

# Vocabulaire générique des affixes (écrit a priori ; complété à l'indexation par le lexique de presse,
# les lieux COG et les nombres). NB : rédigé après avoir vu un extrait de CopyCop → CopyCop n'est pas
# un test indépendant pour cette règle.
AFFIXES_GENERIQUES = frozenset("""
actu actus actualite actualites info infos news journal journaux presse hebdo mag magazine media medias tv tele
radio live direct directs express flash online web net site blog digital numerique hub today aujourdhui daily
quotidien quotidienne matin soir edition editions officiel officielle officiels vrai vraie vrais libre libres
independant independante plus pro premium club fr france francais francaise french paris europe euro monde world
global international internationale national nationale local locale region regional regionale ville city
le la les l de du des d et en the my mon ma mes notre nos votre vos new nouveau nouvelle nouvelles alerte alertes
breaking hot top best bref brefs zoom focus une hexagone pays citoyen citoyens peuple verite opinion debat
direct24 h24 continu encontinu maintenant pourtous tous tout toute toutes
""".split())

_HOMOGLYPHES = str.maketrans({
    "а": "a", "е": "e", "ё": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ї": "i", "ј": "j",
    "ԁ": "d", "ѕ": "s", "ԛ": "q", "ԝ": "w", "һ": "h", "к": "k", "ɡ": "g", "ɑ": "a", "ο": "o", "α": "a", "ν": "v",
    "ρ": "p", "ι": "i", "κ": "k", "ε": "e", "υ": "u", "ϲ": "c", "τ": "t", "ı": "i", "ł": "l", "ø": "o", "đ": "d",
    "ħ": "h", "ŀ": "l", "ƚ": "l", "ɩ": "i", "ʟ": "l",
})
_ASCII_SQUELETTE = [("rn", "m"), ("vv", "w"), ("0", "o"), ("1", "l")]


def squelette_ascii(s: str) -> str:
    for a, b in _ASCII_SQUELETTE:
        s = s.replace(a, b)
    return s


def replier(texte: str) -> tuple[str, bool]:
    """Unicode → (label replié et compacté, homoglyphes ramenés ?). Les confusables sont traduits AVANT le repli."""
    t = (texte or "").lower()
    m = t.translate(_HOMOGLYPHES)
    return compact(folded_title(m)), m != t


@dataclass(frozen=True)
class Options:
    ambigus_edition: bool = True
    alias: bool = True
    affixes: bool = True
    homoglyphes: bool = True

    @classmethod
    def v020(cls) -> "Options":
        """Approximation de v0.2.0 (sans ambigus en édition, alias, affixes ni homoglyphes)."""
        return cls(False, False, False, False)


def max_edit(n: int) -> int:
    return 0 if n < MIN_EDIT_LABEL else (1 if n <= 8 else 2)


# ============================================================ référentiel

@dataclass(frozen=True)
class Reference:
    ref_id: str                    # cible : dom:<domaine> (CPPAP), inst:<domaine> (A05), media:<domaine> (A06), titre:…
    nom: str
    domaine: str | None
    label: str
    suffixe: str | None
    source: str
    media_ids: tuple = ()
    drapeaux: frozenset = frozenset()
    alias: bool = False


@dataclass
class Contexte:
    psl: PublicSuffixList
    references: list
    options: Options
    officiels: frozenset
    par_label: dict
    par_label_ext: dict
    par_titre: dict
    par_squelette: dict
    par_marque: dict
    edit_labels: list
    edit_idx: list
    edit_seuils: np.ndarray
    titre_del: dict
    affixes: frozenset
    max_marque: int
    par_domaine: dict = field(default_factory=dict)
    par_sans_tld: dict = field(default_factory=dict)
    version: dict = field(default_factory=dict)


def _label_of(domaine: str, suffixe: str) -> tuple[str, bool, list[str]]:
    """Label (replié, homoglyphes ramenés), drapeau homoglyphes, segments (entre tirets)."""
    lab = domaine[: -(len(suffixe) + 1)]
    try:
        lab = idna.decode(lab) if "xn--" in lab else lab
    except Exception:  # noqa: BLE001
        pass
    segs, homo = [], False
    for p in lab.split("-"):
        s, h = replier(p)
        homo |= h
        if s:
            segs.append(s)
    return "".join(segs), homo, segs


def _ref_from_domain(psl, ref_id, nom, domaine, source, media_ids=(), extra=frozenset()):
    r = parse_url(domaine, psl)
    rd = r["registrable_domain"]
    if not rd or r["platform_hosted"]:
        return None
    lab, _, _ = _label_of(rd, r["public_suffix"])
    return Reference(ref_id=ref_id, nom=nom or rd, domaine=rd, label=lab, suffixe=r["public_suffix"],
                     source=source, media_ids=tuple(media_ids), drapeaux=extra)


def _alias_labels(titre: str) -> set[str]:
    """Titre officiel → alias comparables : titre complet compacté ; cœur sans article si ≥ 2 mots pleins."""
    out = set()
    ft = folded_title(titre)
    full, _ = replier(ft)
    words = [w for w in tokens(ft) if w not in FUNCTION_WORDS]
    if MIN_ALIAS_LEN <= len(full) <= 40:
        out.add(full)
    core = re.sub(r"^(les|le|la|l|the)\s*'?\s*", "", ft)
    c, _ = replier(core)
    if len(words) >= 2 and MIN_ALIAS_LEN <= len(c) <= 40:
        out.add(c)
    return out


def charger_cppap(processed_cppap_dir: Path, psl: PublicSuffixList, alias: bool = True) -> list[Reference]:
    import pandas as pd
    md = pd.read_parquet(processed_cppap_dir / "media_domains.parquet",
                         columns=["domain_ref_id", "registrable_domain", "media_ids", "use_as_domain_reference",
                                  "platform_hosted"])
    mr = pd.read_parquet(processed_cppap_dir / "media_reference.parquet",
                         columns=["media_id", "original_title", "folded_title", "title_core", "title_kind",
                                  "registrable_domain"])
    noms = dict(zip(mr["media_id"], mr["original_title"]))
    noms_nom = {m: t for m, t, k in zip(mr["media_id"], mr["original_title"], mr["title_kind"]) if k == "name"}
    refs, par_dom = [], {}
    for rid, rd, mids, use, plat in md.itertuples(index=False):
        if not use or plat:
            continue
        mids = tuple(mids) if mids is not None else ()
        pref = [noms_nom[m] for m in mids if m in noms_nom] or [noms[m] for m in mids if noms.get(m)]
        r = _ref_from_domain(psl, rid, " / ".join(dict.fromkeys(pref))[:120], rd, "cppap", mids)
        if r:
            refs.append(r)
            par_dom[r.domaine] = r
            if alias:
                for t in dict.fromkeys(noms_nom[m] for m in mids if m in noms_nom):
                    for a in _alias_labels(t):
                        if a != r.label:
                            refs.append(replace(r, label=a, alias=True, nom=t))
    domain_labels = {r.label for r in refs}
    seen = set()
    for mid, orig, ft, tc, kind, rd in mr.itertuples(index=False):
        if kind != "name" or rd:
            continue
        for raw in (ft or "", tc or ""):
            words = [w for w in tokens(raw) if w not in FUNCTION_WORDS]
            t, _ = replier(raw)
            if len(words) >= 2 and MIN_TITLE_LEN <= len(t) <= MAX_TITLE_LEN and t not in domain_labels \
                    and (t, mid) not in seen:
                seen.add((t, mid))
                refs.append(Reference(ref_id=f"titre:{mid}:{t}", nom=orig, domaine=None, label=t, suffixe=None,
                                      source="cppap_titre", media_ids=(mid,)))
    return refs


PREFIXES_SOURCE = {"institutions": "inst", "medias_etrangers": "media"}


def charger_csv(path: Path, source: str, psl: PublicSuffixList, alias: bool = True) -> list[Reference]:
    """A05 institutions.csv, A06 medias_etrangers.csv, ou tout CSV `nom,domaine,…` : même algorithme."""
    pre = PREFIXES_SOURCE.get(source, source)
    refs = []
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f)):
            dom, nom = (row.get("domaine") or "").strip(), (row.get("nom") or "").strip()
            if dom:
                r = _ref_from_domain(psl, f"{pre}:{dom.lower()}", nom, dom, source)
                if r:
                    refs.append(r)
                    if alias and nom:
                        for a in _alias_labels(nom):
                            if a != r.label:
                                refs.append(replace(r, label=a, alias=True))
            elif nom:
                t, _ = replier(nom)
                if len(t) >= MIN_TITLE_LEN:
                    refs.append(Reference(ref_id=f"{pre}:{i + 1}", nom=nom, domaine=None, label=t, suffixe=None,
                                          source=source))
    return refs


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def est_mot(label: str, mots: frozenset) -> bool:
    return label in mots or (len(label) > 3 and label.endswith("s") and label[:-1] in mots)


def indexer(references: Iterable[Reference], psl: PublicSuffixList, options: Options = Options(),
            mots_ambigus: Iterable[str] = (), lieux: Iterable[str] = (), termes_presse: Iterable[str] = (),
            dictionnaire: Iterable[str] = (), version: Mapping | None = None) -> Contexte:
    lieux, presse = frozenset(lieux), frozenset(termes_presse)
    ambigus = frozenset(compact(m) for m in mots_ambigus)
    dico = frozenset(compact(m.lower()) for m in dictionnaire)
    raw = [r for r in references if len(r.label) >= MIN_LABEL and (options.alias or not r.alias)]
    lab_media = defaultdict(set)
    for r in raw:
        lab_media[r.label].add(r.ref_id)
    refs = []
    for r in raw:
        fl = set(r.drapeaux)
        if len(r.label) < MIN_EDIT_LABEL:
            fl.add("court")
        if r.label in lieux:
            fl.add("nom_de_lieu")
        if r.label in presse:
            fl.add("terme_presse")
        if r.label in ambigus:
            fl.add("marque_ambigue")
        if dico and est_mot(r.label, dico):
            fl.add("mot_du_dictionnaire")
        if len(lab_media[r.label]) > 1:
            fl.add("plusieurs_medias")
        if r.alias:
            fl.add("alias")
        refs.append(replace(r, drapeaux=frozenset(fl)))
    par_label, par_ext, par_titre, par_sq, par_marque = (defaultdict(list) for _ in range(5))
    edit = defaultdict(list)
    for i, r in enumerate(refs):
        if r.domaine:
            par_label[r.label].append(i)
            if not r.alias:
                par_ext[r.label + compact(r.suffixe)].append(i)
            if options.homoglyphes:
                par_sq[squelette_ascii(r.label)].append(i)
            if len(r.label) >= MIN_EDIT_LABEL and (options.ambigus_edition or not (r.drapeaux & AMBIGU)):
                edit[r.label].append(i)
            if options.affixes and len(r.label) >= MIN_MARQUE_AFFIXE and not ({"court", "terme_presse"} & r.drapeaux):
                par_marque[r.label].append(i)
        else:
            par_titre[r.label].append(i)
    titre_del = defaultdict(set)
    for t in par_titre:
        titre_del[t].add(t)
        for k in range(len(t)):
            titre_del[t[:k] + t[k + 1:]].add(t)
    labels = sorted(edit)
    affixes = frozenset(AFFIXES_GENERIQUES | presse | {l for l in lieux if len(l) >= 4} | FUNCTION_WORDS)
    return Contexte(psl=psl, references=refs, options=options,
                    officiels=frozenset(r.domaine for r in refs if r.domaine),
                    par_label=dict(par_label), par_label_ext=dict(par_ext), par_titre=dict(par_titre),
                    par_squelette=dict(par_sq), par_marque=dict(par_marque),
                    edit_labels=labels, edit_idx=[edit[l] for l in labels],
                    edit_seuils=np.array([max_edit(len(l)) for l in labels], dtype=np.uint8),
                    titre_del=dict(titre_del), affixes=affixes,
                    max_marque=max((len(l) for l in par_marque), default=0),
                    par_domaine={r.domaine: i for i, r in reversed(list(enumerate(refs))) if r.domaine and not r.alias},
                    par_sans_tld={r.domaine.rsplit(".", 1)[0]: i for i, r in reversed(list(enumerate(refs)))
                                  if r.domaine and r.suffixe and "." in r.suffixe and not r.alias},
                    version={**(version or {}), "indice_version": VERSION, "options": options.__dict__,
                             "n_references": len(refs), "n_alias": sum(r.alias for r in refs),
                             "n_officiels": len({r.domaine for r in refs if r.domaine}),
                             "n_labels_edition": len(labels), "n_marques_affixes": len(par_marque),
                             "n_titres": len(par_titre),
                             "sources": dict(sorted({s: sum(r.source == s for r in refs)
                                                     for s in {r.source for r in refs}}.items()))})


def construire_contexte(racine: Path, options: Options = Options(),
                        csv_complementaires: Mapping[str, Path] | None = None, mots_ambigus: Iterable[str] = (),
                        lexique: str = "seed", dictionnaire=True) -> Contexte:
    import pandas as pd
    from cppap_lib.lexicon import load_lexicon
    if dictionnaire is True:  # dictionnaires par défaut : contrôlés d'abord (strict → exception, sinon avertissement)
        from eidolon.reference.dictionnaires import controler
        controler(racine, indice="B01")
    data = racine / "data"
    psl_dir = sorted((data / "reference" / "psl").iterdir())[-1]
    psl = PublicSuffixList(psl_dir / "public_suffix_list.dat")
    cppap_dir = sorted(p for p in (data / "processed" / "cppap").iterdir() if p.is_dir())[-1]
    refs = charger_cppap(cppap_dir, psl, alias=options.alias)
    version = {"psl": psl_dir.name, "cppap": cppap_dir.name}
    for src, p in (csv_complementaires or {}).items():
        p = Path(p)
        if p.exists():
            refs += charger_csv(p, src, psl, alias=options.alias)
            version[src] = _sha(p)
    gv = pd.read_parquet(data / "processed" / "cog" / "2026" / "geo_variants.parquet", columns=["variant", "hyphenated"])
    lieux = set(gv.loc[~gv["hyphenated"], "variant"])
    presse, lex_v = load_lexicon(lexique)
    version.update(cog="2026", lexique=lex_v)
    dico = []
    defaut = dictionnaire is True
    if dictionnaire is True:   # anglais (web2) + français courant (Lexique 3.83, fréquence ≥ 1/million)
        dictionnaire = [data / "reference" / "wordlists" / "web2" / "words.txt",
                        data / "reference" / "wordlists" / "lexique383" / "mots_courants_fr.txt"]
    absents = []
    for dp in ([dictionnaire] if isinstance(dictionnaire, (str, Path)) else (dictionnaire or [])):
        if Path(dp).exists():
            dico += Path(dp).read_text(encoding="utf-8", errors="replace").split()
            version[f"dictionnaire:{Path(dp).parent.name}"] = _sha(Path(dp))
        else:  # tracé dans details["versions_referentiels"] de chaque Evidence
            version[f"dictionnaire:{Path(dp).parent.name}"] = "absent"
            absents.append(str(dp))
    if absents and not defaut:  # chemins explicites (les chemins par défaut sont déjà contrôlés)
        warnings.warn(f"B01 : dictionnaire(s) absent(s) {absents}", RuntimeWarning, stacklevel=2)
    return indexer(refs, psl, options, mots_ambigus=mots_ambigus, lieux=lieux, termes_presse=presse,
                   dictionnaire=dico, version=version)


# ============================================================ candidats

def normaliser(candidat: str, psl: PublicSuffixList) -> dict | None:
    s = (candidat or "").strip()
    drapeaux = []
    if s.startswith("*."):
        s, drapeaux = s[2:], ["joker"]
    r = parse_url(s, psl)
    if r["url_parse_status"] not in ("ok", "ok_with_fixes"):
        return {"invalide": True, "raison": "entree_manquante" if "unknown_suffix" in r["url_issues"]
                else "entree_invalide"}
    rd, suf = r["registrable_domain"], r["public_suffix"]
    issues = set(r["url_issues"])
    drapeaux += [x for x in ("idn", "mixed_script", "private_suffix", "platform_hosted") if x in issues]
    lab, homo, segs = _label_of(rd, suf)
    if homo:
        drapeaux.append("homoglyphes")
    sous = r["hostname"][: -len(rd)].rstrip(".") if r["hostname"] != rd else ""
    return {"hote": r["hostname"], "hote_unicode": r["hostname_unicode"], "domaine_enregistrable": rd,
            "suffixe": suf, "label": lab, "segments": segs, "sous_domaine": sous, "drapeaux": drapeaux}


# ============================================================ valeur, force, justification

def _ops(a: str, b: str) -> str:
    if len(a) == len(b) and Levenshtein.distance(a, b) == 2 and DamerauLevenshtein.distance(a, b) == 1:
        i = next(k for k in range(len(a)) if a[k] != b[k])
        return f"lettres « {b[i:i + 2]} » inversées"
    out = []
    for op, i, j in Levenshtein.editops(b, a):
        out.append(f"« {b[i]} » remplacé par « {a[j]} »" if op == "replace" else
                   (f"« {b[i]} » supprimé" if op == "delete" else f"« {a[j]} » ajouté"))
    return ", ".join(out)


def _sans_chiffres(s: str) -> str:
    return re.sub(r"[0-9]", "", s)


BASE = {"meme_nom_autre_extension": 1.0, "nom_plus_extension": 1.0, "domaine_officiel_en_sous_domaine": 1.0,
        "homoglyphe": 1.0, "meme_nom_autre_graphie": 0.8, "nom_en_sous_domaine": 0.55, "titre_identique": 0.55,
        "titre_distance_edition": 0.5}


def calculer_valeur(kind: str, dist: int, len_ref: int, fl: set, couverture: float | None = None,
                    segment_seul: bool = False) -> float:
    """Force du rapprochement (0–1), fixée a priori ; JAMAIS une probabilité de malveillance."""
    if kind == "distance_edition":
        v = 1 - dist / max(1, len_ref)
    elif kind == "marque_avec_affixe":
        v = (0.5 + 0.4 * (couverture or 0)) * (0.7 if segment_seul else 1.0)
    else:
        v = BASE[kind]
    if fl & AMBIGU:
        v *= 0.5
    if "difference_chiffres" in fl:
        v *= 0.5
    if "alias" in fl:
        v *= 0.9
    return round(max(0.0, min(1.0, v)), 3)


def force_de(valeur: float) -> str:
    return "forte" if valeur >= SEUIL_FORTE else ("moyenne" if valeur >= SEUIL_MOYENNE else "faible")


DOMAINE_ENTIER = {"nom_plus_extension", "domaine_officiel_en_sous_domaine", "meme_nom_autre_extension_multiniveau"}


def _match(kind: str, ref: Reference, cand: dict, extra: list | None = None, label_cand: str | None = None,
           couverture: float | None = None, segment_seul: bool = False, detail: str = "") -> dict:
    a, b = label_cand or cand["label"], ref.label
    fl = set(ref.drapeaux) | set(extra or [])
    if kind in DOMAINE_ENTIER or "domaine_entier" in fl:   # le domaine officiel ENTIER est reproduit : pas d'ambiguïté
        fl -= AMBIGU
        fl.discard("domaine_entier")
    lev, dam = Levenshtein.distance(a, b), DamerauLevenshtein.distance(a, b)
    if kind == "distance_edition" and _sans_chiffres(a) == _sans_chiffres(b):
        fl.add("difference_chiffres")
    rd = cand["domaine_enregistrable"]
    who = (f"{ref.domaine} ({ref.nom}, {ref.source}{', alias' if ref.alias else ''})" if ref.domaine
           else f"titre « {ref.nom} » ({ref.source}, sans domaine connu)")
    just = {
        "meme_nom_autre_extension": lambda: f"{rd} : même nom que {who}, extension .{cand['suffixe']} au lieu de .{ref.suffixe}",
        "nom_plus_extension": lambda: f"{rd} : nom de {who} suivi de son extension « {ref.suffixe} », sur .{cand['suffixe']}",
        "domaine_officiel_en_sous_domaine": lambda: f"{cand['hote']} : le domaine officiel {who} est placé en sous-domaine de {rd}",
        "homoglyphe": lambda: f"{cand['hote_unicode']} : s'écrit comme {who} avec des caractères ressemblants ({detail})",
        "meme_nom_autre_graphie": lambda: f"{rd} : même nom que {who} à la graphie près (tirets, accents ou IDN)",
        "distance_edition": lambda: f"{rd} : à {dam} modification{'s' if dam > 1 else ''} de {who} ({_ops(a, b)})",
        "marque_avec_affixe": lambda: f"{rd} : contient le nom entier de {who}, accompagné de « {detail} »",
        "nom_en_sous_domaine": lambda: f"{cand['hote']} : sous-domaine portant le nom entier de {who}",
        "titre_identique": lambda: f"{rd} : nom identique au {who}",
        "titre_distance_edition": lambda: f"{rd} : à 1 modification du {who} ({_ops(a, b)})",
    }[kind]()
    nuance = sorted(fl - {"alias"})
    if nuance:
        just += f" — à nuancer : {', '.join(nuance)}"
    v = calculer_valeur(kind, dam, len(b), fl, couverture, segment_seul)
    return {"type": kind, "force": force_de(v), "valeur": v, "ref_id": ref.ref_id, "ref_nom": ref.nom,
            "ref_domaine": ref.domaine, "ref_source": ref.source, "ref_media_ids": list(ref.media_ids),
            "ref_label": b, "ref_alias": ref.alias, "label_candidat": a,
            "distance_levenshtein": lev, "distance_damerau": dam,
            "distance_normalisee": round(dam / max(1, len(b)), 3), "similarite_ratio": round(fuzz.ratio(a, b), 1),
            "similarite_jaro_winkler": round(JaroWinkler.normalized_similarity(a, b), 3),
            "ambigue": bool(fl & AMBIGU), "drapeaux": sorted(fl), "justification": just}


# ============================================================ correspondances

@lru_cache(maxsize=200_000)
def _decoupe_affixes(reste: str, affixes: frozenset) -> tuple | None:
    """Découpe `reste` en affixes reconnus (≥ 2 lettres) ou nombres ; None si impossible."""
    if not reste:
        return ()
    n = len(reste)
    best = [None] * (n + 1)
    best[0] = ()
    for j in range(1, n + 1):
        for i in range(max(0, j - 30), j):
            if best[i] is None:
                continue
            p = reste[i:j]
            if (len(p) >= 2 and p in affixes) or p.isdigit():
                best[j] = best[i] + (p,)
                break
    return best[n]


def _affixes(cand: dict, label: str, ctx: Contexte) -> list[dict]:
    """Marque ENTIÈRE + affixes. Jamais une sous-chaîne quelconque (voir docstring du module)."""
    s, out = label, []
    if len(s) <= MIN_MARQUE_AFFIXE:
        return out
    bounds, pos = {0}, 0
    for seg in cand["segments"]:
        pos += len(seg)
        bounds.add(pos)
    n, taken = len(s), []
    for size in range(min(n - 1, ctx.max_marque), MIN_MARQUE_AFFIXE - 1, -1):   # marques longues d'abord
        for i in range(0, n - size + 1):
            j = i + size
            if any(i < b and j > a for a, b in taken):
                continue
            idxs = ctx.par_marque.get(s[i:j])
            if not idxs:
                continue
            pre, suf = s[:i], s[j:]
            dp, ds = _decoupe_affixes(pre, ctx.affixes), _decoupe_affixes(suf, ctx.affixes)
            aligne = i in bounds and j in bounds
            for k in idxs:
                r = ctx.references[k]
                if r.domaine == cand["domaine_enregistrable"]:
                    continue
                distinctive = len(r.label) >= MIN_MARQUE_DISTINCTIVE and not (r.drapeaux & AMBIGU)
                if dp is not None and ds is not None:        # ambiguë acceptée si TOUT le reste est affixe (valeur ×0,5)
                    seg_seul = False
                elif distinctive and aligne:
                    seg_seul = True
                else:
                    continue
                aff = " + ".join(x for x in (pre, suf) if x)
                out.append(_match("marque_avec_affixe", r, cand, label_cand=s, couverture=size / n,
                                  segment_seul=seg_seul, extra=["affixes_non_reconnus"] if seg_seul else [],
                                  detail=aff))
                taken.append((i, j))
    return out


def _correspondances_exactes(cand: dict, ctx: Contexte) -> list[dict]:
    refs, out, opt = ctx.references, [], ctx.options
    lab, rd = cand["label"], cand["domaine_enregistrable"]
    homo = ["homoglyphes"] if "homoglyphes" in cand["drapeaux"] else []
    for i in ctx.par_label.get(lab, ()):
        r = refs[i]
        if r.domaine == rd:
            continue
        if homo and opt.homoglyphes:
            out.append(_match("homoglyphe", r, cand, extra=homo, detail="confusables Unicode"))
        elif r.suffixe != cand["suffixe"] or r.alias:
            out.append(_match("meme_nom_autre_extension", r, cand))
        else:
            out.append(_match("meme_nom_autre_graphie", r, cand))
    if opt.homoglyphes:
        for i in ctx.par_squelette.get(squelette_ascii(lab), ()):   # symétrique : même squelette, labels différents
            r = refs[i]
            if r.domaine != rd and r.label != lab:
                out.append(_match("homoglyphe", r, cand, extra=["homoglyphes_ascii"],
                                  detail="lettres ou chiffres ressemblants (rn/m, vv/w, 0/o, 1/l)"))
    h = cand["hote"][4:] if cand["hote"].startswith("www.") else cand["hote"]
    i = ctx.par_sans_tld.get(h.rsplit(".", 1)[0])
    if i is not None and refs[i].domaine != rd:
        r = refs[i]
        out.append({**_match("meme_nom_autre_extension", r, {**cand, "label": r.label}, extra=["domaine_entier"]),
                    "justification": f"{cand['hote']} : reprend {r.domaine} ({r.nom}, {r.source}) en remplaçant "
                                     f"l'extension finale .{r.domaine.rsplit('.', 1)[1]} par .{h.rsplit('.', 1)[1]}"})
    for i in ctx.par_label_ext.get(lab, ()):
        if refs[i].domaine != rd:
            out.append(_match("nom_plus_extension", refs[i], cand))
    if cand["sous_domaine"]:
        labs = cand["sous_domaine"].split(".")
        seen = set()
        for k in range(len(labs)):
            for m in range(k + 2, min(len(labs), k + 3) + 1):
                d = ".".join(labs[k:m])
                if d in ctx.par_domaine and d not in seen:
                    seen.add(d)
                    out.append(_match("domaine_officiel_en_sous_domaine", refs[ctx.par_domaine[d]], cand))
        for l in labs:
            lc, _ = replier(l)
            for i in ctx.par_label.get(lc, ()):
                r = refs[i]
                if r.domaine not in seen and r.domaine != rd and "court" not in r.drapeaux \
                        and (opt.ambigus_edition or not (r.drapeaux & AMBIGU)):
                    out.append(_match("nom_en_sous_domaine", r, {**cand, "label": lc}))
    for i in ctx.par_titre.get(lab, ()):
        out.append(_match("titre_identique", refs[i], cand))
    if len(lab) >= MIN_TITLE_LEN:
        cands = set(ctx.titre_del.get(lab, set()))
        for k in range(len(lab)):
            cands |= ctx.titre_del.get(lab[:k] + lab[k + 1:], set())
        for t in sorted(cands):
            if t != lab and t != "l" + lab and lab != "l" + t and DamerauLevenshtein.distance(lab, t) == 1:
                for i in ctx.par_titre[t]:
                    out.append(_match("titre_distance_edition", refs[i], cand))
    if opt.affixes and lab not in ctx.par_label:
        out += _affixes(cand, lab, ctx)
    return out


def _distances_lot(labels: list[str], ctx: Contexte, workers: int = -1) -> dict:
    res = defaultdict(list)
    if not labels or not ctx.edit_labels:
        return res
    for s in range(0, len(labels), CHUNK):
        bloc = labels[s:s + CHUNK]
        m = process.cdist(bloc, ctx.edit_labels, scorer=DamerauLevenshtein.distance, score_cutoff=2,
                          dtype=np.uint8, workers=workers)
        ii, jj = np.nonzero((m > 0) & (m <= ctx.edit_seuils[None, :]))
        for i, j in zip(ii.tolist(), jj.tolist()):
            res[bloc[i]].append((j, int(m[i, j])))
    return res


EVIDENCE_FIELDS = ["indice", "version", "candidat", "hote", "hote_unicode", "domaine_enregistrable", "suffixe",
                   "label", "statut", "raison", "type", "force", "valeur", "cible", "ambigue", "explication",
                   "nb_correspondances", "correspondances", "drapeaux_candidat", "references_version"]


def _vide(candidat: str, ctx: Contexte) -> dict:
    ev = dict.fromkeys(EVIDENCE_FIELDS)
    ev.update(indice=NOM, version=VERSION, candidat=candidat, correspondances=[], nb_correspondances=0,
              drapeaux_candidat=[], references_version=ctx.version)
    return ev


def evaluer_noms(candidats: Iterable[str], ctx: Contexte, workers: int = -1, exclure_officiels: bool = True) -> list[dict]:
    """Moteur : un nom d'hôte → un résultat (dict, même ordre). `exclure_officiels=False` : évaluation seulement."""
    candidats = list(candidats)
    norm = []
    for c in candidats:
        try:
            norm.append(normaliser(c, ctx.psl))
        except Exception:  # noqa: BLE001
            norm.append({"invalide": True, "raison": "erreur"})
    labels = sorted({n["label"] for n in norm if not n.get("invalide")
                     and (not exclure_officiels or n["domaine_enregistrable"] not in ctx.officiels)
                     and len(n["label"]) >= MIN_EDIT_LABEL})
    dist = _distances_lot(labels, ctx, workers)
    out = []
    for c, n in zip(candidats, norm):
        ev = _vide(c, ctx)
        try:
            if n.get("invalide"):
                if n["raison"] == "erreur":
                    raise ValueError("normalisation impossible")
                ev.update(statut="non_calculé", raison=n["raison"],
                          explication="Nom d'hôte non analysable : " + ("suffixe public inconnu" if n["raison"] ==
                                                                         "entree_manquante" else "IDN invalide, IP ou label illégal"))
                out.append(ev)
                continue
            ev.update(hote=n["hote"], hote_unicode=n["hote_unicode"], domaine_enregistrable=n["domaine_enregistrable"],
                      suffixe=n["suffixe"], label=n["label"], drapeaux_candidat=n["drapeaux"])
            if exclure_officiels and n["domaine_enregistrable"] in ctx.officiels:
                ev.update(statut="absent", raison="domaine_officiel", valeur=0.0, force="aucune",
                          explication="Domaine de référence : non comparé à lui-même.")
                out.append(ev)
                continue
            ms = _correspondances_exactes(n, ctx)
            for j, d in dist.get(n["label"], ()):
                for i in ctx.edit_idx[j]:
                    if ctx.references[i].domaine != n["domaine_enregistrable"]:
                        ms.append(_match("distance_edition", ctx.references[i], n))
            uniq = {}
            for m in sorted(ms, key=lambda m: (-m["valeur"], TYPES.index(m["type"]), m["distance_damerau"], m["ref_id"])):
                uniq.setdefault((m["ref_id"], m["type"]), m)
            ms = list(uniq.values())
            if not ms:
                ev.update(statut="absent", raison="aucune_ressemblance", valeur=0.0, force="aucune",
                          explication="Aucun nom de référence identique, proche ou accompagné d'affixes reconnus")
            else:
                b = ms[0]
                ev.update(statut="calculé", raison=None, type=b["type"], force=b["force"], valeur=b["valeur"],
                          cible=b["ref_id"], ambigue=b["ambigue"],
                          explication=b["justification"] + (f" (+{len(ms) - 1} autre(s))" if len(ms) > 1 else ""),
                          nb_correspondances=len(ms), correspondances=ms[:MAX_MATCHES])
        except Exception as e:  # noqa: BLE001
            ev.update(statut="erreur", raison=type(e).__name__, explication=f"Erreur B01 : {str(e)[:200]}")
        out.append(ev)
    return out


def evaluer(candidat: str, ctx: Contexte) -> dict:
    return evaluer_noms([candidat], ctx, workers=1)[0]


# ============================================================ adaptateur T01 (contrat ≥ 0.4.0 ; vérifié avec 0.5.0 : Evidence inchangée)

RAISONS_CONTRAT = {"entree_invalide": "entrée_invalide", "entree_manquante": "entrée_manquante"}
DETAILS_MATCH = ["type", "force", "valeur", "ref_id", "ref_nom", "ref_domaine", "ref_source", "ref_alias", "ref_label",
                 "label_candidat", "distance_levenshtein", "distance_damerau", "distance_normalisee",
                 "similarite_ratio", "similarite_jaro_winkler", "ambigue", "drapeaux", "justification"]


def vers_evidence(r: dict, candidat, calcule_le: str):
    """Résultat du moteur → contract.Evidence (valide selon Evidence.erreurs()).
    Domaine officiel : rendu « absent », force « aucune », sans raison ni mention du référentiel, pour ne pas
    exposer au score l'appartenance à la CPPAP (contrat §4 ; l'écartement relève d'A07)."""
    from eidolon.contract import Evidence, Force, Statut
    nom_hote = r["candidat"]
    base = dict(id_evidence=f"ev:{NOM}:{VERSION}:{nom_hote}", id_candidat=candidat.id_candidat, nom_hote=nom_hote,
                indice=NOM, version_indice=VERSION, calcule_le=calcule_le, provenance=candidat.provenance)
    st = r["statut"]
    if st == "calculé":
        b = r["correspondances"][0]
        details = {"type": r["type"], "ambigue": r["ambigue"], "distance_damerau": b["distance_damerau"],
                   "distance_levenshtein": b["distance_levenshtein"], "distance_normalisee": b["distance_normalisee"],
                   "reference": {"id": b["ref_id"], "nom": b["ref_nom"], "domaine": b["ref_domaine"],
                                 "source": b["ref_source"], "alias": b["ref_alias"]},
                   "drapeaux": b["drapeaux"], "drapeaux_candidat": r["drapeaux_candidat"],
                   "correspondances": [{k: m[k] for k in DETAILS_MATCH} for m in r["correspondances"]],
                   "nb_correspondances": r["nb_correspondances"], "versions_referentiels": r["references_version"]}
        return Evidence(statut=Statut.CALCULE, force=r["force"], valeur=float(r["valeur"]), cible=r["cible"],
                        explication=r["explication"], details=details, **base)
    if st == "absent":
        phrase = ("Aucune ressemblance à évaluer pour ce nom." if r["raison"] == "domaine_officiel" else r["explication"])
        return Evidence(statut=Statut.ABSENT, force=Force.AUCUNE, valeur=0.0, explication=phrase,
                        details={"drapeaux_candidat": r["drapeaux_candidat"]} if r["raison"] != "domaine_officiel" else {},
                        **base)
    if st == "non_calculé":
        return Evidence(statut=Statut.NON_CALCULE, raison=RAISONS_CONTRAT.get(r["raison"], "entrée_invalide"),
                        explication=r["explication"], **base)
    return Evidence(statut=Statut.ERREUR, explication=r["explication"] or "Erreur B01", **base)


def evaluer_lot(candidats, contexte, workers: int = -1, exclure_officiels: bool = True):
    """Convention indices/base.py : `candidats` = list[contract.Candidate], `contexte` = dict avec
    `calcule_le` (ISO 8601 UTC) et `b01` (Contexte construit une fois par construire_contexte).
    Une Evidence par nom d'hôte observé. Compatibilité lab : list[str] + Contexte → résultats du moteur."""
    candidats = list(candidats)
    if isinstance(contexte, Contexte):
        return evaluer_noms(candidats, contexte, workers, exclure_officiels)
    ctx, quand = contexte["b01"], contexte["calcule_le"]
    paires = [(c, h) for c in candidats for h in c.noms_hote]
    res = evaluer_noms([h for _, h in paires], ctx, workers)
    out = []
    for (c, h), r in zip(paires, res):
        try:
            out.append(vers_evidence(r, c, quand))
        except Exception as e:  # noqa: BLE001 — un enregistrement invalide devient une Evidence « erreur »
            from eidolon.contract import Evidence, Statut
            out.append(Evidence(id_evidence=f"ev:{NOM}:{VERSION}:{h}", id_candidat=c.id_candidat, nom_hote=h,
                                indice=NOM, version_indice=VERSION, statut=Statut.ERREUR, calcule_le=quand,
                                provenance=c.provenance, explication=f"Erreur adaptateur B01 : {e}"[:200]))
    return out
