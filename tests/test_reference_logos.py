"""A09 — chargeur du référentiel visuel et vérification des paquets (livraison synthétique, sans réseau)."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

from eidolon.reference.logos import LogoReference, derniere_livraison

RACINE = Path(__file__).resolve().parents[1]
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>'


def _png(color) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (32, 32), color).save(buf, "PNG")
    return buf.getvalue()


def _row(**kw):
    base = {"entity_id": "dom:media.fr", "entity_name": "Média", "entity_type": "media_fr", "country": "FR",
            "official_domain": "media.fr", "qid": None, "source": "site", "source_property": "x",
            "extraction_origin": "link[rel=icon]", "image_type": "favicon", "rendition": "original", "format": "png",
            "mime": "image/png", "width": 32, "height": 32, "bytes": 1, "is_current": 1, "start_time": None,
            "end_time": None, "statement_rank": None, "attribution_level": "entity", "shared_group_id": None,
            "shared_group_kind": None, "shared_group_domains": None, "rights_class": "internal_analysis_only",
            "redistributable": False, "license_short": None, "license_url": None, "artist": None,
            "legal_restrictions": None, "provenance_url": None, "image_url": "u", "host_is_official": 1,
            "retrieved_at": "t", "expires_at": None, "phash": None, "dhash": None,
            "validation_status": "auto_accepted", "validation_flags": "[]"}
    base.update(kw)
    return base


def _package(dest: Path, kind: str, rows: list[dict], blobs: dict[str, bytes], dmap: dict, groups: dict) -> None:
    (dest / "images").mkdir(parents=True)
    for r in rows:
        b = blobs[r["candidate_id"]]
        r["sha256"] = hashlib.sha256(b).hexdigest()
        r["file"] = f"images/{r['sha256']}.{r['format']}"
        (dest / r["file"]).write_bytes(b)
    df = pd.DataFrame(rows)
    df.to_parquet(dest / "logos.parquet", index=False)
    (dest / "domain_map.json").write_text(json.dumps(dmap))
    (dest / "shared_groups.json").write_text(json.dumps(groups))
    files = df.drop_duplicates("file")
    (dest / "MANIFEST.json").write_text(json.dumps({"package": kind, "counts": {
        "files": len(files), "by_rights_class_files": files.rights_class.value_counts().to_dict()}}))
    sums = {str(p.relative_to(dest)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(dest.rglob("*")) if p.is_file()}
    (dest / "SHA256SUMS").write_text("".join(f"{h}  {c}\n" for c, h in sums.items()))


@pytest.fixture()
def livraison(tmp_path):
    root = tmp_path / "logo-ref-test"
    fam = json.dumps(["agri1.fr", "agri2.fr"])
    dmap = {"dom:media.fr": ["media.fr"], "dom:agri1.fr": ["agri1.fr"], "dom:agri2.fr": ["agri2.fr"]}
    _package(root / "public", "public", [
        _row(candidate_id="p1", source="wikidata_p154", image_type="wordmark", mime="image/svg+xml", format="svg",
             rights_class="free_pd", redistributable=True),
        _row(candidate_id="p2", source="wikidata_p154", image_type="wordmark", rendition="png_raster",
             rights_class="free_pd", redistributable=True)],
        {"p1": SVG, "p2": _png((200, 0, 0, 255))}, dmap, {})
    _package(root / "restricted", "restricted", [
        _row(candidate_id="r1"),
        _row(candidate_id="r2", extraction_origin="default:/favicon.ico"),      # même fichier, autre chemin
        _row(candidate_id="g1", entity_id="dom:agri1.fr", official_domain="agri1.fr", attribution_level="group",
             shared_group_id="g_x", shared_group_kind="family", shared_group_domains=fam),
        _row(candidate_id="g2", entity_id="dom:agri2.fr", official_domain="agri2.fr", attribution_level="group",
             shared_group_id="g_x", shared_group_kind="family", shared_group_domains=fam)],
        {"r1": _png((0, 0, 200, 255)), "r2": _png((0, 0, 200, 255)), "g1": _png((0, 150, 0, 255)),
         "g2": _png((0, 150, 0, 255))}, dmap, {"g_x": {"kind": "family", "domains": ["agri1.fr", "agri2.fr"]}})
    return root


def test_by_domain_normalises_subdomains(livraison):
    ref = LogoReference(livraison)
    assert ref.official_domain("abonnes.MEDIA.fr.") == "media.fr"
    assert ref.official_domain("media.fr.evil.com") is None
    rows = ref.by_domain("www.media.fr")
    assert set(rows.candidate_id) == {"p1", "p2", "r1", "r2"}
    assert set(ref.by_domain("www.media.fr", image_types=("wordmark",)).package) == {"public"}
    assert ref.by_domain("inconnu.fr").empty


def test_shared_family_logo_is_legitimate_for_the_whole_group(livraison):
    ref = LogoReference(livraison)
    row = ref.by_entity("dom:agri1.fr").iloc[0]
    assert ref.legitimate_domains(row) == ["agri1.fr", "agri2.fr"]
    assert ref.legitimate_domains(ref.by_entity("dom:media.fr").iloc[0]) == ["media.fr"]


def test_svg_never_opened_raster_opened(livraison):
    ref = LogoReference(livraison)
    rows = ref.by_domain("media.fr")
    assert ref.open_raster(rows[rows.mime == "image/svg+xml"].iloc[0]) is None
    assert ref.open_raster(rows[rows.candidate_id == "r1"].iloc[0]).size == (32, 32)


def test_counting_units(livraison):
    u = LogoReference(livraison).counting_units()
    assert u["rows"] == 6 and u["candidates"] == 6
    assert u["entity_file_pairs"] == 5 and u["duplicate_entity_file_rows"] == 1   # r1 / r2 : même fichier
    assert u["files_unique"] == 4 and u["files_sum_of_packages"] == 4
    assert u["files_shared_by_several_entities"] == 1                            # logo de famille
    assert u["entities"] == 3


def test_public_package_alone(livraison):
    ref = LogoReference(livraison, paquets=("public",))
    assert ref.packages == ["public"] and set(ref.logos.rights_class) == {"free_pd"}


def test_derniere_livraison(tmp_path, livraison):
    assert derniere_livraison(livraison.parent) == livraison
    with pytest.raises(FileNotFoundError):
        derniere_livraison(tmp_path / "vide")


def _recuperer():
    spec = importlib.util.spec_from_file_location("recuperer_logos", RACINE / "scripts" / "recuperer_logos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_verifier_detects_tampering_extra_files_and_rights(livraison):
    rec = _recuperer()
    assert rec.verifier(livraison / "public") == []
    assert rec.verifier(livraison / "restricted") == []
    img = next((livraison / "restricted" / "images").iterdir())
    img.write_bytes(b"altere")
    (livraison / "restricted" / "images" / "intrus.png").write_bytes(b"x")
    err = rec.verifier(livraison / "restricted")
    assert any("empreinte incorrecte" in e for e in err) and any("non listé" in e for e in err)
    m = json.loads((livraison / "public" / "MANIFEST.json").read_text())
    m["counts"]["by_rights_class_files"]["internal_analysis_only"] = 1
    (livraison / "public" / "MANIFEST.json").write_text(json.dumps(m))
    sums = (livraison / "public" / "SHA256SUMS").read_text().splitlines()
    new = hashlib.sha256((livraison / "public" / "MANIFEST.json").read_bytes()).hexdigest()
    (livraison / "public" / "SHA256SUMS").write_text(
        "\n".join(f"{new}  MANIFEST.json" if l.endswith("MANIFEST.json") else l for l in sums) + "\n")
    assert any("non redistribuables" in e for e in rec.verifier(livraison / "public"))


def test_verifier_missing_sums(tmp_path):
    assert "SHA256SUMS absent" in _recuperer().verifier(tmp_path)[0]


# --- permissions effectives d'un préfixe privé (analyse de politique, sans réseau) -----------------------------------
def _acces():
    spec = importlib.util.spec_from_file_location("verifier_acces_s3", RACINE / "scripts" / "verifier_acces_s3.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CLE = "eidolon-prive/reference/logos/x/TEMOIN_ACCES.txt"


def _politique(resource, action="s3:GetObject", principal="*", **kw):
    return {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": principal, "Action": [action],
                                                    "Resource": resource if isinstance(resource, list) else [resource],
                                                    **kw}]}


def test_policy_public_prefix_with_slash_does_not_leak_private():
    acc = _acces()
    assert acc.autorisations_anonymes(_politique("arn:aws:s3:::paquitop/eidolon/*"), "paquitop", CLE) == []
    assert acc.autorisations_anonymes(None, "paquitop", CLE) == []


@pytest.mark.parametrize("resource", ["arn:aws:s3:::paquitop/eidolon*", "arn:aws:s3:::paquitop/*",
                                      "arn:aws:s3:::paquitop/eidolon-prive/reference/*"])
def test_policy_leaks_detected(resource):
    assert _acces().autorisations_anonymes(_politique(resource), "paquitop", CLE)


def test_policy_principal_forms_and_listing():
    acc = _acces()
    assert acc.autorisations_anonymes(_politique("arn:aws:s3:::paquitop/*", principal={"AWS": ["*"]}), "paquitop", CLE)
    assert not acc.autorisations_anonymes(_politique("arn:aws:s3:::paquitop/*", principal={"AWS": ["arn:x"]}),
                                          "paquitop", CLE)
    lst = _politique("arn:aws:s3:::paquitop", action="s3:ListBucket",
                     Condition={"StringLike": {"s3:prefix": ["eidolon/*"]}})
    assert acc.autorisations_anonymes(lst, "paquitop", CLE) == []
    lst_all = _politique("arn:aws:s3:::paquitop", action="s3:ListBucket")
    assert acc.autorisations_anonymes(lst_all, "paquitop", CLE)


def test_policy_s3api_envelope():
    acc = _acces()
    env = json.dumps({"Policy": json.dumps(_politique("arn:aws:s3:::paquitop/eidolon*"))})
    assert acc.autorisations_anonymes(acc.charger_politique(env), "paquitop", CLE)
    assert acc.charger_politique("") is None
