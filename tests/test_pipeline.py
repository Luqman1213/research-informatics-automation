"""End-to-end: ELN + assay API + CRO file -> dashboard, with rejects logged not dropped."""
import json
from pathlib import Path

import pytest

pytest.importorskip("rdkit")

from ridgehub.__main__ import demo  # noqa: E402
from ridgehub.db import connect  # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("build")
    return demo(out), out


def test_eln_load(built):
    r, _ = built
    assert r["eln"]["batches"] == 13           # 14 entries, one unparseable
    assert r["eln"]["new_compounds"] == 12     # the hydrochloride is the same parent as compound 1
    assert len(r["eln"]["errors"]) == 1


def test_results_without_a_registered_batch_are_rejected(built):
    r, _ = built
    assert len(r["assays"]["errors"]) == 1
    assert "ELN-2026-9999" in r["assays"]["errors"][0]


def test_cro_delivery_rows_and_errors(built):
    r, _ = built
    assert r["cro"]["loaded"] == 4 and len(r["cro"]["errors"]) == 3


def test_units_arrived_in_nm(built):
    _, out = built
    con = connect(out / "ridgehub.db")
    v = con.execute("SELECT value_nm FROM result WHERE delivery='wuxi_2026_12_batch7.csv' "
                    "ORDER BY value_nm").fetchall()
    assert v[0]["value_nm"] == 85.0            # 0.085 µM
    assert max(x["value_nm"] for x in v) == 10000.0   # >10 µM
    con.close()


def test_project_table_and_dashboard(built):
    r, out = built
    rows = json.loads((out / "project_table.json").read_text())
    assert len(rows) == r["compounds"] > 10
    best = rows[0]
    assert best["primary_nm"] is not None and best["lle"] is not None
    assert any(x["selectivity"] for x in rows)
    html = (out / "dashboard.html").read_text()
    assert "<svg" in html and "RGX-01" in html and "Data loads" in html


def test_every_load_is_logged(built):
    _, out = built
    con = connect(out / "ridgehub.db")
    srcs = {r["source"] for r in con.execute("SELECT source FROM load_log")}
    assert srcs == {"ELN", "assay-api", "CRO:WuXi"}
    con.close()
