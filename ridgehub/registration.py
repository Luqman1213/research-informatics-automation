"""Compound registration: one parent ID per unique structure (InChIKey), one batch per sample."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .chem import properties, standardize


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _next_id(con: sqlite3.Connection) -> str:
    n = con.execute("SELECT COUNT(*) FROM compound").fetchone()[0]
    return f"RG-{n + 1:06d}"


def register(con: sqlite3.Connection, smiles: str, program: str, source: str, external_id: str,
             purity: float | None = None, amount_mg: float | None = None) -> tuple[str, str, bool]:
    """Returns (compound_id, batch_id, is_new_compound). Idempotent per (source, external_id)."""
    row = con.execute("SELECT batch_id, compound_id FROM batch WHERE source=? AND external_id=?",
                      (source, external_id)).fetchone()
    if row:
        return row["compound_id"], row["batch_id"], False
    std = standardize(smiles)
    hit = con.execute("SELECT compound_id FROM compound WHERE inchikey=?", (std.inchikey,)).fetchone()
    new = hit is None
    if new:
        cid = _next_id(con)
        p = properties(std.mol)
        con.execute(
            "INSERT INTO compound VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (cid, std.inchikey, std.smiles, p["mw"], p["clogp"], p["tpsa"], p["hbd"], p["hba"],
             p["rotb"], p["heavy_atoms"], p["ro5_violations"], program, _now()))
    else:
        cid = hit["compound_id"]
    nb = con.execute("SELECT COUNT(*) FROM batch WHERE compound_id=?", (cid,)).fetchone()[0]
    bid = f"{cid}-{nb + 1:03d}"
    con.execute("INSERT INTO batch VALUES (?,?,?,?,?,?,?,?)",
                (bid, cid, source, external_id, ".".join(std.removed_fragments) or None,
                 purity, amount_mg, _now()))
    return cid, bid, new
