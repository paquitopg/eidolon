"""Tests : lecture du corpus RSS (A08) par reference/charger.py. Articles fictifs."""
import gzip
import json

from eidolon.reference.charger import corpus_rss


def ecrire(dossier, jour, articles):
    with gzip.open(dossier / f"{jour}.jsonl.gz", "wt", encoding="utf-8") as g:
        for a in articles:
            g.write(json.dumps(a) + "\n")


def article(url, publie_le):
    return {"url": url, "titre": "t", "chapo": "", "publie_le": publie_le, "domaine": "journal-fictif.fr", "langue": "fr"}


def test_fenetre_de_7_jours(tmp_path):
    ecrire(tmp_path, "2026-11-25", [article("vieux", "2026-11-25T23:00:00Z")])
    ecrire(tmp_path, "2026-11-26", [article("limite", "2026-11-26T12:00:00Z"), article("avant", "2026-11-26T11:00:00Z")])
    ecrire(tmp_path, "2026-12-03", [article("recent", "2026-12-03T11:00:00Z"), article("futur", "2026-12-03T13:00:00Z")])
    urls = {a["url"] for a in corpus_rss("2026-12-03T12:00:00Z", dossier=tmp_path)}
    assert urls == {"limite", "recent"}


def test_jours_sans_fichier(tmp_path):
    assert corpus_rss("2026-12-03T12:00:00Z", dossier=tmp_path) == []


def test_ligne_abimee_ignoree_sans_tout_planter(tmp_path):
    """Le corpus RSS est un appoint lu à chaque run : une ligne abîmée ne doit pas faire planter le
    pipeline. Elle est ignorée, les bonnes lignes du même fichier restent."""
    with gzip.open(tmp_path / "2026-12-03.jsonl.gz", "wt", encoding="utf-8") as g:
        g.write(json.dumps(article("ok", "2026-12-03T11:00:00Z")) + "\n")
        g.write("{ json invalide\n")                                   # JSON cassé
        g.write(json.dumps({"url": "sans-date"}) + "\n")               # publie_le absent
        g.write(json.dumps(article("date-mal-formee", "pas-une-date")) + "\n")
        g.write(json.dumps(article("ok2", "2026-12-03T10:00:00Z")) + "\n")
    urls = {a["url"] for a in corpus_rss("2026-12-03T12:00:00Z", dossier=tmp_path)}
    assert urls == {"ok", "ok2"}


def test_archive_tronquee_n_arrete_pas_le_run(tmp_path):
    """Une archive gzip tronquée (enregistreur coupé) ne lève pas : le run continue, on garde ce qui
    a pu être lu (comme certstream). L'invariant est l'absence d'exception, pas le contenu exact."""
    corps = (json.dumps(article("ok", "2026-12-03T11:00:00Z")) + "\n"
             + json.dumps(article("ok2", "2026-12-03T10:30:00Z")) + "\n").encode()
    complet = gzip.compress(corps)
    (tmp_path / "2026-12-03.jsonl.gz").write_bytes(complet[:len(complet) // 2])  # coupé au milieu
    assert isinstance(corpus_rss("2026-12-03T12:00:00Z", dossier=tmp_path), list)  # ne lève pas
