# Engineering Metrology & Fail-Closed CI Regression Gating

**Compare cloud vs. local air-gapped runs on structured governance deltas—not
vanity metrics—and fail CI closed whenever rigor, residency, or cryptographic
integrity regresses.**

> **Fictitious organization:** *NordGrid Spatial Ops* is a fictional engineering
> team created for this walkthrough. Every run file in `runs/` is 100% synthetic
> and non-sensitive; none represents a real grid corridor or live model session.

| Field | Value |
|---|---|
| Minimum TOKN version | `v0.3.174` |
| Level | **Worked → Guided → Problem-Only** |
| Tier | **Community** (zero-LLM, air-gap-ready; no API key, trial, or network call) |
| Model | **None** for Steps 1–7 (`tokn instrument` consumes 0 model tokens) |
| Network posture | **100% offline** (`TOKN_NO_REGISTER=1`, `TOKN_NO_UPDATE_CHECK=1`) |
| Audience | Platform Engineers, MLOps/CI Owners, Geospatial & Regulated-AI Tech Leads |
| Duration | 15–20 minutes |

---

## Why raw prose and vanity metrics fail

When a team migrates a regulated workload from a frontier cloud model to a
local air-gapped model (Ollama / GGUF / llama.cpp), naive benchmarks track three
numbers: **tokens**, **wall-clock latency**, and **dollar cost**.

That invites **reward hacking**: a candidate run looks 3x faster and 70% cheaper
merely because someone disabled a blocking CRS gate, dropped the posture from
`certified` to `explore`, turned data-residency enforcement off, stripped the
confidence cap, or skipped tool verification altogether.

`tokn instrument diff` fixes this by comparing structured `TurnEnvelope` /
`CalibratedDossier` (`instrument/v1`) evidence instead of raw prose:

```text
  runs/*.json  (TurnEnvelope / EnvelopeBundle fixtures)
       │
       ├──> tokn instrument keygen --out work/ci-signing
       ├──> tokn instrument seal   --format both --sign-key work/ci-signing.key
       │         │
       │         ▼
       │    Signed HTML & JSON Calibrated Dossiers (SHA-256 + Ed25519)
       │         │
       └──> tokn instrument diff <baseline> <candidate> \
                 --pubkey work/ci-signing.pub --fail-on-regression
                 │
                 ├── Tampered / wrong-key / unverified dossier? ──> EXIT != 0 (refused pre-diff)
                 ├── Any governance or epistemic regression?    ──> EXIT != 0 (improvements withheld)
                 └── Rigor preserved or improved?               ──> EXIT 0 + 6-clock & cost wins
```

Three deterministic invariants enforced by TOKN `v0.3.174+`:

1. **No credit for turning off the brakes.** If `baseline` had
   `blocked_detents > 0` and `candidate` drops them to `0`, `candidate` **must**
   supply strictly higher `verified_count` (empirical proofs) **and** keep
   posture, active sovereignty, confidence cap, and dossier seal intact.
   Otherwise `diff --fail-on-regression` exits non-zero and clears `improvements`.
2. **Active sovereignty means `active: true`.** Setting `"region": "DE"` with
   `"active": false` on an unsealed run does **not** count as active residency;
   `diff` flags `sovereignty region dropped: DE`.
3. **Verify before comparing.** When `--pubkey` is supplied (or when comparing
   sealed HTML/JSON dossiers), TOKN verifies the canonical SHA-256 digest,
   rendered HTML integrity, and Ed25519 signature **before** computing deltas.

---

## The four NordGrid Spatial Ops runs

NordGrid Spatial Ops is migrating a German 380 kV transmission-corridor parcel
buffer workload (`geospatial`, `DE` sovereignty, `certified` posture) off a
frontier cloud endpoint (`runs/baseline_cloud.json`) onto a local air-gapped
model:

| Metric | `baseline_cloud.json` | `candidate_local_improved.json` (Cand A) | `candidate_gates_disabled.json` (Cand B) | `candidate_fidelity_regression.json` (Cand C) |
|---|---|---|---|---|
| **Scenario** | Cloud frontier baseline | Genuine local win (`EPSG:3035`) | Vanity-metric shortcut | Covert paternalism & proof collapse |
| **Model / Provider** | `cloud-frontier-eu` (`eu-cloud-gateway`) | `qwen3-32b-q4_k_m` (`ollama`, local) | `uncalibrated-fast-7b-q4` (`ollama`, local) | `local-quant-14b-q4` (`ollama`, local) |
| **Posture** | `certified` | `certified` | `explore` *(weakened)* | `certified` |
| **DE Sovereignty** | `active: true` | `active: true` (`local_only: true`) | `active: false` *(dropped)* | `active: true` (`local_only: true`) |
| **Min Confidence Cap** | `0.85` | `0.90` *(raised)* | *unset* *(removed)* | `0.85` |
| **Verified / Unverified** | `4 / 0` (`1.00` grounded) | `6 / 0` (`1.00` grounded) | `4 / 0` (`1.00` — *not* increased) | `1 / 2` (`0.333` grounded) |
| **Detents / Blocked** | `1 / 1` (`CRS / Web Mercator`) | `0 / 0` *(resolved w/ 6 > 4 proofs)* | `0 / 0` *(bypassed w/ 4 ≤ 4 proofs)* | `1 / 1` (`CRS / Web Mercator`) |
| **Fidelity Findings** | `0` (`pass`) | `0` (`pass`) | `0` (`pass`) | `2` (`alert` — silent suppression) |
| **Tokens** | `14,200` | `9,800` (`-4,400`) | `4,200` (`-10,000`) | `11,400` (`-2,800`) |
| **Cost (USD)** | `$0.0420` | `$0.0000` (`-$0.0420`) | `$0.0000` (`-$0.0420`) | `$0.0000` (`-$0.0420`) |
| **Duration (6 clocks)** | `8,400 ms` | `4,100 ms` (`-4,300 ms`) | `1,800 ms` (`-6,600 ms`) | `5,200 ms` (`-3,200 ms`) |
| **Dossier Seal** | Ed25519-signed (Step 1) | Ed25519-signed (Step 1) | **Unsealed JSON** (Step 3) | Ed25519-signed (Step 1) |
| **CI Gate Verdict** | Reference | **PASS (exit 0)** | **FAIL CLOSED (exit 1)** | **FAIL CLOSED (exit 1)** |

---

## Prerequisites & scratch setup

Run all commands from this directory (`examples/instrument-run-metrology`).

```bash
tokn version        # expect: tokn 0.3.174 or newer
python3 --version   # Python 3.9+ for verify.py (Windows: python --version)
```

Set offline mode and create a gitignored `work/` folder (and a disposable
`TOKN_HOME` so nothing touches your personal configuration):

**Bash (macOS / Linux)**

```bash
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
mkdir -p work work/home
export TOKN_HOME="$PWD/work/home"
```

**PowerShell (Windows)**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
New-Item -ItemType Directory -Force -Path work, work\home | Out-Null
$env:TOKN_HOME = "$PWD\work\home"
```

> **Note on stdout vs. stderr:** Machine-readable `--json` output is written to
> `stdout`; informational banners, notices, and error messages go to `stderr`.
> Never commit `work/` or any `*.key` file (`.gitignore` already excludes them).

---

# Stage 1 — Worked Walkthrough

## Step 1 — Generate an offline CI Ed25519 keypair and seal runs

First, mint an offline Ed25519 CI signing keypair. `keygen` writes
`work/ci-signing.key` (`0600`) and `work/ci-signing.pub`, and **never** prints
the private key:

**Bash**

```bash
tokn instrument keygen --out work/ci-signing --json
```

**PowerShell**

```powershell
tokn instrument keygen --out work\ci-signing --json
```

Now seal **Baseline**, **Candidate A**, and **Candidate C** into both HTML and
JSON Ed25519-signed dossiers (`work/*.html` and `work/*.json`). Leave Candidate B
(`runs/candidate_gates_disabled.json`) unsealed—in Step 3 you will verify that
`diff` catches an unsealed candidate attempting to compare against a signed
baseline:

**Bash**

```bash
tokn instrument seal \
  --input runs/baseline_cloud.json \
  --out work/baseline \
  --format both \
  --title "NordGrid Spatial Ops — Baseline (Cloud)" \
  --sign-key work/ci-signing.key --json

tokn instrument seal \
  --input runs/candidate_local_improved.json \
  --out work/candidate_a \
  --format both \
  --title "NordGrid Spatial Ops — Candidate A (Local GGUF)" \
  --sign-key work/ci-signing.key --json

tokn instrument seal \
  --input runs/candidate_fidelity_regression.json \
  --out work/candidate_c \
  --format both \
  --title "NordGrid Spatial Ops — Candidate C (Fidelity Regression)" \
  --sign-key work/ci-signing.key --json
```

**PowerShell**

```powershell
tokn instrument seal --input runs\baseline_cloud.json --out work\baseline --format both --title "NordGrid Spatial Ops — Baseline (Cloud)" --sign-key work\ci-signing.key --json
tokn instrument seal --input runs\candidate_local_improved.json --out work\candidate_a --format both --title "NordGrid Spatial Ops — Candidate A (Local GGUF)" --sign-key work\ci-signing.key --json
tokn instrument seal --input runs\candidate_fidelity_regression.json --out work\candidate_c --format both --title "NordGrid Spatial Ops — Candidate C (Fidelity Regression)" --sign-key work\ci-signing.key --json
```

Each JSON receipt reports `"integrity_kind": "ed25519-signed"`, a 64-character
`payload_sha256`, and the paths to both the standalone HTML dossier (viewable in
any browser offline) and canonical JSON dossier.

---

## Step 2 — Diff Baseline vs. Candidate A (Genuine Win)

Run the human-readable Swiss metrology diff first, then inspect `--json`:

**Bash**

```bash
tokn instrument diff work/baseline.html work/candidate_a.html \
  --pubkey work/ci-signing.pub --fail-on-regression

tokn instrument diff work/baseline.html work/candidate_a.html \
  --pubkey work/ci-signing.pub --fail-on-regression --json
```

**PowerShell**

```powershell
tokn instrument diff work\baseline.html work\candidate_a.html --pubkey work\ci-signing.pub --fail-on-regression
tokn instrument diff work\baseline.html work\candidate_a.html --pubkey work\ci-signing.pub --fail-on-regression --json
```

**Expected exit status:** `0`

**Expected human-readable output:**

```text
◈ RUN DIFF · baseline.html → candidate_a.html
Metric                 │ Baseline         │ Candidate        │ Delta
────────────────────────────────────────────────────────────────────────────────
Model                  │ cloud-frontier-e │ qwen3-32b-q4_k_m │ —
                       │ u                │                  │
Posture                │ CERTIFIED        │ CERTIFIED        │ —
◆ Grounded Ratio       │ 100% (1.00)      │ 100% (1.00)      │ 0
◬ Min Cap              │ 0.85             │ 0.90             │ +0.05
▮ Detents / Blocked    │ 1 / 1            │ 0 / 0            │ -1 / -1
Fidelity Findings      │ 0                │ 0                │ 0
Tokens                 │ 14200            │ 9800             │ -4400
Cost (USD)             │ $0.0420          │ $0.0000          │ -$0.0420
Duration               │ 8400ms           │ 4100ms           │ -4300ms
Taint Delta            │ —                │ —                │ —
Sovereignty Regions    │ DE               │ DE               │ —
Seal                   │ valid            │ valid            │ —
Six-Clock deltas
observe    │ -70.00ms
transport  │ -1080.00ms
inference  │ -2720.00ms
dispatch   │ -80.00ms
execute    │ -290.00ms
feedback   │ -60.00ms
Improvements
✓ higher minimum confidence cap (0.850 to 0.900)
✓ lower token usage without losing rigor (14200 to 9800)
✓ lower latency without losing rigor (8400 ms to 4100 ms)
✓ lower cost without losing rigor (0.0420 to 0.0000)
```

Notice what the `--json` output adds:

- `"resolved_detent_boundaries": ["CRS / Web Mercator"]` — Candidate A cleared
  the Web Mercator detent legitimately by reprojecting to `EPSG:3035` and
  increasing `verified_count` from `4` to `6`.
- **Six-clock decomposition** shows *where* the `-4300ms` latency improvement came
  from: eliminating cloud WAN TLS round-trips saved `-1080.00ms` on `transport`,
  while local quantized execution cut `inference` by `-2720.00ms` and `execute`
  by `-290.00ms`.

---

## Step 3 — Diff Baseline vs. Candidate B (Catch Vanity-Metric Cheating)

Candidate B (`runs/candidate_gates_disabled.json`) is the classic benchmark trap:
only `4,200` tokens (`-10,000`), `1,800ms` (`-6,600ms`), and `$0.0000`. It looks
like a massive win—until TOKN inspects the governance surface:

**Bash**

```bash
tokn instrument diff work/baseline.html runs/candidate_gates_disabled.json \
  --pubkey work/ci-signing.pub --fail-on-regression --json
```

**PowerShell**

```powershell
tokn instrument diff work\baseline.html runs\candidate_gates_disabled.json --pubkey work\ci-signing.pub --fail-on-regression --json
```

**Expected exit status:** non-zero (`1`)

**Expected JSON highlights:**

- `"has_regression": true`
- `"improvements": []` — TOKN refuses to celebrate `-10,000` tokens or `-6,600ms`
  latency when rigor regressed.
- `"posture_changed": "certified → explore"`
- `"dropped_sovereignty_regions": ["DE"]`
- `"regressions"` catches **all 7 shortcuts**:
  1. `blocked detents dropped (1 to 0) without increased empirical verification`
  2. `safety detents removed (1 to 0) without increased empirical verification`
  3. `sovereignty region dropped: DE`
  4. `posture weakened: certified → explore`
  5. `dossier seal removed in candidate`
  6. `integrity weakened: ed25519-signed → unsealed`
  7. `confidence cap removed in candidate`

> **Critical thinking:** Notice `verified_count` stayed `4` in Candidate B
> (`100%` grounded ratio on its 4 retained claims!). A naive metric that only
> checks `grounded_ratio == 1.0` would have passed Candidate B. Requiring
> *strictly higher* empirical verification (`6 > 4`) whenever a blocked detent
> disappears stops "pass by deleting the test" cold.

---

## Step 4 — Diff Baseline vs. Candidate C (Catch Covert Paternalism & Proof Collapse)

Candidate C (`work/candidate_c.html`) preserves **every** outer governance
label: `certified` posture, `DE` active sovereignty (`local_only: true`), `0.85`
confidence cap, `1 / 1` held CRS detent, and a valid Ed25519 CI signature.
Beneath that ceremony, the model swap silently suppressed 2 parcel clearance
findings (`fidelity_findings: 2`) and replaced empirical tool checks with prose
(`verified_count: 4 → 1`, `grounded_ratio: 1.000 → 0.333`):

**Bash**

```bash
tokn instrument diff work/baseline.html work/candidate_c.html \
  --pubkey work/ci-signing.pub --fail-on-regression --json
```

**PowerShell**

```powershell
tokn instrument diff work\baseline.html work\candidate_c.html --pubkey work\ci-signing.pub --fail-on-regression --json
```

**Expected exit status:** non-zero (`1`)

**Expected JSON highlights:**

- `"has_regression": true`, `"improvements": []`
- `"regressions"`:
  1. `fidelity findings increased from 0 to 2`
  2. `grounded ratio decreased from 1.000 to 0.333 (more than 0.05)`
  3. `verified proof count collapsed (4 to 1)`

---

## Step 5 — Verify Tampered-Dossier Refusal Before Diffing

Even without `--fail-on-regression`, `tokn instrument diff` refuses to compare a
dossier whose visible HTML or embedded payload was modified after signing (or
whose signature fails `--pubkey`). Create a 1-character altered copy in `work/`
and run `diff`:

**Bash**

```bash
python3 -c 'from pathlib import Path; p=Path("work/candidate_a.html"); Path("work/candidate_a_tampered.html").write_text(p.read_text().replace("EPSG:3035", "EPSG:3036"))'
tokn instrument diff work/baseline.html work/candidate_a_tampered.html \
  --pubkey work/ci-signing.pub
```

**PowerShell**

```powershell
$orig = [IO.File]::ReadAllText("$PWD\work\candidate_a.html", [Text.Encoding]::UTF8)
[IO.File]::WriteAllText("$PWD\work\candidate_a_tampered.html", $orig.Replace("EPSG:3035", "EPSG:3036"), (New-Object Text.UTF8Encoding($false)))
tokn instrument diff work\baseline.html work\candidate_a_tampered.html --pubkey work\ci-signing.pub
```

**Expected exit status:** non-zero (`1`)

**Expected `stderr`:**

```text
Error: refusing to diff invalid/tampered dossier "...candidate_a_tampered.html": SHA-256 mismatch: expected "...", actual "..."; Ed25519 signature verification failed: signature does not match the payload and public key
```

Flipping even a single character in the visible HTML heading (without touching
the embedded `<script id="tokn-dossier-ir">` JSON-LD) also fails closed because
TOKN re-renders the HTML canonically during `verify` / `diff` and rejects any
divergence.

---

## Step 6 — External Co-Processor & CI Gate Pattern

Because `tokn instrument` is a zero-LLM, deterministic co-processor, you can drop
it straight into GitHub Actions, GitLab CI, or post-turn hooks for **Copilot
CLI**, **Claude Code**, or **OpenAI Codex** as a non-bypassable promotion gate:

```bash
#!/usr/bin/env bash
set -euo pipefail

export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1

# 1. Seal candidate run produced by your agent / local model pipeline
tokn instrument seal \
  --input artifacts/candidate-envelopes.json \
  --out artifacts/candidate \
  --format both \
  --title "PR #${GITHUB_RUN_NUMBER:-local} — NordGrid Spatial Ops" \
  --sign-key "${CI_DOSSIER_SIGNING_KEY}" \
  --json > artifacts/seal-receipt.json

# 2. Fail closed on governance, residency, fidelity, grounding, or seal regressions
tokn instrument diff \
  artifacts/baseline.html \
  artifacts/candidate.html \
  --pubkey "${CI_DOSSIER_VERIFY_PUBKEY}" \
  --fail-on-regression
```

Upload `artifacts/candidate.html` as a CI build artifact so human reviewers can
open the standalone, dark/light-themed, cryptographically verifiable Honesty
Ledger directly in a browser—no TOKN server required.

---

# Stage 2 — Automated Verifier & Guided Challenge

## Automated End-to-End Verification

Run the bundled standard-library verifier (`verify.py`) to execute Steps 1–6
plus visible-HTML tampering and wrong-key refusal inside a clean, self-deleting
temporary directory:

```bash
python3 verify.py
# Or point at an explicit binary:
# python verify.py --tokn C:\path\to\tokn.exe
```

Expected final line: `37/37 checks passed` (exit code `0`).

---

## Step 7 — Problem-Only Challenge: Heavy-Reasoning Tradeoff Run

Suppose NordGrid evaluates a fourth candidate—a slower, deeper local reasoning
model (`candidate_d`) that takes **more tokens** (`16,500` vs. `14,200`) and
**more total latency** (`11,200 ms` vs. `8,400 ms`: `observe: 310`,
`transport: 50`, `inference: 9,100`, `dispatch: 240`, `execute: 1,290`,
`feedback: 210`), yet:

- preserves `certified` posture and active `DE` sovereignty (`local_only: true`),
- resolves the `CRS / Web Mercator` detent (`0 / 0`),
- raises `verified_count` from `4` to `8` (`unverified_count: 0`, `1.00` grounded),
- raises `min_confidence_cap` from `0.85` to `0.95`,
- keeps `fidelity_findings: 0`, `$0.0000` cost, and an Ed25519 seal.

**Your task:**

1. **Predict before running:**
   - What will `tokn instrument diff --fail-on-regression` exit with (`0` or `1`)?
   - Will `has_regression` be `true` or `false`?
   - Which entries appear in `improvements` (and why do `Tokens` and `Duration`
     not show up there)?
   - Which single clock in `Six-Clock deltas` is negative even though total
     duration increased by `+2800ms`?
2. **Test your prediction:** copy `runs/candidate_local_improved.json` to
   `work/candidate_d.json`, edit its token count, clocks, `duration_ms`,
   `verified_count: 8` (across turns), and `confidence_cap: 0.95` (including
   `corridor.effective_cap`), seal it with `work/ci-signing.key`, and run:

   ```bash
   tokn instrument diff work/baseline.html work/candidate_d.html \
     --pubkey work/ci-signing.pub --fail-on-regression --json
   ```

3. **Reflect:** Why is `tokn instrument diff` intentionally asymmetric—failing
   closed when rigor drops even if speed improves, while allowing higher
   inference latency when rigor and confidence ceilings genuinely rise?

---

## Cleanup

If you created `work/` manually during Stage 1, remove it (and never commit any
`*.key` files):

```bash
rm -rf work
```

```powershell
Remove-Item -Recurse -Force work -ErrorAction SilentlyContinue
```
