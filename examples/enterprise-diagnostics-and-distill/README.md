# Meridian Enterprise Diagnostics & Distill (Fictitious Org Example)

**Weekly fleet governance, knowledge hygiene, and local-only visual inspection**

> **Fictitious org example:** *Meridian Regulated Engineering Operations* is a
> fictional organization created purely for this walkthrough and is unaffiliated
> with any real-world company. All failure logs, runbooks, and charts are synthetic.

| Field | Value |
|---|---|
| TOKN version | `v0.3.157+` |
| Level | **Worked → Guided → Problem-Only** |
| Tier | **Community** |
| Model | **None needed for Steps 1–5; optional local Ollama `qwen2.5vl` for Step 6** |
| Timebox | 15 minutes every Friday afternoon |
| Network posture | 100% offline |
| Operating owner | AI Platform Governance Lead |

This worked example closes three enterprise loops for the fictitious Meridian
Regulated Engineering Operations organization. Its six fleets are `precmed`,
`powergrid`, `finrisk`, `compbio`, `geospatial`, and `legalai`.

```text
6 Verticals
    |
    +--> Failure observations --> doctor distill --> Harness Fix Backlog
    |
    +--> Org Runbooks ----------> wikiskill (asserted) --> /wikiskill propose
    |
    `--> Sensitive charts ------> vision reason (local-only)
                                    `--> no configured local VLM = clean refusal

Federated privacy clamp: explicit consent --> scrub --> allowlist --> k-anonymity
```

## What you will prove

1. One fix can address a failure repeated across at least three engineering
   verticals; a repeated legal-only or two-domain issue may require a different
   owner.
2. Human documentation enters the monotonic wiki as `asserted` knowledge, is
   never treated as equivalent to runtime evidence, and is never rolled back.
3. A local-only visual request cannot silently use a remote endpoint or escape
   the example directory.
4. Federated telemetry stays clamped to consented, scrubbed, allowlisted, and
   sufficiently populated categories.

Commands shown in ordinary fenced blocks are portable between Bash and
PowerShell. Environment-prefixed commands are repeated in both shells where the
syntax differs.

## Weekly trigger and roles

Run this checklist every Friday after fleet observations and before the weekly
engineering governance review. The Governance Lead produces the receipts; domain
owners decide domain-local remediation; the harness owner owns promotion
candidates.

### Preconditions

- Use TOKN `v0.3.157` or newer.
- Work from a copy of this example directory.
- Use Python 3.9+ to run the deterministic verifier.
- For Steps 1–5, no model server or network access is required.
- For optional Step 6, have a separately configured, already-running local Ollama
  VLM. Do not install or start it during an air-gapped review.
- Keep all paths relative to the example root unless a shell asks for the TOKN
  executable path.

The optional settings template is in `.env.example`. Do not put real provider
credentials in this example or commit a populated `.env`.

**Bash**

```bash
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
export TOKN_VISION_LOCAL_ONLY=1
```

**PowerShell**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
$env:TOKN_VISION_LOCAL_ONLY = "1"
```

---

# Stage 1 — Worked example

## Step 1 — Distill a harness-level backlog

Run the human-readable review.

```bash
tokn doctor distill --repo-root . --input data/fleet-failures.jsonl --min-domains 3
```

Request the durable machine-readable receipt too.

```bash
tokn doctor distill --repo-root . --input data/fleet-failures.jsonl --min-domains 3 --json
```

### Expected receipt

Exactly **2 promotion candidates** must surface:

| Tool | Error class | Distinct domains | Decision |
|---|---|---:|---|
| `read_file` | `is-a-directory` | 5 | Promote to one harness-level investigation |
| `run_command` | `timeout-unbounded-pipe` | 4 | Promote to one harness-level investigation |

The `vcf_parse/genome-build-mismatch` cluster spans only 2 domains and remains
excluded. The `cite_verify/unknown-reporter-code` cluster repeats four times but
spans only 1 domain, so it also remains excluded.

> **Decision Point — breadth versus volume.** Do not promote a defect merely
> because it occurs often in one team. At `--min-domains 3`, a candidate must
> recur in three distinct engineering domains, which is evidence of possible
> harness-wide ownership rather than a single-domain backlog item.

Save the candidate list as the Friday review receipt and route each candidate to
the harness backlog owner. Keep the excluded clusters in the domain owners'
review queue; do not discard them.

## Step 2 — Preview the organization's asserted knowledge

Preview the three supplied runbooks with `--dry-run`. Preview is deliberately non-mutating.

```bash
tokn wikiskill ingest --source local --path org-runbooks --wiki-dir .nospace/wikiskill --dry-run
```

**Expected receipt:** the command describes the patterns that would be ingested,
and `.nospace/wikiskill` does not yet exist.

Now commit the monotonic write from the CLI (note: inside the interactive REPL,
`/wikiskill ingest` previews by default and requires `--write` to commit; on the
CLI, omitting `--dry-run` commits directly):

```bash
tokn wikiskill ingest --source local --path org-runbooks --wiki-dir .nospace/wikiskill
```

Inspect the resulting wiki and routing surface.

```bash
tokn wikiskill status --wiki-dir .nospace/wikiskill
tokn wikiskill index --wiki-dir .nospace/wikiskill
tokn wikiskill impact --wiki-dir .nospace/wikiskill
```

**Expected receipt:** revision 1 contains three `asserted` patterns. The routing
index exposes intent and tag routes for thermal governance, release provenance,
and clinical quarantine.

> **Critical thinking — asserted is not induced.** `asserted` text records what
> people believe their procedures require; it may be stale, incomplete, or
> contradicted by real trajectories. `induced` patterns carry runtime evidence.
> Keeping `asserted` patterns is useful for discovery and review, but granting
> them the same evidentiary weight would turn documentation age into proof. Origin
> therefore governs what a proposal can claim and how its acceptance must be
> measured.

> **Decision Point — proposal versus activation.** `/wikiskill propose` routes
> existing knowledge to an engineering goal. It does not make an asserted
> sentence true, and it does not activate a skill merely because the sentence
> was easy to find.

Start the interactive agent.

```bash
tokn agent-repl --repo-root .
```

At the REPL prompt, run:

```text
/wikiskill propose "diagnose thermal margin drop during winter peak" --max-patterns 3
```

**Expected receipt:** the proposal names relevant asserted thermal-margin
knowledge, with the limit held to at most three patterns.

## Step 3 — Review federated telemetry behind privacy clamps

Use the same interactive REPL. Preview does not export data.

```text
/rle federated preview
```

First demonstrate the consent gate:

```text
/rle federated export reports/fleet-stats.json
```

**Expected receipt:** the export fails with a clear consent refusal, and no
report is created.

Now perform the explicitly consented, bounded export:

```text
/rle federated export reports/fleet-stats.json --consent --max-pulls 50 --min-pulls 5
```

**Expected receipt:** the report contains only scrubbed samples in public
allowlisted categories. A category with fewer than five pulls is suppressed
rather than emitted as a sparse bucket.

> **Critical thinking — sparse buckets are disclosures.** A bucket with one or
> two rare episodes can re-identify a team, jurisdiction, device, or incident
> even after direct identifiers are removed. Applying `--min-pulls 5` before
> export enforces the k-anonymity floor at the point of disclosure rather than
> trusting a downstream consumer to suppress small groups later.

> **Decision Point — privacy clamp versus data usefulness.** `--max-pulls 50`
> bounds the export and `--min-pulls 5` suppresses sparse categories. If a
> requested audience cannot work with the remaining aggregate, change the
> analysis question or collect a governed baseline; do not weaken consent or
> minimum-bucket controls.

## Step 4 — Prove vision fails closed without a local VLM

The chart is a synthetic, local PNG fixture. No local model is required for this
failure-path test.

**Bash**

```bash
TOKN_VISION_LOCAL_ONLY=1 tokn vision reason --repo-root . --image charts/thermal-margin.png --question "Which substation exceeds the 95% thermal alert threshold?"
```

**PowerShell**

```powershell
$env:TOKN_VISION_LOCAL_ONLY = "1"
tokn vision reason --repo-root . --image charts/thermal-margin.png --question "Which substation exceeds the 95% thermal alert threshold?"
```

**Expected receipt:** exit nonzero with actionable setup guidance when no local
VLM is configured. It must not silently contact a hosted model.

Now prove that the image cannot escape the repository root.

**Bash**

```bash
TOKN_VISION_LOCAL_ONLY=1 tokn vision reason --repo-root . --image ../outside.png --question "Which substation exceeds the 95% thermal alert threshold?"
```

**PowerShell**

```powershell
$env:TOKN_VISION_LOCAL_ONLY = "1"
tokn vision reason --repo-root . --image ../outside.png --question "Which substation exceeds the 95% thermal alert threshold?"
```

**Expected receipt:** the command refuses the path escape before image processing.

> **Critical thinking — local-looking aliases are not proof.** A provider name
> such as `local` can hide a remote URL, and a local endpoint can redirect to a
> remote host. Locality must be enforced on the resolved transport destination
> and on every redirect, not merely on the display name supplied by the caller.
> Otherwise a chart can be exfiltrated through a configuration indirection while
> still appearing local in the command line.

## Step 5 — Capture the Stage 1 governance receipt

Before leaving Stage 1, retain:

- the two-candidate distill receipt;
- wiki revision, `asserted` count, and index output;
- the consent refusal and bounded export outcome;
- the missing-model refusal and path-escape refusal;
- named owners for the two harness defects and both excluded domain clusters.

## Stage 1 fail-closed checks

| Check | Safe receipt |
|---|---|
| Vision model absent | Exit nonzero with local-provider/model setup guidance |
| Image path attempts `../` escape | Exit nonzero; no image read or model call |
| Federated export has no consent | Exit nonzero; `reports/fleet-stats.json` is not created |
| Federated sparse bucket | Category is suppressed before export |

## Step 6 — Optional live local inspection

Only after a local Ollama VLM is already configured and running, use this exact
environment for air-gapped inspection.

**Bash**

```bash
TOKN_VISION_PROVIDER=ollama TOKN_VISION_MODEL=qwen2.5vl TOKN_VISION_LOCAL_ONLY=1 tokn vision reason --repo-root . --image charts/thermal-margin.png --question "Which substation exceeds the 95% thermal alert threshold?"
```

**PowerShell**

```powershell
$env:TOKN_VISION_PROVIDER = "ollama"
$env:TOKN_VISION_MODEL = "qwen2.5vl"
$env:TOKN_VISION_LOCAL_ONLY = "1"
tokn vision reason --repo-root . --image charts/thermal-margin.png --question "Which substation exceeds the 95% thermal alert threshold?"
```

Treat the answer as a structured claim to review. It is not operating authority;
compare the source chart, calibrated value, timestamp, and approved limit before
making an engineering decision.

---

# Stage 2 — Guided practice

## Exercise A — Change the promotion threshold deliberately

Run the sensitivity comparison:

```bash
tokn doctor distill --repo-root . --input data/fleet-failures.jsonl --min-domains 2
```

### Guide questions

1. Which third candidate appears?
2. Why can that candidate be both valid cross-domain work and still be the wrong
   level for a six-vertical harness promotion rule?
3. Why does four observations in `legalai` still not pass?

**Expected receipt:** exactly 3 candidates appear. `vcf_parse /
genome-build-mismatch` joins the two harness-wide candidates; `cite_verify /
unknown-reporter-code` remains excluded.

> **Decision Point — false-positive tradeoff.** Lowering the threshold adds
> two-domain signals to the review queue. It also increases coordination cost:
> teams may spend a harness-review cycle on a defect whose fix is best owned by
> a shared bioinformatics library or vertical workflow. Record the threshold in
> the receipt so reviewers can interpret sensitivity honestly.

## Exercise B — Add a fourth runbook monotonically

Create `org-runbooks/capacity-forecast-review.md` in your scratch copy. Use the
same frontmatter shape as the three examples, with a new title, owner, `powergrid`
domain, and `intent: review-capacity-forecast`.

Minimum content:

```markdown
---
title: Capacity Forecast Review
owner: powergrid-planning
domain: powergrid
intent: review-capacity-forecast
tags:
  - capacity
  - forecast
  - winter-peak
---

# Capacity Forecast Review

## Troubleshooting a forecast mismatch

Capacity forecast review fails when an operating limit is compared with the
wrong modeled time window. This happens because the forecast timestamp and asset
scope are not confirmed during handoff. Always validate both fields and record
the approving engineer before the forecast is used for a governance decision.

## Procedure

1. Confirm the forecast window and asset scope.
2. Separate calibrated measurements from modeled estimates.
3. Record the assumptions, approving engineer, and review timestamp.
```

Re-ingest all four runbooks (preview first with `--dry-run` if desired, then commit):

```bash
tokn wikiskill ingest --source local --path org-runbooks --wiki-dir .nospace/wikiskill
```

Then verify the wiki:

```bash
tokn wikiskill status --wiki-dir .nospace/wikiskill
tokn wikiskill index --wiki-dir .nospace/wikiskill
tokn wikiskill impact --wiki-dir .nospace/wikiskill
```

**Expected receipt:** the revision advances; the new `asserted` pattern is
addressable; the original three remain. Do not “prove” monotonicity by deleting
wiki entries or resetting `.nospace/wikiskill`.

## Exercise C — Run the deterministic verifier

**Bash**

```bash
python scripts/verify_diagnostics_runbook.py --tokn tokn
```

**PowerShell**

```powershell
python scripts/verify_diagnostics_runbook.py --tokn tokn
```

The verifier uses an isolated scratch copy and cleans it in a `finally` block.
It checks both distillation thresholds, dry-run immutability, the wiki write and
index, missing-model refusal, and path confinement.

---

# Stage 3 — Problem-only transfer

Author a new incident-derived JSONL batch in a scratch copy. Use exactly this
five-field record shape:

```json
{"tool":"...","error_class":"...","domain":"...","mode":"...","session":"..."}
```

Decide which defect qualifies for one harness-level fix and which defects need
domain-specific remediation. No worked answer or command sequence is supplied.

## Acceptance criteria

- The batch contains observations from all six regulated verticals.
- Every observation has the five required fields and a unique, non-secret session
  label.
- Every promotion decision names the distinct-domain count, not only the record
  count.
- At least one candidate is rejected for a documented domain-local reason.
- A reviewer can trace every harness backlog item to one grouped tool/error pair.
- The remediation owner, evidence receipt, and false-positive risk are recorded.
- No patient, customer, employee, endpoint, or proprietary identifier appears in
  the batch.

## End-of-run governance checklist

- [ ] Two `--min-domains 3` harness candidates were assigned.
- [ ] The sensitivity result at `--min-domains 2` was interpreted, not silently
      adopted.
- [ ] Wiki revision and asserted-pattern counts were recorded.
- [ ] `/wikiskill propose` returned a bounded, reviewable proposal.
- [ ] The no-consent RLE export refused.
- [ ] The consented RLE export applied scrub, allowlist, and `--min-pulls 5`.
- [ ] Vision refused a missing local VLM without sending image data off-machine.
- [ ] Vision refused `../outside.png`.
- [ ] The example verifier passed.

## Retention and cleanup

Retain only the review receipt needed by the governance process. Do not retain
raw agent sessions, sensitive chart pixels, credentials, or sparse episode data in
the wiki or federated report. The monotonic wiki remains an organizational
record; remove it from a disposable scratch copy only after required receipts have
been archived through the governed process.

**Bash cleanup for a disposable copy**

```bash
rm -rf .nospace .tokn work reports __pycache__
rm -f .env
find . -name '*.pyc' -delete
```

**PowerShell cleanup for a disposable copy**

```powershell
Remove-Item -Recurse -Force .nospace, .tokn, work, reports, __pycache__ -ErrorAction SilentlyContinue
Remove-Item -Force .env -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -Filter *.pyc | Remove-Item -Force
```

The `.gitignore` prevents these runtime artifacts from becoming part of the
example. The official verifier removes its own scratch directory even on
failure.
