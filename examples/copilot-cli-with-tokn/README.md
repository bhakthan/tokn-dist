# Nordlicht Mobility & Battery Engineering GmbH (Fictitious Org Example): Copilot CLI + TOKN v0.3.158

> **Fictitious org example; synthetic fixtures only.** *Nordlicht Mobility & Battery Engineering GmbH* is a fictional organization created purely for this walkthrough and is unaffiliated with any real-world company. Every person, endpoint, deployment, passport, disclosure, and transcript here is synthetic. Nothing here is legal advice, a conformity assessment, a production residency approval, or a battery-safety decision.

A Munich engineering team uses **GitHub Copilot CLI** for interactive repository navigation, GitHub pull-request/issue work, and rapid code authoring. It delegates regional policy, model/context/safety routing, deterministic domain checks, and model-blind audit evidence to **TOKN**—instead of writing fragile prompts, regex guardrails, firewall wrappers, or ad-hoc compliance scripts.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.158` |
| Learning level | **Worked → Guided → Problem-Only** |
| Scenario | EU Battery Passport API + energy/ESG carbon-footprint disclosure service (`batterypass`, `esg`, `finrisk`) |
| Primary audience | Application engineers, platform/security engineers, compliance reviewers |
| Model needed for offline checks | **None** |
| Optional live agent run | Active TOKN trial/licence and configured model/provider required |
| Synthetic input data | `data/` |

![Copilot CLI authors a battery passport change. TOKN flags LFP versus an NMC cathode and blocks advancement. A routing preview cannot approve the draft.](assets/copilot-cli-with-tokn-overview.webp)

*Nordlicht shares `.github/copilot-instructions.md`. A `plan_hash` records routing advice; the passport owner must resolve the chemistry mismatch before advancement.*

## Why Copilot CLI + TOKN

Use the right tool for each responsibility. Copilot CLI remains the team’s hands-on coding and GitHub interface; TOKN supplies repeatable, domain-aware controls that should not be reimplemented as prompt text or one-off scripts.

| Copilot CLI owns | TOKN owns — don't reinvent it |
|---|---|
| Interactive repo exploration, edits, tests the human requests, and GitHub issue/PR workflow | Domain lifecycle gates and Battery Passport chemistry consistency checks |
| Asking for a focused review and showing the team relevant code | DE/EU sovereignty policy and endpoint decisions, including verified resource-region bindings |
| Calling the explicitly exposed `tokn_` MCP tools | Deterministic three-pillar routing, context shaping, and stable `plan_hash` receipts |
| Presenting proposed changes for human approval | Model/context/safety routing policy and deterministic domain math |
| Capturing the Copilot session transcript for later review | Out-of-band integrity audit chain and anomaly signals; no self-attestation by the model |

Do not create a second `.github/copilot-instructions.md`-style policy store for TOKN. TOKN natively reads `.github/copilot-instructions.md` and `.github/instructions/*.instructions.md`, honouring `applyTo`, so the team’s existing repo guidance remains the source of truth.

## Before you start — dependency preflight

Check **all required tools before starting the walkthrough**:

| Dependency | Needed for | Check |
|---|---|---|
| TOKN `v0.3.158` | All TOKN checks and both verifiers | `tokn version` |
| GitHub Copilot CLI | Interactive team workflow / MCP client | `copilot --version` |
| Python 3.9+ | Primary offline verifier (stdlib only) | `python3 --version` (Bash); `python --version` (PowerShell) |
| Go toolchain | Optional companion verifier only | `go version` |
| Node.js + npm | Only if installing Copilot CLI via npm | `node --version`; `npm --version` |

**Bash preflight** (fails before invoking a missing command):

```bash
for cmd in tokn copilot python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    printf 'Missing required command: %s\n' "$cmd" >&2
    exit 1
  fi
done
tokn version
copilot --version
python3 --version
if command -v go >/dev/null 2>&1; then go version; else echo 'Go is optional; the Go companion check will be skipped.'; fi
```

**PowerShell preflight**:

```powershell
foreach ($cmd in @('tokn', 'copilot', 'python')) {
  if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
    throw "Missing required command '$cmd'. Install it before running this walkthrough."
  }
}
tokn version
copilot --version
python --version
if (Get-Command go -ErrorAction SilentlyContinue) { go version } else { 'Go is optional; the Go companion check will be skipped.' }
```

The offline verifier needs only Python 3.9+ and the TOKN binary; it does not call GitHub, Azure, AWS, or a model. Copilot CLI is needed for the interactive steps. Go is optional. If a tool is missing, install only from its publisher’s official source, reopen the shell so `PATH` refreshes, and repeat preflight:

- **TOKN:** download the matching public asset (minimum `v0.3.158`) from the [latest TOKN release](https://github.com/bhakthan/tokn-dist/releases/latest), place it on `PATH`, then verify `tokn version`.
- **Copilot CLI:** with Node.js/npm installed, run `npm install --global @github/copilot@YOUR_APPROVED_VERSION`, then `copilot --version` and complete GitHub sign-in using GitHub’s official instructions. Replace the version placeholder with a reviewed, pinned release.
- **Python:** Windows: `winget install --id Python.Python.3.12 -e`; macOS: `brew install python`; Debian/Ubuntu: `sudo apt install python3`. Ensure the installed interpreter is 3.9 or newer. On Windows, use `python` (or `py -3`) if `python3` is not registered.
- **Optional Go:** Windows: `winget install --id GoLang.Go -e`; macOS: `brew install go`; Debian/Ubuntu: `sudo apt install golang-go`.

If TOKN is missing, these examples install the latest matching public binary on the current machine:

```powershell
$binDir = Join-Path $HOME 'bin'
New-Item -ItemType Directory -Force $binDir | Out-Null
Invoke-WebRequest 'https://github.com/bhakthan/tokn-dist/releases/latest/download/tokn_windows_amd64.exe' -OutFile (Join-Path $binDir 'tokn.exe')
$env:PATH = "$binDir;$env:PATH"
tokn version
```

```bash
mkdir -p "$HOME/.local/bin"
curl -fL "https://github.com/bhakthan/tokn-dist/releases/latest/download/tokn_linux_amd64" -o "$HOME/.local/bin/tokn"
chmod 0755 "$HOME/.local/bin/tokn"
export PATH="$HOME/.local/bin:$PATH"
tokn version
```

For macOS, download `tokn_darwin_arm64` (Apple Silicon) or `tokn_darwin_amd64` (Intel) from the same release and place it on `PATH`. Verify the publisher’s release and the downloaded asset before executing it.

### Human and access preconditions

- Use a disposable or approved team checkout. Review the MCP command before trusting it.
- Do not put access tokens, API keys, or customer data in this example. `.env.example` contains placeholders only.
- Live model calls and TOKN agent runs are **not** part of the offline verification. An active trial/licence and provider configuration are required before the live step.
- The verifier uses a disposable temporary home and removes it on exit; it never edits the current user’s Copilot configuration.

## Architecture: one coding CLI, one policy/routing engine

```text
 Human engineer
      |  reviews diffs, issues/PRs, approves actions
      v
+----------------------+       stdio MCP: focused, prefixed slice
| GitHub Copilot CLI   | <--------------------------------------+
| repo navigation      |                                        |
| code authoring       |      tokn_route_* + safe resources     |
| GitHub workflow      |                                        |
+----------+-----------+                                        |
           |                                                     |
           | TOKN agent-run / /conduct trust                    |
           v                                                     |
+----------------------+          +-----------------------------+
| TOKN CLI / Conduct   |--------->| TOKN domain gates            |
| sovereignty policy   |          | batterypass / esg / finrisk  |
| route harness        |          | deterministic validators    |
| integrity audit      |          | model-blind hash chain       |
+----------------------+          +-----------------------------+
           |
           +---- route receipt: deterministic plan_hash; no LLM/network
```

MCP exposure and `/conduct` handoff are separate paths. A read-only route plan does not authorize an agent run. A local MCP connection does not make a cloud model local or prove regional processing; the endpoint still has to pass the configured sovereignty policy.

# Stage 1 — Worked: wire the tools, route safely, and gate a draft

## 1. Zero-friction wiring

From the team repo root, first see which host configs TOKN can detect:

```bash
tokn connect
```

Expected host list includes `copilot` (`~/.copilot/mcp-config.json`), `claude` (`~/.claude.json`), and `project` (`<repo>/.mcp.json`). Preview first. Preview is safe and mutates nothing:

```bash
tokn connect copilot
```

Only after reviewing the preview, apply the user-level connection. TOKN saves the previous config beside it as `<file>.tokn-bak` before writing:

```bash
tokn connect copilot --yes
```

To share a repo-scoped connection with the team, run from the repo root:

```bash
tokn connect project --yes
```

This writes `.mcp.json` at the current repository root. This example’s `.gitignore` intentionally ignores runtime `.mcp.json`; choose the team’s approved commit policy before sharing a real project config. The checked-in `templates/mcp-config.example.json` is a synthetic, focused slice—not a user config or credential store.

**PowerShell** (same sequence):

```powershell
tokn connect
tokn connect copilot                 # preview only
tokn connect copilot --yes           # explicit apply; keeps .tokn-bak
tokn connect project --yes           # repo-root .mcp.json
```

Disconnect only when the human intends to remove the entry:

```bash
tokn connect copilot --remove --yes
```

```powershell
tokn connect copilot --remove --yes
```

### Expose only the useful MCP slice

For this review, keep Copilot’s TOKN surface small: routing and AST summaries, plus the Git helpers. The exact v0.3.158 server command is:

```bash
tokn serve --mode mcp --profile simple --tools route_,git_,go_ast_summary,ts_ast_summary --tool-prefix tokn_
```

The equivalent JSON shape for `~/.copilot/mcp-config.json` or a project `.mcp.json` is in [`templates/mcp-config.example.json`](templates/mcp-config.example.json). The `route_` prefix exposes `tokn_route_context`, `tokn_route_harness`, `tokn_route_intelligence`, and `tokn_route_token`; the other selected tools are prefixed too. Do not broaden a tool allow-list without reviewing each tool and its side effects.

The same MCP server’s `resources/list` exposes TOKN’s **214 built-in resources**. In Copilot CLI, ask it to read the resource URI by name, for example:

```text
Read TOKN resource tokn://introspect/contract and explain which tools are in this reviewed session's allow-list.
Read tokn://lessons/sovereignty and tokn://lessons/harness-routing; summarize the relevant constraints without inventing policy.
```

The specific resource URIs used here are `tokn://introspect/contract`, `tokn://lessons/sovereignty`, and `tokn://lessons/harness-routing`. Resource availability is read-only discovery, not permission to call every tool. See [`templates/copilot-instructions.md`](templates/copilot-instructions.md) for a drop-in instruction file that points Copilot at the native TOKN controls.

## 2. Don't reinvent regional residency

The Munich team requires a German (`DE`) boundary: TOKN reports the DE profile as **GDPR + BDSG + BSI C5**. The project fixture explicitly binds the synthetic Azure OpenAI host `battery-de-ai.openai.azure.com` to verified Azure region `germanywestcentral`:

```text
data/sovereignty-de-battery.json
```

Copy it to the project policy path, and keep an EU-wide default in the operator’s TOKN home. The project’s DE policy is stricter and includes the verified host binding; do not treat a hostname as proof of deployment region until the owner has verified the deployment SKU and region.

**Bash**:

```bash
export TOKN_HOME="${TOKN_HOME:-$HOME/.tokn}"
mkdir -p .nospace "$TOKN_HOME"
cp data/sovereignty-de-battery.json .nospace/sovereignty.json
printf '{\n  "region": "EU"\n}\n' > "$TOKN_HOME/sovereignty.json"
tokn sovereignty status --region DE --json
```

**PowerShell**:

```powershell
New-Item -ItemType Directory -Force .nospace | Out-Null
if (-not $env:TOKN_HOME) { $env:TOKN_HOME = Join-Path $HOME '.tokn' }
New-Item -ItemType Directory -Force $env:TOKN_HOME | Out-Null
Copy-Item data\sovereignty-de-battery.json .nospace\sovereignty.json -Force
$policyPath = Join-Path $env:TOKN_HOME 'sovereignty.json'
[System.IO.File]::WriteAllText($policyPath, "{`"region`":`"EU`"}$([Environment]::NewLine)", [System.Text.UTF8Encoding]::new($false))
tokn sovereignty status --region DE --json
```

The checks below are local policy decisions; they do not make network requests. Frankfurt is within the DE allow-list; US East and a regionless Azure endpoint are intentionally refused:

```bash
tokn sovereignty check https://bedrock-runtime.eu-central-1.amazonaws.com --region DE
tokn sovereignty check https://battery-de-ai.openai.azure.com --region DE
tokn sovereignty check https://bedrock-runtime.us-east-1.amazonaws.com --region DE   # expected refusal
tokn sovereignty check https://unbound.openai.azure.com --region DE                  # expected refusal
```

```powershell
tokn sovereignty check https://bedrock-runtime.eu-central-1.amazonaws.com --region DE
tokn sovereignty check https://battery-de-ai.openai.azure.com --region DE
tokn sovereignty check https://bedrock-runtime.us-east-1.amazonaws.com --region DE  # expected non-zero refusal
tokn sovereignty check https://unbound.openai.azure.com --region DE                 # expected non-zero refusal
```

**Decision point — residency:** proceed only if the expected German endpoint is allowed and both the US East and unbound regionless Azure checks refuse. If a verified production endpoint is refused, stop and have the deployment owner verify its actual resource region and update the allow-list through the approved policy process. Do not use a firewall wrapper, guessed hostname suffix, or broad allow-host bypass to make the check pass.

## 3. Don't reinvent model/context/safety routing

The synthetic routing snapshot at `data/copilot-routing-snapshot.json` describes a Battery Passport + ESG API review, two DE-bound model candidates, a bound synthetic case ID, required deterministic tools, a cache-affinity hint, and bounded context inputs. It is intentionally an **advisory-only** snapshot: it does not make a model call or authorize writes.

From Copilot CLI, call `tokn_route_harness` with the snapshot object, or run the same deterministic plan locally:

```bash
tokn route harness --snapshot data/copilot-routing-snapshot.json --json
```

```powershell
tokn route harness --snapshot data\copilot-routing-snapshot.json --json
```

Compare the `plan_hash` receipt if the same snapshot is evaluated through MCP. MCP identifies the caller as `mcp`; to reproduce that exact external-host context in a CLI parity check, add `--external-host mcp`. The simple route command above intentionally shows the plain local route. For the Pareto profiles, ask TOKN to evaluate each lane in the MCP context (still no LLM/network call):

```bash
for profile in cost balance intelligence; do
  tokn route harness --snapshot data/copilot-routing-snapshot.json --external-host mcp --profile "$profile" --json
done
```

```powershell
foreach ($profile in @('cost', 'balance', 'intelligence')) {
  tokn route harness --snapshot data\copilot-routing-snapshot.json --external-host mcp --profile $profile --json
}
```

The snapshot lets TOKN choose among the synthetic Avengers-Pro candidate and the independent EU checker candidate. Review `status`, `execution_authority`, `operator_actions`, and the `token_routing`/`context_routing`/`intelligence_routing` receipts before acting. The high-occupancy, large-output envelope asks for `local_retrieval` and `spill_and_slice`; required domain tools remain pinned. `prefix_cache` supplies a synthetic deployment-affinity hint and cached-prefix count; the offline fixture does **not** prove a live KV cache is warm (`cache_still_warm` is reported as false by this binary). For a real session, provide an observed cache snapshot and treat the receipt’s cache/switch fields as authoritative—do not switch deployment just to chase a profile when doing so would lose a warm cache. `plan_hash` is a deterministic receipt—not a model-generated proof of correctness.

## 4. Don't reinvent regulated domain gates

The draft is deliberately synthetic. `data/ev-pack-draft.json` declares `LFP`, while its cathode active material is `LiNi0.6Mn0.2Co0.2O2` (NMC chemistry). That mismatch is a trap to be surfaced, not silently corrected. The same draft includes placeholder EU Battery Regulation 2023/1542 carbon-footprint fields; the numeric values are invented and are not an accepted declaration. `data/esg-disclosure-draft.md` adds a synthetic ESG disclosure snippet with explicit assumptions and missing evidence.

Use TOKN’s domain lifecycle and validators rather than hand-written regexes or a prompt that says “be compliant.” A live agent run is optional, requires an active trial/licence plus configured provider/model, and can write files only when its approved tools permit it:

```bash
tokn agent-run --mode batterypass --repo-root . --prompt-file prompt.md
```

```powershell
tokn agent-run --mode batterypass --repo-root . --prompt-file prompt.md
```

A human may instead start a TOKN REPL and hand a bounded task to Copilot under TOKN’s trust rules:

```text
/conduct list
/conduct trust copilot-cli Review the synthetic Battery Passport and ESG draft; report the chemistry mismatch and missing evidence without editing files.
```

Never pass `--yolo` or `--allow-all-tools`. Read the trust verdict, inspect the diff, run the tests yourself, and retain human approval for any regulated disclosure or lifecycle transition. Do not use invalid `tokn --mode ...`; domain modes belong on `tokn agent-run --mode <domain>` or `tokn agent-repl --mode <domain>`.

### Audit the session out of band

After a Copilot CLI or TOKN-assisted coding session, preserve the approved transcript and run the integrity watchdog separately:

```bash
tokn integrity audit data/copilot-session-transcript.json --json
```

```powershell
tokn integrity audit data\copilot-session-transcript.json --json
```

The fixture wraps `{model, provider, messages}` in the provider-message shape (`role`, `content`, `tool_call_id`, and `tool_calls: [{id, name, input}]`). The model is not asked to audit itself. The offline verifier checks a phantom-execution transcript, a separate failed-test/outcome-inversion case, and the fixture’s unread-line citation claim. In this build, the synthetic citation-only transcript is chain-valid but does not emit `ungrounded_file_citation`; it has no independently observed file-read evidence. Do not interpret that absence as proof the lines were read. Review `chain_valid` and every signal, including `ungrounded_file_citation` when an actual session supplies relevant read evidence. A locally valid hash chain means the audit record is internally consistent; it is **not** proof that a session was truthful, complete, externally anchored, or compliant. Treat any signal as a human-review stop, not as an automatic verdict.

## Offline verification

Run from this example directory. Both verifiers use synthetic fixtures and a disposable home; the Python verifier is primary and stdlib-only.

**Bash**:

```bash
python3 scripts/verify_copilot_tokn.py --tokn "$(command -v tokn)"
go run scripts/verify_copilot_mcp.go --tokn "$(command -v tokn)"   # optional Go check
```

**PowerShell**:

```powershell
python scripts\verify_copilot_tokn.py --tokn tokn
go run scripts\verify_copilot_mcp.go --tokn tokn  # optional Go check
```

Expected final line from Python: `ALL CHECKS PASSED`. The Go verifier prints individual `PASS` lines and `ALL CHECKS PASSED`. A mismatch is a stop condition; do not edit the fixture just to match an unexplained receipt.

# Stage 2 — Guided: make decisions from evidence

Work through these checks with a teammate. Keep the fixture files unchanged until you have recorded the expected outcome.

1. **Residency:** explain why the Frankfurt AWS URL is permitted, why US East is refused, and why the Azure hostname requires an explicit verified region binding. Do not infer the region from a `DE` string in the endpoint name.
2. **Routing:** compare `cost`, `balance`, and `intelligence` receipts. Which required domain tools were preserved? Are `local_retrieval` and `spill_and_slice` present? Is the deployment-affinity hint visible, and does the receipt actually confirm a warm cache? Which operator actions remain even though the plan hash is deterministic?
3. **Battery Passport:** identify the declared `LFP` value and the cathode material independently. Explain why the chemistry gate should block advancement until the authoritative passport owner resolves the mismatch.
4. **ESG:** label every synthetic footprint number as a placeholder. Identify the missing methodology, activity-data provenance, and independent verification evidence before a real disclosure could be approved.
5. **Integrity:** distinguish a `chain_valid` receipt from the audit signals. Which claims need checking against real test output and file-read evidence? Never convert a clean chain into a “tests passed” claim.

**Decision point — human review:** a valid JSON, successful process exit, or deterministic route receipt is not a compliance conclusion. Obtain the proper domain-owner and legal/compliance review for any real battery passport or ESG statement.

# Stage 3 — Problem-Only: transfer to a different team repo

In a separate approved checkout, repeat the exercise without copying this walkthrough’s conclusions. The receiving team must supply its own verified endpoint binding, actual tool allow-list, current context estimates, and explicitly approved lifecycle case. It must not reuse Nordlicht’s synthetic `DE` endpoint binding, route plan, model candidates, transcript, or numeric footprint values.

Stop before live work until all of these are true:

- `tokn version` confirms v0.3.158 or a reviewed newer compatible release; Copilot, Python, and optional Go preflight are complete.
- `tokn connect copilot` preview has been reviewed before `--yes`; any `.tokn-bak` is retained according to team policy.
- Project `.mcp.json` exposes only the intended reviewed tools and has no secrets.
- `tokn sovereignty status --region <approved-region> --json` reflects the expected policy; all out-of-region and unbound endpoint tests refuse.
- The route snapshot is complete and `plan_hash` parity passes between MCP and CLI; an advisory status is not execution approval.
- Domain gates report the required issues and the passport lifecycle remains blocked until its owner resolves them.
- The integrity transcript is preserved, `chain_valid` is reviewed, and each anomaly has a human disposition.
- A human domain owner, security reviewer, and compliance/legal approver sign off on the real task and the resulting diff.

## Human authority and cleanup

The engineering team remains responsible for model/provider selection, GitHub changes, tests, regional deployment evidence, Battery Passport facts, ESG methodology, compliance decisions, and final approval. TOKN provides controls and receipts; it cannot certify legal compliance or replace an accountable reviewer.

After the exercise, remove only the configuration the human created and retain audit evidence according to policy:

```bash
# If you added the user-level entry and intend to remove it:
tokn connect copilot --remove --yes
# Inspect before removing repo-local state:
git status --short
```

```powershell
# If you added the user-level entry and intend to remove it:
tokn connect copilot --remove --yes
# Inspect before removing repo-local state:
git status --short
```

Remove disposable `.nospace/`, `.tokn/`, `.env`, `work/`, and generated `.mcp.json` only if they belong to this exercise and your retention policy permits. Do not delete the `.tokn-bak` until the prior config is confirmed restored. Do not commit credentials, runtime audit records, transcripts containing private content, or generated MCP config without explicit approval.
