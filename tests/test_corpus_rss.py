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
