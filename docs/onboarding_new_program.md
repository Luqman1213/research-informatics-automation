# Onboarding a new small-molecule programme

Standard steps so every programme and spin-out company uses the same data structures.
Takes about 30 minutes instead of a week of ad-hoc scripts.

1. **Create the programme**

   ```python
   from ridgehub.db import connect
   from ridgehub.pipeline import ensure_program, ensure_assays
   con = connect("rgx02.db")
   ensure_program(con, "RGX-02", "RGX-02 kinase programme", "CDK12", "Spin-out AG")
   ```

2. **Define the assays** before any data arrives, with the unit the project reports in.

   ```python
   ensure_assays(con, [
       {"assay_id": "CDK12_ADP_GLO", "name": "CDK12 ADP-Glo", "target": "CDK12",
        "readout": "IC50", "unit": "nM"},
   ])
   ```

3. **Connect the ELN.** Point `RestClient` at the ELN API and run `load_eln` on a schedule
   (cron or a Slurm `--begin` job). Re-runs are safe: a batch already registered under the same
   ELN id is skipped.

4. **Agree the CRO template.** Send the CRO `templates/cro_delivery_template.csv`. The loader
   accepts comma, semicolon or tab files and any of nM/µM/mM, and rejects rows with a clear
   message instead of guessing.

5. **Publish the dashboard.** `python -m ridgehub demo` shows the pattern; for a real programme
   call `views.dashboard_html` with the programme's primary assay and counter-screen.

## Naming rules

| Item | Format | Example |
|---|---|---|
| Compound (parent structure) | `RG-000000` | `RG-000042` |
| Batch (one physical sample) | `RG-000000-000` | `RG-000042-002` |
| Assay | upper snake case, target first | `BRD4_BD1_TR_FRET` |
| Programme | `RGX-00` | `RGX-01` |

A compound ID is tied to the **standardised parent structure** (salts removed, neutralised,
canonical tautomer), so the same molecule from chemistry and from a CRO never gets two IDs.
