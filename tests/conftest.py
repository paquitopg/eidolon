import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / "scripts"))
sys.path.insert(0, str(LAB / "src"))  # eidolon sans `pip install -e .`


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
