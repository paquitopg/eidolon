import gzip
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from enregistrer_certstream import Dedoublonneur, Rotation, ligne  # noqa: E402

MESSAGE = {
    "message_type": "certificate_update",
    "data": {
        "seen": 1796146374.584,
        "source": {"url": "https://mon.willow.ct.letsencrypt.org/2027h1", "type": "tiled"},
        "leaf_cert": {
            "all_domains": ["*.pinchers.com.au", "pinchers.com.au"],
            "not_before": 1796142846,
            "serial_number": "054ABFD9",
            "issuer": {"aggregated": "/C=US/CN=YE2/O=Let's Encrypt"},
        },
    },
}


class TestEnregistreur(unittest.TestCase):
    def test_ligne(self):
        self.assertEqual(ligne(MESSAGE), {
            "recu": 1796146374.584, "domaines": ["*.pinchers.com.au", "pinchers.com.au"],
            "not_before": 1796142846, "emetteur": "/C=US/CN=YE2/O=Let's Encrypt",
            "journal": "https://mon.willow.ct.letsencrypt.org/2027h1", "serie": "054ABFD9"})
        self.assertIsNone(ligne({"message_type": "heartbeat"}))

    def test_rotation_heure(self):
        with tempfile.TemporaryDirectory() as t:
            rot = Rotation(Path(t))
            rot.ecrire({"n": 1}, datetime(2026, 12, 1, 17, 59, 59, tzinfo=timezone.utc))
            rot.ecrire({"n": 2}, datetime(2026, 12, 1, 18, 0, 0, tzinfo=timezone.utc))
            rot.fermer()
            for heure, n in (("17", 1), ("18", 2)):
                with gzip.open(Path(t) / f"2026-12-01/{heure}.jsonl.gz", "rt") as f:
                    self.assertEqual([json.loads(l)["n"] for l in f], [n])

    def test_dedoublonnage(self):
        d = Dedoublonneur()
        a = {"emetteur": "LE", "serie": "01"}
        self.assertTrue(d.nouveau(a, "h1"))
        self.assertFalse(d.nouveau(dict(a), "h1"))  # même certificat, autre journal
        self.assertTrue(d.nouveau({"emetteur": "Autre CA", "serie": "01"}, "h1"))
        self.assertFalse(d.nouveau(a, "h2"))  # encore reconnu l'heure suivante
        d.nouveau({"emetteur": "x", "serie": "x"}, "h3")
        self.assertTrue(d.nouveau(a, "h3"))  # oublié après deux heures


if __name__ == "__main__":
    unittest.main()
