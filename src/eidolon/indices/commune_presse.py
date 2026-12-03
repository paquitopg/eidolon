"""B02 v0.2.0 — Caractère médiatique du nom de domaine (commune + presse, élargi).

STATUT : indice de présélection. `valeur` (0 à 1) mesure à quel point le NOM ressemble à un nom de média
(« lejournaldemontreuil », « actubretagne », « lafrancesouveraine »). Ce n'est JAMAIS une probabilité de
malveillance : un vrai journal local a, par construction, un nom de média. L'indice ne lit aucune vérité
terrain (RRN, CopyCop, C01, appartenance à la CPPAP). Cible dans le dépôt : src/eidolon/indices/commune_presse.py.

Méthode déterministe (explicable signal par signal)
---------------------------------------------------
1. Nom d'hôte → domaine enregistrable (PSL) → label → repli (minuscules, sans accents) → segments (tirets,
   chiffres).
2. Segmentation des mots collés par programmation dynamique (« l », « d » élidés seulement devant une voyelle) : vocabulaire médiatique (lexique_media.csv :
   A04 v1 + seed-v0 + liste a priori multilingue), lieux COG 2026 (communes, départements, régions), mots-outils
   (le, la, de, the, der, il…), mots « neutres » qui contiennent un terme médiatique (médiathèque, télécom),
   dictionnaires facultatifs (français courant Lexique 3.83, anglais web2). Un mot
   courant plus long l'emporte : « informatique » n'est pas « info », « magasin » n'est pas « mag », « assurance »
   n'est pas « rance ».
3. Signaux, chacun avec sa force et sa phrase :
     presse      mot de genre journalistique (journal, gazette, news, zeitung, giornale…) : 0,55 ;
                 ambigu (info, mag, post, express…) : 0,30, ou 0,40 si tout le reste du nom est médiatique ;
                 sans mot non ambigu, la valeur est plafonnée à 0,70 (« forte » exclue)
     diffusion   radio, télévision, podcast… : 0,45 ; média(s) (sens « agence » fréquent) : comme un mot ambigu ;
                 tv, fm, tele : 0,35, en segment entier ou après un vrai mot (« france tv »), jamais après un chiffre
     lieu        commune ≥ 6 lettres non ambiguë, département, région : 0,25 ; commune courte ou mot courant :
                 0,10 ; terme de la stoplist A04 : 0,05, et seulement en contexte de presse (pas d'exclusion
                 systématique) ; jamais à cheval sur une coupure douteuse (fragment inconnu de < 5 lettres)
     pays, gentilé 0,25 ; portée (local, national, monde, hexagone…) 0,20 ; éditorial (libre, vérité,
                 patriote…) 0,15 (plafond 0,25) ; nombre de média (24, 360…) 0,10 en combinaison
     structure   article + mot médiatique (« le journal », « la gazette », « la france ») +0,10 ;
                 mot de presse + connecteur + lieu (« journal de montreuil ») +0,05
     couverture  ≥ 85 % du nom expliqué par le vocabulaire médiatique, les lieux, les mots-outils et les nombres :
                 +0,10 ; < 50 % : ×0,75 (« nom_partiellement_explique »)
     commerce    vocabulaire de commerce ou de service (serrurerie, immobilier, casino…) : −0,40 chacun (≤ −0,60) ;
                 −0,20 si un mot de presse non ambigu est présent (presse spécialisée : « autojournal »)
4. Sans mot de presse ni de diffusion, il faut au moins deux signaux de contexte (pays + éditorial…), ou un
   article + un pays, gentilé, portée ou mot éditorial avec un nom entièrement expliqué (« le parisien »,
   « la france ») ; la valeur est alors plafonnée à 0,55 (moyenne au plus). Lieu seul : jamais.
5. Force : forte ≥ 0,75 ; moyenne ≥ 0,50 ; faible ≥ 0,25 ; en dessous : « absent ».

Branche ML (`modele_ml.json`, produit par scripts/b02_analyse/ml.py, carte : MODELE_ML.md) : n-grammes de
caractères TF-IDF + régression logistique, recalculés ici en Python pur (pas de scikit-learn à l'inférence).
Elle sert de candidat supplémentaire (union) ; elle ne modifie pas la valeur déterministe. Option EXPLICITE :
charger_ressources(ml=False), contexte["b02_ml"] = False ou EIDOLON_B02_ML=0 ; un modèle demandé mais absent est
une erreur. Ressources absentes ou différentes de l'évaluation : jamais silencieuses (avertissement, drapeau
`ressources_incompletes`, versions dans `details`).

Révision d'intégration (2026-12-03) : seuls le chargement, le contexte et les avertissements changent ; le moteur
est celui du gel 2e0dea8d… (résultats identiques sur 6,9 millions de noms : scripts/80_b02_verifier_identite.py).

Convention de `valeur` (fixée a priori, non calibrée) : voir ci-dessus ; union avec le ML : si seul le ML
retient le nom, valeur = 0,25 + 0,24 × (score_ml − seuil) / (1 − seuil), force « faible » ;
un nom à vocabulaire commercial n'est jamais retenu par le ML seul.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import warnings
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import idna

from cppap_lib.geo import compact
from cppap_lib.normalize import folded_title
from cppap_lib.psl import PublicSuffixList

NOM = "commune_presse"          # identifiant conservé pour la compatibilité (contrat, score, interface)
VERSION = "b02-0.2.0"
RESSOURCES = Path(__file__).resolve().parent / "b02_ressources"
DISCLAIMER = "Caractère médiatique du nom, pas une preuve : de vrais médias ont ce type de nom."

# ---------------------------------------------------------------- poids (a priori, documentés pour B06)
POIDS = {"presse": 0.55, "presse_ambigu": 0.30, "presse_ambigu_contexte": 0.40, "presse_seconde": 0.10,
         "diffusion": 0.45, "diffusion_courte": 0.35,
         "lieu": 0.25, "lieu_faible": 0.10, "lieu_stoplist": 0.05,
         "pays": 0.25, "gentile": 0.25, "portee": 0.20, "editorial": 0.15, "editorial_plafond": 0.25,
         "numero": 0.10, "article": 0.10, "connecteur": 0.05, "contexte_plafond": 0.45,
         "couverture_bonus": 0.10, "couverture_malus": 0.75, "commerce": -0.40, "commerce_plafond": -0.60,
         "sans_presse_plafond": 0.55, "ambigu_plafond": 0.70}
SEUILS_FORCE = (("forte", 0.75), ("moyenne", 0.50), ("faible", 0.25))
MIN_LIEU = 4
MIN_LIEU_FORT = 6
MIN_ORPHELIN = 5                 # fragment inconnu < 5 lettres accolé à un mot = coupure douteuse
MAX_TOKEN = 30
MOTS_OUTILS = frozenset("""le la les l de du des d et en au aux sur un une the of and der die das dem den
                           il lo gli el los las del da do dos""".split())
ARTICLES = frozenset("le la les l the il lo el der die das".split())
CONNECTEURS = frozenset("de du des d of da del do dos".split())
VOYELLES_H = frozenset("aeiouyh")
CATS_MEDIA = {"presse", "diffusion"}
CATS_CONTEXTE = {"pays", "gentile", "portee", "editorial"}
# coûts de segmentation (plus petit = préféré)
COUT = {"vocab": 1.0, "lieu": 1.1, "lieu_court": 1.6, "outil": 0.6, "outil_1": 0.95, "mot": 1.5, "mot_3": 1.8,
        "inconnu": 1.0, "nombre": 0.5}

RESULT_FIELDS = ["entree", "nom_hote", "domaine_enregistrable", "label", "label_compact", "statut", "raison",
                 "force", "valeur", "valeur_deterministe", "motif", "segmentation", "signaux", "drapeaux",
                 "couverture", "termes_presse", "lieux", "score_ml", "retenu_ml", "explication", "version"]


@dataclass
class Ressources:
    vocab: dict                      # terme → (catégorie, ambigu, sources)
    geo: dict                        # variante → (geo_ids, geo_types, n_entités)
    stoplist: frozenset
    mots: frozenset                  # dictionnaires de segmentation (peut être vide)
    psl: PublicSuffixList
    ancre: re.Pattern                # préfiltre : au moins un terme médiatique ou de contexte en sous-chaîne
    versions: dict = field(default_factory=dict)
    ml: dict | None = None           # modèle n-grammes (None : branche ML désactivée explicitement)
    max_len: int = MAX_TOKEN
    avertissements: list = field(default_factory=list)   # ressources absentes : signalées, jamais silencieuses


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def charger_lexique(path: Path) -> dict:
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["terme"]] = (r["categorie"], r["ambigu"] == "1", r["source"])
    return out


DICTIONNAIRES = {  # mêmes fichiers que B01 (S3 reference/wordlists ; web2 reconstruit par recuperer_ressources_b01.py)
    "dict_fr": ("lexique383", "mots_courants_fr.txt"),
    "dict_en": ("web2", "words.txt"),
}
SHA_DICTIONNAIRES = {  # configuration de l'évaluation B01 v0.3.0 ET B02 v0.2.0 (MANIFEST S3 reference/wordlists)
    "dict_fr": "481dd8eba9fb159fce182b2a410cd58d5ba1f0bdb7be7b570db87fd6af9a1313",
    "dict_en": "be41ad97963bf8dabedd5871d5d691596175269d540956b0f9965a885c2bbab9",
}
VARIABLE_ML = "EIDOLON_B02_ML"   # « 0 » : branche ML désactivée (option explicite, pour la chaîne T02)
ML_PAR_DEFAUT = True             # MVP : branche ML active. Variante « modèle non publié » : False (voir MODELE_ML.md)
MODELE_LOCAL = ("data", "reference", "b02", "modele_ml.json")   # modèle hors Git, non publié (racine du dépôt)
VARIABLE_STRICTE = "EIDOLON_RESSOURCES_STRICTES"   # « 1 » : dictionnaire absent ou différent → exception (comme B01)


class RessourcesNonConformesB02(RuntimeError):
    """Mode strict, si eidolon.reference.dictionnaires n'est pas disponible (lab, ou avant la fusion du correctif B01)."""


def _controle_partage(racine: Path, strict: bool | None):
    """Mécanisme partagé avec B01 (src/eidolon/reference/dictionnaires.py, PR fix/b01-dictionnaires) : mêmes chemins,
    mêmes empreintes, même mode strict. Renvoie None si le module partagé n'est pas encore là (repli local équivalent)."""
    try:
        from eidolon.reference.dictionnaires import controler
    except ImportError:
        return None
    return controler(racine, strict=strict, indice="B02")


def _ml_demande(ml) -> tuple[bool | Path, str | None]:
    """None → EIDOLON_B02_ML s'il est défini (« 1 » active, « 0 » désactive), sinon ML_PAR_DEFAUT."""
    env = os.environ.get(VARIABLE_ML, "").strip().lower()
    if ml is None:
        if env in ("1", "oui", "true", "on"):
            ml = True
        elif not env and ML_PAR_DEFAUT is False:
            return False, "désactivé (par défaut : modèle non publié ; EIDOLON_B02_ML=1 pour un modèle local)"
        else:
            ml = True
    if ml is True and env in ("0", "non", "false", "off"):
        return False, f"désactivé ({VARIABLE_ML}=0)"
    if ml is False:
        return False, "désactivé (option ml=False)"
    return ml, None


def charger_ressources(racine: Path, *, lexique: Path | None = None, dictionnaires: bool = True,
                       ml: bool | Path | None = None, geo_variants: Path | None = None, psl_path: Path | None = None,
                       strict: bool | None = None) -> Ressources:
    """Charge une fois par processus (~1 à 2 s). `racine` contient data/ (lab ou dépôt).

    Données : data/processed/cog/2026/geo_variants.parquet, data/reference/psl/<version>/public_suffix_list.dat ;
    dictionnaires (partagés avec B01) : data/reference/wordlists/{lexique383/mots_courants_fr.txt, web2/words.txt}.
    - `dictionnaires=True` : un dictionnaire absent n'arrête pas l'indice, mais il est SIGNALÉ : RuntimeWarning,
      `avertissements`, drapeau `ressources_incompletes` sur chaque résultat, `absent` dans les versions.
      `dictionnaires=False` : désactivation explicite (notée dans les versions, sans avertissement).
      Mode strict (`strict=True` ou EIDOLON_RESSOURCES_STRICTES=1) : exception au lieu de l'avertissement. Le contrôle
      passe par eidolon.reference.dictionnaires.controler (partagé avec B01) quand il existe.
    - `ml=None` (défaut) : ML_PAR_DEFAUT. `ml=True` : modèle `b02_ressources/modele_ml.json` (Git), sinon
      `data/reference/b02/modele_ml.json` (local, non publié) ; s'il manque, c'est une ERREUR, pas un repli ;
      `ml=<chemin>` : autre modèle ; `ml=False` ou variable d'environnement EIDOLON_B02_ML=0 : règles seules."""
    import pandas as pd
    racine = Path(racine)
    lex_path = Path(lexique) if lexique else RESSOURCES / "lexique_media.csv"
    vocab = charger_lexique(lex_path)
    gv_path = geo_variants or racine / "data" / "processed" / "cog" / "2026" / "geo_variants.parquet"
    gv = pd.read_parquet(gv_path)
    gv = gv[~gv["hyphenated"] & (gv["variant_len"] >= MIN_LIEU)]
    geo = {r.variant: (tuple(r.geo_ids), tuple(r.geo_types), int(r.n_entities)) for r in gv.itertuples()}
    stop_path = RESSOURCES / "geo_stoplist_a04_v1.csv"
    with open(stop_path, encoding="utf-8") as f:
        stop = frozenset(compact(folded_title(r["item"])) for r in csv.DictReader(f))
    mots: set[str] = set()
    avert: list[str] = []
    versions = {"indice": VERSION, "lexique": f"{lex_path.name}@{_sha(lex_path)}", "stoplist": f"A04-v1@{_sha(stop_path)}",
                "geo": str(gv["geo_version"].iloc[0])}
    wl = racine / "data" / "reference" / "wordlists"
    for cle, (dossier, fichier) in DICTIONNAIRES.items():
        f = wl / dossier / fichier
        if not dictionnaires:
            versions[cle] = "désactivé (option dictionnaires=False)"
        elif not f.exists():
            versions[cle] = "absent"
            avert.append(f"B02 sans dictionnaire {dossier} ({f.relative_to(racine) if f.is_relative_to(racine) else f} "
                         "absent : make donnees) : segmentation moins fiable, résultats différents de l'évaluation")
        else:
            if hashlib.sha256(f.read_bytes()).hexdigest() != SHA_DICTIONNAIRES[cle]:
                avert.append(f"B02 : dictionnaire {dossier} différent de la version évaluée (SHA-256) : résultats "
                             "différents de l'évaluation ; vérifier avec recuperer_ressources_b01.py --verifier")
            if cle == "dict_fr":
                mots |= {w for w in f.read_text(encoding="utf-8").split() if len(w) >= 3}
                versions[cle] = f"lexique383@{_sha(f)}"
            else:
                mots |= {c for w in f.read_text(encoding="utf-8", errors="replace").split()
                         if len(c := compact(folded_title(w))) >= 4}
                versions[cle] = f"web2@{_sha(f)}"
    if avert:
        partage = _controle_partage(racine, strict)   # avertit ou lève (mode strict), comme B01
        if partage is None:
            est_strict = (os.environ.get(VARIABLE_STRICTE, "").strip() not in ("", "0")) if strict is None else strict
            if est_strict:
                raise RessourcesNonConformesB02(" ; ".join(avert))
            for a in avert:
                warnings.warn(a, RuntimeWarning, stacklevel=2)
    psl_file = psl_path or sorted((racine / "data" / "reference" / "psl").iterdir())[-1] / "public_suffix_list.dat"
    ancres = sorted((t for t, (c, _, _) in vocab.items() if c in CATS_MEDIA | CATS_CONTEXTE and len(t) >= 2),
                    key=len, reverse=True)
    modele = None
    ml, raison_off = _ml_demande(ml)
    if ml is False:
        versions["ml"] = raison_off
    else:
        if isinstance(ml, (str, Path)):
            mp = Path(ml)
        else:
            mp = RESSOURCES / "modele_ml.json"
            if not mp.exists() and racine.joinpath(*MODELE_LOCAL).exists():
                mp = racine.joinpath(*MODELE_LOCAL)
        if not mp.exists():
            raise FileNotFoundError(f"B02 : modèle n-grammes introuvable ({mp}). Passer ml=False (ou {VARIABLE_ML}=0) "
                                    "pour les règles seules : la désactivation doit être explicite.")
        modele = json.loads(mp.read_text(encoding="utf-8"))
        modele["_vocab"] = {g: i for i, g in enumerate(modele["ngrammes"])}
        versions["ml"] = f"{modele['version']}@{_sha(mp)}"
    return Ressources(vocab=vocab, geo=geo, stoplist=stop, mots=frozenset(mots), psl=PublicSuffixList(psl_file),
                      ancre=re.compile("|".join(map(re.escape, ancres))), versions=versions, ml=modele,
                      avertissements=avert)


@lru_cache(maxsize=1)
def ressources_par_defaut() -> Ressources:
    """Ressources chargées une fois par processus depuis la racine du dépôt (eidolon.config.RACINE) ou du lab.
    Utilisées quand le contexte ne fournit pas `contexte["b02"]` (chaîne T02 actuelle)."""
    try:
        from eidolon.config import RACINE as racine
    except ImportError:
        racine = Path(__file__).resolve().parents[2]
    return charger_ressources(racine)


# ---------------------------------------------------------------- normalisation
def normaliser(entree: str, psl: PublicSuffixList) -> dict:
    """→ {hote, domaine_enregistrable, label, segments} ou {erreur: 'entree_invalide'|'entree_manquante'}."""
    h = (entree or "").strip().lower().rstrip(".")
    if "://" in h:
        h = h.split("://", 1)[1]
    h = h.split("/", 1)[0].split(":", 1)[0].removeprefix("*.")
    if not h or "." not in h:
        return {"erreur": "entree_manquante", "hote": h}
    try:
        a = idna.encode(h, uts46=True).decode("ascii")
    except (idna.IDNAError, UnicodeError):
        return {"erreur": "entree_invalide", "hote": h}
    rd = psl.registrable_domain(a)
    suffix, section = psl.public_suffix(a)
    if not rd or section is None:
        return {"erreur": "entree_manquante", "hote": a}
    label = rd[: -(len(suffix) + 1)]
    try:
        label_u = idna.decode(label) if "xn--" in label else label
    except (idna.IDNAError, UnicodeError):
        return {"erreur": "entree_invalide", "hote": a}
    segs = []
    for part in label_u.split("-"):
        c = compact(folded_title(part))
        segs += [x for x in re.split(r"(\d+)", c) if x]
    return {"hote": a, "domaine_enregistrable": rd, "label": label, "segments": segs,
            "segments_tirets": [compact(folded_title(p)) for p in label_u.split("-") if compact(folded_title(p))]}


# ---------------------------------------------------------------- segmentation
def _type_token(t: str, res: Ressources) -> tuple[str, float] | None:
    if t in res.vocab:
        return ("mot", COUT["vocab"]) if res.vocab[t][0] == "neutre" else ("vocab", COUT["vocab"])
    if t in MOTS_OUTILS:
        return "outil", COUT["outil_1"] if len(t) == 1 else COUT["outil"]
    if t in res.geo:
        return "lieu", COUT["lieu_court"] if len(t) <= 5 else COUT["lieu"]
    if t in res.mots:
        return "mot", COUT["mot_3"] if len(t) == 3 else COUT["mot"]
    return None


def segmenter(seg: str, res: Ressources) -> list[tuple[str, str]]:
    """Programmation dynamique : découpage de coût minimal. Retourne [(token, type)] ; les lettres non
    reconnues consécutives sont regroupées en un token « inconnu »."""
    if seg.isdigit():
        return [(seg, "nombre")]
    n = len(seg)
    best = [math.inf] * (n + 1)
    back: list = [None] * (n + 1)
    best[0] = 0.0
    for i in range(n):
        if best[i] == math.inf:
            continue
        # une lettre inconnue
        c = best[i] + COUT["inconnu"]
        if c < best[i + 1]:
            best[i + 1], back[i + 1] = c, (i, "inconnu")
        for j in range(min(n, i + res.max_len), i, -1):
            ty = _type_token(seg[i:j], res)
            if ty and j - i == 1 and ty[0] == "outil" and n > 1 and (j == n or seg[j] not in VOYELLES_H):
                ty = None   # « l », « d » élidés seulement devant une voyelle ou un h (l'echo, d'info)
            if ty and best[i] + ty[1] < best[j]:
                best[j], back[j] = best[i] + ty[1], (i, ty[0])
    toks, j = [], n
    while j > 0:
        i, ty = back[j]
        toks.append((seg[i:j], ty))
        j = i
    toks.reverse()
    out: list[tuple[str, str]] = []
    for t, ty in toks:  # regroupe les lettres inconnues
        if ty == "inconnu" and out and out[-1][1] == "inconnu":
            out[-1] = (out[-1][0] + t, "inconnu")
        else:
            out.append((t, ty))
    return out


# ---------------------------------------------------------------- signaux
def _parties(segments: list[str], segments_tirets: list[str] | None) -> list[int]:
    """Indice de la partie (entre tirets) de chaque segment (les chiffres découpent les segments)."""
    if not segments_tirets:
        return list(range(len(segments)))
    out, pi, reste = [], 0, segments_tirets[0] if segments_tirets else ""
    for s in segments:
        while not reste.startswith(s) and pi + 1 < len(segments_tirets):
            pi += 1
            reste = segments_tirets[pi]
        out.append(pi)
        reste = reste[len(s):]
        if not reste and pi + 1 < len(segments_tirets):
            pi += 1
            reste = segments_tirets[pi]
    return out


def _douteux(tokens: list, k: int) -> bool:
    """Coupure douteuse :
    - un voisin immédiat, dans le même segment, est un fragment inconnu de moins de MIN_ORPHELIN lettres
      (« revue|ch|arles », « assu|rance ») ;
    - ou tous ses voisins du même segment sont « faibles » (fragment inconnu court ou mot de dictionnaire de
      4 lettres au plus : « media|cion »), et il en a au moins un."""
    voisins = [tokens[v] for v in (k - 1, k + 1) if 0 <= v < len(tokens) and tokens[v]["seg"] == tokens[k]["seg"]]
    if any(v["type"] == "inconnu" and len(v["t"]) < MIN_ORPHELIN for v in voisins):
        return True
    faibles = [v for v in voisins if (v["type"] == "inconnu" and len(v["t"]) < MIN_ORPHELIN)
               or (v["type"] == "mot" and len(v["t"]) <= 4)]
    return bool(voisins) and len(faibles) == len(voisins)


def _force(v: float) -> str | None:
    for nom, s in SEUILS_FORCE:
        if v >= s:
            return nom
    return None


def analyser_segments(segments: list[str], res: Ressources, segments_tirets: list[str] | None = None) -> dict:
    """Cœur déterministe sur une liste de segments repliés. Retourne valeur, signaux, drapeaux, couverture…"""
    tokens = []
    parts = _parties(segments, segments_tirets)
    for si, seg in enumerate(segments):
        for t, ty in segmenter(seg, res):
            cat = res.vocab[t][0] if ty == "vocab" else ty
            tokens.append({"t": t, "type": ty, "cat": cat, "seg": si, "part": parts[si],
                           "ambigu": res.vocab[t][1] if ty == "vocab" else False})
    total = sum(len(t["t"]) for t in tokens) or 1
    signaux, drapeaux = [], []
    expl_media = {"presse", "diffusion", "pays", "gentile", "portee", "editorial", "numero", "lieu", "outil", "nombre"}

    # --- mots de presse et de diffusion
    tout_media = all(t["cat"] in expl_media for t in tokens)
    presses = []
    for k, tk in enumerate(tokens):
        if tk["cat"] not in CATS_MEDIA:
            continue
        if _douteux(tokens, k):
            drapeaux.append(f"coupure_douteuse:{tk['t']}")
            continue
        court = tk["cat"] == "diffusion" and len(tk["t"]) <= 4
        if court:
            # tv, fm, tele : segment entier (entre tirets), ou précédé dans la même partie d'un vrai mot
            # (vocabulaire, lieu, mot ≥ 5 lettres, fragment inconnu ≥ 5) : « france tv », « soccer live tv »
            g = tokens[k - 1] if k > 0 and tokens[k - 1]["part"] == tk["part"] else None
            entier = segments_tirets is not None and tk["t"] in segments_tirets
            mot_avant = g is not None and (g["type"] in ("vocab", "lieu") or len(g["t"]) >= MIN_ORPHELIN)
            if not (entier or mot_avant or g is None):
                drapeaux.append(f"coupure_douteuse:{tk['t']}")
                continue
            w, quoi = POIDS["diffusion_courte"], "diffusion (court)"
        elif tk["cat"] == "diffusion":
            w, quoi = (POIDS["presse_ambigu_contexte"], "diffusion (ambigu, contexte médiatique)") if tk["ambigu"] and tout_media \
                else (POIDS["presse_ambigu"], "diffusion (ambigu)") if tk["ambigu"] else (POIDS["diffusion"], "diffusion")
        elif tk["ambigu"]:
            w, quoi = (POIDS["presse_ambigu_contexte"], "presse (ambigu, contexte médiatique)") if tout_media \
                else (POIDS["presse_ambigu"], "presse (ambigu)")
        else:
            w, quoi = POIDS["presse"], "presse"
        presses.append((w, tk, quoi))
    presses.sort(key=lambda x: -x[0])
    P = 0.0
    if presses:
        w, tk, quoi = presses[0]
        P = w
        signaux.append({"signal": quoi, "terme": tk["t"], "poids": w})
        autres = {p[1]["t"] for p in presses[1:]} - {tk["t"]}
        if autres:
            P += POIDS["presse_seconde"]
            signaux.append({"signal": "second terme de presse", "terme": sorted(autres)[0], "poids": POIDS["presse_seconde"]})

    # --- contexte : lieux, pays, gentilés, portée, éditorial, nombres
    C, contexte_cats = 0.0, set()
    lieux = []
    for k, tk in enumerate(tokens):
        if tk["type"] != "lieu" and not (tk["type"] == "vocab" and tk["t"] in res.geo and tk["cat"] not in CATS_MEDIA):
            continue
        t = tk["t"]
        if t not in res.geo or _douteux(tokens, k):
            if t in res.geo:
                drapeaux.append(f"coupure_douteuse:{t}")
            continue
        ids, types, n_ent = res.geo[t]
        if tk["type"] == "vocab":     # un gentilé ou un pays qui est aussi une commune : traité comme pays/gentilé
            continue
        if t in res.stoplist:
            entier = segments_tirets is not None and t in segments_tirets
            if P > 0 and (entier or (k > 0 and tokens[k - 1]["t"] in CONNECTEURS)):
                lieux.append((POIDS["lieu_stoplist"], t, ids, types, "lieu ambigu (stoplist A04, en contexte de presse)"))
            else:
                drapeaux.append(f"stoplist_ignoree:{t}")
            continue
        dep_reg = set(types) <= {"departement", "region"}
        faible = (len(t) < MIN_LIEU_FORT or t in res.mots) and not dep_reg
        lieux.append((POIDS["lieu_faible"] if faible else POIDS["lieu"], t, ids, types,
                      "lieu (court ou mot courant)" if faible else ("département ou région" if dep_reg else "commune")))
    if lieux:
        lieux.sort(key=lambda x: -x[0])
        w, t, ids, types, quoi = lieux[0]
        C += w
        contexte_cats.add("lieu")
        if w >= POIDS["lieu"]:
            contexte_cats.add("lieu_fort")
        signaux.append({"signal": quoi, "terme": t, "poids": w, "geo_ids": list(ids[:3]), "n_entites": len(ids)})
    best_geo_like = max([POIDS[tk["cat"]] for tk in tokens if tk["cat"] in ("pays", "gentile")] or [0])
    if best_geo_like:
        tk = next(tk for tk in tokens if tk["cat"] in ("pays", "gentile") and POIDS[tk["cat"]] == best_geo_like)
        C += best_geo_like
        contexte_cats.add(tk["cat"])
        signaux.append({"signal": "pays" if tk["cat"] == "pays" else "gentilé", "terme": tk["t"], "poids": best_geo_like})
    port = [tk for tk in tokens if tk["cat"] == "portee"]
    if port:
        C += POIDS["portee"]
        contexte_cats.add("portee")
        signaux.append({"signal": "portée", "terme": port[0]["t"], "poids": POIDS["portee"]})
    edit = list(dict.fromkeys(tk["t"] for tk in tokens if tk["cat"] == "editorial"))
    if edit:
        w = min(POIDS["editorial"] * len(edit), POIDS["editorial_plafond"])
        C += w
        contexte_cats.add("editorial")
        signaux.append({"signal": "éditorial", "terme": "+".join(edit[:3]), "poids": round(w, 3)})
    nums = [tk for tk in tokens if tk["cat"] == "numero" or (tk["type"] == "nombre" and tk["t"] in res.vocab)]
    if nums and (P > 0 or contexte_cats):
        C += POIDS["numero"]
        signaux.append({"signal": "nombre de média", "terme": nums[0]["t"], "poids": POIDS["numero"]})

    # --- structure
    for k in range(len(tokens) - 1):
        a, b = tokens[k], tokens[k + 1]
        if a["t"] in ARTICLES and b["cat"] in CATS_MEDIA | {"pays", "gentile", "editorial", "portee"}:
            C += POIDS["article"]
            signaux.append({"signal": "article + mot médiatique", "terme": f"{a['t']} {b['t']}", "poids": POIDS["article"]})
            break
    for k in range(1, len(tokens) - 1):
        a, c, b = tokens[k - 1], tokens[k], tokens[k + 1]
        if a["cat"] in CATS_MEDIA and c["t"] in CONNECTEURS and (b["type"] == "lieu" or b["cat"] in ("pays", "gentile")):
            C += POIDS["connecteur"]
            signaux.append({"signal": "presse + connecteur + lieu", "terme": f"{a['t']} {c['t']} {b['t']}",
                            "poids": POIDS["connecteur"]})
            break
    C = min(C, POIDS["contexte_plafond"])

    # --- commerce
    com = list(dict.fromkeys(tk["t"] for tk in tokens if tk["cat"] == "commerce"))
    presse_nette = any(not p[1]["ambigu"] and not (p[1]["cat"] == "diffusion" and len(p[1]["t"]) <= 4) for p in presses)
    unite = POIDS["commerce"] / 2 if presse_nette else POIDS["commerce"]   # presse spécialisée : autojournal
    M = max(unite * len(com), POIDS["commerce_plafond"]) if com else 0.0
    if com:
        drapeaux.append("contexte_commercial")
        signaux.append({"signal": "vocabulaire commercial (pénalité)", "terme": "+".join(com[:3]), "poids": M})

    # --- couverture
    couverts = sum(len(t["t"]) for t in tokens if t["cat"] in expl_media)
    couverture = round(couverts / total, 3)

    # --- combinaison
    nb_contexte = len(contexte_cats & {"pays", "gentile", "portee", "editorial"}) + ("lieu_fort" in contexte_cats)
    a_article = any(s["signal"] == "article + mot médiatique" for s in signaux)
    contexte_ok = bool(contexte_cats & {"pays", "gentile", "portee", "editorial"}) and (
        nb_contexte >= 2 or (a_article and couverture >= 0.85))
    if P == 0 and not contexte_ok:
        raw = 0.0
        motif = "aucun" if not tokens or not (P or C) else "contexte_seul"
    else:
        raw = P + C + M
        if raw > 0 and couverture >= 0.85:
            raw += POIDS["couverture_bonus"]
            signaux.append({"signal": "nom entièrement expliqué", "terme": f"{couverture:.0%}", "poids": POIDS["couverture_bonus"]})
        elif couverture < 0.5:
            raw *= POIDS["couverture_malus"]
            drapeaux.append("nom_partiellement_explique")
        if P == 0:
            raw = min(raw, POIDS["sans_presse_plafond"])
            drapeaux.append("sans_mot_de_presse")
        elif all(p[1]["ambigu"] or p[1]["cat"] == "diffusion" and len(p[1]["t"]) <= 4 for p in presses):
            raw = min(raw, POIDS["ambigu_plafond"])   # « forte » exige un mot de presse non ambigu
            drapeaux.append("presse_ambigue_seulement")
        motif = ("presse+lieu" if P and "lieu" in contexte_cats else "presse+contexte" if P and contexte_cats
                 else "presse" if P else "contexte")
    valeur = round(min(max(raw, 0.0), 1.0), 3)
    return {"valeur": valeur, "force": _force(valeur), "motif": motif, "signaux": signaux,
            "drapeaux": sorted(set(drapeaux)), "couverture": couverture,
            "segmentation": " ".join(f"{t['t']}" + ("" if t["type"] in ("vocab", "lieu", "outil", "nombre") else
                                                     "?" if t["type"] == "inconnu" else "·") for t in tokens),
            "tokens": tokens,
            "termes_presse": [p[1]["t"] for p in presses], "lieux": [l[1] for l in lieux]}


# ---------------------------------------------------------------- ML (inférence Python pur)
def _ngrammes_char_wb(texte: str, nmin: int, nmax: int) -> list[str]:
    """Réplique exacte de sklearn TfidfVectorizer(analyzer='char_wb') (vérifié par test)."""
    out = []
    for w in texte.split():
        w = f" {w} "
        lw = len(w)
        for n in range(nmin, nmax + 1):
            off = 0
            out.append(w[off:off + n])
            while off + n < lw:
                off += 1
                out.append(w[off:off + n])
            if off == 0:
                break
    return out


def texte_ml(segments_tirets: list[str]) -> str:
    """Texte vu par le modèle : segments du label (tirets → espaces), chiffres conservés."""
    return " ".join(segments_tirets)


def score_ml(texte: str, m: dict) -> float:
    counts: dict[int, int] = {}
    voc = m["_vocab"]
    for g in _ngrammes_char_wb(texte, m["ngram_min"], m["ngram_max"]):
        i = voc.get(g)
        if i is not None:
            counts[i] = counts.get(i, 0) + 1
    if not counts:
        z = m["intercept"]
    else:
        idf, coef = m["idf"], m["coef"]
        vals = {i: ((1 + math.log(c)) if m.get("sublinear_tf") else c) * idf[i] for i, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vals.values())) or 1.0
        z = m["intercept"] + sum(v / norm * coef[i] for i, v in vals.items())
    return 1 / (1 + math.exp(-z))


# ---------------------------------------------------------------- évaluation d'un nom
def analyser(entree: str, res: Ressources, utiliser_ml: bool = True) -> dict:
    out = dict.fromkeys(RESULT_FIELDS)
    out.update(entree=entree, version=VERSION, signaux=[], drapeaux=[], termes_presse=[], lieux=[])
    n = normaliser(entree, res.psl)
    out["nom_hote"] = n.get("hote")
    if "erreur" in n:
        out.update(statut="non_calculé", raison=n["erreur"],
                   explication={"entree_invalide": "Nom illisible : encodage IDNA impossible.",
                                "entree_manquante": "Pas de domaine enregistrable : suffixe public inconnu."}[n["erreur"]])
        return out
    out.update(domaine_enregistrable=n["domaine_enregistrable"], label=n["label"], label_compact="".join(n["segments"]))
    compact_label = out["label_compact"]
    if res.ancre.search(compact_label):
        a = analyser_segments(n["segments"], res, n["segments_tirets"])
    else:  # préfiltre : aucun terme médiatique ni de contexte en sous-chaîne
        a = {"valeur": 0.0, "force": None, "motif": "aucun", "signaux": [], "drapeaux": [], "couverture": 0.0,
             "segmentation": None, "termes_presse": [], "lieux": []}
    out.update({k: a[k] for k in ("motif", "signaux", "drapeaux", "couverture", "segmentation", "termes_presse", "lieux")})
    if res.avertissements:   # ressource absente : visible sur chaque résultat, jamais silencieux
        out["drapeaux"] = sorted(set(out["drapeaux"]) | {"ressources_incompletes"})
    out["valeur_deterministe"] = a["valeur"]
    valeur, force = a["valeur"], a["force"]
    if utiliser_ml and res.ml is not None:
        s = round(score_ml(texte_ml(n["segments_tirets"]), res.ml), 4)
        out["score_ml"] = s
        seuil = res.ml["seuil"]
        out["retenu_ml"] = s >= seuil
        if s >= seuil and a["segmentation"] is None:   # préfiltre sauté : analyse complète pour le garde-fou commerce
            a = analyser_segments(n["segments"], res, n["segments_tirets"])
            out.update({k: a[k] for k in ("signaux", "drapeaux", "couverture", "segmentation")})
        if s >= seuil and force is None and "contexte_commercial" not in a["drapeaux"]:
            valeur = round(0.25 + 0.24 * (s - seuil) / max(1e-9, 1 - seuil), 3)   # reste « faible » (< 0,50)
            force = "faible"
            out["drapeaux"] = sorted(set(out["drapeaux"]) | {"ml_seul"})
            out["signaux"] = out["signaux"] + [{"signal": "modèle n-grammes (seul)", "terme": f"{s:.2f}", "poids": valeur}]
    if res.avertissements and "ressources_incompletes" not in out["drapeaux"]:
        out["drapeaux"] = sorted(set(out["drapeaux"]) | {"ressources_incompletes"})
    out["valeur"], out["force"] = valeur, force
    if force:
        out["statut"] = "calculé"
        lisibles = [f"{s['signal']} « {s['terme']} »" for s in out["signaux"] if s["poids"] > 0][:4]
        malus = [f"{s['signal']} « {s['terme']} »" for s in out["signaux"] if s["poids"] < 0]
        out["explication"] = (f"Nom à caractère médiatique ({force}, {valeur:.2f}) : " + ", ".join(lisibles)
                              + (f" ; à nuancer : {', '.join(malus)}" if malus else "") + f". {DISCLAIMER}")
    else:
        out["statut"] = "absent"
        tp = a["termes_presse"]
        out["explication"] = (f"Mot de presse « {tp[0]} », mais le nom n'a pas un caractère médiatique suffisant."
                              if tp else f"Lieu « {a['lieux'][0]} » seul, sans vocabulaire médiatique." if a["lieux"]
                              else "Aucun vocabulaire médiatique reconnu dans le nom.")
    return out


def analyser_noms(entrees, res: Ressources, utiliser_ml: bool = True) -> list[dict]:
    return [analyser(e, res, utiliser_ml) for e in entrees]


# ============================================================ adaptateur T01 (contrat 0.5.0)
RAISONS_CONTRAT = {"entree_invalide": "entrée_invalide", "entree_manquante": "entrée_manquante"}
DETAILS = ["domaine_enregistrable", "label", "motif", "segmentation", "signaux", "drapeaux", "couverture",
           "termes_presse", "lieux", "valeur_deterministe", "score_ml", "retenu_ml"]


def vers_evidence(r: dict, candidat, nom_hote: str, calcule_le: str, versions: dict):
    from eidolon.contract import Evidence, Force, Statut
    base = dict(id_evidence=f"ev:{NOM}:{VERSION}:{nom_hote}", id_candidat=candidat.id_candidat, nom_hote=nom_hote,
                indice=NOM, version_indice=VERSION, calcule_le=calcule_le, provenance=candidat.provenance)
    details = {k: r[k] for k in DETAILS if r.get(k) is not None}
    details["versions_ressources"] = versions
    if r["statut"] == "calculé":
        return Evidence(statut=Statut.CALCULE, force=r["force"], valeur=float(r["valeur"]),
                        explication=r["explication"], details=details, **base)
    if r["statut"] == "absent":
        return Evidence(statut=Statut.ABSENT, force=Force.AUCUNE, valeur=0.0, explication=r["explication"],
                        details=details, **base)
    return Evidence(statut=Statut.NON_CALCULE, raison=RAISONS_CONTRAT[r["raison"]], explication=r["explication"], **base)


def evaluer(candidat, nom_hote: str, ressources: Ressources, calcule_le: str, utiliser_ml: bool = True):
    if nom_hote not in candidat.noms_hote:
        raise ValueError(f"« {nom_hote} » n'est pas un nom d'hôte de {candidat.id_candidat}")
    versions = dict(ressources.versions)
    if not utiliser_ml and ressources.ml is not None:
        versions["ml"] = "désactivé (option b02_ml=False)"
    return vers_evidence(analyser(nom_hote, ressources, utiliser_ml), candidat, nom_hote, calcule_le, versions)


def ressources_du_contexte(contexte: dict) -> Ressources:
    """`contexte["b02"]` s'il existe ; sinon `contexte["ressources"]` s'il s'agit de ressources B02 ; sinon les
    ressources par défaut (chargées une fois). Les ressources v0 de cppap_lib, que la chaîne T02 passe encore sous
    « ressources », ne sont pas utilisées par B02 v0.2."""
    if isinstance(contexte.get("b02"), Ressources):
        return contexte["b02"]
    if isinstance(contexte.get("ressources"), Ressources):
        return contexte["ressources"]
    return ressources_par_defaut()


def evaluer_lot(candidats, contexte) -> list:
    """Convention indices/base.py. `contexte` : {"calcule_le": ISO UTC, "b02": charger_ressources(RACINE) (facultatif),
    "b02_ml": True (défaut) | False}. Une Evidence par nom d'hôte ; une erreur devient une Evidence « erreur ».
    Les ressources absentes sont ajoutées à `contexte["avertissements"]` (bilan de la chaîne) quand c'est une liste."""
    from eidolon.contract import Evidence, Statut
    quand = contexte["calcule_le"]
    ml = contexte.get("b02_ml", contexte.get("ml", True))
    try:
        res = ressources_du_contexte(contexte)
    except Exception as e:  # noqa: BLE001 — ressources impossibles à charger : chaque Evidence le dit
        res, erreur_chargement = None, e
    else:
        erreur_chargement = None
        if res.avertissements and isinstance(contexte.get("avertissements"), list):
            contexte["avertissements"].extend(a for a in res.avertissements if a not in contexte["avertissements"])
    out = []
    for c in candidats:
        for h in c.noms_hote:
            try:
                if erreur_chargement is not None:
                    raise erreur_chargement
                out.append(evaluer(c, h, res, quand, ml))
            except Exception as e:  # noqa: BLE001
                out.append(Evidence(id_evidence=f"ev:{NOM}:{VERSION}:{h}", id_candidat=c.id_candidat, nom_hote=h,
                                    indice=NOM, version_indice=VERSION, statut=Statut.ERREUR, calcule_le=quand,
                                    provenance=c.provenance, explication=f"Erreur B02 : {e}"[:200]))
    return out


if __name__ == "__main__":
    import sys
    racine = Path(__file__).resolve().parents[2]
    res = charger_ressources(racine)
    for d in sys.argv[1:]:
        r = analyser(d, res)
        print(json.dumps({k: r[k] for k in ("entree", "statut", "force", "valeur", "motif", "segmentation", "drapeaux",
                                            "score_ml", "explication")}, ensure_ascii=False))
