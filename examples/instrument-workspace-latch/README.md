# Calm Front Door & Explicit Workspace Latch

**Scenario — Alder & Meridian Engineering:** Your operations team just inherited
four very different client repositories on disk: a coastal forestry GIS parcel,
an EU EV battery passport RDF bundle, a molecular tumor-board variant drop, and
a noisy Go service repo containing developer debug files and documentation. You
want TOKN to identify the right domain — or cross-domain **corridor** — for each
folder deterministically (**0 LLM tokens**, **< 10 ms**, **100% offline**)
without ever silently activating domain hooks or misclassifying developer
artifacts.

This Community walkthrough targets **TOKN v0.3.174+**. Steps 1–6 run 100%
offline via `tokn instrument` (`instrument/v1`) with no API key, no trial or
license requirement, and zero model calls. Step 7 guides you through the
interactive REPL's **Calm Four-Verb Front Door** (`/latch`, `/inspect`,
`/challenge`, `/seal`, plus `/posture`), and Step 8 gives you a self-directed
header-sniffing challenge.

> **First time using TOKN? Three words in plain English:**
> - **Latch** = scan a folder's file names locally (0 tokens) and *recommend* the matching TOKN domain without turning anything on until you say `/latch apply`.
> - **Corridor** = an ordered multi-domain path (for example `genomics → precmed → oncology`) where safety labels and confidence ceilings stay locked across handoffs.
> - **Zero-LLM** = runs purely in Go on your machine in a few milliseconds — no model call, no API key, no internet.

## What's in this folder

```text
instrument-workspace-latch/
├── workspaces/
│   ├── forestry-parcel/
│   │   ├── coastal_canopy.geojson    # Synthetic GeoJSON parcel polygon (triggers geospatial)
│   │   └── projection_notes.txt      # Survey context on EPSG:3857 vs EPSG:3035 area checks
│   ├── tumor-board/
│   │   └── sample_variants.vcf       # Synthetic VCFv4.2 variant row (genomics -> precmed corridor)
│   ├── eu-battery/
│   │   └── battery_passport.ttl      # Synthetic RDF Turtle EV battery passport (batterypass -> esg)
│   └── noisy-dev-repo/
│       ├── app_symbols.pdb           # MSVC MSF 7.00 debug-symbol decoy (rejected by header sniff)
│       ├── team_contact.vcf          # vCard contact card decoy (rejected by header sniff)
│       ├── docs/
│       │   └── batterypass.md        # Markdown doc inside docs/ (skipped by directory filter)
│       └── main.go                   # Plain Go service placeholder (returns kind: "none")
├── verify.py                         # Standard-library automated verifier for Steps 1–6
├── .env.example                      # Offline flags + optional sovereignty & provider placeholders
└── .gitignore                        # Keeps .nospace/, .tokn/, work/, and scratch files out of git
```

### Workspace summary

| Workspace | Signals present | Without `--prompt` | With task `--prompt` | Why |
|---|---|---|---|---|
| `workspaces/forestry-parcel` | `coastal_canopy.geojson` | `single` → `geospatial` | `single` → `geospatial` | GeoJSON extension matches geospatial dataset |
| `workspaces/eu-battery` | `battery_passport.ttl` | `single` → `batterypass` | `corridor` → `batterypass → esg` (`batterypass`) | Battery passport + `Scope 3` / `GHG` prompt links ESG corridor |
| `workspaces/tumor-board` | `sample_variants.vcf` (`##fileformat=VCFv4.2`) | `single` → `genomics` | `corridor` → `genomics → precmed → oncology` (`precmed`) | Valid VCF header + clinical/DPYD prompt elevates to precision medicine corridor |
| `workspaces/noisy-dev-repo` | MSVC `.pdb`, vCard `.vcf`, `docs/batterypass.md`, `main.go` | `none` | `none` | Ambiguous headers sniffed & rejected; `docs/` skipped |

---

## Geometric Grammar at a Glance

TOKN's Calibrated Instrument uses a compact five-sigil visual grammar so you can
tell at a glance what was **verified** versus **claimed prose**, and which
**boundaries** or **sovereignty floors** held during a turn:

| Sigil | ASCII fallback (`TOKN_ASCII=1`) | Meaning | Where you see it |
|---|---|---|---|
| `◈` | `*` | Instrument / mode identity | Turn receipt prefix & `/inspect` HUD |
| `◆` | `+` | Verified evidence / deterministic 0-token check | Proof summaries, grounded claims, `◆ 0 tok deterministic` |
| `◇` | `o` | Unverified prose or confidence ceiling (`cap`) | Unverified claim counts & `◇ cap 0.60` ceilings |
| `▮` | `!` | Held boundary (**detent**) | Blocked or held safety/domain gate (`▮ 1 held`, `/inspect detents`) |
| `◎` | `@` | Active sovereignty residency floor | Regional boundary indicator (`◎ DE`, `/inspect corridor`) |

---

## Setup (offline mode)

Run these commands from `examples/instrument-workspace-latch/` after
[installing TOKN](../../README.md). Disable startup registration and update
checks for clean offline runs:

```sh
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
```

PowerShell:

```powershell
$env:TOKN_NO_REGISTER = '1'; $env:TOKN_NO_UPDATE_CHECK = '1'
```

> **Tip (keep the example folder spotless):** TOKN writes a session log under
> `.tokn/logs/` in the current working directory unless you redirect it with
> `TOKN_LOG_FILE=/tmp/tokn-latch.log` (or `$env:TOKN_LOG_FILE = "$env:TEMP\tokn-latch.log"`
> on Windows). `.gitignore` already excludes `.tokn/` and `.nospace/`.

---

## Step 1 — Inspect instrument baseline & sovereignty posture (`tokn instrument status`)

**Why this matters:** Before letting any agent inspect an inherited client folder
or open a model connection, check that TOKN's deterministic co-processor is
available offline, inspect the three calibration postures (`explore`,
`instrument`, `certified`), and verify how operator sovereignty overlays the
workspace report.

```sh
# 1a. Baseline status against the noisy developer repo
tokn instrument status --repo-root workspaces/noisy-dev-repo
```

Expected output:

```text
TOKN Calibrated Domain Instrument (instrument/v1)
  Zero LLM:    true  |  Offline ready: true
  Sovereignty: OFF (no regional data-residency boundary active)
  Postures:    explore | instrument | certified
  Workspace:   workspaces/noisy-dev-repo
  Latch:       none (no domain was activated)
```

Now turn on Germany data residency (`--sovereignty DE`) against the EU battery
folder and emit machine-readable JSON:

```sh
# 1b. Machine-readable status with a regional data-residency floor
tokn instrument status --sovereignty DE --repo-root workspaces/eu-battery --json
```

Expected key JSON fields:

```json
{
  "contract_version": "instrument/v1",
  "sovereignty": {
    "active": true,
    "policy": {
      "region": "DE",
      "suppress_external_telemetry": true,
      "source": "flag:--sovereignty"
    },
    "profile": {
      "code": "DE",
      "name": "Germany",
      "legal_framework": "GDPR + BDSG + BSI C5",
      "parent_region": "EU",
      "strictness_rank": 30
    }
  },
  "latch": {
    "contract_version": "instrument/v1",
    "repo_root": "workspaces/eu-battery",
    "kind": "single",
    "recommended_domain": "batterypass",
    "zero_llm": true
  },
  "postures": ["explore", "instrument", "certified"],
  "zero_llm": true,
  "offline_ready": true
}
```

Notice that `status` inspected `workspaces/eu-battery` and reported
`recommended_domain: "batterypass"` with **`zero_llm: true`** — and still
activated **zero** domain hooks.

---

## Step 2 — Single-domain latch without a prompt (`forestry-parcel` & `eu-battery`)

**Why this matters:** When you drop into an unfamiliar folder, `tokn instrument latch`
performs a breadth-first, bounded scan (at most depth 2 and 400 entries) over
file names — never sending repository contents to an LLM. It prints a
recommendation plus the exact opt-in command to start that domain.

```sh
# 2a. Coastal forestry parcel (human output + JSON)
tokn instrument latch workspaces/forestry-parcel
tokn instrument latch workspaces/forestry-parcel --json
```

Expected human output:

```text
  Workspace:   workspaces/forestry-parcel
  Domain:      geospatial
  geospatial: coastal_canopy.geojson
    Reason: geospatial dataset
  Suggested:   tokn agent-repl --mode geospatial
```

Expected JSON output:

```json
{
  "contract_version": "instrument/v1",
  "repo_root": "workspaces/forestry-parcel",
  "kind": "single",
  "recommended_domain": "geospatial",
  "candidates": [
    {
      "domain": "geospatial",
      "score": 11,
      "reason": "geospatial dataset",
      "matched_files": ["coastal_canopy.geojson"]
    }
  ],
  "zero_llm": true,
  "duration_ms": 0,
  "suggested_command": "tokn agent-repl --mode geospatial"
}
```

Notice `projection_notes.txt` was **not** read or shipped anywhere; only
`coastal_canopy.geojson` triggered the match. Now check `eu-battery` with no
prompt:

```sh
# 2b. EU battery passport RDF bundle without prompt hint
tokn instrument latch workspaces/eu-battery --json
```

Expect `kind: "single"`, `recommended_domain: "batterypass"`,
`matched_files: ["battery_passport.ttl"]`, and
`suggested_command: "tokn agent-repl --mode batterypass"`.

---

## Step 3 — Multi-domain corridor detection with `--prompt` (`tumor-board` & `eu-battery`)

**Why this matters:** A single `.vcf` variant file could be pure bioinformatics
(`genomics`) or part of a regulated clinical oncology decision (`precmed`).
Passing `--prompt` lets `latch` pair workspace file evidence with your stated
task intent to recommend a **corridor** — an ordered multi-domain pipeline
where safety labels and confidence ceilings flow monotonically downstream —
while **never echoing or storing the prompt text** in the output.

First, run `latch` on `workspaces/tumor-board` **without** `--prompt`:

```sh
# 3a. VCF file alone -> single genomics recommendation
tokn instrument latch workspaces/tumor-board --json
```

Expect `kind: "single"`, `recommended_domain: "genomics"`, and
`matched_files: ["sample_variants.vcf"]`.

Now supply the clinical intent via `--prompt`:

```sh
# 3b. Valid VCF + clinical/DPYD intent -> genomics -> precmed -> oncology corridor
tokn instrument latch workspaces/tumor-board --prompt "Review DPYD clinical tumor variant panel"
tokn instrument latch workspaces/tumor-board --prompt "Review DPYD clinical tumor variant panel" --json
```

Expected human output:

```text
  Workspace:   workspaces/tumor-board
  Corridor:    genomics -> precmed -> oncology (recommended: precmed)
  precmed: sample_variants.vcf
    Reason: clinical variant context
  oncology: (prompt context)
    Reason: clinical variant corridor
  genomics: sample_variants.vcf
    Reason: VCF variants
  Suggested:   tokn agent-repl --mode precmed
```

Expected key JSON fields:

```json
{
  "contract_version": "instrument/v1",
  "repo_root": "workspaces/tumor-board",
  "kind": "corridor",
  "recommended_domain": "precmed",
  "corridor": ["genomics", "precmed", "oncology"],
  "zero_llm": true,
  "suggested_command": "tokn agent-repl --mode precmed"
}
```

Check that neither `"DPYD"` nor `"tumor"` appears anywhere in the JSON response —
the `--prompt` string is evaluated locally and discarded.

Now repeat on `workspaces/eu-battery` with an emissions reporting prompt:

```sh
# 3c. Battery passport + Scope 3 GHG intent -> batterypass -> esg corridor
tokn instrument latch workspaces/eu-battery --prompt "Calculate Scope 3 GHG product carbon footprint" --json
```

Expect `kind: "corridor"`, `recommended_domain: "batterypass"`,
`corridor: ["batterypass", "esg"]`, and
`suggested_command: "tokn agent-repl --mode batterypass"`.

---

## Step 4 — Header-sniffing & documentation exclusion (`noisy-dev-repo`)

**Why this matters:** Real developer repos constantly collide on file
extensions: Windows/MSVC debug symbols end in `.pdb` (like Protein Data Bank
structures), vCard address books end in `.vcf` (like genomic Variant Call
Format files), and `docs/` often mentions regulated topics (`batterypass.md`).
False positives here would fire domain safety hooks over ordinary source code.

Inspect `workspaces/noisy-dev-repo`:

```sh
tokn instrument latch workspaces/noisy-dev-repo
tokn instrument latch workspaces/noisy-dev-repo --json
tokn instrument latch workspaces/noisy-dev-repo --prompt "Refactor Go service in main.go" --json
```

Expected output:

```text
  Workspace:   workspaces/noisy-dev-repo
  Latch:       none (no domain was activated)
```

```json
{
  "contract_version": "instrument/v1",
  "repo_root": "workspaces/noisy-dev-repo",
  "kind": "none",
  "zero_llm": true,
  "duration_ms": 1
}
```

What happened under the hood:
1. `app_symbols.pdb` starts with `Microsoft C/C++ MSF 7.00` (even with `ATOM  `
   inside the first 512 bytes!), so the bounded 512-byte `.pdb` sniffer rejected
   it as debug symbols rather than `structbio`.
2. `team_contact.vcf` starts with `BEGIN:VCARD`, so the bounded 512-byte `.vcf`
   sniffer rejected it as a contact card rather than `genomics`.
3. `docs/batterypass.md` lives inside `docs/`, which `latch` skips alongside
   `doc`, `wiki`, `website`, `test`, `tests`, `testdata`, `examples`,
   `fixtures`, `.git`, `.github`, `.nospace`, `.tokn`, `node_modules`, and
   `vendor`.

---

## Step 5 — Combine a sovereignty floor with workspace latching (`--sovereignty DE`)

**Why this matters:** Sovereignty residency (`--sovereignty <REGION>` or
`TOKN_SOVEREIGNTY=DE`) is an operator boundary, completely independent of
domain recommendations. Combining both lets European or German teams verify
data residency is enforced **and** inspect domain/corridor readiness in a
single offline check.

```sh
tokn instrument status --sovereignty DE --repo-root workspaces/tumor-board --json
tokn instrument latch workspaces/tumor-board --sovereignty DE --prompt "Review DPYD clinical tumor variant panel" --json
```

PowerShell equivalent using `TOKN_SOVEREIGNTY`:

```powershell
$env:TOKN_SOVEREIGNTY = 'DE'
tokn instrument status --repo-root workspaces/tumor-board --json
tokn instrument latch workspaces/tumor-board --prompt "Review DPYD clinical tumor variant panel" --json
Remove-Item Env:TOKN_SOVEREIGNTY
```

Verify `sovereignty.active` is `true` (`region: "DE"`, `strictness_rank: 30`) in
`status`, and `latch` still yields `corridor: ["genomics", "precmed", "oncology"]`
with `recommended_domain: "precmed"`.

---

## Step 6 — Fail closed on invalid or missing workspaces

**Why this matters:** An instrument co-processor must never guess a directory or
quietly fall back to a parent folder when given a typo or a file path.

```sh
tokn instrument latch workspaces/does-not-exist
tokn instrument latch workspaces/forestry-parcel/coastal_canopy.geojson
```

Both commands exit **non-zero** with an explicit `Error: instrument: check workspace ...`
or `not a directory` message.

---

## Automated Verification (Steps 1–6)

Run the included Python 3.9+ standard-library verifier from this directory:

```sh
python verify.py
```

If `tokn` is not on your `PATH`, pass `--tokn`:

```powershell
python verify.py --tokn C:\path\to\tokn.exe
```

`verify.py` creates an isolated temporary log file, verifies all JSON contracts,
corridor outputs, prompt non-retention, header-sniffer decoys, `--sovereignty DE`,
and fail-closed non-zero exits, and cleans up so zero `.tokn/` or `.nospace/`
artifacts remain.

---

## Step 7 — Guided Walkthrough: The Calm Four-Verb Front Door in `tokn agent-repl`

Once you are ready to work interactively in one of the workspaces, you can try
the Community-tier REPL right away with the built-in offline `mock` provider
(no API key, no external MCP calls, and no trial required for `/latch`,
`/posture`, `/inspect`, `/challenge`, and `/seal`):

```sh
cd workspaces/tumor-board
tokn agent-repl --mode default --mcp-disabled --model-provider mock -m mock
```

> **Note on `/latch apply` into domain modes:** Reading `/latch`, `/latch dismiss`,
> `/latch reset`, `/posture`, `/inspect`, `/challenge`, and `/seal` all work on
> the free Community tier. Switching into a licensed vertical domain such as
> `genomics` or `precmed` via `/latch apply` requires a free 14-day trial
> (`tokn license trial`) or applicable license.

Inside the REPL, TOKN gives you **four verbs** (`/latch`, `/inspect`,
`/challenge`, `/seal`) and **one calibration dial** (`/posture`):

1. **`/latch`** — Scan the workspace at 0 tokens without switching modes:
   - Run `/latch` (or `/latch .`). TOKN detects `sample_variants.vcf` and prints
     `Workspace latch (single, 0 tokens): genomics · VCF variants` followed by
     `No mode changed. Use /latch apply to switch or /latch dismiss to suppress.`
   - Run `/latch dismiss` to silence the suggestion for the current session; run
     `/latch` again to confirm it stays quiet (`No workspace latch recommendation`).
   - Run `/latch reset` to bring suggestions back (`Latch dismissals reset; case restrictions are unchanged.` — notice `reset` restores suggestions only, never weakening taints or sovereignty floors).
   - Run `/latch apply` to **explicitly consent** to switching modes (`Applied workspace latch: genomics`). Only `apply` changes the active domain!

2. **`/posture [explore|instrument|certified]`** — Adjust receipt verbosity without touching tool permissions:
   - Run `/posture` to see your active calibration posture (`explore` is compact
     for general work; `instrument` is the default inside domain modes;
     `certified` keeps full evidence detail visible).
   - Run `/posture certified` to pin the detailed display across subsequent mode
     switches. Notice the confirmation line: sovereignty, domain safety gates,
     and PHI/biosafety hooks remain enforced regardless of posture, and tool
     permissions never change.

3. **`/inspect [json|rail|detents|corridor|proof|save [path]]`** — Read the live instrument state:
   - `/inspect` — renders the live instrument HUD with `◈`, `◆`, `◇`, `▮`, `◎` sigils and token economy.
   - `/inspect rail` — prints the domain lifecycle checkpoint rail showing completed (`✓`), current (`[● STATE]`), and gated (`▮ GATE`) stages.
   - `/inspect detents` — prints held boundary cards (`Reading`, `Limit`, `Authority`, `Unlock`).
   - `/inspect proof` — lists numbered verification and gate outcomes from the latest turn.
   - `/inspect corridor` — inspects accumulated taints (e.g., `PHI`), effective confidence ceilings, and the monotonic sovereignty floor across domain handoffs.
   - `/inspect json` — dumps the machine-readable `TurnEnvelope` + `corridor` JSON snapshot.
   - `/inspect save case-turns.json` — exports the full turn-envelope bundle to disk for offline sealing.

4. **`/challenge [topic]`** — Run a zero-token local evidence check & frame an objection:
   - Run `/challenge` with no arguments (or `/challenge DPYD variant pathogenicity`)
     to check verified vs. unverified counts, fidelity findings, held detents,
     confidence-cap downgrades, and a domain-appropriate counter-argument prompt.

5. **`/seal [--out <path>] [--format html|json|both] [--theme light|dark] [--title <title>]`** — Export a tamper-evident Calibrated Dossier:
   - Run `/seal --out tumor-review.html --format both --theme dark --title "Tumor Board Latch Review"`.
   - TOKN writes `.html` and `.json` dossiers sealed with SHA-256 tamper-detection
     and prints the exact offline verification command:
     ```sh
     tokn instrument verify tumor-review.html
     ```
   - Notice: in `certified` posture, `/seal` reminds you that SHA-256 proves
     tamper-evidence, not authorship — for cryptographic Ed25519 signing, run
     `tokn instrument keygen` and `tokn instrument seal --input <json> --sign-key <key>`.

---

## Step 8 — Your Turn (Problem-Only Challenge): Distinguish Protein `.pdb` vs. Debug `.pdb`

Now design and verify a fifth workspace on your own without copying any template:

**Goal:** Prove that `tokn instrument latch` activates `structbio` for a genuine
structural biology `.pdb` coordinate file while still ignoring an MSVC debug
symbol `.pdb` decoy — and clean up after yourself when done.

1. Create a temporary folder (outside git or inside `work/`, which `.gitignore`
   ignores), e.g., `work/cryo-check/`.
2. Add a file `candidate_fold.pdb` whose first line is a genuine PDB record
   (`HEADER    SYNTHETIC PROTEIN FOLD` followed by an `ATOM  ` record line).
3. Run `tokn instrument latch work/cryo-check --json` and confirm:
   - `kind == "single"`
   - `recommended_domain == "structbio"`
   - `zero_llm == true`
   - `suggested_command == "tokn agent-repl --mode structbio"`
4. Replace `candidate_fold.pdb` with an MSVC debug header (`Microsoft C/C++ MSF 7.00`),
   or add a second file inside a `tests/` subdirectory (`work/cryo-check/tests/fixture.cif`),
   re-run `tokn instrument latch work/cryo-check --json`, and verify `kind == "none"`.
5. Remove `work/` when finished so your working tree stays clean.
