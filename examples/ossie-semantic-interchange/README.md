# Apache Ossie interchange: a stationery shop

Can a reporting team trace an order to a customer without connecting to a
database? Start with a synthetic [semantic model](shop.ossie.yaml), inspect
its joins, then exchange a model, ontology and mapping in two compatible shapes.
This Community walkthrough needs **TOKN v0.3.164+**. No API key, database,
Python converter or model is required.

Run these commands from this folder after [installing TOKN](../../README.md).
Check `tokn ontology ossie --help` first. For offline use, disable startup
registration and update checks in your shell (see [.env.example](.env.example)):

```sh
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
```

PowerShell: `$env:TOKN_NO_REGISTER = '1'; $env:TOKN_NO_UPDATE_CHECK = '1'`.

## Worked — trace a purchase

```sh
tokn ontology ossie validate shop.ossie.yaml --report
tokn ontology ossie inspect shop.ossie.yaml --json
tokn ontology ossie validate invalid_shop.ossie.yaml --json
```

Expect three datasets, twelve fields, two metrics, two dataset joins
(`model_relationships`) and no concept relationships (`ontology_relationships`).
`PaperKite` adds a display preference, so the model is valid but not fully
portable. The last command **should exit 3**: the primary key names a missing
field and the two sides of the join have different column counts.

```sh
tokn ontology build --source ossie:shop.ossie.yaml --out work/ir
tokn ontology join-path Order Customer --out work/ir
tokn ontology graph --out work/ir --json
```

Look for a single join on `customer_id`. The graph also connects orders to
products. The SQL is a preview, not a query that ran. The build imports
declarations, not records: it cannot prove uniqueness or promote an
informational primary key to an enforced constraint. Metrics do not become
columns. Read `work/ir/report.md` for warnings.

## Guided — send the same ontology to two consumers

One consumer expects structured sources. The other expects flat table names.
Predict which document keys change, then compare the JSON:

```sh
tokn ontology ossie emit --out work/ir --dir work/main --encoding json
tokn ontology ossie emit --out work/ir --dir work/pinned --encoding json --compat pinned
tokn ontology ossie validate work/main --compat main --report
tokn ontology ossie validate work/pinned --compat pinned --report
tokn ontology export --out work/ir --format ossie-json --compat pinned
```

Check `shop.semantic_model.json`, `shop.ontology.json` and `shop.mapping.json`
in each directory. Main uses table identifiers and `concepts[].name`; pinned
uses strings such as `retail.orders` and `ontology[].concept`. Both mapping
references must name their companion documents. An empty list of concept
mappings is a warning here: the build has no verified row identifiers.
The export describes the inferred ontology, not a lossless copy of the input.
Omit `--encoding json` to write YAML. The final command prints the pinned
semantic model alone; compare it with `work/pinned/shop.semantic_model.json`.

```sh
tokn ontology ossie load-rdf work/main --dataset shop --base-dir work/rdf --json
tokn ontology ossie converters
tokn ontology ossie converters microsoft
```

The RDF receipt counts metadata triples saved in `work/rdf/shop.nq`. Mappings
are validated, not executed. The catalog lists 35 external converters
without installing or invoking them. The detail page explains when to use
the pinned shape and lists local alternatives.

**Optional check:** with Python 3.9+ installed, run `python verify.py`
(`python3 verify.py` on macOS/Linux). The standard-library checker verifies
`tokn version` before creating a work directory, then repeats
the commands, checks the invalid input's exit code, compares both exports
byte for byte across runs and checks the saved RDF count. Use
`--tokn PATH` to select a binary. It removes only its own run directory.

## What changes on the round trip?

Keep the original file. **Build** makes table metadata, not a copy of the
semantic layer. Check the build report and the **emit** receipt's `warnings`:

- A three-part `catalog.schema.table` loses the catalog. A query or other
  opaque source uses the dataset name as a logical table, not a verified
  physical table. Nothing runs the query. Pinned output flattens identifiers
  into strings (`PINNED_SOURCE_FLATTENED`).
- Direct column aliases and computed fields keep the logical field name,
  not the original SQL. A simple `cust_id` or `"cust_id"` referring to the
  same field is not a calculation. Check generated SQL before using it.
- Model and dataset metrics, `extended_metadata`, object-form
  `ai_context.instructions`, and vendor extensions such as `PaperKite` do
  not round-trip. New TOKN annotations describe the inferred elements.
  `DateTimeTz` loses timezone semantics and `is_time: false` is not retained.
- With no rows to check, this build has no inferred table key. It republishes
  neither primary nor unique keys; `INFORMATIONAL_KEYS_OMITTED` flags unique
  declarations that would otherwise survive alone. For tables with keys in
  the inferred model, export requires every key field. A warning of
  `INFORMATIONAL_KEYS_EMITTED` means a declaration or inference, **not** a
  guarantee. Do not rely on an object mapping for every dataset.
- A many-to-many join becomes a bridge and two many-to-one relationships
  (`M2M_DECOMPOSED`). A `Time` field uses `String` in the ontology
  (`TIME_MAPPED_TO_STRING`); unsupported types become `Opaque` fields
  (`OPAQUE_TYPE_EMITTED`). Missing identifiers or rejected fields can omit
  keys and mappings. Verify the emitted files, not just the success status.

## Problem-only — add a pickup location

Make a copy of the input under `work/`. Introduce a fourth dataset for pickup
locations and connect orders to it. Stop when the graph has three joins,
the path from customer to location passes through orders, and both new
bundles validate. Explain which facts require actual row data to verify.

**Cleanup:** keep outputs under `work/`. Choose fresh bundle directories on
each run; existing nonempty directories are refused. Use `--replace` only
if you intend to replace the named RDF dataset. Remove your `work/` folder
when you no longer need its contents.

**Next:** the [Alder Valley power-grid tutorial](../ossie-powergrid-domain-tutorial/README.md)
repeats these commands on a four-dataset grid model, adds a guided edit and ends
with a problem-only battery-passport model.
