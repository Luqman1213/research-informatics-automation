# ridgehub — research informatics automation for small-molecule programmes

Automated data flows between an **electronic lab notebook**, **compound registration**, **assay
data** and **CRO deliveries**, with cheminformatics workflows on top and a self-service project
dashboard at the end. Built as a working prototype of the recurring work in a drug discovery
organisation: the same requests ("which compounds are in this series?", "where is the data from
last week's CRO delivery?") turned into one documented pipeline instead of a folder of one-off
scripts.

```
ELN (REST)  ─┐
assay API   ─┼─> standardise structures ─> register compound + batch ─> results in nM
CRO file    ─┘        (RDKit)                 (one ID per structure)        │
                                                                            v
                                            project table · dashboard · load log
```

## Quick start

```bash
pip install -r requirements.txt
python -m ridgehub demo        # runs the whole flow on the bundled sample data
pytest -q
```

Output:

```
ELN:    14 entries -> 13 batches (12 new structures), 1 rejected
Assay:  29 results -> 28 loaded, 1 rejected
CRO:     7 rows    -> 4 loaded, 3 rejected
Project table: 15 compounds -> build/dashboard.html
  rejected: ELN ELN-2026-0014: cannot parse SMILES
  rejected: assay ELN-2026-9999: no registered batch
  rejected: wuxi_2026_12_batch7.csv:6: unknown unit 'uL/min/mg'
  rejected: wuxi_2026_12_batch7.csv:7: empty SMILES
  rejected: wuxi_2026_12_batch7.csv:8: non-positive value '-5'
```

`build/dashboard.html` is the project table scientists actually ask for: structure image, MW,
cLogP, TPSA, Rule-of-5, primary assay, counter-screen, selectivity, LLE, batches and their
sources — plus a log of every data load with the rows that were rejected and why. CI uploads it
as a build artifact.

## What it does

**Data flows.** `ridgehub.api.RestClient` talks to the ELN and assay APIs: bearer auth, paging,
exponential-backoff retries on 429/5xx. A bundled mock API (`ridgehub.mock_api`) makes the whole
pipeline runnable and testable with no external systems.

**Compound registration.** Identity is the InChIKey of the **standardised parent**: salts and
solvents stripped, charges neutralised, canonical tautomer (RDKit `MolStandardize`). So a
hydrochloride synthesised in-house and a free base delivered by a CRO become one compound with
two batches, not two entries that nobody notices are the same. Re-running a delivery is
idempotent.

**CRO deliveries.** Comma, semicolon or tab files; nM/µM/mM/pM all normalised to nM; `>10 µM`
keeps its qualifier in a separate column so it is never averaged as a number; every bad row is
rejected with file and line number instead of silently dropped.

**Cheminformatics.** Standardisation, physicochemical properties and Rule-of-5, Morgan
fingerprints with Tanimoto similarity search, SMARTS substructure search, structure drawing.

**HPC.** `ridgehub.hpc` splits a compound list into chunks and writes a Slurm **array job**
(partition, cpus, memory, walltime, `%20` concurrency cap, conda env), for descriptor
calculation, conformer generation or docking. Submits with `sbatch`, or dry-runs when no
cluster is present.

**Documentation and templates.** [Onboarding a new programme](docs/onboarding_new_program.md)
(naming rules, the 5 steps), [data model](docs/data_model.md) and a
[CRO delivery template](templates/cro_delivery_template.csv) to send to vendors — the part that
decides whether a self-service workflow is actually adopted.

## Design decisions

| Decision | Why |
|---|---|
| Identity = InChIKey of the standardised parent | the same molecule must never get two IDs, whichever system it arrives from |
| Results stored in nM with a separate qualifier | `>10 µM` stays comparable and is never averaged as 10 |
| Rejected rows logged, never dropped | a scientist can see why their compound is missing from the table |
| Compound / batch split | chemistry resupplies and CRO lots are different samples of one structure |
| SQLite, plain SQL | the same schema runs on PostgreSQL; no ORM to learn |
| Standard library for HTTP | one dependency (RDKit), easy to install on a cluster |

## Repository

```
ridgehub/
  chem.py           standardisation, properties, similarity and substructure search
  db.py             schema: program, compound, batch, assay, result, load_log
  registration.py   compound and batch registration (idempotent)
  api.py            REST client: auth, paging, retries
  mock_api.py       local ELN/assay API for demos and tests
  cro.py            CRO delivery validation and unit normalisation
  pipeline.py       the three loaders, each with a load log
  views.py          project table and HTML dashboard
  hpc.py            Slurm array jobs
  __main__.py       CLI
data/               sample ELN/assay API payloads and a CRO delivery
docs/               onboarding guide, data model
templates/          CRO delivery template
tests/              pytest: units, structures, registration, API, HPC, end-to-end
```

Python 3.10+, RDKit. CI runs the tests and the full demo on every push.

The compounds in the sample data are invented analogues used to exercise the pipeline; they are
not real project data.
