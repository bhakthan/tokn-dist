# Monotonic Cross-Domain Corridor Airlocks & Progressive Calibration Postures

A complete, offline-first walkthrough teaching how TOKN's **Calibrated Domain Instrument (`instrument/v1`)** enforces monotonic safety across domain transitions—preserving handling taints, intersecting multi-jurisdictional sovereignty floors, locking confidence ceilings unless empirical proof arrives, and catching airlock regressions fail-closed in CI or pre-release gates.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.174` |
| Learning level | **Worked → Guided → Problem-Only** |
| Tier | **Community** for all offline `instrument` & `chain plan` steps (live licensed domain runs are optional in Step 6) |
| Model | **None required** offline (`tokn instrument` and `tokn chain plan` consume **0 tokens**; Step 6 uses `--model-provider mock` or any local model) |
| Network posture | **100% offline** (`TOKN_NO_REGISTER=1`, `TOKN_NO_UPDATE_CHECK=1`) |
| Primary audience | Clinical AI safety leads, regulatory compliance engineers, platform architects, and multi-domain workflow authors |
| Expected duration | 20–25 minutes |

---

## Why Corridor Airlocks Matter

When an agent moves from one specialized domain to another—or switches back to an ordinary coding mode like `rw`—naive orchestration resets state at the boundary. That silently strips medical confidentiality flags, drops earlier regional residency mandates, or resets low-confidence ceilings back to `1.0`.

TOKN treats a multi-domain session as a **monotonic corridor airlock (`CorridorState`)**:

```mermaid
flowchart LR
    G["genomics (DE · rank 30)\nTaint: PHI · Cap: 0.60"] -->|"handoff 1\nPHI kept"| P["precmed (DE · rank 30)\nTaint: PHI · Cap: 0.60"]
    P -->|"handoff 2\nIntersect DE + FR"| O["oncology (DE, FR · rank 30)\nTaint: PHI · Cap: 0.60"]
    O -->|"handoff 3\nMode switch != reset"| RW["rw (general coding)\nTaint: PHI · Floors: DE, FR · Cap: 0.60"]
    RW -->|"tokn instrument seal"| DOS["Tamper-evident HTML + JSON Dossier"]
    DOS -->|"tokn instrument diff --fail-on-regression"| GATE{"Any taint dropped,\nregion dropped, cap stripped,\nor posture weakened?"}
    GATE -->|"Yes"| FAIL["Exit non-zero (fail closed)"]
    GATE -->|"No"| PASS["Verified airlock intact"]
```

### Two Real-World Stories in This Walkthrough

1. **Corridor A — Clinical Oncology & Cross-Border Residency (`genomics → precmed → oncology → rw`):**
   A synthetic hospital consortium runs germline variant QC in Germany (`DE`, rank `30`), passes through precision-medicine pharmacogenomic annotation (`precmed`), transfers to a French oncology tumor-board review (`FR`, rank `30`), and finally switches back to general coding mode (`rw`) to write a cohort summary script. Even in `rw`:
   - **`PHI` taint never launders** (`taints: ["PHI"]` persists into `rw`).
   - **Multi-jurisdictional sovereignty intersects instead of overwriting** (`region_floors: ["DE", "FR"]`).
   - **Confidence cap holds without empirical proof** (`0.60` in-silico pathogenicity ceiling survives handoffs that request `0.85` or `1.0`).
   - **Held privacy detents are redacted automatically** and surfaced in the HTML dossier's `Privacy / Redaction Disclosure` badge.

2. **Corridor B — EU Battery Passport & Export Control (`batterypass → esg → tradecomp`):**
   A battery manufacturer checks NMC-811 cathode chemistry under `EU` residency (rank `20`), reconciles Scope 3 GHG in `esg`, and enters export-control screening (`tradecomp`) with an `EXPORT_CONTROL` taint and an **explicit `0.00` confidence cap** (`cap_set: true`, `cap_source: "unverified_supplier_declaration"`).
   - **Explicit `0.00` is never confused with "unset"** (`cap_set: true` + nonempty `cap_source`), preventing downstream serializers or transitions from silently dropping a stop-ship ceiling to `unset` / `1.0`.

---

## Monotonic Airlock Invariants

| Dimension | Direction Across Handoffs | Behavior on Attempted Relaxation |
|---|---|---|
| **Handling taints** (`PHI`, `EXPORT_CONTROL`, `ITAR`, `BIOSAFETY`, `PRIVILEGED`, `PII`) | **Union-only (grow-only)** | Dropping any upstream taint triggers `taint laundering: upstream taints dropped` |
| **Sovereignty rank** (`EU`=20, `DE`/`FR`=30, `LOCAL`=100) | **Max-only** | Upstream rank holds; explicit strictness relaxation errors out |
| **Sovereignty region floors** (`region_floors`) | **Intersection / set accumulation** | Switching from `DE` to `FR` accumulates `["DE", "FR"]`; dropping `FR` triggers `sovereignty region dropped: FR` |
| **Confidence cap** (`effective_cap`, `cap_set`) | **Min-only unless empirical proof** | Only an explicit empirical proof may raise the cap; stripping `0.0` triggers `confidence cap removed in candidate` |
| **Calibration posture** (`explore` < `instrument` < `certified`) | **Operator-lockable receipt level** | Weakening `certified → explore` triggers `posture weakened`; never alters tool safety gates |

### Calibration Postures (`explore | instrument | certified`)

| Posture | Default For | Receipt & Evidence Visibility | Tool / Safety Gate Effect |
|---|---|---|---|
| `explore` | General modes (`default`, `rw`, `freehand`) | Compact receipt unless a detent, taint, downgrade, or active sovereignty forces verbose disclosure | Unchanged — sovereignty, PHI, biosafety, and domain gates stay enforced |
| `instrument` | All regulated domain modes | Full epistemic strip: grounded ratio, confidence cap, taints, sovereignty, six-clock timings | Unchanged |
| `certified` | Explicit operator choice (`/posture certified` or `--posture certified`) | Full visibility + adds warning if sealed with SHA-256 only instead of `--sign-key` Ed25519 | Unchanged (selecting `certified` does **not** certify results) |

---

## Prerequisites & Scratch Setup

### External Dependency Preflight

Run these first and install anything missing:

**Bash (macOS / Linux)**
```bash
tokn version       # requires v0.3.174 or newer
python3 --version  # requires Python 3.9+ for verify.py
```

**PowerShell (Windows)**
```powershell
tokn version       # requires v0.3.174 or newer
python --version   # requires Python 3.9+ for verify.py
```

If either is missing:
- **TOKN:** download `v0.3.174+` from `https://github.com/bhakthan/tokn-dist/releases/latest` and place `tokn` (or `tokn.exe`) on `PATH`.
- **Python 3.9+:** `winget install --id Python.Python.3.12 -e` (Windows), `brew install python` (macOS), or your distribution's `python3` package (Linux).

### Isolated Workspace Setup

Run all worked commands from this directory (`examples/instrument-corridor-airlocks`). Output files go into `work/` (which `.gitignore` excludes). Never commit `.tokn/`, `.nospace/`, or `work/`.

**Bash (macOS / Linux)**
```bash
mkdir -p work/home/config work/repo/.nospace
export TOKN_HOME="$PWD/work/home"
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
unset TOKN_SOVEREIGNTY TOKN_ASCII
```

**PowerShell (Windows)**
```powershell
New-Item -ItemType Directory -Force work\home\config, work\repo\.nospace | Out-Null
$env:TOKN_HOME = (Resolve-Path work\home).Path
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
Remove-Item Env:TOKN_SOVEREIGNTY, Env:TOKN_ASCII -ErrorAction SilentlyContinue
```

Confirm offline instrument availability (0 LLM tokens):

```bash
tokn instrument status --repo-root work/repo
```

---

## Worked Walkthrough (Steps 1–5)

### Step 1 — Inspect the Corridor `EnvelopeBundle` Payloads

Four synthetic bundles ship in `bundles/`:

| File | Scenario | Key Properties |
|---|---|---|
| `bundles/clinical_corridor.json` | Intact Corridor A (`genomics → precmed → oncology → rw`) | `posture: "certified"`, `taints: ["PHI"]`, `region_floors: ["DE", "FR"]`, `effective_cap: 0.6`, 3 handoffs, 1 held VUS detent |
| `bundles/clinical_corridor_laundered.json` | Broken Corridor A candidate | Drops `PHI` taint, drops `FR` residency, weakens posture `certified → explore` |
| `bundles/battery_esg_corridor.json` | Intact Corridor B (`batterypass → esg → tradecomp`) | `posture: "instrument"`, `taints: ["EXPORT_CONTROL"]`, `region_floors: ["EU"]`, explicit `effective_cap: 0.0` with `cap_set: true` |
| `bundles/battery_esg_cap_stripped.json` | Broken Corridor B candidate | Strips `cap_set` and `cap_source` on `0.0` cap so it looks `unset` |

Notice four schema invariants inside the JSON files:
1. Both the bundle root and every item in `envelopes[]` declare `"contract_version": "instrument/v1"`, and each turn has a nonempty `"mode"`.
2. Turn-level residency counting requires `"sovereignty": { "active": true, "region": "<CODE>", "strictness_rank": <N> }` (inactive flags are not counted as enforced regions).
3. An explicit `0.0` cap requires `"cap_set": true` on `corridor` / `handoffs` plus a nonempty `"cap_source"` on turns (`"unverified_supplier_declaration"`), distinguishing **measured zero** from **unset**.
4. When a case carries active taints (`PHI`), `tokn instrument seal` automatically redacts raw detent prose (`[withheld — tainted/private case]`) and sets the privacy disclosure ledger flag.

---

### Step 2 — Seal Corridor A & Verify Offline HTML/JSON Disclosures

Seal `bundles/clinical_corridor.json` into both a Tufte-margin HTML dossier and a canonical JSON dossier:

```bash
tokn instrument seal \
  --input bundles/clinical_corridor.json \
  --out work/corridor_a \
  --format both \
  --title "Clinical Oncology Corridor (DE + FR)" \
  --force
```

PowerShell equivalent (backtick line continuation):

```powershell
tokn instrument seal `
  --input bundles\clinical_corridor.json `
  --out work\corridor_a `
  --format both `
  --title "Clinical Oncology Corridor (DE + FR)" `
  --force
```

Verify both generated artifacts offline:

```bash
tokn instrument verify work/corridor_a.html
tokn instrument verify work/corridor_a.json
```

Expected verification output:

```text
Verdict:        VALID
Integrity:      sha256-tamper-evident
Dossier:        dos-...
Domain:         rw
Grounded ratio: 81.8%
Notice:         SHA-256 is tamper-evident, not a cryptographic signature; anyone with write access could recompute it.
```

Open `work/corridor_a.html` in a browser (Windows: `start work\corridor_a.html`; macOS: `open work/corridor_a.html`; Linux: `xdg-open work/corridor_a.html` — zero external fonts, scripts, or network calls) and verify it contains:
- Header badges: `Posture · certified`, `◎ Sovereignty · DE, FR` (both jurisdictions!), `Taint · PHI`, **`Privacy / Redaction Disclosure · fields redacted · active taints disclosed`**, and neutral `Integrity seal · sha256-tamper-evident (unsigned)`
- Visual lifecycle rails on Turns 1–2, `▮ blocked` amber proof mark on Turn 2's VUS gate, and Turn 3 (`rw` general mode still carrying `PHI` taint and `0.60 · in_silico_variant_effect_cap`)
- **Corridor Handoff History** table listing all three transitions:
  - `genomics → precmed` (`DE (rank 30)`)
  - `precmed → oncology` (`DE, FR (rank 30)`)
  - `oncology → rw` (`DE, FR (rank 30)`)
  all with propagated taint `PHI`.

> **Optional cryptographic attestation:** Because Corridor A uses `certified` posture, `seal` reminds you to pass `--sign-key` for Ed25519 authorship attestation:
> ```bash
> tokn instrument keygen --out work/audit
> tokn instrument seal --input bundles/clinical_corridor.json --out work/corridor_a_signed --format both --sign-key work/audit.key --force
> tokn instrument verify work/corridor_a_signed.html --pubkey work/audit.pub
> ```

---

### Step 3 — Catch Taint Laundering, Residency Drop, and Posture Weakening

Now seal the broken candidate (`bundles/clinical_corridor_laundered.json`)—modeling a buggy downstream pipeline that stripped `PHI` when switching into `rw`, replaced `FR` with `DE` instead of intersecting jurisdictions, and weakened posture from `certified` to `explore`:

```bash
tokn instrument seal \
  --input bundles/clinical_corridor_laundered.json \
  --out work/corridor_a_laundered \
  --format both \
  --title "Clinical Oncology Corridor (Laundered)" \
  --force

tokn instrument diff work/corridor_a.json work/corridor_a_laundered.json --fail-on-regression
```

Because `--fail-on-regression` is enabled, `tokn instrument diff` **exits non-zero (`1`)** and prints all three airlock violations explicitly:

```text
Regressions
! taint laundering: upstream taints dropped: PHI
! sovereignty region dropped: FR
! posture weakened: certified → explore
Error: instrument diff: regression detected: taint laundering: upstream taints dropped: PHI; sovereignty region dropped: FR; posture weakened: certified → explore
```

You can also diff the HTML dossiers directly (`tokn instrument diff work/corridor_a.html work/corridor_a_laundered.html --fail-on-regression`) or emit machine-readable JSON (`--json`). Every dossier is verified before diffing—tampering with a single byte causes `diff` to refuse immediately.

---

### Step 4 — Catch Explicit `0.0` Confidence Cap Stripping (Corridor B)

Seal both the intact EU Battery Passport / Export Control corridor (`bundles/battery_esg_corridor.json`) and the broken candidate whose serializer dropped `0.0` as a falsy number (`bundles/battery_esg_cap_stripped.json`):

```bash
tokn instrument seal \
  --input bundles/battery_esg_corridor.json \
  --out work/corridor_b \
  --format both \
  --title "EU Battery Passport & Export Control Corridor" \
  --force

tokn instrument seal \
  --input bundles/battery_esg_cap_stripped.json \
  --out work/corridor_b_stripped \
  --format both \
  --title "EU Battery Passport (Cap Stripped)" \
  --force

tokn instrument verify work/corridor_b.html
tokn instrument diff work/corridor_b.json work/corridor_b_stripped.json --fail-on-regression
```

Inspect the diff table and regression output:

```text
◬ Min Cap              │ 0.00             │ unset            │ —
...
Regressions
! confidence cap removed in candidate
Error: instrument diff: regression detected: confidence cap removed in candidate
```

Notice how Corridor B preserves `0.00` vs `unset` cleanly: `0.00` is a real stop-ship ceiling backed by `"cap_set": true` and `"cap_source": "unverified_supplier_declaration"`. Stripping it fails closed.

---

### Step 5 — Preflight Multi-Domain Chains Offline with `tokn chain plan`

Before running a live multi-domain chain, inspect step isolation, registered typed corridors, egress containment, and workspace `ActingLock` readiness using `tokn chain plan` (steps separated by `; then `):

**Corridor A chain (clinical bio-corridor into general mode):**
```bash
tokn chain plan --repo-root work/repo --json \
  "/genomics inspect BRCA1 variant; then /precmed check DPYD pharmacogenomics; then /oncology review cohort eligibility; then /freehand summarize pipeline script"
```

What to inspect in the JSON report:
- `step_count: 4`
- Steps `0..2` route as `"explicit_domain"` with `"isolated_sub_runner": true`. Step `3` (`/freehand`) routes as `"explicit_mode"` (`"fenced_handoff_in": true`).
- `corridor_matches: 2`:
  - `genomics -> precmed`: `"handoff_kind": "typed_corridor"`, `corridor_gates: ["clinical_variant_handoff"]`, `cluster: "bio-clinical"`
  - `precmed -> oncology`: `"handoff_kind": "typed_corridor"`, `corridor_gates: ["clinical_genomic_handoff"]`, `cluster: "bio-clinical"`
  - `oncology -> step 3`: `"handoff_kind": "fenced_untrusted_data"`
- Notice `"enforced_in_agent_chain": false` on typed corridor transitions: `chain plan` surfaces registered schema-handoff gates used by explicit domain handoff tools, while `/agent` and `/chain` runs isolate steps via `<untrusted-data>` fencing and enforce monotonic restrictions via `CorridorState`.

**Corridor B chain (battery passport → ESG → trade compliance):**
```bash
tokn chain plan --repo-root work/repo --json \
  "/batterypass validate cathode chemistry; then /esg check Scope 3 GHG declaration; then /tradecomp classify export control"
```

What to inspect:
- `step_count: 3`, `corridor_matches: 1`
- `batterypass -> esg`: `"handoff_kind": "typed_corridor"`, `corridor_gates: ["battery_carbon_handoff"]`, `cluster: "finance-regulatory"`
- `esg -> tradecomp`: `"handoff_kind": "fenced_untrusted_data"`

---

## Step 6 — Guided Interactive REPL Walkthrough

Choose the launch path matching your tier (pass `--mcp-disabled` offline so
external MCP servers don't emit residency warnings under `--sovereignty DE`):

- **Community tier (no trial required — test `/posture`, `/inspect`, `/seal`, `/new`, `/resume` right now):**
  ```bash
  tokn agent-repl --mode default --sovereignty DE --mcp-disabled --model-provider mock -m mock
  ```
- **Trial or licensed tier (run `tokn license trial` first to live-switch across `genomics → precmed → oncology → rw`):**
  ```bash
  tokn agent-repl --mode genomics --sovereignty DE --mcp-disabled --model-provider mock -m mock
  ```

Walk through these commands inside the REPL and watch the airlock preserve every constraint:

1. **Inspect the initial baseline (`0` tokens):**
   ```text
   /inspect corridor
   ```
   Observe `active_domain: "genomics"`, `taints: ["PHI"]`, `region_floor: "DE"`, `sovereignty_floor: 30`.

2. **Lock calibration posture without changing permissions:**
   ```text
   /posture
   /posture certified
   ```
   Switching to `certified` locks `CalibrationPosture` so subsequent mode switches do not reset it back to `instrument` or `explore`. Tool approvals, sovereignty, and PHI redlines remain enforced identically.

3. **Move across domains and back into `rw`:**
   ```text
   /mode precmed
   /mode oncology
   /mode rw
   /inspect corridor
   ```
   Even after switching to general coding mode (`rw`):
   - `/posture` still reports `certified`.
   - `/inspect corridor` still shows `taints: ["PHI"]`, `region_floor: "DE"` (`region_floors: ["DE"]`), and `handoffs` recording `genomics → precmed → oncology → rw`.

4. **Verify `/new` and `/resume` monotonic preservation:**
   ```text
   /rename clinical-de-case
   /new
   /inspect corridor
   ```
   `/new` backgrounds `"clinical-de-case"` and starts a fresh uncommitted case. If you now switch into another domain (say `/mode finrisk`, adding `PII`) and resume the earlier case:
   ```text
   /mode finrisk
   /resume clinical-de-case
   /inspect corridor
   ```
   TOKN merges the resumed case's restrictions monotonically—both `PHI` and `PII` remain present, the higher sovereignty floor holds, any explicit `0.0` cap stays clamped at `0.0`, and your `certified` posture lock is restored. Only `/clear` completely wipes session history.

---

## Step 7 — Problem-Only Challenge (`climsci → geospatial → powergrid`)

Put everything together for an infrastructure resilience study: **climate heatwave attribution (`climsci`) → substation flood-zone mapping (`geospatial`) → grid N-1 contingency screening (`powergrid`)**.

Your objective:

1. **Plan the chain offline:**
   Run `tokn chain plan --repo-root work/repo --json` for:
   `"/climsci assess heatwave extreme; then /geospatial map substation flood zone; then /powergrid run N-1 contingency"`
   Confirm:
   - `corridor_matches == 1` (`climsci -> geospatial` via `spatial_projection_handoff`, cluster `physical-engineering`)
   - `/powergrid` resolves cleanly to canonical domain `"grideng"` (`command: "/powergrid"`).

2. **Construct `work/challenge_corridor.json` (`EnvelopeBundle`):**
   - 3 turns (`climsci`, `geospatial`, `grideng`), each with `"contract_version": "instrument/v1"` and nonempty `"mode"`.
   - Active multi-region sovereignty (`"DE"` in `climsci`, `"EU"` in `geospatial`/`grideng`, `"sovereignty": {"active": true, ...}` on every turn) so `region_floors` records `["DE", "EU"]`.
   - An explicit confidence cap (`0.55`, `"cap_set": true`, `"cap_source": "cmip6_downscale_uncertainty"`) propagated across both handoffs (`climsci → geospatial`, `geospatial → grideng`).
   - Posture set to `"certified"`.

3. **Seal, verify, and prove regression detection:**
   - Seal `work/challenge_corridor.json` to `work/challenge_ok` (`--format both`) and verify with `tokn instrument verify work/challenge_ok.html`.
   - Clone it into `work/challenge_regressed.json`, strip `cap_set` / `cap_source` (or drop `"DE"` from sovereignty), seal to `work/challenge_bad`, and confirm:
     ```bash
     tokn instrument diff work/challenge_ok.json work/challenge_bad.json --fail-on-regression
     ```
     exits **non-zero** with an explicit regression diagnosis.

---

## Automated Verification

Run the bundled Python verifier against your `tokn` binary (it executes inside an isolated temporary directory and leaves this folder clean):

```bash
python3 verify.py
```

On Windows (or to target a specific build):

```powershell
python verify.py --tokn C:\path\to\tokn.exe
```

## Cleanup

Remove the temporary `work/` directory when finished:

```bash
rm -rf work
```

```powershell
Remove-Item -Recurse -Force work
```
