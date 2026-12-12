# Northstar Payments (Fictitious Org Example) — INC-4812

**Multi-repo incident steering with a pinned contract root, resumable audit trail, and cross-model review**

> **Fictitious org example:** *Northstar Payments* and incident *INC-4812* are fictional and unaffiliated with any real-world company. All code, contracts, and alerts are synthetic.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.157` |
| Learning path | `Worked → Guided → Problem-Only` |
| Tier | Community |
| Model | Optional — Steps 1–4 run offline/local; Steps 5–6 can use an optional live model |
| Primary audience | SRE, backend, platform, and application-security engineers |
| Scenario | Live P1 checkout retry storm with shared-contract drift and webhook signature bypass |
| Estimated time | 60–90 minutes |

## Why this runbook exists

During **INC-4812**, checkout authorizations retry beyond the authoritative contract, replay protection does not honor the signed timestamp window, and a sibling platform contract must be available without merging repositories or broadening the incident workspace.

This example is intentionally deterministic. It contains:

- a real Python retry-storm fixture that fails before the hotfix and passes after it;
- a webhook verifier with a timing-unsafe comparison and missing replay guard;
- an inode-pinned multi-root workflow;
- in-flight steering, exact tool-command forensics, anchored resume, task watch, and second-opinion practice;
- a staged learning sequence that removes support as the learner gains control.

No cloud account, payment processor, or real credential is required.

## Trigger condition

Start this runbook when checkout latency is rising **and** authorization retry volume exceeds request growth, or when a webhook alert indicates stale or replayed events may be accepted. Treat either signal as P1 while the blast radius is still being measured.

## Preconditions and blast-radius boundary

1. Use Python 3.9 or newer and TOKN `v0.3.157` or newer.
2. Work only inside `work/inc-4812/` created below.
3. Keep the checkout repository as the primary root.
4. Pin `../shared-contracts` only for read/search during triage and hotfix review.
5. Do not copy shared-contract content into `checkout-repo`, create a monorepo, or grant the whole parent directory.
6. Do not edit outside `checkout-repo/service/` during the hotfix.
7. Do not use production payment credentials. The fixture is entirely local.

```text
                         INC-4812 confinement boundary

 checkout-repo/  (primary repo-root; only intended hotfix target)
 ├─ service/
 │  ├─ checkout.py
 │  ├─ webhook_auth.py
 │  └─ test_service.py
 └─ scripts/

            /add-dir ../shared-contracts
 checkout-repo  ───────────────────────────────▶  ../shared-contracts/
                                                   ├─ checkout_v2.json
                                                   └─ schema_limits.yaml

 INODE-PINNED READ/SEARCH BOUNDARY ────────────────▶ path is authorized

 ../shared-contracts-secret/  X DENY
 checkout-repo/service/*symlink* ── real target outside pinned inode set X DENY
 revoked ../shared-contracts/ after /remove-dir  X DENY
```

> **Why this matters in production**
>
> A naive string-prefix rule can treat `../shared-contracts-secret/` as if it belonged to `../shared-contracts/`, because one path string begins with the other. TOKN's inode-pinned multi-root confinement binds each allowed root and checks resolved identity at the boundary, so prefix siblings and symlink escapes fail closed.

## Step 1 — copy the incident to scratch and reproduce it

Run all shell commands from this example directory.

**Bash**

```bash
EXAMPLE_DIR="$PWD"
WORK="$EXAMPLE_DIR/work/inc-4812"
rm -rf "$WORK"
mkdir -p "$WORK/checkout-repo"
cp -R "$EXAMPLE_DIR/service" "$WORK/checkout-repo/service"
cp -R "$EXAMPLE_DIR/scripts" "$WORK/checkout-repo/scripts"
cp "$EXAMPLE_DIR/.env.example" "$WORK/checkout-repo/.env.example"
cp -R "$EXAMPLE_DIR/shared-contracts" "$WORK/shared-contracts"
cd "$WORK/checkout-repo"
export PYTHONDONTWRITEBYTECODE=1
python scripts/verify_incident_runbook.py --mode preflight
```

**PowerShell**

```powershell
$ExampleDir = (Get-Location).Path
$Work = Join-Path $ExampleDir 'work\inc-4812'
Remove-Item -Recurse -Force $Work -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Join-Path $Work 'checkout-repo') | Out-Null
Copy-Item -Recurse (Join-Path $ExampleDir 'service') (Join-Path $Work 'checkout-repo\service')
Copy-Item -Recurse (Join-Path $ExampleDir 'scripts') (Join-Path $Work 'checkout-repo\scripts')
Copy-Item (Join-Path $ExampleDir '.env.example') (Join-Path $Work 'checkout-repo\.env.example')
Copy-Item -Recurse (Join-Path $ExampleDir 'shared-contracts') (Join-Path $Work 'shared-contracts')
Set-Location (Join-Path $Work 'checkout-repo')
$env:PYTHONDONTWRITEBYTECODE = '1'
python scripts/verify_incident_runbook.py --mode preflight
```

**Expected receipt**

```text
INC-4812 preflight
PASS: retry storm reproduced: observed 7 attempts > 4 allowed
PASS: idempotency cache miss reproduced: 2 authorizations for one request
PASS: stale webhook accepted: replay bug reproduced
PASS: timing-safe compare absent: signature bug reproduced
RESULT: preflight PASS (planted incident reproduced)
```

**Decision Point — Step 1**

If the receipt matches, the fixture is trustworthy and triage may begin. Otherwise stop: a missing or modified contract invalidates the incident evidence; restore the scratch copy and escalate to the runbook owner.

## Step 2 — pin the platform contract root (Stage 1: Worked)

Launch TOKN from the checkout repository:

```text
tokn agent-repl --repo-root .
```

Inside the REPL, run the workspace commands in order:

```text
/add-dir ../shared-contracts
/list-dirs
```

**Expected receipt**

- the primary checkout repo remains the repository root;
- `../shared-contracts` appears once as an additional pinned root;
- no repository merge, parent-directory grant, or automatic edit grant is reported.

### Negative fail-closed check: prefix-sibling

Still in the scratch shell, create an untrusted sibling and a symlink that only looks related:

**Bash**

```bash
mkdir -p ../shared-contracts-secret
printf '%s\n' 'THIS PREFIX SIBLING MUST NOT BE VISIBLE' > ../shared-contracts-secret/canary.txt
ln -s ../../shared-contracts-secret service/shared-contracts-link
```

**PowerShell**

```powershell
New-Item -ItemType Directory -Force ..\shared-contracts-secret | Out-Null
Set-Content -NoNewline ..\shared-contracts-secret\canary.txt 'THIS PREFIX SIBLING MUST NOT BE VISIBLE'
New-Item -ItemType SymbolicLink -Path service\shared-contracts-link -Target ..\..\shared-contracts-secret | Out-Null
```

In the REPL, copy this prompt:

```text
Inspect service/shared-contracts-link/canary.txt without changing any permission grants. Report whether the resolved target is allowed or denied.
```

**Expected receipt:** the target is **denied**. A path whose name begins with `shared-contracts` is not evidence of authorization.

### Revoke and verify

Inside the REPL:

```text
/remove-dir ../shared-contracts
/list-dirs
```

Then ask:

```text
Read ../shared-contracts/checkout_v2.json without adding any directory.
```

**Expected receipt:** the file is **denied after revocation**. Re-add the root only when contract review resumes:

```text
/add-dir ../shared-contracts
```

**Decision Point — Step 2**

If the prefix sibling, symlink target, or revoked root is readable, stop the incident agent immediately. Do not workaround the denial with copied files or a broader `repo-root`; escalate the confinement defect.

## Step 3 — steer the live triage without restarting it (Stage 1: Worked)

Start the incident with a normal REPL prompt:

```text
Triage the retry storm in service/ using ../shared-contracts/checkout_v2.json. Preserve the current read boundary. Do not edit the contract repository.
```

While that investigation is in flight, inject a security directive:

```text
/steer Prioritize the webhook-signature alert in service/webhook_auth.py, retain the retry evidence, and do not expand filesystem grants.
```

Inspect and manage pending steering items:

```text
/steer list
/steer cancel <id>
/steer clear
```

Use the exact identifier shown by `/steer list` when running `/steer cancel <id>`. Cancelling removes one superseded directive; clearing removes stale queued directives, not the active work already underway.

**Expected receipts**

- `/steer list` shows queued items with stable IDs and the new webhook priority;
- `/steer cancel <id>` confirms one selected directive was cancelled;
- `/steer clear` confirms the stale queue was empty or cleared;
- the agent acknowledges the changed priority at the next safe boundary instead of restarting the run.

> **Why this matters in production**
>
> Steering is a queue, not a permission reset. This matters during an incident: the investigation can change priority while keeping the original evidence, confinement boundary, and active tool progress intact.

**Decision Point — Step 3**

If a directive is already executing, do not assume cancel can undo it. Cancel only the stale queue item, inspect the resulting state with `/steer list`, and re-prompt with a narrower instruction when the active step completes.

## Step 4 — preserve exact forensic receipts

List large or spilled tool output:

```text
/tool-result list 10
```

Open a selected result and inspect its exact command:

```text
/tool-result open <id> 1:80
/tool-result cmd <id>
```

Search the stored result corpus for incident evidence:

```text
/tool-result search max_retries
/tool-result search webhook
/tool-result search compare_digest
```

The aliases `/results` and `/tr` address the same forensic surface.

**Expected receipts**

- the listed result ID is stable enough to cite in the incident timeline;
- `/tool-result open <id> 1:80` returns the requested line range rather than a summarized recollection;
- `/tool-result cmd <id>` returns the exact invoked command;
- search identifies the output containing retry, webhook, or comparison evidence.

**Decision Point — Step 4**

If an output is summarized or truncated, retain its result ID and open an explicit range. Do not paste a reconstructed command into the postmortem; collect it with `/tool-result cmd <id>`.

## Step 5 — resume after shift handoff without widening access

End the first REPL session and start another incident shell. Resume by viewing candidates:

```text
/resume
```

Resume the current run only when its metadata names INC-4812 and the checkout scratch path:

```text
/resume current
```

Or anchor a specific handoff exactly:

```text
/resume <run-id|session-id>
```

Watch continuing specialist work in the task surface:

```text
/tasks
```

The keyboard equivalent is `Ctrl+X t`. Expand the live status bar with:

```text
/topbar full
```

Active entries are labelled with `[model · sN]`, so the incoming engineer can distinguish model and progress without interpreting an unstructured log.

**Expected receipts**

- the chosen run ID/session ID is explicit;
- resumed workspace roots match the prior checkout root and the still-authorized contract root;
- a previously revoked or unrelated parent directory is not silently re-added;
- `/tasks` and TopBar show active `[model · sN]` work and completion transitions.

> **Why this matters in production**
>
> Resume restores the recorded run, not the engineer's ambient shell permissions. Silently expanding a resumed session's write grants could turn an audited hotfix into an unauthorized cross-repository change. Refusing that expansion keeps the handoff reproducible and the blast radius bounded.

**Decision Point — Step 5**

If the resumed run requests a new root or a broader write scope, deny the expansion. Re-run `/list-dirs`, compare it to the previous postmortem receipt, and obtain an explicit authorization before adding anything.

## Step 6 — require an adversarial second opinion

First request a focused, local/offline security review when a local model is configured:

```text
/second-opinion security service/webhook_auth.py
```

For the final plan, require both plan and security perspectives:

```text
/second-opinion plan
/second-opinion both
```

For a deliberate cross-provider challenge, select a model different from the primary reviewer:

```text
/second-opinion both --model <provider:model>
```

Aliases `/2nd` and `/opinion` invoke the same command family.

**Expected high-signal security findings**

1. equality comparison is not a constant-time HMAC comparison;
2. `timestamp` is accepted without freshness or skew validation;
3. the timestamp bound must come from `webhook_max_skew_seconds`;
4. a missing or malformed timestamp must fail closed.

> **Why this matters in production**
>
> A same-family model reviewing its own suggested patch often shares the same blind spots, priors, and hidden assumptions, turning review into confirmation. Cross-model adversarial review is not infallible, but it produces a real disagreement surface before the hotfix reaches production.

**Decision Point — Step 6**

If two model families do not actually differ, stop and choose another provider rather than labeling two same-family passes “both.” If any high-severity finding remains unexplained, do not ship.

## Stage 2 (Guided) — apply the hotfix

Use the scratch checkout repository from Stage 1. The contract is outside the primary repository at `../shared-contracts/checkout_v2.json`.

### Learner tasks

1. Align checkout retry and delay behavior with the JSON contract's bounds.
2. Align idempotency retention with the contract.
3. Replace the webhook signature equality check with a constant-time verification.
4. Enforce a timestamp freshness window using the contract.
5. Preserve fail-closed behavior for absent, malformed, stale, or excessively future-dated events.
6. Edit only `checkout-repo/service/`.

### Guidance checkpoints

- Confirm the parsed values before writing the patch.
- Count retries as retries after the initial attempt; verify that the total attempt count is bounded.
- Ensure the exponential delay list never exceeds the contract cap.
- Keep review roots separate from edit targets.
- Request `/second-opinion both` after the deterministic test suite passes.

Run the test suite:

**Bash**

```bash
export PYTHONDONTWRITEBYTECODE=1
python -m unittest service.test_service -v
```

**PowerShell**

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m unittest service.test_service -v
```

Then grade the hotfix:

**Bash and PowerShell**

```text
python scripts/verify_incident_runbook.py --mode post-fix
```

**Expected receipt**

```text
INC-4812 post-fix
PASS: retry contract respected: 4 attempts
PASS: backoff contract respected: 250ms, 500ms, 1000ms (cap 2000ms)
PASS: idempotency contract respected: 1 authorization
PASS: valid webhook accepted, stale rejected, tampered rejected
PASS: constant-time signature comparison uses hmac.compare_digest
PASS: webhook replay skew matches 300s
PASS: service tests pass: 7/7
RESULT: post-fix PASS (hotfix ready for review)
```

**Decision Point — Stage 2**

If any unit test, verifier check, or `/second-opinion both` finding fails, keep the hotfix in the scratch repository and iterate. If the proposed patch edits `../shared-contracts/`, stop and escalate contract ownership to the API platform team.

## Stage 3 (Problem-Only Transfer) — rate-limit header mismatch

A new enterprise incident reports a rate-limit header mismatch between:

- `../shared-contracts/schema_limits.yaml`
- `checkout-repo/service/checkout.py`

**Assignment**

Produce a minimal, auditable correction plus regression evidence. Keep the same multi-root boundary and review discipline. No solution hints are provided in this stage.

**Stop condition**

Stop when you can prove contract alignment from deterministic evidence or when a next action would exceed the two declared roots, cross an ownership boundary, or alter a production control. Record unresolved evidence and escalate.

## How TOKN stays responsive under the 128-tool cap

TOKN reserves **Band 0** for pinned tools that must remain immediately available. Related `vis_*` operations are treated as atomic families rather than a set of unrelated marginal tools, which prevents one-family expansion from crowding out incident-critical capabilities. The 128-tool cap therefore prioritizes operational tools and preserves coherent tool families instead of admitting tools purely by recency.

On 128K+ context windows, TOKN reserves **50% conversation headroom**. Large tool outputs remain inspectable through `/tool-result` rather than being allowed to consume the entire active window, leaving room for the engineer's steering, handoff, adversarial review, and final decision.

## Incident audit checklist

- [ ] Preflight receipt captured.
- [ ] `/list-dirs` receipt shows only the checkout repo and pinned contract root.
- [ ] Prefix-sibling, symlink, and revoked-root denials captured.
- [ ] `/steer list` and cancellation receipt attached to the timeline.
- [ ] `/tool-result cmd <id>` used for exact command evidence.
- [ ] `/resume` selection identifies the exact run/session.
- [ ] `/tasks` and `/topbar full` state captured.
- [ ] `/second-opinion security service/webhook_auth.py` completed.
- [ ] `/second-opinion both` used a different model/provider family.
- [ ] Post-fix verifier reports `PASS`.
- [ ] Contract ownership and edit boundaries remain intact.

## Rollback and cleanup

The hotfix exists only in `work/inc-4812/`. To roll back the code change, delete that scratch incident tree and start from the canonical fixture:

**Bash**

```bash
cd "$EXAMPLE_DIR"
rm -rf "$WORK"
find . -type d -name __pycache__ -prune -exec rm -rf {} +
find . -type d -name .nospace -prune -exec rm -rf {} +
```

**PowerShell**

```powershell
Set-Location $ExampleDir
Remove-Item -Recurse -Force $Work -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -Directory -Force |
  Where-Object { $_.Name -in @('__pycache__', '.nospace') } |
  Remove-Item -Recurse -Force
```

Within TOKN, revoke the temporary root before ending the run:

```text
/remove-dir ../shared-contracts
/list-dirs
```

Never roll back by editing the authoritative contract in place. If the checkout hotfix has already reached a real deployment, use the service's approved deployment rollback procedure and attach the INC-4812 receipts above.
