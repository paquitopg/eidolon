"""scripts/infra_jour.py : score infra (B03) par domaine sur une journée de certstream (fixtures fictives)."""
import csv
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import infra_jour  # noqa: E402


def _heure(dossier: Path, heure: str, lignes: list[dict]) -> Path:
    f = dossier / "certstream" / "2026-12-02" / f"{heure}.jsonl.gz"
    f.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write("".join(json.dumps(l) + "\n" for l in lignes))
    return f


def test_journee(tmp_path, monkeypatch):
    monkeypatch.setattr(infra_jour, "DATA", tmp_path)
    cert = {"recu": 1796203172, "not_before": 1796203000, "emetteur": "CA fictive"}
    _heure(tmp_path, "10", [{**cert, "domaines": ["actu-fictif.fr", "actu-fictif.com"], "serie": "S1"},
                            {**cert, "domaines": ["seul-fictif.fr"], "serie": "S2"}])
    _heure(tmp_path, "14", [{**cert, "domaines": ["reserve-fictif.fr"], "serie": "S3"}])  # heure exclue (B02-T2)
    monkeypatch.setattr(sys, "argv", ["infra_jour", "--jour", "2026-12-02", "--processus", "1"])
    assert infra_jour.main() == 0
    with gzip.open(tmp_path / "infra" / "2026-12-02.csv.gz", "rt", encoding="utf-8") as f:
        lignes = {l["domaine"]: l for l in csv.DictReader(f)}
    assert "reserve-fictif.fr" not in lignes  # aucun nom ne sort d'une heure réservée
    assert float(lignes["actu-fictif.fr"]["infra_valeur"]) == 0.6  # même certificat + même nom : moyenne
    assert lignes["actu-fictif.fr"]["lies_exemples"] == "actu-fictif.com"
    assert float(lignes["seul-fictif.fr"]["infra_valeur"]) == 0.0
    assert "2026-12-02/14" in (tmp_path / "infra" / "2026-12-02.heures.txt").read_text(encoding="utf-8")
