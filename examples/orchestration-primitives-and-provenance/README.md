# Vanguard FinTech Platform (Fictitious Org Example) — Quarterly API Release

## Budget-gated orchestration, audited deploys & content-addressable SDK provenance

> **Fictitious org example:** *Vanguard FinTech Platform* is a fictional organization created purely for this walkthrough and is unaffiliated with any real-world company. All specs, benchmarks, and deploy receipts are synthetic.

| Field | Value |
|---|---|
| Version | `v0.3.157+` |
| Level | **Worked → Guided → Problem-Only** |
| Tier | Community |
| Model | **Optional** — all REPL orchestration and preflight steps use deterministic offline scaffold mode; a live model is optional |
| Working example | `examples/orchestration-primitives-and-provenance/` |

This enterprise runbook shows how the fictitious Vanguard FinTech Platform's
platform architecture and release engineering teams prepare the quarterly
`ledger-api` release without allowing planning loops, copied context, provider
calls, or generated artifacts to become uncontrolled release risk.

```text
Plan-Ensemble / Speculate
          |
          v
      PGR-Turn
          |
          v
 Compound Experiments  <--- bounded evidence
          |
          v
       Iterate
          |
          v
Audited Forge Deploys
          +
Content-Addressable SDK Manifest
          |
          v
      Release decision
```

## Pre-release trigger

Run this workflow when all of the following are true:

- a quarterly release candidate exists for `ledger-api`;
- the settlement idempotency storage migration requires architecture review;
- performance claims require fresh, comparable evidence;
- the team needs an auditable deploy receipt and reproducible SDK provenance;
- the release owner has not yet issued the production go/no-go decision.

Stop the release if any required receipt is missing, a hardening check fails,
or a command exceeds its approved budget.

## Learning outcomes

By the end, an operator can:

1. constrain multi-draft planning by draft count, tokens, cost, and time;
2. preserve a bounded, resumable PGR session without copying a full transcript;
3. compound load-test evidence instead of treating each run as an isolated result;
4. hand only relevant findings into a follow-up iteration;
5. inspect an atomic deploy audit record;
6. distinguish spec, intermediate-representation, and template provenance;
7. apply enterprise fail-closed checks before production rollout.

## Preconditions

- TOKN `0.3.157` or newer.
- Python `3.9+` for the offline fixture verifier.
- A checkout containing this directory.
- No production credentials in this example's environment.
- No live provider is required for the deterministic REPL exercises.
- For a live provider, copy `.env.example` to an untracked `.env` and replace
  placeholders locally. Never commit `.env`.

Read the interactive references inside TOKN whenever a command is unfamiliar:

```text
/learn orchestration-primitives
/learn harness-ergonomics
```

### Launch the runbook

**Bash**

```bash
cd examples/orchestration-primitives-and-provenance
tokn agent-repl --repo-root .
```

**PowerShell**

```powershell
Set-Location examples\orchestration-primitives-and-provenance
tokn agent-repl --repo-root .
```

Keep the REPL in the runbook directory: the synthetic spec, experiment fixture,
agent definition, and deploy receipt are intentionally pinned to that scope.

## Receipts and retention

Retain the following evidence with the release decision:

| Receipt | Expected evidence | Retention rule |
|---|---|---|
| Budgeted plans | three bounded drafts plus a chosen merge rationale | release artifact |
| Speculation comparison | two branches and an explicit selection reason | release artifact |
| PGR continuity | session identifier plus bounded summaries from successive turns | release artifact |
| Experiment ledger | six trials, proposed parameter point, prediction, and short-circuit decision | release artifact |
| Iteration handoff | compact issue statement and focused resolution | release artifact |
| Forge audit | latest deploy metadata for `ledger-reviewer` | staged outside git, then archived by the release system |
| SDK manifest | `spec_hash`, `ir_hash`, and `templates_hash` | generated under ignored `out/` |
| Verifier | terminal output from the deterministic verifier | CI/release log |

Do not treat the raw transcript as the receipt. Preserve the bounded decisions,
identifiers, measurements, and hashes that a reviewer can independently verify.

---

# Stage 1 — Worked example

Everything in this stage is deterministic and offline. No provider call is needed.

## 1. Establish a bounded migration plan

At the REPL prompt, run:

```text
/plan-ensemble "Migrate ledger settlement idempotency store" --n 3 --max-tokens 12000 --max-cost 0.50
```

Review all three drafts, then select or merge:

- a schema and index transition;
- a compatibility window for old and new readers;
- a safe backfill strategy;
- a cutover criterion;
- rollback triggers;
- the evidence required to close each step.

**Expected receipt**

- exactly three architectural drafts;
- one merged plan with a named owner for each migration phase;
- no plan exceeding the `12000` token envelope or `0.50` cost ceiling;
- a note that the live session budget is checked before any provider call.

**Decision point 1 — Is the budget envelope sufficient?**

- **Yes:** merge the plans and proceed.
- **No:** reduce scope or increase the approved budget outside this runbook.
  Do not remove the limits and “see what happens.”

> **Why this matters — unbounded multi-draft loops.** Three plausible drafts can
> be useful; an open-ended generator can multiply input, reasoning, tool output,
> and retry cost at every turn. Explicit counts and token/cost ceilings turn
> enterprise planning into an auditable estimate rather than an unbounded spend.

## 2. Compare two implementation branches

```text
/speculate "Compare advisory lock vs serializable retry" --branches 2 --budget 8000 --timeout 30s
```

Compare the branches on:

| Criterion | Advisory lock | Serializable retry |
|---|---|---|
| Contention behavior | explicit coordination | optimistic retry |
| Failure mode | lock expiry and ownership | retry amplification and starvation |
| Observability | lock wait and holder | conflict and retry counts |
| Migration fit | useful for serialized settlement windows | useful where conflicts are rare |
| Required evidence | lock latency under contention | retry and deadlock rate under load |

Choose a branch only after naming the measurement that could overturn it.

**Expected receipt**

- two bounded branches;
- one favored branch;
- one falsifiable reason not to choose the other branch;
- a stop condition completed within `30s`.

**Decision point 2 — Is the comparison decisive?**

- **Yes:** record the branch and proceed to PGR refinement.
- **No:** tighten the comparison criterion; do not expand the branches indefinitely.

## 3. Run isolated Plan → Generate → Refine turns

Create the first bounded turn:

```text
/pgr-turn "Draft zero-downtime migration checklist for ledger-api" --refine --budget 4000
```

Confirm that the result contains a plan, generated checklist, and refined
checklist. Save the reported session identifier as `PGR_SESSION_ID`.

Continue in the same session:

```text
/pgr-turn "Add rollback triggers" --refine
```

The second turn should continue pinned state from the first turn. A separate REPL
session must not inherit that prompt state implicitly. Use `--reset` when the
operator deliberately wants a fresh state, and use the explicit
`--resume <id>` flow when a prior identified session is intentionally continued.
Do not substitute transcript copying for either explicit lifecycle choice.

**Expected receipt**

- a `PGR_SESSION_ID`;
- a first checklist generated and refined within `4000`;
- a second-turn change that references the existing migration checklist;
- no unexplained prompt state appearing in a separate fresh session.

**Decision point 3 — Is this session continuity intentional?**

- **Yes:** keep the session identifier in the release evidence.
- **No:** reset and confirm the new session before proceeding.

## 4. Compound the experiment evidence

Record the exact sample used in this worked stage:

```text
/compound record exp-01 p99_ms=142 error_rate=0.012 --param pool_size=16 --param batch=50 --kept
```

Inspect the ledger:

```text
/compound status
```

Ask for the highest-information next point in the search space:

```text
/compound propose pool_size=16,32,64 batch=25,50,100
```

Predict an untested point before spending another load-test run:

```text
/compound predict pool_size=32 batch=50
```

Check whether current evidence is sufficient to answer the latency question:

```text
/compound short-circuit "Does pool_size=32 stay under 100ms p99?" --threshold 0.8
```

**Expected receipt**

- `exp-01` appears with both parameters and metrics;
- status separates kept and non-kept evidence;
- proposal identifies the point that most reduces uncertainty;
- prediction includes confidence or a reason that evidence is insufficient;
- short-circuit returns an explicit evidence-backed answer, not a guarantee.

**Decision point 4 — Did the evidence short-circuit?**

- **Yes:** preserve the threshold and continue to the audit step.
- **No:** run only the proposed next point, record it, and repeat the status check.

## 5. Hand off a bounded issue to iteration

```text
/iterate issue-fix "Enforce idempotency-key header length <= 128 and reject non-UTF8"
```

The issue string is deliberately narrow. The follow-up needs the migration
contract, the affected behavior, and the acceptance condition—not the complete
conversation that produced the review.

Confirm the result covers:

- maximum header length of `128`;
- rejection of invalid UTF-8;
- rejection before a settlement write;
- tests for `127`, `128`, and `129` byte or character boundaries;
- a safe client-visible error response.

> **Why this matters — bounded summaries beat transcript dumps.** A 100K-token
> transcript makes the reviewer pay repeatedly for stale branches, tool noise,
> and superseded reasoning. A compact finding preserves the relevant contract,
> evidence, and acceptance test while leaving enough context for a fresh turn to
> reason clearly.

**Expected receipt**

- one focused issue resolution;
- no unrelated planning branches copied into the next turn;
- acceptance checks tied to the public API contract.

## 6. Stage the audit receipt and inspect Forge

Deploy audit records are runtime evidence and must never be committed. The checked-in
source of this exercise is `sample-deploys/latest.json`; copy it only into a
scratch `.tokn/deploys/` location while inspecting the example.

**Bash**

```bash
mkdir -p agents/ledger-reviewer/.tokn/deploys
cp sample-deploys/latest.json agents/ledger-reviewer/.tokn/deploys/latest.json
```

**PowerShell**

```powershell
New-Item -ItemType Directory -Force agents\ledger-reviewer\.tokn\deploys | Out-Null
Copy-Item sample-deploys\latest.json agents\ledger-reviewer\.tokn\deploys\latest.json
```

Now run:

```text
/forge list
/forge deploys ledger-reviewer
```

**Expected receipt**

The `ledger-reviewer` row should show the synthetic receipt's:

- deployment timestamp;
- provider;
- agent identifier;
- region;
- strategy;
- telemetry sinks.

**Decision point 5 — Does the receipt match the release intent?**

- **Yes:** proceed to the guided fixture and provenance checks.
- **No:** stop. Do not edit the audit record to make it match; recreate the
  deploy evidence through the deployment process.

## Stage 1 release checkpoint

Do not advance unless the team can point to:

- the budgeted selected plan;
- the session-isolated PGR turn IDs;
- the bounded issue-fix handoff;
- one retained experiment receipt;
- the staged Forge audit view.

---

# Stage 2 — Guided exercise

Stage 2 asks the learner to perform the sequence with fewer prompts. The expected
outcomes are still explicit so an instructor or release reviewer can verify the
work without reconstructing the terminal session.

## 1. Load all six synthetic benchmark trials

Open `data/load-test-experiments.json`. Enter the rows into `/compound` in their
fixture order. The `throughput_rps` field remains part of the retained JSON
evidence even though these REPL record commands use the verified latency/error
surface.

```text
/compound record exp-01 p99_ms=142 error_rate=0.012 --param pool_size=16 --param batch=50 --kept
/compound record exp-02 p99_ms=173 error_rate=0.018 --param pool_size=16 --param batch=100 --kept
/compound record exp-03 p99_ms=91 error_rate=0.004 --param pool_size=32 --param batch=25 --kept
/compound record exp-04 p99_ms=96 error_rate=0.006 --param pool_size=32 --param batch=50 --kept
/compound record exp-05 p99_ms=84 error_rate=0.009 --param pool_size=64 --param batch=50 --kept
/compound record exp-06 p99_ms=137 error_rate=0.021 --param pool_size=64 --param batch=100
```

Then run:

```text
/compound status
/compound propose pool_size=16,32,64 batch=25,50,100
```

The learner should explain why the proposal is maximally informative from the
remaining combinations, rather than simply choosing the point with the lowest
predicted latency. The prior `kept=false` fixture row is evidence of a rejected
trial, not permission to silently discard it from the release narrative.

## 2. Verify fixture and environment integrity

Exit the REPL and run the verifier from this directory.

**Bash**

```bash
python scripts/verify_orchestration_runbook.py --tokn ./path/to/tokn
```

**PowerShell**

```powershell
python scripts\verify_orchestration_runbook.py --tokn .\path\to\tokn.exe
```

If `tokn` is on `PATH`, the default is simpler:

```bash
python scripts/verify_orchestration_runbook.py
```

The verifier checks:

- TOKN version `>= 0.3.157`;
- the required OpenAPI 3.0.3 paths and operation shape;
- a line-ending-normalized deterministic SHA-256 of the spec;
- six unique, complete load-test trials;
- the deploy audit JSON schema, timestamp, strategy, and telemetry sinks;
- the forge agent fixture's minimal identity and provider shape;
- placeholder-only environment values;
- absence of `VITE_DATABASE_URL`.

**Guided decision — Is the current evidence enough?**

Proceed only if verification passes. If it fails, correct the fixture in this
directory and rerun; do not weaken the check to accommodate malformed evidence.

## 3. Optionally generate the live SDK provenance

This step is the only one that may use a live model or provider, and it remains
optional for the runbook. Run from this directory:

```bash
tokn agent-run --repo-root . --prompt "Use sdkgen_manifest on specs/ledger-api.yaml writing to out/sdk and report spec_hash, ir_hash, and templates_hash."
```

Review the generated manifest for all three values:

| Hash | Meaning | Intended stability |
|---|---|---|
| `spec_hash` | identifies the normalized API source | changes for a source-level API change |
| `ir_hash` | identifies the generated intermediate representation | changes when the API meaning or generation rules change |
| `templates_hash` | identifies the complete embedded template set | changes only when generated-language templates change |

The `templates_hash` must cover all four embedded trees:

- Go;
- Python;
- Rust;
- TypeScript.

**Expected receipt**

- one manifest under ignored `out/`;
- all four language trees represented in the template hash;
- no generated artifact or secret copied into version control.

> **Why this matters — closing supply-chain drift.** A CI build can compile a
> valid-looking SDK from a different local or cached template set. A real
> content-addressable `templates_hash`, combined with `spec_hash` and `ir_hash`,
> binds the generated output to both its input contract and its generation
> materials. Reviewing only the resulting package is too late to detect that the
> build environment quietly changed underneath it.

---

# Stage 3 — Problem-only transfer

This stage provides the target and acceptance checks, but not a worked solution.

## Task

Extend `specs/ledger-api.yaml` with:

- `POST /v1/settlements/reconcile`;
- an idempotent request model;
- explicit success, validation, and conflict responses;
- a reconciliation identifier in the response;
- a correlation identifier in error responses.

Then:

1. draft a bounded migration plan with:

   ```text
   /plan-ensemble "Migrate ledger settlement idempotency store" --n 3 --max-tokens 12000 --max-cost 0.50
   ```

2. use `/iterate` only for a named, bounded review finding;
3. rerun the deterministic verifier;
4. generate an SDK manifest;
5. change exactly one semantic character in the OpenAPI spec and regenerate;
6. compare the before/after hashes.

Do not expect the supplied verifier's “exactly two operations” structural check
to remain unchanged after the extension. Update that assertion in the script as
part of the exercise so it verifies the new three-operation contract rather than
silently accepting fewer operations.

## Required proof

Your answer must demonstrate:

- why the new endpoint is idempotent;
- which migration phase introduces it;
- which rollback signal prevents an unsafe cutover;
- why the semantic one-character change updates `spec_hash`;
- why that source change also propagates to `ir_hash`;
- why `templates_hash` remains unchanged when the four language template trees
  do not change;
- why Windows CRLF and Linux LF storage of otherwise identical spec text do not
  constitute a different logical source in the deterministic workflow.

The source digest printed by the verifier normalizes line endings before
hashing. The SDK manifest's source and IR provenance should likewise be compared
as content-addressed values, not by filename or by an untrusted local path.

**Problem-only acceptance test**

- [ ] OpenAPI identifies the new path and a stable operation identifier.
- [ ] Request and response schemas reject ambiguous transfer inputs.
- [ ] The migration plan fits the token and cost budgets.
- [ ] The one-character semantic edit changes `spec_hash` and `ir_hash`.
- [ ] A line-ending-only rewrite does not create release-semantic drift.
- [ ] `templates_hash` is identical while all four embedded language trees are unchanged.

---

# Production hardening preflight

Use these checks for the fictitious Vanguard FinTech Platform enterprise
rollout. Each requirement is phrased as an operator benefit, not an
implementation detail.

| # | Operator verification | Enterprise benefit / pass evidence | Fail-closed action |
|---|---|---|---|
| 1 | Confirm database provisioning creates **per-project credentials**, requires `sslmode=verify-full`, and has no `VITE_*` database variable. Search generated frontend configuration without printing credential values. | Each project has least-privilege isolation, server identity is verified, and browser-delivered configuration cannot expose backend database credentials. Evidence: credential identifier, TLS mode, and a zero-match frontend scan. | Stop provisioning; rotate any exposed value; remove the frontend variable before retrying. |
| 2 | Leave `IMAP_RECEIVE=false` for normal outbound SMTP. If inbound mail is explicitly required, verify `IMAP_RECEIVE=true`, TLS-enabled IMAP4rev1 polling, and `BODY.PEEK[]` reads. Confirm `\Seen` is applied only after processing is durably acknowledged. | A one-shot send path cannot accidentally consume unread mailbox state. Messages remain unread when processing fails, and inbound behavior is never an implicit default. Evidence: effective setting, TLS check, and ack path. | Keep inbound polling disabled; restore unread state through the approved mailbox procedure; investigate before re-enabling. |
| 3 | Confirm `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` takes precedence over lower-priority defaults. Verify operator-provided custom CA and client certificate/key trust material is still used after endpoint configuration. | Traces reach the intended enterprise collector without silently replacing controlled trust roots. Evidence: collector address classification plus a successful TLS handshake that honors custom trust. | Do not fall back to public or default trust silently; correct endpoint/TLS configuration and retry. |
| 4 | On a multi-worker network, verify RFC 6762 mDNS discovery compares complete wire labels exactly. Include a negative test with a prefix/suffix collision or a misleading similarly named service. | Workers join only the intended discovery service and do not accept a service merely because a human-readable substring matches. Evidence: positive exact-label match and negative collision test. | Disable discovery, isolate the worker, and keep the release single-node until identity matching is corrected. |
| 5 | Confirm `.env.local` and file-backed leases are written atomically and protected by the operating system's kernel locks. Exercise concurrent workers and verify no torn file, duplicate lease, or partial replacement appears. | Local configuration and coordination remain trustworthy during crashes, restarts, and concurrent release workers. Evidence: concurrent-reader log plus one authoritative lease holder. | Remove the affected worker from rotation and regenerate state from a known-good source; do not accept a partially written file. |

## Go/no-go decision

Record:

```text
release:
  api: ledger-api
  decision: go | no-go
  owner:
  pgr_session_id:
  experiment_evidence:
  forge_receipt:
  spec_hash:
  ir_hash:
  templates_hash:
  hardening_checks: 5/5
```

A `go` decision requires:

- all five hardening rows pass;
- the deterministic verifier passes;
- no credential marker is present in the release fixture;
- all hashes are recorded;
- the bounded release decisions and rationale are retained.

If any condition is missing, record `no-go` with the failed evidence—not a
verbal exception.

## Cleanup

Remove the staged runtime receipt and generated output. These commands are
scoped to the owned example directory.

**Bash**

```bash
rm -rf agents/ledger-reviewer/.tokn out work
find . -type d -name __pycache__ -prune -exec rm -rf {} +
find . -type f -name '*.pyc' -delete
```

**PowerShell**

```powershell
Remove-Item -Recurse -Force agents\ledger-reviewer\.tokn, out, work -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
Get-ChildItem -Recurse -File -Filter *.pyc | Remove-Item -Force
```

Before handoff, verify:

- `.tokn/` does not exist in this directory;
- `.nospace/` does not exist in this directory;
- `.env` is absent;
- `out/` and `work/` are absent;
- no `__pycache__` or `.pyc` remains;
- the only retained deploy fixture is `sample-deploys/latest.json`.
