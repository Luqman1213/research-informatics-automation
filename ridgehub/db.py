"""Standard data structure for a small-molecule program (SQLite; same model works on PostgreSQL)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS program (
  code TEXT PRIMARY KEY, name TEXT NOT NULL, target TEXT, company TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS compound (
  compound_id TEXT PRIMARY KEY,           -- RG-000001, parent structure
  inchikey TEXT UNIQUE NOT NULL,
  smiles TEXT NOT NULL,
  mw REAL, clogp REAL, tpsa REAL, hbd INT, hba INT, rotb INT, heavy_atoms INT, ro5_violations INT,
  program TEXT REFERENCES program(code),
  registered TEXT
);
CREATE TABLE IF NOT EXISTS batch (
  batch_id TEXT PRIMARY KEY,              -- RG-000001-002
  compound_id TEXT NOT NULL REFERENCES compound(compound_id),
  source TEXT,                            -- ELN experiment or CRO name
  external_id TEXT,                       -- ELN entry / CRO compound code
  salt TEXT, purity REAL, amount_mg REAL, created TEXT
);
CREATE TABLE IF NOT EXISTS assay (
  assay_id TEXT PRIMARY KEY, name TEXT, target TEXT, readout TEXT, unit TEXT
);
CREATE TABLE IF NOT EXISTS result (
  batch_id TEXT NOT NULL REFERENCES batch(batch_id),
  assay_id TEXT NOT NULL REFERENCES assay(assay_id),
  qualifier TEXT DEFAULT '=',             -- '=', '<', '>'
  value_nm REAL,                          -- normalised to nM
  pvalue REAL,                            -- -log10(M)
  source TEXT, delivery TEXT, measured TEXT
);
CREATE TABLE IF NOT EXISTS load_log (
  run TEXT, source TEXT, n_in INT, n_loaded INT, n_rejected INT, messages TEXT
);
CREATE INDEX IF NOT EXISTS ix_result_batch ON result(batch_id);
CREATE INDEX IF NOT EXISTS ix_batch_ext ON batch(source, external_id);
"""


def connect(path: Path | str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con
