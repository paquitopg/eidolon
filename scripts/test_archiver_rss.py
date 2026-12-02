import gzip
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import archiver_rss as ar  # noqa: E402

MAINTENANT = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>Journal fictif</title>
<item><title>Un pont rouvre &amp; la ville respire</title><link>https://journal-fictif.fr/a1</link>
<description>&lt;p&gt;Le pont &lt;b&gt;central&lt;/b&gt; rouvre ce matin.&lt;/p&gt;</description>
<pubDate>Wed, 02 Dec 2026 08:30:00 +0100</pubDate></item>
<item><title>Article sans date</title><link>https://journal-fictif.fr/a2</link><description>x</description></item>
<item><title>Trop ancien</title><link>https://journal-fictif.fr/vieux</link><pubDate>Mon, 02 Nov 2026 08:00:00 GMT</pubDate></item>
<item><title>   </title><link>https://journal-fictif.fr/sans-titre</link></item>
<item><title>Lien invalide</title><link>javascript:alert(1)</link></item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Gazette fictive</title>
<entry><title>Élections : le maire candidat</title><link rel="alternate" href="https://gazette-fictive.fr/e1"/>
<summary>""" + "mot " * 300 + """</summary><updated>2026-12-03T06:00:00Z</updated></entry>
</feed>"""

FLUX = [{"url_flux": "https://journal-fictif.fr/rss", "domaine": "journal-fictif.fr", "langue": "fr"},
        {"url_flux": "https://gazette-fictive.fr/atom", "domaine": "gazette-fictive.fr", "langue": "fr"},
        {"url_flux": "https://panne-fictive.fr/rss", "domaine": "panne-fictive.fr", "langue": "fr"}]


def faux_telecharger(url):
    if "panne" in url:
        raise TimeoutError("délai dépassé")
    return (RSS if "journal" in url else ATOM).encode()


def lignes(dossier):
    return {a["url"]: a for f in sorted(dossier.glob("*.jsonl.gz"))
            for a in map(json.loads, gzip.open(f, "rt", encoding="utf-8"))}


class TestArchiverRss(unittest.TestCase):
    def test_lire_rss_et_atom(self):
        rss = ar.lire_flux(RSS.encode())
        self.assertEqual([a["url"] for a in rss],
                         ["https://journal-fictif.fr/a1", "https://journal-fictif.fr/a2", "https://journal-fictif.fr/vieux"])
        self.assertEqual(rss[0]["titre"], "Un pont rouvre & la ville respire")
        self.assertEqual(rss[0]["chapo"], "Le pont central rouvre ce matin.")
        self.assertEqual(rss[0]["publie_le"], datetime(2026, 12, 2, 7, 30, tzinfo=timezone.utc))
        self.assertIsNone(rss[1]["publie_le"])
        atom = ar.lire_flux(ATOM.encode())
        self.assertEqual(atom[0]["url"], "https://gazette-fictive.fr/e1")
        self.assertLessEqual(len(atom[0]["chapo"]), ar.CHAPO_MAX)

    def test_archiver_trie_par_jour_dedoublonne_et_signale_les_echecs(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            bilan = ar.archiver(FLUX, d, MAINTENANT, faux_telecharger)
            self.assertEqual(bilan["https://journal-fictif.fr/rss"], 2)  # « trop ancien » écarté
            self.assertTrue(bilan["https://panne-fictive.fr/rss"].startswith("échec"))
            self.assertEqual(sorted(p.name for p in d.iterdir()), ["2026-12-02.jsonl.gz", "2026-12-03.jsonl.gz"])
            a = lignes(d)
            self.assertTrue(a["https://journal-fictif.fr/a2"]["date_approchee"])
            self.assertEqual(a["https://journal-fictif.fr/a1"]["domaine"], "journal-fictif.fr")
            self.assertEqual(set(a["https://gazette-fictive.fr/e1"]), {
                "url", "titre", "chapo", "publie_le", "date_approchee", "domaine", "langue", "flux"})
            bilan = ar.archiver(FLUX, d, MAINTENANT, faux_telecharger)  # relance : rien de neuf
            self.assertEqual(bilan["https://journal-fictif.fr/rss"], 0)
            self.assertEqual(len(lignes(d)), 3)

    def test_purge_au_dela_de_la_conservation(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            ar._ecrire_jour(d / "2026-11-25.jsonl.gz", {"u": {"url": "u", "publie_le": "2026-11-25T00:00:00Z"}})
            ar._ecrire_jour(d / "2026-11-26.jsonl.gz", {"v": {"url": "v", "publie_le": "2026-11-26T00:00:00Z"}})
            ar.archiver([], d, MAINTENANT, faux_telecharger)
            self.assertEqual([p.name for p in d.iterdir()], ["2026-11-26.jsonl.gz"])

    def test_flux_invalide(self):
        with self.assertRaises(Exception):
            ar.lire_flux(b"<html>pas un flux")


if __name__ == "__main__":
    unittest.main()
