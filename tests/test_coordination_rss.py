from types import SimpleNamespace
import pytest
from eidolon.coordination.collecte_rss import construire_corpus, extraire_flux
NOW="2026-12-03T12:00:00Z"
RSS=b"""<rss version="2.0"><channel><item><title>Une nouvelle bibliotheque ouvre samedi</title><link>https://a.test/article</link><pubDate>Thu, 03 Dec 2026 11:00:00 +0100</pubDate></item></channel></rss>"""
def alert(d,flag,nature="fictif"):
    return SimpleNamespace(id_candidat="cand:"+d,alerte=flag,provenance=SimpleNamespace(nature=nature))
def test_perimetre():
    appels=[]
    def lire(d):
        appels.append(d)
        return RSS
    c=construire_corpus([alert("a.test",True),alert("b.test",False),alert("c.test",True,"réel")],lire,collecte_le=NOW)
    assert appels==["a.test"]
    assert c["publications"][0]["publie_le"]=="2026-12-03T10:00:00Z"
def test_atom_sans_publication():
    atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Une nouvelle bibliotheque ouvre samedi</title><link href="/article"/><updated>2026-12-03T10:00:00Z</updated></entry></feed>'
    assert extraire_flux(atom,"a.test",NOW)[0]["publie_le"] is None
def test_refus():
    with pytest.raises(PermissionError):
        extraire_flux(RSS,"a.test",NOW,"réel")
    with pytest.raises(ValueError):
        extraire_flux(b'<!DOCTYPE rss><rss/>',"a.test",NOW)
    assert not extraire_flux(RSS.replace(b"a.test",b"b.test"),"a.test",NOW)
def test_date_future():
    assert extraire_flux(RSS.replace(b"11:00:00",b"23:00:00"),"a.test",NOW)[0]["publie_le"] is None
