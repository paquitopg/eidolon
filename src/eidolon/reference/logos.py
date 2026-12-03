"""A09 — Chargeur du référentiel visuel (logos, wordmarks, favicons) livré pour B05.

Lit un ou deux paquets produits par `scripts/51_build_b05_package.py` et récupérés par
`scripts/recuperer_logos.py` (défaut : le plus récent sous data/reference/logos/<livraison>/) :
    public/       droits de redistribution établis (Commons : domaine public, CC0, CC BY/BY-SA avec auteur)
    restricted/   analyse interne seulement (sites officiels, BIMI, LogoTrust) — stockage privé, F02
Aucun algorithme de comparaison visuelle ici : c'est B05 (Dan, Zoé). Les SVG ne sont jamais ouverts : fichiers non
fiables, à rendre en bac à sable.

    from eidolon.reference.logos import LogoReference
    ref = LogoReference()                         # ou LogoReference("data/reference/logos/<livraison>")
    ref.by_domain("www.lemonde.fr")               # sous-domaines ramenés au domaine officiel
    ref.by_entity("a05:senat.fr", image_types=("logo", "wordmark"))
    ref.legitimate_domains(row)                   # tout le groupe si le logo est partagé (attribution_level=group)
    ref.counting_units()                          # lignes, candidats, couples, fichiers : voir docs/data/logos.md
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[3]
DEFAUT = RACINE / "data" / "reference" / "logos"
PAQUETS = ("public", "restricted")
LOGO_TYPES = ("logo", "wordmark")
ICON_TYPES = ("favicon", "app_icon", "icon")


def derniere_livraison(base: Path = DEFAUT) -> Path:
    livraisons = sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
    if not livraisons:
        raise FileNotFoundError(f"aucune livraison sous {base} : lancer `make logos` (scripts/recuperer_logos.py)")
    return livraisons[-1]


class LogoReference:
    def __init__(self, livraison: str | Path | None = None, paquets=PAQUETS):
        self.root = Path(livraison) if livraison else derniere_livraison()
        frames: list[pd.DataFrame] = []
        self.domain_map: dict[str, list[str]] = {}
        self.groups: dict[str, dict] = {}
        self.packages: list[str] = []
        for pkg in paquets:
            d = self.root / pkg
            if not (d / "logos.parquet").exists():
                continue  # ex. paquet restreint non accessible à ce lecteur
            df = pd.read_parquet(d / "logos.parquet")
            df["package"] = pkg
            df["path"] = df["file"].map(lambda f, d=d: str(d / f))
            frames.append(df)
            self.packages.append(pkg)
            self.domain_map.update(json.loads((d / "domain_map.json").read_text(encoding="utf-8")))
            self.groups.update(json.loads((d / "shared_groups.json").read_text(encoding="utf-8")))
        if not frames:
            raise FileNotFoundError(f"aucun paquet lisible dans {self.root} (attendus : {', '.join(paquets)})")
        self.logos = pd.concat(frames, ignore_index=True)
        self._dom_to_entities: dict[str, set[str]] = {}
        for eid, doms in self.domain_map.items():
            for dom in doms:
                self._dom_to_entities.setdefault(dom, set()).add(eid)

    # --- recherche ----------------------------------------------------------------------------------------------
    def official_domain(self, host: str) -> str | None:
        """Domaine officiel connu qui couvre `host` (www.lemonde.fr, abonnes.lemonde.fr → lemonde.fr), sinon None."""
        labels = host.lower().strip().strip(".").split(".")
        for i in range(len(labels) - 1):
            cand = ".".join(labels[i:])
            if cand in self._dom_to_entities:
                return cand
        return None

    def entities_for_domain(self, host: str) -> list[str]:
        dom = self.official_domain(host)
        return sorted(self._dom_to_entities.get(dom, ())) if dom else []

    def by_domain(self, host: str, image_types=None, current_only: bool = False) -> pd.DataFrame:
        dom = self.official_domain(host)
        if dom is None:
            return self.logos.iloc[0:0]
        return self._filter(self.logos[self.logos.official_domain == dom], image_types, current_only)

    def by_entity(self, entity_id: str, image_types=None, current_only: bool = False) -> pd.DataFrame:
        return self._filter(self.logos[self.logos.entity_id == entity_id], image_types, current_only)

    def legitimate_domains(self, row) -> list[str]:
        """Domaines pour lesquels l'image est légitime. Logo partagé par une famille (groupe de presse, Marque de
        l'État) : tous les domaines OBSERVÉS du groupe — jamais une entité seule (la Marianne reste légitime pour
        tout gouv.fr)."""
        if row["attribution_level"] == "group" and isinstance(row["shared_group_domains"], str):
            return json.loads(row["shared_group_domains"])
        return self.domain_map.get(row["entity_id"], [row["official_domain"]])

    @staticmethod
    def _filter(df: pd.DataFrame, image_types, current_only: bool) -> pd.DataFrame:
        if image_types:
            df = df[df.image_type.isin(image_types)]
        if current_only:
            df = df[df.is_current.fillna(1).astype(int) == 1]
        return df

    # --- images -------------------------------------------------------------------------------------------------
    @staticmethod
    def open_raster(row):
        """Image raster (PNG/JPG/ICO/WebP/GIF/BMP) en RGBA ; None pour un SVG (rendu en bac à sable seulement)."""
        if row["mime"] == "image/svg+xml":
            return None
        from PIL import Image  # dépendance chargée seulement si on ouvre une image
        with Image.open(row["path"]) as im:
            return im.convert("RGBA")

    # --- unités de comptage -------------------------------------------------------------------------------------
    def counting_units(self) -> dict:
        """Les nombres que l'on cite ne mesurent pas la même chose (voir docs/data/logos.md, « Unités »)."""
        a = self.logos
        per_pkg = {p: int(a[a.package == p].file.nunique()) for p in self.packages}
        return {
            "rows": len(a),                                                    # (entité, image, rendu)
            "candidates": int(a.candidate_id.nunique()),                      # (entité, image source)
            "extra_rendition_rows": len(a) - int(a.candidate_id.nunique()),   # 2e rendu (SVG + PNG Commons)
            "entity_file_pairs": int(a[["entity_id", "sha256"]].drop_duplicates().shape[0]),
            "duplicate_entity_file_rows": len(a) - int(a[["entity_id", "sha256"]].drop_duplicates().shape[0]),
            "files_per_package": per_pkg,
            "files_sum_of_packages": sum(per_pkg.values()),
            "files_unique": int(a.sha256.nunique()),
            "files_in_both_packages": len(set(a[a.package == "public"].sha256) & set(a[a.package == "restricted"].sha256)),
            "files_shared_by_several_entities": int((a.groupby("sha256").entity_id.nunique() > 1).sum()),
            "entities": int(a.entity_id.nunique()),
            "domains": int(a.official_domain.nunique()),
        }
