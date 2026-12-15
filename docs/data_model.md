# Data model

```
program ──< compound ──< batch ──< result >── assay
                                    │
                                 load_log
```

| Table | One row is | Key fields |
|---|---|---|
| `program` | a project or spin-out | code, target, company |
| `compound` | a unique **parent structure** | InChIKey (unique), canonical SMILES, MW, cLogP, TPSA, Ro5 |
| `batch` | one physical sample | source (ELN / CRO name), external id, salt, purity, amount |
| `assay` | a measurement method | readout, unit |
| `result` | one measurement of one batch | qualifier (`=`, `<`, `>`), value in nM, pIC50, provenance |
| `load_log` | one data load | rows in, loaded, rejected, messages |

Three rules keep the data usable:

* **One structure, one ID.** Identity is the InChIKey of the standardised parent, so a
  hydrochloride from chemistry and a free base from a CRO are the same compound with two batches.
* **One unit.** Everything is stored in nM with a separate qualifier column, so `>10 µM` stays
  comparable and is never averaged as if it were 10.
* **Provenance on every row.** Each result records the source and the delivery it came from, so a
  number in the dashboard can always be traced back to a file or an API call.
