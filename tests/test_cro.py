"""Unit handling and delivery validation need no RDKit."""
from pathlib import Path

import pytest

from ridgehub.cro import pvalue, read_delivery, to_nm


@pytest.mark.parametrize("value,unit,expected", [
    ("100", "nM", ("=", 100.0)),
    ("0.1", "uM", ("=", 100.0)),
    ("0.0001", "mM", ("=", 100.0)),
    (">10", "uM", (">", 10000.0)),
    ("< 5", "nM", ("<", 5.0)),
    ("1,5", "uM", ("=", 1500.0)),
])
def test_units_normalised_to_nm(value, unit, expected):
    assert to_nm(value, unit) == expected


@pytest.mark.parametrize("value,unit", [("10", "mg/mL"), ("0", "nM"), ("-5", "nM"), ("abc", "nM")])
def test_bad_values_rejected(value, unit):
    with pytest.raises(ValueError):
        to_nm(value, unit)


def test_pvalue():
    assert pvalue(1.0) == 9.0        # 1 nM  -> pIC50 9
    assert pvalue(1000.0) == 6.0     # 1 µM  -> pIC50 6


def test_delivery_semicolon_csv_and_row_errors():
    d = read_delivery(Path("data/cro/wuxi_2026_12_batch7.csv"))
    ids = [r["cro_compound_id"] for r in d.rows]
    assert "WX-0001" in ids and d.rows[0]["value_nm"] == 85.0
    assert any(r["qualifier"] == ">" for r in d.rows)
    assert len(d.errors) == 3        # unknown unit, empty SMILES, negative value
    assert any("empty SMILES" in e for e in d.errors)
    assert all(":" in e for e in d.errors)   # every error names the file and line


def test_missing_columns_reported(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("compound,result\nA,1\n")
    d = read_delivery(p)
    assert d.rows == [] and "missing columns" in d.errors[0]
