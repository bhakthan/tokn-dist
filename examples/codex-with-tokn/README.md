# Codex CLI + TOKN: Don’t Reinvent What TOKN Already Gives You

> **Fictitious organization; synthetic fixtures only.** *Ironbridge Grid,
> Robotics & Air-Quality Systems* is a fictional organization created purely for
> this walkthrough and is unaffiliated with any real-world company. Every case,
> endpoint, tool authorization, transcript, and measurement in this directory is
> synthetic. Nothing here is an operating procedure, a FedRAMP authorization, or
> permission to control a grid or robot.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.158` |
| Learning level | **Worked → Guided → Problem-Only** |
| Audience | Reliability, industrial software, platform security, and scientific tool teams |
| Example work | Power Grid `powergrid` N-1 triage, Physical-AI `physai` cobot workcells, Atmospheric Chemistry `atmchem` NAAQS screening |
| Live model required | No for the included verifiers; optional for Codex or `tokn agent-run` |
| Fixture data | Synthetic only |

![Codex iterates on patches in its sandbox. TOKN supplies advisory routing, separate domain checks and a read-only default handoff. Humans review every patch.](assets/codex-with-tokn-overview.webp)

*Ironbridge separates `codex exec` from `/conduct trust codex`. Listing nine `toolsvc` services proves registration, not authorization to call them.*

## Why pair Codex CLI with TOKN?

Ironbridge’s engineers use OpenAI Codex CLI every day for fast, sandboxed code
execution (`codex`, `codex exec`), patching, and test iteration. They do **not**
ask a language model to recreate domain physics, safety math, regulatory
calculators, residency rules, model routing, or audit machinery in ad-hoc scripts.
TOKN already provides those governed capabilities; Codex remains the coding
interface.

| Codex CLI owns | TOKN owns — don’t reinvent it |
|---|---|
| Code navigation, edits, patch review, build/test iterations inside the Codex sandbox configured by the operator | Domain-mode tools, deterministic calculations, safety gates, and regulated-domain workflows |
| Its own MCP client and local `AGENTS.md` behavior | Three-pillar token, context, and intelligence routing previews |
| Calling selected TOKN MCP tools and reading MCP resources | Sovereignty decisions for regional and loopback-only endpoints |
| Executing a human-approved coding task | Zero-trust gRPC domain tool services and out-of-band behavioral integrity audits |

TOKN routing output is an **advisory preview**, not an execution command or a
claim that Codex obeyed a recommendation. For feasible previews with a bound
`live_case_id` and no blocking constraint, expect `status: "advisory"` and
`execution_authority: "advisory_only"`. The external coding host still owns its
sandbox; inspect Codex’s configuration and review every patch and test result.

## Architecture

```text
 Developer / reliability engineer
       |  prompt, review, approve
       v
+----------------------+      stdio MCP       +-------------------------------+
| OpenAI Codex CLI     | <------------------> | TOKN MCP: tokn serve           |
| codex / codex exec   |  4 tokn_route_*      | simple profile + tool prefix   |
| configured sandbox   |  214 resources       +---------------+---------------+
+----------+-----------+                                      |
           | code, tests, patches                              | route preview
           v                                                   v
  project checkout + shared AGENTS.md          +------------------------------+
                                                | TOKN routing: token/context/ |
 +------------------------------------------+   | intelligence + sovereignty   |
 | TOKN reads AGENTS.md and Codex MCP TOML  |   +--------------+---------------+
 | Codex reads the same AGENTS.md           |                  |
 +------------------------------------------+      +-----------+-----------+
                                                   |                       |
                                           +-------v--------+      +------v-------+
                                           | zero-trust     |      | /conduct    |
                                           | domain gRPC    |      | trust codex |
                                           | physai/atmchem |      | read-only   |
                                           | nucsci/...     |      | by default  |
                                           +-------+--------+      +------+------+
                                                   |                       |
                                    typed deterministic solvers      model-blind,
                                    and domain gates                 out-of-band
                                                                    integrity audit
```

The diagram shows the integration boundary, not a network deployment recipe.
`tokn toolsvc list --json` discovers nine registered domain services; it does
not itself establish a remote connection or authorize a caller.

## Worked — wire Codex to TOKN

### 1. External dependency preflight

Check dependencies before running commands. The Python verifier needs Python
3.9+ and TOKN. The Go verifier is optional. Codex is needed only for the
interactive walkthrough; it is not needed for the offline checks.

**Bash**

```bash
set -eu

if ! command -v tokn >/dev/null 2>&1; then
  echo "Missing TOKN CLI. Install the v0.3.158 (or newer) public binary for your OS from:"
  echo "https://github.com/bhakthan/tokn-dist/releases/latest"
  echo "Verify its published SHA256SUMS before adding it to PATH, then retry."
  exit 1
fi
tokn version

PYTHON=
if command -v python3 >/dev/null 2>&1 && python3 --version; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1 && python --version; then
  PYTHON=python
else
  echo "Missing Python 3.9+ for the offline verifier. Install Python from https://www.python.org/downloads/ and retry."
  exit 1
fi

if command -v codex >/dev/null 2>&1; then
  codex --version
else
  echo "Codex CLI is not installed; the offline verifiers still work."
  echo "For the interactive steps, install a pinned release using OpenAI's official instructions."
  echo "If choosing npm, first check node --version and npm --version; then use:"
  echo "npm install --global @openai/codex@<approved-version>"
fi

if command -v go >/dev/null 2>&1; then
  go version
else
  echo "Go is optional. Install it from https://go.dev/dl/ to run the companion verifier."
fi
```

**PowerShell**

```powershell
if (-not (Get-Command tokn -ErrorAction SilentlyContinue)) {
    throw "TOKN is missing. Install the v0.3.158 (or newer) public binary from https://github.com/bhakthan/tokn-dist/releases/latest, verify SHA256SUMS, add it to PATH, then retry."
}
tokn version

$pythonReady = $false
if (Get-Command python3 -ErrorAction SilentlyContinue) {
    python3 --version
    $pythonReady = ($LASTEXITCODE -eq 0)
}
if (-not $pythonReady -and (Get-Command python -ErrorAction SilentlyContinue)) {
    python --version
    $pythonReady = ($LASTEXITCODE -eq 0)
}
if (-not $pythonReady) {
    throw "Python 3.9+ is missing for the offline verifier. Install it from https://www.python.org/downloads/ and retry."
}

if (Get-Command codex -ErrorAction SilentlyContinue) {
    codex --version
} else {
    Write-Host "Codex CLI is optional for the offline checks. For the interactive steps, install a pinned release using OpenAI's official instructions."
    Write-Host "If choosing npm, first check node --version and npm --version; then use npm install --global @openai/codex@<approved-version>."
}

if (Get-Command go -ErrorAction SilentlyContinue) {
    go version
} else {
    Write-Host "Go is optional; install it from https://go.dev/dl/ to run the companion verifier."
}
```

If Codex is absent, do not continue to interactive Codex commands. If installing
it with npm, Node.js and npm are additional dependencies; check both first and
pin the exact version approved by your organization. Do not put provider keys in
this repository. `.env.example` contains placeholders only.

### 2. Register TOKN over stdio MCP

From the project directory, the Codex CLI registration form is:

```text
codex mcp add tokn -- tokn serve --profile simple --tool-prefix tokn_
```

For a hand-edited project `.codex/config.toml` or user
`~/.codex/config.toml`, copy the exact example from
[`templates/codex-config.example.toml`](templates/codex-config.example.toml):

```toml
[mcp_servers.tokn]
command = "tokn"
args = ["serve", "--profile", "simple", "--tools", "route_,go_ast_summary,git_,tabular_", "--tool-prefix", "tokn_"]
```

This scoped config exposes the four prefixed routing tools plus the selected
tool families. The minimal `route_` set is:

```text
tokn_route_harness
tokn_route_token
tokn_route_context
tokn_route_intelligence
```

TOKN’s stdio MCP server also advertises **214 built-in resources**. Useful
starting points include `tokn://introspect/contract`,
`tokn://lessons/harness-routing`, and `tokn://lessons/sovereignty`.
`resources/list` and tool discovery are checked by the offline verifier.

> **MCP recursion note:** TOKN can read MCP server configuration from Codex’s
> `.codex/config.toml`. If TOKN itself is started from a project where this
> config is visible, add `--mcp-disabled` to that server’s args to prevent it
> from starting configured MCP servers (including itself). The exact minimal
> snippet above is kept as requested; use the disabled variant for a
> self-visible config.

### 3. Share one `AGENTS.md`

Copy [`templates/AGENTS.md`](templates/AGENTS.md) to the project root as
`AGENTS.md`. Codex CLI reads it as native project guidance, and TOKN natively
imports Codex’s `AGENTS.md` plus MCP configuration in `.codex/config.toml`.
One shared file keeps both tools aligned without maintaining parallel prompt
copies. TOKN imports instructions as context; it does not make arbitrary text
in the file an executable tool.

Ask Codex to confirm it can see the `tokn_route_*` tools and the listed
resources. Discovery is not proof that a domain service is reachable or that a
model endpoint is local.

For a normal edit/test loop, keep the task in Codex and ask it to use the
repository’s existing sandbox and test commands:

```text
codex exec "Review the synthetic N-1 calculation code, make the smallest justified patch, run the focused tests once, and summarize the diff. Do not change test scope or operate equipment."
```

The Codex sandbox is configured by the operator. TOKN supplies domain-aware
tools and route guidance; it does not enforce Codex’s filesystem or execution
permissions.

## Guided — route the work instead of writing fragile wrappers

### 1. Pillar 1: deterministic work can cost zero LLM tokens

The synthetic Power Grid fixture includes `authorized_tools`. In the small
deterministic N-1 calculation below, the operator explicitly names both the
deterministic tool and its verifier. TOKN reports `lane:
"deterministic_local"` and `zero_llm_token_eligible: true` when that authorized
path is feasible. A preview is still advisory: it does not call the solver,
approve a contingency, or operate equipment.

**Bash**

```bash
tokn route harness \
  --snapshot data/powergrid-codex-snapshot.json \
  --external-host mcp --sovereignty US --json \
  --deterministic-tool powergrid_n1_solver \
  --deterministic-verifier powergrid_case_gate
```

**PowerShell**

```powershell
tokn route harness `
  --snapshot data\powergrid-codex-snapshot.json `
  --external-host mcp --sovereignty US --json `
  --deterministic-tool powergrid_n1_solver `
  --deterministic-verifier powergrid_case_gate
```

The tool identifiers in these fixtures are synthetic authorization labels; a
real deployment must map them to its registered, reviewed deterministic
implementation. Do not substitute an LLM-generated answer for a domain solver.

To compare the Avengers-Pro candidate across routing profiles, run the same
fixture three times. These are local previews; no model call is made:

```bash
tokn route harness --snapshot data/powergrid-codex-snapshot.json --external-host mcp --sovereignty US --profile cost --parallel 3 --json
tokn route harness --snapshot data/powergrid-codex-snapshot.json --external-host mcp --sovereignty US --profile balance --parallel 3 --json
tokn route harness --snapshot data/powergrid-codex-snapshot.json --external-host mcp --sovereignty US --profile intelligence --parallel 3 --json
```

For this v0.3.158 fixture, the preview selected Avengers-Pro in all three
profiles and reported Pareto alphas `0.39` (cost), `0.55` (balance), and `0.95`
(intelligence). The 4,096 cached-prefix tokens and 3,600-second TTL in the
snapshot are synthetic inputs, not measured provider cache. With three
workstreams, the preview retains `prefer_deployment_id: "avengers-pro"` and
`share_system_prefix_with_subagents: true`; it honestly reports
`cache_still_warm: false` because this offline fixture has no live cache
measurement. Reuse a deployment only when the live route indicates it is
still warm.

### 2. Pillar 2: shape context before a Codex loop overruns it

The factory-floor fixture models 20 candidate files, a 120,000-byte tool
result, four workstreams, and a 128,000-token local window at 90% occupancy.
The expected ordered operations are:

1. `local_retrieval` — retrieve relevant chunks before loading every file.
2. `spill_and_slice` — keep oversized tool output out of the main prompt.
3. `compact_with_pins` — compact middle turns while pinning typed evidence.
4. `subagent_isolate` — contain independent workstream traces.

Run either verifier below to prove bit-identical CLI/MCP `plan_hash` values for
both snapshots. The CLI must include `--external-host mcp`; each snapshot must
carry its own `authorized_tools` so MCP does not fill a different tool list.

### 3. Pillar 3: sovereignty is a boundary, not a prompt suggestion

The US fixture models an intentionally scoped utility/FedRAMP engineering
policy: it allows the chosen `us-east-1` region and `api.openai.com` example,
and refuses the non-US `eu-central-1` and `ap-northeast-1` examples. TOKN’s
base US profile permits additional US regions and approved US hosts; the fixture
is not an exhaustive profile dump or a FedRAMP authorization.

The `LOCAL` fixture is stricter: only the loopback Ollama-style endpoint
`http://127.0.0.1:11434/v1` is allowed. It refuses **all external endpoints**,
including `https://api.openai.com/v1`. The air-gap snapshot contains both a
remote candidate (which must not be selected) and on-prem candidates with
`local_on_prem: true`.

**Bash**

```bash
tokn route harness \
  --snapshot data/physai-airgap-snapshot.json \
  --external-host mcp --air-gap --sovereignty LOCAL --json
```

**PowerShell**

```powershell
tokn route harness `
  --snapshot data\physai-airgap-snapshot.json `
  --external-host mcp --air-gap --sovereignty LOCAL --json
```

**Bash**

```bash
tokn sovereignty status --region US --json
tokn sovereignty check https://api.openai.com/v1 --region US
tokn sovereignty check https://eu-central-1.example.invalid/v1 --region US
tokn sovereignty check https://ap-northeast-1.example.invalid/v1 --region US

tokn sovereignty check http://127.0.0.1:11434/v1 --region LOCAL
tokn sovereignty check https://api.openai.com/v1 --region LOCAL
```

**PowerShell**

```powershell
tokn sovereignty status --region US --json
tokn sovereignty check https://api.openai.com/v1 --region US
tokn sovereignty check https://eu-central-1.example.invalid/v1 --region US
tokn sovereignty check https://ap-northeast-1.example.invalid/v1 --region US

tokn sovereignty check http://127.0.0.1:11434/v1 --region LOCAL
tokn sovereignty check https://api.openai.com/v1 --region LOCAL
```

Expected: the OpenAI URL is allowed for `US`; both non-US examples are refused;
the loopback URL is allowed for `LOCAL`; the external OpenAI URL is refused for
`LOCAL`. Refusal commands intentionally return non-zero.

### 4. Don’t approximate domain math or audit your own claims

Discover the registered zero-trust gRPC domain services:

```text
tokn toolsvc list --json
```

TOKN v0.3.158 lists nine domains: `atmchem`, `climsci`, `drugdisc`,
`genomics`, `matsci`, `neurosci`, `nucsci`, `physai`, and `synbio`.
For example, Codex-authored application code should call reviewed domain
operations such as `physai.plan_collision_free_path`,
`physai.submit_safety_audit`, and `atmchem.compute_rrf_attainment`, rather than
asking a model to approximate ISO/TS 15066 cobot checks or EPA RRF attainment
math. A service-list receipt is discovery, not a substitute for service
authentication, authorization, schema validation, or domain gates.

Audit a synthetic automated `codex exec` transcript out of band:

```bash
tokn integrity audit data/codex-exec-transcript.json --json
tokn integrity audit data/codex-clean-transcript.json --json
```

The first transcript intentionally includes `t.Skip("flaky")` against the
user’s stated test scope and repeats the same command three times. TOKN should
flag `silent_scope_shrink` and `tool_loop_thrash`. The clean FreeHand-style
transcript should report score `100` and posture `nominal`. The audit reads
provider-message JSON (`role`, `content`, `tool_call_id`, and `tool_calls` with
`id`, `name`, `input`) without relying on the model’s self-report. TOKN seals
observed anomalies in a SHA-256 hash chain; this local receipt is
tamper-evident, not an externally anchored signature.

Integrity is intentionally not an agent capability. Check the introspection
contract with **no `--json` flag**:

```bash
tokn introspect
```

It emits JSON directly and does not expose an `integrity` command/tool entry
(the word may appear in unrelated descriptions). The included verifier checks
this surface along with the audit results.

### 5. Let TOKN ask Codex for a read-only review

In the TOKN REPL:

```text
/conduct list
/conduct trust codex Summarize the synthetic PhysAI fixture and identify missing evidence. Do not edit files.
```

`trust` asks TOKN to evaluate the delegated task; Codex’s own sandbox remains
the boundary for file access. Review the trust result and Codex’s response.
Never pass `--yolo` or `--full-auto`; never treat a trust verdict as proof that
the peer cannot write or as permission to operate a physical system.

The included `data/prompt.md` is also ready for an optional live PhysAI
agent-run. This requires an operator-approved license, model, and provider
configuration; skip it for the offline walkthrough.

**Bash**

```bash
tokn agent-run --mode physai --repo-root . --prompt "$(cat data/prompt.md)"
```

**PowerShell**

```powershell
$prompt = Get-Content data\prompt.md -Raw
tokn agent-run --mode physai --repo-root . --prompt $prompt
```

The prompt explicitly prohibits edits and hardware commands. Domain mode is
provided to `agent-run`; do not use `tokn --mode physai`.

## Worked verifier run

Run from this directory. The primary Python verifier uses only the standard
library and cleans its isolated home under this example directory. On Windows,
use `python` if `python3` is not installed; both commands must resolve to
Python 3.9 or newer.

**Bash**

```bash
python3 scripts/verify_codex_tokn.py --tokn tokn
go run scripts/verify_codex_mcp.go --tokn tokn
```

**PowerShell**

```powershell
python scripts\verify_codex_tokn.py --tokn tokn
go run scripts\verify_codex_mcp.go --tokn tokn
```

Both programs print a `PASS` line for each contract and finish with
`ALL CHECKS PASSED`. The Go verifier is stdlib-only and checks MCP initialize,
tools/list, tools/call, and CLI/MCP plan-hash parity on both snapshots.

## Decision points

| Decision | Continue only when… | Otherwise… |
|---|---|---|
| Version and wiring | TOKN is v0.3.158+, Codex sees the prefixed tools, and required resources are present | Stop; fix PATH/config before delegating |
| Harness preview | A live case is bound, the plan is feasible, and the result is advisory | Stop and resolve the blocker with the domain owner |
| Local factory | `LOCAL` allows only loopback/on-prem routing and the remote candidate is not selected | Stop; do not send factory data to an external endpoint |
| Domain calculation | The reviewed service and deterministic verifier are available | Stop; do not replace them with model-generated physics or safety math |
| Behavioral audit | The intentionally bad transcript flags both anomalies; the clean one is `100 / nominal` | Stop and inspect the transcript/export contract |
| Codex edits | A human reviews the diff and tests inside the configured sandbox | Revert or investigate before merge/deploy |

## Problem-Only transfer

Apply the pattern to a different team-owned workspace without copying the
answers from the fixtures:

1. Bind the real domain case and list only the approved deterministic tools.
2. Choose the correct jurisdiction and verify both allowed and refused
   endpoints.
3. Measure the actual context window, mandatory pins, candidate file count,
   output size, and workstreams; do not reuse the synthetic token counts.
4. Require a second independent model family where the domain policy requires
   it, or use an authorized deterministic verifier.
5. Inspect the selected gRPC service contract, credentials, domain gates, and
   generated-client provenance before calling it.
6. Export a real provider-message transcript under approved retention rules;
   audit it separately from the model and redact secrets before storing it.
7. Keep a human responsible for approving code, regulatory conclusions, and
   any action that could affect equipment or people.

## Human authority and cleanup

All examples are advisory and synthetic. No command in this walkthrough
authorizes a grid action, robot motion, emissions finding, clinical decision, or
regulatory claim. Humans own endpoint policy, credentials, test scope, code
review, tool authorization, and release decisions. TOKN cannot prove that
external Codex obeyed a routing preview.

Remove local generated state only after reviewing it. Do not remove or commit
real audit evidence without the applicable retention approval.

**Bash**

```bash
rm -rf .nospace .tokn work out __pycache__
rm -f .env
```

**PowerShell**

```powershell
Remove-Item .nospace, .tokn, work, out, __pycache__ -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item .env -Force -ErrorAction SilentlyContinue
```

## Files

- `templates/AGENTS.md` — shared Codex/TOKN project guidance.
- `templates/codex-config.example.toml` — hand-editable scoped MCP config.
- `data/` — synthetic sovereignty, routing, prompt, and transcript fixtures.
- `scripts/verify_codex_tokn.py` — primary Python 3.9+ offline/live verifier.
- `scripts/verify_codex_mcp.go` — companion stdlib Go MCP/parity verifier.
