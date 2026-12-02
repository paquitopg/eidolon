"""make donnees (scripts/telecharger_donnees.py) : où va chaque fichier du S3, et quand il est (re)téléchargé.

Aucun accès réseau : on teste les décisions sur des fichiers locaux fictifs.
"""
import hashlib
from pathlib import Path

import telecharger_donnees as td  # scripts/ est dans sys.path (tests/conftest.py)


def md5(texte: str) -> str:
    return hashlib.md5(texte.encode()).hexdigest()


def test_destinations(tmp_path):
    d = lambda cle, **kw: td.destination(cle, kw.get("cs", []), kw.get("mensuel", False), data=tmp_path)
    assert d("reference/cppap/V/media_domains.parquet") == tmp_path / "processed/cppap/V/media_domains.parquet"
    assert d("reference/wordlists/web2/words.txt") == tmp_path / "reference/wordlists/web2/words.txt"
    assert d("reference/wordlists/lexique383/LICENCE.txt") == tmp_path / "reference/wordlists/lexique383/LICENCE.txt"
    assert d("evaluation/propagia/propagia.json") == tmp_path / "evaluation/propagia/propagia.json"
    assert d("reference/lexicon/v1/press_lexicon_v1.csv") == tmp_path / "interim/lexicon/press_lexicon_v1.csv"
    assert d("reference/MANIFEST.json") is None and d("reference/README.md") is None
    assert d("certstream/2026-12-02/12.jsonl.gz") is None  # seulement sur demande
    assert d("certstream/2026-12-02/12.jsonl.gz", cs=["2026-12-02/12"]) == tmp_path / "certstream/2026-12-02/12.jsonl.gz"
    assert d("afnic/mensuel/x.zip") is None and d("afnic/mensuel/x.zip", mensuel=True) is not None


def test_nouveau_a_jour_modifie(tmp_path):
    f = tmp_path / "crtsh" / "exemple.json"
    assert td.decider("crtsh/exemple.json", 5, md5("12345"), f) == "nouveau"
    f.parent.mkdir()
    f.write_text("12345")
    assert td.decider("crtsh/exemple.json", 5, md5("12345"), f) is None              # identique
    assert td.decider("crtsh/exemple.json", 6, md5("123456"), f) == "modifié"        # taille différente
    assert td.decider("crtsh/exemple.json", 5, md5("54321"), f) == "modifié"         # même taille, contenu changé


def test_le_lexique_annote_n_est_jamais_ecrase(tmp_path):
    f = tmp_path / "interim" / "lexicon" / "press_lexicon_annotation_v1.csv"
    f.parent.mkdir(parents=True)
    f.write_text("annotations en cours")
    assert td.decider("reference/lexicon/v1/press_lexicon_annotation_v1.csv", 3, md5("abc"), f) == "protégé"
    assert td.decider("reference/lexicon/v1/press_lexicon_annotation_v1.csv",
                      f.stat().st_size, md5("annotations en cours"), f) is None


def test_certstream_compare_seulement_la_taille(tmp_path):
    """Une heure close ne change plus : pas de recalcul d'empreinte sur ~60 Mo."""
    f = tmp_path / "12.jsonl.gz"
    f.write_bytes(b"x" * 10)
    assert td.decider("certstream/2026-12-02/12.jsonl.gz", 10, md5("autre"), f) is None
    assert td.decider("certstream/2026-12-02/12.jsonl.gz", 11, md5("autre"), f) == "modifié"


def test_etag_multipart_ignore(tmp_path):
    """Un ETag d'envoi en plusieurs parties (« …-3 ») n'est pas un MD5 : seule la taille compte."""
    f = tmp_path / "gros.zip"
    f.write_bytes(b"y" * 10)
    assert td.decider("afnic/mensuel/gros.zip", 10, "0123456789abcdef0123456789abcdef-3", f) is None
