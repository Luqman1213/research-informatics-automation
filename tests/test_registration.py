"""Registration rules: one ID per structure, one batch per sample, idempotent re-loads."""
import pytest

pytest.importorskip("rdkit")

from ridgehub.pipeline import ensure_program  # noqa: E402
from ridgehub.registration import register  # noqa: E402

ACID = "c1ccccc1C(=O)O"


@pytest.fixture
def prog(con):
    ensure_program(con, "P1", "Test programme", "BRD4", "Ridgeline")
    return "P1"


def test_same_structure_from_two_sources_is_one_compound(con, prog):
    c1, b1, new1 = register(con, ACID, prog, "ELN", "E-1")
    c2, b2, new2 = register(con, "c1ccccc1C(=O)[O-].[Na+]", prog, "WuXi", "WX-1")
    assert c1 == c2 and new1 is True and new2 is False
    assert b1 != b2 and b1.endswith("-001") and b2.endswith("-002")
    assert con.execute("SELECT COUNT(*) FROM compound").fetchone()[0] == 1


def test_reload_of_the_same_delivery_creates_nothing(con, prog):
    first = register(con, ACID, prog, "WuXi", "WX-1")
    second = register(con, ACID, prog, "WuXi", "WX-1")
    assert first[:2] == second[:2]
    assert con.execute("SELECT COUNT(*) FROM batch").fetchone()[0] == 1


def test_properties_are_stored_with_the_compound(con, prog):
    cid, _, _ = register(con, ACID, prog, "ELN", "E-1")
    row = con.execute("SELECT mw, clogp, ro5_violations FROM compound WHERE compound_id=?", (cid,)).fetchone()
    assert 121 < row["mw"] < 123 and row["ro5_violations"] == 0


def test_broken_structure_is_rejected(con, prog):
    with pytest.raises(ValueError):
        register(con, "Cc1ccc(", prog, "ELN", "E-2")
    assert con.execute("SELECT COUNT(*) FROM compound").fetchone()[0] == 0
