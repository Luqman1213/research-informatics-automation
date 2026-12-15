import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

rdkit = pytest.importorskip  # convenience alias used in chem/registration tests


@pytest.fixture
def con(tmp_path):
    from ridgehub.db import connect
    c = connect(tmp_path / "t.db")
    yield c
    c.close()
