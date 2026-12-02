# FreeHand coding mode (`--mode freehand` / `/freehand`)

Run a frontier or open-weights coding model with TOKN's **FreeHand** community
mode — inspired by [Microsoft FreeHand](https://github.com/microsoft/FreeHand)
(MIT) and independently implemented on TOKN's guarded execution substrate.

Instead of a sprawling tool list and silent background compaction, FreeHand
gives the model:

1. **A ~200-word runtime prompt** (`mode/freehand`) stating working directory,
   OS, shell tool, and transcript path.
2. **One guarded shell tool (`run_command`)** — still governed by TOKN's
   protected task frame, approval policy, PreToolUse/PostToolUse hooks,
   redaction, and budget limits.
3. **Model-owned context control (`transcript.json`)** — the model may drop
   completed turns or summarize noisy outputs while TOKN enforces structural
   validation, protects call identities/arguments, spills >12 KiB outputs to
   `logs/`, and writes every decision to a hash-checked audit journal
   (`audit/context-edits.jsonl`).

## Before you start

| Requirement | Why |
|---|---|
| TOKN v0.3.143+ (`tokn` on `PATH`) | Community tier — no paid licence or trial required |
| Python 3.9+ | Zero third-party packages; runs the synthetic `ledger` fixture and verifier |
| Git | Initializes the isolated scratch repository |
| Model / API key | **Not needed** for Step 1 (`--profile offline`); required only for Step 2 (`--profile live`) |

`.env.example` contains placeholders only. Never commit real credentials or
`.nospace/` session artifacts.

## What's in the synthetic fixture

`fixture/` is a small stdlib Python invoice-pricing and settlement-reconciliation
package (`ledger/`) with **three planted bugs** and a **noisy replay-audit
failure** (>18 KiB stdout):

1. `ledger/pricing.py` — applies `tax_rate` before subtracting a pre-tax
   `coupon_amount` (returns `$90.00` instead of `$88.00` on a `$100` invoice
   with a `$20` coupon and 10% tax).
2. `ledger/pricing.py` — clamps negative credit-memo totals to `$0.00` even
   when `allow_credit=True`.
3. `ledger/reconcile.py` — overwrites the first-seen transaction on webhook
   replays instead of preserving first-write-wins idempotency, triggering a
   220-event audit dump (>18 KiB) that naturally exercises FreeHand's >12 KiB
   redacted spill log.

---

## 1. Worked walkthrough (offline, zero API cost)

Run the self-contained deterministic harness. It copies `fixture/` to a fresh
scratch folder, starts a loopback mock OpenAI server, and executes the real
`tokn agent-run --mode freehand` binary end-to-end:

**PowerShell**

```powershell
python run.py --profile offline --work-dir "$env:TEMP\freehand-demo"
```

**Bash**

```bash
python3 run.py --profile offline --work-dir "${TMPDIR:-/tmp}/freehand-demo"
```

What you will see verified automatically:

- **Single-tool contract:** TOKN advertises only `run_command` and sends the
  concise `mode/freehand` system prompt.
- **>12 KiB redacted spill:** Turn 1's verbose replay failure spills to
  `.nospace/freehand/<session>/logs/step-1-*.log`, keeping a head/tail preview
  and path inline.
- **Tamper rejection + audit:** Turn 2 deliberately tries to rewrite a
  `tool_call_id` inside `transcript.json`; TOKN rejects it, restores the valid
  projection, notifies the model, and logs `event=rejected` with SHA-256
  digests to `audit/context-edits.jsonl`.
- **Validated context edit:** Turn 3 fixes all three bugs and cleanly
  summarizes Turn 1's bulky output while preserving indices, roles, and call
  identities; TOKN adopts the edit and logs `event=adopted` with reduced token
  count.
- **Host-verifier boundary:** `--mode freehand --verify-after-edit` is
  explicitly refused (pointing you to `--mode lean` for host-attested checks).
- **Independent test verification:** `verify.py` runs `unittest` independently
  and inspects the FreeHand session artifacts.

Inspect the generated session directory yourself:

**PowerShell**

```powershell
python verify.py "$env:TEMP\freehand-demo" --require-spill --require-adopted-edit --require-rejected-edit
Get-Content (Get-ChildItem "$env:TEMP\freehand-demo\.nospace\freehand\*\audit\context-edits.jsonl")
```

**Bash**

```bash
python3 verify.py "${TMPDIR:-/tmp}/freehand-demo" --require-spill --require-adopted-edit --require-rejected-edit
cat "${TMPDIR:-/tmp}/freehand-demo"/.nospace/freehand/*/audit/context-edits.jsonl
```

---

## 2. Guided live run (hosted, AWS Bedrock Ergo, or air-gapped Ollama)

Use any provider TOKN supports — FreeHand works with native tool calling and
text-only JSON tool requests alike.

### Option A — AWS Bedrock with Amazon-FMR/Ergo (1M-context open-weights MoE)

```powershell
$env:NOSPACE_MODEL_PROVIDER = "bedrock"
$env:NOSPACE_MODEL_NAME = "global.amazon.ergo-1.0"
$env:AWS_REGION = "us-west-2"
$env:AWS_BEARER_TOKEN_BEDROCK = "<your-bedrock-bearer-token>"
python run.py --profile live --work-dir "$env:TEMP\freehand-ergo"
```

### Option B — OpenAI or Anthropic

```bash
export OPENAI_API_KEY="<your-key>"
python3 run.py --profile live --provider openai --model gpt-5.4 --work-dir "${TMPDIR:-/tmp}/freehand-live"
```

### Option C — Air-gapped local Ollama

```bash
python3 run.py --profile live --provider ollama --model qwen2.5-coder:32b --air-gap --work-dir "${TMPDIR:-/tmp}/freehand-local"
```

---

## 3. Problem-only interactive REPL (`/freehand`)

Copy `fixture/` to a scratch folder, start TOKN's REPL, switch to FreeHand with
`/freehand`, and solve the task interactively:

```bash
cp -r fixture "${TMPDIR:-/tmp}/freehand-repl"
cd "${TMPDIR:-/tmp}/freehand-repl"
tokn agent-repl --mode freehand
```

Inside the REPL, you can also inspect TOKN's built-in open-weights & Bedrock
catalog with `/models catalog ergo` or switch into FreeHand from any session
with `/freehand`. When finished, verify independently:

```bash
python3 /path/to/freehand-coding/verify.py "${TMPDIR:-/tmp}/freehand-repl"
```

## Cleanup

Delete the temporary scratch directory when you are done:

```powershell
Remove-Item -Recurse -Force "$env:TEMP\freehand-demo"
```
