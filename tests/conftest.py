import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / "scripts"))
sys.path.insert(0, str(LAB / "src"))  # eidolon sans `pip install -e .`

# Isolation : un module importé à la collecte peut modifier l'environnement (ex. evaluation/c04_volume.py active
# EIDOLON_RESSOURCES_STRICTES à l'import). Chaque test repart de l'environnement du lancement de pytest.
VARIABLES_ISOLEES = ("EIDOLON_RESSOURCES_STRICTES",)
_ENV_LANCEMENT = {v: os.environ.get(v) for v in VARIABLES_ISOLEES}  # conftest est importé avant les tests


@pytest.fixture(autouse=True)
def _environnement_du_lancement():
    # MonkeyPatch propre à cette fixture : un monkeypatch.undo() dans un test ne l'annule pas.
    with pytest.MonkeyPatch.context() as mp:
        for v, valeur in _ENV_LANCEMENT.items():
            if valeur is None:
                mp.delenv(v, raising=False)
            else:
                mp.setenv(v, valeur)
        yield


def _latest(parent: Path, what: str) -> Path:
    """Dernier snapshot daté ; saute le test si les données (ignorées par Git) sont absentes."""
    dirs = sorted(p for p in parent.iterdir() if p.is_dir()) if parent.is_dir() else []
    if not dirs:
        pytest.skip(f"{what} absent ({parent.relative_to(LAB)}) : lancer l'acquisition d'abord")
    return dirs[-1]


@pytest.fixture(scope="session")
def psl_dir() -> Path:
    return _latest(LAB / "data" / "reference" / "psl", "Public Suffix List")


@pytest.fixture(scope="session")
def psl(psl_dir):
    from cppap_lib.psl import PublicSuffixList
    return PublicSuffixList(psl_dir / "public_suffix_list.dat")


@pytest.fixture(scope="session")
def raw_dir() -> Path:
    return _latest(LAB / "data" / "raw" / "cppap", "snapshot CPPAP")


@pytest.fixture(scope="session")
def processed_dir(raw_dir) -> Path:
    return LAB / "data" / "processed" / "cppap" / raw_dir.name
