"""CLI: python -m ridgehub demo    |    python -m ridgehub run --config project.yaml"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .api import RestClient
from .db import connect
from .mock_api import serve
from .pipeline import ensure_assays, ensure_program, load_assay_api, load_cro_delivery, load_eln
from .views import dashboard_html, project_table

ROOT = Path(__file__).resolve().parent.parent
ASSAYS = [
    {"assay_id": "BRD4_BD1_TR_FRET", "name": "BRD4 BD1 TR-FRET", "target": "BRD4", "readout": "IC50", "unit": "nM"},
    {"assay_id": "BRD2_BD1_TR_FRET", "name": "BRD2 BD1 TR-FRET", "target": "BRD2", "readout": "IC50", "unit": "nM"},
    {"assay_id": "CELL_MV411", "name": "MV4-11 viability", "target": "cell", "readout": "IC50", "unit": "nM"},
    {"assay_id": "HLM_CLINT", "name": "Human liver microsomes", "target": "ADME", "readout": "CLint", "unit": "nM"},
]


def demo(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    db = out_dir / "ridgehub.db"
    db.unlink(missing_ok=True)
    con = connect(db)
    ensure_program(con, "RGX-01", "RGX-01 bromodomain programme", "BRD4", "Ridgeline spin-out")
    ensure_assays(con, ASSAYS)

    srv, url = serve()
    try:
        client = RestClient(url, token="demo-token")
        eln = load_eln(con, client, "RGX-01")
        assays = load_assay_api(con, client)
    finally:
        srv.shutdown()
    cro = load_cro_delivery(con, ROOT / "data" / "cro" / "wuxi_2026_12_batch7.csv", "RGX-01", "WuXi")
    con.commit()

    rows = project_table(con, "RGX-01", "BRD4_BD1_TR_FRET", "BRD2_BD1_TR_FRET")
    try:
        html = dashboard_html(con, "RGX-01", "BRD4_BD1_TR_FRET", "BRD2_BD1_TR_FRET")
    except ImportError:
        html = dashboard_html(con, "RGX-01", "BRD4_BD1_TR_FRET", "BRD2_BD1_TR_FRET", draw=False)
    (out_dir / "dashboard.html").write_text(html, encoding="utf-8")
    (out_dir / "project_table.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    con.close()
    return {"eln": eln, "assays": assays, "cro": cro, "compounds": len(rows)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ridgehub", description="Research data automation for small-molecule programmes")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the full flow on the bundled sample data")
    d.add_argument("--out", type=Path, default=ROOT / "build")
    args = ap.parse_args(argv)

    r = demo(args.out)
    print(f"ELN:   {r['eln']['in']:>3} entries -> {r['eln']['batches']} batches "
          f"({r['eln']['new_compounds']} new structures), {len(r['eln']['errors'])} rejected")
    print(f"Assay: {r['assays']['in']:>3} results -> {r['assays']['loaded']} loaded, "
          f"{len(r['assays']['errors'])} rejected")
    print(f"CRO:   {r['cro']['in']:>3} rows    -> {r['cro']['loaded']} loaded, {len(r['cro']['errors'])} rejected")
    print(f"Project table: {r['compounds']} compounds -> {args.out}/dashboard.html")
    for e in r["eln"]["errors"] + r["assays"]["errors"] + r["cro"]["errors"]:
        print(f"  rejected: {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
