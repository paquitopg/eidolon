"""T2/T3 — Parsing des URL, hostnames, IDN, domaines enregistrables (entrées synthétiques, domaines d'exemple)."""
import re
import socket

import pytest

from cppap_lib.urls import parse_url


def p(psl, v):
    return parse_url(v, psl)


def test_T2_1_basic(psl):
    r = p(psl, "https://www.exemple.fr/")
    assert (r["url_parse_status"], r["hostname"], r["registrable_domain"], r["tld"]) == ("ok", "www.exemple.fr", "exemple.fr", "fr")
    assert r["domain_identifies_media"] is True


def test_T2_2_scheme_added(psl):
    r = p(psl, "exemple.fr")
    assert r["url_parse_status"] == "ok_with_fixes" and "scheme_added" in r["url_issues"]
    assert r["original_url"] == "exemple.fr" and r["registrable_domain"] == "exemple.fr"


def test_T2_3_case_port_trailing_dot(psl):
    r = p(psl, "HTTP://WWW.Exemple.FR.:8080/a")
    assert r["hostname"] == "www.exemple.fr" and r["url_parse_status"] == "ok_with_fixes"
    assert "trailing_dot" in r["url_issues"]


def test_T2_4_multilabel_suffix(psl):
    r = p(psl, "https://exemple.co.uk")
    assert r["public_suffix"] == "co.uk" and r["registrable_domain"] == "exemple.co.uk"


def test_T2_5_multiple_urls_flagged_not_split(psl):
    r = p(psl, "https://exemple.fr ; https://autre.fr")
    assert r["url_parse_status"] == "invalid" and "multiple_urls_not_split" in r["url_issues"]
    assert r["registrable_domain"] is None


def test_T2_6_ip(psl):
    r = p(psl, "http://192.0.2.1/")
    assert r["url_parse_status"] == "invalid" and "ip_host" in r["url_issues"]


@pytest.mark.parametrize("v", ["https://", "n/a", "-", "mailto:contact@exemple.fr", "https://exa mple.fr"])
def test_T2_7_invalid_or_not_url(psl, v):
    r = p(psl, v)
    assert r["url_parse_status"] in ("invalid", "not_a_url") and r["registrable_domain"] is None


@pytest.mark.parametrize("v", [None, "", "   "])
def test_T2_8_missing(psl, v):
    r = p(psl, v)
    assert r["url_parse_status"] == "missing" and r["hostname"] is None and r["registrable_domain"] is None


def test_T2_9_suffix_only(psl):
    assert p(psl, "https://co.uk")["url_parse_status"] == "invalid"


def test_T2_10_path_significant(psl):
    r = p(psl, "https://exemple.fr/mon-media")
    assert "path_significant" in r["url_issues"] and r["domain_identifies_media"] is False


def test_path_lang_only_is_not_significant(psl):
    r = p(psl, "https://exemple.fr/fr/")
    assert "path_lang_only" in r["url_issues"] and r["domain_identifies_media"] is True


def test_T2_11_private_suffix_platform(psl):
    r = p(psl, "https://monmedia.blogspot.com")
    assert r["registrable_domain"] == "monmedia.blogspot.com"
    assert "private_suffix" in r["url_issues"] and r["platform_hosted"] is True


def test_private_suffix_not_platform(psl):
    r = p(psl, "http://www.exemple.eu.com")  # pseudo-TLD privé (CentralNic), pas une plateforme
    assert r["registrable_domain"] == "exemple.eu.com" and r["platform_hosted"] is False


def test_social_platform(psl):
    r = p(psl, "https://www.youtube.com/@chaine")
    assert r["platform_hosted"] and not r["domain_identifies_media"]


def test_malformed_scheme(psl):
    r = p(psl, "https:/www.exemple.fr")
    assert r["hostname"] == "www.exemple.fr" and "scheme_malformed_fixed" in r["url_issues"]


@pytest.mark.parametrize("v,kind", [("Ma Lettre - Newsletter", "newsletter"), ("App' Mon Journal", "application"),
                                    ("Mon média - Application", "application"), ("exemple.fr - Newsletter", "newsletter")])
def test_descriptor_not_url(psl, v, kind):
    r = p(psl, v)
    assert r["url_parse_status"] == "not_a_url" and r["service_kind"] == kind and r["hostname"] is None


def test_unknown_tld(psl):
    r = p(psl, "https://exemple.nonexistenttld")
    assert r["url_parse_status"] == "invalid" and "unknown_suffix" in r["url_issues"]


# ---------- T3 IDN ----------
def test_T3_1_idn_unicode(psl):
    r = p(psl, "https://café.fr")
    assert r["hostname"] == "xn--caf-dma.fr" and r["hostname_unicode"] == "café.fr" and "idn" in r["url_issues"]
    assert r["registrable_domain"] == "xn--caf-dma.fr"


def test_T3_2_idn_punycode_equivalent(psl):
    a, b = p(psl, "https://café.fr"), p(psl, "https://xn--caf-dma.fr")
    assert (a["hostname"], a["registrable_domain"]) == (b["hostname"], b["registrable_domain"])
    assert b["hostname_unicode"] == "café.fr"


def test_T3_3_label_too_long(psl):
    assert p(psl, "https://" + "a" * 64 + ".fr")["url_parse_status"] == "invalid"


def test_T3_4_mixed_script(psl):
    r = p(psl, "https://exаmple.fr")  # 'а' cyrillique
    assert "mixed_script" in r["url_issues"] and r["hostname"].startswith("xn--")


# ---------- T5.4 aucun accès réseau ----------
def test_T5_4_no_network(psl, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("accès réseau interdit pendant le parsing")
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    for v in ["https://www.exemple.fr", "https://café.fr", "exemple.co.uk", "https://x.blogspot.com"]:
        p(psl, v)


# ---------- Vecteurs de test officiels de la PSL ----------
def _official_vectors(psl_dir):
    pat = re.compile(r"checkPublicSuffix\((null|'[^']*'),\s*(null|'[^']*')\);")
    out = []
    for line in (psl_dir / "test_psl.txt").read_text(encoding="utf-8").splitlines():
        m = pat.search(line)
        if m and not line.strip().startswith("//"):
            a, b = (None if x == "null" else x.strip("'") for x in m.groups())
            out.append((a, b))
    return out


def test_psl_official_vectors(psl, psl_dir):
    import idna
    vectors = _official_vectors(psl_dir)
    assert len(vectors) > 50

    def asc(s):
        return ".".join(idna.encode(l, uts46=True).decode() if not l.isascii() else l.lower() for l in s.split("."))
    failures = []
    for inp, exp in vectors:
        if inp is None:
            continue
        got = psl.registrable_domain(asc(inp)) if inp and not inp.startswith(".") else None
        if got != (asc(exp) if exp else None):
            failures.append((inp, exp, got))
    assert not failures, failures
