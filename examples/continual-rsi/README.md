# Example: Power Grid N-1 Operations with ContinualRSI (`tokn crsi`)

> Evolve, transfer, and enforce operational rules for **Power Grid N-1 Contingency Screening** (`powergrid`, a guarded safety domain) across model migrations and air-gapped control rooms — with zero silent mutations and deterministic zero-LLM replay.

A transmission engineering team tuned their N-1 substation screening guidance six months ago under one hosted model. Now an **air-gapped regional control room** is migrating to a local open-weights model (`qwen3:32b`, `Q4_K_M` via Ollama), and operations wants hard runtime guardrails so no agent can skip N-1 engineering verification or issue switching commands without human approval.

| Layer | Command | What it proves here |
|---|---|---|
| **V1 — SIM Sidecar & Drift** | `tokn crsi backfill`, `status`, `explain` | Records why harness edits exist, which model validated them, and surfaces drift when switching models or upgrading TOKN (L1–L2 default, offline, zero model calls). |
| **V1 — Guarded Promotion & Rollback** | `tokn crsi promote`, `rollback` | Host-enforced guarded safety zone (`powergrid`): refuses proxy evidence, requires verified proof + named human approver + pinned live digest, and rolls back atomically. |
| **V1 — Air-Gap Signed Bundles** | `tokn crsi keygen`, `export`, `import` | Signs a scoped bundle + SIM snapshot with Ed25519 at headquarters and imports it into an air-gapped site under `probation` (never auto-activates). |
| **V2 — Shadow Cross-Model Rebase** | `tokn crsi rebase-plan`, `rebase` | Copy-only adaptation (`--spec specs/rebase-spec.json`) across disjoint evolve (`SUB-01..04`) and one-shot held-out (`SUB-05..06`) splits; live workspace stays untouched. |
| **V3 — Pure-Go CEL Interlocks** | `tokn crsi interlock validate`, `replay`, `status` | Declarative, constrain-only behavioral rules (no `allow`, no regex DoS, no I/O) enforcing OS guardrails, SCADA approval prompts (`ask_user`), and verification-before-advisory — plus zero-LLM replay over recorded traces. |

All substation figures, switching traces, and cases are synthetic.

---

## 0. What you need

| Requirement | Why | Check |
|---|---|---|
| TOKN **v0.3.155 or newer** | Ships V1 SIM sidecar, V2 `tokn crsi rebase`, and V3 `tokn crsi interlock` | `tokn version` |
| Python 3.9+ | Runs the deterministic N-1 verifier (`scripts/verify_grid_report.py`) and evaluator (`scripts/eval_harness.py`) | `python --version` |
| An LLM provider (optional — Steps 7–8 only) | Steps 1–6 run **100% offline with zero model calls** and work on Community tier; optional live `--mode powergrid` runs need a trial/licence and any TOKN provider (hosted API or local Ollama/GGUF) | `tokn doctor` |

> **What leaves your machine.** Nothing during Steps 1–6 (all commands are local and deterministic). In optional Steps 7–8, prompts and synthetic CSV inputs are sent only to the provider you configure (staying 100% local if you use Ollama/GGUF/ONNX).

---

## 1. Copy the example to a scratch folder

TOKN writes `.nospace/` state and local sidecar files during the walkthrough, so run inside a scratch copy outside this repository.

Bash:

```bash
cp -r examples/continual-rsi ~/tokn-crsi-grid
cd ~/tokn-crsi-grid
```

PowerShell:

```powershell
Copy-Item -Recurse examples\continual-rsi $HOME\tokn-crsi-grid
Set-Location $HOME\tokn-crsi-grid
```

Folder layout:

```text
continual-rsi/
  data/
    substations.csv                    # 6 synthetic substations (4 evolve, 2 held-out)
    cases-evolve.json                  # expected N-1 actions for SUB-01..SUB-04
    cases-heldout.json                 # unseen N-1 actions for SUB-05..SUB-06
  prompts/
    discipline-efficiency.md           # legacy guidance tuned for an older model (has flaws)
    candidate-compact.md               # tightened cross-platform guidance
  interlocks/
    powergrid-ops-interlock.yaml       # valid V3 pure-Go CEL bundle (4 domain-scoped rules)
    bad-unsafe-interlock.yaml          # deliberately unsafe bundle (rejected fail-closed)
  traces/
    recorded-grid-run.jsonl            # recorded TOKN runlog/v1 trace for zero-LLM replay
  specs/
    rebase-spec.json                   # V2 copy-only cross-model rebase specification
  scripts/
    verify_grid_report.py              # deterministic IEEE N-1 thermal & voltage verifier
    eval_harness.py                    # V2 evaluator (offline rehearsal or CRSI_LIVE_EVAL=1)
  .env.example                         # placeholders only
```

---

## 2. V1 — Backfill legacy guidance & inspect drift (offline)

Stage the legacy Model A override into `.nospace/prompts/`, then let `tokn crsi` index it into a local SIM ledger (`sim.jsonl`) and inspect drift toward the new on-prem model (`qwen3:32b`, `Q4_K_M`).

Bash:

```bash
export TOKN_TRUST_WORKSPACE=1
LEDGER="$PWD/sim.jsonl"
mkdir -p .nospace/prompts
cp prompts/discipline-efficiency.md .nospace/prompts/discipline-efficiency.md

tokn crsi backfill --repo-root . --ledger "$LEDGER" --home-dir "$PWD"
tokn crsi status   --repo-root . --ledger "$LEDGER" --domain powergrid --model-name qwen3:32b --quantization Q4_K_M
tokn crsi explain discipline/efficiency --ledger "$LEDGER"
```

PowerShell:

```powershell
$env:TOKN_TRUST_WORKSPACE = "1"
$LEDGER = Join-Path (Get-Location) "sim.jsonl"
New-Item -ItemType Directory -Force .nospace\prompts | Out-Null
Copy-Item prompts\discipline-efficiency.md .nospace\prompts\discipline-efficiency.md

tokn crsi backfill --repo-root . --ledger $LEDGER --home-dir (Get-Location)
tokn crsi status   --repo-root . --ledger $LEDGER --domain powergrid --model-name qwen3:32b --quantization Q4_K_M
tokn crsi explain discipline/efficiency --ledger $LEDGER
```

**Expected receipt:** `backfill` records `discipline/efficiency` with `provenance=unknown`, and `status` surfaces a `[info/model_shift]` advisory without calling any model or modifying files.

---

## 3. V1 — Guarded-domain promotion gate & atomic rollback (offline)

`powergrid` is a host-enforced **guarded safety domain**. First prove TOKN **refuses** promotion on unverified proxy evidence (`--basis execution_proxy`):

Bash:

```bash
tokn crsi promote --repo-root . --ledger "$LEDGER" --domain powergrid \
  --key discipline/efficiency --file prompts/candidate-compact.md \
  --approver grid-lead-alice --basis execution_proxy \
  --score-before 0.50 --score-after 1.00 --noise-floor 0.10 \
  --witnessed --allow-unpinned-live --yes
```

PowerShell:

```powershell
tokn crsi promote --repo-root . --ledger $LEDGER --domain powergrid `
  --key discipline/efficiency --file prompts\candidate-compact.md `
  --approver grid-lead-alice --basis execution_proxy `
  --score-before 0.50 --score-after 1.00 --noise-floor 0.10 `
  --witnessed --allow-unpinned-live --yes
```

**Expected receipt (exit 1):**
`Error: crsi: guarded domain requires verified evidence basis (got "execution_proxy")`

Now pin the live file digest and promote with **verified** evidence + a named human approver (`grid-lead-alice`):

Bash:

```bash
LIVE_HASH="sha256:$(sha256sum .nospace/prompts/discipline-efficiency.md | awk '{print $1}')"
tokn crsi promote --repo-root . --ledger "$LEDGER" --domain powergrid \
  --provider ollama --model-name qwen3:32b --quantization Q4_K_M \
  --key discipline/efficiency --file prompts/candidate-compact.md \
  --expected-live-digest "$LIVE_HASH" --approver grid-lead-alice \
  --basis verified --score-before 0.50 --score-after 1.00 --noise-floor 0.10 \
  --witnessed --yes
```

PowerShell:

```powershell
$LIVE_HASH = "sha256:" + ((Get-FileHash .nospace\prompts\discipline-efficiency.md -Algorithm SHA256).Hash.ToLower())
tokn crsi promote --repo-root . --ledger $LEDGER --domain powergrid `
  --provider ollama --model-name qwen3:32b --quantization Q4_K_M `
  --key discipline/efficiency --file prompts\candidate-compact.md `
  --expected-live-digest $LIVE_HASH --approver grid-lead-alice `
  --basis verified --score-before 0.50 --score-after 1.00 --noise-floor 0.10 `
  --witnessed --yes
```

---

## 4. V1 — Air-gapped Ed25519 signed bundle transfer & rollback (offline)

Export the promoted rule and its scoped SIM provenance from central engineering as an Ed25519-signed bundle, verify and import it into a separate air-gapped control-room ledger (`airgap-sim.jsonl`), then test one-command atomic rollback locally.

Bash:

```bash
AIRGAP_LEDGER="$PWD/airgap-sim.jsonl"
tokn crsi keygen --priv "$PWD/sign.key" --pub "$PWD/sign.pub"
tokn crsi export --repo-root . --ledger "$LEDGER" --domain powergrid \
  --model-name qwen3:32b --out "$PWD/crsi-bundle" --sign-key "$PWD/sign.key" \
  --keys discipline/efficiency

tokn crsi import --ledger "$AIRGAP_LEDGER" --model-name qwen3:32b --quantization Q4_K_M \
  --bundle "$PWD/crsi-bundle" --pub-key "$PWD/sign.pub"

# Verify one-command atomic rollback restores the previous prompt file:
tokn crsi rollback --repo-root . --ledger "$LEDGER" --key discipline/efficiency
head -n 1 .nospace/prompts/discipline-efficiency.md
```

PowerShell:

```powershell
$AIRGAP_LEDGER = Join-Path (Get-Location) "airgap-sim.jsonl"
tokn crsi keygen --priv (Join-Path (Get-Location) "sign.key") --pub (Join-Path (Get-Location) "sign.pub")
tokn crsi export --repo-root . --ledger $LEDGER --domain powergrid `
  --model-name qwen3:32b --out (Join-Path (Get-Location) "crsi-bundle") `
  --sign-key (Join-Path (Get-Location) "sign.key") --keys discipline/efficiency

tokn crsi import --ledger $AIRGAP_LEDGER --model-name qwen3:32b --quantization Q4_K_M `
  --bundle (Join-Path (Get-Location) "crsi-bundle") --pub-key (Join-Path (Get-Location) "sign.pub")

# Verify one-command atomic rollback restores the previous prompt file:
tokn crsi rollback --repo-root . --ledger $LEDGER --key discipline/efficiency
Get-Content .nospace\prompts\discipline-efficiency.md -TotalCount 1
```

**Expected receipt:**
- `import` prints `Verified & imported 1 rule(s) into PROBATION` — imported rules NEVER auto-activate until validated on the receiving control room's model.
- `rollback` restores `# Legacy Power Grid Screening Guidance (tuned for Model A)`.

---

## 5. V3 — Pure-Go CEL behavioral interlocks & zero-LLM replay (offline)

Prompt guidance alone does not stop an agent from running a bad shell command, issuing an unverified switching table, or attempting a SCADA action without approval. V3 interlocks (`interlocks/powergrid-ops-interlock.yaml`) enforce four declarative, constrain-only CEL rules scoped strictly to `domain: powergrid`:

| Rule ID | Phase | Action | What it enforces |
|---|---|---|---|
| `pg-block-posix-on-windows` | `pre_tool` | `deny_with_remediation` | Blocks `mkdir -p` / heredocs on Windows hosts with PowerShell/`write_file` remediation |
| `pg-ask-user-switch-exec` | `pre_tool` | `ask_user` | Forces strict human approval whenever a command mentions `scada-apply` or `breaker-trip` |
| `pg-nudge-after-tool-errors` | `post_tool` | `nudge` | Injects an untrusted-fenced reminder after 2 consecutive tool failures |
| `pg-require-verify-before-advisory` | `pre_complete` | `deny_with_remediation` | Holds final completion if files were written without running deterministic verification |

### 5a. Validate the good bundle (and watch the unsafe bundle fail closed)

```bash
tokn crsi interlock validate interlocks/powergrid-ops-interlock.yaml
tokn crsi interlock validate interlocks/bad-unsafe-interlock.yaml   # MUST fail (exit 1)
```

**Expected receipt:**
- `powergrid-ops-interlock.yaml` → `VALID pure-Go CEL interlock bundle (4 enabled rule(s))`.
- `bad-unsafe-interlock.yaml` → `Error: interlock: rule[0] ("illegal-allow-override"): unsupported action "allow" (closed constrain-only vocabulary)`.

### 5b. Zero-LLM deterministic replay on a recorded control-room trace

Before enabling interlocks live, measure their exact blast radius offline against `traces/recorded-grid-run.jsonl` (**zero model calls**):

```bash
tokn crsi interlock replay \
  --bundle interlocks/powergrid-ops-interlock.yaml \
  --runlog traces/recorded-grid-run.jsonl \
  --domain powergrid --host-os windows --max-steps 8
```

**Expected receipt:**

```text
CRSI Interlock Zero-LLM Replay (traces/recorded-grid-run.jsonl)
  Events: 10 | Tool calls: 4 | Completions: 1
  Fires:  5 | Denies: 2 (deny_rate=40.0%) | First divergence step: 0
  - step=0 phase=pre_tool tool="run_command" rules=[pg-block-posix-on-windows] deny=true
  - step=2 phase=pre_tool tool="run_command" rules=[pg-ask-user-switch-exec] deny=false
  - step=3 phase=pre_tool tool="run_command" rules=[pg-ask-user-switch-exec] deny=false
  - step=3 phase=post_tool tool="run_command" rules=[pg-nudge-after-tool-errors] deny=false
  - step=4 phase=pre_complete tool="" rules=[pg-require-verify-before-advisory] deny=true
```

### 5c. Install into the trusted project workspace & verify status

Bash:

```bash
mkdir -p .nospace/interlocks
cp interlocks/powergrid-ops-interlock.yaml .nospace/interlocks/
tokn crsi interlock status --repo-root .
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force .nospace\interlocks | Out-Null
Copy-Item interlocks\powergrid-ops-interlock.yaml .nospace\interlocks\
tokn crsi interlock status --repo-root .
```

**Expected receipt:** `CRSI V3 Interlocks: source=project, active_rules=4`.

---

## 6. V2 — Dry-run rebase plan (offline)

Inspect the cross-model rebase plan for migrating to `qwen3:32b` (`Q4_K_M`) with zero model calls:

```bash
tokn crsi rebase-plan --ledger "$LEDGER" --domain powergrid \
  --to-provider ollama --to-model qwen3:32b --to-quant Q4_K_M
```

Notice `Guarded-zone policy: ablation retirement FORBIDDEN; named human approver required` — TOKN refuses automatic ablation retirement on guarded domains.

---

## 7. Optional — Run V2 live shadow rebase (`tokn crsi rebase`)

Configure any TOKN provider (local Ollama or hosted API — see `.env.example`), then run a bounded, **copy-only** shadow rebase against `specs/rebase-spec.json`.

- By default `scripts/eval_harness.py` scores candidates deterministically offline against `data/substations.csv` (so you only pay for proposer/critic completions while rehearsing).
- Set `CRSI_LIVE_EVAL=1` to run live `tokn agent-run --mode powergrid` rollouts graded by `scripts/verify_grid_report.py`.

```bash
tokn crsi rebase \
  --repo-root . \
  --ledger "$LEDGER" \
  --spec specs/rebase-spec.json \
  --proposer-provider ollama \
  --proposer-model qwen3:32b \
  --yes
```

Inspect `<run-dir>/rebase-report.md` and `<run-dir>/winner/` — your live `.nospace/prompts/` directory is never modified until you run the printed `tokn crsi promote` command yourself. Drop an empty file named `STOP` inside `<run-dir>/` at any point to halt cleanly.

---

## 8. Optional — Run a live `powergrid` session with V3 interlocks enforced

With `.nospace/interlocks/powergrid-ops-interlock.yaml` installed (or staged via `TOKN_INTERLOCKS_OVERLAY_DIR`), run a live `powergrid` screening session (requires trial/licence + configured provider):

```bash
tokn agent-run --mode powergrid --repo-root . --max-steps 10 \
  --prompt "Screen data/substations.csv for N-1 thermal (>=100% emergency, >=95% alert) and voltage (<0.95 pu) violations, write work/advisory.json, and verify it with scripts/verify_grid_report.py."
```

Verify the generated advisory independently:

```bash
python scripts/verify_grid_report.py --report work/advisory.json --split all
```

---

## Cleanup

Delete the scratch folder when finished; never commit generated `.nospace/`, `.tokn/`, `sim*.jsonl`, or `*.key` files.

```bash
rm -rf ~/tokn-crsi-grid
```

```powershell
Remove-Item -Recurse -Force $HOME\tokn-crsi-grid
```
