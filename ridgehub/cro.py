"""CRO data deliveries: validate the file, normalise units, map CRO codes to registered batches."""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = {"cro_compound_id", "smiles", "assay", "result", "unit"}
UNIT_TO_NM = {"nm": 1.0, "um": 1e3, "µm": 1e3, "mm": 1e6, "m": 1e9, "pm": 1e-3}


@dataclass
class Delivery:
    rows: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def to_nm(value: str, unit: str) -> tuple[str, float]:
    """'>10' µM -> ('>', 10000.0). Returns qualifier and value in nM."""
    v = value.strip()
    qual = "="
    if v[:1] in "<>":
        qual, v = v[0], v[1:].strip()
    factor = UNIT_TO_NM.get(unit.strip().lower())
    if factor is None:
        raise ValueError(f"unknown unit {unit!r}")
    x = float(v.replace(",", "."))
    if x <= 0:
        raise ValueError(f"non-positive value {value!r}")
    return qual, x * factor


def pvalue(nm: float) -> float:
    return round(9 - math.log10(nm), 2)


def read_delivery(path: Path) -> Delivery:
    d = Delivery()
    with path.open(newline="", encoding="utf-8-sig") as f:
        sample = f.read(2048)
        f.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        reader = csv.DictReader(f, dialect=dialect)
        cols = {c.strip().lower() for c in reader.fieldnames or []}
        missing = REQUIRED - cols
        if missing:
            d.errors.append(f"{path.name}: missing columns {sorted(missing)}")
            return d
        for n, raw in enumerate(reader, start=2):
            r = {k.strip().lower(): (v or "").strip() for k, v in raw.items()}
            try:
                qual, nm = to_nm(r["result"], r["unit"])
            except ValueError as e:
                d.errors.append(f"{path.name}:{n}: {e}")
                continue
            if not r["smiles"]:
                d.errors.append(f"{path.name}:{n}: empty SMILES")
                continue
            d.rows.append({**r, "qualifier": qual, "value_nm": nm, "pvalue": pvalue(nm)})
    return d
