"""Empreintes et inspection des images (aucune comparaison inter-marques : c'est B05).

- SHA-256 des octets : identité exacte, nom de fichier du stockage.
- pHash (DCT 32→8) et dHash 64 bits sur rendu raster : dédoublonnage et contrôle qualité.
- Les SVG ne sont jamais rendus localement (fichiers non fiables) : dimensions lues dans l'attribut racine
  ou fournies par la source ; les rendus raster viennent de la source (vignettes PNG de Commons).
"""
from __future__ import annotations

import hashlib
import io
import re

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 40_000_000  # garde-fou contre les bombes de décompression

MIME_EXT = {"image/svg+xml": "svg", "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif",
            "image/webp": "webp", "image/x-icon": "ico", "image/vnd.microsoft.icon": "ico",
            "image/tiff": "tif", "image/bmp": "bmp"}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha1(b: bytes) -> str:
    return hashlib.sha1(b).hexdigest()


def sniff_mime(b: bytes) -> str | None:
    head = b[:512].lstrip()
    if b.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if b[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    if b[:4] == b"\x00\x00\x01\x00":
        return "image/x-icon"
    if b[:2] == b"BM":
        return "image/bmp"
    if b[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    low = head.lower()
    if low.startswith(b"<?xml") or low.startswith(b"<svg") or b"<svg" in low[:512]:
        return "image/svg+xml" if b"<svg" in b[:4096].lower() else None
    return None


def svg_dimensions(b: bytes) -> tuple[int | None, int | None]:
    m = re.search(rb"<svg\b[^>]*>", b[:8192], re.I | re.S)
    if not m:
        return None, None
    tag = m.group(0)
    attrs = dict((k.lower(), v) for k, v in re.findall(rb'\b(width|height|viewBox)\s*=\s*"([^"]+)"', tag, re.I))
    num = lambda v: float(re.match(rb"\s*([0-9.]+)", v).group(1)) if v and re.match(rb"\s*[0-9.]+", v) else None
    w, h = num(attrs.get(b"width")), num(attrs.get(b"height"))
    if (w is None or h is None) and b"viewbox" in attrs:
        parts = attrs[b"viewbox"].replace(b",", b" ").split()
        if len(parts) == 4:
            try:
                w, h = float(parts[2]), float(parts[3])
            except ValueError:
                pass
    return (round(w) if w else None), (round(h) if h else None)


# Version 2 (2026-12-03) : fond gris moyen. En v1 (fond blanc), tous les logos blancs sur fond transparent
# devenaient un carré blanc uniforme → même pHash → faux « génériques ». Toute base v1 doit être recalculée.
HASH_VERSION = 2
BG = (128, 128, 128, 255)


def _gray_on_bg(im: Image.Image, size: tuple[int, int]) -> np.ndarray:
    im = im.convert("RGBA")
    bg = Image.new("RGBA", im.size, BG)
    bg.alpha_composite(im)
    return np.asarray(bg.convert("L").resize(size, Image.Resampling.LANCZOS), dtype=np.float64)


def _dct_matrix(n: int) -> np.ndarray:
    k = np.arange(n)
    m = np.cos(np.pi * (2 * k[None, :] + 1) * k[:, None] / (2 * n)) * np.sqrt(2 / n)
    m[0] /= np.sqrt(2)
    return m


_D32 = _dct_matrix(32)


def phash(im: Image.Image) -> str:
    px = _gray_on_bg(im, (32, 32))
    dct = _D32 @ px @ _D32.T
    low = dct[:8, :8].flatten()
    med = np.median(low[1:])
    bits = low > med
    return f"{int(''.join('1' if x else '0' for x in bits), 2):016x}"


def dhash(im: Image.Image) -> str:
    px = _gray_on_bg(im, (9, 8))
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    return f"{int(''.join('1' if x else '0' for x in bits), 2):016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def inspect(b: bytes, declared_mime: str | None = None) -> dict:
    """Décrit un fichier image ; ne lève pas d'exception (erreurs renvoyées dans `decode_error`)."""
    mime = sniff_mime(b) or declared_mime
    out = {"sha256": sha256(b), "sha1": sha1(b), "bytes": len(b), "mime": mime,
           "format": MIME_EXT.get(mime or "", None), "width": None, "height": None,
           "phash": None, "dhash": None, "pixel_std": None, "has_alpha": None, "decode_error": None,
           "hash_version": HASH_VERSION}
    if mime == "image/svg+xml":
        out["width"], out["height"] = svg_dimensions(b)
        return out
    try:
        with Image.open(io.BytesIO(b)) as im:
            if getattr(im, "n_frames", 1) > 1:
                im.seek(0)
            if im.format == "ICO":  # plus grande taille disponible
                sizes = sorted(im.info.get("sizes", []) or [im.size])
                if sizes:
                    im.size = sizes[-1]
            im.load()
            out["width"], out["height"] = im.size
            out["has_alpha"] = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
            out["phash"], out["dhash"] = phash(im), dhash(im)
            out["pixel_std"] = round(float(_gray_on_bg(im, (64, 64)).std()), 2)
            if not out["format"] and im.format:
                out["format"] = im.format.lower()
    except Exception as e:
        out["decode_error"] = f"{type(e).__name__}: {e}"[:200]
    return out
