"""B05 : ressemblance visuelle. Le logo d'un média de référence retrouvé dans l'en-tête d'un site candidat.

Périmètre : HORS MVP. Documentation : docs/indice-visuel.md. Convention : indices/base.py.

Approche de Phishpedia (Lin et al., USENIX Security 2021) : repérer les zones de logo de la page, puis
comparer chacune aux logos de référence avec un modèle siamois. La vérification « ce domaine n'est pas celui de
la marque » de Phishpedia n'est pas reprise : B01 et la chaîne la font déjà (le site légitime est seulement
exclu de la comparaison).

Le site candidat est ouvert dans un navigateur isolé (Playwright, Chromium avec son bac à sable, rien
d'écrit sur le disque). Les zones de logo viennent du DOM (Phishpedia entraîne un détecteur Faster-RCNN ;
le DOM est gratuit et suffit ici) : images marquées « logo » et images de l'en-tête.

Le résultat vient du seul modèle siamois : chaque zone de logo devient un vecteur de 2048 dimensions
(ResNetV2 BiT-M-R50x1, poids de Phishpedia entraînés sur Logo2K+ puis sur 277 marques), comparé par similarité
cosinus à tous les logos de référence. valeur = la meilleure similarité (toutes zones, tous les logos de la
marque la plus proche), sans conversion ni combinaison, si elle atteint 0,87 (seuil du code de Phishpedia ;
0,83 dans l'article). Force : forte à partir de 0,95, moyenne à partir de 0,90, faible en dessous.
Seuils et réglages : visuel.toml (changer une valeur = changer la version).

Le modèle ne lit pas : deux logos-mots de même style se ressemblent quoi qu'ils disent (LE FIGARO et BLOCKCHAIN :
0,83). En cas de doute (entre le seuil et 0,95), un modèle de vision (JugeLogo, passerelle LLM de la sandbox) voit la
zone et le logo de référence : « ce logo ou une imitation ? » ; un « non » écarte la paire. Sans juge, l'OCR lit le nom écrit dans l'image d'une zone retenue entre le seuil et 0,95 ; s'il
nomme une autre marque, la paire est écartée (sauf copie exacte du fichier). Au-dessus de 0,95 : pas d'OCR. Le texte HTML de la page (alt, liens,
texte de l'en-tête) n'est pas lu : un autre indice s'en charge.

Confirmations, données à l'analyste mais sans effet sur la valeur : copie exacte d'un fichier (pHash du
favicon et des zones de logo) et nom de la marque lu dans le logo par l'OCR.

SIFT + RANSAC a été retiré (b05-0.4.0) : 28,5 % de marques bien identifiées dans Phishpedia (PhishZoo),
correspondances sans rapport dans nos essais, et 1,2 s par page contre 0,05 s pour le modèle siamois.
Tous les seuils sont posés a priori, à calibrer sur des paires construites avec les logos de référence.

Statuts : « calculé » si le modèle siamois reconnaît une marque ; « absent » si la page a été comparée sans
rien reconnaître ; « non_calculé » (entrée_manquante) si la banque de logos est vide, si les poids du modèle
siamois ou le navigateur manquent, ou si la page est injoignable, refuse l'accès ou est interdite par robots.txt.

Conformité (docs/conformite-cnil.md, F02) : aucune capture n'est conservée ni diffusée ; l'Evidence ne
garde que des nombres (similarités, distances) et le texte lu dans les logos. L'OCR Mistral envoie l'image
des zones de logo à un tiers : désactivé tant que ni VERTEX_PROJET (Vertex AI, région UE) ni MISTRAL_API_KEY
ne sont fournis, et à valider avec F02 avant usage réel.

    python -m eidolon.indices.visuel --telecharger-poids   # une fois : poids du modèle siamois (~190 Mo)

    from eidolon.indices import visuel
    ctx = visuel.construire_contexte()          # banque data/reference/logos/, modèle siamois, OCR si clé
    evidences = visuel.evaluer_lot(candidats, {"visuel": ctx, "calcule_le": "2026-12-03T10:00:00Z"})
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import re
import unicodedata
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from eidolon import config
from eidolon.contract import Candidate, Evidence, Force, Raison, Statut
from eidolon.indices.contenu import _adresse_publique   # même garde que B04 : jamais d'adresse interne

NOM = "visuel"
CONFIG = Path(__file__).with_name("visuel.toml")      # seuils et réglages : version, siamois, ocr, phash, capture


def charger_config(chemin: str | Path = CONFIG) -> dict:
    """Lit visuel.toml et vérifie sa cohérence ; erreur explicite sinon."""
    import tomllib
    with open(chemin, "rb") as f:
        cfg = tomllib.load(f)
    s, o, h, c = cfg["siamois"], cfg["ocr"], cfg["phash"], cfg["capture"]
    if not -1 <= s["seuil"] <= s["force_moyenne"] <= s["force_forte"] <= 1:
        raise ValueError("siamois : il faut -1 ≤ seuil ≤ force_moyenne ≤ force_forte ≤ 1")
    if not 0 <= s["fond_sombre_max"] <= 255 or not isinstance(s["negatif_fond_sombre"], bool):
        raise ValueError("siamois : fond_sombre_max dans [0, 255], negatif_fond_sombre vrai ou faux")
    if not s["seuil"] <= o["sans_ocr_au_dessus"] <= 1:
        raise ValueError("ocr.sans_ocr_au_dessus doit être entre siamois.seuil et 1")
    if not 0 <= o["ressemblance_nom"] <= 100:
        raise ValueError("ocr.ressemblance_nom doit être dans [0, 100]")
    if not (0 <= h["favicon_max"] <= 64 and 0 <= h["logo_max"] <= 64):
        raise ValueError("phash : distances dans [0, 64]")
    if not (0 < c["largeur_max"] <= 1 and c["zones_max"] >= 1 and c["cote_min_px"] >= 0
            and c["timeout_ms"] > 0 and c["attente_reseau_ms"] >= 0 and c.get("paralleles", 1) >= 1):
        raise ValueError("capture : réglages hors limites")
    return cfg


CFG = charger_config()
VERSION = CFG["version"]

LOGOS = config.DATA / "reference" / "logos"   # livraisons A09 (make logos), ou un dossier par domaine
REFERENCES_CSV = Path(__file__).resolve().parents[1] / "reference"  # noms des médias (institutions, médias étrangers)
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".bmp"}

# ---- modèle siamois de Phishpedia (code CC0 ; poids sans licence déclarée, à vérifier avant diffusion)
POIDS_SIAMOIS = config.DATA / "modeles" / "phishpedia" / "resnetv2_rgb_new.pth.tar"
# Les poids officiels sont sur Google Drive (souvent bloqué par le quota) ; copie Hugging Face de code-philia
# (laboratoire du premier auteur), vérifiée par son empreinte : chargement strict de toutes les couches.
URL_POIDS = "https://huggingface.co/code-philia/Phishpedia/resolve/main/siamese_pedia/resnetv2_rgb_new.pth.tar"
SHA256_POIDS = "358040750456f62175e33df2d630286769f2e4ca9d08d356dbafa1ed782010ec"
CLASSES_SIAMOIS = 277         # taille de la tête à l'entraînement ; inutilisée pour l'empreinte
TAILLE_SIAMOIS = 128          # côté de l'image donnée au modèle (Phishpedia : 128)

# ---- seuils et réglages : visuel.toml (a priori, à calibrer ; docs/indice-visuel.md)
SEUIL_SIAMOIS = CFG["siamois"]["seuil"]
FORCE_FORTE, FORCE_MOYENNE = CFG["siamois"]["force_forte"], CFG["siamois"]["force_moyenne"]
NEGATIF_FOND_SOMBRE, FOND_SOMBRE_MAX = CFG["siamois"]["negatif_fond_sombre"], CFG["siamois"]["fond_sombre_max"]
SANS_OCR_AU_DESSUS = CFG["ocr"]["sans_ocr_au_dessus"]
RESSEMBLANCE_NOM = CFG["ocr"]["ressemblance_nom"]
MODELE_OPENROUTER = CFG["ocr"].get("modele_openrouter", "mistralai/mistral-small-2603")
MODELE_JUGE = CFG.get("juge", {}).get("modele", "claude-haiku-5-5")
MAX_TOKENS_JUGE = CFG.get("juge", {}).get("max_tokens", 1000)
VERIFICATIONS_MAX = CFG.get("juge", {}).get("verifications_max", 3)   # paires vérifiées par page, en tête d'abord
JUGE_STRICT = CFG.get("juge", {}).get("strict", False)   # confirmation exigée (voir comparer)
AGENT_API = "eidolon-b05"        # en-tête User-Agent des appels d'API (la passerelle refuse « Python-urllib »)
PHASH_MAX, PHASH_MAX_FAVICON = CFG["phash"]["logo_max"], CFG["phash"]["favicon_max"]
UNIFORME_MAX = CFG.get("images", {}).get("uniforme_ecart_type_max", 4.0)
CONVERSION = f"rgb-contraste-u{UNIFORME_MAX:g}"   # dans la signature du cache : changer vers_rgb ou le seuil recalcule
TIMEOUT_MS, ATTENTE_RESEAU_MS = CFG["capture"]["timeout_ms"], CFG["capture"]["attente_reseau_ms"]
ATTENTE_LOGO = CFG["capture"].get("attente_logo", True)   # capture dès que le logo est affiché
CAPTURES_PARALLELES = CFG["capture"].get("paralleles", 1)   # navigateurs en même temps (_captures_paralleles)
REGLAGES_ZONES = {k: CFG["capture"][k] for k in ("zones_max", "largeur_max", "cote_min_px")}   # pour le JS

AGENT = "eidolon-recherche/0.1 (veille anti-usurpation de medias)"


# ============================================================ images

def vers_rgb(image) -> np.ndarray:
    """bytes (PNG, JPEG, ICO…), image PIL ou tableau (gris, RGB, RGBA) → RGB uint8.
    La transparence est posée sur du blanc, sauf si le blanc efface l'image (logo blanc sur fond transparent,
    lyonmag.com) : elle est alors posée sur du noir. D'un .ico on garde la plus grande taille."""
    from PIL import Image
    if isinstance(image, (bytes, bytearray)):
        image = Image.open(io.BytesIO(image))
        if image.format == "ICO":
            image = image.ico.getimage(max(image.ico.sizes()))
    if isinstance(image, np.ndarray):
        image = Image.fromarray(image)
    image = image.convert("RGBA")
    sur_blanc = np.asarray(Image.alpha_composite(Image.new("RGBA", image.size, (255,) * 4), image).convert("RGB"))
    if not uniforme(sur_blanc):
        return sur_blanc
    sur_noir = np.asarray(Image.alpha_composite(Image.new("RGBA", image.size, (0, 0, 0, 255)), image).convert("RGB"))
    return sur_blanc if uniforme(sur_noir) else sur_noir


def uniforme(rgb: np.ndarray) -> bool:
    """Image sans forme (aplat, zone vide) : rien à reconnaître, et elle « ressemble » à tout autre aplat."""
    a = np.asarray(rgb, dtype=np.float32)
    lum = a[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32) if a.ndim == 3 else a
    return lum.size == 0 or float(lum.std()) <= UNIFORME_MAX


def vers_gris(image) -> np.ndarray:
    from PIL import Image
    return np.asarray(Image.fromarray(vers_rgb(image)).convert("L"))


def phash(gris: np.ndarray) -> int:
    """Empreinte perceptuelle : DCT 32×32, les 8×8 basses fréquences comparées à leur médiane → 64 bits."""
    from PIL import Image
    petit = np.asarray(Image.fromarray(gris).resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64)
    n = np.arange(32)
    dct = np.cos(np.pi * (2 * n[None, :] + 1) * n[:, None] / 64)   # matrice de la DCT-II
    basses = (dct @ petit @ dct.T)[:8, :8].ravel()
    bits = basses > np.median(basses[1:])                          # la composante continue est écartée
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


# ============================================================ modèle siamois (Phishpedia)

def preparer_siamois(image, taille: int = TAILLE_SIAMOIS) -> np.ndarray:
    """Prétraitement de Phishpedia (logo_matching.get_embedding) : RGB, marges blanches pour rendre l'image
    carrée sans la déformer, 128×128, valeurs ramenées dans [-1, 1]. Renvoie un tableau 3×128×128."""
    from PIL import Image, ImageOps
    im = Image.fromarray(vers_rgb(image))
    m = max(im.size)
    dx, dy = (m - im.size[0]) // 2, (m - im.size[1]) // 2
    im = ImageOps.expand(im, (dx, dy, dx, dy), fill=(255, 255, 255))
    im = im.resize((taille, taille), Image.Resampling.BICUBIC)
    x = np.asarray(im, dtype=np.float32) / 255.0
    return ((x - 0.5) / 0.5).transpose(2, 0, 1)


def empreinte_fichier(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


class EncodeurSiamois:
    """Logo → vecteur unitaire de 2048 dimensions (ResNetV2 BiT-M-R50x1, poids de Phishpedia).

    Les poids sont chargés sans exécuter de code (torch.load(weights_only=True)) et vérifiés par leur
    empreinte SHA-256. Deux logos de la même marque ont une similarité cosinus (produit scalaire) élevée.
    """

    def __init__(self, poids: Path = POIDS_SIAMOIS, sha256: str | None = SHA256_POIDS):
        import torch
        from eidolon.indices._bit_resnetv2 import bit_m_r50x1
        poids = Path(poids)
        if sha256 and empreinte_fichier(poids) != sha256:
            raise ValueError(f"{poids} : empreinte SHA-256 inattendue (fichier corrompu ou autre version)")
        brut = torch.load(poids, map_location="cpu", weights_only=True)
        brut = brut.get("model", brut)
        etat = {(k.split("module.", 1)[1] if "module." in k else k): v for k, v in brut.items()}
        self.modele = bit_m_r50x1(head_size=CLASSES_SIAMOIS)
        self.modele.load_state_dict(etat)            # strict : toutes les couches doivent correspondre
        self.modele.eval()
        self.nom = f"phishpedia-resnetv2-rgb:{(sha256 or 'non-vérifié')[:12]}"

    def encoder(self, images: list, lot: int = 32) -> np.ndarray:
        import torch
        if not images:
            return np.zeros((0, 2048), dtype=np.float32)
        sorties = []
        with torch.no_grad():
            for i in range(0, len(images), lot):
                x = torch.from_numpy(np.stack([preparer_siamois(im) for im in images[i:i + lot]]))
                v = self.modele.features(x)
                sorties.append(torch.nn.functional.normalize(v, p=2, dim=1).numpy())
        return np.concatenate(sorties)


def telecharger_poids(dest: Path = POIDS_SIAMOIS, url: str = URL_POIDS, sha256: str = SHA256_POIDS) -> Path:
    """Télécharge les poids du modèle siamois dans data/ (jamais versionné) et vérifie leur empreinte."""
    dest = Path(dest)
    if dest.exists() and empreinte_fichier(dest) == sha256:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    partiel = dest.with_suffix(dest.suffix + ".partiel")
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=60) as r, open(partiel, "wb") as f:
        for bloc in iter(lambda: r.read(1 << 20), b""):
            f.write(bloc)
    if empreinte_fichier(partiel) != sha256:
        partiel.unlink()
        raise ValueError(f"{url} : empreinte SHA-256 inattendue, fichier supprimé")
    partiel.replace(dest)
    return dest


# ============================================================ banque de logos de référence

@dataclass
class LogoRef:
    domaine: str
    nom: str
    fichier: str
    favicon: bool
    phash: int
    vecteur: np.ndarray | None = None  # empreinte du modèle siamois (2048, unitaire)
    legitimes: tuple[str, ...] = ()    # autres domaines où ce logo est légitime (logo de groupe, A09)


def logo_ref(domaine: str, nom: str, image, fichier: str = "", favicon: bool = False,
             encodeur: EncodeurSiamois | None = None) -> LogoRef:
    rgb = vers_rgb(image)
    if uniforme(rgb):   # aplat même sur fond noir : rien à reconnaître, ignoré au chargement de la banque
        raise ValueError(f"logo de référence uniforme : {fichier or domaine}")
    vecteur = None
    if not favicon and encodeur is not None:     # un favicon de 16 px : pHash seulement
        vecteur = encodeur.encoder([rgb])[0]
    return LogoRef(domaine, nom, fichier, favicon, phash(vers_gris(rgb)), vecteur)


def noms_des_references(dossier: Path = REFERENCES_CSV) -> dict[str, str]:
    """domaine → nom, depuis les référentiels versionnés (institutions A05, médias étrangers A06)."""
    noms = {}
    for p in sorted(dossier.glob("*.csv")):
        with p.open(encoding="utf-8") as f:
            for ligne in csv.DictReader(f):
                if ligne.get("domaine") and ligne.get("nom"):
                    noms.setdefault(ligne["domaine"].strip().lower(), ligne["nom"].strip())
    return noms


def fichier_cache(dossier: Path, encodeur: EncodeurSiamois | None) -> Path:
    """Cache des empreintes de la banque, à côté des logos (data/, jamais versionné), un par modèle."""
    modele = encodeur.nom if encodeur is not None else "sans-siamois"
    return Path(dossier) / f".empreintes-{re.sub(r'[^a-z0-9]+', '-', modele.lower()).strip('-')}.npz"


def _lire_cache(chemin: Path) -> dict[str, tuple[str, int, np.ndarray | None]]:
    """fichier → (signature, pHash, vecteur). Cache illisible ou absent : vide (tout sera recalculé)."""
    try:
        with np.load(chemin, allow_pickle=False) as z:
            return {str(f): (str(s), int(h), v if a else None)
                    for f, s, h, v, a in zip(z["fichiers"], z["signatures"], z["phash"], z["vecteurs"],
                                             z["avec_vecteur"])}
    except (OSError, KeyError, ValueError):
        return {}


def _ecrire_cache(chemin: Path, banque: list[LogoRef], signatures: dict[str, str]) -> None:
    dim = next((len(r.vecteur) for r in banque if r.vecteur is not None), 2048)
    vecteurs = np.zeros((len(banque), dim), dtype=np.float32)
    for i, r in enumerate(banque):
        if r.vecteur is not None:
            vecteurs[i] = r.vecteur
    # un fichier temporaire par processus : plusieurs passages lancés ensemble ne se volent plus le même (essai du 3/12)
    temporaire = chemin.with_name(f"{chemin.name}.{os.getpid()}.tmp.npz")
    np.savez(temporaire, fichiers=np.array([r.fichier for r in banque]),
             signatures=np.array([signatures[r.fichier] for r in banque]),
             phash=np.array([r.phash for r in banque], dtype=np.uint64), vecteurs=vecteurs,
             avec_vecteur=np.array([r.vecteur is not None for r in banque]))
    temporaire.replace(chemin)


def livraison_a09(dossier: Path) -> Path | None:
    """Dernière livraison du référentiel visuel A09 sous `dossier` (ou `dossier` lui-même), sinon None.
    Une livraison contient public/logos.parquet et, si on y a accès, restricted/logos.parquet."""
    def est_livraison(d: Path) -> bool:
        return any((d / paquet / "logos.parquet").exists() for paquet in ("public", "restricted"))
    if not dossier.is_dir():
        return None
    if est_livraison(dossier):
        return dossier
    livraisons = sorted(d for d in dossier.iterdir() if d.is_dir() and est_livraison(d))
    return livraisons[-1] if livraisons else None


def _entrees_a09(livraison: Path, noms: dict[str, str]):
    """(domaine, nom, chemin, favicon, légitimes) depuis le chargeur A09 (eidolon.reference.logos), sans le
    modifier. Les SVG sont ignorés : A09 demande de ne les ouvrir qu'en bac à sable, et un rendu SVG n'est pas
    encore fait ici. Un même fichier n'est gardé qu'une fois par domaine."""
    from eidolon.reference.logos import ICON_TYPES, LogoReference
    ref = LogoReference(livraison)
    vus = set()
    for _, ligne in ref.logos.iterrows():
        domaine = str(ligne["official_domain"]).lower()
        if ligne["mime"] == "image/svg+xml" or (domaine, ligne["sha256"]) in vus:
            continue
        vus.add((domaine, ligne["sha256"]))
        nom = noms.get(domaine) or str(ligne.get("entity_name") or domaine)
        if nom.lower().endswith("." + domaine):       # entité d'un sous-domaine (evene.lefigaro.fr) : le domaine
            nom = domaine
        legitimes = tuple(d for d in ref.legitimate_domains(ligne) if d != domaine)
        yield domaine, str(nom), Path(ligne["path"]), ligne["image_type"] in ICON_TYPES, legitimes


def _entrees_dossiers(dossier: Path, noms: dict[str, str]):
    """Format simple, un dossier par domaine : logos/<domaine>/<fichier> ; favicon.* est un favicon.
    Sert aux tests et aux banques d'essai (logos de référence de Phishpedia)."""
    for d in sorted(p for p in dossier.iterdir() if p.is_dir()):
        domaine = d.name.lower()
        for fichier in sorted(d.iterdir()):
            if fichier.suffix.lower() in EXTENSIONS:
                yield domaine, noms.get(domaine, domaine), fichier, fichier.stem.lower() == "favicon", ()


def charger_banque(dossier: Path = LOGOS, noms: dict[str, str] | None = None,
                   encodeur: EncodeurSiamois | None = None, cache: bool = True) -> list[LogoRef]:
    """Banque de logos de référence → LogoRef. Deux formats :
    - le référentiel visuel A09 (`make logos`) : dernière livraison sous `dossier`, lue par
      eidolon.reference.logos ; le nom vient de entity_name, les logos de groupe gardent leurs domaines légitimes ;
    - sinon, un dossier par domaine (logos/<domaine>/<fichier>, favicon.* à part), avec un noms.csv
      (domaine,nom) facultatif.
    Plusieurs logos par domaine (variantes) sont permis, comme dans Phishpedia.

    Les empreintes (pHash, vecteur siamois) sont gardées en cache : un logo n'est recalculé que si son
    fichier change (taille, date) ou si le modèle change (essai : 165 s pour 3 064 logos sans cache)."""
    dossier = Path(dossier)
    noms = dict(noms if noms is not None else noms_des_references())
    if (dossier / "noms.csv").exists():
        with (dossier / "noms.csv").open(encoding="utf-8") as f:
            noms.update({l["domaine"].strip().lower(): l["nom"].strip() for l in csv.DictReader(f)})
    if not dossier.is_dir():
        return []
    livraison = livraison_a09(dossier)
    entrees = _entrees_a09(livraison, noms) if livraison else _entrees_dossiers(dossier, noms)
    chemin_cache = fichier_cache(dossier, encodeur)
    deja = _lire_cache(chemin_cache) if cache else {}
    banque, signatures, recalcules = [], {}, 0
    for domaine, nom, fichier, favicon, legitimes in entrees:
        rel = str(fichier.relative_to(dossier))     # un fichier partagé par plusieurs domaines : mêmes empreintes
        st = fichier.stat()
        signatures[rel] = f"{st.st_size}-{st.st_mtime_ns}-{CONVERSION}"   # conversion changée : recalcul
        connu = deja.get(rel)
        if connu and connu[0] == signatures[rel] and (favicon or encodeur is None or connu[2] is not None):
            banque.append(LogoRef(domaine, nom, rel, favicon, connu[1], connu[2], legitimes))
            continue
        try:
            r = logo_ref(domaine, nom, fichier.read_bytes(), fichier=rel, favicon=favicon, encodeur=encodeur)
        except Exception:                           # fichier illisible : ignoré, la banque se charge quand même
            continue
        r.legitimes = legitimes
        banque.append(r)
        recalcules += 1
    if cache and (recalcules or len(deja) != len(banque)):
        _ecrire_cache(chemin_cache, banque, signatures)
    return banque


# ============================================================ nom lu dans le logo (OCR)

def normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents.casefold()).split())


# Mots sans valeur de nom : dans le texte lu par l'OCR (Mistral rend une image non textuelle en
# « ![img-0.jpeg](img-0.jpeg) ») et dans les noms de marques (« Free ISP », « Crédit Agricole S.A. »).
_MOTS_VIDES = set("logo logotype image img jpeg jpg png svg icone icon officiel official the and les des une pour "
                  "dans votre notre".split())
_MOTS_SOCIETE = set("societe society compagnie group groupe inc ltd limited corp corporation coporation company bank banque isp online "
                    "services".split())


def _mots(texte: str, vides: set[str]) -> list[str]:
    return [m for m in normaliser(texte).split() if len(m) >= 3 and m not in vides]


def nom_correspond(nom: str, domaine: str, texte: str) -> bool | None:
    """Le texte lu par l'OCR dans une zone de logo nomme-t-il cette marque ? None : on ne peut pas le dire (rien de
    lisible, logo sans lettres, nom de marque trop court). Exemple : « LE FIGARO » ne nomme pas Blockchain, à qui le
    modèle siamois rapproche ce logo à 0,83 (mêmes capitales grasses bleu marine)."""
    texte = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", texte or "")       # images rendues par l'OCR
    mots_texte = _mots(texte, _MOTS_VIDES)
    marque = set(_mots(nom, _MOTS_VIDES | _MOTS_SOCIETE))
    marque |= set(_mots(re.sub(r"[-_.]", " ", domaine.split(".")[0]), _MOTS_VIDES | _MOTS_SOCIETE))
    if not mots_texte or not marque:
        return None
    from rapidfuzz import fuzz
    colle = normaliser(texte).replace(" ", "")              # « Le Monde » → lemonde, « Bouygues Telecom » → …
    return any(m in colle or any(fuzz.ratio(m, t) >= RESSEMBLANCE_NOM for t in mots_texte) for m in marque)


def _contexte_ssl():
    """Certificats de certifi s'il est installé (le Python de python.org sur macOS n'en a pas par défaut)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class OcrMistral:
    """Client minimal de l'API OCR de Mistral (POST /v1/ocr), bibliothèque standard seulement.

    Envoie une image PNG en data URI, renvoie le texte reconnu (markdown de chaque page, sans les
    références d'images).
    """

    URL = "https://api.mistral.ai/v1/ocr"
    MODELE = "mistral-ocr-latest"

    def __init__(self, cle: str, modele: str | None = None, timeout: float = 30):
        self.cle, self.modele, self.timeout = cle, modele or self.MODELE, timeout
        self.url = self.URL

    def entetes(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.cle}", "Content-Type": "application/json",
                "Accept": "application/json", "User-Agent": AGENT_API}

    def requete(self, png: bytes) -> urllib.request.Request:
        corps = {"model": self.modele,
                 "document": {"type": "image_url",
                              "image_url": "data:image/png;base64," + base64.b64encode(png).decode()}}
        return urllib.request.Request(self.url, data=json.dumps(corps).encode(), method="POST",
                                      headers=self.entetes())

    def lire(self, png: bytes) -> str:
        with urllib.request.urlopen(self.requete(png), timeout=self.timeout, context=_contexte_ssl()) as r:
            reponse = json.load(r)
        texte = "\n".join(p.get("markdown", "") for p in reponse.get("pages", []))
        return re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", texte)   # retire ![img-0.jpeg](img-0.jpeg)


def jeton_gcloud(compte: str | None = None) -> str:
    """Jeton d'accès Google du compte connecté à gcloud (gcloud auth login), valable une heure."""
    import subprocess
    commande = ["gcloud", "auth", "print-access-token"] + ([f"--account={compte}"] if compte else [])
    return subprocess.run(commande, capture_output=True, text=True, check=True, timeout=30).stdout.strip()


class OcrMistralVertex(OcrMistral):
    """Le même OCR Mistral, servi par Vertex AI (Model Garden de Google Cloud) : pas de clé Mistral, le jeton
    vient du compte Google. Le modèle doit être activé dans le Model Garden du projet. Région européenne par
    défaut : les images restent dans l'UE."""

    MODELE = "mistral-ocr-2505"

    def __init__(self, projet: str, region: str = "europe-west4", compte: str | None = None,
                 modele: str | None = None, timeout: float = 30, jeton: Callable[[], str] | None = None):
        super().__init__(cle="", modele=modele, timeout=timeout)
        self.url = (f"https://{region}-aiplatform.googleapis.com/v1/projects/{projet}/locations/{region}"
                    f"/publishers/mistralai/models/{self.modele}:rawPredict")
        self._jeton = jeton or (lambda: jeton_gcloud(compte))
        self._valeur, self._expire = "", 0.0

    def entetes(self) -> dict[str, str]:
        import time
        if time.monotonic() >= self._expire:                       # renouvelé toutes les 50 min
            self._valeur, self._expire = self._jeton(), time.monotonic() + 3000
        return {**super().entetes(), "Authorization": f"Bearer {self._valeur}"}


class OcrOpenRouter(OcrMistral):
    """Lecture du texte d'un logo par un modèle de vision servi par OpenRouter (API compatible OpenAI).

    Ce n'est pas Mistral OCR : OpenRouter ne le sert que pour les PDF. Un modèle de langue peut reconnaître la
    marque au lieu de lire les lettres (« LE FIGAR0 » rendu « LE FIGARO ») : la consigne demande une copie
    lettre à lettre, à vérifier sur des logos imités. Les fournisseurs qui gardent les données sont exclus.
    """

    URL = "https://openrouter.ai/api/v1/chat/completions"
    CONSIGNE = ("Recopie exactement le texte écrit dans cette image, lettre par lettre, sans corriger "
                "l'orthographe et sans nommer la marque si elle n'est pas écrite. Réponds seulement par ce texte, "
                "ou par rien s'il n'y a pas de texte.")

    def __init__(self, cle: str, modele: str | None = None, timeout: float = 30):
        super().__init__(cle, modele=modele or MODELE_OPENROUTER, timeout=timeout)

    def requete(self, png: bytes) -> urllib.request.Request:
        image = "data:image/png;base64," + base64.b64encode(png).decode()
        corps = {"model": self.modele, "temperature": 0, "max_tokens": 60,
                 "provider": {"data_collection": "deny"},
                 "messages": [{"role": "user", "content": [
                     {"type": "text", "text": self.CONSIGNE},
                     {"type": "image_url", "image_url": {"url": image}}]}]}
        return urllib.request.Request(self.url, data=json.dumps(corps).encode(), method="POST",
                                      headers=self.entetes())

    def lire(self, png: bytes) -> str:
        with urllib.request.urlopen(self.requete(png), timeout=self.timeout, context=_contexte_ssl()) as r:
            reponse = json.load(r)
        return (reponse["choices"][0]["message"].get("content") or "").strip()


class JugeLogo:
    """En cas de doute, un modèle de vision compare la zone du site et le logo de référence.

    Passerelle LLM compatible OpenAI (celle de la sandbox : LiteLLM). On cherche les sites problématiques : trois
    réponses, « identique » (le logo du média, éventuellement recadré ou en couleurs inversées) et « imitation »
    (copie retouchée : LE FIGAR0, autre police, autre couleur) sont problématiques ; « aucun_rapport » (autre marque
    dans un style proche : BLOCKCHAIN contre LE FIGARO) écarte la paire. Rend {"lien", "raison"}, lien dans LIENS
    ou None (incertain, pas de réponse).
    """

    LIENS = ("identique", "imitation", "aucun_rapport")
    CONSIGNE = ("Image 1 : une zone trouvée sur un site web. Image 2 : le logo officiel de « {nom} ».\n"
                "Quel est le lien entre l'image 1 et ce logo ?\n"
                "- identique : c'est ce logo (même s'il est recadré, redimensionné, en couleurs inversées, ou "
                "accompagné d'un mot comme une rubrique) ;\n"
                "- imitation : ce n'est pas exactement ce logo, mais il en reprend le nom de marque (même modifié : "
                "lettre changée ou ajoutée, autre police, autre couleur) pour y faire penser ;\n"
                "- aucun_rapport : un autre nom ou une autre marque. Une même couleur, une même police, une même "
                "mise en page ou un même pictogramme ne suffisent PAS : sans le nom de la marque (ou une imitation de "
                "ce nom) lisible dans l'image 1, réponds aucun_rapport ;\n"
                "- incertain : impossible à dire.\n"
                "Réponds seulement en JSON : "
                '{{"lien": "identique" | "imitation" | "aucun_rapport" | "incertain", "raison": "une phrase courte"}}')

    def __init__(self, url: str, cle: str, modele: str | None = None, max_tokens: int | None = None,
                 timeout: float = 60):
        self.url = url.rstrip("/") + "/v1/chat/completions"
        self.cle, self.modele = cle, modele or MODELE_JUGE
        self.max_tokens, self.timeout = max_tokens or MAX_TOKENS_JUGE, timeout

    def requete(self, zone_png: bytes, ref_png: bytes, nom: str) -> urllib.request.Request:
        def image(b: bytes) -> dict:
            return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b).decode()}}
        corps = {"model": self.modele, "temperature": 0, "max_tokens": self.max_tokens,
                 "messages": [{"role": "user", "content": [{"type": "text", "text": self.CONSIGNE.format(nom=nom)},
                                                           image(zone_png), image(ref_png)]}]}
        return urllib.request.Request(self.url, data=json.dumps(corps).encode(), method="POST", headers={
            "Authorization": f"Bearer {self.cle}", "Content-Type": "application/json", "User-Agent": AGENT_API})

    @staticmethod
    def lire_reponse(texte: str | None) -> dict:
        trouve = re.search(r"\{.*\}", texte or "", re.S)
        try:
            avis = json.loads(trouve.group(0)) if trouve else {}
        except json.JSONDecodeError:
            avis = {}
        lien = str(avis.get("lien", "")).strip().lower().replace(" ", "_")
        return {"lien": lien if lien in JugeLogo.LIENS else None, "raison": str(avis.get("raison", ""))[:300]}

    def juger(self, zone_png: bytes, ref_png: bytes, nom: str) -> dict:
        with urllib.request.urlopen(self.requete(zone_png, ref_png, nom), timeout=self.timeout,
                                    context=_contexte_ssl()) as r:
            reponse = json.load(r)
        return self.lire_reponse(reponse["choices"][0]["message"].get("content"))


def variable_env(nom: str, fichier_env: Path = config.RACINE / ".env") -> str | None:
    """Variable d'environnement, sinon ligne NOM=… du .env (jamais versionné)."""
    if os.environ.get(nom):
        return os.environ[nom]
    if fichier_env.exists():
        for ligne in fichier_env.read_text(encoding="utf-8").splitlines():
            cle, _, valeur = ligne.strip().partition("=")
            if cle.strip() == nom and valeur.strip():
                return valeur.strip().strip("'\"")
    return None


def cle_mistral(fichier_env: Path = config.RACINE / ".env") -> str | None:
    """MISTRAL_API_KEY : variable d'environnement, sinon ligne MISTRAL_API_KEY=… du .env."""
    return variable_env("MISTRAL_API_KEY", fichier_env)


def juge_depuis_env(fichier_env: Path = config.RACINE / ".env") -> JugeLogo | None:
    """Juge en cas de doute si LLM_SANDBOX_URL et LLM_SANDBOX_KEY sont donnés (passerelle LLM de la sandbox)."""
    url, cle = variable_env("LLM_SANDBOX_URL", fichier_env), variable_env("LLM_SANDBOX_KEY", fichier_env)
    return JugeLogo(url, cle) if url and cle and url.startswith("https://") else None


def ocr_depuis_env(fichier_env: Path = config.RACINE / ".env") -> OcrMistral | None:
    """Lecture du logo selon le .env : OpenRouter si OPENROUTER_API_KEY est donnée, sinon Vertex AI si
    VERTEX_PROJET l'est (VERTEX_REGION et VERTEX_COMPTE facultatifs), sinon l'API de Mistral si MISTRAL_API_KEY
    l'est, sinon pas d'OCR."""
    cle_or = variable_env("OPENROUTER_API_KEY", fichier_env)
    if cle_or:
        return OcrOpenRouter(cle_or)
    projet = variable_env("VERTEX_PROJET", fichier_env)
    if projet:
        return OcrMistralVertex(projet, region=variable_env("VERTEX_REGION", fichier_env) or "europe-west4",
                                compte=variable_env("VERTEX_COMPTE", fichier_env))
    cle = cle_mistral(fichier_env)
    return OcrMistral(cle) if cle else None


def png(image: np.ndarray) -> bytes:
    from PIL import Image
    tampon = io.BytesIO()
    Image.fromarray(image).save(tampon, format="PNG")
    return tampon.getvalue()


# ============================================================ capture en bac à sable

@dataclass
class Capture:
    url: str
    en_tete: np.ndarray                                    # RGB, à l'échelle de la capture
    logos: list[np.ndarray] = field(default_factory=list)  # zones de logo : images « logo » et images de l'en-tête
    favicon: bytes | None = None
    source_en_tete: str = "header"                         # header, ancetre_logo, ou haut_de_page
    voiles_masques: int = 0                                # fenêtres de cookies et voiles masqués avant capture
    zones_ecartees: dict = field(default_factory=dict)     # zones écartées : {"large", "petite", "icone": nombre}


class CaptureImpossible(Exception):
    """Page injoignable, interdite par robots.txt, ou navigateur absent : l'indice est « non calculé »."""


# Avant la capture : masque les fenêtres de consentement (cookies) et les voiles fixés par-dessus la page, sans
# cliquer sur « accepter » ni « refuser » (aucun consentement donné). Un voile pâlit toute la page et fait chuter
# la similarité du vrai logo (essai mobile.free.fr : 0,89 sous le voile) ; la fenêtre elle-même contient souvent
# le logo, ce qui masquerait l'absence de logo dans l'en-tête. Un en-tête fixe (petit, en haut) est gardé.
_JS_MASQUER = """() => {
  // parcours qui traverse les shadow DOM ouverts (web components : en-tête d'orange.fr, fenêtres Usercentrics)
  const tous = racine => { const out = [];
    const marcher = n => { for (const e of n.querySelectorAll('*')) { out.push(e); if (e.shadowRoot) marcher(e.shadowRoot); } };
    marcher(racine); if (racine.shadowRoot) marcher(racine.shadowRoot); return out; };
  const motif = /cookie|consent|didomi|onetrust|cmp|gdpr|rgpd|tarteaucitron|axeptio|sp_message|qc-cmp|cookiebot|usercentrics/i;
  const ecran = innerWidth * innerHeight;
  let n = 0;
  for (const e of tous(document.body)) {
    const s = getComputedStyle(e);
    const modale = e.matches('dialog[open], [aria-modal="true"]');
    if (s.position !== 'fixed' && !modale) continue;
    const r = e.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const nom = [e.id, e.getAttribute('class'), e.getAttribute('aria-label'), e.tagName === 'IFRAME' ? e.src : ''].join(' ');
    const couvre = r.width * r.height >= 0.3 * ecran;      // voile ou fenêtre plein écran
    if (modale || couvre || motif.test(nom)) {
      e.style.setProperty('display', 'none', 'important'); n++;
    }
  }
  for (const e of [document.documentElement, document.body]) {
    if (e) { e.style.setProperty('overflow', 'visible', 'important'); e.style.removeProperty('filter'); }
  }
  return n;
}"""

# Zones de logo, à la place du détecteur Faster-RCNN de Phishpedia : d'abord les éléments marqués « logo »
# (classe, id, alt, src, lien parent), puis les autres images de l'en-tête ; au plus 8, sans doublon.
# Un conteneur marqué « logo » est remplacé par l'image ou le SVG qu'il contient (boîte serrée). Sont écartées :
# - une zone de plus de LARGEUR_MAX de la largeur de l'écran (conteneur, bandeau : pas un logo) ;
# - une zone dont le plus grand côté fait moins de COTE_MIN px CSS : les icônes d'interface font 16 à 24 px,
#   les logos réels essayés 50 px au moins (orange.fr 50×50, bouyguestelecom.fr 125×19). Essai lemonde.fr :
#   la loupe de recherche (19×18) ressemblait au logo de Luno à 0,74 ;
# - une icône d'interface : dans un bouton, un champ ou une recherche ; lien vers un réseau social ; nom en
#   « search », « menu », « compte », « panier »… (sauf si elle est aussi marquée « logo »).
# En-tête : <header>, [role=banner]… ; sinon le plus petit ancêtre large (≥ 60 % de l'écran) du premier logo ;
# sinon les 250 premiers pixels. Les shadow DOM ouverts sont parcourus (essai orange.fr : logo invisible sans).
_JS_EN_TETE = r"""(p) => {
  const LARGEUR_MAX = p.largeur_max, COTE_MIN = p.cote_min_px, ZONES_MAX = p.zones_max;   // visuel.toml
  const CONTROLE = 'button, [role="button"], input, select, label, [role="search"], form[role="search"], form[action*="search" i], form[action*="recherche" i], [role="menu"], [role="menuitem"], [role="dialog"]';
  const SOCIAL = /(facebook|twitter|instagram|youtube|linkedin|tiktok|whatsapp|threads|bsky|snapchat|pinterest|dailymotion)\.|\/\/(www\.)?x\.com|\/\/t\.me/i;
  const INTERFACE = /search|recherch|loupe|magnif|menu|burger|hamburger|toggle|close|fermer|account|compte|login|connexion|profil|avatar|cart|panier|basket|share|partag|social|newsletter|notif|bell|cloche|arrow|fleche|chevron|caret|picto|icon|flag|drapeau|lang/i;
  const LOGO = /logo|brand|marque|masthead/i;
  // parcours qui traverse les shadow DOM ouverts (web components : en-tête d'orange.fr, fenêtres Usercentrics)
  const tous = racine => { const out = [];
    const marcher = n => { for (const e of n.querySelectorAll('*')) { out.push(e); if (e.shadowRoot) marcher(e.shadowRoot); } };
    marcher(racine); if (racine.shadowRoot) marcher(racine.shadowRoot); return out; };
  const parent = e => e.parentElement || (e.getRootNode() instanceof ShadowRoot ? e.getRootNode().host : null);
  const texte = e => [e.innerText || '', ...tous(e).filter(x => x.shadowRoot)
    .map(x => [...x.shadowRoot.children].map(c => c.innerText || '').join(' '))].join(' ').trim();
  const visible = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width >= 16 && r.height >= 10 && r.bottom > 0 && r.top < 700
           && s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || 1) > 0.1; };
  const marque = e => [e.id, e.getAttribute('class'), e.getAttribute('alt'), e.getAttribute('src'),
                       e.getAttribute('aria-label'), e.closest('a') && e.closest('a').getAttribute('class')]
                      .join(' ');
  const serrer = e => {
    if (e.matches('img, svg, picture, canvas')) return e;
    const dedans = tous(e).filter(x => x.matches('img, svg, picture, canvas')).find(visible);
    return dedans || e;
  };
  const marques = tous(document).filter(e => e.matches('img, svg, [class*="logo" i], [id*="logo" i]'))
    .filter(e => visible(e) && /logo|brand|marque|masthead/i.test(marque(e))).map(serrer).filter(visible);

  let h = tous(document).filter(e => e.matches(
      'header, [role="banner"], #header, .header, [class*="masthead" i], [id*="header" i]'))
    .filter(visible).sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)[0];
  let source = 'header';
  if (!h) {
    // premier ancêtre large du logo qui ressemble à une barre d'en-tête (liens ou texte en plus du logo) ;
    // à défaut, le premier ancêtre large
    const premier = marques.filter(e => e.getBoundingClientRect().top < 300)[0];
    let large = null;
    for (let a = premier && parent(premier); a && a !== document.body; a = parent(a)) {
      const b = a.getBoundingClientRect();
      if (b.height > 400) break;
      if (b.width < 0.6 * innerWidth) continue;
      large = large || a;
      if (tous(a).filter(x => x.matches('a, button')).length >= 3 || texte(a).length > 20) { h = a; break; }
    }
    h = h || large;
    if (h) source = 'ancetre_logo';
  }
  if (!h) source = 'haut_de_page';
  const r = h ? h.getBoundingClientRect() : {x: 0, y: 0, width: innerWidth, height: 250};

  const images = h ? tous(h).filter(x => x.matches('img, svg, picture, canvas')).filter(visible) : [];
  const vues = new Set(), logos = [];
  const ecartees = {large: 0, petite: 0, icone: 0};
  // icône d'interface : dans une commande (bouton, champ, recherche), lien vers un réseau social, ou, pour une
  // image qui n'est pas marquée « logo », nom d'interface sur elle ou ses deux premiers ancêtres
  const designees = new Set(marques);
  const icone_d_interface = e => {
    if (e.closest(CONTROLE)) return true;
    const lien = e.closest('a');
    if (lien && SOCIAL.test(lien.getAttribute('href') || '')) return true;
    if (designees.has(e)) return false;
    const noms = [];
    for (let a = e, n = 0; a && a !== h && a !== document.body && n < 3; a = parent(a), n++) noms.push(marque(a));
    const nom = noms.join(' ');
    return INTERFACE.test(nom) && !LOGO.test(nom);
  };
  for (const e of [...marques, ...images]) {
    const b = e.getBoundingClientRect(), cle = [b.x, b.y, b.width, b.height].map(Math.round).join(',');
    if (vues.has(cle)) continue;
    vues.add(cle);
    if (b.width > LARGEUR_MAX * innerWidth) { ecartees.large++; continue; }
    if (Math.max(b.width, b.height) < COTE_MIN) { ecartees.petite++; continue; }
    if (icone_d_interface(e)) { ecartees.icone++; continue; }
    logos.push([b.x, b.y, b.width, b.height]);
    if (logos.length >= ZONES_MAX) break;
  }
  const icone = document.querySelector('link[rel~="icon" i], link[rel="shortcut icon" i]');
  return {source, boite: [r.x, r.y, r.width, Math.min(r.height, 400)], logos, ecartees,
          favicon: icone ? icone.href : new URL('/favicon.ico', location.href).href};
}"""

# Pendant l'attente : les zones de logo que _JS_EN_TETE trouverait maintenant, et si les images du haut de la page
# (et les polices, pour les logos en SVG ou en texte) sont chargées.
_JS_LOGOS_PRETS = "(p) => { const r = (" + _JS_EN_TETE + r""")(p);
  const hautes = [...document.images].filter(i => { const b = i.getBoundingClientRect(); return b.bottom > 0 && b.top < 400; });
  return {logos: r.logos.map(b => b.map(Math.round).join(',')).join(';'),
          charges: hautes.every(i => i.complete) && document.fonts.status === 'loaded'}; }"""


def filtrer_requete(route, local: bool = False) -> None:
    """Route Playwright de chaque requête de la page : aucune adresse non publique (127.0.0.1, 10.x, 169.254.x…).
    Un nom de domaine candidat est choisi par n'importe qui et peut pointer vers le réseau interne du service.
    La page et les images (ce qui finit dans la capture, puis chez l'OCR) sont téléchargées ici sans suivre les
    redirections : le navigateur les suit, et chaque étape repasse par cette route. Les autres requêtes sont
    vérifiées puis laissées au navigateur (un flux eventsource ne se télécharge pas d'un bloc : essai orange.fr).
    shortcut: la résolution DNS est refaite à la requête (rebinding possible) et les redirections des scripts et
    des requêtes fetch ne sont pas revérifiées ; isoler le réseau du navigateur si l'indice sort du labo.
    local : page de test ouverte en file://, dont les fichiers file:// sont permis."""
    from urllib.parse import urlsplit
    requete = route.request
    if requete.resource_type == "media":                   # vidéos et sons : lourds et inutiles pour le logo
        return route.abort()
    if urlsplit(requete.url).scheme not in ("http", "https"):
        return route.continue_() if local else route.abort("blockedbyclient")
    try:
        _adresse_publique(requete.url)
    except (ValueError, OSError):
        return route.abort("blockedbyclient")
    if requete.resource_type not in ("document", "image"):
        return route.continue_()
    try:
        reponse = route.fetch(max_redirects=0, timeout=TIMEOUT_MS)
    except Exception:
        return route.abort("failed")
    route.fulfill(response=reponse)


class Navigateur:
    """Chromium sans tête, avec son bac à sable (jamais --no-sandbox). Un contexte neuf par site :
    pas de cookies partagés, pas de téléchargement, service workers et médias bloqués, rien sur le disque.
    Une vraie isolation (machine ou conteneur jetable) reste à décider avec Tech (Docker reporté)."""

    def __init__(self, robots: bool = True, echelle: int = 2):
        self.robots, self.echelle = robots, echelle
        self._pw = self._navigateur = None

    def __enter__(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise CaptureImpossible("Playwright absent : pip install -e \".[visuel]\"") from exc
        self._pw = sync_playwright().start()
        try:
            self._navigateur = self._pw.chromium.launch(headless=True)
        except Exception as exc:
            self._pw.stop()
            raise CaptureImpossible("Chromium absent : .venv/bin/python -m playwright install chromium-headless-shell") from exc
        return self

    def __exit__(self, *exc):
        if self._navigateur:
            self._navigateur.close()
        if self._pw:
            self._pw.stop()

    def _robots_autorise(self, url: str) -> bool:
        from urllib.parse import urlsplit
        p = urlsplit(url)
        if not self.robots or p.scheme not in ("http", "https"):
            return True
        rp = urllib.robotparser.RobotFileParser(f"{p.scheme}://{p.netloc}/robots.txt")
        try:
            requete = urllib.request.Request(rp.url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(requete, timeout=10) as r:
                rp.parse(r.read(200_000).decode("utf-8", "replace").splitlines())
        except Exception:
            return True       # pas de robots.txt lisible : pas d'interdiction
        return rp.can_fetch(AGENT, url)

    @staticmethod
    def _attendre(page) -> None:
        """Attend l'en-tête, ATTENTE_RESEAU_MS au plus. Avec ATTENTE_LOGO : on s'arrête dès que les zones de logo sont
        trouvées, leurs images chargées, et identiques d'un relevé au suivant (250 ms plus tard), ou dès que le
        réseau se calme. Sinon, attente du réseau seule : les pages de presse ne se calment presque jamais
        (publicités, mesures d'audience) et prenaient les 6 s entières."""
        import time
        if not ATTENTE_LOGO:
            try:
                page.wait_for_load_state("networkidle", timeout=ATTENTE_RESEAU_MS)
            except Exception:
                pass                                # pages qui ne se calment jamais : on prend l'état atteint
            return
        fin, precedent = time.monotonic() + ATTENTE_RESEAU_MS / 1000, None
        while time.monotonic() < fin:
            try:
                page.wait_for_load_state("networkidle", timeout=250)
                return                              # réseau calme
            except Exception:
                pass
            try:
                etat = page.evaluate(_JS_LOGOS_PRETS, REGLAGES_ZONES)
            except Exception:
                etat = None                         # page en cours de navigation (redirection en JavaScript)
            if etat and etat["logos"] and etat["charges"] and etat["logos"] == precedent:
                return                              # zones de logo stables et images chargées
            precedent = etat["logos"] if etat else None

    def capturer_url(self, url: str) -> Capture:
        from PIL import Image
        from urllib.parse import urlsplit
        local = urlsplit(url).scheme == "file"
        if not local:
            try:
                _adresse_publique(url)
            except (ValueError, OSError) as exc:
                raise CaptureImpossible(f"{url} : {exc}") from exc
        if not self._robots_autorise(url):
            raise CaptureImpossible(f"robots.txt interdit {url}")
        contexte = self._navigateur.new_context(
            user_agent=AGENT, viewport={"width": 1366, "height": 900}, device_scale_factor=self.echelle,
            accept_downloads=False, service_workers="block", java_script_enabled=True)
        try:
            # vidéos et sons bloqués, adresses non publiques refusées. Rien d'autre n'est bloqué : bloquer les
            # flux eventsource empêchait l'en-tête d'orange.fr de s'afficher (logo absent, bandeau noir).
            contexte.route("**/*", lambda route: filtrer_requete(route, local))
            page = contexte.new_page()
            reponse = page.goto(url, wait_until="load", timeout=TIMEOUT_MS)
            if reponse is not None and reponse.status >= 400:
                raise CaptureImpossible(f"{url} : HTTP {reponse.status}")
            self._attendre(page)                    # logos et fenêtres de cookies chargés en différé
            page.wait_for_timeout(500)              # l'état atteint, plus un court délai d'affichage
            masques = page.evaluate(_JS_MASQUER)
            if masques:
                page.wait_for_timeout(200)          # le temps que la page se redessine
            infos = page.evaluate(_JS_EN_TETE, REGLAGES_ZONES)
            ecran = np.asarray(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))
            favicon = None
            try:
                _adresse_publique(infos["favicon"])          # lien choisi par la page : même garde
                r = contexte.request.get(infos["favicon"], timeout=5000, max_redirects=0)
                if r.ok and len(r.body()) <= 1_000_000:
                    favicon = r.body()
            except Exception:
                pass
            return Capture(url=page.url, en_tete=self._decouper(ecran, infos["boite"]),
                           logos=[self._decouper(ecran, b) for b in infos["logos"]],
                           favicon=favicon, source_en_tete=infos["source"],
                           voiles_masques=masques, zones_ecartees=infos["ecartees"])
        except CaptureImpossible:
            raise
        except Exception as exc:
            raise CaptureImpossible(f"{url} : {type(exc).__name__} : {str(exc)[:200]}") from exc
        finally:
            contexte.close()

    def _decouper(self, ecran: np.ndarray, boite) -> np.ndarray:
        x, y, w, h = (max(0, round(v * self.echelle)) for v in boite)
        return ecran[y:y + max(h, 1), x:x + max(w, 1)].copy()

    def capturer(self, hote: str) -> Capture:
        erreurs = []
        for schema in ("https", "http"):
            try:
                return self.capturer_url(f"{schema}://{hote}/")
            except CaptureImpossible as exc:
                erreurs.append(str(exc))
                if "robots.txt" in str(exc):
                    break
        raise CaptureImpossible(" ; ".join(erreurs))


# ============================================================ l'indice

@dataclass
class Contexte:
    banque: list[LogoRef]
    encodeur: EncodeurSiamois | None = None          # sans lui : pas de signal siamois
    ocr: OcrMistral | None = None
    capturer: Callable[[str], Capture] | None = None   # remplace le navigateur (tests, captures rejouées)
    juge: JugeLogo | None = None                     # en cas de doute : zone et logo de référence (prioritaire sur l'OCR)
    dossier: Path | None = None                      # dossier de la banque : LogoRef.fichier y est relatif

    @property
    def noms(self) -> dict[str, str]:
        return {r.domaine: r.nom for r in self.banque}


def construire_contexte(dossier: Path = LOGOS, siamois: bool = True, ocr: bool = True, juge: bool = True) -> Contexte:
    """Banque de logos, modèle siamois si ses poids sont présents (sinon None), juge et OCR selon le .env
    (juge_depuis_env, ocr_depuis_env)."""
    encodeur = None
    if siamois and POIDS_SIAMOIS.exists():
        encodeur = EncodeurSiamois()
    return Contexte(banque=charger_banque(dossier, encodeur=encodeur), encodeur=encodeur,
                    ocr=ocr_depuis_env() if ocr else None, juge=juge_depuis_env() if juge else None,
                    dossier=dossier)


def fond_sombre(zone: np.ndarray) -> bool:
    """Le fond de la zone (sa bordure, 10 % du plus petit côté) est-il sombre ? Logo clair sur fond noir."""
    gris = vers_gris(zone).astype(np.float32)
    h, w = gris.shape
    b = max(1, min(h, w) // 10)
    bordure = np.concatenate([gris[:b].ravel(), gris[-b:].ravel(), gris[:, :b].ravel(), gris[:, -b:].ravel()])
    return float(bordure.mean()) < FOND_SOMBRE_MAX


def _phash_ou_rien(image) -> int | None:
    """pHash d'une image téléchargée, ou None si elle est absente ou illisible (favicon SVG, page d'erreur HTML :
    essai humanite.fr)."""
    if not image:
        return None
    try:
        rgb = vers_rgb(image)
        return None if uniforme(rgb) else phash(vers_gris(rgb))   # favicon uniforme : pHash 0, égal à tout aplat
    except Exception:
        return None


def _meme_site(ref: LogoRef, candidat: Candidate) -> bool:
    """Le site légitime lui-même (ou un de ses sous-domaines) n'est pas comparé à son propre logo ; un logo de
    groupe (A09 : groupe de presse, Marque de l'État) n'est comparé à aucun site légitime du groupe."""
    rd = candidat.domaine_enregistrable
    return any(rd == d or rd.endswith("." + d) or d.endswith("." + rd) for d in (ref.domaine, *ref.legitimes))


def comparer(capture: Capture, ctx: Contexte, candidat: Candidate, cibles: set[str] | None = None) -> dict:
    """Similarité siamoise par domaine de référence (la meilleure sur toutes les zones et tous les logos du
    domaine), paires écartées par le nom lu (OCR), et confirmations (pHash, nom lu) hors valeur. cibles : domaines à comparer
    seuls (ceux que B01 désigne) ; sans elles, toute la banque."""
    refs = [r for r in ctx.banque if not _meme_site(r, candidat) and (not cibles or r.domaine in cibles)]
    zones = [z for z in capture.logos if z.size]
    vides = {i for i, z in enumerate(zones) if uniforme(vers_rgb(z))}   # zone vide : rien à reconnaître, jamais comparée

    # 1. modèle siamois : chaque zone de logo contre chaque logo de référence (plusieurs par domaine). Le modèle
    #    compare des formes, il ne lit pas : deux logos-mots de même style se ressemblent quoi qu'ils disent.
    #    Avec l'OCR, une paire entre le seuil et SANS_OCR_AU_DESSUS est donc vérifiée : le nom lu dans l'image de
    #    la zone doit être celui de la marque. Au-dessus, elle est prise telle quelle. Elle est écartée s'il en nomme une autre, sauf copie exacte du fichier (pHash).
    #    Sans OCR, ou si l'image ne contient rien de lisible, la paire est gardée.
    siamois: dict[str, dict] = {}
    ecartes: dict[str, dict] = {}
    refs_vect = [r for r in refs if r.vecteur is not None]
    noms = ctx.noms
    hz = [phash(vers_gris(z)) for z in zones]
    hashes_ref: dict[str, list[int]] = {}
    for r in refs:
        hashes_ref.setdefault(r.domaine, []).append(r.phash)
    lus: dict[int, str] = {}                     # texte lu par l'OCR dans chaque zone (un appel par zone au plus)
    erreurs_ocr: dict[int, str] = {}

    def lire(i: int) -> str:
        if i not in lus:
            try:
                lus[i] = ctx.ocr.lire(png(zones[i]))
            except Exception as exc:             # délai, HTTP 429 ou 5xx, réponse illisible : rien de lu, la paire
                lus[i], erreurs_ocr[i] = "", type(exc).__name__   # est gardée comme sans OCR (jamais tout le lot)
        return lus[i]

    avis: dict[tuple[int, str], dict] = {}       # avis du juge par (zone, logo de référence) : un appel au plus
    juge = ctx.juge if ctx.dossier is not None else None

    def juger(i: int, r: LogoRef, negatif: bool = False) -> dict:
        if (i, r.fichier) not in avis:
            try:
                ref = vers_rgb((ctx.dossier / r.fichier).read_bytes())
                zone = 255 - vers_rgb(zones[i]) if negatif else zones[i]   # l'image que le modèle a rapprochée
                avis[(i, r.fichier)] = juge.juger(png(zone), png(ref), r.nom)
            except Exception as exc:             # délai, refus, réponse illisible : jamais tout le lot
                avis[(i, r.fichier)] = {"lien": None, "raison": "", "erreur": type(exc).__name__}
        return avis[(i, r.fichier)]

    def contredit(i: int, r: LogoRef, s: float, negatif: bool = False) -> bool:
        if (ctx.ocr is None and juge is None) or s < SEUIL_SIAMOIS:
            return False
        if any(hamming(hz[i], h) <= PHASH_MAX for h in hashes_ref.get(r.domaine, [])):
            return False                                        # copie exacte du fichier
        if juge is not None and JUGE_STRICT:
            # strict (b05-0.13.0) : toute paire au-dessus du seuil, même ≥ SANS_OCR_AU_DESSUS, doit être CONFIRMÉE
            # (« identique » ou « imitation ») ; « incertain », pas de réponse ou erreur l'écartent aussi.
            return juger(i, r, negatif)["lien"] not in ("identique", "imitation")
        if s >= SANS_OCR_AU_DESSUS:                             # similarité très élevée : prise telle quelle
            return False
        if juge is not None:                                    # non strict : seul « aucun_rapport » écarte
            return juger(i, r, negatif)["lien"] == "aucun_rapport"
        return nom_correspond(noms.get(r.domaine, r.domaine), r.domaine, lire(i)) is False

    # images encodées : chaque zone, plus son négatif si son fond est sombre (références sur fond clair)
    images, origine = [], []                        # origine[k] = (indice de la zone, négatif ?)
    for i, z in enumerate(zones):
        if i in vides:
            continue
        images.append(z)
        origine.append((i, False))
        if NEGATIF_FOND_SOMBRE and fond_sombre(z):
            images.append(255 - vers_rgb(z))
            origine.append((i, True))
    # 1a. modèle siamois seul : la meilleure paire (zone, logo de référence) de chaque domaine
    meilleures: dict[str, tuple[dict, LogoRef]] = {}
    if images and refs_vect:
        sim = ctx.encodeur.encoder(images) @ np.stack([r.vecteur for r in refs_vect]).T   # images × références
        for j, r in enumerate(refs_vect):
            k = int(np.argmax(sim[:, j]))
            (i, negatif), s = origine[k], round(float(sim[k, j]), 3)
            if s > meilleures.get(r.domaine, ({"similarite": -2},))[0]["similarite"]:
                meilleures[r.domaine] = ({"similarite": s, "zone": i, "fichier": r.fichier, "negatif": negatif}, r)

    # 1b. vérification de la seule paire en tête de la page : la zone et LE logo de référence que le modèle siamois a
    #     trouvé proche. Si elle est sans rapport, la marque est écartée et on passe à la suivante (VERIFICATIONS_MAX
    #     au plus). Les marques plus bas ne sont pas vérifiées : elles ne font pas la valeur (details["autres_cibles"]).
    classees = sorted(meilleures.items(), key=lambda kv: -kv[1][0]["similarite"])
    strict = juge is not None and JUGE_STRICT
    for n, (domaine, (x, r)) in enumerate(classees):
        if strict and x["similarite"] >= SEUIL_SIAMOIS and n >= VERIFICATIONS_MAX:
            # plafond d'appels atteint : en mode strict, une marque non confirmée ne compte pas
            ecartes[domaine] = {**x, "lu_par_ocr": "", "avis_juge": "non vérifié (plafond de vérifications atteint)"}
            continue
        if n >= VERIFICATIONS_MAX or not contredit(x["zone"], r, x["similarite"], x.get("negatif", False)):
            break
        ecartes[domaine] = {**x, "lu_par_ocr": lus.get(x["zone"], "")[:200],
                            "avis_juge": avis.get((x["zone"], r.fichier), {}).get("raison", "")}
    siamois = {d: x for d, (x, r) in meilleures.items() if d not in ecartes}

    # 2. confirmations, pour l'analyste : copie exacte d'un fichier (pHash), nom de la marque lu dans le logo
    confirmations: dict[str, dict] = {}

    def confirmer(domaine, methode, preuve, meilleure):
        c = confirmations.setdefault(domaine, {})
        if methode not in c or meilleure(preuve, c[methode]):
            c[methode] = preuve

    empreintes = [(h, "favicon")] if (h := _phash_ou_rien(capture.favicon)) is not None else []
    empreintes += [(phash(vers_gris(z)), "logo") for i, z in enumerate(zones) if i not in vides]
    for r in refs:
        for h, methode in empreintes:
            d = hamming(h, r.phash)
            if d <= (PHASH_MAX_FAVICON if methode == "favicon" else PHASH_MAX):
                confirmer(r.domaine, methode, {"distance": d, "fichier": r.fichier},
                          lambda a, b: a["distance"] < b["distance"])
    for domaine, x in siamois.items():
        if x["zone"] in lus and nom_correspond(noms.get(domaine, domaine), domaine, lus[x["zone"]]):
            confirmer(domaine, "nom", {"lu": lus[x["zone"]][:200], "zone": x["zone"]}, lambda a, b: False)
        a = avis.get((x["zone"], x["fichier"]), {})
        if a.get("lien") in ("identique", "imitation"):
            confirmer(domaine, "juge", {"lien": a["lien"], "raison": a["raison"], "zone": x["zone"]},
                      lambda a, b: False)

    ecartes = dict(sorted(ecartes.items(), key=lambda kv: -kv[1]["similarite"])[:5])
    return {"siamois": siamois, "confirmations": confirmations, "zones": len(zones), "zones_vides": len(vides),
            "refs_comparees": len(refs),
            "ocr": ctx.ocr is not None, "ecartes_par_le_nom": ecartes,
            "lu_par_ocr": {i: t[:200] for i, t in sorted(lus.items())}, "erreurs_ocr": erreurs_ocr,
            "juge": juge.modele if juge is not None else None,
            "avis_juge": [{"zone": i, "fichier": f, **a} for (i, f), a in avis.items()]}


def _force(similarite: float) -> str:
    return (Force.FORTE if similarite >= FORCE_FORTE else Force.MOYENNE if similarite >= FORCE_MOYENNE
            else Force.FAIBLE)


def _decimal(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


_CONFIRMATIONS = {
    "logo": lambda s: f"image de logo identique (distance {s['distance']}/64)",
    "favicon": lambda s: f"favicon identique (distance {s['distance']}/64)",
    "nom": lambda s: f"nom lu dans le logo par l'OCR (« {s['lu'][:60]} »)",
    "juge": lambda s: (f"{'logo identique' if s['lien'] == 'identique' else 'imitation du logo'} selon le modèle "
                       f"de vision (« {s['raison'][:120]} »)"),
}


def evaluer_capture(candidat: Candidate, hote: str, capture: Capture, ctx: Contexte, calcule_le: str,
                    cibles: set[str] | None = None) -> Evidence:
    """valeur = la similarité du modèle siamois avec la marque la plus proche (la meilleure sur toutes les zones et
    tous ses logos), si elle atteint SEUIL_SIAMOIS. pHash et nom lu ne changent pas la valeur : ils sont donnés
    à l'analyste comme confirmations."""
    r = comparer(capture, ctx, candidat, cibles)
    classes = sorted(r["siamois"].items(), key=lambda kv: -kv[1]["similarite"])
    meilleur = ({"domaine": classes[0][0], "similarite": classes[0][1]["similarite"],
                 "ecart_deuxieme": round(classes[0][1]["similarite"] - classes[1][1]["similarite"], 3)
                 if len(classes) > 1 else None} if classes else {})
    details = {"zones": r["zones"], "zones_vides": r["zones_vides"], "refs_comparees": r["refs_comparees"], "ocr": r["ocr"],
               "ecartes_par_le_nom": r["ecartes_par_le_nom"], "lu_par_ocr": r["lu_par_ocr"],
               "erreurs_ocr": r["erreurs_ocr"], "juge": r["juge"], "avis_juge": r["avis_juge"],
               "meilleur_siamois": meilleur, "url": capture.url, "en_tete": capture.source_en_tete,
               "voiles_masques": capture.voiles_masques, "zones_ecartees": capture.zones_ecartees,
               "modele": ctx.encodeur.nom}
    base = dict(id_evidence=f"ev:{NOM}:{VERSION}:{hote}", id_candidat=candidat.id_candidat, nom_hote=hote,
                indice=NOM, version_indice=VERSION, calcule_le=calcule_le, provenance=candidat.provenance)
    if not classes or classes[0][1]["similarite"] < SEUIL_SIAMOIS:
        details["confirmations_sans_logo"] = r["confirmations"]   # ex. favicon identique : sans effet sur la valeur
        proche = (f" (la plus proche : {ctx.noms.get(meilleur['domaine'], meilleur['domaine'])}, "
                  f"similarité {_decimal(meilleur['similarite'])}, seuil {_decimal(SEUIL_SIAMOIS)})" if meilleur else "")
        return Evidence(statut=Statut.ABSENT, force=Force.AUCUNE, valeur=0.0, details=details,
                        explication=f"{r['zones'] - r['zones_vides']} zones de logo comparées à {r['refs_comparees']} logos de "
                                    f"référence : aucun reconnu{proche}.", **base)
    domaine, s = classes[0][0], classes[0][1]
    nom = ctx.noms.get(domaine, domaine)
    confirmations = r["confirmations"].get(domaine, {})
    details["siamois"] = s
    details["confirmations"] = confirmations
    details["autres_cibles"] = {d: x["similarite"] for d, x in classes[1:] if x["similarite"] >= SEUIL_SIAMOIS}
    phrase = (f"Logo de {nom} ({domaine}) reconnu par le modèle siamois dans la page"
              f"{', en négatif (clair sur fond sombre)' if s.get('negatif') else ''} "
              f"(similarité {_decimal(s['similarite'])})")
    if confirmations:
        phrase += " ; confirmé par : " + " ; ".join(_CONFIRMATIONS[m](x) for m, x in confirmations.items())
    return Evidence(statut=Statut.CALCULE, force=_force(s["similarite"]), valeur=s["similarite"],
                    cible=f"dom:{domaine}", details=details, explication=phrase + ".", **base)


def _non_calcule(c: Candidate, hote: str, calcule_le: str, pourquoi: str) -> Evidence:
    return Evidence(id_evidence=f"ev:{NOM}:{VERSION}:{hote}", id_candidat=c.id_candidat, nom_hote=hote, indice=NOM,
                    version_indice=VERSION, statut=Statut.NON_CALCULE, raison=Raison.ENTREE_MANQUANTE,
                    calcule_le=calcule_le, provenance=c.provenance, explication=pourquoi)


def evaluer_lot(candidats: list[Candidate], contexte: dict) -> list[Evidence]:
    """contexte["visuel"] : Contexte (construire_contexte()) ; contexte["cibles"] facultatif :
    {id_candidat: {domaines désignés par B01}} pour ne comparer qu'à eux."""
    calcule_le = contexte["calcule_le"]
    ctx: Contexte | None = contexte.get("visuel")
    paires = [(c, h) for c in candidats for h in c.noms_hote]
    if ctx is None or not ctx.banque or ctx.encodeur is None:
        pourquoi = ("Contexte visuel non chargé (visuel.construire_contexte())." if ctx is None
                    else "Banque de logos de référence vide (data/reference/logos/)." if not ctx.banque
                    else "Modèle siamois absent (python -m eidolon.indices.visuel --telecharger-poids).")
        return [_non_calcule(c, h, calcule_le, pourquoi) for c, h in paires]

    def evaluer(capturer) -> list[Evidence]:
        evidences = []
        for c, h in paires:
            if h.startswith("*."):
                evidences.append(_non_calcule(c, h, calcule_le, "Nom joker de certificat : aucune page à ouvrir."))
                continue
            try:
                capture = capturer(h)
            except CaptureImpossible as exc:
                evidences.append(_non_calcule(c, h, calcule_le, f"Capture impossible : {exc}"[:300]))
                continue
            cibles = (contexte.get("cibles") or {}).get(c.id_candidat)
            evidences.append(evaluer_capture(c, h, capture, ctx, calcule_le, cibles))
        return evidences

    if ctx.capturer is not None:
        return evaluer(ctx.capturer)
    if CAPTURES_PARALLELES <= 1 or len(paires) <= 1:
        try:
            with Navigateur() as nav:
                return evaluer(nav.capturer)
        except CaptureImpossible as exc:
            return [_non_calcule(c, h, calcule_le, str(exc)) for c, h in paires]
    return evaluer(_captures_paralleles([h for _, h in paires if not h.startswith("*.")]))


def _captures_paralleles(hotes: list[str], n: int | None = None) -> Callable[[str], "Capture"]:
    """Capture les hôtes par n navigateurs en même temps (un Chromium par fil : l'API synchrone de Playwright ne se
    partage pas entre fils). Les captures attendent surtout le réseau (3 à 15 s par site, CPU presque nul) : en
    parallèle, la phase visuelle est presque n fois plus courte. Rend un capturer qui sert les résultats dans l'ordre
    demandé ; la comparaison aux logos (modèle siamois) reste dans le fil appelant, une page à la fois."""
    import queue
    import threading
    n = max(1, min(n or CAPTURES_PARALLELES, len(hotes)))
    a_faire: "queue.Queue[str | None]" = queue.Queue()
    for h in dict.fromkeys(hotes):                  # un hôte présent deux fois n'est capturé qu'une fois
        a_faire.put(h)
    resultats: dict[str, Capture | CaptureImpossible] = {}
    prets = threading.Condition()

    def ouvrier():
        try:
            with Navigateur() as nav:
                while True:
                    try:
                        h = a_faire.get_nowait()
                    except queue.Empty:
                        return
                    try:
                        r = nav.capturer(h)
                    except CaptureImpossible as exc:
                        r = exc
                    except Exception as exc:        # jamais tout le lot pour une page
                        r = CaptureImpossible(f"{h} : {type(exc).__name__} : {str(exc)[:200]}")
                    with prets:
                        resultats[h] = r
                        prets.notify_all()
        except CaptureImpossible as exc:            # navigateur impossible à lancer : ses hôtes restent à prendre
            with prets:
                resultats.setdefault("", exc)
                prets.notify_all()

    fils = [threading.Thread(target=ouvrier, daemon=True, name=f"b05-capture-{i}") for i in range(n)]
    for f in fils:
        f.start()

    def capturer(h: str) -> Capture:
        with prets:
            while h not in resultats:
                if not any(f.is_alive() for f in fils):   # tous les navigateurs sont tombés
                    raise resultats.get("") or CaptureImpossible(f"{h} : aucun navigateur disponible")
                prets.wait(timeout=1)
            r = resultats[h]
        if isinstance(r, CaptureImpossible):
            raise r
        return r

    return capturer


def main(argv=None) -> None:
    import argparse
    p = argparse.ArgumentParser(description="B05 : ressemblance visuelle (outils)")
    p.add_argument("--telecharger-poids", action="store_true",
                   help=f"télécharge les poids du modèle siamois de Phishpedia dans {POIDS_SIAMOIS}")
    args = p.parse_args(argv)
    if args.telecharger_poids:
        print(telecharger_poids())
    else:
        p.print_help()


if __name__ == "__main__":
    main()
