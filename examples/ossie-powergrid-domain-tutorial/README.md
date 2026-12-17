# Alder Valley grid model: Apache Ossie to a checked ontology

Alder Valley Transmission Co. is preparing its regional substation and
transmission-line model for an N-1 contingency review. Three groups need the same
definitions: BI analysts in dbt and Power BI, and planning engineers who want OWL
and SHACL checks plus SPARQL over an RDF graph. In this walkthrough you validate
an Apache Ossie 0.3.0.dev0 semantic model, prove its joins, and send one
consistent definition to each consumer.

Every name and number is synthetic. Everything runs offline, with no API key.

- **Needs:** TOKN **v0.3.164+** (Community tier). Python 3.9+ only for `verify.py`.
- **Time:** about 45 minutes.
- **Decision support only.** The power-grid preview illustrates one check. It is
  not engineering, regulatory or compliance advice.

## How this walkthrough fades

| Stage | What you do | Where |
|---|---|---|
| 1. Worked example | Run each command and compare with the expected output | [Steps 1–7](#stage-1--worked-example) |
| 2. Guided practice | Edit a copy: add a `generators` dataset and join it to `buses` | [Stage 2](#stage-2--guided-practice-add-generators) |
| 3. Problem only | Model a new domain (EU Battery Passport) from a brief | [Stage 3](#stage-3--problem-only-challenge-eu-battery-passport) |

```mermaid
flowchart LR
  M[alder_grid.ossie.yaml<br/>Apache Ossie 0.3.0.dev0] --> V{validate}
  V -- exit 3 --> F[fix the diagnostics]
  V -- exit 0 --> B[build<br/>OWL 2 · R2RML · SHACL · TMDL]
  B --> J[join-path and graph]
  B --> E[emit main and pinned bundles]
  E --> R[load-rdf<br/>local RDF dataset]
  E --> C[converter catalog]
  J --> P[chain plan and FlightDeck]
```

## Before you start

| Requirement | Why | Check |
|---|---|---|
| TOKN v0.3.164+ on your `PATH` | Provides `tokn ontology ossie`, the power-grid preview and `chain plan` | `tokn version` |
| A terminal opened in this folder | Every path below is relative | `pwd` or `Get-Location` |
| Python 3.9+ (optional) | Runs `verify.py` | `python --version` |

Get TOKN from the [latest release](https://github.com/bhakthan/tokn-dist/releases/latest)
and follow the [install guide](../../README.md). Nothing here needs a licence
or trial, a model, a converter or a network connection.

Set the variables that keep startup offline. PowerShell:

```powershell
$env:TOKN_NO_REGISTER = '1'
$env:TOKN_NO_UPDATE_CHECK = '1'
```

bash or zsh:

```sh
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
```

Neither setting changes any result below. [.env.example](.env.example) lists
everything this walkthrough needs. Shells do not load it automatically.

| File | What it is |
|---|---|
| [alder_grid.ossie.yaml](alder_grid.ossie.yaml) | The model: 4 datasets, 4 relationships, 4 metrics, AI context and one vendor extension |
| [invalid_grid.ossie.yaml](invalid_grid.ossie.yaml) | A deliberately broken copy for the fail-closed check |
| [verify.py](verify.py) | Runs the checks live against your `tokn` and removes its own scratch files |
| [.env.example](.env.example) | Placeholders for the variables above |
| [.gitignore](.gitignore) | Keeps `work/`, `.tokn/` and `.env` out of git |

TOKN writes a session log for each command under `.tokn/logs/`, in the folder
where you run it. That folder is git-ignored. Remove it with `work/` when you finish.

---

## Stage 1 — Worked example

Follow every step in order. Expected output is shown as TOKN prints it, with long
lines abridged where marked `…`. On a machine whose trial licence has expired, a
line beginning `tokn: your 14-day trial has ended` may appear on stderr. Every
command here still runs on the Community tier, so ignore that line.

### Step 1 — Confirm the build and the domain preview

```sh
tokn version
tokn community demo --domain powergrid
```

The first line reads `tokn 0.3.164` or newer. The preview then runs two fixed
synthetic cases. It reads no file you supply:

```text
TOKN community preview — powergrid
Transmission planning — post-contingency bus voltage limits
…
Synthetic case A — bus holds up after the outage
  BUS_230_ALDER:                               0.982 pu
  allowed band:                                0.90–1.10 pu (NERC_TPL_001_5, N-1)
  Verdict: ACCEPTED
  Findings: none
…
Synthetic case B — the same bus, 0.15 pu lower
  BUS_230_ALDER:                               0.831 pu
  Verdict: BLOCKED
  Findings:
    - [CRITICAL] UNDERVOLTAGE at BUS_230_ALDER: 0.8310 pu < 0.90 pu limit (N-1)
…
```

"Findings: none" on case A is a real result, not a missing answer. The licensed
power-grid domain adds an N-1 gate that stops a blocked study from being reported
as clean. This walkthrough does not run that voltage check. It checks the model's
structure, its joins and its interchange.

### Step 2 — Validate the model

```sh
tokn ontology ossie validate alder_grid.ossie.yaml --report
tokn ontology ossie inspect alder_grid.ossie.yaml
```

Both exit with `0`. Expect the same summary from each:

```text
Ossie semantic_model 0.3.0.dev0 (main): valid=true
Model: alder_grid
4 datasets, 20 fields, 4 metrics, 4 model relationships, 0 ontology relationships, 0 concepts, 0 concept mappings
Portability: 0.970 (mostly_portable); vendors: [ValleyBI]; dialects: []
OSSIE_PORT_EXTENSION /nonportable_extensions/0: carries non-portable extension for vendor "ValleyBI"
```

Read the summary as a checklist:

- **`valid=true`** means the document has no errors. Warnings and portability
  notes do not change the exit code. `--strict` makes warnings fail too.
- **4 metrics** are two dataset metrics (`lowest_voltage_pu`, `bus_count`) and two
  model metrics (`lowest_bus_voltage_pu`, `contingency_count`).
- **`vendors: [ValleyBI]`** is the one vendor-only block. Other tools cannot read it.

Open [alder_grid.ossie.yaml](alder_grid.ossie.yaml) and find each feature:

| Feature | Where | What it does for a consumer |
|---|---|---|
| Structured source | `source: {kind: table, identifier: [grid, planning, buses]}` | Names the physical table, not just a label |
| Keys | `primary_key`, `unique_keys` | Declares identity. Declaration alone does not prove uniqueness |
| Temporal role | `recorded_at` with `dimension: {is_time: true}` | Tells a BI tool which field is the time axis |
| AI context | `ai_context` with `instructions` and `synonyms` | Gives agents and analysts the vocabulary of the grid |
| Vendor extension | `nonportable_extensions` with `ValleyBI` | Keeps vendor-only data out of the portable core |

### Step 3 — Fail closed on a broken model

```sh
tokn ontology ossie validate invalid_grid.ossie.yaml
```

Check the exit code: `$LASTEXITCODE` in PowerShell, `echo $?` in bash. It is `3`.

```text
Ossie semantic_model 0.3.0.dev0 (main): valid=false
Error: Ossie validation failed; see diagnostics
Model: invalid_grid
2 datasets, 3 fields, 0 metrics, 1 model relationships, 0 ontology relationships, 0 concepts, 0 concept mappings
error OSSIE_SM_PRIMARY_KEY_UNKNOWN_FIELD /datasets/1/primary_key/0: key references undeclared field "missing_bus_id" on dataset "buses"
error OSSIE_SM_REL_COLUMN_ARITY_MISMATCH /relationships/0: from_columns (2) and to_columns (1) must have the same length
```

Each error gives a **JSON Pointer** to the exact place. `/datasets/1/primary_key/0`
means: the second dataset (counting from zero), its first primary-key entry. Scripts
and CI should use `--json`:

```sh
tokn ontology ossie validate invalid_grid.ossie.yaml --json
```

```json
{"kind":"semantic_model","model_name":"invalid_grid","valid":false, …,
 "diagnostics":[
   {"severity":"error","code":"OSSIE_SM_PRIMARY_KEY_UNKNOWN_FIELD","pointer":"/datasets/1/primary_key/0", …},
   {"severity":"error","code":"OSSIE_SM_REL_COLUMN_ARITY_MISMATCH","pointer":"/relationships/0", …}]}
```

Exit code `3` means the document is invalid. Exit code `4` means a converter
prerequisite is missing. You will meet `4` in Step 6.

### Step 4 — Build the ontology and trace the grid

```sh
tokn ontology build --source ossie:alder_grid.ossie.yaml --out work/grid-ontology
tokn ontology join-path Bus Substation --out work/grid-ontology
tokn ontology graph --out work/grid-ontology --json
tokn ontology review --out work/grid-ontology
```

The build writes OWL 2 Turtle, R2RML, SHACL shapes, JSON-LD, a Mermaid ER diagram,
a TMDL model and a report into `work/grid-ontology/`. Its summary is:

```text
ontology written to …/work/grid-ontology
  classes 4, data properties 16, object properties 4, enumerations 0; 4 proposed for review
  warning: entity class … (table buses) has no key; it stays proposed and its rows map to blank-node subjects with no stable identity
  warning: table buses has no primary key (declared or inferred)
  …
  next: tokn ontology review
```

The build prints 16 warnings. Four of them say "no primary key", although the
model declares one for every table. This build does not promote a declared key
to an accepted key without rows to check it against, so each class stays
**proposed**. Read these warnings as the limit of what the file can prove, not as
errors in your model. The same behaviour appears in the
[shop walkthrough](../ossie-semantic-interchange/README.md).

`join-path` finds the shortest path between two classes and prints its SQL:

```text
1. buses(substation_id) -> substations(substation_id)  [op_…]

FROM "planning"."buses"
JOIN "planning"."substations" ON "planning"."buses"."substation_id" = "planning"."substations"."substation_id"
```

The SQL is a preview. Nothing ran against a database. It keeps `planning` and
drops the `grid` catalog. Check that before you publish (see
[What survives the round trip](#what-survives-the-round-trip)).

`graph --json` shows which tables connect and how:

```json
{
  "nodes": [
    {"table": "buses", "role": "intermediate", "component": 0, "in_degree": 2, "out_degree": 1, "betweenness": 0.6667},
    {"table": "substations", "role": "dimension", "component": 0, "in_degree": 1, "out_degree": 0, "betweenness": 0},
    …
  ],
  "edges": [
    {"from": "buses", "from_columns": ["substation_id"], "to": "substations", "to_columns": ["substation_id"], "status": "accepted", "declared": true},
    {"from": "transmission_lines", "from_columns": ["from_bus_id"], "to": "buses", "to_columns": ["bus_id"], "status": "accepted", "declared": true},
    …
  ],
  "components": [["buses", "contingencies", "substations", "transmission_lines"]]
}
```

Four accepted edges connect four tables in one component. Two edges run from
`transmission_lines` to `buses`, one for the from-bus and one for the to-bus. That
is correct: a line has two ends. `betweenness` shows that `buses` and
`transmission_lines` carry most of the connections.

`review` lists the proposed classes:

```text
0.60  class  class_…  Bus  [buses]
0.60  class  class_…  Substation  [substations]
…
4 proposed. Decide with: tokn ontology certify --accept <id> --reject <id>
```

This walkthrough does not certify anything. Certification is a human decision,
recorded by ID.

### Step 5 — Emit both Apache Ossie shapes and validate them

```sh
tokn ontology ossie emit --out work/grid-ontology --dir work/ossie-main --compat main --encoding json
tokn ontology ossie emit --out work/grid-ontology --dir work/ossie-pinned --compat pinned --encoding json
tokn ontology ossie validate work/ossie-main --compat main --report
tokn ontology ossie validate work/ossie-pinned --compat pinned --report
```

Each emit writes three files (`alder_grid.semantic_model.json`,
`alder_grid.ontology.json`, `alder_grid.mapping.json`) and then lists warnings.
Both validations exit with `0`:

```text
Ossie bundle 0.3.0.dev0 (main): valid=true
Model: alder_grid
4 datasets, 20 fields, 0 metrics, 4 model relationships, 20 ontology relationships, 20 concepts, 0 concept mappings
warning OSSIE_MAP_CONCEPT_MAPPINGS_EMPTY /mapping/concept_mappings: mapping declares zero concept_mappings
Portability: 0.850 (mostly_portable); vendors: [TOKN]; dialects: []
…

Ossie bundle 0.3.0.dev0 (pinned-…): valid=true
```

The `pinned-…` suffix names the upstream Apache Ossie revision that the pinned
shape follows. Each bundle now lists `TOKN` as its vendor, because TOKN adds its
own annotations to every exported element.

| | `main` | `pinned` |
|---|---|---|
| Source of `buses` | `{"kind": "table", "identifier": ["planning", "buses"]}` | `"planning.buses"` (a string) |
| Ontology list | `concepts[]`, item key `name` | `ontology[]`, item key `concept` |
| Source warning | none | `PINNED_SOURCE_FLATTENED` for each table |
| Use it when | the converter targets Apache Ossie main | the converter targets the pinned revision (see Step 6) |

Both shapes carry the same tables, fields and relationships. Both omit the keys,
the metrics and the object mappings. Check the bundle for those gaps before you
publish it.

Emitting twice gives byte-identical output. `verify.py` checks this. Run the emit
again with a new `--dir` and compare the files if you want to see it yourself.

### Step 6 — Load RDF and browse the converter catalog

```sh
tokn ontology ossie load-rdf work/ossie-main --dataset alder_grid --base-dir work/rdf
tokn ontology ossie converters
tokn ontology ossie converters microsoft
tokn ontology ossie converters dbt --check
```

```text
Loaded 583 triples into alder_grid
```

The triple count is the number of metadata triples for this model. The load stores
semantic-model and ontology metadata, not your data rows.

`converters` lists 35 external converters, one per row, with their runtime, their
directions and their native format. A few rows:

```text
ataccama               python             import               ataccama-one-rest
dbt                    python             import, export       dbt-msi
microsoft              python             import, export       powerbi-bim-tmdl
owl                    python             import, export       owl-rdf
…
```

The detail page for one converter explains when to use the pinned shape and gives
a native alternative. For `microsoft`, that alternative is
`tokn ontology build --source tmdl:<folder>`, which this walkthrough already covers
through the TMDL files from Step 4.

`--check` probes a converter's local prerequisites without downloading or
installing anything. It exits `4` and prints install hints when a prerequisite is
missing, which is common on a machine without Python 3.11. You do not need any
converter for this walkthrough. Use the check to decide whether to install one later.

### Step 7 — Plan a governed follow-up (nothing runs)

Your next question crosses domains. Ask TOKN to plan it before anything runs:

```sh
tokn chain plan "git status; then /powergrid check N-1 bus voltages; then /geospatial validate substation CRS" --json
tokn flightdeck status --json
```

`chain plan` is a dry run. It parses the request into steps, routes each step and
shows the handoffs between them. Expect an excerpt like this:

```json
{
  "step_count": 3,
  "steps": [
    {"index": 0, "intent": "git status", "routing": "instant", "instant_rule_id": "git_status", "gate_verdict": "would_allow"},
    {"index": 1, "intent": "check N-1 bus voltages", "domain": "grideng", "command": "/powergrid", "routing": "explicit_domain", "isolated_sub_runner": true, "fenced_handoff_in": true},
    {"index": 2, "intent": "validate substation CRS", "domain": "geospatial", "command": "/geospatial", "routing": "explicit_domain", "isolated_sub_runner": true, "fenced_handoff_in": true}
  ],
  "transitions": [
    {"from_step": 0, "to_step": 1, "to_domain": "grideng", "handoff_kind": "fenced_untrusted_data", "enforced_in_agent_chain": false},
    {"from_step": 1, "to_step": 2, "from_domain": "grideng", "to_domain": "geospatial", "handoff_kind": "fenced_untrusted_data", "enforced_in_agent_chain": false}
  ],
  …
}
```

Two points to notice:

- `/powergrid` maps to the `grideng` domain, and `/geospatial` to `geospatial`.
  The plan marks each domain step as an isolated sub-runner.
- Each handoff is marked `fenced_untrusted_data`. The dry run reports
  `enforced_in_agent_chain: false`. Read that as "the plan describes the control;
  this command did not exercise it."

`flightdeck status` shows TOKN's posture in one view: the safety gate, the
acting lock, browser-perception tools and six telemetry clocks.

```json
{
  "brand": "TOKN FlightDeck",
  "contract_version": "flightdeck/v1",
  "safety_gate": {"layers": ["hard_deny", "always_confirm", "fast_path|decider|offline_fallback"], "dry_run_capable": true, "monotonic_floor": true},
  "six_clocks": ["observe", "transport", "inference", "dispatch", "execute", "feedback"],
  …
}
```

The egress and acting-lock sections describe the configuration on your machine,
including your model route and lock path. Do not paste that output into a public
issue. Stop here. Nothing in this step runs a domain step.

**Checkpoint.** Run the worked checks in one command:

```sh
python verify.py
```

```text
PASS: 4 datasets, 4 relationships, both shapes reproduced, 583 RDF triples, 35 converters, chain and FlightDeck checked.
```

On macOS or Linux, use `python3 verify.py`. Use `--tokn PATH` (or `TOKN_BIN`) to
test a specific binary.

---

## Stage 2 — Guided practice: add generators

Alder Valley is adding generating units. Each unit sits at one bus, and the
planning team wants them in the graph. Work on a copy so the Worked example
still matches its expected output.

### Your task

1. Copy the model into a work folder. PowerShell:

   ```powershell
   New-Item -ItemType Directory -Force work\guided | Out-Null
   Copy-Item alder_grid.ossie.yaml work\guided\
   ```

   bash or zsh:

   ```sh
   mkdir -p work/guided && cp alder_grid.ossie.yaml work/guided/
   ```

2. Open `work/guided/alder_grid.ossie.yaml`. Paste the dataset below under
   `datasets:`, after the `contingencies` entry. Paste the relationship under
   `relationships:`, after `contingency_line`.

   ```yaml
   # Dataset: paste under datasets:
     - name: generators
       source: {kind: table, identifier: [grid, planning, generators]}
       description: Generating units, each connected at one bus.
       primary_key: [generator_id]
       fields:
         - {name: generator_id, expression: {sql: generator_id}, datatype: Integer}
         - {name: generator_code, expression: {sql: generator_code}, datatype: String}
         - {name: bus_id, expression: {sql: bus_id}, datatype: Integer}
         - {name: capacity_mw, expression: {sql: capacity_mw}, datatype: TODO}

   # Relationship: paste under relationships:
     - name: generator_at_bus
       from: generators
       from_columns: [bus_id]
       to: buses
       to_columns: [bus_id]
       cardinality: ManyToOne
   ```

3. Replace `TODO` with a portable datatype for `capacity_mw`. Choose one from
   Apache Ossie's ten (for example `Decimal`, `Float` or `Integer`).

4. Validate. Before your fix, the file fails with exit code `3`:

   ```sh
   tokn ontology ossie validate work/guided/alder_grid.ossie.yaml
   ```

   ```text
   error OSSIE_SM_DATATYPE_INVALID /datasets/4/fields/3/datatype: invalid datatype "TODO"
   ```

   The validator will not accept a placeholder. After your fix it exits `0`.

5. Build and look at the graph:

   ```sh
   tokn ontology build --source ossie:work/guided/alder_grid.ossie.yaml --out work/guided-ontology
   tokn ontology graph --out work/guided-ontology
   ```

   ```text
   5 tables, 5 accepted edges, 1 components, 0 proposed bridges (advisory)
     buses                            intermediate component 0  in 3 out 1  betweenness 0.8333
     contingencies                    intermediate component 0  in 0 out 1  betweenness 0.0000
     generators                       intermediate component 0  in 0 out 1  betweenness 0.0000
     substations                      dimension    component 0  in 1 out 0  betweenness 0.0000
     transmission_lines               intermediate component 0  in 1 out 2  betweenness 0.5000
   ```

   `generators` is now part of the single component, with one edge to `buses`.
   `join-path Generator Bus --out work/guided-ontology` should print
   `generators(bus_id) -> buses(bus_id)`.

6. Try the fail-closed path once. Change the relationship's `from_columns` to
   `[bus_id, generator_id]`, then validate. Expect exit `3` with
   `OSSIE_SM_REL_COLUMN_ARITY_MISMATCH`. Restore the single column.

7. Check your work:

   ```sh
   python verify.py --guided work/guided/alder_grid.ossie.yaml
   ```

   ```text
   PASS: generators joins buses, the graph has five tables, and both shapes validate.
   ```

**Stop condition:** the verifier prints `PASS`. It checks that the model validates,
has five datasets and five relationships, builds a graph in which `generators`
joins `buses` in one component, and emits both shapes that validate.

---

## Stage 3 — Problem-only challenge: EU Battery Passport

No example answer is given for this stage. Use the Worked stage as your guide.

### The brief

A battery passport must let a reviewer trace three facts from one document: the
declared chemistry of a battery, the cathode batch it was built from, and the
carbon declaration filed for it. Model those three tables as an Apache Ossie
0.3.0.dev0 semantic model.

Requirements, not a solution:

- Three datasets named exactly `batteries`, `cathode_batches` and `carbon_declarations`.
- Structured table sources (`kind: table`) with identifiers you choose.
- A primary key on each dataset, and every field typed with one of Apache Ossie's ten datatypes.
- Relationships that let a reviewer walk from a battery to its batch and to its declaration.

Save your model as `work/challenge/battery_passport.ossie.yaml`.

Before you model, read what the licensed domain checks. The preview compares
two sections of one passport and blocks a mismatch:

```sh
tokn community demo --domain batterypass
```

```text
Synthetic case B — passport says NMC811, cathode still says LiFePO4
  Verdict: BLOCKED
  Findings:
    - chemistry element mismatch: declared="NMC811" cathode="LiFePO4" missing=Ni,Mn,Co forbidden=Fe,P
```

### Acceptance

Stop when all five hold for your file:

1. `tokn ontology ossie validate` exits `0`. Warnings are allowed; errors are not.
2. `tokn ontology graph` reports one component containing all three datasets.
3. `tokn ontology build` writes `ontology.ttl`, `shapes.ttl` and `tmdl/model.tmdl`.
4. `tokn ontology ossie emit --compat pinned` writes a bundle that validates as pinned.
5. `tokn ontology ossie load-rdf` on that bundle loads more than zero triples.

Check with:

```sh
python verify.py --challenge work/challenge/battery_passport.ossie.yaml
```

```text
PASS: zero validation errors, one connected graph, OWL/SHACL/TMDL built, pinned bundle emitted, <N> RDF triples loaded.
```

### Explain

Write three short answers in your notes:

1. The preview checks chemistry values. Your model has no cell values. Which part
   of that check can the model verify, and which part needs rows?
2. You declared primary keys, and the build still reports none. What would you
   need to see before you accept a key?
3. For each relationship, what does `ManyToOne` claim about how many batteries can
   share a cathode batch? Is that true for your domain?

---

## What survives the round trip

Build and emit keep the structure of a model. They do not copy everything. Check
this table before you publish a bundle. It reflects this build, observed on
`alder_grid`; the same limits apply to the [shop walkthrough](../ossie-semantic-interchange/README.md).

| Element | `main` bundle | `pinned` bundle | What to do |
|---|---|---|---|
| SQL expressions | Kept (20 of 20 portable) | Kept | Nothing |
| Table identifier | `grid` catalog dropped | Flattened to a string (`PINNED_SOURCE_FLATTENED`) | Confirm the target catalog before you publish |
| Primary and unique keys | Not republished (`INFORMATIONAL_KEYS_OMITTED`) | Not republished | Keep keys in the source; verify them against rows |
| Dataset and model metrics (4) | Dropped (`0 metrics`) | Dropped | Recreate metrics in the consumer |
| `ai_context` synonyms and examples | Dropped | Dropped | Keep vocabulary in the source |
| `ai_context` instructions | Replaced by the field's description | Same | Keep instructions in the source |
| `extended_metadata` (aggregation, granularity) | Dropped | Dropped | Recreate in the consumer |
| `display_name` | Replaced by a label generated from the field name | Same | Nothing |
| Dataset descriptions | Kept | Kept | Nothing |
| `ValleyBI` vendor extension | Not carried; bundle lists `TOKN` instead | Same | Keep vendor data in the source file |
| Relationships (4) | Kept; the build turns them into 4 object properties | Kept | Check cardinality for each one |
| Object mappings | None (`NO_IDENTIFIER`, `UNMAPPED_LINK`) | None | Add verified identifiers before you map rows |

The bundle is an export, not a backup. Keep the original file.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `TOKN was not found` from `verify.py` | `tokn` is not on `PATH` | Add the folder that holds `tokn`, or run `python verify.py --tokn PATH` |
| `TOKN v… predates the Ossie commands` | Older release | Install the latest release from the releases page |
| Exit `3` on a model you did not change | Validation failed | Read each `error` line and follow its JSON Pointer |
| Exit `4` from `converters NAME --check` | A converter prerequisite is missing | Expected on many machines. This walkthrough needs no converter |
| `TODO` error in Stage 2 | Placeholder left in the file | Replace it with a portable datatype |
| `PINNED_SOURCE_FLATTENED` warning | Normal for `--compat pinned` | Not an error. Read the table above |
| Emit refuses the `--dir` (exit `1`: `is not empty; choose a new directory`) | The folder already has files | Choose a new `--dir`, or delete the old folder |
| Line starting `tokn: your 14-day trial has ended` | Expired trial licence on this machine | Ignore it. Every command runs on Community |
| `verify.py` fails after your edit | The check reports the first assertion that failed | Read the message, fix that one thing, and run again |

## Clean up

Remove generated output. Your model files are untouched.

PowerShell:

```powershell
Remove-Item -Recurse -Force work, .tokn -ErrorAction SilentlyContinue
```

bash or zsh:

```sh
rm -rf work .tokn
```

## Files in this folder

| File | Purpose |
|---|---|
| `README.md` | This walkthrough |
| `alder_grid.ossie.yaml` | The grid model for Stages 1 and 2 |
| `invalid_grid.ossie.yaml` | The broken model for the fail-closed check |
| `verify.py` | Live checks for Stage 1, plus `--guided` and `--challenge` modes |
| `.env.example`, `.gitignore` | Offline settings and git exclusions |
