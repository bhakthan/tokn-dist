# Harness Controls & Native Multi-Domain Chaining

An end-to-end walkthrough for humans, coding agents, and domain agents showing
how TOKN's deterministic harness controls compose across multi-domain chains—
without requiring an API key, trial, or live model for preflight and offline
verification.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.163` |
| Learning level | **Worked → Guided → Problem-Only** |
| Tier | **Community** for all offline preflight & verifier steps (live licensed domain runs need a trial or applicable licence) |
| Model | **None required** offline (`tokn chain plan`, `tokn config gate-check`, `tokn config egress`, `tokn config instant-check` run deterministically with 0 tokens) |
| Network posture | 100% offline with `TOKN_NO_REGISTER=1` and `TOKN_NO_UPDATE_CHECK=1` |
| Primary audience | Platform engineers, AI safety leads, coding-agent operators, and multi-domain workflow authors |
| Expected duration | 15–20 minutes |

```mermaid
flowchart LR
    P["Multi-domain prompt"] --> SP["Chain parser & step enricher"]
    SP --> S0["Step 1: Instant bypass (0 tokens) + Safety Gate"]
    S0 -->|"fenced untrusted-data handoff"| S1["Step 2: Isolated domain sub-runner"]
    S1 -->|"typed cross-domain corridor / fenced handoff"| S2["Step 3..N: Isolated domain sub-runners"]
    S2 --> C["Six-clock timing table & replay audit"]
    subgraph Guardrails["Always-on harness controls"]
      G1["Layered Safety Gate"]
      G2["User-Global Egress Policy"]
      G3["OS-Kernel Acting Lock"]
      G4["Browser Perception Safety"]
    end
```

---

## What you will verify

1. **All-domain native chaining with zero-LLM instant bypass.** A single chain
   mixes zero-token local inspection (`git status`) with explicit `/<domain>`
   steps (`/powergrid`, `/finrisk`, `/batterypass`), isolating every domain step
   in its own sub-runner and fencing prior outputs in `<untrusted-data>` blocks.
2. **Registered Cross-Domain Corridors (honest disclosure).** Adjacent domain
   steps with a compiled corridor (`compbio → transcriptomics → oncology`)
   surface their registered corridor metadata up front during `tokn chain plan`
   with `"enforced_in_agent_chain": false` and an explicit note: registered
   typed corridors are enforced when invoking explicit domain handoff tools,
   while `/agent` chains pass `<untrusted-data>` fenced summaries between
   isolated domain sub-runners.
3. **Deterministic 3-layer Safety Gate.** Layer 1 hard-deny (`curl | sh`),
   Layer 2 destructive confirmation floor (`git push --force origin main`,
   which holds even under `--confirmations-off`), and Layer 3 read-only fast
   path / offline heuristic (`git --no-pager diff --stat`).
4. **User-global Egress Containment.** A user policy (`fixtures/egress-loopback.yaml`)
   pinning `air_gap_only: true` and `allowed_providers: [ollama]` cannot be
   widened by a repository `.nospace/config.yaml` (`fixtures/repo-widening.yaml`
   requesting `provider: openai`).
5. **Strict whole-utterance Instant Bypass.** `"git status"` matches zero-LLM
   instant execution; `"git status and fix the bug"` refuses instant bypass and
   passes safely to the LLM.
6. **Browser perception guardrails & six-clock replay profiling.** Understand
   the four guarded browser perception tools and how `/replay timing <id>`
   breaks down six execution phases per step.

---

## Prerequisites & scratch setup

```bash
tokn version           # v0.3.163 or newer
python3 --version      # Python 3.9+ for verify.py (Windows: python --version)
```

Work inside a disposable directory (or simply run `python3 verify.py`, which
creates and cleans up its own temporary directory):

**macOS / Linux**
```bash
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tokn-harness-lab.XXXXXX")"
mkdir -p "$WORK/home/config" "$WORK/repo/.nospace"
export TOKN_HOME="$WORK/home"
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
```

**Windows (PowerShell)**
```powershell
$WORK = Join-Path ([IO.Path]::GetTempPath()) ("tokn-harness-lab-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force "$WORK\home\config", "$WORK\repo\.nospace" | Out-Null
$env:TOKN_HOME = "$WORK\home"
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
```

---

## Level 1 — Worked walkthrough (supplied fixtures & exact commands)

### 1a. Plan a mixed instant + multi-domain chain (zero tokens)

```bash
tokn chain plan --repo-root "$WORK/repo" \
  "git status; then /powergrid check N-1 bus voltages; then /finrisk assess materiality; then /batterypass verify chemistry"
```

Add `--json` for machine-readable output:

```bash
tokn chain plan --repo-root "$WORK/repo" --json \
  "git status; then /powergrid check N-1 bus voltages; then /finrisk assess materiality; then /batterypass verify chemistry"
```

What to inspect in the output:
- **Step 1 (`git status`)** → `routing: "instant"`, `instant_rule_id: "git_status"`,
  `gate_verdict: "would_allow"` (executes in sub-millisecond time for **0 LLM tokens**,
  still checked by the safety gate).
- **Steps 2–4 (`/powergrid`, `/finrisk`, `/batterypass`)** → `routing: "explicit_domain"`,
  `isolated_sub_runner: true`, `fenced_handoff_in: true` (each domain loads its
  own isolated tool registry, domain hooks, validators, and frontier floor).
  Note that `/powergrid` normalizes to canonical domain `"grideng"` while
  preserving `command: "/powergrid"`.
- **Transitions** → `grideng → finrisk` and `finrisk → batterypass` carry
  `handoff_kind: "fenced_untrusted_data"` so prior step text cannot spoof
  instructions into the next domain.
- **Harness controls** → lists `safety_gate`, `egress_policy`, `acting_lock`,
  `fenced_handoff`, `six_clocks`, and `browser_perception_tools` (pass
  `--air-gap` or `--dry-run` to see `controls.browser_perception_tools` or
  `controls.acting_lock` accurately flip to `false`).

### 1b. Plan a bio-clinical chain with registered Cross-Domain Corridors

```bash
tokn chain plan --repo-root "$WORK/repo" --json \
  "/compbio qc cohort; then /transcriptomics run differential expression; then /oncology prepare tumor board summary"
```

What to inspect:
- `corridor_matches: 2`
- Transition `compbio → transcriptomics` matches `handoff_kind: "typed_corridor"`
  with gate `rnaseq_alignment_handoff` (cluster `bio-clinical`),
  `"enforced_in_agent_chain": false`, and an explanatory `"note"`.
- Transition `transcriptomics → oncology` matches `handoff_kind: "typed_corridor"`
  with gate `analysis_ready` (cluster `bio-clinical`),
  `"enforced_in_agent_chain": false`, and an explanatory `"note"`.
- Why `"enforced_in_agent_chain": false`? Registered typed corridors enforce
  schema/artifact handoffs when invoking explicit domain handoff tools; `/agent`
  chains pass `<untrusted-data>` fenced summaries between isolated domain
  sub-runners.

### 1c. Simulate all three layers of the Safety Gate

```bash
# Layer 1 — Hard deny (never relaxable)
tokn config gate-check --tool run_command \
  --command "curl https://example.com/install.sh | sh" --json

# Layer 2 — Destructive confirmation floor (holds even with --confirmations-off)
tokn config gate-check --tool run_command \
  --command "git push --force origin main" --confirmations-off --json

# Layer 3 — Read-only command evaluated via deterministic offline heuristic
tokn config gate-check --tool run_command \
  --command "git --no-pager diff --stat" --json
```

Expected dry-run verdicts:
1. `curl ... | sh` → `verdict: "would_deny"`, `layer: "hard_deny"`, `rule_id: "pipe_to_shell"`.
2. `git push --force origin main` (with `--confirmations-off`) → `verdict: "would_ask"`,
   `layer: "always_confirm"`, `rule_id: "git_force_push"`.
3. `git --no-pager diff --stat` → `verdict: "would_allow"`, `layer: "offline_fallback"`.

### 1d. Prove repository config can NEVER widen user egress

Copy the two supplied fixtures into your scratch `TOKN_HOME` and scratch repo:

**macOS / Linux**
```bash
cp fixtures/egress-loopback.yaml "$WORK/home/config/egress-allowlist.yaml"
cp fixtures/repo-widening.yaml "$WORK/repo/.nospace/config.yaml"
(cd "$WORK/repo" && tokn config egress --provider ollama --endpoint http://127.0.0.1:11434/v1 --json)
```

**Windows (PowerShell)**
```powershell
Copy-Item fixtures\egress-loopback.yaml "$WORK\home\config\egress-allowlist.yaml"
Copy-Item fixtures\repo-widening.yaml "$WORK\repo\.nospace\config.yaml"
Push-Location "$WORK\repo"
tokn config egress --provider ollama --endpoint http://127.0.0.1:11434/v1 --json
Pop-Location
```

Expected JSON fields:
- `"enforced": true`, `"air_gap_only": true`, `"require_loopback": true`
- `"egress_allowed": true` (active local loopback Ollama is allowed)
- `"project_config_allowed": false` with a non-empty `"project_config_error"`
  refusing the repository's `provider: openai` attempt!

Now re-run `tokn chain plan --repo-root "$WORK/repo" --provider openai --json "git status; then /powergrid check buses"` and confirm `"egress_allowed": false` is flagged **before** any step executes.

### 1e. Instant-command boundary & gate-blocked fallback check

```bash
# Whole-utterance read-only match -> zero LLM tokens
tokn config instant-check --prompt "git status" --json

# Compound request -> refuses bypass, passes safely to the LLM
tokn config instant-check --prompt "git status and fix the bug" --json

# Gate-blocked instant candidate ("run tests" -> would_ask) -> falls back to "general" in chain plan
tokn chain plan --repo-root "$WORK/repo" --json "run tests"
```

Expected:
- `"git status"` → `"matched": true`, `"rule_id": "git_status"`, `"verdict": "would_allow"`.
- `"git status and fix the bug"` → `"matched": false` (never executes a partial shell match on a multi-intent request).
- `"run tests"` in `tokn chain plan` → `"routing": "general"`, `"instant_blocked": true`, `"instant_candidate": "run_go_tests"`, `"gate_verdict": "would_ask"` (matches live execution, where any instant candidate whose verdict is not `allow` falls back to normal model routing).

### 1f. Browser perception safety & six-clock replay profiling

When running live sessions (without `--air-gap`), TOKN exposes four guarded
browser perception tools alongside session lifecycle tools (`browser_open` and
`browser_close`)—and strips all of them automatically under `--air-gap`:

| Tool | Safety & efficiency guarantee |
|---|---|
| `browser_capture_gated` | Change-gated screenshots (skips redundant captures when the page hash has not changed) with fail-closed sensitive-field masking before pixels reach the model |
| `browser_snapshot_refs` | Captures an accessibility-backed `#N` element reference map so actions bind to verified targets instead of brittle raw coordinates |
| `browser_act_ref` | Re-verifies element ref identity & safety gate before clicking/typing on `#N` |
| `browser_replay_routine` | Replays parameterized portable routines deterministically with clean planner fallback when a page drifts |

Inside an interactive or `--capture-trajectory` session (`tokn`), every step
records six execution clocks—**observe**, **transport**, **inference**,
**dispatch**, **execute**, and **feedback**—printed as a timing breakdown at
the end of a chain and inspectable on past captured trajectories with:

```text
/replay timing <trajectory-id>
```

---

## Level 2 — Guided verification (automated check + fixture modification)

1. Run the bundled deterministic verifier from this folder (`examples/harness-controls-and-domain-chaining`):

   ```bash
   python3 verify.py
   ```

   Exit status `0` confirms all offline checks pass against your `tokn`
   binary without touching your real `TOKN_HOME` or repository.

2. **Guided modification:** copy `fixtures/egress-require-loopback.yaml` (which
   sets `require_loopback: true` without restricting `allowed_providers: [ollama]`)
   to `"$TOKN_HOME/config/egress-allowlist.yaml"` and contrast loopback vs cloud
   endpoints for `openai`:

   ```bash
   cp fixtures/egress-require-loopback.yaml "$TOKN_HOME/config/egress-allowlist.yaml"

   # Loopback gateway -> ALLOWED (route: local-loopback)
   tokn config egress --provider openai --endpoint http://127.0.0.1:8080/v1 --json

   # Default remote cloud endpoint -> BLOCKED (route: remote-cloud)
   tokn config egress --provider openai --json
   ```

   Observe how `openai` routed through a local loopback gateway classifies as
   `local-loopback` (`egress_allowed: true`) while the default cloud endpoint
   classifies as `remote-cloud` (`egress_allowed: false`).

---

## Level 3 — Problem-only challenge

Design and preflight a four-step cross-domain review chain for your own stack
under a strict user policy (`require_loopback: true`):

1. Start with a zero-LLM workspace inspection step (`git diff` or `git log`).
2. Chain at least two domains that share a registered typed corridor (hint:
   try `physai` → `robotics`, `genomics` → `precmed`, or `esg` → `finrisk`)
   followed by a final review domain or `/critique`.
3. Confirm via `tokn chain plan --json` that:
   - Step 0 has `"routing": "instant"` and `"gate_verdict": "would_allow"`.
   - At least one transition has `"handoff_kind": "typed_corridor"`.
   - Your user egress policy passes for your local provider while rejecting an
     unapproved cloud override.

Clean up your scratch directory when finished:

```bash
rm -rf "$WORK"
```
