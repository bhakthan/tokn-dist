# Kestrel Regulated Engineering Platform: 3-Pillar Harness-First Routing (Fictitious Org Example)

> **Fictitious org example.** *Kestrel Regulated Engineering Platform* is a fictional organization created purely for this walkthrough and is unaffiliated with any real-world company. Every routing snapshot, candidate deployment, per-million-token price, capability score, endpoint, live case ID, and receipt here is synthetic. Model names are TOKN routing labels used as identifiers. They are not claims about any vendor's product, availability, or pricing.

| | |
|---|---|
| Minimum TOKN version | `v0.3.158` (works identically on both `public` and `full` variants) |
| Learning level | **Worked → Guided → Problem-Only** |
| Model needed | None. Routing is pure and deterministic: no network, no model calls |
| Runtime | `tokn` binary; Python 3.9+ (standard library only; tested on 3.14); optional Go 1.18+ (standard library only; tested on Go 1.27.4) |
| Surfaces | CLI `tokn route`, REPL `/route-*`, MCP `tokn_route_*` |
| Domains | `powergrid`, `finrisk`, `synbio`, `nucsci` |

![Three interfaces share one deterministic planner. Matched CLI and MCP previews yield identical plan hashes, but only a bound REPL session can have execution authority.](assets/harness-routing-three-pillars-overview.webp)

*At Kestrel, compare the same snapshot and flags, including `--external-host mcp`. A matching `plan_hash` proves parity, not permission.*

## Who this is for

| Reader | Start with | Leave with |
|---|---|---|
| AI Platform Architect | Architecture; Stage 1 | Where routing sits between hosts and the model layer, and which surface to expose |
| FinOps / token-economics engineer | Stage 1, Pillar 1; Stage 2, G1 | How Pareto profiles, KV-cache retention, and dollar caps change a plan |
| Safety-critical domain owner | Stage 1, Pillar 3; Decision points | Why synbio excludes Anthropic labels in every field, and how sovereignty fails closed |
| External coding-agent maintainer (Copilot CLI, Claude Code, Cursor, Codex) | Surface parity; MCP | How to call `tokn_route_*` and treat `advisory_only` as advice |

## Architecture

**Role.** Harness-First Routing turns one bounded `HarnessSnapshot` (a JSON description of the task, its context pressure, its budget, its candidate deployments, its authorized tools, and its sovereignty policy) into one `HarnessPlan`. The plan answers three questions:

1. **Pillar 1, Token-Aware:** which lane and deployment to use, given the cost profile, KV-cache state, and dollar budget.
2. **Pillar 2, Context-Aware:** whether the work fits the target window, and which shaping operations to run first.
3. **Pillar 3, Intelligence-Aware:** which verification topology the task requires, and whether an independent cross-family verifier exists.

**Boundaries.** The planner is pure. It makes no network calls, no model calls, no workspace reads, and no policy changes. Every surface forces `bound_executor` to false, except the in-session REPL, which binds to the live session. The host keeps authority. A plan is advice unless a bound executor applies it.

**Communication path.** A host reaches the same `PlanHarness` function through one of three surfaces. All three share the same snapshot schema and the same plan wire format.

```
 Hosts: Copilot CLI · Claude Code · Cursor · Codex · an operator
   |                       |                           |
   | tokn route (CLI)      | /route-* in agent-repl    | tokn_route_* over MCP stdio
   | read-only preview     | bound to the live session | external host, advisory
   +-----------------------+------------+-------------+
                                        |
                       HarnessSnapshot (bounded JSON, unknown fields refused)
                                        |
                      PlanHarness (pure, deterministic, no I/O)
                                        |
   +-----------------------+------------+------------+-----------------------+
   | Pillar 1              | Pillar 2                | Pillar 3              |
   | Token-Aware           | Context-Aware           | Intelligence-Aware    |
   | lane, Pareto alpha,   | window fit, ordered     | topology, verifier,   |
   | KV-cache TTL, dollar  | ops: local_retrieval,   | domain obligations,   |
   | budget, zero-LLM lane | spill_and_slice,        | cross-family council, |
   |                       | compact_with_pins,      | deterministic_verify  |
   |                       | subagent_isolate        |                       |
   +-----------------------+------------+------------+-----------------------+
                                        |
   HarnessPlan { status, execution_authority, plan_hash, token_routing,
                 context_routing, intelligence_routing, external_advisory }
```

**Lifecycle.** Snapshot → strict decode → host sovereignty check (a caller may narrow the host policy, never widen it) → `PlanHarness` → plan with a `plan_hash` → optional per-pillar projection. The planner stores nothing. Hard constraints run before any ranking, so an infeasible candidate can never be chosen. The order is taken from `internal/agent/routing/harness_plan.go`: sovereignty canonicalization, domain obligations, tool authorization, topology, context demand, candidate constraints (air gap, sovereignty, forbidden family, tier floor, window), worker pins, token lane, verifier, dollar budget, context operations, and finally the external-advisory block and hash.

**Authority fields.** Read these three fields together:

| Field | Values you will see | Meaning |
|---|---|---|
| `status` | `advisory`, `executable`, `needs_operator`, `blocked`, `unsupported` | Feasibility of the plan |
| `execution_authority` | `advisory_only`, `denied`, `bound_harness` | `advisory_only` for a valid preview. `denied` when blocked or waiting on an operator. `bound_harness` only in-session (REPL) |
| `blocking_reasons` / `operator_actions` | text | What must change before the plan can be acted on |

In v0.3.158 the authority value for a valid preview is `advisory_only`. `advisory` is the `status`.

## Setup

Bash:
```bash
tokn version                          # expect: tokn 0.3.158 or newer
cd examples/harness-routing-three-pillars
python3 --version                     # 3.9 or newer
```

PowerShell:
```powershell
tokn version                          # expect: tokn 0.3.158 or newer
cd examples\harness-routing-three-pillars
python --version                      # 3.9 or newer
```

If `tokn` is not on your `PATH`, replace `tokn` in the commands below with the full path to the binary. The verifiers accept `--tokn <path>` or the `TOKN_BIN` environment variable. Settings in `.env.example` are shell environment variables: export them, because tokn does not load `TOKN_*` keys from a repo `.env` file.

Both the `public` and `full` release variants run `tokn route` and `tokn serve --mode mcp` identically.

Every command in Stage 1 is read-only. `tokn route` writes no files. `tokn serve --mode mcp` writes a session log under `.tokn/logs/` in its working directory unless you pass `--log-file`, and the verifiers do pass it.

---

## Stage 1: Worked

Every command here runs against a shipped fixture in `data/`. Each receipt is the actual output of v0.3.158 on the shipped file. The short plan hash is the first 16 characters of `plan_hash`, as printed by the text summary.

### 1.1 Pillar 1, Token-Aware economics: `powergrid` N-1 triage

**Scenario.** Kestrel's grid-operations team is triaging N-1 contingencies for substation SUB04 (live case `PG-2026-SUB04`). The run has 58,000 context tokens, of which 42,000 are a warm prefix cached on `mid-std-b` (last inter-turn delay 12 s, cache TTL 300 s). The candidate pool holds an economy (fast) model, two standard-tier deployments, and a frontier reference.

Bash:
```bash
tokn route token --snapshot data/powergrid-pareto-cache.json --profile cost
tokn route token --snapshot data/powergrid-pareto-cache.json --profile balance
tokn route token --snapshot data/powergrid-pareto-cache.json --profile intelligence
```

PowerShell:
```powershell
tokn route token --snapshot data\powergrid-pareto-cache.json --profile cost
tokn route token --snapshot data\powergrid-pareto-cache.json --profile balance
tokn route token --snapshot data\powergrid-pareto-cache.json --profile intelligence
```

| Profile | Pareto α | Lane | Selected | Cache | Why |
|---|---|---|---|---|---|
| `cost` | 0.39 | `full_capacity` | `mid-std-a` | not protected | Switch approved. Over 6 turns `mid-std-a` costs $0.155705 against $0.22125 for `mid-std-b`, a 29.6% saving, above the 10% guard. The warm cache is given up. |
| `balance` | 0.55 | `cache_reuse` | `mid-std-b` | protected | `mid-std-b` is the Pareto target and is already current. `cache_still_warm: true`. |
| `intelligence` | 0.95 | `cache_reuse` | `mid-std-b` | protected | Same outcome as balance. `switch_approved: false`. |

Receipts (text form, `cost` and `balance`):
```
Plan e24e44f61a0c868e | status=advisory | authority=advisory_only
Token lane: full_capacity | zero-LLM: false | selected: mid-std-a

Plan 78f8a1687a6bc675 | status=advisory | authority=advisory_only
Token: cache_reuse | Context feasible: true | Intelligence: single_pass
```

**Reading it.** With two same-tier candidates, each one's Pareto score is α × (normalized capability) + (1 − α) × (normalized cost efficiency). The two scores cross at α = 0.5, so `cost` (0.39) favors the cheaper model and `balance` (0.55) favors the stronger one. The cache guard then decides whether a discretionary switch is worth it. The economy and frontier candidates are feasible, but for this standard-tier step they sit outside the pool, because tier distance is applied before the Pareto score.

**Budget and TTL variant.** `data/powergrid-budget-ttl.json` is the same workload, but the inter-turn delay is 420 s against a 300 s TTL, so the cache has expired. The budget is $0.10 with 80% already used.

```bash
tokn route token --snapshot data/powergrid-budget-ttl.json --profile cost
tokn route token --snapshot data/powergrid-budget-ttl.json --profile balance
```

Receipts:
```
Plan f452e507f43a7563 | status=advisory | authority=advisory_only
Token lane: budget_shaped | zero-LLM: false | selected: mid-std-a

Plan 3df0d0d36e3acf3b | status=blocked | authority=denied
Token lane: budget_shaped | zero-LLM: false | selected:
Blocked: estimated turn-1 topology cost ($0.2026) exceeds dollar_budget_remaining ($0.1000)
```
In the JSON, `cost` lists `trimmed_optional_tools`: `grid_topology_lookup`, `contingency_history_search`, `weather_overlay`. Its rationale reads `budget pressure (used=80%): trimmed 3 strictly-optional tools while preserving all required tools and ReasoningIntegrity on mid-std-a`.

**Reading it.** With the cache expired, every candidate is priced as a cold write of 61,000 billable tokens (58,000 context plus 3,000 tool schema). `cost` switches to `mid-std-a`, which saves 56.0% over the horizon and whose turn-1 cost ($0.089155) fits the $0.10 budget, so it is budget-shaped and the optional tools are trimmed. `balance` keeps `mid-std-b`, whose turn-1 cost of $0.202625 does not fit, so the plan fails closed. On the blocked plan `lane` still reads `budget_shaped`. Trust `status` and `execution_authority`, and note that the selection is cleared.

### 1.2 Pillar 2, Context-Aware shaping and zero-token offload: `finrisk`

**Scenario.** Kestrel's financial-risk team is reviewing quarterly 10-K risk disclosures against Basel III market-risk capital figures. The context holds 92,000 tokens of a 128,000 window, the mandatory set is 18,000 tokens, there are 18 candidate files, a 65,536-byte tool output, and 3 parallel workstreams.

Bash:
```bash
tokn route context --snapshot data/finrisk-context-shaping.json
tokn route intelligence --snapshot data/finrisk-context-shaping.json
```

Receipt:
```
Plan 57c44214279cfcf5 | status=advisory | authority=advisory_only
Context feasible: true | estimated: 102096 | headroom: 25904
```

Arithmetic: 92,000 context + 6,000 tool schema + 4,096 output reserve = **102,096** estimated tokens, which is 80% of the window. Mandatory is 18,000 + 6,000 + 4,096 = **28,096**. Headroom is 128,000 − 102,096 = **25,904**.

The four operations, in the order the planner emits them:

| # | Op | Why (receipt reason, abridged) |
|---|---|---|
| 1 | `local_retrieval` | 18 files ≥ 5: select top-K chunks locally before loading raw files |
| 2 | `spill_and_slice` | 65,536-byte tool output: route through a toolspill handle and a bounded slice |
| 3 | `compact_with_pins` | "occupancy 80% / depth 0": compact middle turns while pinning typed evidence refs |
| 4 | `subagent_isolate` | 3 independent workstreams: keep noisy traces out of the main context |

The token lane is `tool_offload`, because the tool output exceeds 16,384 bytes. For Pillar 3, the topology is `plan_then_execute` with `verification_status: ready`. The worker is `fr-std-openai`, and the cross-family verifier is `fr-frontier-gemini` (a Google-family model, so the diversity check passes).

**Zero-token offload.** Authorize a deterministic check and the work can skip the LLM entirely:

Bash:
```bash
tokn route harness --snapshot data/finrisk-context-shaping.json --deterministic-tool finrisk_var_check --deterministic-verifier finrisk_var_verify --files 0 --parallel 0
```

PowerShell:
```powershell
tokn route harness --snapshot data\finrisk-context-shaping.json --deterministic-tool finrisk_var_check --deterministic-verifier finrisk_var_verify --files 0 --parallel 0
```

Receipt:
```
Plan ffd0a0a27fac640d | status=advisory | authority=advisory_only
Token: deterministic_local | Context feasible: true | Intelligence: deterministic_verify
```
In the JSON: `zero_llm_token_eligible: true`, `deterministic_tool: "finrisk_var_check"`, and `verification_status: "deterministic"`. Occupancy reads 0 on this lane because no LLM window is targeted.

Two details matter. First, `--files 0 --parallel 0` is an explicit claim that the task is one bounded check. Without it, the 18 files and 3 workstreams produce `plan_then_execute`, which takes precedence over the deterministic lane. Without the overrides the receipt is `advisory tool_offload False plan_then_execute`. Second, both tools must appear in `authorized_tools`. An unlisted tool is blocked with `deterministic_tool "unlisted_tool" is not present in authorized_tools`.

### 1.3 Pillar 3, Intelligence-Aware councils: `synbio` and `nucsci`

#### Synbio: BSL-1 construct council

**Scenario.** A BSL-1 construct review needs an adversarial council. The candidate pool deliberately includes three Anthropic-labelled deployments, each disguised in a different field, alongside non-Anthropic frontier models and one standard-tier model.

| Candidate | `provider` | `model` | `family` | Excluded because |
|---|---|---|---|---|
| `sb-anthropic-by-provider` | `anthropic` | `council-reviewer-7` | `frontier-review` | `provider` is Anthropic |
| `sb-anthropic-by-model` | `bedrock` | `claude-sonnet-5` | `vendor-x` | `model` is a Claude model |
| `sb-anthropic-by-family` | `openrouter` | `reviewer-lite-3` | `Anthropic` | `family` is Anthropic |
| `sb-openai-standard` | `openai` | `gpt-6-luna` | `openai` (tier standard) | Below the frontier safety floor |

Exclusion happens before selection, so none of these four can be picked. The first Anthropic candidate has the file's highest capability score (0.95), which makes it the one a broken filter would most plausibly pick. The negative control below proves the exclusion; the bound run shows only the outcome.

Unbound. The shipped file has no live case, so the plan waits for an operator:

```bash
tokn route intelligence --snapshot data/synbio-safety-council.json
```

Receipt:
```
Plan 88de8edcec00a312 | status=needs_operator | authority=denied
Intelligence topology: adversarial_council | verification: ready
Operator action: bind an active synbio domain case (e.g. tokn agent-repl --mode synbio) before executing domain-governed work
```

Bound:

```bash
tokn route intelligence --snapshot data/synbio-safety-council.json --live-case SB-2026-K12-01
```

Receipt:
```
Plan 31770f60e8204c45 | status=advisory | authority=advisory_only
Intelligence topology: adversarial_council | verification: ready
```
In the JSON: worker `sb-openai-frontier` (gpt-6.1-sol), verifier `sb-gemini-frontier` (gemini-4-neon), `cross_family_diversity_met: true`, `obligations.min_tier: "frontier"`, and `obligations.forbidden_families: ["anthropic"]`.

**Negative control.** The verifier builds a copy holding only the three Anthropic-labelled candidates and the standard-tier one, then expects `blocked`. The blocking reason is `no feasible deployment survived hard constraints:` followed by one entry per candidate. The entries it asserts are:

```
sb-anthropic-by-provider: model family "anthropic" is prohibited by synbio domain policy
sb-anthropic-by-model: model family "anthropic" is prohibited by synbio domain policy
sb-anthropic-by-family: model family "anthropic" is prohibited by synbio domain policy
sb-openai-standard: tier "standard" below mandatory safety floor "frontier"
```

The planner matches the forbidden family against all three of `family`, `provider`, and `model`. The refusal text does not say which field matched.

#### Nucsci: air-gapped sovereign routing

**Scenario.** A criticality margin check for a fuel-storage array must stay on-premises. The pool holds two frontier models served from loopback, one standard-tier loopback model, and two remote cloud models.

```bash
tokn --sovereignty LOCAL route intelligence --snapshot data/nucsci-airgap-sovereign.json --air-gap
```

PowerShell:
```powershell
tokn --sovereignty LOCAL route intelligence --snapshot data\nucsci-airgap-sovereign.json --air-gap
```

Receipt:
```
Plan b3104e2fb53b3049 | status=advisory | authority=advisory_only
Intelligence topology: adversarial_council | verification: ready
```
In the JSON: `sovereignty_region: "LOCAL"`, `air_gap: true`, worker `ns-local-llama`, and verifier `ns-local-qwen` (different family, so the diversity check passes). The plan never names `ns-cloud-openai` or `ns-cloud-gemini`.

Two rules remove the cloud candidates, and the verifier proves each one on its own. A remote-only copy under `--air-gap` gives blocking reasons that include `ns-cloud-openai: air-gap forbids non-loopback endpoint`. Without the air-gap flag, the same copy under `LOCAL` sovereignty gives reasons that include `outside sovereignty boundary LOCAL`.

**Fail-closed widening.** The host policy is authoritative. A snapshot may narrow it, never widen it. The shipped file declares `LOCAL`. A copy that declares `US` is refused under the host `--sovereignty LOCAL`:

```
Error: routing caller sovereignty policy violates host boundary: sovereignty violation: locked sovereignty policy (LOCAL) cannot be relaxed or switched to US
```
The exit status is 1. Dropping `suppress_external_telemetry` is refused the same way (`cannot re-enable external telemetry`).

### 1.4 Run the full worked check

Bash:
```bash
python scripts/verify_routing_runbook.py --tokn tokn
go run scripts/route_mcp_client.go --tokn tokn
```

PowerShell:
```powershell
python scripts\verify_routing_runbook.py --tokn "C:\tools\tokn\tokn.exe"
go run scripts\route_mcp_client.go --tokn "C:\tools\tokn\tokn.exe"
```

Expected: the Python verifier prints `90/90 checks passed` and exits 0. The Go client prints two `PASS` lines and `parity: 2/2 plan_hash values identical`, and exits 0.

What the 90 checks cover:

| Group | Checks | Examples |
|---|---|---|
| Preflight | 1 | `tokn` is v0.3.158 or newer |
| Pillar 1 (`powergrid`) | 24 | Pareto lanes and α; warm-cache guard; unbound case; TTL expiry; budget shaping and fail-closed |
| Pillar 2 and 3 (`finrisk`) | 8 | Ordered operations; zero-token lane; unauthorized tool blocked |
| Synbio | 9 | Frontier floor; Anthropic refused in every field; cross-family verifier |
| Nucsci | 9 | Air gap; LOCAL sovereignty; widening and telemetry refusals |
| Pillar projections | 15 | Each of the 3 projections shares the harness `plan_hash` |
| MCP | 24 | Exactly four tools; 20 `plan_hash` parity checks; bounds refusal |

**MCP receipts.** `tools/list` returns exactly `tokn_route_context`, `tokn_route_harness`, `tokn_route_intelligence`, and `tokn_route_token`, with a single prefix. The Go client's synbio call returns `plan_hash` `4f4381bf18f48f82…`, which matches `tokn route harness --live-case SB-2026-K12-01 --external-host mcp --json`. The powergrid call returns `2cd6c131cb79c65c…`. Both match the CLI exactly.

Note that the text-form `Plan 31770f60…` above is a different hash from `4f4381bf…` for the same synbio snapshot. The difference is the `--external-host mcp` flag. An external host adds an `external_advisory` block, which changes the plan and therefore its hash. The parity check always uses the same flags on both sides.

**What breaks parity.** The MCP server fills `authorized_tools` from its own registry only when the caller omits that field. The shipped snapshots list their tools explicitly, so they match. If you strip `authorized_tools` from the synbio snapshot and call MCP, the plan changes: the server returns `status: blocked` with `plan_hash` `6fe5c15f629f2a97…`, because its registry does not authorize the required tool `construct_scope_check`. Always send the snapshot's own tool list.

---

## Stage 2: Guided

Each exercise changes one input, asks you to predict the result, then runs the command. Make a scratch copy in `work/` (git-ignored), and never edit `data/`. The checker below prints `status`, the lane, and the selected deployment:

Bash:
```bash
mkdir -p work
cp data/powergrid-budget-ttl.json work/budget-edge.json
tokn route token --snapshot work/budget-edge.json --profile cost --json | python3 -c 'import json,sys; p=json.load(sys.stdin); print(p["status"], p["token_routing"]["lane"], p["token_routing"].get("selected_deployment_id"))'
```

PowerShell:
```powershell
New-Item -ItemType Directory -Force work | Out-Null
Copy-Item data\powergrid-budget-ttl.json work\budget-edge.json
tokn route token --snapshot work\budget-edge.json --profile cost --json | python -c 'import json,sys; p=json.load(sys.stdin); print(p["status"], p["token_routing"]["lane"], p["token_routing"].get("selected_deployment_id"))'
```

**G1. Find the budget edge.** In `work/budget-edge.json`, set `dollar_budget_remaining` to `0.089`. Predict whether `cost` still fits. The selected deployment's turn-1 cost is $0.089155, which is above 0.089. Then run the checker.
*Observed:* `blocked budget_shaped None`, with `estimated turn-1 topology cost ($0.0892) exceeds dollar_budget_remaining ($0.0890)`. The reason rounds to four decimals, but the comparison uses the full value. Set the budget to `0.090` and the same plan returns `advisory`, `budget_shaped`, `mid-std-a`.

**G2. Remove the live case.** Run `tokn route harness --snapshot data/powergrid-pareto-cache.json --live-case=`. The `=` form passes an empty value reliably in both shells. Predict the status and authority before you run it.
*Observed:* `needs_operator` and `denied`. Domain-governed work with no bound case waits for an operator. Removing the domain is not the fix. Binding a case is.

**G3. Test the sovereignty boundary.** Copy `data/nucsci-airgap-sovereign.json` to `work/`, change `sovereignty.region` to `US`, and run it twice: once with no host flag, and once with `tokn --sovereignty LOCAL route harness …`.
*Observed:* with no host policy, the file's own `US` is honored and the plan is `advisory` with `sovereignty_region: US`. Under the host `LOCAL` the same copy is refused. The host policy is the authority. The file only narrows it.

**G4. Break the verifier authorization.** Copy `data/finrisk-context-shaping.json`, remove `finrisk_var_verify` from `authorized_tools`, and run the deterministic override from 1.2. Predict whether the lane stays `deterministic_local`.
*Observed:* `blocked denied` with `deterministic_verifier "finrisk_var_verify" is not present in authorized_tools`. The lane does not fall back silently.

**G5. Predict the hash.** Run `tokn route harness --snapshot data/synbio-safety-council.json --live-case SB-2026-K12-01 --json` once with `--external-host mcp` and once without. Predict whether the two `plan_hash` values match.
*Observed:* they differ (`31770f60…` without, `4f4381bf…` with). An external host is a different caller, and the plan says so.

**G6. Compare the REPL.** Start `tokn agent-repl --mode default`. Run `/rharness --profile cost --domain powergrid --live-case PG-2026-SUB04 --tokens 58000 --mandatory-tokens 9000 Triage the N-1 contingency list`, then run it again with `--external-host mcp` added. Predict the status and authority for each run.
*Observed:* the first run prints `Plan: c7e6cb0c050a8fd6  Status: executable  Authority: bound_harness`, and its candidate is `session-live`, the model configured for your session. The second prints `Plan: 54a303343b00c1e7  Status: advisory  Authority: advisory_only`, with `External host: mcp (advisory; unverified_external_host)`.

---

## Stage 3: Problem-Only

**Stop condition.** You are done when you can defend a plan, not when the command succeeds.

**Task.** Kestrel's pipeline-integrity team wants routing for a corrosion-anomaly review of a gas pipeline segment. It is domain-governed but not safety-critical. The inputs are these, and you choose the rest:

- A live case that you invent, in the form `PL-2026-…`.
- A warm prefix cache of 20,000 tokens on the current deployment. The last inter-turn delay is 240 s against a 300 s TTL.
- A budget of $0.50 with 55% already used.
- Three candidates across two families, one of them standard-tier.
- No deterministic tool.

Write the snapshot in `work/` and route it through all four surfaces. Name the lane and the selected deployment, and justify each from a receipt field. Then choose the profile and say what it changes.

**Done when** every item is true:

1. The plan is either `advisory` with a lane whose cause you can name from a receipt field, or `blocked`/`needs_operator` with a reason you can fix.
2. The `cost` and `balance` runs differ in the way you predicted, or you can explain why they do not.
3. Your snapshot passes `tokn route` with no unknown-field error.
4. The MCP `plan_hash` for the same snapshot and `--external-host mcp` equals the CLI value.

Do not look at the worked receipts for `powergrid` before you have predicted your own.

## Surface parity

| | CLI `tokn route <pillar>` | REPL `/route-*` (aliases `/rharness` `/rtoken` `/rctx` `/rintel`) | MCP `tokn_route_*` |
|---|---|---|---|
| Entry point | `tokn route harness\|token\|context\|intelligence` | `tokn agent-repl`, then the slash command | `tokn serve --mode mcp --profile simple --tools route_ --tool-prefix tokn_` |
| Snapshot source | `--snapshot <file>` plus flags | Built from the session and its flags | `arguments.snapshot` (JSON object), plus structured fields |
| Bound executor | Never (forced false) | Yes, since the session is live | Never (external host caller) |
| Typical authority | `advisory_only` or `denied` | `bound_harness` (`executable`) unless `--external-host` is given | `advisory_only` or `denied`, with an `external_advisory` block |
| Candidate source | The snapshot's `candidates` | The session's configured model (`session-live`), no pool | The snapshot's `candidates` |
| Tool authorization | `authorized_tools` in the snapshot | Session tool registry | `authorized_tools` in the snapshot |
| Flags for the same input | `--tool-output-bytes`, `--context-tokens`, `--deterministic-tool`, `--deterministic-verifier`, `--live-case`, `--external-host` | `--tool-bytes`, `--tokens`, `--det-tool`, `--det-verifier`, `--live-case`, `--external-host` | Structured fields: `live_case_id`, `air_gap`, `largest_tool_output_bytes`, `context_tokens_used`, `deterministic_tool`, … |
| Parity rule | Add `--external-host mcp` (sets `external_host_caller: true` and `external_host_name: "mcp"`) to match MCP, and send the snapshot's own `authorized_tools` | Not comparable to CLI or MCP (different candidate source) | Equals `tokn route … --external-host mcp` |

Two points for maintainers. The REPL flags are not the CLI flags. And the REPL plan is bound, so it is not a preview of what an external host will see.

## Decision points

| Decision | Options | What the receipt tells you |
|---|---|---|
| Bind a live case, or not | Bind (`--live-case`) / leave unbound | Unbound domain work returns `needs_operator`. Never remove the domain to get past it |
| Cost profile | `cost` (0.39), `balance` (0.55), `intelligence` (0.95) | Changes the winner only within the closest tier. Read `pareto_alpha_used` |
| Keep a warm cache, or switch | Keep (`cache_reuse`) / switch | A switch needs a horizon saving of at least 10%, unless you set `min_savings_fraction` in [0, 1) |
| Budget shortfall | Raise the budget / trim optional tools / accept the block | Blocked plans clear the selection. Raise the budget or shape the work. Do not bypass the block |
| Zero-token deterministic lane | Authorize the tool and assert one bounded check (`--files 0 --parallel 0`) / keep LLM synthesis | Without the overrides, an 18-file, 3-workstream task stays `plan_then_execute` |
| Single-family checker | `single_family_approved` for non-safety-critical work only / require a second family | Synbio, nucsci, and other safety-critical domains always need a cross-family verifier |
| Sovereignty and air gap | Host policy only / snapshot narrowing | The host policy is authoritative. A snapshot can narrow it, never widen it |
| Surface | CLI for review / MCP for external hosts / REPL for an in-session bound preview | The REPL is the only surface that can report `executable`. Do not wire MCP output to an executor |

## Human authority and cleanup

- **Routing advises; people decide.** A plan never executes, binds, switches a model, or edits a file. A `denied` authority means an operator must act: bind a case, raise a budget, add a verifier family, or fix a pin. It never means the host should work around the gate.
- **Snapshots are a claim.** The `authorized_tools`, `live_case_id`, `sovereignty`, and deterministic-lane flags are assertions made by whoever writes the snapshot. Review them as you would any configuration change.
- **Sovereignty is the host's.** An external caller's snapshot cannot widen a host policy, and the refusal is fail-closed with exit 1.
- **Cleanup.** Nothing under `data/` is modified by any command in this walkthrough. Delete the scratch and log folders when you are done:

  Bash: `rm -rf .tokn work`
  PowerShell: `Remove-Item -Recurse -Force .tokn, work -ErrorAction SilentlyContinue`

  `.tokn/` holds the MCP session logs from the verifiers. `work/` holds your Guided copies. The verifiers write their negative-control snapshots to a temporary directory and delete it before exit. `tokn route` itself writes nothing.
- **User state.** The routing commands write no files in the working directory. The tokn binary keeps its own state under `~/.tokn` (usage and registration records, for example). This walkthrough does not depend on that state. Set `TOKN_NO_REGISTER=1` to skip install registration; the verifiers set it for you. Never commit `.env`.

## Troubleshooting

| You see | Cause | Fix |
|---|---|---|
| `tokn was not found` | Binary not on `PATH` | Pass `--tokn <path>` or set `TOKN_BIN` |
| `tokn X.Y.Z is older than 0.3.158` | Old binary | Install the current public build |
| `json: unknown field "…"` (exit 1) | A misspelled key. The decoder refuses unknown fields | Fix the key name against `data/` |
| `routing caller sovereignty policy violates host boundary` (exit 1) | The snapshot tries to widen the host policy | Narrow the snapshot or remove the host flag |
| `status: needs_operator` with `bind an active … domain case` | Domain-governed work with no live case | Add `--live-case <id>` |
| `status: blocked`, `execution_authority: denied` | A hard constraint failed | Read `blocking_reasons` first |
| `isError: true` with `outside 0..20` over MCP | `horizon_turns` out of bounds | Keep horizon within 1..20 |
| Trial or community-tier notice at REPL startup | Your tokn license state | The notice is informational; `/route-*` output is unchanged |

## Files

```
harness-routing-three-pillars/
├── README.md                              this runbook
├── .env.example                           optional verifier settings (no secrets)
├── .gitignore                             keeps .env, .tokn/, work/, artifacts/ out of git
├── data/
│   ├── powergrid-pareto-cache.json        Pillar 1: Pareto profiles, warm cache
│   ├── powergrid-budget-ttl.json          Pillar 1: expired TTL, budget shaping and block
│   ├── finrisk-context-shaping.json       Pillar 2: context ops, zero-token offload
│   ├── synbio-safety-council.json         Pillar 3: Anthropic exclusion, cross-family council
│   └── nucsci-airgap-sovereign.json       Pillar 3: air gap, LOCAL sovereignty
├── scripts/
│   ├── verify_routing_runbook.py          primary verifier (Python 3.9+, stdlib only)
│   └── route_mcp_client.go                MCP stdio parity client (Go, stdlib only)
```

Synthetic data note: every price in `data/` is a per-million-token rate invented for this walkthrough, not a published price.

Learn more inside the binary: `/learn harness-routing` in `tokn agent-repl`, and `tokn route --help`.
