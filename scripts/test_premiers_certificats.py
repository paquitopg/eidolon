import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import premiers_certificats as pc


def cert(not_before, issuer="LE"):
    return {"id": 1, "not_before": not_before, "issuer_name": issuer, "name_value": "x"}


class TestPremiersCertificats(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.rrn = self.tmp / "rrn"
        self.rrn.mkdir()
        (self.rrn / "NDD_RRN.csv").write_text(
            "domain name,created on\nboth[.]com,10/03/2022\ncsvonly[.]ru,06/04/2022\n", encoding="utf-8")
        bundle = {"objects": [{"type": "domain-name", "value": "both.com"},
                              {"type": "domain-name", "value": "stixonly.fm"},
                              {"type": "report"}]}
        (self.rrn / "x_full.json").write_text(json.dumps(bundle), encoding="utf-8")
        self.crt = self.tmp / "crtsh"

    def test_fusion_des_sources(self):
        d = pc.domaines(self.rrn)
        self.assertEqual(d["both.com"], {"source": "csv+stix", "cree_le": date(2022, 3, 10)})
        self.assertEqual(d["stixonly.fm"], {"source": "stix", "cree_le": None})
        self.assertEqual(d["csvonly.ru"]["cree_le"], date(2022, 4, 6))  # jour/mois, pas mois/jour

    def test_premier_apres_creation_ignore_ancien_proprietaire(self):
        info = {"source": "csv", "cree_le": date(2022, 3, 10)}
        l = pc.ligne("d", info, [cert("2022-03-10T15:00:00", "R3"), cert("2019-01-01T00:00:00")], False)
        self.assertEqual(l["premier_certificat"], "2019-01-01T00:00:00")
        self.assertEqual(l["premier_apres_creation"], "2022-03-10T15:00:00")
        self.assertEqual(l["emetteur_premier_apres_creation"], "R3")

    def test_tolerance_d_un_jour(self):
        info = {"source": "csv", "cree_le": date(2022, 3, 10)}
        l = pc.ligne("d", info, [cert("2022-03-09T23:00:00")], False)
        self.assertEqual(l["premier_apres_creation"], "2022-03-09T23:00:00")

    def test_statuts(self):
        info = {"source": "stix", "cree_le": None}
        self.assertEqual(pc.ligne("d", info, [], False)["statut"], "aucun certificat")
        self.assertEqual(pc.ligne("d", info, [], False)["nb_certificats"], 0)
        self.assertEqual(pc.ligne("d", info, None, True)["statut"], "échec")
        self.assertEqual(pc.ligne("d", info, None, False)["statut"], "non collecté")
        self.assertEqual(pc.ligne("d", info, [cert("2023-05-25T23:28:02")], False)["premier_apres_creation"], "")

    def test_collecte_reprenable_et_echecs(self):
        self.crt.mkdir()
        (self.crt / "both.com.json").write_text("[]", encoding="utf-8")
        reponses = {"csvonly.ru": [cert("2022-04-06T10:00:00")], "stixonly.fm": None}
        with mock.patch.object(pc, "certificats", side_effect=lambda d: reponses[d]) as m, \
                mock.patch.object(pc, "PAUSE", 0):
            pc.collecter(self.rrn, self.crt)
        self.assertEqual(sorted(c.args[0] for c in m.call_args_list), ["csvonly.ru", "stixonly.fm"])
        self.assertFalse((self.crt / "stixonly.fm.json").exists())
        sortie = self.tmp / "resume.csv"
        pc.resumer(self.rrn, self.crt, sortie)
        texte = sortie.read_text(encoding="utf-8")
        self.assertIn("stixonly.fm,stix,", texte)
        self.assertIn("échec", texte)
        self.assertEqual(len(texte.strip().splitlines()), 4)


if __name__ == "__main__":
    unittest.main()
