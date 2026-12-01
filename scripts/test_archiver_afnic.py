import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import archiver_afnic as aa  # noqa: E402


class TestArchiverAfnic(unittest.TestCase):
    def test_quotidien_ignore_absents_et_incomplets(self):
        reponses = {
            "20261130_CREA_fr.txt": b"#entete\nexemple.fr\n#EOF\n",
            "20261129_CREA_fr.txt": b"<html>erreur</html>",
            "20261128_CREA_fr.txt": None,  # 404 : trop ancien
        }
        with tempfile.TemporaryDirectory() as t, \
                mock.patch.object(aa, "telecharger", side_effect=lambda u: reponses[u.rsplit("/", 1)[1]]) as m:
            d = Path(t)
            aa.quotidien(3, date(2026, 12, 1), d)
            self.assertEqual([p.name for p in d.iterdir()], ["20261130_CREA_fr.txt"])
            aa.quotidien(1, date(2026, 12, 1), d)  # déjà présent : pas de nouvelle requête
            self.assertEqual(m.call_count, 3)

    def test_dernier_mensuel(self):
        page = ('<a href="https://x/202609_OPENDATA_A-NomsDeDomaineEnPointFr.zip">'
                '<a href="https://x/202610_OPENDATA_A-NomsDeDomaineEnPointFr.zip">'
                '<a href="https://x/202611_OPENDATA_B-IndicateursParPays.zip">')
        self.assertEqual(aa.dernier_mensuel(page), "https://x/202610_OPENDATA_A-NomsDeDomaineEnPointFr.zip")
        self.assertIsNone(aa.dernier_mensuel("<html></html>"))


if __name__ == "__main__":
    unittest.main()
