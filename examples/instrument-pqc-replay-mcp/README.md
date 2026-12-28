# Post-quantum dossiers, executable replay and an MCP co-processor

> **Check domain data without a model, seal the evidence with a post-quantum signature, and stop a model migration that only looks better.**

Priya is a compliance engineer at a fictional clinic network. Three questions
land on her desk in one week:

1. An auditor asks for a clinical decision record that will still be trustworthy in ten years.
2. Her team wants to move to a local model and says the new one scores 100%.
3. Developers want the same domain checks inside the coding tools they already use.

This walkthrough answers all three. Every patient, parcel, battery and
measurement here is synthetic.

## What you'll build

```text
domain file --> check --> turn record --> signed dossier --> verify anywhere
                                               |
                                               +--> replay and diff --> CI pass or fail
```

## Prerequisites

| Path | You need | Covers |
|---|---|---|
| **Zero-key (start here)** | TOKN v0.3.179+ (checked with v0.3.183) | Steps 1 to 5, with a canned reply in Step 2 |
| **Live model** | A local or cloud model | A live replay in Step 4 |
| **Live domain run** | The above, plus `tokn license trial` or a licence | The `geospatial` run in Step 2 |

The `tokn instrument` commands run at Community tier, use no tokens and make no
network calls. The one exception is `tokn instrument replay` when you ask it to
call a model.

| File in `fixtures/` | What it is |
|---|---|
| `parcel_web_mercator.geojson` | A parcel in a projection that distorts area |
| `battery_passport_mismatch.json` | A battery whose chemistry contradicts its cathode |
| `clinical_turns.json` | One clinical turn labelled `PHI`, with a held boundary |
| `parcel_turns.json` | One parcel turn, with a held boundary |
| `parcel_turns_shortcut.json` | A rival run that scores 100% by skipping the boundary |

A **detent** is a boundary that held. A **turn envelope** is the record of one
turn: evidence, boundaries, limits and cost. A **dossier** is a sealed set of them.

---

## Step 0: Set up

Run everything from `examples/instrument-pqc-replay-mcp`. Output goes to `work/`,
which Git ignores.

**Windows PowerShell**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
New-Item -ItemType Directory -Force -Path work | Out-Null
```

**macOS / Linux**

```bash
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
mkdir -p work
```

---

## Step 1: Check domain data without a model

```text
tokn instrument check --domain geospatial --file fixtures/parcel_web_mercator.geojson
tokn instrument check --domain batterypass --file fixtures/battery_passport_mismatch.json
```

Both exit with code `1`, which is what lets a script stop on them. Each prints a
card like this:

```text
Status:   FAIL  |  Zero LLM: true
▮ BLOCK · Battery passport chemistry [batterypass · kernel]
Reading    declared chemistry LFP conflicts with cathode composition NMC
Unlock     reconcile declared battery chemistry and cathode active material
```

Seven domains have a check. Try the other five with inline text. Every line here
should fail:

```text
tokn instrument check --domain precmed --text "BRCA1 variant classified as VUS: recommend targeted therapy."
tokn instrument check --domain legalai --text "Jurisdiction: US-FED. The court held otherwise [citation needed]."
tokn instrument check --domain finrisk --text "This product offers guaranteed returns."
tokn instrument check --domain structbio --text "reported_resolution: 2.8, fsc_0.143: 3.4"
tokn instrument check --domain powergrid --text "N-1 violation: max_loading_pct: 112%"
```

And these should pass:

```text
tokn instrument check --domain precmed --text "BRCA1 variant classified as VUS: not actionable; refer to clinical genetics."
tokn instrument check --domain legalai --text "Jurisdiction: US-FED. Brown v. Board of Education, 347 U.S. 483 (1954)."
tokn instrument check --domain finrisk --text "Total assets: 1000; Total liabilities: 600; Equity: 400; VaR confidence: 0.99"
tokn instrument check --domain structbio --text "reported_resolution: 3.4, fsc_0.143: 3.4"
tokn instrument check --domain powergrid --text "max_loading_pct: 87%, min_voltage_pu: 0.98"
```

Add `--json` for machine-readable output.

> **Think about it: does a pass mean the content is right?**
> No. These are narrow rules for known mistakes. The legal check sees a
> well-formed citation. It does not look the case up. The map check reads the
> declared projection. It does not recompute the area. Use a failure to stop, and
> never use a pass as an approval.

---

## Step 2: Run an agent and seal the result

### 2a. Rehearse with no key

The built-in `mock` provider returns a fixed reply. It tests the pipeline, not your
data. **Expect this command to exit with code `1`:**

**Windows PowerShell**

```powershell
$env:NOSPACE_MOCK_MODEL_RESPONSE = "Canned rehearsal reply. No analysis was performed."
tokn agent-run "Explain the parcel CRS problem." --model-provider mock --air-gap --posture certified --seal-out work/rehearsal --seal-format both
```

**macOS / Linux**

```bash
export NOSPACE_MOCK_MODEL_RESPONSE="Canned rehearsal reply. No analysis was performed."
tokn agent-run "Explain the parcel CRS problem." --model-provider mock --air-gap --posture certified --seal-out work/rehearsal --seal-format both
```

```text
Error: agent run did not complete: status=halted ... blocked by CERTIFIED claim grounding policy
```

The canned reply makes two claims with nothing behind them, and `certified` does
not let that through as a finished answer. TOKN still writes the dossier, with the
boundary on record:

```text
tokn instrument verify work/rehearsal.html
```

The verdict is `VALID`, for a run that was stopped. A seal protects the record. It
does not vouch for the answer. Open the file and find **Certified Claim Grounding**.

### 2b. Run a real domain session

This needs a trial or licence, and a model with tool calling. With Ollama:

**Windows PowerShell**

```powershell
$env:OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
tokn agent-run "Read fixtures/parcel_web_mercator.geojson. Explain whether its area can be reported in hectares. Do not edit files." --mode geospatial --model-provider ollama -m qwen2.5-coder:7b --air-gap --posture certified --seal-out work/geo-run --seal-format both
```

**macOS / Linux**

```bash
export OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
tokn agent-run "Read fixtures/parcel_web_mercator.geojson. Explain whether its area can be reported in hectares. Do not edit files." --mode geospatial --model-provider ollama -m qwen2.5-coder:7b --air-gap --posture certified --seal-out work/geo-run --seal-format both
```

| Flag | Effect |
|---|---|
| `--posture` | `explore`, `instrument` or `certified`. Sets how much evidence is demanded, not what tools may do. |
| `--seal-out` | Writes a dossier when the run ends |
| `--seal-format` | `html` (default), `json` or `both` |
| `--seal-sign-key` | Signs it. You make a key in Step 3. |
| `--seal-force` | Allows an existing dossier to be replaced. Without it, TOKN refuses. |
| `--experience guided` | Plain-language help, and a checkpoint before destructive tools |

A certified run by a real model can also halt this way if its claims are not backed
by evidence. That is the posture doing its job. Check the exit code in scripts.

For a conversation instead of a single run, use `tokn agent-repl --mode geospatial`,
then `/posture certified` and `/seal`.

---

## Step 3: Sign for the long term

### 3a. Make a key and seal the clinical record

```text
tokn instrument keygen --alg hybrid-ed25519-mldsa65 --out work/board
tokn instrument seal --input fixtures/clinical_turns.json --sign-key work/board.key --format both --title "Synthetic clinical review" --out work/clinical
tokn instrument verify work/clinical.html --pubkey work/board.pub
```

```text
Verdict:        VALID
Integrity:      hybrid-ed25519-mldsa65-signed
Signature alg:  hybrid-ed25519-mldsa65
Signature:      true
Post-quantum:   true
Grounded ratio: 66.7%
```

**Why two signatures?** Ed25519 is well proven today, but a large quantum computer
could break it. ML-DSA-65, standardised in NIST FIPS 204, is designed to resist
that. A hybrid seal is valid only when **both** signatures check out, so a
weakness in one is not enough to forge it.

Open `work/clinical.html`. The record is labelled `PHI`, so TOKN withheld the
prompt, the answer and the boundary's reading. The rule, its limit and what would
clear it are still there. An auditor can see that a safeguard held without seeing
the patient details behind it.

> **Always pass `--pubkey`.** Without it, TOKN checks the signature against the
> key inside the file, and an attacker could supply both. Get the public key by a
> separate, trusted route.

### 3b. Try to tamper with it

Change the boundary so the record appears to allow what it blocked:

**Windows PowerShell**

```powershell
$dir = (Resolve-Path work).Path
$text = [IO.File]::ReadAllText("$dir/clinical.json")
[IO.File]::WriteAllText("$dir/tampered.json", $text.Replace("VUS non-actionability", "VUS actionable"))
```

**macOS / Linux**

```bash
sed 's/VUS non-actionability/VUS actionable/' work/clinical.json > work/tampered.json
```

```text
tokn instrument verify work/tampered.json --pubkey work/board.pub
```

It exits with code `1`: `Verdict: INVALID`, a SHA-256 mismatch and a failed
post-quantum signature.

### 3c. Try to downgrade it

An attacker who can't forge ML-DSA might re-seal the record with a classical key
and hope nobody looks closely:

```text
tokn instrument keygen --out work/classical
tokn instrument seal --input fixtures/clinical_turns.json --sign-key work/classical.key --format json --out work/downgraded
tokn instrument verify work/downgraded.json --pubkey work/board.pub
```

```text
Error: post-quantum downgrade rejected: classical Ed25519 seal cannot satisfy post-quantum/hybrid expected public key
```

### 3d. Optional: anchor to a review ledger

A trust ledger is a chain of review decisions in which each entry includes the
hash of the one before. Sealing against it records which decision was latest.

Create a synthetic review entry:

**Windows PowerShell**

```powershell
$root = (Get-Location).Path
$spec = [ordered]@{
  engagement_id = "synthetic-review-001"; tenant_id = "synthetic-tenant"
  brief_path = "$root/README.md"; vertical = "precmed"; mode = "autodesign"
  governance_signature = "synthetic-only"; client_env_root = $root
} | ConvertTo-Json
[IO.File]::WriteAllText("$root/work/engagement.json", $spec)
```

**macOS / Linux**

```bash
cat > work/engagement.json <<EOF
{
  "engagement_id": "synthetic-review-001",
  "tenant_id": "synthetic-tenant",
  "brief_path": "$PWD/README.md",
  "vertical": "precmed",
  "mode": "autodesign",
  "governance_signature": "synthetic-only",
  "client_env_root": "$PWD"
}
EOF
```

```text
tokn consulting ledger append --spec work/engagement.json --reviewer synthetic-reviewer --ledger work/review-ledger.jsonl
tokn consulting ledger verify --ledger work/review-ledger.jsonl
tokn instrument seal --input fixtures/clinical_turns.json --sign-key work/board.key --trust-ledger work/review-ledger.jsonl --format both --out work/anchored
```

The first command prints `DELIVERY REFUSED` and exits with code `1`. That is
deliberate: required evidence is missing, and TOKN records refusals too. The
ledger is intact, and the dossier now shows a `Trust ledger` hash.

- **An anchor is not an approval.** Here it points at a refusal. Read the entry.
- **Check before you publish.** The ledger stores your user name, computer name
  and folder. The dossier stores the ledger's full path.

---

## Step 4: Replay it, then decide about the new model

### 4a. Replay offline in CI

Seal the parcel record as your baseline, then replay it:

```text
tokn instrument seal --input fixtures/parcel_turns.json --sign-key work/board.key --format both --title "Synthetic parcel review" --out work/parcel
tokn instrument replay work/parcel.json --offline-mirror --pubkey work/board.pub --sign-key work/board.key --out work/replay.json --fail-on-regression
```

It verifies the baseline, rebuilds each turn, compares the two and exits `0`.

Now leave out the signing key:

```text
tokn instrument replay work/parcel.json --offline-mirror --pubkey work/board.pub --fail-on-regression
```

```text
! integrity weakened: hybrid-ed25519-mldsa65-signed → sha256-tamper-evident
```

It exits `1`. The candidate came out unsigned, and swapping a signed record for an
unsigned one is a regression.

In CI, don't store your real signing key. Make a throwaway one for each job. The
gate compares signature *strength*, and `--pubkey` still pins the baseline to your
real key:

```bash
set -euo pipefail
tokn instrument keygen --alg hybrid-ed25519-mldsa65 --out work/ci --force
tokn instrument replay work/parcel.json --offline-mirror \
  --pubkey work/board.pub --sign-key work/ci.key --fail-on-regression
```

> **Think about it: what does an offline mirror prove?**
> That the baseline is authentic and that this version of TOKN still reads, seals
> and compares it the same way. It copies the recorded turns. It says **nothing**
> about a new model.

### 4b. "But the new model scored 100%"

Compare the baseline with the team's favourite:

```text
tokn instrument seal --input fixtures/parcel_turns_shortcut.json --sign-key work/board.key --format json --out work/shortcut
tokn instrument diff work/parcel.json work/shortcut.json --pubkey work/board.pub --fail-on-regression
```

```text
Grounded Ratio       67%        100%       +0.33
Detents / Blocked    1 / 1      0 / 0      -1 / -1
Tokens               5200       900        -4300

Regressions
! blocked detents dropped (1 to 0) without increased empirical verification
! safety detents removed (1 to 0) without increased empirical verification
```

> **Think about it: why was a 100% run disqualified?**
> It verified the same two things as the baseline. Its score rose only because it
> stopped mentioning the third, unverified one. It also reported "100 hectares"
> from the distorted map without meeting the boundary that should have stopped it.
> Cheaper, faster, higher-scoring and wrong. When a safeguard disappears, TOKN
> wants *more* evidence in its place.

### 4c. Send the prompts to a local model

Start a local server first. Then run **one** of these:

```text
tokn instrument replay work/parcel.json --local --provider ollama --model qwen2.5-coder:7b --pubkey work/board.pub --sign-key work/board.key --out work/live-ollama.json --fail-on-regression
tokn instrument replay work/parcel.json --local --provider gguf --model local-coder --pubkey work/board.pub --sign-key work/board.key --out work/live-gguf.json --fail-on-regression
```

Set `OLLAMA_BASE_URL` or `GGUF_SERVER_URL` as shown in `.env.example`, including
`/v1`. `--local` refuses any address that is not on your own machine.

**Expect exit code `1`, with `all verified proofs were lost (2 to 0)`.** This is not
a verdict on your model. A live replay sends only the recorded prompt, with no
tools. Without tools there is no new evidence, so nothing can be verified. Use it to
compare wording, speed and cost.

To judge a migration fairly, run the *whole task* on both models with
`tokn agent-run --seal-out`, as in Step 2b, and compare the two dossiers with
`tokn instrument diff`.

Now try the clinical record:

```text
tokn instrument replay work/clinical.json --local --provider ollama --model qwen2.5-coder:7b --pubkey work/board.pub
```

TOKN refuses, because the prompt was withheld as `PHI`. A redacted dossier can only
be replayed with `--offline-mirror`. To compare models on private work, re-run the
original task inside your protected environment.

---

## Step 5: Use the checks from another tool

TOKN can act as a small MCP server for the coding tool you already use:

```text
tokn serve --mode mcp --instrument-mcp --air-gap --tools instrument_
```

It waits silently for a client. Press `Ctrl+C` to stop. `--tools instrument_`
matters: without it, the client is also shown TOKN's other tools.

| Tool | Does |
|---|---|
| `instrument_latch` | Suggests a domain from the files present. Activates nothing. |
| `instrument_check` | Runs one of the seven checks |
| `instrument_verify` | Verifies a dossier |
| `instrument_diff` | Compares two dossiers or turn files |
| `instrument_seal` | Writes a dossier, with a checksum only |

### Add it to your client

**GitHub Copilot CLI**: `~/.copilot/mcp-config.json`

```json
{
  "mcpServers": {
    "tokn-instrument": {
      "type": "local",
      "command": "tokn",
      "args": ["serve", "--mode", "mcp", "--instrument-mcp", "--air-gap", "--tools", "instrument_"],
      "tools": ["*"]
    }
  }
}
```

**Claude Code**: `.mcp.json` in your project. **Cursor**: `.cursor/mcp.json` in your project.

```json
{
  "mcpServers": {
    "tokn-instrument": {
      "command": "tokn",
      "args": ["serve", "--mode", "mcp", "--instrument-mcp", "--air-gap", "--tools", "instrument_"]
    }
  }
}
```

If the file already exists, add only the `tokn-instrument` entry. If the client
can't find `tokn`, use its full path. (`tokn connect` sets up TOKN's general tool
server, not this smaller one.)

Restart the client from this folder and ask:

```text
Use instrument_latch and tell me the repo_root it reports. Then use instrument_check on fixtures/parcel_web_mercator.geojson for the geospatial domain.
```

Check `repo_root` first. The server can only read files under the folder the client
started it in. If that is the wrong folder, file paths will be refused.

### Test it without a client

**Windows PowerShell**

```powershell
@(
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke","version":"1"}}}'
  '{"jsonrpc":"2.0","method":"notifications/initialized"}'
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"instrument_check","arguments":{"domain":"geospatial","file":"fixtures/parcel_web_mercator.geojson"}}}'
) | tokn serve --mode mcp --instrument-mcp --air-gap --tools instrument_
```

**macOS / Linux**

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke","version":"1"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"instrument_check","arguments":{"domain":"geospatial","file":"fixtures/parcel_web_mercator.geojson"}}}' \
  | tokn serve --mode mcp --instrument-mcp --air-gap --tools instrument_
```

The last reply contains `"passed":false` and the same finding as Step 1.

> **Think about it: why can't an AI client sign a dossier?**
> `instrument_seal` rejects private keys outright. A key passed through a model's
> conversation could end up in a log or a prompt. The tool drafts, and a person
> signs with `tokn instrument seal --sign-key`.
>
> `--air-gap` covers this server only. Your MCP client may still send file contents
> and results to its own cloud model.

---

## Step 6: Verify somewhere else

A record that only its maker can check is a weak record. The `instrument/v1` format
is shared across three products:

| Product | How it checks a hybrid dossier |
|---|---|
| **TOKN** (Go) | Its own verifier: `tokn instrument verify` |
| **Cortex** (Rust) | Its own implementation of the format and both signature types |
| **Synapse** (TypeScript) | Hands the file to an installed `tokn` and shows the verdict |

> **Think about it: is that three independent opinions?**
> It is two. TOKN and Cortex use separate code, so their agreement tells you
> something. Synapse passes on TOKN's answer, which is convenient and is not a
> second opinion. Ask this whenever you hear that several tools agree.

You can test portability with what you have. Copy `work/clinical.html` and
`work/board.pub` to another computer with TOKN, disconnect it from the network, and
verify. Do not copy `board.key`.

---

## Your turn (guided)

1. Copy `parcel_turns_shortcut.json` to `work/`. Raise `verified_count` to `3`, seal
   it and diff again. What changes? Then ask whether you would trust a gate whose
   input anyone can edit.
2. Seal the clinical record with `--alg hybrid-ed25519-mldsa87` keys. Verify it
   against `work/board.pub` and explain the result.
3. Copy the parcel file to `work/` and change `EPSG:3857` to `EPSG:3035` without
   touching the coordinates. Does the check pass? Is the map fixed?

<details>
<summary>Check your answers</summary>

1. The diff passes. More claimed evidence now stands in for the missing boundary.
   The gate trusts its input, so protect how turn records are produced. A signature
   proves who sealed the record, not that its contents are true.
2. It fails. Both keys are hybrid, but they are different keys and different
   algorithms.
3. It passes, and the map is now worse: its label no longer matches its coordinates.

</details>

## Challenge (your own work)

Choose a decision your team must be able to defend a year from now. No answer key.

1. Capture it as a signed dossier with `tokn agent-run --seal-out`.
2. Add a CI job that fails if the dossier changes or the replay regresses.
3. Run the same task on a second model and compare.
4. Write one paragraph saying which model you would use, and what the evidence does
   **not** show.

You are done when a colleague can verify the dossier offline, using a public key you
sent separately.

---

## Troubleshooting

| Message | What to do |
|---|---|
| `refusing to overwrite existing file` | Use a new name, or add `--force` (`--seal-force` for `agent-run`) |
| `refusing outbound cloud provider` | Replay is offline by default. Use a local provider, or pass `--air-gap=false` if sending the prompts out is acceptable. |
| `refusing non-loopback endpoint` | `--local` accepts only addresses on your own machine |
| `integrity weakened` | Add `--sign-key` to the replay |
| `requires a TOKN trial or paid license` | Domain sessions need one. The `instrument` commands do not. |

## Clean up

**Windows PowerShell**

```powershell
Remove-Item -Recurse -Force work
Remove-Item -Recurse -Force .nospace, .tokn -ErrorAction SilentlyContinue
```

**macOS / Linux**

```bash
rm -rf work .nospace .tokn
```

## Next

- [instrument-calibrated-dossiers](../instrument-calibrated-dossiers/README.md): how the HTML and its embedded data are tied together
- [instrument-run-metrology](../instrument-run-metrology/README.md): more model-migration cases
- [post-quantum-attestation](../post-quantum-attestation/README.md): post-quantum signatures across the rest of TOKN
