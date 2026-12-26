# Enterprise Data Analytics: Northstar Cloud Ops CSV Walkthrough

Investigate a synthetic March 10 GAAP revenue spike across three local CSV tables
using TOKN's **Enterprise Data Analytics** runtime (`tokn data-analytics` /
`--mode dataanalytics`) — completely offline, with real SQL execution over CSVs,
SHA-256 artifact lineage, an Apache Ossie four-graph DataBridge, L0–L3
hierarchical skills, an independent read-only Self-Judge, and governed Domain
RSI.

This Community walkthrough requires **TOKN v0.3.173+**. Steps 1–8 run 100%
offline with no API key, no database server, and no model calls. Python 3.9+ is
only needed for the optional automated checker (`verify.py`).

## What's in this folder

```text
enterprise-data-analytics/
├── data/
│   ├── accounts.csv                  # 10 synthetic B2B accounts (7 qualifying: fy_gaap_spend >= 10000)
│   ├── orders.csv                    # 17 daily orders (Mar 8–11); sharp Mar 10 spike in North & Enterprise
│   └── renewal_events.csv            # Mar 7 renewal batch event (intentionally no order_id foreign key)
├── semantic/
│   ├── northstar.semantic_model.yaml # Apache Ossie logical/physical semantic model (gaap_revenue metric)
│   └── northstar.ontology.yaml       # Apache Ossie business ontology (4 concepts)
├── queries/
│   ├── 01_cohort.sql                 # Materializes 7 qualifying accounts (rule:valid_account)
│   ├── 02_daily_region_revenue.sql   # Daily qualifying GAAP revenue series (Mar 10 = 96,000)
│   ├── 03_march10_slices.sql         # Non-overlapping region x segment cells on Mar 10
│   └── 04_blocked_mutation.sql       # DELETE query (demonstrates fail-closed SQL read-only guard)
├── audits/
│   ├── audit_fail.json               # Overlapping-slice additive fallacy + timing-only causal leap + fake figure
│   └── audit_pass.json               # Exact CSV-traced figures + bounded non-causal attribution
├── prompts/
│   └── live_lineage_prompt.md        # Copy-pasteable --mode dataanalytics prompt wiring rule_keys + parent_ids
├── skills/
│   ├── cohort-check.md               # Clean procedural workflow skill (no SQL/table leakage)
│   └── leaky-skill.md                # Hardcoded SQL & physical table prefix (rejected by boundary lint)
├── verify.py                         # Standard-library end-to-end verifier for Steps 1–8
├── .env.example                      # Offline flags + optional provider placeholders for Step 9
└── .gitignore                        # Keeps .nospace/, .tokn/, and work/ out of git
```

Run these commands from this directory after [installing TOKN](../../README.md).
For offline use, disable startup registration and update checks:

```sh
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
```

PowerShell: `$env:TOKN_NO_REGISTER = '1'; $env:TOKN_NO_UPDATE_CHECK = '1'`.

---

## Step 1 — Stage & publish the Apache Ossie four-graph DataBridge

All edits stage first (invisible to runtime readers) and publish atomically into
TOKN's embedded four-graph RDF store:

```sh
tokn data-analytics bridge load-ossie semantic --domain finrisk --state work/state.json
tokn data-analytics status --state work/state.json
```

Notice `published_revision=0` and `staged_dirty=true` — readers cannot see
half-applied edits. Now publish atomically (Phase 2):

```sh
tokn data-analytics bridge publish --by analyst --summary "Northstar v1" --state work/state.json
```

Expect `published_revision=1`, `concepts=4`, `datasets=2`, `metrics=1`,
`tables=2`, `joins=1`, and materialized RDF quads.

## Step 2 — Query the Logical Meta-Graph via local-only SPARQL

```sh
tokn data-analytics bridge query 'SELECT ?label WHERE { GRAPH <urn:tokn:databridge:logical> { ?s <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <urn:tokn:databridge:LogicalMetric> . ?s <http://www.w3.org/2000/01/rdf-schema#label> ?label } }' --state work/state.json
```

Expect `label="gaap_revenue"`. Federated `SERVICE <url>` queries are rejected
fail-closed to preserve airgap isolation and block SSRF:

```sh
tokn data-analytics bridge query 'SELECT * WHERE { SERVICE <http://127.0.0.1:9/sparql> { ?s ?p ?o } }' --state work/state.json
```

## Step 3 — Resolve intent & inspect L0–L3 hierarchical skills

```sh
tokn data-analytics resolve "Compare GAAP Revenue by region" --domain finrisk --state work/state.json
tokn data-analytics skills "Diagnose GAAP revenue anomaly by region" --domain finrisk --lint
```

`resolve` binds `gaap_revenue` (`enterprise`) and applies deterministic BI grain
defaults (`sum_over_window`) while separating Current Task > User Graph >
Enterprise precedence. `skills --lint` resolves `L0 Routing` (`data-intent-router`)
→ `L1 Planning` (`analysis-plan-builder`) → `L2 Workflow` (`anomaly-diagnosis`,
`bi-metric-analysis`) → `L3 Atomic` (`attribution-guard`, `cohort-verification`,
`grain-normalization`) → `Runtime` (`analytics-runtime-guide`) and confirms
`Procedural boundary lint: clean`.

## Step 4 — Execute real read-only SQL against the CSV tables

Run each analytical stage directly against `csv:data`, materializing atomic
UTF-8 CSV outputs and SHA-256 JSON sidecars under `work/artifacts/`:

```sh
# 4a. Materialize the 7 qualifying accounts (linked to rule:valid_account)
tokn data-analytics exec --source csv:data --sql-file queries/01_cohort.sql --artifacts work/artifacts --label cohort_valid_accounts --rule-keys rule:valid_account --dataset-keys accounts --state work/state.json

# 4b. Compute daily qualifying GAAP revenue (replace <COHORT_ID> with the Artifact ID printed above)
tokn data-analytics exec --source csv:data --sql-file queries/02_daily_region_revenue.sql --artifacts work/artifacts --label daily_gaap_revenue --parent-ids <COHORT_ID> --dataset-keys orders,accounts --state work/state.json

# 4c. Isolate mutually exclusive March 10 region x segment slices (replace <DAILY_ID> with step 4b's ID)
tokn data-analytics exec --source csv:data --sql-file queries/03_march10_slices.sql --artifacts work/artifacts --label march10_slices --parent-ids <DAILY_ID> --dataset-keys orders,accounts --state work/state.json

# 4d. Materialize the renewal events reference table (no dependency on rule:valid_account)
tokn data-analytics exec --source csv:data --sql "SELECT event_id, event_name, event_date FROM renewal_events ORDER BY event_date" --artifacts work/artifacts --label renewal_events_ref --dataset-keys renewal_events --state work/state.json
```

Expected key numbers from the materialized CSVs:
- `01_cohort.sql`: **7** qualifying active accounts (`A01, A02, A03, A04, A05, A07, A08`).
- `02_daily_region_revenue.sql`: `2026-03-08` = **27,000**, `2026-03-09` = **25,000**, `2026-03-10` = **96,000** (5 qualifying orders), `2026-03-11` = **19,000**.
- `03_march10_slices.sql`: `North / Enterprise` = **62,000**, `South / Enterprise` = **14,000**, `West / Enterprise` = **11,000**, `North / MidMarket` = **9,000** (mutually exclusive sum = **96,000**).

Now test the read-only SQL guard — a `DELETE` query fails closed immediately:

```sh
tokn data-analytics exec --source csv:data --sql-file queries/04_blocked_mutation.sql --artifacts work/artifacts
```

## Step 5 — Verify CSV SHA-256 integrity & compute lineage reassessment

```sh
tokn data-analytics lineage verify --artifacts work/artifacts
tokn data-analytics lineage reassess rule:valid_account --kind rule --artifacts work/artifacts --json
```

`lineage verify` recomputes SHA-256 across all 4 materialized CSVs.
`lineage reassess` walks the `LineageDAG` (`rule_keys` + `parent_ids`):

| Artifact label | `rule_keys` | `parent_ids` | Status when `rule:valid_account` changes |
|---|---|---|---|
| `cohort_valid_accounts` | `["rule:valid_account"]` | *(root)* | **Stale (1st to recompute)** |
| `daily_gaap_revenue` | *(inherited)* | `cohort_valid_accounts` | **Stale (2nd to recompute)** |
| `march10_slices` | *(inherited)* | `daily_gaap_revenue` | **Stale (3rd to recompute)** |
| `renewal_events_ref` | *(none)* | *(independent)* | **Valid (reused without recomputing)** |

Expected JSON shape from `lineage reassess`:

```json
{
  "trigger_id": "rule:valid_account",
  "trigger_kind": "rule",
  "stale_artifacts": ["<cohort_id>", "<daily_id>", "<march10_slices_id>"],
  "valid_artifacts": ["<renewal_events_ref_id>"],
  "recompute_order": ["<cohort_id>", "<daily_id>", "<march10_slices_id>"],
  "reason": "upstream dependency changed"
}
```

## Step 6 — Run the independent read-only Self-Judge (fail, pass, and tamper check)

Audit a flawed delivery (`audits/audit_fail.json`) that commits three real
analytical errors — adding overlapping `North` ($71k) + `Enterprise` ($87k)
slices to claim $158k, claiming the March 7 renewal batch caused the spike
without order-level links, and inventing an untraceable number (`999999`):

```sh
tokn data-analytics judge audits/audit_fail.json --artifacts work/artifacts --fail-on-reject
```

Expect a **non-zero exit** with `passed=false`, `P0` (`overlapping_slices`
additive fallacy) + `P1` (`untraceable figure` & `causal attribution without
record-level proof`).

Now audit the corrected, artifact-grounded delivery (`audits/audit_pass.json`):

```sh
tokn data-analytics judge audits/audit_pass.json --artifacts work/artifacts --fail-on-reject
```

Expect `passed=true score=1.000 confidence=high` with both `req-1` and `req-2`
marked `met` — every claimed number reconciled directly against the verified
CSV artifacts on disk.

**Guided tamper check:** append a single space to any CSV inside `work/artifacts/`
and re-run the `audit_pass.json` judge command. Self-Judge fails closed with a
`P0` SHA-256 integrity finding.

## Step 7 — Governed Domain RSI (Knowledge vs. Skill Separation)

Screen a semantic metric refinement (routes to staged DataBridge review,
returning `PENDING_REVIEW` in guarded domain `finrisk`):

```sh
tokn data-analytics rsi screen --type metric_caliber --subject gaap_revenue --fact "Exclude intercompany transfers" --evidence "turn:6" --domain finrisk --confidence 0.92 --state work/state.json
```

Reject a leaky procedural skill containing fenced SQL and a physical table name
(`skills/leaky-skill.md`), then record a clean procedural workflow skill
(`skills/cohort-check.md`) under `finrisk` guarded approval:

```sh
tokn data-analytics rsi propose --domain finrisk --skill leaky-skill --file skills/leaky-skill.md --approver risk-lead --judge-passed --verified --crsi-dir work/crsi
tokn data-analytics rsi propose --domain finrisk --skill cohort-check --file skills/cohort-check.md --hypothesis "Materialize cohort before regional slicing" --approver risk-lead --judge-passed --verified --crsi-dir work/crsi
```

## Step 8 — Automated one-command verification

Run all steps above (including SSRF block, SQL mutation block, lineage
reassessment, Self-Judge reject/pass/tamper check, and RSI boundary lint):

```sh
python verify.py
```

Pass `--tokn /path/to/tokn` to test a specific binary or `--keep-work` to
inspect the materialized CSV artifacts and sidecars afterward.

## Step 9 — Optional live agent session (`--mode dataanalytics`) with wired lineage

With any configured model provider (including airgapped Ollama/GGUF or hosted
open-weights models; see `.env.example`), run the exact prompt in
[prompts/live_lineage_prompt.md](prompts/live_lineage_prompt.md) through the 8
`databridge_*` tools and L0–L3 hierarchical skills:

```sh
tokn agent-run --mode dataanalytics --token-budget 1000000 --max-steps 16 "$(cat prompts/live_lineage_prompt.md)"
```

PowerShell:

```powershell
tokn agent-run --mode dataanalytics --token-budget 1000000 --max-steps 16 (Get-Content -Raw prompts/live_lineage_prompt.md)
```

Expected tool sequence and observed live receipt (verified against TOKN
`v0.3.173`, 7 steps, 8 tool calls, 0 errors):

1. `databridge_load_ossie` (`path: "semantic"`, `publish: true`) → `revision: 1`, 4 concepts, 1 metric (`gaap_revenue`), 119 RDF quads.
2. `databridge_resolve_intent` → `task_family: "anomaly_diagnosis"`, `metric_status: "hit"`, L0–L3 plan (`data-intent-router` → `analysis-plan-builder` → `anomaly-diagnosis`, `bi-metric-analysis` → `attribution-guard`, `cohort-verification`, `grain-normalization` → `analytics-runtime-guide`).
3. `databridge_execute_read` (×4) → materializes SHA-256 CSV artifacts wiring `rule_keys: ["rule:valid_account"]` on `cohort_valid_accounts` and chaining `parent_ids` (`cohort_valid_accounts` → `daily_gaap_revenue` → `march10_slices`), leaving `renewal_events_ref` independent.
4. `databridge_lineage_reassess` (`trigger_id: "rule:valid_account"`, `trigger_kind: "rule"`) → `recompute_order: [cohort_valid_accounts, daily_gaap_revenue, march10_slices]` and `valid_artifacts: [renewal_events_ref]`.
5. `databridge_self_judge` (`mode: "out_of_session"`) → verifies all 4 CSV SHA-256 hashes and 18 direct CSV `claimed_numbers`, returning `passed: true`, `score: 1`, `confidence_level: "high"`, `req-1: met`, `req-2: met`.

Clean up `work/` when finished; `.gitignore` already excludes `.nospace/`,
`.tokn/`, and `work/`.
