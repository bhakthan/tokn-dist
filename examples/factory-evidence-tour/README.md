# Factory evidence tour

Follow TOKN's deterministic local Factory demo, then inspect its evidence. This
is a scripted replay, not an LLM service or a cloud deployment.

## What you'll learn

- How the offline demo moves a synthetic change through review, approval,
  delivery, and verification.
- How to inspect the generated repository and verify its evidence chain.
- How a dry-run migration template and model preflight differ from the demo.

## Before you start

| Requirement | Why |
|---|---|
| TOKN on `PATH` | Commands were verified with v0.3.141; check `tokn --help-all` for your build and the [download guide](../../README.md#1-download) |
| Git | Used by the demo's generated repository |
| PowerShell or Bash | Creates an isolated scratch workspace |
| Python 3 | Only for the optional receipt checker |
| Model, key, network | Not needed for the demo |

The root `.env.example` is reference-only. Do not source it or put real values
in it. All generated files belong in a fresh scratch folder, never this checkout.

## 1. Run the model-free demo

**PowerShell**

```powershell
$EX = (Get-Location).Path
$WORK = Join-Path $env:TEMP ("factory-evidence-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $WORK | Out-Null
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
Set-Location $WORK
tokn factory demo --dir demo
```

**Bash**

```bash
EX="$PWD"
WORK="${TMPDIR:-$HOME}/factory-evidence-$$"
mkdir "$WORK"
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
cd "$WORK"
tokn factory demo --dir demo
```

The demo creates its repository under `demo/repo`. Inspect its JSON status and
verify the evidence chain.

**PowerShell**

```powershell
tokn factory status --repo-root demo\repo --json
tokn factory verify --repo-root demo\repo --json
```

**Bash**

```bash
tokn factory status --repo-root demo/repo --json
tokn factory verify --repo-root demo/repo --json
```

To run the optional checker, first copy it from `$EX` into the scratch folder:

```powershell
Copy-Item "$EX\check-receipt.py" .
python --version
python check-receipt.py demo\repo
```

```bash
cp "$EX/check-receipt.py" .
python --version
python check-receipt.py demo/repo
```

## 2. Explore the blank-project and model-binding paths

In a separate empty scratch directory, `tokn factory init --kind migration
--dry-run` prints a template without creating a configured project. Run
`tokn factory models --help` to see the preflight options. To preflight the
demo's generated bindings, run this from `demo/repo`.

**PowerShell**

```powershell
Set-Location demo\repo
tokn factory models --preflight --air-gap --json
```

**Bash**

```bash
cd demo/repo
tokn factory models --preflight --air-gap --json
```

This is a static/local preflight; an air-gap refusal is expected for a spec
that names remote role bindings. Do not approve or apply any changes as part
of this tour.

## 3. Checkpoints, signed keys, enterprise spec validation & cleanup

These checks are completely offline and need no API keys. Return to the
scratch folder before continuing.

### 3a. Write and verify a hash-anchored snapshot

**PowerShell**

```powershell
Set-Location $WORK
tokn factory snapshot --repo-root demo/repo --json
tokn factory snapshot --repo-root demo/repo --status --json
tokn factory verify --repo-root demo/repo --json
```

**Bash**

```bash
cd "$WORK"
tokn factory snapshot --repo-root demo/repo --json
tokn factory snapshot --repo-root demo/repo --status --json
tokn factory verify --repo-root demo/repo --json
```

The snapshot is anchored to the event log's sequence, hash, and byte offset.
Verification should report `snapshot_seq` and `snapshot_valid: true`.
Future startup can replay only events appended after the checkpoint, while
the anchor also detects event-log truncation.

### 3b. Generate an Ed25519 principal keypair

**PowerShell**

```powershell
tokn factory keys gen --actor alice --out-dir keys
```

**Bash**

```bash
tokn factory keys gen --actor alice --out-dir keys
```

Replace the example public key under `approver_keys` in
`enterprise-factory.yaml` with the generated `alice` public key. Keep the
private key out of source control. When approving or steering a running
daemon with signed commands, point `TOKN_FACTORY_SIGNING_KEY` at the private
key:

```powershell
$env:TOKN_FACTORY_SIGNING_KEY = (Resolve-Path "keys\alice.key").Path
```

```bash
export TOKN_FACTORY_SIGNING_KEY="$PWD/keys/alice.key"
```

Inspect a completed signed-command receipt with
`tokn factory keys receipt <command-id>`.

### 3c. Validate and preflight the enterprise sample spec

Copy the three sample files into the scratch folder, then validate the
declarative spec and preflight its bindings.

**PowerShell**

```powershell
Copy-Item "$EX\enterprise-factory.yaml" .
Copy-Item "$EX\sample-pr-reviews.jsonl" .
Copy-Item "$EX\sample-alerts.jsonl" .
tokn factory validate --spec enterprise-factory.yaml --json
tokn factory models --spec enterprise-factory.yaml --preflight --json
```

**Bash**

```bash
cp "$EX/enterprise-factory.yaml" .
cp "$EX/sample-pr-reviews.jsonl" .
cp "$EX/sample-alerts.jsonl" .
tokn factory validate --spec enterprise-factory.yaml --json
tokn factory models --spec enterprise-factory.yaml --preflight --json
```

Validation checks the schema, referenced paths, domain plug and invariants,
routing, and role rules. Preflight checks local model bindings,
quality-escalation tiers, container sandbox availability, and the configured
gate and environment command executables. An error for Ollama or
Docker/Podman is expected when that local runtime is not running.

### 3d. Reclaim completed worktrees

**PowerShell**

```powershell
tokn factory gc --repo-root demo/repo --json
```

**Bash**

```bash
tokn factory gc --repo-root demo/repo --json
```

Garbage collection removes worktrees and scratch state only for terminal
items; active work is preserved. For an environment configured with
`rollback_command`, use
`tokn factory rollback <item-id> --env <env> --reason "..."` to record and run
an explicit rollback.

## What you should see

**Observed** with TOKN v0.3.141 on Windows in a fresh scratch workspace:

- The demo completed `13/13` steps. Status showed one `DONE` item, no pending
  gates, and both `dev` and `prod` deliveries as `applied`, active, and
  reconciled.
- The pre-snapshot `factory verify` result had `ok: true`, `chain_valid: true`,
  `blobs_valid: true`, `mode_consistent: true`, and `semantics_valid: true`
  across 80 events.
- The optional checker printed `Python 3.14.10` and
  `PASS factory evidence verified (80 events)`.
- Snapshot creation and status both returned `valid: true`; the verified run
  then reported `snapshot_seq: 80` and `snapshot_valid: true`.
- Key generation completed and created `keys/alice.key` and `keys/alice.pub`;
  the printed public key is ready to place in `approver_keys`.
- Enterprise validation returned `"valid": true` with `"findings": []` and no
  errors.
- Enterprise model preflight returned `"ok": false` on the verification
  machine with nine problems because Ollama was not running and neither
  Docker nor Podman was available. It listed the seven role bindings as
  unavailable, reported `7/7` configured test/release commands resolved
  (`python --version` and `git --version`), both local decision seams as
  healthy, and `sandbox.ok: false`. This infrastructure result is expected
  on a machine without those local runtimes; validation itself still passed.
- Garbage collection removed the completed demo item and skipped none.

IDs, timestamps, paths, digests, event counts after checkpointing, key bytes,
and container/model availability vary by run.

`expected/receipt-summary.json` is a compact, curated summary of the observed
result, not a captured runtime log. `expected/reference-receipt.json` records
the input digest scope, checker, status, and limitations.

## Troubleshooting

| Symptom | Action |
|---|---|
| `--dir` is not empty | Choose a new scratch path; do not overwrite existing work |
| Git is unavailable | Install Git, reopen the shell, and retry |
| No factory spec found | Run status/verify from `demo/repo`, not its parent |
| Preflight rejects a role | Expected in air-gap mode when the generated binding is remote |

## Cleanup

Remove only the scratch directory you created after inspecting it:

```powershell
Set-Location $HOME
Remove-Item -LiteralPath $WORK -Recurse
```

```bash
cd "$HOME"
rm -rf -- "$WORK"
```

## Try it

Read `challenge.md`, then explain which observed receipt proves that delivery
was reconciled rather than merely requested. Do not treat a successful demo
as evidence about a real deployment.
