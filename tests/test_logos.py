"""Tests hors ligne du référentiel de logos (EID-VISUAL-DATA-01). Aucun accès réseau : faux client HTTP."""
from __future__ import annotations

import importlib.util
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from logos_lib import bimi, commons, images, live, logotrust, report, rights, seeds, sitefav, wikidata
from logos_lib.http import Response, strip_tracking
from logos_lib.store import LOGO_INDEX_SQL, Store

LAB = Path(__file__).resolve().parents[1]


def png_bytes(size=(64, 32), color=(200, 0, 0, 255), pattern=True) -> bytes:
    im = Image.new("RGBA", size, (255, 255, 255, 0))
    if pattern:
        for x in range(size[0] // 2):
            for y in range(size[1]):
                im.putpixel((x, y), color)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


SVG = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 317 73"><rect/></svg>'


# --- images ------------------------------------------------------------------------------------------------------
def test_sniff_and_inspect_png():
    b = png_bytes()
    info = images.inspect(b)
    assert info["mime"] == "image/png" and info["format"] == "png"
    assert (info["width"], info["height"]) == (64, 32)
    assert len(info["phash"]) == 16 and len(info["dhash"]) == 16
    assert info["sha256"] == images.sha256(b)
    assert info["decode_error"] is None


def test_svg_dimensions_from_viewbox_and_never_rendered():
    info = images.inspect(SVG)
    assert info["mime"] == "image/svg+xml"
    assert (info["width"], info["height"]) == (317, 73)
    assert info["phash"] is None  # SVG non rendu localement


def test_svg_dimensions_from_attributes():
    assert images.svg_dimensions(b'<svg width="120px" height="40" viewBox="0 0 1 1">') == (120, 40)


def test_inspect_garbage_does_not_raise():
    info = images.inspect(b"<html>not an image</html>", "image/png")
    assert info["decode_error"] is not None


def textured(seed: int, size=(256, 128)) -> Image.Image:
    from PIL import ImageDraw
    import random
    rnd = random.Random(seed)
    im = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(im)
    for _ in range(12):
        x0, y0 = rnd.randrange(size[0] - 40), rnd.randrange(size[1] - 20)
        d.rectangle([x0, y0, x0 + rnd.randrange(10, 40), y0 + rnd.randrange(5, 20)],
                    fill=tuple(rnd.randrange(256) for _ in range(3)))
    return im


def test_phash_stable_under_resize_and_distinct_otherwise():
    a = textured(1)
    b = a.resize((128, 64), Image.Resampling.LANCZOS)
    c = textured(2)
    assert images.hamming(images.phash(a), images.phash(b)) <= 4
    assert images.hamming(images.phash(a), images.phash(c)) > 10


# --- seeds -------------------------------------------------------------------------------------------------------
def test_generic_csv_ok(tmp_path):
    p = tmp_path / "a06.csv"
    p.write_text("entity_id,entity_name,entity_type,domain,country,hostnames\n"
                 "a06:bbc,BBC News,media_foreign,www.BBC.co.uk,gb,www.bbc.co.uk|bbc.com\n")
    rows, ver = seeds.load_generic_csv(p)
    assert rows[0]["domain"] == "bbc.co.uk" and rows[0]["country"] == "GB"
    assert rows[0]["hostnames"] == ["www.bbc.co.uk", "bbc.com"] and ver == "csv:a06.csv"


def test_generic_csv_rejects_bad_rows(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("entity_id,entity_name,entity_type,domain\nx,X,unknown_type,x.fr\ny,Y,institution_fr,not a domain\n")
    with pytest.raises(ValueError, match="2 ligne"):
        seeds.load_generic_csv(p)


def test_cppap_seed_has_2222_domains():
    parent = LAB / "data" / "processed" / "cppap"
    if not parent.is_dir():
        pytest.skip("CPPAP absent")
    rows, ver = seeds.load_cppap(sorted(parent.iterdir())[-1])
    assert len(rows) == 2222
    assert len({r["entity_id"] for r in rows}) == 2222
    assert all(r["entity_type"] == "media_fr" and r["domain"] for r in rows)
    assert ver.startswith("cppap:")


# --- wikidata ----------------------------------------------------------------------------------------------------
def test_site_iris_variants():
    iris = wikidata.site_iris("lemonde.fr", ["www.lemonde.fr", "abonnes.lemonde.fr"])
    assert "https://www.lemonde.fr/" in iris and "http://lemonde.fr" in iris
    assert "https://abonnes.lemonde.fr/" in iris
    assert len(iris) == 2 * 3 * 2


def test_commons_licences_nc_et_nd_jamais_libres():
    """CC BY-NC (non commercial) et BY-ND (sans dérivé) ne sont jamais redistribuables : elles ne
    doivent pas finir dans le paquet public déposé sur le S3 lisible en anonyme."""
    for code in ("cc-by-4.0", "cc-by-sa-4.0", "cc0", "pd", "cc-by-sa-3.0-de"):
        assert commons.is_free(code, None), code  # libres (dont port pays)
    for code in ("cc-by-nc-4.0", "cc-by-nd-4.0", "cc-by-nc-sa-4.0", "cc-by-nc-nd-4.0"):
        assert not commons.is_free(code, None), code
    assert not commons.is_free(None, "CC BY-NC 2.0") and commons.is_free(None, "CC BY-SA 4.0")


def test_commons_title_from_filepath():
    assert wikidata.commons_title("http://commons.wikimedia.org/wiki/Special:FilePath/Le%20Monde_x.svg") \
        == "File:Le Monde x.svg"


def test_parse_matches_maps_back_to_domain():
    rows = [{"item": {"value": "http://www.wikidata.org/entity/Q12461"}, "site": {"value": "https://www.lemonde.fr/"},
             "labelFr": {"value": "Le Monde"}, "inst": {"value": "http://www.wikidata.org/entity/Q1110794"},
             "ctry": {"value": ""}, "nsites": {"value": "2"}}]
    out = wikidata.parse_matches(rows, {"www.lemonde.fr": {"lemonde.fr"}})
    assert out == [{"domain": "lemonde.fr", "qid": "Q12461", "matched_url": "https://www.lemonde.fr/",
                    "label_fr": "Le Monde", "label_en": None, "instance_of": ["Q1110794"], "country": [],
                    "n_official_sites": 2}]


def test_parse_logos_rank_and_period():
    rows = [{"item": {"value": "http://www.wikidata.org/entity/Q1"}, "prop": {"value": "P154"},
             "value": {"value": "http://commons.wikimedia.org/wiki/Special:FilePath/Old.svg"},
             "rank": {"value": "http://wikiba.se/ontology#NormalRank"},
             "end": {"value": "2021-01-01T00:00:00Z"}},
            {"item": {"value": "http://www.wikidata.org/entity/Q1"}, "prop": {"value": "P10286"},
             "value": {"value": "https://example.org/logo.png"},
             "rank": {"value": "http://wikiba.se/ontology#PreferredRank"}}]
    a, b = wikidata.parse_logos(rows)
    assert a["commons_file"] == "File:Old.svg" and a["end_time"] == "2021-01-01" and a["rank"] == "normal"
    assert b["commons_file"] is None and b["rank"] == "preferred"  # non libre : URL seulement


# --- commons -----------------------------------------------------------------------------------------------------
PAGE = {"title": "File:Le Monde.svg", "imageinfo": [{
    "url": "https://upload.wikimedia.org/wikipedia/commons/4/43/Le_Monde.svg?utm_source=x&utm_campaign=y",
    "thumburl": "https://upload.wikimedia.org/x/512px-Le_Monde.svg.png?utm_source=x",
    "descriptionurl": "https://commons.wikimedia.org/wiki/File:Le_Monde.svg", "mime": "image/svg+xml",
    "width": 317, "height": 73, "size": 5903, "sha1": "abc", "timestamp": "2018-11-12T17:51:13Z",
    "extmetadata": {"LicenseShortName": {"value": "Public domain"}, "License": {"value": "pd"},
                    "Artist": {"value": "<i><a href='x'>Le Monde</a></i>"}, "Restrictions": {"value": "trademarked"},
                    "AttributionRequired": {"value": "false"}}}],
    "categories": [{"title": "Category:PD textlogo"}, {"title": "Category:SVG newspaper logos of France"}]}


def test_parse_page_license_and_urls():
    r = commons.parse_page(PAGE)
    assert r["is_free"] == 1 and r["license_short"] == "Public domain" and r["restrictions"] == "trademarked"
    assert r["artist"] == "Le Monde"
    assert "utm_" not in r["original_url"] and "utm_" not in r["raster_url"]


def test_missing_page():
    assert commons.parse_page({"title": "File:X.svg", "missing": True})["missing"] == 1


@pytest.mark.parametrize("code,short,free", [("pd", "Public domain", True), ("cc-by-sa-4.0", "CC BY-SA 4.0", True),
                                             ("cc0", "CC0", True), ("", "Fair use", False), (None, None, False)])
def test_is_free(code, short, free):
    assert commons.is_free(code, short) is free


def test_classify_wordmark_ignores_license_category():
    assert commons.classify("P154", ["PD textlogo", "Logos of France"], "File:Logo BFMTV.svg") == "logo"
    assert commons.classify("P154", ["SVG text logos"], "File:X.svg") == "wordmark"
    assert commons.classify("P154", [], "File:L'Équipe wordmark.svg") == "wordmark"
    assert commons.classify("P8972", ["SVG text logos"], "File:X.svg") == "icon"


def test_strip_tracking():
    assert strip_tracking("https://a/b.png?utm_source=c&w=1") == "https://a/b.png?w=1"


# --- sites officiels -----------------------------------------------------------------------------------------------
HTML = b"""<html><head><link rel="icon" href="/fav.png" sizes="32x32"><link rel="apple-touch-icon" href="t.png">
<link rel="icon" type="image/svg+xml" href="https://cdn.example.net/x.svg"><meta name="tdm-reservation" content="0">
<link rel="manifest" href="/site.webmanifest"><meta property="og:image" content="/share.jpg">
<script type="application/ld+json">{"@type":"NewsMediaOrganization","logo":{"url":"https://www.media.fr/logo.svg"}}
</script></head><body><header class="top"><a href="/" class="brand">
<svg class="logo" viewBox="0 0 100 20"><title>Media</title><path d="M0 0h100v20H0z" fill="#c00"/><g><rect width="5"
height="5"/></g><path d="M1 1h2v2H1z"/><path d="M3 3h2v2H3z"/><path d="M5 5h2v2H5z"/></svg></a>
<img src="/img/logo-media.png" srcset="/img/logo-media.png 1x, /img/logo-media@2x.png 2x" alt="Media"></header>
<main><img src="/photo.jpg" alt="article"></main></body></html>"""


def test_extract_candidates_types_and_origins():
    cands, metas = sitefav.extract_candidates(HTML, "https://www.media.fr/", "media.fr")
    by_url = {c["url"]: c for c in cands if "url" in c}
    assert by_url["https://www.media.fr/fav.png"]["image_type"] == "favicon"
    assert by_url["https://www.media.fr/t.png"]["image_type"] == "app_icon"
    assert by_url["https://www.media.fr/logo.svg"]["origin"] == "jsonld:logo"
    assert by_url["https://www.media.fr/img/logo-media@2x.png"]["origin"] == "header:img"  # plus grande variante
    assert by_url["https://www.media.fr/share.jpg"]["image_type"] == "other"
    assert by_url["https://cdn.example.net/x.svg"]["host_is_official"] == 0  # CDN : gardé mais marqué
    assert "https://www.media.fr/photo.jpg" not in by_url  # image d'article ignorée
    assert any(c.get("manifest") == "https://www.media.fr/site.webmanifest" for c in cands)
    svg = [c for c in cands if "inline_svg" in c]
    assert len(svg) == 1 and svg[0]["inline_svg"].startswith(b"<svg") and svg[0]["inline_svg"].endswith(b"</svg>")


def test_manifest_icons():
    out = sitefav.manifest_icons(b'{"icons":[{"src":"/i-512.png","sizes":"512x512"}]}',
                                 "https://www.media.fr/site.webmanifest", "media.fr")
    assert out[0]["url"] == "https://www.media.fr/i-512.png" and out[0]["image_type"] == "app_icon"


def test_tdm_reservation_detection():
    assert sitefav.tdm_reserved_in_tdmrep(b'[{"location":"/","tdm-reservation":1}]')
    assert not sitefav.tdm_reserved_in_tdmrep(b'[{"location":"/","tdm-reservation":0}]')
    assert sitefav.tdm_reserved_in_html({"TDM-Reservation": "1"}, {})
    assert sitefav.tdm_reserved_in_html({}, {"tdm-reservation": "1"})
    assert sitefav.tdm_reserved_in_html({"X-Robots-Tag": "noai, noimageai"}, {})
    assert sitefav.tdm_reserved_in_html({}, {"robots": "index, noimageai"})
    assert sitefav.tdm_reserved_in_html({"X-Robots-Tag": "noindex"}, {"robots": "all"}) is None


def test_same_site():
    assert sitefav.same_site("https://img.media.fr/a.png", "media.fr")
    assert not sitefav.same_site("https://media.fr.evil.com/a.png", "media.fr")
    assert not sitefav.same_site("javascript:alert(1)", "media.fr")


class FakeFetcher:
    """Répond depuis un dictionnaire d'URL ; enregistre les URL demandées."""
    user_agent = "test"

    def __init__(self, routes):
        self.routes, self.seen, self.n_requests = routes, [], 0

    def get(self, url, headers=None, redirect_guard=None):
        self.seen.append(url)
        self.n_requests += 1
        if url in self.routes:
            body, ctype = self.routes[url]
            return Response(url, 200, {"Content-Type": ctype}, body)
        return Response(url, 404, {}, b"", "http_404")

    def post_form(self, url, form, headers=None):
        raise AssertionError("pas de POST attendu")


def test_collect_site_respects_robots():
    f = FakeFetcher({"https://www.media.fr/robots.txt": (b"User-agent: *\nDisallow: /\n", "text/plain")})
    res = sitefav.collect_site(f, "media.fr")
    assert res["robots_allows"] == 0 and res["candidates"] == [] and res["images"] == []
    assert set(f.seen) == {"https://www.media.fr/robots.txt"}  # la page d'accueil n'est jamais demandée


def test_collect_site_respects_tdmrep():
    f = FakeFetcher({"https://www.media.fr/robots.txt": (b"", "text/plain"),
                     "https://www.media.fr/.well-known/tdmrep.json": (b'[{"location":"/","tdm-reservation":1}]',
                                                                      "application/json")})
    res = sitefav.collect_site(f, "media.fr")
    assert res["tdm_reserved"] == 1 and res["candidates"] == []
    assert "https://www.media.fr/" not in f.seen


def test_collect_site_meta_reservation_keeps_nothing():
    f = FakeFetcher({"https://www.media.fr/robots.txt": (b"", "text/plain"),
                     "https://www.media.fr/": (HTML.replace(b'content="0"', b'content="1"'), "text/html")})
    res = sitefav.collect_site(f, "media.fr")
    assert res["tdm_reserved"] == 1 and res["images"] == []
    assert not any(u.endswith(".png") for u in f.seen)


def test_collect_site_downloads_images_and_respects_image_robots():
    png = png_bytes()
    f = FakeFetcher({"https://www.media.fr/robots.txt": (b"User-agent: *\nDisallow: /img/\n", "text/plain"),
                     "https://www.media.fr/": (HTML, "text/html"),
                     "https://www.media.fr/fav.png": (png, "image/png"),
                     "https://www.media.fr/logo.svg": (b"<html>pas une image</html>", "image/svg+xml")})
    res = sitefav.collect_site(f, "media.fr")
    st = {i["url"]: i["status"] for i in res["images"]}
    assert st["https://www.media.fr/fav.png"] == "ok"
    assert st["https://www.media.fr/img/logo-media@2x.png"] == "robots_disallow"
    assert "https://www.media.fr/img/logo-media@2x.png" not in f.seen
    assert st["https://www.media.fr/logo.svg"] == "not_an_image"
    assert any(i["origin"] == "header:inline-svg" and i["status"] == "ok" for i in res["images"])


# --- BIMI, LogoTrust, référentiels, vagues ---------------------------------------------------------------------------
def test_bimi_parse_record():
    r = bimi.parse_record('"v=BIMI1;l=https://vmc.digicert.com/x.svg;a=https://vmc.digicert.com/x.pem"')
    assert r["l"] == "https://vmc.digicert.com/x.svg" and r["verified"] is True
    r = bimi.parse_record('"v=BIMI1; l=https://campagne.media.fr/BIMI/m.svg; a=;"')
    assert r["l"].endswith("m.svg") and r["verified"] is False
    assert bimi.parse_record('"v=spf1 -all"') is None
    assert bimi.parse_record('"v=BIMI1; l=http://insecure/x.svg"')["l"] is None  # https obligatoire


def test_logotrust_load(tmp_path):
    (tmp_path / "logos" / "Média SAS").mkdir(parents=True)
    (tmp_path / "logos" / "Média SAS" / "a.svg").write_bytes(SVG)
    (tmp_path / "domain_names.json").write_text('{"Média SAS": ["Media.fr", "www.media2.fr"]}')
    idx = logotrust.load(tmp_path)
    assert idx["media.fr"][0]["brand"] == "Média SAS" and idx["media2.fr"][0]["files"][0].name == "a.svg"


def test_load_eidolon_reference_a05(tmp_path):
    p = tmp_path / "institutions.csv"
    p.write_text("nom,domaine,type,source,date_verification\nSénat,senat.fr,institution,https://www.senat.fr/,"
                 "2026-12-02\nUn parti,www.parti.fr,parti_politique,x,2026-12-02\n")
    rows, ver = seeds.load_eidolon_reference(p, "a05", "abc123")
    assert [r["entity_id"] for r in rows] == ["a05:senat.fr", "a05:parti.fr"]
    assert [r["entity_type"] for r in rows] == ["institution_fr", "political_party"]
    assert ver.startswith("a05:abc123")


def test_load_eidolon_reference_empty_a06(tmp_path):
    p = tmp_path / "medias_etrangers.csv"
    p.write_text("nom,domaine,pays,source,date_verification\n")
    rows, ver = seeds.load_eidolon_reference(p, "a06", "abc")
    assert rows == [] and ver.startswith("a06:")


def test_wave_of_and_live_eligibility():
    base = {"entity_id": "x", "entity_type": "media_fr", "seed_source": "cppap", "domain": "x.fr"}
    assert live.wave_of({**base, "registered": False, "scope": "local", "wikidata": True}) is None
    assert live.wave_of({**base, "registered": True, "scope": "national_ou_indetermine", "wikidata": True}) == "w1"
    assert live.wave_of({**base, "registered": True, "scope": "regional", "wikidata": True}) == "w2"
    assert live.wave_of({**base, "registered": True, "scope": "local", "wikidata": False}) == "w3"
    assert live.wave_of({**base, "registered": True, "scope": "national_ou_indetermine", "wikidata": False}) == "w4"
    assert live.wave_of({**base, "seed_source": "a05", "registered": None, "scope": None, "wikidata": False}) == "w1"


def test_rights_classes():
    assert rights.commons_class("pd", "Public domain") == "free_pd"
    assert rights.commons_class("cc0", "CC0") == "free_pd"
    assert rights.commons_class("cc-by-sa-4.0", "CC BY-SA 4.0") == "free_attribution"
    assert rights.commons_class("", "Fair use") == "unknown"


def test_identity_consistent():
    assert report.identity_consistent("Le Monde", "lemonde.fr", "Le Monde") is True
    assert report.identity_consistent("lefigaro.fr", "lefigaro.fr", "Evene.fr") is False
    assert report.identity_consistent("Ouest-France", "ouest-france.fr", "Groupe SIPA - Ouest-France") is True
    assert report.identity_consistent("x", "x.fr", None) is None


# --- pipeline de bout en bout (faux réseau) ----------------------------------------------------------------------
def _load_pipeline():
    spec = importlib.util.spec_from_file_location("collect", LAB / "scripts" / "50_collect_logos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeNet(FakeFetcher):
    def __init__(self, png):
        super().__init__({"https://upload.wikimedia.org/o/A.svg": (SVG, "image/svg+xml"),
                          "https://upload.wikimedia.org/t/512px-A.svg.png": (png, "image/png")})
        self.posts = 0

    def post_form(self, url, form, headers=None):
        self.posts += 1
        if "sparql" in url and "P856" in form["query"]:
            assert "<https://www.media.fr/>" in form["query"]
            b = {"results": {"bindings": [{"item": {"value": "http://www.wikidata.org/entity/Q1"},
                                           "site": {"value": "https://www.media.fr/"},
                                           "labelFr": {"value": "Média"}, "inst": {"value": ""},
                                           "ctry": {"value": ""}, "nsites": {"value": "1"}}]}}
        elif "sparql" in url:
            b = {"results": {"bindings": [{"item": {"value": "http://www.wikidata.org/entity/Q1"},
                                           "prop": {"value": "P154"},
                                           "value": {"value": "http://commons.wikimedia.org/wiki/Special:FilePath/A.svg"},
                                           "rank": {"value": "http://wikiba.se/ontology#NormalRank"}}]}}
        else:
            page = json.loads(json.dumps(PAGE))
            page["title"] = "File:A.svg"
            page["imageinfo"][0].update(url="https://upload.wikimedia.org/o/A.svg",
                                        thumburl="https://upload.wikimedia.org/t/512px-A.svg.png",
                                        sha1=images.sha1(SVG))
            b = {"query": {"pages": [page]}}
        return Response(url, 200, {}, json.dumps(b).encode())


def test_pipeline_end_to_end_and_incremental(tmp_path):
    col = _load_pipeline()
    csv = tmp_path / "seed.csv"
    csv.write_text("entity_id,entity_name,entity_type,domain\nt:media,Média,media_foreign,media.fr\n")
    st = Store(tmp_path / "db.sqlite", tmp_path / "img")
    args = SimpleNamespace(no_cppap=True, seed_csv=[str(csv)], seed_type=None, cppap_dir=None, limit=None,
                           only_domains=None, max_age_days=30, sparql_batch=150, no_eidolon_refs=True)
    net = FakeNet(png_bytes((512, 118)))
    col.stage_seeds(st, args)
    w = col.stage_wikidata(st, net, args, "r1")
    assert w["matches"] == 1 and w["candidates_upserted"] == 1
    c = col.stage_commons(st, net, args)
    assert c["files_described"] == 1
    d = col.stage_download(st, net, args, "r1")
    assert d["ok"] == 2 and d["errors"] == 0
    qc = report.run_qc(st)
    assert qc["auto_accepted"] == 1, qc
    idx = st.q(LOGO_INDEX_SQL)
    assert {r["rendition"] for r in idx} == {"original", "png_raster"}
    row = [r for r in idx if r["rendition"] == "original"][0]
    assert row["license_short"] == "Public domain" and row["official_domain"] == "media.fr" and row["qid"] == "Q1"
    assert (tmp_path / "img" / row["local_path"]).read_bytes() == SVG
    # incrémental : second passage → aucune requête nouvelle
    posts, gets = net.posts, len(net.seen)
    assert col.stage_wikidata(st, net, args, "r2")["domains_queried"] == 0
    assert col.stage_commons(st, net, args)["files_described"] == 0
    assert col.stage_download(st, net, args, "r2")["to_download_at_start"] == 0
    assert len(net.seen) == gets
    # revue humaine jamais écrasée
    rv = tmp_path / "review.csv"
    rv.write_text(f"candidate_id,decision,reviewer,notes\n{row['candidate_id']},rejected,rose,test\n")
    assert report.apply_review(st, rv) == 1
    report.run_qc(st)
    assert st.q("SELECT status FROM validation")[0]["status"] == "rejected_manual"
    st.close()


def test_qc_rejects_sha1_mismatch(tmp_path):
    col = _load_pipeline()
    csv = tmp_path / "seed.csv"
    csv.write_text("entity_id,entity_name,entity_type,domain\nt:media,Média,media_foreign,media.fr\n")
    st = Store(tmp_path / "db.sqlite", tmp_path / "img")
    args = SimpleNamespace(no_cppap=True, seed_csv=[str(csv)], seed_type=None, cppap_dir=None, limit=None,
                           only_domains=None, max_age_days=30, sparql_batch=150, no_eidolon_refs=True)
    net = FakeNet(png_bytes())
    col.stage_seeds(st, args)
    col.stage_wikidata(st, net, args, "r1")
    col.stage_commons(st, net, args)
    st.con.execute("UPDATE commons_files SET sha1='deadbeef'")
    col.stage_download(st, net, args, "r1")
    report.run_qc(st)
    v = st.q("SELECT status, flags FROM validation")[0]
    assert v["status"] == "rejected" and "sha1_mismatch" in v["flags"]
    st.close()


def test_live_stages_sites_logotrust_bimi_purge(tmp_path, monkeypatch):
    """Sites + LogoTrust + BIMI sur faux réseau, puis QC, puis purge F02 (images internes expirées)."""
    col = _load_pipeline()
    csv = tmp_path / "seed.csv"
    csv.write_text("entity_id,entity_name,entity_type,domain\na05:media.fr,Media,institution_fr,media.fr\n")
    st = Store(tmp_path / "db.sqlite", tmp_path / "img")
    args = SimpleNamespace(no_cppap=True, seed_csv=[str(csv)], seed_type=None, cppap_dir=None, limit=None,
                           only_domains=None, max_age_days=30, sparql_batch=150, no_eidolon_refs=True,
                           enable_site_extraction=True, site_workers=2)
    col.stage_seeds(st, args)
    # LogoTrust local
    lt = tmp_path / "lt"
    (lt / "logos" / "Media SAS").mkdir(parents=True)
    (lt / "logos" / "Media SAS" / "m.svg").write_bytes(SVG)
    (lt / "domain_names.json").write_text('{"Media SAS": ["media.fr"]}')
    assert live.stage_logotrust(st, lt, "r1")["files_linked"] == 1
    # BIMI (DNS simulé) : SVG servi par l'autorité de certification
    monkeypatch.setattr(bimi, "lookup", lambda d, timeout=3: (bimi.parse_record(
        '"v=BIMI1;l=https://vmc.ca.example/m.svg;a=https://vmc.ca.example/m.pem"'), None))
    import logos_lib.live as lv
    monkeypatch.setattr(lv, "Fetcher", lambda **kw: FakeFetcher({"https://vmc.ca.example/m.svg": (SVG,
                                                                                                   "image/svg+xml")}))
    b = live.stage_bimi(st, ["w1"], args, "r1")
    assert b["records"] == 1 and b["svg_ok"] == 1
    # Sites : collecte simulée
    png = png_bytes((64, 64))
    monkeypatch.setattr(lv, "_site_worker", lambda d: {
        "domain": d, "robots_allows": 1, "tdm_reserved": 0, "tdm_policy": None, "x_robots": None,
        "final_url": "https://www.media.fr/", "error": None, "n_requests": 3, "candidates": [],
        "images": [{"url": "https://www.media.fr/fav.png", "image_type": "favicon", "origin": "link[rel=icon]",
                    "host_is_official": 1, "body": png, "status": "ok", "http_status": 200},
                   {"url": "https://www.media.fr/x.png", "image_type": "logo", "origin": "header:img",
                    "host_is_official": 1, "body": None, "status": "robots_disallow", "http_status": None}]})
    s = live.stage_sites(st, ["w1"], args, "r1")
    assert s["images_ok"] == 1 and s["images_rejected"] == 1
    report.run_qc(st)
    srcs = {r["source"]: r["status"] for r in st.q("SELECT c.source, v.status FROM logo_candidates c "
                                                    "JOIN validation v USING(candidate_id)")}
    assert set(srcs) == {"logotrust", "bimi", "site"}
    assert srcs["logotrust"] == "auto_accepted"
    fl = st.q("SELECT v.flags FROM validation v JOIN logo_candidates c USING(candidate_id) WHERE c.source='logotrust'")
    assert "duplicate_same_entity" in fl[0]["flags"]  # même SVG que BIMI pour la même entité : information
    j = st.q("SELECT source, wave, n_targets, n_retained, expiration_utc FROM collection_journal ORDER BY source")
    assert {r["source"] for r in j} == {"logotrust", "bimi", "site"}
    # Purge : rien avant l'échéance, tout ce qui est interne après
    assert live.purge_expired(st, "r2", at="2000-01-01T00:00:00Z")["candidates_removed"] == 0
    res = live.purge_expired(st, "r3", at="2100-01-01T00:00:00Z")
    assert res["candidates_removed"] == 2 and res["files_left"] == 0
    left = {r["source"] for r in st.q("SELECT source FROM logo_candidates")}
    assert left == {"logotrust"}  # référentiel licencié conservé ; le SVG partagé reste (encore référencé)
    assert all((tmp_path / "img" / r["path"]).exists() for r in st.q("SELECT path FROM assets"))
    st.close()


def test_photo_like_flag(tmp_path):
    import random
    rnd = random.Random(0)
    im = Image.new("RGB", (200, 120))
    im.putdata([tuple(rnd.randrange(256) for _ in range(3)) for _ in range(200 * 120)])
    buf = io.BytesIO()
    im.save(buf, "PNG")
    st = Store(tmp_path / "db.sqlite", tmp_path / "img")
    st.upsert("entities", {"entity_id": "a05:x.fr", "entity_name": "X", "entity_type": "institution_fr",
                           "seed_source": "a05"}, ("entity_id",))
    sha = st.put_asset(buf.getvalue(), images.inspect(buf.getvalue()))
    live._link(st, "c1", "a05:x.fr", "x.fr", "site", "header:img", "u", "https://www.x.fr/p.png", "logo",
               "internal_analysis_only", None, "w1", {"host_is_official": 1}, "r", sha)
    st.commit()
    report.run_qc(st)
    v = st.q("SELECT status, flags FROM validation")[0]
    assert v["status"] == "needs_review" and "photo_like" in v["flags"]
    st.close()


def test_purge_minimization_removes_photos_keeps_metadata(tmp_path):
    import random
    rnd = random.Random(1)
    im = Image.new("RGB", (200, 120))
    im.putdata([tuple(rnd.randrange(256) for _ in range(3)) for _ in range(200 * 120)])
    buf = io.BytesIO()
    im.save(buf, "PNG")
    st = Store(tmp_path / "db.sqlite", tmp_path / "img")
    st.upsert("entities", {"entity_id": "a05:x.fr", "entity_name": "X", "entity_type": "institution_fr",
                           "seed_source": "a05"}, ("entity_id",))
    photo = st.put_asset(buf.getvalue(), images.inspect(buf.getvalue()))
    logo = st.put_asset(png_bytes(), images.inspect(png_bytes()))
    live._link(st, "p", "a05:x.fr", "x.fr", "site", "header:img", "u1", "https://www.x.fr/p.png", "logo",
               "internal_analysis_only", None, "w1", {"host_is_official": 1}, "r", photo)
    live._link(st, "l", "a05:x.fr", "x.fr", "site", "link[rel=icon]", "u2", "https://www.x.fr/f.png", "favicon",
               "internal_analysis_only", None, "w1", {"host_is_official": 1}, "r", logo)
    st.commit()
    report.run_qc(st)
    res = live.purge_minimization(st, "r")
    assert res == {"candidates_stripped": 1, "files_removed": 1}
    assert {r["sha256"] for r in st.q("SELECT sha256 FROM assets")} == {logo}
    assert len(st.q("SELECT 1 FROM logo_candidates")) == 2  # métadonnées conservées
    report.run_qc(st)
    assert st.q("SELECT status FROM validation WHERE candidate_id='p'")[0]["status"] == "not_downloaded"
    st.close()


def test_b05_selection_excludes_generic_review_other_and_groups_family(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("b05", LAB / "scripts" / "51_build_b05_package.py")
    b05 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b05)
    st = Store(tmp_path / "db.sqlite", tmp_path / "img")
    for eid in ("a05:a.gouv.fr", "a05:b.gouv.fr", "a05:c.fr"):
        st.upsert("entities", {"entity_id": eid, "entity_name": eid, "entity_type": "institution_fr",
                               "seed_source": "a05"}, ("entity_id",))
    fam = png_bytes((64, 64))
    own = png_bytes((64, 64), color=(0, 0, 200, 255), pattern=False)
    shas = {k: st.put_asset(b, images.inspect(b)) for k, b in (("fam", fam), ("own", own))}
    live._link(st, "f1", "a05:a.gouv.fr", "a.gouv.fr", "site", "x", "u1", "https://a.gouv.fr/m.png", "favicon",
               "internal_analysis_only", None, "w1", {}, "r", shas["fam"])
    live._link(st, "f2", "a05:b.gouv.fr", "b.gouv.fr", "site", "x", "u2", "https://b.gouv.fr/m.png", "favicon",
               "internal_analysis_only", None, "w1", {}, "r", shas["fam"])
    live._link(st, "o1", "a05:c.fr", "c.fr", "site", "x", "u3", "https://c.fr/o.png", "other",
               "internal_analysis_only", None, "w1", {}, "r", shas["own"])
    st.commit()
    gid = None
    report.run_qc(st)
    gid = st.q("SELECT DISTINCT group_id FROM shared_logo_groups")[0]["group_id"]
    rev = tmp_path / "groups.csv"
    rev.write_text(f"group_id,kind,reason,decided_by\n{gid},family,test,test\n")
    monkeypatch.setattr(report, "GROUPS_REVIEW", rev)
    report.run_qc(st)
    sel = b05.select(st)
    assert set(sel.candidate_id) == {"f1", "f2"}            # « other » exclu
    assert set(sel.attribution_level) == {"group"}
    rev.write_text(f"group_id,kind,reason,decided_by\n{gid},generic,test,test\n")
    report.run_qc(st)
    assert b05.select(st).empty                            # générique → rejeté, jamais livré
    st.close()
