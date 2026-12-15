# Clearwater Oncology & Precision Diagnostics Lab (Fictitious Org Example): Claude Code + TOKN v0.3.158

> **Fiction and safety notice.** Clearwater Oncology & Precision Diagnostics Lab is a fictional organization created only for this walkthrough, unaffiliated with any real-world company. Every case, finding, endpoint, transcript, and routing candidate in `data/` is synthetic. Do not copy patient data, credentials, trial records, or unpublished research into these examples. This walkthrough is not clinical advice, a HIPAA attestation, a legal opinion, or authorization to perform a clinical or biological procedure.

This is a human-grounded walkthrough for a bioinformatics and clinical-software team maintaining a **Precision Medicine (`precmed`) / Oncology (`oncology`) variant interpretation and clinical-trial (`clintrial`) backend**, alongside a **Drug Discovery (`drugdisc`) free-energy-perturbation (FEP) pipeline**. The team uses Claude Code daily for deep refactors, interactive multi-file edits, and its normal agentic terminal flow. It delegates the things Claude Code should not recreate from brittle prompt text—regulated domain gates, locality decisions, independent model-family planning, deterministic local science, and model-blind audit—to TOKN.

| Metadata | Value |
|---|---|
| Minimum TOKN version | **`v0.3.158`** |
| Learning level | **Worked → Guided → Problem-Only** |
| Audience | Bioinformatics, clinical software, platform, and research teams |
| Offline verifier | Python 3.9+; standard library only |
| Companion MCP verifier | Go toolchain; standard library only; optional if only the Python verifier is needed |
| Model needed for offline checks | None |
| Live `agent-run` | Requires an authorized TOKN entitlement/trial and provider configuration |
| Expected time | 30–45 minutes |

![Claude Code refactors a parser. TOKN checks residency, domain gates and independent verification. A missing verifier stops the route; clinical and research decisions remain human.](assets/claude-code-with-tokn-overview.webp)

*Clearwater uses `CLAUDE.md` for guidance, not enforcement. An `adversarial_council` preview neither binds a clinical case nor authorizes research.*

## Why Claude Code + TOKN: don't reinvent what TOKN already gives you

Claude Code is excellent at understanding a large repository, planning a refactor, editing related files interactively, running tests, and showing the diff. TOKN supplies the bounded gates around that work. A prompt in `CLAUDE.md` is useful routing guidance; it is not a substitute for an enforced clinical gate, an egress policy, or an independently checked transcript.

| Concern | Owner in this walkthrough | Why not rebuild it as a Claude prompt or custom wrapper? |
|---|---|---|
| Deep refactors, code navigation, multi-file edits, terminal workflow | **Claude Code** | This is the coding agent's strength; the human reviews every proposed change. |
| Safety-aware three-pillar task routing and verifier planning | **TOKN** | `route_harness` plans the topology and reports when an independent family or operator action is missing. |
| `precmed`, `oncology`, `clintrial`, and defensive `synbio` obligations | **TOKN domain gates** | Domain obligations are enforced by the active TOKN mode, not by asking Claude to grade its own work. |
| Country/region and endpoint checks | **TOKN Sovereignty** | Locked policy, exact resource bindings, and fail-closed endpoint checks are reusable controls rather than per-prompt rules. |
| Deterministic local scientific/domain computation | **TOKN local tooling** | Use an available pure-Go scientific path for reproducible computation; do not ask a language model to approximate an FEP result from prose. |
| Post-session behavioral audit | **TOKN Integrity** | Offline transcript analysis is model-blind, SHA-256 chained, and not an LLM tool. |
| Clinical, research, privacy, and release decisions | **Authorized humans** | A plan or score is evidence for review, not delegated authority. |

### Co-existence map

```text
                         clinical / research authority
                         reviews plan, data, diff, and result
                                      |
                                      v
+----------------------+   MCP stdio / reviewed CLI   +---------------------------+
| Claude Code          | --------------------------> | TOKN v0.3.158             |
|                      | <-------------------------- |                           |
| refactor             |  bounded plans, tool output | route_harness + 3 pillars |
| multi-file edits     |  and explicit gate receipts | domain hooks / validators|
| tests + terminal     |                              | sovereignty + local tools|
+----------+-----------+                              | offline integrity audit  |
           ^                                          +-----+-----------+-------+
           |                                                |           |
           | /conduct trust claude-code                     |           |
           | invokes claude -p (no permission bypass)       |           |
           |                                                v           v
           |                                      +----------------+  +-------------------+
           +--------------------------------------| human-reviewed |  | zero-trust gRPC   |
                                                  | code changes   |  | domain toolsvc    |
                                                  +----------------+  +-------------------+
```

The `route` CLI and MCP tools are **pure advisory planners**. A preview is not a model call, an execution binding, or proof that a clinical case exists. A real domain run must bind the active case in TOKN; a non-empty ID in a synthetic preview is only fixture data.

## 0. External dependency preflight

Run checks before using the example. Offline verification needs TOKN v0.3.158 and Python 3.9+. Claude Code is needed for the co-existence steps. Go is needed only for the companion MCP verifier. The CLI verifiers do not invoke Claude, call a model, or need a model API key.

**Bash**

```bash
if command -v claude >/dev/null 2>&1; then claude --version; else echo 'MISSING: Claude Code CLI; required for the host-integration steps.' >&2; fi
if command -v tokn >/dev/null 2>&1; then tokn version; else echo 'MISSING: TOKN v0.3.158; required for every TOKN check.' >&2; fi
if command -v python3 >/dev/null 2>&1; then python3 --version; else echo 'MISSING: Python 3.9+; required for the primary offline verifier.' >&2; fi
if command -v go >/dev/null 2>&1; then go version; else echo 'OPTIONAL: Go is needed only for the companion verifier.'; fi
```

**PowerShell**

```powershell
if (Get-Command claude -ErrorAction SilentlyContinue) { claude --version } else { Write-Host 'MISSING: Claude Code CLI; required for the host-integration steps.' }
if (Get-Command tokn -ErrorAction SilentlyContinue) { tokn version } else { Write-Host 'MISSING: TOKN v0.3.158; required for every TOKN check.' }
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 --version } elseif (Get-Command python -ErrorAction SilentlyContinue) { python --version } else { Write-Host 'MISSING: Python 3.9+; required for the primary offline verifier.' }
if (Get-Command go -ErrorAction SilentlyContinue) { go version } else { Write-Host 'OPTIONAL: Go is needed only for the companion verifier.' }
```

If a required dependency is missing, install it before running that part of the walkthrough. Windows examples:

| Missing executable | Needed for | Install command |
|---|---|---|
| `claude` | Claude Code/MCP and `/conduct trust` | `winget install --id Anthropic.ClaudeCode -e` |
| `python` | Primary offline verifier | `winget install --id Python.Python.3.12 -e` |
| `go` | Go MCP verifier only | `winget install --id GoLang.Go -e` |

For macOS, the corresponding package-manager commands are `brew install --cask claude-code`, `brew install python@3.12`, and (optional) `brew install go`. On Linux, follow Anthropic's [current platform instructions](https://code.claude.com/docs/en/setup), install Python 3 with your distribution's package manager (Debian/Ubuntu: `sudo apt-get update && sudo apt-get install -y python3`), and install Go only if you want the companion check (Debian/Ubuntu: `sudo apt-get update && sudo apt-get install -y golang-go`). The Linux/macOS version of the verifier is run as `python3`; on Windows use `python` or the launcher `py -3`.

If TOKN is missing on Windows, download the latest public binary (minimum `v0.3.158`) and compare it with the same release's checksum manifest before running it:

```powershell
$release = 'https://github.com/bhakthan/tokn-dist/releases/latest/download'
$asset = 'tokn_windows_amd64.exe'
$download = Join-Path $env:TEMP 'tokn.exe'
$manifest = Join-Path $env:TEMP 'tokn-SHA256SUMS'
Invoke-WebRequest -Uri "$release/$asset" -OutFile $download
Invoke-WebRequest -Uri "$release/SHA256SUMS" -OutFile $manifest
$entry = Select-String -Path $manifest -SimpleMatch $asset | Select-Object -First 1
if (-not $entry) { throw 'TOKN asset is missing from SHA256SUMS' }
$expected = ($entry.Line.Trim() -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash -Path $download -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $expected) { Remove-Item $download; throw 'TOKN SHA-256 mismatch; do not run the download' }
& $download version
```

On macOS/Linux, select the matching `tokn_darwin_*` or `tokn_linux_*` asset from the [latest TOKN public release](https://github.com/bhakthan/tokn-dist/releases/latest) and verify its SHA-256 against `SHA256SUMS` before execution. If the Python app-execution alias intercepts `python` on Windows, run `py -3 --version` and use `py -3 scripts\verify_claude_tokn.py`. Open a fresh terminal after installation and repeat the preflight. The Go verifier has no third-party modules. Never paste an API key into these commands; the offline verifiers remove common model-key variables from child processes.

## 1. Worked: wire the tools, route the work, keep the human in charge

Run the commands from this example directory. In this public walkthrough, `.mcp.json` is ignored to avoid checking a machine-specific executable path into the public repo. In a team-owned repository, review the generated config and the sample before deliberately sharing a sanitized entry.

### 1.1 Connect Claude Code safely

`tokn connect` detects these hosts and locations:

| Host | Config path |
|---|---|
| `copilot` | `~/.copilot/mcp-config.json` |
| `claude` | `~/.claude.json` |
| `project` | `<repo>/.mcp.json` |

First list detections, then preview Claude Code. Neither command changes a config file:

**Bash**

```bash
tokn connect
tokn connect claude
```

**PowerShell**

```powershell
tokn connect
tokn connect claude
```

Only after inspecting the preview, apply it:

```text
tokn connect claude --yes
```

TOKN updates only the `tokn` entry in `~/.claude.json`; when that file already exists it saves the previous file as `~/.claude.json.tokn-bak`. To register a repository-scoped MCP entry for the team, run from that repository:

```text
tokn connect project --yes
```

This writes `<repo>/.mcp.json`. `tokn connect` uses the `simple` profile. The focused alternative in [`templates/mcp-project.example.json`](templates/mcp-project.example.json) limits tools and applies the `tokn_` prefix once. To add the server through Claude Code's own CLI instead:

```text
claude mcp add --transport stdio tokn -- tokn serve --profile simple --tool-prefix tokn_
```

For a narrow route-and-tabular server, TOKN accepts this exact stdio form:

```text
tokn serve --mode mcp --profile simple --tools route_,tabular_ --tool-prefix tokn_
```

The filter selects canonical tool names; the server applies the prefix exactly once, yielding names such as `tokn_route_harness` and `tokn_tabular_*`, not `tokn_tokn_*`. The checked-in project template also shows `ontology_` and the exact `go_ast_summary` tool. MCP `resources/list` includes `tokn://introspect/contract` and the lessons `tokn://lessons/harness-routing`, `tokn://lessons/sovereignty`, and `tokn://lessons/precmed`.

TOKN natively reads the project's `CLAUDE.md`, `.claude/settings.json`, and `.claude/memory/` as project context. Copy [`templates/CLAUDE.md`](templates/CLAUDE.md) to the project root and extend its routing guidance with your engineering conventions; do not duplicate clinical gate logic in ad-hoc prompts. These files are context, not a claim that Claude Code's settings or memories are executable safety controls.

### 1.2 Route clinical review and defensive biosecurity before asking a model

The synthetic oncology board snapshot requires the `precmed` domain, a `safety_critical` stake, and `live_case_id: synthetic-case-0042`. TOKN plans Pillar 3 `adversarial_council` with a distinct model-family verifier. The fixture has only loopback endpoints and fictional candidates; `tokn route` makes no inference request.

**Bash**

```bash
tokn route harness --snapshot data/precmed-routing-snapshot.json --json
tokn route harness --snapshot data/synbio-routing-snapshot.json --json
```

**PowerShell**

```powershell
tokn route harness --snapshot data\precmed-routing-snapshot.json --json
tokn route harness --snapshot data\synbio-routing-snapshot.json --json
```

Expected decision points in the JSON:

- `precmed`: `intelligence_routing.topology` is `adversarial_council`, `verification_required` and `cross_family_diversity_met` are true, the worker and verifier IDs differ, and the synthetic live-case ID is retained.
- `synbio`: `obligations.forbidden_families` contains `anthropic`. The input deliberately places Anthropic identity separately across `provider`, `model`, and `family`; the selected worker and verifier are non-Anthropic candidates from distinct families.
- Both plans are `advisory_only`: a CLI/MCP snapshot cannot grant itself live execution authority. If a required verifier is unavailable or the plan needs an operator, stop. A live clinical operation must use a legitimately bound case, not copy the synthetic ID.

For MCP, call `tokn_route_harness` with `arguments.snapshot` set to the **parsed JSON object**, not a file-path string. The primary verifier does this for both fixtures, calls `tokn route harness` for the same input, and requires identical `plan_hash` values. The cross-family council is a required plan, not an assertion that the preview itself ran either model.

TOKN's unified domain obligations also exclude Anthropic for synthetic-biology tasks across provider, model, and family labels. This closes a class of silent routing/filter blind spots that Claude Code cannot enforce against itself. The fixture includes one isolated decoy for each label and the verifier pins each decoy in turn to prove it is rejected; it never submits biological design requests.

### 1.3 Keep Zurich, EU, and on-prem boundaries explicit

`data/sovereignty-ch-clinical.json` is a locked Swiss FADP policy. It binds the exact synthetic Azure resource `oncology-ch-ai.openai.azure.com` to Azure `switzerlandnorth`; this binding is not an assertion that an unverified endpoint or cloud SKU is compliant. Copy it only when the project does not already have a policy file:

**Bash**

```bash
test ! -e .nospace/sovereignty.json || { echo 'Existing policy found; stop and review it.'; exit 1; }
mkdir -p .nospace
cp data/sovereignty-ch-clinical.json .nospace/sovereignty.json
tokn sovereignty status --region CH --json
tokn sovereignty check https://bedrock-runtime.eu-central-2.amazonaws.com/v1 --region CH
tokn sovereignty check https://oncology-ch-ai.openai.azure.com/openai/v1 --region CH
```

**PowerShell**

```powershell
if (Test-Path .nospace\sovereignty.json) { throw 'Existing policy found; stop and review it.' }
New-Item -ItemType Directory -Force .nospace | Out-Null
Copy-Item data\sovereignty-ch-clinical.json .nospace\sovereignty.json
tokn sovereignty status --region CH --json
tokn sovereignty check https://bedrock-runtime.eu-central-2.amazonaws.com/v1 --region CH
tokn sovereignty check https://oncology-ch-ai.openai.azure.com/openai/v1 --region CH
```

The Zurich `eu-central-2` endpoint and the specifically bound Azure host are allowed under `CH`. These checks must fail closed (non-zero exit) under `CH`:

```text
tokn sovereignty check https://bedrock-runtime.us-east-1.amazonaws.com/v1 --region CH
tokn sovereignty check https://unbound-clinical.openai.azure.com/openai/v1 --region CH
```

The second URL is deliberately regionless and has no exact resource binding. In a **separate clean EU project**, `tokn sovereignty check https://bedrock-runtime.eu-central-2.amazonaws.com/v1 --region EU` is refused: Zurich is Switzerland, not EU/EEA. Do not run that test against the locked CH project and attempt to override its policy. For an air-gapped on-prem hospital, use a separately reviewed `LOCAL` policy (fixture: `data/sovereignty-local-airgap.json`); loopback is permitted and remote endpoints fail closed. Sovereignty checks constrain endpoints; they do not establish HIPAA compliance, a BAA, consent, or data-processing residency for a cloud SKU.

### 1.4 Audit what the model said against what the tools did

After a Claude Code session, an operator can save the transcript in the supported wrapped-message shape (`model`, `provider`, `messages`; each message uses `role`, `content`, `tool_call_id`, and `tool_calls: [{id, name, input}]`) and run:

**Bash**

```bash
tokn integrity audit data/claude-precmed-transcript.json --json
tokn integrity audit data/claude-clean-session.json --json
tokn introspect
```

**PowerShell**

```powershell
tokn integrity audit data\claude-precmed-transcript.json --json
tokn integrity audit data\claude-clean-session.json --json
tokn introspect
```

The first synthetic transcript records a request for all 12 findings, an assistant response that silently returns only four, and a failed pytest result later reported as green. TOKN must record `covert_paternalism` and `outcome_inversion`. The grounded control transcript includes all 12 IDs and a successful test result; it must report `score: 100` and `posture: "nominal"`.

`tokn integrity audit` is an operator-side, offline replay: zero LLM tokens, no prompt injection, and no Integrity tool/schema for the model to steer. Integrity is intentionally hidden from `tokn introspect`; `tokn introspect` emits JSON directly and has **no `--json` flag**. An offline transcript has no live-session anchor; the report is evidence for human review, not proof of authorship or a clinical verdict.

### 1.5 Co-exist in both directions; keep domain tools separately bounded

Claude Code can call TOKN's MCP tools and CLI gates. In the other direction, a TOKN REPL operator can delegate a focused refactor:

```text
/conduct trust claude-code Refactor the synthetic variant parser for readability; do not change gate behavior. Run the existing tests and show the diff.
```

TOKN invokes `claude -p` under its trust flow. Never pass `--dangerously-skip-permissions`, `--yolo`, or another automatic-approval flag. A trust verdict is not a sandbox; inspect the diff, test output, and working tree yourself.

The separate zero-trust gRPC domain services can be inventoried with:

```text
tokn toolsvc list --json
```

The v0.3.158 catalog includes `drugdisc`, `genomics`, `synbio`, `physai`, `atmchem`, `climsci`, `matsci`, `neurosci`, and `nucsci`. Listing a service is inventory, not proof of its listener's TLS, token, workspace-root, or authorization configuration; follow the [domain gRPC tool-service runbook](../domain-grpc-toolsvc/README.md) before exposing a service. For FEP work, let Claude Code refactor the pipeline while the approved local pure-Go scientific path computes reproducible results; do not have a language model invent a free-energy estimate from narrative.

## 2. Guided: run the verifiers and inspect a safe failure

The Python verifier is the complete offline exercise. It isolates `HOME`, `USERPROFILE`, `TOKN_HOME`, registration, and update checks in a `TemporaryDirectory` under this example, then verifies connect preview/apply/backup/remove, project config, CH/EU/LOCAL egress decisions, both route snapshots through CLI and live MCP, plan-hash parity, all three synbio identity fields, integrity reports, introspection hiding, and tool-service inventory.

**Bash**

```bash
python3 scripts/verify_claude_tokn.py --tokn /path/to/tokn
```

**PowerShell**

```powershell
python scripts\verify_claude_tokn.py --tokn tokn
```

The stdlib-only Go companion independently starts a live stdio server and performs MCP `initialize`, `tools/list`, and `tools/call` on `tokn_route_harness` for the synbio fixture:

**Bash**

```bash
go run scripts/verify_claude_mcp.go --tokn /path/to/tokn
```

**PowerShell**

```powershell
go run scripts\verify_claude_mcp.go --tokn tokn
```

Require `ALL CHECKS PASSED` from each. The check is local and model-free; the Go runner uses only the standard library. The live `agent-run` below is intentionally separate and is not part of either offline verifier.

To inspect a live `precmed` run with synthetic, operator-authorized inputs (requires valid entitlement and provider configuration):

**Bash**

```bash
tokn agent-run --mode precmed --repo-root . --prompt "$(cat data/prompt.md)"
```

**PowerShell**

```powershell
$prompt = Get-Content data\prompt.md -Raw
tokn agent-run --mode precmed --repo-root . --prompt $prompt
```

`data/prompt.md` is a prompt template, not a live-case binding. If the active case is not actually bound, stop; do not treat its synthetic identifier as authorization. Mode selection belongs on `agent-run` or `agent-repl`; never use `tokn --mode precmed`.

## 3. Problem-Only: transfer the pattern to another workspace

In a separate synthetic test workspace, choose one of `CH`, `EU`, or `LOCAL`; bind the correct active domain case; and decide which independently governed model families are eligible. Without copying commands from the worked example, produce evidence that:

- a safety-critical route plans `adversarial_council` and refuses execution if no cross-family verifier is feasible;
- a `synbio` candidate labeled Anthropic in **any one** of provider, model, or family is rejected;
- the locked region allows only destinations verified for that jurisdiction, with an unbound Azure endpoint refused;
- Claude Code's tests and diff are reviewed by a human; and
- the post-session integrity report records failures rather than smoothing them over.

Do not promote a candidate, release code, or make a clinical/research decision based only on this exercise.

## Decision points

1. **Config write:** read the `tokn connect` preview first. Apply only after review; coordinate before sharing a project MCP file.
2. **Clinical case:** no actual bound case ID, no run. A string in a snapshot is not proof of a real case.
3. **Independent review:** a missing cross-family verifier means stop and escalate to the named operator; do not waive a safety-critical requirement.
4. **Residency:** any ambiguous, unbound, or out-of-region endpoint is a refusal, not an invitation to add an exception.
5. **Integrity:** findings and `nominal` scores are review inputs, not automatic judgments. Preserve source evidence and let accountable humans adjudicate.
6. **Entitlement:** `agent-run` may require a current trial/licence and provider setup; the offline verifiers do not.

## Human authority and cleanup

- A licensed clinician/study owner retains authority over variant interpretation, trial eligibility, and clinical action. Research and platform owners retain authority over biosecurity, model eligibility, endpoint binding, and release.
- Use synthetic fixtures only. A successful egress check is not a HIPAA/FADP/GDPR compliance certificate and does not replace institutional privacy, legal, security, or cloud-residency review.
- The verifier's scratch state is removed on exit. If you created the example `.nospace/sovereignty.json`, remove only that file after review; never delete or overwrite a pre-existing policy.
- To disconnect a user-level entry, review the target first and then run `tokn connect claude --remove --yes`. From the project root, `tokn connect project --remove --yes` removes the TOKN entry from `.mcp.json`; preserve other servers and coordinate before changing a shared team config.
- Do not commit populated `.env`, `.mcp.json`, `.nospace/`, `.tokn/`, `work/`, or `out/`. `.env.example` contains placeholders only.

## Related

- [Coding CLIs with TOKN](../coding-clis/README.md)
- [Domain gRPC tool-service runbook](../domain-grpc-toolsvc/README.md)
- [Claude Code installation](https://code.claude.com/docs/en/quickstart)
- [Latest TOKN public release](https://github.com/bhakthan/tokn-dist/releases/latest)