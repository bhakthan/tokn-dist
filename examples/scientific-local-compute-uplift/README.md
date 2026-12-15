# Solstice Applied Research & Industrial Engineering Lab (Fictitious Org Example)

## Scientific local-compute uplift: five pure-Go computations, one runbook

> **Fictitious org example & data scope.** *Solstice Applied Research & Industrial
> Engineering Lab* is a fictional organization created purely for this walkthrough and
> is unaffiliated with any real-world company. Every dataset, target, compound, site,
> robot cell, registry and passport in this folder is synthetic. The outputs are
> engineering evidence for human review. They are not a regulatory attainment
> determination, a safety certification, a drug-development decision, or a conformant
> battery passport.

Use this runbook to replace model-generated chemistry, physics, air-quality, and
regulatory arithmetic with deterministic, air-gap-ready computations. Each of the five
TOKN domains below is checked by an independent recomputation, so no step depends on
trusting a language model's arithmetic.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.158` |
| Learning level | **Worked → Guided → Problem-Only** |
| Tier | **Community** for the offline verifier and Rust cross-check; **trial or licence** for live `--mode` runs |
| Model | **None required** for Stages 1–3 and the Rust cross-check; optional provider for the live prompts |
| Primary audience | Computational chemists, robotics and control engineers, medicinal chemists, air-quality modelers, EU battery-regulation platform engineers |
| Expected duration | 45–60 minutes (offline); add 20 minutes for optional live runs |

![Five offline Go computations produce evidence for independent checks. The ozone calculation gives 35.0 ppb, a screening result rather than regulatory authorization.](assets/scientific-local-compute-uplift-overview.webp)

*Solstice’s ozone fixture starts at 70.0 ppb. An RRF of 0.5 gives 35.0 ppb; even a matching Rust check leaves `regulatory_authorized=false`.*

## Who this is for, and what it proves

| Audience | Question they bring | Computation they rely on |
|---|---|---|
| Computational chemist | Are three fermion-to-qubit mappings equivalent? Is the standard STO-3G basis the same as the textbook variant? | `quantumsci` `compute_hamiltonian` |
| Robotics / control engineer | Does a 7-DOF cell's path clear the pillar, and is the pre-audit separation distance within limits? | `physai` scene, planner, grasp, behavioural cloning, ISO/TS 15066 pre-audit |
| Medicinal chemist | Is a free-energy perturbation result trustworthy, or is it a saturated or single-replica artifact? | `drugdisc` `fep_run` (BAR, Zwanzig, Student-t) |
| Air-quality modeler | What is the EPA top-day RRF, and does the PM2.5 quarterly rule hold? | `atmchem` `compute_rrf_attainment`, box screening |
| EU battery platform engineer | Does the passport API route `/passports/summary` before `/passports/{id}`, and does the generated service stay in sync with the spec? | `batterypass` `bp_generate_to_disk` |

## Architecture

```text
        Solstice lab question (synthetic data; decisions stay with people)
                                    |
                                    v
 +----------------------------- TOKN v0.3.158 (pure Go, offline tools) ---------------------------+
 |                                                                                               |
 |  quantumsci          drugdisc            physai             atmchem          batterypass     |
 |  STO-3G integrals    log-domain BAR      MJCF scene, path   O3 daily max     OpenAPI spec    |
 |  + sector FCI        Zwanzig, Student-t  grasp PCA, BC      EPA top-10 RRF   -> TypeScript   |
 |  3 mappings          replica CI          ISO/TS 15066       PM2.5 quarters   scaffold        |
 |                                                             0-D box screen                   |
 |                                                                                               |
 |  guards: confined *os.Root reads (refuse ../) | domain hooks | regulatory_authorized=false    |
 +-------------------------------+-------------------------------------------+-------------------+
                                 |                                           |
                 tokn toolsvc list --json  (gRPC: physai, drugdisc, atmchem, +6)
                                 |
                                 v
 +------------------- Independent offline checks (no model, no licence) -----------------------+
 |  scripts/verify_scientific_compute.py   stdlib Python 3.9+: receipts + recomputation        |
 |  scripts/check_fep_and_rrf.rs           stdlib Rust: BAR, Student-t, O3 RRF cross-check    |
 +--------------------------------------------------------------------------------------------+
```

Live `tokn agent-run --mode …` calls sit beside this diagram as an optional layer. They
use the same tools, and their receipts should match the offline recomputation.

## Trigger condition

Run this runbook:

- before a TOKN binary is promoted to a computational-science or engineering workstation;
- after changing any `quantumsci`, `physai`, `drugdisc`, `atmchem`, or `batterypass`
  tool, default, or threshold;
- when a team asks whether a tool's number can be reported without a second check; or
- as evidence for a review of numerical methods.

Do not continue if a receipt differs from the tables in Stage 1. A mismatch is a stop
condition, not a rounding question.

## Preconditions and external dependency preflight

Everything the walkthrough needs is listed here at once. Check each row before you
start.

| Dependency | Needed for | Required? | Check | If missing |
|---|---|---|---|---|
| **Python 3.9+** | `scripts/verify_scientific_compute.py` (stdlib only) | **Required** | `python --version` | Windows: `winget install --id Python.Python.3.12 -e`. macOS: `brew install python@3.12`. Linux: your package manager's `python3` |
| **TOKN v0.3.158 CLI** | Receipts (`version`, `toolsvc list`, `introspect`) and the verifier's `--tokn` path | **Required** | `tokn version` (must print `0.3.158` or newer) | Download the asset for your OS from the [latest TOKN release](https://github.com/bhakthan/tokn-dist/releases/latest). See below |
| **rustc** (stable; tested with 1.99.1) | `scripts/check_fep_and_rrf.rs` cross-check (Stage 4) | Optional (recommended) | `rustc --version` | Windows: `winget install --id Rustlang.Rustup -e`, then `rustup default stable`. macOS/Linux: `curl https://sh.rustup.rs -sSf \| sh` |
| **TOKN trial or licence** | Live `tokn agent-run --mode …` steps only | Optional | `tokn auth status` | `tokn license trial` (14 days, free) or your organization's licence |
| **Model provider key** | Live `agent-run` steps only | Optional | `tokn auth status` | Add your own key to `.env` (see `.env.example`). Hosted calls may be billed |

The offline checks need only Python and the TOKN binary. The Rust checker is an
independent second implementation. The live steps need a licence and a provider.

### Get the TOKN v0.3.158 binary

The binary and checksums go into `work/`, which is git-ignored. Nothing lands in the
repo root.

Windows PowerShell (from the example folder):

```powershell
New-Item -ItemType Directory -Force work | Out-Null
gh release download -R bhakthan/tokn-dist -D work -p tokn_windows_amd64.exe -p SHA256SUMS
(Get-FileHash .\work\tokn_windows_amd64.exe -Algorithm SHA256).Hash.ToLower()
Select-String -Path .\work\SHA256SUMS -Pattern tokn_windows_amd64.exe
```

Linux (x86-64) and macOS (Apple silicon), using `tokn_linux_amd64` or `tokn_darwin_arm64`,
run from the example folder:

```bash
mkdir -p work
gh release download -R bhakthan/tokn-dist -D work -p tokn_linux_amd64 -p SHA256SUMS
chmod +x work/tokn_linux_amd64
(cd work && sha256sum -c SHA256SUMS --ignore-missing)
```

The two SHA-256 values must match. A mismatch means a corrupted or substituted download.
Stop, and re-download from the release page.

Set the walkthrough root, and keep every command below inside it:

**Bash**

```bash
cd examples/scientific-local-compute-uplift
python3 --version
```

**PowerShell**

```powershell
Set-Location examples\scientific-local-compute-uplift
python --version
```

Build artifacts and scratch files go in `work/`, which is git-ignored. Do not write
into `data/` or `scripts/`.

## Stage 1: Worked: identify the binary and confirm the catalog

### 1.1 Confirm the version and the nine domain services

**Bash**

```bash
work/tokn_linux_amd64 version
tokn version
tokn toolsvc list --json
tokn introspect --section modes
```

**PowerShell**

```powershell
.\work\tokn_windows_amd64.exe version
tokn version
tokn toolsvc list --json
tokn introspect --section modes
```

Use the `work/` binary, or `tokn` if it is on `PATH`. The `toolsvc` and `introspect`
commands run the same either way. This walkthrough uses the downloaded binary for
Stage 1.2 onward.

**Expected receipts**

- `tokn version` prints `tokn 0.3.158`, with `variant: public`.
- `toolsvc list --json` is a JSON array of nine services: `atmchem`, `climsci`,
  `drugdisc`, `genomics`, `matsci`, `neurosci`, `nucsci`, `physai`, `synbio`. The
  three this walkthrough depends on (`physai`, `drugdisc`, `atmchem`) must be present.
- `introspect --section modes` lists `quantumsci`, `physai`, `drugdisc`, `atmchem`, and
  `batterypass` under `agent-run`.

A licence banner (`the license file could not be read — running the free community
tier`) can print on stderr. It does not affect these receipts.

**Decision Point A: catalog**

- **Version ≥ 0.3.158 and all required domains listed:** continue.
- **Older version, or a required domain missing:** stop. Do not run the walkthrough on
  this binary.

### 1.2 Run the primary offline verifier

**Bash**

```bash
python3 scripts/verify_scientific_compute.py --tokn work/tokn_linux_amd64
```

**PowerShell**

```powershell
python scripts\verify_scientific_compute.py --tokn work\tokn_windows_amd64.exe
```

With no argument, `--tokn` defaults to `tokn` on `PATH`. The verifier sets
`TOKN_NO_REGISTER=1`, `TOKN_NO_UPDATE_CHECK=1`, and `TOKN_LOG_FILE` to the null device for
each TOKN call. That keeps registration, update checks, and session logs out of the
walkthrough folder. It only reads the files in `data/`.

The output has one `PASS [tag] name: detail` line per check, in this order:
`guard`, `receipt`, `quantum`, `drugdisc`, `physai`, `atmchem`, and `batterypass`. The
last line must be `ALL CHECKS PASSED` with exit code `0`. Tags show the basis of each
check:

- `[receipt]` runs the TOKN binary and reads its JSON.
- `[quantum]`, `[drugdisc]`, `[physai]`, `[atmchem]`, `[batterypass]` recompute the
  dataset in pure Python from the files in `data/`. They do not call TOKN tools.

**Decision Point B: verifier**

- **`ALL CHECKS PASSED`, exit 0:** continue.
- **`FAIL: …`, exit 1:** stop. Do not edit the data to make the check pass. The receipt
  is the reference. Record the full output and treat it as a release blocker.
- **`TOKN executable not found`:** the message prints the install command. Install the
  binary as above and retry.
- **Python older than 3.9:** the verifier prints `FAIL` and exits 2. Install Python 3.9+.

## Stage 1 continued: five domain walkthroughs with expected receipts

Each section pairs the human question with the computation, the trap it guards against,
and the receipt you should see. "Verifier" means the value `verify_scientific_compute.py`
recomputes independently from `data/`. Live tool receipts are covered in §Optional live
agent runs.

### 1.3 quantumsci: three mappings, two bases, one bond stretch

**The human question.** Do the Jordan-Wigner, parity, and Bravyi-Kitaev encodings give
the same physics, and is the standard STO-3G basis the same as the Szabo & Ostlund
variant?

**The trap.** A fermion-to-qubit mapping is a change of basis, so all three must give the
same spectrum to within 1e-10 Ha. The unit test
`fermion_mapping_test.go` checks all 16 levels of the 4-qubit Fock space. Separately,
`sto-3g` (He ζ = 1.6875) and `sto-3g-szabo` (He ζ = 2.0925) are different basis sets.
They differ by about 0.03 Ha, and a comparison across them is meaningless.

**What the verifier recomputes.** It builds the STO-3G s-type integrals from primitive
Gaussians (overlap, kinetic, nuclear attraction, and two-electron repulsion with the
Boys function `F0`), orthogonalizes with `S^-1/2`, and diagonalizes the exact
two-electron `Sz = 0` Hamiltonian. Before trusting the engine, it checks the Szabo &
Ostlund R = 1.4 bohr anchors (`S12 = 0.6593`, `h11 = -1.1204`, `(11|22) = 0.5697`) and
the dissociation limit (`E(R = 20 bohr) ≈ 2 E(H atom) ≈ -0.93317 Ha`).

| Case | Verifier total energy (Ha) | Reference | Check |
|---|---|---|---|
| H₂, R = 0.735 Å, `sto-3g` | **-1.137306** | -1.13728 (literature) | \|Δ\| 2.6e-5 < 5e-4 |
| H₂, R = 2.0 Å, `sto-3g` | **-0.948641** | engine-derived | must exceed the 0.735 Å energy |
| HeH⁺, R = 0.7743 Å, `sto-3g-szabo` | **-2.880708** | -2.88071 (Szabo & Ostlund) | \|Δ\| 2.2e-6 < 5e-4 |
| HeH⁺, R = 0.7743 Å, `sto-3g` | **-2.850646** | band -2.95 to -2.75 | \|Δ(Szabo)\| = 0.0301 Ha ≥ 1e-3 |

**Live step (optional, §Optional live agent runs).** Ask `compute_hamiltonian`
for each mapping at the explicit bond length. Passing `bond_length_angstrom` gives the
4-qubit STO-3G Hamiltonian for all three mappings. Omitting it with `parity` selects the
tabulated 2-qubit reduction, which is not comparable across mappings.

```text
tokn agent-run --mode quantumsci --repo-root . --max-steps 14 --prompt-file work/quantumsci.txt
```

Save the quantumsci block from `data/prompt.md` to `work/quantumsci.txt` first. Keep
`--mode` on `agent-run`.

### 1.4 drugdisc: free-energy receipts that fail closed

**The human question.** Can the free-energy difference for the synthetic kinase pair
L07 → L11 be reported, and with what uncertainty?

**Method.** The `fep_run` work-sample mode solves the log-domain BAR equation
(Shirts-form, `Σ_F f(β(W_F−ΔG)+M) = Σ_R f(β(W_R+ΔG)−M)` with `M = ln(n_F/n_R)`) by
bisection. It reports the Zwanzig exponential averages, their hysteresis, and an
analytical SEM only when the BAR variance is positive. The replica mode reports a mean
with a Student-t 95% interval (df = n−1). Reverse work is B → A, so its sign is opposite
to the forward process. The temperature is 298.15 K.

| Case (`data/kinase-fep-work.json`) | ddg (kcal/mol) | Zwanzig fwd / rev | Hysteresis | SEM (kcal/mol) | Overlap | Uncertainty |
|---|---|---|---|---|---|---|
| `constant-work-analytical` | **2.250000** | 2.25 / 2.25 | 0 | 1.0 (placeholder) | **false** | `insufficient_overlap_or_nonpositive_variance` |
| `saturated-poor-overlap-trap` | **0.000000** (symmetric zero) | +500 / −500 | 1000 | 1.0 (placeholder) | **false** | `insufficient_overlap_or_nonpositive_variance` |
| `noisy-overlap-well-sampled` | **2.156471** | 2.064902 / 2.210322 | 0.145419 | **0.075970** | **true** | `bar_analytical_sem` |
| `replica-statistics-student-t` | mean **2.0** | n = 3 replicas | 0 | 0.577350 | replicas verified | CI = 4.303 × SEM = **2.484338** |
| `single-replicate-trap` | **1.5** | n = 1 | — | **0.0** | — | `insufficient_replicates` |

**Decision Points and traps for this domain.**

- **The constant-work case is not overlap-qualified.** Its analytical BAR variance is
  exactly zero, because the work samples have no spread. The information term equals
  `(n_F + n_R) / (n_F · n_R)`, so the variance formula gives zero. The point estimate 2.25
  is exact for this input, but it is not evidence of precision. The placeholder SEM of 1.0
  is a floor and must not be read as an uncertainty.
- **The saturated case fails closed.** One sample per side at 500 kcal/mol makes the
  exponential averages collapse onto single samples. The BAR root is a symmetric zero, and
  the hysteresis of 1000 kcal/mol shows the two one-sided estimates disagree. Do not
  report it as a free energy.
- **A single replica has SEM 0.0, which means unknown, not precise.** Report
  `insufficient_replicates`, not zero.
- **The Student-t value 4.303 is a table rounding.** The exact df = 2 critical value is
  `sqrt(722/39) = 4.302653`. The difference is 3.5e-4. The tool uses the three-decimal
  table value, and the verifier accepts it within 1e-3.

### 1.5 atmchem: EPA top-day RRF, PM2.5 quarters, box screening, refusals

**The human question.** What future-to-base ratio does the EPA top-day method give for
O₃ and PM2.5, and is the box-model screening consistent?

**Rules the tool applies (and the verifier re-implements).**

- **O₃ (EPA top-day).** Take the calendar-day maximum over each site's hourly readings.
  Normalize ppm to ppb (×1000). Keep days at or above 60 ppb. Select the top 10 per site
  by base value, with at least 5 qualifying days per site. The pooled RRF is
  Σ(future) / Σ(base) over the selected pairs. FutureDV = design value × RRF.
- **PM2.5 (quarterly top fraction).** Within each site and calendar quarter, keep the top
  `ceil(0.20 × n)` days by base value, with at least one day. Pool as above.
- **Box screening (`run_cmaq`, `mode box_screen`).** A 0-D ventilation and loss model
  solved with an exact `expm1` step. It is screening only, not a 3-D CTM simulation.

| Run | Verifier result | What it shows |
|---|---|---|
| O₃ base/future, design value 70.0 ppb | **RRF 0.500000**, FutureDV **35.0 ppb**, **20 pairs** | Site calendar-day max, ppm→ppb normalization, top-10 selection |
| PM2.5 base/future, design value 35.0 µg/m³ | **RRF 0.900000**, FutureDV **31.5 µg/m³**, **8 pairs** | Quarter-by-quarter top 20% (`ceil(0.2 × 10) = 2` per site-quarter) |
| Box screen: wind 2.0 m/s, 10 km, 24 h, Δt 1 h, C₀ 40 ppb, E 5 ppb/h, loss 0.05 h⁻¹ | k = **0.77 h⁻¹**, C_ss = **6.493506 ppb**, C(24 h) = **6.493507 ppb** | Exact step equals the closed form |

**Traps this dataset is built to catch.**

- **First-reading shortcut.** Six site-days have a calendar-day maximum at or above
  60 ppb, but their first reading is below 60 ppb. Using the first reading would drop
  them, change the top-10 set, and change the RRF. The verifier asserts that these days
  exist.
- **All-days shortcut.** Non-selected days are deliberately not at the same ratio as the
  selected ones. Pooling all qualifying days gives a different RRF, so the selection
  rule must be applied.
- **Units.** Both O₃ fixtures are in ppm. A hand calculation that skips the ×1000 step
  sees every day below the 60-ppb threshold and concludes that nothing qualifies. The
  tool normalizes automatically, but your check must use the same ppb units as the
  design value.
- **Honesty flags.** The RRF response includes `regulatory_authorized`. For this
  screening run the expected value is `false`, and the live run must show it. The
  outputs are screening evidence. An attainment determination needs an authorized
  process and a qualified reviewer.
- **Confined reads.** A `base_case` path such as `../outside.csv` must be refused. The
  tool opens inputs through a confined `*os.Root`, so it cannot read outside the
  repository root. Confirm the refusal in the live run.

### 1.6 physai: a 7-DOF pick-and-place cell, from scene to pre-audit

**The human question.** Is the planned path collision-free, is the grasp feasible, does
the learned policy converge, and is the human-contact separation within ISO/TS 15066
limits?

**Pipeline and what each step proves.**

| Step | Tool | Verifier or expected receipt |
|---|---|---|
| Scene | `build_sim_scene` (franka_panda, two obstacles) | valid MJCF, `dof 7`; obstacle names unique and never `floor` |
| Randomization | `domain_randomize` (bin_pick, 4 variants, seed 99) | identical variants on a repeat call |
| Simulation env | `sim_env` (Δt 0.002 s, 4 substeps, 20 Hz) | ω·Δt = **0.0628 < 0.2**, well-resolved |
| Path | `plan_collision_free_path` (pillar, clearance 0.03 m) | straight segment **collides**; reference detour clears it with length **1.2485 m > 1.0 m** |
| Grasp | `generate_grasp_candidates` (4×6×12 cm carton) | Jacobi PCA thinnest axis is x; antipodal width **0.040 m ≤ 0.085 m** |
| Behavioural cloning | `process_demonstrations` + `train_policy` (ridge 1e-6) | 5 episodes, **75 steps**, R² **1.000000**, W ≈ −2I |
| Closed loop | `evaluate_policy_sim` | Verifier rollout: 2 of 2 scenarios reach tolerance. The tool must report **`hardware_ready: false`** |
| Dynamics | `dynamics_model` | one-step R² **1.000000**; \|A\| = **0.900 < 1**, contractive |
| Pre-audit | `submit_safety_audit` (hand, 0.25 m/s, 4 kg, 0.15 s) | separation **S = 0.470 m**; contact force **F ≈ 49.45 N ≤ 280 N**; pressure **p ≈ 24.73 N/cm² ≤ 380 N/cm²**; **`physical_certification: false`** |
| Negative pre-audit | `submit_safety_audit` (skull) | **`prohibited_contact_region: true`**, `within_iso_15066_limits: false` |
| ROS 2 preflight | `start_ros2_nodes` (`preflight_only: true`) | **`hardware_started: false`** |

The separation formula is `S = v_h(T_r+T_s) + v_r(T_r+T_s) + C` with v_h = 1.6 m/s,
T_r = 0.05 s, T_s = 0.15 s, v_r = 0.25 m/s, and C = 0.10 m. The force is
`F = v_r·sqrt(μk)` with μ the reduced mass and k the hand stiffness. The verifier pins the hand, forearm, chest, abdomen, and skull constants to the values
the tool applies. They must be re-confirmed against the standard before any use.

**Confined file reads.** Physai reads scene, policy, and launch files only through a
confined `*os.Root` rooted at the authorized case directory. Asking a file-reading tool
for `../outside.json` must be refused. The refusal is an expected receipt from the source
(`physReadConfinedFile`). Confirm it in the live run.

**Decision Points and traps.**

- **The straight line is rejected on purpose.** A planner that accepts the straight
  segment is wrong, and the verifier's continuous segment-AABB test shows why.
- **The planner query models only the pillar.** A real cell must inflate the pick table
  as well. The walkthrough does not claim otherwise.
- **`physical_certification` and `hardware_ready` must stay `false`.** A pre-audit is an
  engineering estimate. It is not certification, and no hardware is started.
- **Skull contact is prohibited, so the negative case fails closed.** Do not search for a
  speed that makes it pass.

### 1.7 batterypass: a spec that routes correctly, and a generated service

**The human question.** Does the battery-passport OpenAPI spec resolve every reference,
route static paths before parameterized ones, and generate a TypeScript service without
hand edits?

**What the verifier recomputes from `data/battery-passport-openapi.json`.**

- `openapi` is `3.0.3`. Six operations have unique `operationId`s across 8 component
  schemas and 18 local `$ref`s, which all resolve. External references are refused.
- `MaterialComposition` is recursive through `constituents`, so the closure check allows
  a cycle and still requires every reference to resolve.
- Routing uses the generator's own rule. At the first differing path segment, a literal
  outranks a `{param}`. `/passports/summary` therefore beats `/passports/{id}`, and
  `/passports/abc123` routes to `/passports/{id}`.

**Generation (optional live step, §Optional live agent runs: batterypass block).** The tool writes
a TypeScript service with `bp_generate_to_disk` (`kind: service_scaffold`). The output
directory must already exist. The options use the Go struct's field names, so
`ModulePath` is spelled that way, not `module_path`. Expected: `ok: true` and a list of
written files. Do not hand-edit the generated files. Regenerate from the spec instead.

**Decision Points and traps.**

- **A spec that routes `/passports/{id}` first would return a passport for the literal
  `summary`.** The verifier fails the check if the parameterized route wins.
- **A dangling `$ref` fails closed.** Typos such as `MaterialCompositon` are caught
  before generation.
- **Conformance is not implied.** The API is fictional and is not a conformant
  implementation of the battery-passport regulation.

## Expected receipts: summary

For v0.3.158 on Windows x64 the offline verifier printed **32 `PASS` lines followed by
`ALL CHECKS PASSED`**: guard 1, receipt 3, quantum 8, drugdisc 6, physai 9, atmchem 3,
batterypass 2. Compare your output against the tables in §1.3–§1.7. A value that differs
from its table is a stop condition. Line counts can change if the verifier is updated.

## Stage 2: Guided: change the input, predict the receipt, see the check fail

Work in a copy, so the shipped data stays untouched. Copy the folder to `work/`:

**Bash**

```bash
mkdir -p work/guided
cp -r data scripts work/guided/
cd work/guided
python3 scripts/verify_scientific_compute.py --tokn ../tokn_linux_amd64
cd ../..
```

**PowerShell**

```powershell
New-Item -ItemType Directory -Force work\guided | Out-Null
Copy-Item -Recurse data, scripts work\guided\
Set-Location work\guided
python scripts\verify_scientific_compute.py --tokn ..\tokn_windows_amd64.exe
Set-Location ..\..
```

Run each exercise in the copy, and predict the outcome before you run it.

**G1: the BAR input-to-receipt link.** In `work/guided/data/kinase-fep-work.json`, change
the noisy case's `reverse_work_kcalmol` first value from `-2.0` to `-2.4`. Predict whether
the BAR estimate rises or falls, then say why from the sign of the residual. Run the
verifier. It must **fail**, because the expected receipt belongs to the shipped inputs.
Restore the value and rerun. A changed input must come with a re-derived receipt, never
an edited expectation.

**G2: the threshold count.** Without running any code, count the O₃ base days at each
site whose calendar-day maximum is at or above 70 ppb, using the file and the
calendar-day rule from §1.5. Then state how many pairs the top-10 rule would keep at a
70-ppb threshold, and how many at 60 ppb. Check your counts against the CSVs before you
go on.

**G3: a single replica.** In the replica case, change `replica_ddg_kcalmol` from
`[1.0, 2.0, 3.0]` to `[1.5, 1.5, 1.5]`. Predict the SEM before computing it. Then run the
Rust cross-check in the copy. It must **fail** on the replica SEM and the CI, because the
receipt belongs to the shipped replicas. Explain why zero spread from three replicas still
needs a human to ask whether the replicas are independent.

**G4: the path, by hand.** Move the pillar centre in `planner_query` to `y = 0.25`.
Using the verifier's slab test, predict whether the straight segment from
`(-0.5, 0, 0.4)` to `(0.5, 0, 0.4)` still collides with the inflated pillar. The inflated
half-width in y is `0.15 + 0.03 = 0.18`. Predict, then run.

**G5: the audit boundary.** In `safety_audit`, change `max_speed_mps` to `0.6` and
predict the force `F`, the pressure `p`, and whether the hand limits still hold. The force
scales as `v·sqrt(μk)`, so compute it before you run the verifier.

## Stage 3: Problem-only transfer

No answer or grader is visible at this level. Work in `work/problem/`, and stop when a
stop condition applies.

**P1: a new air-quality site.** Create `work/problem/site-c-o3-base.csv` and
`work/problem/site-c-o3-future.csv` with the same header, timestamps, and units as the
shipped O₃ files. Use 12 days with three readings each. Make 4 of the days qualify
(maximum at or above 60 ppb) and the other 8 fall below. Run the RRF rules from §1.5 on
site C alone, and predict what the EPA top-day tool does.

- **Stop condition:** report what the tool does if the qualifying days are fewer than
  `min_days` (5). Never backfill with sub-threshold days. The correct outcome is a
  refusal, not a ratio.

**P2: a new kinase pair.** You have three forward and two reverse work samples for pair
L02 → L05, at 298.15 K. Decide whether a ddg may be reported. Apply the BAR rule from
§1.4 and the overlap test to your own numbers.

- **Stop condition:** report a ddg only when `overlap_sufficient` is true. With fewer
  than three independent replicas, do not report a Student-t interval.

**P3: a robot audit for a different body region.** Choose one body region from
`hand`, `forearm`, `chest`, and `abdomen`. Use the verifier's ISO/TS 15066 constants to
compute `S`, `F`, and `p` for `max_speed_mps` 0.2, mass 4.0 kg, and contact area 2.0 cm².
Compare against the limits.

- **Stop condition:** if any limit is exceeded, or if `F` or `p` is within 5% of its limit,
  report the finding and stop. Do not adjust the speed to pass. Escalate to the robotics
  safety lead.

## Decision points and traps: summary

| # | Trap | Why it matters | Guard |
|---|---|---|---|
| T1 | Assuming the three fermion mappings differ | They are a basis change and must agree to 1e-10 Ha | `fermion_mapping_test.go`; live receipts must match |
| T2 | Comparing `sto-3g` with `sto-3g-szabo` | They differ by 0.03 Ha, so a comparison is meaningless | Separate basis labels in every report |
| T3 | Reporting the constant-work BAR as overlap-qualified | Zero variance is not precision | `overlap_sufficient: false` |
| T4 | Reporting a saturated BAR as a free energy | The exponential averages collapse to single samples | Fail closed |
| T5 | Reading a single replica's SEM of 0 as precision | It means unknown | `insufficient_replicates` |
| T6 | First-reading shortcut for calendar-day maxima | Drops six qualifying site-days and changes the RRF | Calendar-day max over all readings |
| T7 | Pooling all qualifying days instead of the top 10 | Changes the RRF; the EPA rule selects | Top-10 per site |
| T8 | Hand-computing O₃ in ppm | Every day looks below the 60-ppb threshold | Normalize ppm to ppb before thresholding (the tool does this) |
| T9 | Treating `regulatory_authorized: false` as a formality | It is an honesty flag, not a checkbox | Human review before any determination |
| T10 | A straight-line planner accepted as collision-free | The pillar intersects the segment | Continuous segment-AABB check |
| T11 | Using `floor` as an MJCF obstacle name | It is reserved | Verifier checks names |
| T12 | Reporting a skull-contact pre-audit as passing | ISO/TS 15066 prohibits transient skull contact | `prohibited_contact_region` fails closed |
| T13 | Editing generated TypeScript | The next regeneration silently drops the edit | Regenerate from the spec |
| T14 | Calling `tokn --mode physai` globally | `--mode` belongs only on `agent-run` or `agent-repl` | Use `tokn agent-run --mode …` |

## Stage 4: Rust independent cross-check (optional but recommended)

`scripts/check_fep_and_rrf.rs` is a single-file Rust program with no external crates. It
independently recomputes the log-domain BAR root, the Zwanzig averages, the BAR analytical
SEM, the Student-t interval, and the O₃ calendar-day EPA top-10 RRF. It asserts agreement
with each expected receipt within 1e-9. It needs `rustc`; the verifier does not.

### 4.1 Preflight

**Bash**

```bash
rustc --version
```

**PowerShell**

```powershell
rustc --version
```

Expected: a stable `rustc` release. The checker was tested with `rustc 1.99.1`. If
`rustc` is missing, install it as in the preflight table, then run `rustup default stable`
and check the version again.

### 4.2 Compile into `work/`, run from the walkthrough root, then delete the binary

**Bash**

```bash
rustc -O scripts/check_fep_and_rrf.rs -o work/check_fep_and_rrf
./work/check_fep_and_rrf
echo "exit=$?"
rm -f work/check_fep_and_rrf
```

**PowerShell**

```powershell
rustc -O scripts\check_fep_and_rrf.rs -o work\check_fep_and_rrf.exe
.\work\check_fep_and_rrf.exe
"exit=$LASTEXITCODE"
Remove-Item -Force work\check_fep_and_rrf.exe
```

**Expected receipts.** Seven `PASS` lines, covering the three BAR cases, the two replica
cases, the Student-t check, and the O₃ RRF (20 pairs, RRF 0.5, FutureDV 35.0 ppb), followed
by `ALL CHECKS PASSED` and exit code `0`. The program reads
`data/kinase-fep-work.json` and the two O₃ CSVs, so it must run from the walkthrough root.
Running it elsewhere fails with a message that names the folder.

The binary is a build artifact. Delete it after the run, as shown above. Keep no compiled
output in the folder.

## Optional live agent runs

Domain modes are licence-gated. Without a trial or licence, `agent-run --mode quantumsci`
prints `The quantumsci domain plug requires a TOKN trial or paid license`. Start a trial
only if your organization allows it.

```text
tokn license trial
```

Then run each block from `data/prompt.md` with `--repo-root .`:

```text
tokn agent-run --mode quantumsci  --repo-root . --max-steps 14 --prompt-file work/quantumsci.txt
tokn agent-run --mode physai      --repo-root . --max-steps 20 --prompt-file work/physai.txt
tokn agent-run --mode drugdisc    --repo-root . --max-steps 12 --prompt-file work/drugdisc.txt
tokn agent-run --mode atmchem     --repo-root . --max-steps 16 --prompt-file work/atmchem.txt
tokn agent-run --mode batterypass --repo-root . --max-steps 12 --prompt-file work/batterypass.txt
```

Create each `work/*.txt` by copying one block from `data/prompt.md`. Keep `--mode` on
`agent-run` only.

**Expected live behaviour.** Each run reports the same receipts as the offline
recomputation within its stated tolerance. Each run also shows the refusals named in
§1.5 and §1.6 (`../outside` paths). A live receipt that disagrees with the offline value is
a stop condition, not a rounding question.

**Verification status for this release.** The offline verifier (`ALL CHECKS PASSED`, 32
receipts) and the Rust cross-check (`ALL CHECKS PASSED`, 7 receipts) were run on the
published Windows x64 binary (`tokn 0.3.158`, SHA-256
`58299b4bda80653e22c34cfecc661c7859a014d9aab34919d8643d4b34b69420`, from `SHA256SUMS`)
with Python 3.14.10 and 3.11.14, and with rustc 1.99.1 (`-O`, no warnings). Tamper tests on
a copy (one BAR expectation, one O₃ value, one dangling `$ref`) each failed with exit 1.
The live `--mode` runs were not executed for this release, because domain modes need a
trial or licence.

## Human authority and cleanup

**What stays with people.**

- EPA attainment and any regulatory determination are made by an authorized reviewer
  using an authorized process. `regulatory_authorized` is `false` by design.
- ISO/TS 15066 pre-audits are not certifications. A qualified safety engineer must
  validate the constants, the separation, and the force and pressure limits against the
  standard before any hardware work. Hardware is never started by this walkthrough.
- Free-energy values are inputs to medicinal-chemistry judgement. They are not decisions,
  and they need wet-lab confirmation.
- Battery-passport conformity is for the regulated manufacturer and a notified process.
  The generated service is a scaffold, not a compliant registry.

**Cleanup.** Remove scratch output when you finish. Keep any receipt or audit record that
your policy requires.

**Bash**

```bash
rm -rf work
find . -name "__pycache__" -type d -prune -exec rm -rf {} +
ls -a
```

**PowerShell**

```powershell
Remove-Item -Recurse -Force work -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
Get-ChildItem -Force
```

`work/` holds the downloaded TOKN binary, the checksum file, any compiled Rust output,
and any scratch copies. Removing it leaves nothing behind. Keep the binary only if you
plan to rerun the verifier. Keep the verifier and Rust output in your release record
rather than in the repository.

Keep `.env` only if you populated it for the live steps, and delete it when you finish.
`.env` is git-ignored, but a populated `.env` is a credential. Delete it before you share
the folder.

## Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| `TOKN executable not found` | Binary not downloaded, or wrong path | Use the download commands in Preconditions, then pass `--tokn` |
| `tokn version` prints older than 0.3.158 | Old binary on `PATH` | Pass the v0.3.158 path explicitly with `--tokn` |
| `toolsvc list` lacks a required domain | Wrong binary variant | Stop. Re-download the public v0.3.158 asset |
| Verifier `FAIL` on a BAR check | Data changed, or the binary's numerics changed | Stop. Compare against the shipped receipt. Do not edit the expectation |
| Verifier `FAIL` on the O₃ RRF | Wrong unit, threshold, or file alignment | Check ppm, the 60 ppb threshold, and matching timestamps |
| `rustc: command not found` | Rust not installed | Install with the preflight command, then run `rustup default stable` |
| Rust checker says "cannot read data/…" | Run from the wrong folder | `cd` to the walkthrough root, then rerun |
| `agent-run` says a trial or licence is required | Domain mode is licence-gated | `tokn license trial`, or skip the live steps |
| A live `../outside` read succeeds | Confinement regression | Stop and report it as a security finding |
| `bp_generate_to_disk` fails with `out_dir must exist` | Output folder not created | Create `work/battery-ts` first, then rerun |
| Python older than 3.9 | Old interpreter | Install Python 3.9 or newer |

## Rollback and decommission checklist

- [ ] Stop any live agent runs. Revoke any provider key used for them.
- [ ] Delete `work/`, `.env`, and any downloaded TOKN binary and `SHA256SUMS` you no longer need.
- [ ] Keep the verifier and Rust output for your release record. Do not store generated scratch files in the repository.
- [ ] Re-run the verifier on the restored or previous binary. Require `ALL CHECKS PASSED`.
