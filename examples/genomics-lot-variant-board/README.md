# Example: Genomics LoT Variant Board (`COHORT-SYN-2026`)

> Combine TOKN's `genomics` domain gates (`genomic_coord_ops`, `query_reference_db`) with **Language of Thought (LoT) → Formal Logical Reasoning** (`tokn lot` / `/lot`) to triage six synthetic GRCh38 records using explicit formal frames, inductive rule synthesis, constructive natural deduction, concrete countermodels, Fourier–Motzkin integer bounds, and tamper-checked `toknish-proof-v1` / `.tokn` artifacts.

Natural language mixes communication with inference: pronouns drift, negation scope blurs, in-silico scores get mistaken for clinical observations, and affirming the consequent passes as plausible prose. Inspired by [Kean et al. (2025, bioRxiv v1)](https://www.biorxiv.org/content/10.1101/2025.07.26.666979v1) (dissociating language, inductive working memory, and formal deduction) and [Rattle / AnTT](https://github.com/anthropics/rattle) (small replay kernel, explicit axiom ledger, controlled opacity, anti-weakening guard), TOKN keeps formal verification outside the token stream.

Everything in this example is **100% synthetic and de-identified**. It is a research-methods and formal-verification exercise — never clinical diagnosis, variant sign-out, or patient reporting. `ClinicalSignOutReady` is a formal predicate symbol, not a clinical action.

```mermaid
flowchart LR
    NL["Messy Board Memo +<br/>6 Synthetic Records"] --> G["Genomics Domain Tools<br/>(genomic_coord_ops, query_reference_db)"]
    NL --> A["Layer 1: Abstractive Lifting<br/>tokn lot abstract<br/>(units, scope lint, OBS guard)"]
    EX["Exon Depth +<br/>Variant QC Examples"] --> I["Layer 2: Inductive Working Memory<br/>tokn lot induce<br/>(PLOT/MDL, holdout, tie probe)"]
    A --> R["Layer 3: Deductive Solver<br/>tokn lot reduce<br/>(FOL, MP/MT, DPLL, Fourier-Motzkin)"]
    R --> V["Independent Replay Kernel<br/>tokn lot verify<br/>(Axiom Ledger + Tamper Check)"]
    V --> C["Artifacts<br/>toknish-proof-v1 + .tokn Contract"]
    G --> REP["TRIAGE_BOARD_REPORT.md"]
    I --> REP
    V --> REP
```

## What This Scenario Challenges & Resolves

| Sample / Artifact | Challenge That Trips Pure-NL LLMs | How TOKN Resolves It Deterministically |
|---|---|---|
| **SYN-G01 (`MYBPC3`)** | Multi-condition cohort policy + hidden definition assumptions | Bounded FOL (`∀s ∈ ClinicalPanel`) + explicitly unfolded `ClinicalSignOutReady` + 7 cryptographically hashed `OBS` receipts (`k=30`) → **PROVED** (`exit 0`) |
| **SYN-G02 (`TNNT2`)** | Hard Modus Tollens negation under BA1 population frequency (`AF 0.082 > 0.05`) | Constructive `MODUS_TOLLENS` (`PathogenicTier1 → ¬HighPopAF`, `HighPopAF` ⊢ `¬PathogenicTier1`), zero classical axioms (`classical_axioms: []`) → **PROVED** (`exit 0`) |
| **SYN-G03 (`BRCA1`)** | Bare `c.5266dupC` missing transcript prefix (`NM_007294.4:`) | `genomic_coord_ops` (`parse_hgvs`) returns `parsed: false`; held for clarification without silent repair |
| **SYN-G04 (`LMNA`)** | Affirming the consequent (`InSilicoDamaging → NeedsFunctionalAssay`, assay requested ⊬ damaging) | Exact DPLL **REFUTES** goal with concrete countermodel `{"NeedsFunctionalAssay(SYN_G04)": true, "InSilicoDamaging(SYN_G04)": false}` (`exit 1`) |
| **SYN-G05 (`MYH7`)** | Tier-4 *in silico* score (`INF k=20`) masquerading as clinical observation (`OBS k≥28`) | Epistemic floor gate emits `toknish.evidence.class_below_floor` + `toknish.evidence.k_below_floor` → **UNKNOWN** (`exit 1`) |
| **SYN-G06 (`SCN5A`)** | Scope ambiguity (`"not all panel exons reached minimum depth and the cohort report is releasable"`) + research-only consent | Blocking `scope_ambiguity` halts even under `unknown_policy: abstain` (`open_holes: ["scope_ambiguity"]`, `exit 1`) |
| **Frame 03 vs 02** | Controlled opacity (AnTT pattern) | `ClinicalSignOutReady` stays opaque unless explicitly named in `unfold` |
| **Frame 04 (Budget & Depth)** | Multi-unit arithmetic (`USD` sequencing/Sanger/analysis caps + `x` deduplicated depth margin) | Pure-Go integer Fourier–Motzkin `ProveAffine` + `O(steps)` `ReplayAffine` → **PROVED** (`exit 0`) + `.tokn` contract |
| **Frame 05 (Protocol Conflict)** | Contradictory depth rules (`≥ 60 x` and `≤ 40 x`) yielding ex-falso vacuous proofs | Explicit `INCONSISTENT_PREMISES` → **VACUOUS** (`inconsistent_premises: true`, `exit 1`) |
| **QC Induction (`exon_depth` & `variant_filter`)** | Guessing one rule from small tables without holdout checks or tie awareness | Exon list rule `f(l) = [l[-1]] + l` passes 3/3 train + 1/1 holdout (`exit 0`); variant QC flags **version-space tie** (`depth_x >= 60 and mq >= 50` vs `depth_x >= 60 and vaf_bps >= 2500`) and synthesizes distinguishing probe `{depth_x: 60, mq: 50, vaf_bps: 2499}` (`exit 1`) |
| **Tamper Control (`tampered.json`)** | Forging a `proved` / `refuted` overall verdict inside a saved report | `tokn lot verify` rejects tampered JSON with `toknish.proof.invalid_cert` (`exit 1`) |

---

## 0. Prerequisites

| Requirement | Why | Check |
|---|---|---|
| **TOKN** on `PATH` (LoT-capable release) | Provides `tokn lot` and `--mode genomics` | `tokn version && tokn lot --help` |
| **PowerShell** (`run.ps1`) or **Bash** (`run.sh`) | Runs the offline reproducible pipeline | `pwsh --version` or `bash --version` |
| **14-day trial** (live `--mode genomics` only) | Enables `domains:genomics` tools (`tokn lot` offline needs no license or model) | `tokn license trial && tokn license features` |
| **An LLM provider** (optional, live steps only) | Live NL→LoT lifting (`--provider`) and full agent runs (Azure Foundry, OpenAI, Anthropic, Ollama, HuggingFace, etc.) | See `.env.example` |

Download TOKN from the [latest public release](https://github.com/bhakthan/tokn-dist/releases/latest), verify its checksum, and add `tokn` to `PATH`.

**Air-gap guarantee:** Sections 1–4 run **100% offline with zero LLM calls and zero network access**.

---

## 1. Stage a Clean Scratch Workspace

Copy this example to a working folder outside the repository so runtime artifacts stay isolated (`.gitignore` already excludes `.nospace/`, `.tokn/`, `outputs/`, and `TRIAGE_BOARD_REPORT.md`):

**PowerShell:**
```powershell
New-Item -ItemType Directory -Force "$HOME\genomics-lot-run" | Out-Null
Copy-Item -Recurse examples\genomics-lot-variant-board\* "$HOME\genomics-lot-run\"
Set-Location "$HOME\genomics-lot-run"
```

**Bash:**
```bash
mkdir -p ~/genomics-lot-run
cp -r examples/genomics-lot-variant-board/. ~/genomics-lot-run/
cd ~/genomics-lot-run
```

---

## 2. Run the Complete Offline Deterministic Proof Pipeline (0 Model Tokens)

**PowerShell:**
```powershell
.\run.ps1
```

**Bash (macOS / Linux / Git Bash / WSL):**
```bash
bash run.sh
```

Both scripts execute the exact same sequence and produce **byte-identical** artifacts under `outputs/`:

| Step | Command | Expected Exit | Verified Outcome |
|---|---|---:|---|
| 1. NL Ambiguity Lint | `tokn lot abstract --file demo-input/board_memo.txt --json` | `1` | Flags blocking `scope_ambiguity` (`"not all"`) |
| 2. Exon List Induction | `tokn lot induce --examples demo-input/exon_depth_examples.json --json` | `0` | Synthesizes `f(l) = [l[-1]] + l` (AST cost 2, train 3/3, holdout 1/1) |
| 3. Variant QC Induction | `tokn lot induce --examples demo-input/variant_filter_examples.json --json` | `1` | Flags **version-space tie** (`mq >= 50` vs `vaf_bps >= 2500`, AST cost 4) + probe `{depth_x: 60, mq: 50, vaf_bps: 2499}` |
| 4. Frame 01 (Ambiguity + `abstain`) | `tokn lot reduce --file frames/01_board_memo_ambiguity.lot.json --json` | `1` | `unknown`, `open_holes: ["scope_ambiguity"]` |
| 5. Frame 02 (FOL + MT + Unfolded) | `tokn lot reduce --file frames/02_cohort_deduction_proved.lot.json --emit-cert outputs/02.proof --json` | `0` | `proved`, 7 verified `OBS` facts, `classical_axioms: []`, `verified: true` |
| 6. Frame 03 (Fallacy + Opacity + Floor) | `tokn lot reduce --file frames/03_cohort_fallacy_opacity_floors.lot.json --json` | `1` | `SYN-G04` countermodel + opaque def + `SYN-G05` `class_below_floor` |
| 7. Frame 04 (USD & Depth Affine) | `tokn lot reduce --file frames/04_budget_and_coverage_affine.lot.json --emit-cert outputs/04.proof --json` | `0` | `proved`, Fourier–Motzkin `AFFINE_REPLAY` accepted, `verified: true` |
| 8. Frame 05 (Contradictory Protocol) | `tokn lot reduce --file frames/05_contradictory_protocol_vacuous.lot.json --json` | `1` | `vacuous`, `inconsistent_premises: true` |
| 9. Replay & Contracts | `tokn lot verify outputs/02.json` & `outputs/04.json`; `tokn lot tokn frames/02...` & `04...` | `0` | Independent fresh-state replay passes; canonical `.tokn` emitted |
| 10. Tamper Control | Flip overall verdict on copy of `outputs/02.json` → `tokn lot verify outputs/tampered.json` | `1` | Rejected: `toknish.proof.invalid_cert` (`"overall verdict differs from goals"`) |

Compare your outputs with `sample-outputs/` (`02.proof`, `02.tokn`, `04.proof`, `04.tokn`, `verify-tampered.json`).

---

## 3. Live NL → LoT Lifting + Verify-and-Repair (`tokn lot solve --provider ...`)

Configure one provider block from `.env.example` in your process environment (never commit secrets), then let an LLM lift natural-language genomics text into `toknish-lot/1` and watch TOKN's deterministic solver verify, repair, and certify it:

```bash
# Clean unambiguous genomics rules -> Modus Tollens + USD & x affine proofs
tokn lot solve --file clean_triage.txt \
  --provider azure-openai --model gpt-6.3-astra \
  --explain --emit-tokn outputs/live.tokn --emit-cert outputs/live.proof --out outputs/live.json

# Messy 6-patient board memo -> verify-and-repair catches syntax/decimal-affine traps & blocking scope ambiguity
tokn lot abstract --file demo-input/board_memo.txt \
  --provider azure-openai --model DeepSeek-V4-Pro --max-repairs 2
```

For local air-gapped models (Ollama / GGUF / HuggingFace — no provider allowlist):
```bash
tokn lot solve --file clean_triage.txt --provider ollama --model qwen3:8b --explain
```

---

## 4. Full End-to-End Genomics Agent Run (`tokn agent-run --mode genomics`)

Run TOKN's `genomics` domain agent over the staged workspace so the model executes all 12 `genomic_coord_ops` checks, all 18 local `query_reference_db` lookups, the full offline `tokn lot` proof suite, and writes `TRIAGE_BOARD_REPORT.md`:

```bash
export TOKN_GENOMICS_REFERENCE_INDEX=./demo-input/reference_index.json
tokn agent-run --mode genomics \
  --repo-root . \
  --prompt-file prompt.md \
  --model-provider azure-openai \
  --model-name gpt-6.3-astra \
  --context-size 200000 \
  --max-steps 40 \
  --token-budget 4000000 \
  --step-timeout 240s \
  --reasoning-effort low \
  --no-confirm
```

> **Note on Azure Responses API vs. Chat Completions:** Frontier GPT-6 models (`gpt-6.3-astra`) combine function tools and reasoning on `/openai/v1/responses` (`NOSPACE_OPENAI_API=responses` with endpoint ending in `/openai/v1`). DeepSeek deployments (`DeepSeek-V4-Pro`, `DeepSeek-V4.1-Flash`) use `/chat/completions` (`NOSPACE_OPENAI_API=chat`, `--context-size 128000`).

---

## 5. Observed Multi-Model Live Results (Sanitized)

Observed on synthetic `COHORT-SYN-2026` against Azure-deployed models (same prompt, same deterministic `tokn lot` kernel, zero real patient data):

### A. Direct NL → LoT Lifting (`tokn lot solve --explain` & `tokn lot abstract`)

| Model | Clean Genomics Triage (`MODUS_TOLLENS` + `USD` + `x` affine) | Ambiguous 6-Patient `board_memo.txt` | Key Harness Observation |
|---|---|---|---|
| **`gpt-6.3-astra`** | **Exit `0` (first shot, 0 repairs)** — `verified=true`, 3/3 goals proved, `.tokn` + `toknish-proof-v1` emitted | Requires higher `--run-timeout` on long prose | Grounded explanation explicitly flagged all 7 premises as unverified `AssumedAxioms` and declined to claim biological truth |
| **`DeepSeek-V4-Pro`** | **Exit `0` (first shot, 0 repairs)** — `verified=true`, 3/3 goals proved, `.tokn` + `toknish-proof-v1` emitted | **Exit `1` (2 automatic repairs → 29 typed entities lifted)** | Verify-and-repair fixed typed-value JSON twice and caught blocking `scope_ambiguity` on `"not all panel exons reached minimum depth and the cohort report is releasable"` |
| **`DeepSeek-V4.1-Flash`** | **Exit `0` (first shot, 0 repairs)** — `verified=true`, 3/3 goals proved, `.tokn` + `toknish-proof-v1` emitted | **Exit `2` (caught live by integer-affine gate)** | Deterministic `toknish.proof.unsupported_arithmetic` rejected placing decimal `gnomad_fraction` (`0.082`) into an integer affine constraint |

### B. Full End-to-End Agent Run (`tokn agent-run --mode genomics` + `run.ps1`/`run.sh`)

| Model | Tool Calls (Errors) | Proof Artifacts Generated | `TRIAGE_BOARD_REPORT.md` | Highlights |
|---|---|---|---|---|
| **`gpt-6.3-astra`** | **41 calls (0 errors)** in 14 steps | **29/29** (`01..05.json`, `02/04.proof`, `02/04.tokn`, `verify-*.json`, `tampered.json`, `abstract.json`, `exon_depth.json`, `variant_filter.json`) | **9,392 bytes** (see `sample-outputs/TRIAGE_BOARD_REPORT.sample.md`) | Reproduced all 18 local reference IDs, `SYN-G03` `parsed: false`, `SYN-G04` countermodel, `SYN-G05` `class_below_floor`, `SYN-G06` scope hole, QC tie probe `depth_x=60, mq=50, vaf_bps=2499`, tamper rejection `toknish.proof.invalid_cert`, and exact SHA-256 digests |
| **`DeepSeek-V4-Pro`** | 68–74 calls (2–5 errors) | Full `01..05.json` + `02/04.proof` + induction JSONs | 13,958 bytes | Executed `genomic_coord_ops`, `query_reference_db`, and all `tokn lot` stages; benefits from `--context-size 128000` and batched runner script |
| **`DeepSeek-V4.1-Flash`** | 67–75 calls (0–1 errors) | Full offline suite | 46,367 bytes | Fast tool execution with 0–1 tool errors across 75 calls; verbose reporting |

---

## 6. Interactive REPL Exploration (`/lot` & `/learn lot`)

You can also explore the same LoT engine interactively inside `tokn agent-repl`:

```text
/learn lot
/lot demo mp-mt --tokn
/lot reduce --file frames/02_cohort_deduction_proved.lot.json --emit-tokn outputs/02.tokn
/lot induce --examples demo-input/variant_filter_examples.json
/lot verify outputs/02.json
```

---

## Reflect

1. Compare Frame `02` (`unfold: ["ClinicalSignOutReady"]`) with Frame `03` (`unfold: []`): why does AnTT-style **controlled opacity** prevent accidental circular justifications?
2. Look at `sample-outputs/02.proof` vs `sample-outputs/verify-tampered.json`: why did editing only `overall_verdict` on valid JSON fail replay (`toknish.proof.invalid_cert`), and why is exit code `1` alone not enough without inspecting the diagnostic code?
3. In `variant_filter_examples.json`, what Boolean label would you assign to the synthesized probe `{depth_x: 60, mq: 50, vaf_bps: 2499}`? Add that labeled row to the dataset and re-run `tokn lot induce` — watch the version-space tie collapse to a single winning QC rule!
4. Notice why `DeepSeek-V4.1-Flash`'s live lifting of `board_memo.txt` was stopped at `gnomad_fraction`: why must integer Fourier–Motzkin (`affine`) reject decimal allele frequencies instead of silently rounding them?

## Troubleshooting

| Symptom | Fix |
|---|---|
| `This binary does not support 'tokn lot --help'` | Upgrade TOKN to the latest release containing `tokn lot`, or point `TOKN_BIN` to your built binary. |
| `local reference index requires a bound local case root` | Pass a case-relative path: `TOKN_GENOMICS_REFERENCE_INDEX=./demo-input/reference_index.json` (not an absolute path). |
| `Function tools with reasoning_effort are not supported ... in /v1/chat/completions` | For GPT-6 on Azure, set `NOSPACE_OPENAI_API=responses` with an endpoint ending in `/openai/v1` and `--reasoning-effort low`. |
| `protected request requires ~69K tokens in a 65536-token context` | Pass `--context-size 128000` (or `200000`) for models whose deployment name is not in the static context table. |
| `domains:genomics` missing | Run `tokn license trial`, then confirm with `tokn license features`. |
