"""EID-VISUAL-DATA-01 — Livraison B05 (Dan, Zoé) : paquet PUBLIC + paquet RESTREINT. Aucune comparaison visuelle ici.

data/processed/logos/b05_delivery/<delivery_id>/
  public/       images dont la redistribution est établie (domaine public, CC0, CC BY, CC BY-SA)
                + logos.csv/.parquet, entities.csv, domain_map.json, shared_groups.json, ATTRIBUTIONS.csv,
                  LICENSES.md, README.md, MANIFEST.json (SHA-256 de chaque fichier)
  restricted/   toutes les autres images retenues (sites officiels, BIMI : analyse interne ; LogoTrust : logos des
                titulaires) — même schéma ; stockage PRIVÉ uniquement, sous réserve de validation F02
  examples/load_logos.py   chargement et recherche par domaine / entité (exemple, pas d'algorithme B05)
  COVERAGE.md, coverage.json   couverture réellement exploitable après exclusions
  DELIVERY_COMMANDS.md          commandes de dépôt, à exécuter par Rose APRÈS validation des droits et permissions

Référentiel B05 par défaut (exclusions) : seulement `auto_accepted` et `validated` ; jamais `needs_review`,
`rejected` (dont images génériques : CMS par défaut, marques d'annonceurs, liste de refus), ni images
« other » (images sociales), ni photos (purgées par la minimisation F02).
Logos partagés : une image commune à plusieurs domaines d'une même famille (groupe de presse, Marque de l'État)
porte `attribution_level = group` et la liste `shared_group_domains` : une correspondance avec elle désigne
l'ensemble des domaines du groupe, jamais une entité seule.

Usage : .venv/bin/python -I scripts/51_build_b05_package.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

from logos_lib import VERSION  # noqa: E402
from logos_lib.rights import REDISTRIBUTABLE  # noqa: E402
from logos_lib.store import LOGO_INDEX_SQL, Store  # noqa: E402

LAB = HERE.parent
OUT = LAB / "data" / "processed" / "logos"
B05_STATUSES = ("auto_accepted", "validated")
LOGO_TYPES = ("logo", "wordmark")
ICON_TYPES = ("favicon", "app_icon", "icon")
COLS = ["entity_id", "entity_name", "entity_type", "country", "official_domain", "qid", "source",
        "source_property", "extraction_origin", "image_type", "rendition", "file", "format", "mime", "width",
        "height", "bytes", "is_current", "start_time", "end_time", "statement_rank", "attribution_level",
        "shared_group_id", "shared_group_kind", "shared_group_domains", "rights_class", "redistributable",
        "license_short", "license_url", "artist", "legal_restrictions", "provenance_url", "image_url",
        "host_is_official", "retrieved_at", "expires_at", "sha256", "phash", "dhash", "validation_status",
        "validation_flags", "candidate_id"]

LICENSE_URLS = {
    "Public domain": "https://creativecommons.org/publicdomain/mark/1.0/",
    "CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def select(st: Store) -> pd.DataFrame:
    idx = pd.read_sql_query(LOGO_INDEX_SQL, st.con)
    sel = idx[idx.validation_status.isin(B05_STATUSES) & (idx.image_type != "other")].copy()
    groups = pd.read_sql_query("SELECT sha256, group_id, kind, domains FROM shared_logo_groups", st.con) \
        if st.q("SELECT name FROM sqlite_master WHERE name='shared_logo_groups'") else \
        pd.DataFrame(columns=["sha256", "group_id", "kind", "domains"])
    g = groups.set_index("sha256")
    sel["shared_group_id"] = sel.sha256.map(g["group_id"]) if len(g) else None
    sel["shared_group_kind"] = sel.sha256.map(g["kind"]) if len(g) else None
    sel["shared_group_domains"] = sel.sha256.map(g["domains"]) if len(g) else None
    # garde-fou : un groupe générique ou non tranché ne doit jamais atteindre le référentiel
    sel = sel[~sel.shared_group_kind.isin(["generic", "unreviewed"])]
    sel["attribution_level"] = sel.shared_group_kind.map(lambda k: "group" if k == "family" else "entity")
    # redistribution « établie » : licence libre ET, pour CC BY / BY-SA, auteur connu (attribution possible)
    # (un simple « crédit » de source, ex. « Twitter (Now X) », ne désigne pas l'auteur : insuffisant)
    attribution_ok = (sel.rights_class != "free_attribution") | (sel.artist.fillna("").str.strip() != "")
    sel["redistributable"] = sel.rights_class.isin(REDISTRIBUTABLE) & attribution_ok
    sel["file"] = sel.local_path.map(lambda p: f"images/{Path(p).name}")
    return sel


def write_package(st: Store, rows: pd.DataFrame, dest: Path, kind: str, delivery_id: str, ents: pd.DataFrame) -> dict:
    (dest / "images").mkdir(parents=True)
    for src, f in rows[["local_path", "file"]].drop_duplicates("file").itertuples(index=False):
        shutil.copy2(st.images_dir / src, dest / f)
    logos = rows[COLS].sort_values(["entity_id", "source", "image_type", "rendition"])
    logos.to_csv(dest / "logos.csv", index=False)
    logos.to_parquet(dest / "logos.parquet", index=False)
    e = ents.copy()
    e["n_images"] = e.entity_id.map(logos.groupby("entity_id").size()).fillna(0).astype(int)
    e["has_full_logo"] = e.entity_id.isin(set(logos[logos.image_type.isin(LOGO_TYPES)].entity_id))
    e["has_favicon_or_icon"] = e.entity_id.isin(set(logos[logos.image_type.isin(ICON_TYPES)].entity_id))
    e.to_csv(dest / "entities.csv", index=False)
    dmap = ents.groupby("entity_id")["domain"].apply(lambda s: sorted(set(s))).to_dict()
    (dest / "domain_map.json").write_text(json.dumps(dmap, ensure_ascii=False, indent=1))
    sg = logos[logos.shared_group_id.notna()].groupby("shared_group_id").agg(
        kind=("shared_group_kind", "first"), domains=("shared_group_domains", "first"),
        files=("file", lambda x: sorted(set(x))))
    (dest / "shared_groups.json").write_text(json.dumps(
        {k: {"kind": r.kind, "domains": json.loads(r.domains), "files": r.files} for k, r in sg.iterrows()},
        ensure_ascii=False, indent=1))
    files = logos.drop_duplicates("file")
    if kind == "public":
        attr = files[["file", "sha256", "license_short", "license_url", "artist", "provenance_url",
                      "legal_restrictions"]].copy()
        attr["license_url"] = attr.apply(lambda r: r.license_url or LICENSE_URLS.get(r.license_short, ""), axis=1)
        attr.to_csv(dest / "ATTRIBUTIONS.csv", index=False)
        lic = files.license_short.fillna("?").value_counts()
        (dest / "LICENSES.md").write_text(
            "# Licences des images du paquet public\n\n" +
            "\n".join(f"- {k} : {v} fichiers" for k, v in lic.items()) +
            "\n\nAttribution fichier par fichier : `ATTRIBUTIONS.csv` (auteur, licence, page Commons). "
            "CC BY / CC BY-SA : créditer l'auteur, indiquer la licence et les modifications ; CC BY-SA : "
            "partager les dérivés à l'identique. Domaine public / CC0 : aucune condition de droit d'auteur.\n\n"
            "**Marques** : tous ces logos sont des marques déposées de leurs titulaires. La licence de droit "
            "d'auteur n'autorise aucun usage de marque : n'utiliser qu'à des fins d'analyse et de documentation, "
            "sans jamais suggérer une affiliation ou une approbation.\n")
    readme = PACKAGE_README.format(kind=kind.upper(), delivery_id=delivery_id, version=VERSION,
                                   n_files=len(files), n_rows=len(logos), n_entities=logos.entity_id.nunique(),
                                   n_domains=logos.official_domain.nunique(),
                                   storage=PUBLIC_NOTE if kind == "public" else RESTRICTED_NOTE)
    (dest / "README.md").write_text(readme)
    counts = {"rows": len(logos), "files": len(files), "entities": int(logos.entity_id.nunique()),
              "domains": int(logos.official_domain.nunique()),
              "by_source": logos.drop_duplicates("candidate_id").source.value_counts().to_dict(),
              "by_image_type": logos.drop_duplicates("candidate_id").image_type.value_counts().to_dict(),
              "by_rights_class_files": files.rights_class.value_counts().to_dict(),
              "by_attribution_level": logos.drop_duplicates("candidate_id").attribution_level.value_counts().to_dict(),
              "earliest_expiry": logos.expires_at.dropna().min() if logos.expires_at.notna().any() else None}
    manifest = {"package": kind, "delivery_id": delivery_id, "pipeline_version": VERSION,
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "selection": {"validation_status": list(B05_STATUSES), "excluded": [
                    "needs_review", "rejected (génériques, corrompus, non libres)", "image_type=other",
                    "groupes partagés generic/unreviewed", "photos (purgées, minimisation F02)"],
                    "rights": "redistribuables seulement" if kind == "public" else "non redistribuables"},
                "counts": counts}
    (dest / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1, default=str))
    sums = {str(p.relative_to(dest)): sha256_file(p) for p in sorted(dest.rglob("*"))
            if p.is_file() and p.name != "SHA256SUMS"}
    (dest / "SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k, v in sums.items()))
    return counts


PUBLIC_NOTE = ("Paquet **public** : uniquement des images dont la redistribution est établie (Wikimedia Commons : "
               "domaine public, CC0, CC BY, CC BY-SA). Publication possible après validation, avec `ATTRIBUTIONS.csv` "
               "et `LICENSES.md`. Le droit des marques reste applicable.")
RESTRICTED_NOTE = ("Paquet **restreint** : images collectées sur les sites officiels et via BIMI (analyse interne au "
                   "titre de l'exception de fouille, réserves respectées) et logos LogoTrust (droits des "
                   "titulaires). **Interdit en diffusion** ; stockage privé uniquement (jamais sous "
                   "`s3://paquitop/eidolon/`, lisible en anonyme), sous réserve de validation F02 (Chiara). "
                   "Conservation : `expires_at` (30 jours par défaut, F02 §4), puis purge.")

PACKAGE_README = """# Référentiel visuel B05 — paquet {kind} ({delivery_id})

Produit par EID-VISUAL-DATA-01 (`{version}`) pour B05 (Dan, Zoé). Données seulement : aucun algorithme de
comparaison fourni. {n_files} fichiers, {n_rows} lignes, {n_entities} entités, {n_domains} domaines.

{storage}

## Fichiers
- `images/<sha256>.<ext>` : PNG, SVG, ICO, JPG, WebP… ; **SVG = non fiable, à rendre en bac à sable** ;
  `rendition = png_raster` = rendu PNG 512 px fourni par Commons (à préférer pour les SVG Commons).
- `logos.csv` / `logos.parquet` : une ligne par (entité, image) ; `entities.csv` ; `domain_map.json`
  (entité → domaines officiels) ; `shared_groups.json` (logos communs à une famille de domaines) ;
  `MANIFEST.json` ; `SHA256SUMS` (`shasum -a 256 -c SHA256SUMS`).

## Règles d'usage
- `image_type` : `logo`, `wordmark` (logos complets) ; `favicon`, `app_icon`, `icon` (icônes).
- `attribution_level = group` : image partagée par plusieurs domaines d'une même famille (groupe de presse,
  Marque de l'État). Une ressemblance avec elle renvoie à **tous** les domaines de `shared_group_domains` ; ne
  jamais la rattacher à une seule entité. À l'inverse, cette image sur un domaine **hors** du groupe est un indice.
  `shared_group_domains` ne liste que les membres **observés** : la Marianne (Marque de l'État) reste légitime pour
  tout domaine `gouv.fr`, un logo de groupe de presse pour les autres titres du groupe. Revue des groupes :
  `scripts/logos_lib/review/shared_groups_review.csv` (décisions tracées, à confirmer).
- `is_current = 0` / `end_time` : logo historique (les usurpateurs réutilisent aussi d'anciens logos).
- Une ressemblance visuelle est un indice, jamais une preuve d'usurpation.

Exemple de chargement : `examples/load_logos.py` (racine de la livraison).
"""

EXAMPLE = '''"""Exemple : charger le référentiel visuel B05 et retrouver les logos par domaine ou par entité.

    python load_logos.py <dossier_livraison> lemonde.fr
    python load_logos.py <dossier_livraison> --entity a05:senat.fr

Dépendances : pandas, pyarrow, pillow. Aucun algorithme de comparaison : c'est le travail de B05.
Les SVG ne sont JAMAIS ouverts ici (fichiers non fiables : rendu en bac à sable uniquement).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from PIL import Image


class LogoReference:
    def __init__(self, delivery_dir: str | Path, packages=("public", "restricted")):
        self.root = Path(delivery_dir)
        frames, self.domain_map, self.groups = [], {}, {}
        for pkg in packages:
            d = self.root / pkg
            if not (d / "logos.parquet").exists():
                continue  # ex. paquet restreint non fourni à ce lecteur
            df = pd.read_parquet(d / "logos.parquet")
            df["package"] = pkg
            df["path"] = df["file"].map(lambda f, d=d: str(d / f))
            frames.append(df)
            self.domain_map.update(json.loads((d / "domain_map.json").read_text()))
            self.groups.update(json.loads((d / "shared_groups.json").read_text()))
        self.logos = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        self._dom_to_entities: dict[str, set[str]] = {}
        for eid, doms in self.domain_map.items():
            for dom in doms:
                self._dom_to_entities.setdefault(dom, set()).add(eid)

    # --- recherche -------------------------------------------------------------------------------------------
    def official_domain(self, host: str) -> str | None:
        """Domaine officiel connu qui couvre `host` (www.lemonde.fr, abonnes.lemonde.fr → lemonde.fr)."""
        labels = host.lower().strip(".").split(".")
        for i in range(len(labels) - 1):
            cand = ".".join(labels[i:])
            if cand in self._dom_to_entities:
                return cand
        return None

    def by_domain(self, host: str, image_types=None, current_only=False) -> pd.DataFrame:
        dom = self.official_domain(host)
        if dom is None:
            return self.logos.iloc[0:0]
        return self._filter(self.logos[self.logos.official_domain == dom], image_types, current_only)

    def by_entity(self, entity_id: str, image_types=None, current_only=False) -> pd.DataFrame:
        return self._filter(self.logos[self.logos.entity_id == entity_id], image_types, current_only)

    def legitimate_domains(self, row) -> list[str]:
        """Domaines pour lesquels cette image est légitime : tout le groupe si `attribution_level == group`."""
        if row["attribution_level"] == "group" and isinstance(row["shared_group_domains"], str):
            return json.loads(row["shared_group_domains"])
        return self.domain_map.get(row["entity_id"], [row["official_domain"]])

    @staticmethod
    def _filter(df, image_types, current_only):
        if image_types:
            df = df[df.image_type.isin(image_types)]
        if current_only:
            df = df[df.is_current.fillna(1).astype(int) == 1]
        return df

    # --- images ----------------------------------------------------------------------------------------------
    @staticmethod
    def open_raster(row) -> Image.Image | None:
        """Ouvre une image raster (PNG/JPG/ICO/WebP/GIF) en RGBA ; None pour un SVG (à rendre en bac à sable)."""
        if row["mime"] == "image/svg+xml":
            return None
        with Image.open(row["path"]) as im:
            return im.convert("RGBA")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return
    ref = LogoReference(argv[0])
    print(f"{len(ref.logos)} lignes, {ref.logos.entity_id.nunique()} entités, "
          f"paquets : {sorted(ref.logos.package.unique())}")
    if argv[1] == "--entity":
        rows = ref.by_entity(argv[2])
    else:
        rows = ref.by_domain(argv[1])
        print("domaine officiel :", ref.official_domain(argv[1]))
    for _, r in rows.iterrows():
        im = ref.open_raster(r)
        size = f"{im.width}x{im.height}" if im else "SVG (non rendu)"
        print(f"  {r.entity_id:28} {r.image_type:9} {r.source:14} {r.rendition:10} {size:16} "
              f"{r.attribution_level:6} légitime pour {ref.legitimate_domains(r)[:4]} ({r.package}, "
              f"{r.rights_class})")


if __name__ == "__main__":
    main(sys.argv[1:])
'''


def coverage(ents: pd.DataFrame, pub: pd.DataFrame, res: pd.DataFrame, st: Store) -> dict:
    allr = pd.concat([pub, res])

    def cov(df_e, logos):
        out = {}
        n = len(df_e)
        for name, lg in (("public", pub), ("public+restricted", logos)):
            have = set(lg.entity_id)
            full = set(lg[lg.image_type.isin(LOGO_TYPES)].entity_id)
            icon = set(lg[lg.image_type.isin(ICON_TYPES)].entity_id)
            out[name] = {"n": n, "any": int(df_e.entity_id.isin(have).sum()),
                         "full_logo": int(df_e.entity_id.isin(full).sum()),
                         "favicon_or_icon": int(df_e.entity_id.isin(icon).sum())}
        return out
    res_ = {"unique_domains": {"referenced": int(ents.domain.nunique()),
                               "public": int(pub.official_domain.nunique()),
                               "public+restricted": int(allr.official_domain.nunique())},
            "overall": cov(ents, allr),
            "by_referential": {k: cov(g, allr) for k, g in ents.groupby("referential")},
            "by_entity_type": {k: cov(g, allr) for k, g in ents.groupby("entity_type")}}
    cp = ents[ents.referential == "cppap"]
    res_["cppap_registered"] = {str(k): cov(g, allr) for k, g in cp.groupby("cppap_registered", dropna=False)}
    reg = cp[cp.cppap_registered == 1]
    res_["cppap_registered_by_scope"] = {str(k): cov(g, allr) for k, g in reg.groupby("media_scope", dropna=False)}
    # effet des exclusions et des 46 fichiers Commons non téléchargés
    idx = pd.read_sql_query(LOGO_INDEX_SQL, st.con)
    usable_before = set(idx[idx.validation_status.isin(["auto_accepted", "needs_review", "validated"])].entity_id)
    res_["exclusions"] = {
        "entities_usable_before_exclusions": len(usable_before),
        "entities_after_exclusions": int(allr.entity_id.nunique()),
        "entities_lost": sorted(usable_before - set(allr.entity_id))[:50],
        "n_entities_lost": len(usable_before - set(allr.entity_id))}
    blocked = st.q("""SELECT DISTINCT c.entity_id FROM logo_candidates c JOIN validation v USING(candidate_id)
                      JOIN commons_files cf ON cf.commons_file=c.source_ref
                      WHERE v.status='not_downloaded' AND cf.is_free=1 AND cf.missing=0""")
    blocked_ids = {r["entity_id"] for r in blocked}
    res_["commons_blocked"] = {"entities_with_blocked_file": len(blocked_ids),
                               "of_which_without_any_other_image": len(blocked_ids - set(allr.entity_id)),
                               "entities": sorted(blocked_ids - set(allr.entity_id))}
    res_["images"] = {
        "public_files": int(pub.file.nunique()), "restricted_files": int(res.file.nunique()),
        "full_logo_candidates": int(allr.drop_duplicates("candidate_id").image_type.isin(LOGO_TYPES).sum()),
        "favicon_or_icon_candidates": int(allr.drop_duplicates("candidate_id").image_type.isin(ICON_TYPES).sum()),
        "group_attributed_candidates": int((allr.drop_duplicates("candidate_id").attribution_level == "group").sum())}
    return res_


def _pct(a, n):
    return f"{a} ({100 * a / n:.1f} %)" if n else "—"


def coverage_md(c: dict, delivery_id: str) -> str:
    L = [f"# Couverture exploitable B05 — {delivery_id}", "",
         "Après exclusions : seulement `auto_accepted`/`validated` ; sans images génériques (CMS par défaut, "
         "marques tierces), sans groupes partagés non tranchés, sans images sociales ni photos, sans `needs_review`.",
         "", f"Domaines uniques : {c['unique_domains']['referenced']} référencés · "
         f"**{c['unique_domains']['public+restricted']} exploitables** (public + restreint) · "
         f"{c['unique_domains']['public']} dans le paquet public.", "",
         "| Périmètre | Entités | Public : ≥ 1 image | Public + restreint : ≥ 1 image | logo complet | favicon / icône |",
         "|---|---:|---:|---:|---:|---:|"]

    def row(name, b):
        p, a = b["public"], b["public+restricted"]
        L.append(f"| {name} | {a['n']} | {_pct(p['any'], p['n'])} | {_pct(a['any'], a['n'])} | "
                 f"{_pct(a['full_logo'], a['n'])} | {_pct(a['favicon_or_icon'], a['n'])} |")
    row("**Total**", c["overall"])
    for k, b in c["by_referential"].items():
        row(f"référentiel {k.upper()}", b)
    for k, b in c["by_entity_type"].items():
        row(f"type `{k}`", b)
    for k, b in c["cppap_registered"].items():
        row(f"CPPAP inscrit = {'oui' if k in ('1', '1.0', 'True') else 'non'}", b)
    for k, b in c["cppap_registered_by_scope"].items():
        row(f"CPPAP inscrit · portée `{k}`", b)
    ex, cb, im = c["exclusions"], c["commons_blocked"], c["images"]
    L += ["", "A06 : référentiel vide à la date de la livraison (aucune entité).", "",
          "## Effet des exclusions", "",
          f"- entités avec ≥ 1 image utilisable avant exclusions : {ex['entities_usable_before_exclusions']} ; "
          f"après : {ex['entities_after_exclusions']} (−{ex['n_entities_lost']}).",
          f"- fichiers Commons bloqués par Wikimedia (non relancés) : {cb['entities_with_blocked_file']} entités "
          f"concernées, dont **{cb['of_which_without_any_other_image']}** sans aucune autre image : "
          f"{', '.join(cb['entities']) or '—'}.", "",
          "## Images", "",
          f"- paquet public : {im['public_files']} fichiers ; paquet restreint : {im['restricted_files']} fichiers",
          f"- logos complets : {im['full_logo_candidates']} ; favicons / icônes : {im['favicon_or_icon_candidates']}",
          f"- images attribuées à un groupe (logos partagés) : {im['group_attributed_candidates']}", ""]
    return "\n".join(L)


DELIVERY_COMMANDS = """# Livraison B05 — commandes de dépôt (à exécuter par Rose, APRÈS validation des droits et des permissions)

Livraison `{delivery_id}` — rien n'a été déposé ni commité. Toutes les commandes S3 passent par la fonction de
l'équipe **`eidolon_s3`** (profil dédié `eidolon-sspcloud`, endpoint SSPCloud) ; jamais `aws` avec les identifiants
par défaut, jamais AWS Talia. Les vérifications utilisent le worktree A09 (`scripts/recuperer_logos.py`,
`scripts/verifier_acces_s3.py`).

## Préconditions (toutes requises)
1. **Droits (Chiara, F02)** : le paquet `public/` ne contient que des fichiers redistribuables
   (`free_pd`, `free_attribution` avec auteur) ; attributions et licences jointes.
2. **Paquet restreint (Chiara, F02 ; Paco pour le bucket)** : stockage privé, personnes autorisées (Dan, Zoé),
   conservation 30 jours (`expires_at`, première échéance {expiry}), puis purge.
3. Fonction `eidolon_s3` définie dans le terminal et identifiants valides.

```bash
ID={delivery_id}
LIV={lab}/{rel}                    # livraison (hors repo)
A09=<chemin du worktree A09>       # ex. ~/Desktop/autre/ArteTeam/eidolon-a09
PUB=s3://paquitop/eidolon/reference/logos/$ID
PRIV=s3://paquitop/eidolon-prive/reference/logos/$ID
```

## 1. Vérifications locales (SHA-256 et droits)
```bash
cd "$A09"
make logos VERIFIER="$LIV/public"        # attendu : conforme (contrôle aussi que les droits sont redistribuables)
make logos VERIFIER="$LIV/restricted"    # attendu : conforme
```

## 2. Paquet public → `eidolon/` (lisible en anonyme)
```bash
cd "$LIV"
eidolon_s3 s3 ls "$PUB/"                                              # attendu : rien (préfixe neuf)
eidolon_s3 s3 cp public "$PUB/public" --recursive --dryrun | wc -l    # attendu : {n_public}
eidolon_s3 s3 cp public "$PUB/public" --recursive
eidolon_s3 s3 cp examples "$PUB/examples" --recursive
eidolon_s3 s3 cp COVERAGE.md "$PUB/COVERAGE.md"
# relecture ANONYME + SHA-256 de chaque fichier après téléchargement (dans data/, ignoré par Git)
cd "$A09" && rm -rf "data/reference/logos/$ID/public" && make logos LIVRAISON=$ID   # attendu : … public : conforme
```

## 3. Paquet restreint → `eidolon-prive/` (privé)

### 3a. Permissions effectives AVANT tout dépôt de données
Un échec du listing anonyme ne suffit pas. On analyse la politique du bucket, en se méfiant de
`paquitop/eidolon*` sans « / », qui couvrirait aussi `eidolon-prive/`. On sonde ensuite anonymement un objet
témoin réellement présent.
```bash
cd "$A09"
if eidolon_s3 s3api get-bucket-policy --bucket paquitop --output json > /tmp/a09_politique.json 2> /tmp/a09_politique.err
then echo "politique lue"
elif grep -q NoSuchBucketPolicy /tmp/a09_politique.err; then : > /tmp/a09_politique.json; echo "aucune politique de bucket"
else cat /tmp/a09_politique.err; echo "STOP : politique illisible, ne rien déposer"; fi
eidolon_s3 s3api get-bucket-acl --bucket paquitop          # ne doit montrer aucune autorisation AllUsers / AuthenticatedUsers
printf 'objet témoin A09, sans donnée\\n' > /tmp/TEMOIN_ACCES.txt
eidolon_s3 s3 cp /tmp/TEMOIN_ACCES.txt "$PRIV/TEMOIN_ACCES.txt"
.venv/bin/python -I scripts/verifier_acces_s3.py --politique /tmp/a09_politique.json \\
    --cle eidolon-prive/reference/logos/$ID/TEMOIN_ACCES.txt --sonder
# attendu : sondes GET/HEAD → 403, LIST → 403 ou 404, « RÉSULTAT : préfixe privé »
# sinon : eidolon_s3 s3 rm "$PRIV/TEMOIN_ACCES.txt" ; STOP, prévenir Paco
```

### 3b. Dépôt puis contrôle
```bash
cd "$LIV"
eidolon_s3 s3 cp restricted "$PRIV/restricted" --recursive --dryrun | wc -l    # attendu : {n_restricted}
eidolon_s3 s3 cp restricted "$PRIV/restricted" --recursive
eidolon_s3 s3 cp examples "$PRIV/examples" --recursive
cd "$A09"
.venv/bin/python -I scripts/verifier_acces_s3.py --politique /tmp/a09_politique.json \\
    --cle eidolon-prive/reference/logos/$ID/restricted/SHA256SUMS --sonder      # toujours privé, sur un vrai fichier
eidolon_s3 s3 rm "$PRIV/TEMOIN_ACCES.txt"
# relecture authentifiée + SHA-256 après téléchargement
rm -rf "data/reference/logos/$ID/restricted"
eidolon_s3 s3 cp "$PRIV/restricted" "data/reference/logos/$ID/restricted" --recursive
make logos VERIFIER="data/reference/logos/$ID/restricted"                        # attendu : conforme
```

## 4. Purge F02 du paquet restreint (échéance {expiry})
```bash
eidolon_s3 s3 rm "$PRIV" --recursive
eidolon_s3 s3 ls "$PRIV/"                                   # attendu : rien
cd {lab} && .venv/bin/python -I scripts/50_collect_logos.py --stages purge,qc,report
rm -rf "$LIV/restricted" "$A09/data/reference/logos/$ID/restricted"
```

## 5. Pour Dan et Zoé (depuis le repo, après fusion de la PR A09)
```bash
make logos LIVRAISON=$ID                     # paquet public, sans identifiants, SHA-256 vérifiés
# paquet restreint : copie par une personne autorisée avec eidolon_s3 (§ 3b), puis
make logos VERIFIER=data/reference/logos/$ID/restricted
.venv/bin/python -c "from eidolon.reference.logos import LogoReference as R; r=R(); print(r.counting_units())"
```
Aucun dépôt Git : images, paquets, base SQLite et Parquet ne vont jamais dans le repo (`data/` est ignoré).
"""


def write_commands(root: Path) -> None:
    n_pub = sum(1 for p in (root / "public").rglob("*") if p.is_file())
    n_res = sum(1 for p in (root / "restricted").rglob("*") if p.is_file())
    m = json.loads((root / "restricted" / "MANIFEST.json").read_text(encoding="utf-8"))
    rel = root.relative_to(LAB) if root.is_relative_to(LAB) else root
    (root / "DELIVERY_COMMANDS.md").write_text(DELIVERY_COMMANDS.format(
        rel=str(rel), lab=str(LAB), delivery_id=root.name, n_public=n_pub, n_restricted=n_res,
        expiry=m["counts"].get("earliest_expiry")), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=OUT / "logo_ref.sqlite")
    ap.add_argument("--images-dir", type=Path, default=OUT / "images")
    ap.add_argument("--out", type=Path, default=OUT / "b05_delivery")
    ap.add_argument("--commandes-seulement", type=Path, default=None,
                    help="réécrire seulement DELIVERY_COMMANDS.md d'une livraison existante")
    args = ap.parse_args()
    if args.commandes_seulement:
        write_commands(args.commandes_seulement.resolve())
        return
    st = Store(args.db, args.images_dir)
    sel = select(st)
    ents = pd.read_sql_query("""SELECT e.entity_id, e.entity_name, e.entity_type, e.country, e.seed_source AS referential,
                                       e.seed_version, d.domain, json_extract(e.attrs,'$.media_scope') AS media_scope,
                                       json_extract(e.attrs,'$.any_registered_at_snapshot') AS cppap_registered
                                FROM entities e JOIN entity_domains d USING(entity_id) ORDER BY e.entity_id""", st.con)
    delivery_id = f"{VERSION}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    root = args.out / delivery_id
    pub, res = sel[sel.redistributable], sel[~sel.redistributable]
    counts = {"public": write_package(st, pub, root / "public", "public", delivery_id, ents),
              "restricted": write_package(st, res, root / "restricted", "restricted", delivery_id, ents)}
    (root / "examples").mkdir()
    (root / "examples" / "load_logos.py").write_text(EXAMPLE)
    cov = coverage(ents, pub, res, st)
    (root / "coverage.json").write_text(json.dumps(cov, ensure_ascii=False, indent=1, default=str))
    (root / "COVERAGE.md").write_text(coverage_md(cov, delivery_id))
    write_commands(root)
    (root / "README.md").write_text(
        f"# Livraison B05 — {delivery_id}\n\n- `public/` : {counts['public']['files']} fichiers redistribuables\n"
        f"- `restricted/` : {counts['restricted']['files']} fichiers (stockage privé, F02)\n"
        "- `examples/load_logos.py` : chargement, recherche par domaine / entité\n"
        "- `COVERAGE.md` : couverture exploitable après exclusions\n"
        "- `DELIVERY_COMMANDS.md` : dépôt après validation des droits et permissions\n")
    st.close()
    print(json.dumps({"delivery": str(root.relative_to(LAB)), **counts,
                      "unique_domains": cov["unique_domains"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
