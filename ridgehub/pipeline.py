"""End-to-end flow: ELN + CRO -> register -> load assay results -> report.

Each step logs what was loaded and what was rejected, so a scientist can see why a row is missing.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .api import RestClient
from .cro import read_delivery
from .registration import register


def ensure_assays(con: sqlite3.Connection, assays: list[dict]) -> None:
    con.executemany("INSERT OR IGNORE INTO assay VALUES (:assay_id,:name,:target,:readout,:unit)", assays)


def ensure_program(con: sqlite3.Connection, code: str, name: str, target: str, company: str) -> None:
    con.execute("INSERT OR IGNORE INTO program VALUES (?,?,?,?,?)",
                (code, name, target, company, datetime.now(timezone.utc).isoformat(timespec="seconds")))


def load_eln(con: sqlite3.Connection, client: RestClient, program: str, since: str = "") -> dict:
    """Pull synthesised compounds from the electronic lab notebook and register them."""
    n_in = n_new = n_batch = 0
    errors: list[str] = []
    for entry in client.paginate("/eln/compounds", since=since) if since else client.paginate("/eln/compounds"):
        n_in += 1
        try:
            _, _, is_new = register(con, entry["smiles"], program, "ELN", entry["eln_id"],
                                    purity=entry.get("purity"), amount_mg=entry.get("amount_mg"))
        except ValueError as e:
            errors.append(f"ELN {entry['eln_id']}: {e}")
            continue
        n_batch += 1
        n_new += is_new
    _log(con, "ELN", n_in, n_batch, len(errors), errors)
    return {"in": n_in, "batches": n_batch, "new_compounds": n_new, "errors": errors}


def load_assay_api(con: sqlite3.Connection, client: RestClient) -> dict:
    """Pull in-house assay readouts and attach them to registered batches via the ELN id."""
    from .cro import pvalue, to_nm
    n_in = n_ok = 0
    errors: list[str] = []
    for r in client.paginate("/assays/results"):
        n_in += 1
        row = con.execute("SELECT batch_id FROM batch WHERE source='ELN' AND external_id=?",
                          (r["eln_id"],)).fetchone()
        if row is None:
            errors.append(f"assay {r['eln_id']}: no registered batch")
            continue
        try:
            qual, nm = to_nm(str(r["value"]), r["unit"])
        except ValueError as e:
            errors.append(f"assay {r['eln_id']}: {e}")
            continue
        con.execute("INSERT INTO result VALUES (?,?,?,?,?,?,?,?)",
                    (row["batch_id"], r["assay_id"], qual, nm, pvalue(nm), "in-house", "api", r["measured"]))
        n_ok += 1
    _log(con, "assay-api", n_in, n_ok, len(errors), errors)
    return {"in": n_in, "loaded": n_ok, "errors": errors}


def load_cro_delivery(con: sqlite3.Connection, path: Path, program: str, cro: str) -> dict:
    """Register CRO compounds (dedup by structure) and load their results."""
    d = read_delivery(path)
    n_ok = 0
    for r in d.rows:
        try:
            _, batch_id, _ = register(con, r["smiles"], program, cro, r["cro_compound_id"],
                                      purity=float(r["purity"]) if r.get("purity") else None)
        except ValueError as e:
            d.errors.append(f"{path.name}: {r['cro_compound_id']}: {e}")
            continue
        if con.execute("SELECT 1 FROM assay WHERE assay_id=?", (r["assay"],)).fetchone() is None:
            con.execute("INSERT INTO assay VALUES (?,?,?,?,?)", (r["assay"], r["assay"], "", "IC50", "nM"))
        con.execute("INSERT INTO result VALUES (?,?,?,?,?,?,?,?)",
                    (batch_id, r["assay"], r["qualifier"], r["value_nm"], r["pvalue"], cro,
                     path.name, r.get("date", "")))
        n_ok += 1
    _log(con, f"CRO:{cro}", len(d.rows) + len(d.errors), n_ok, len(d.errors), d.errors)
    return {"in": len(d.rows) + len(d.errors), "loaded": n_ok, "errors": d.errors}


def _log(con, source, n_in, n_loaded, n_rejected, messages):
    con.execute("INSERT INTO load_log VALUES (?,?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), source, n_in, n_loaded,
                 n_rejected, " | ".join(messages[:20])))
