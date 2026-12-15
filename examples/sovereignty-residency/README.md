# Rhein-Alpen Biopharma & Clinical Genomics Group (Fictitious Org Example)

## Sovereignty residency runbook: one operator lock, many jurisdictions

> **Fictitious org example & safety scope.** *Rhein-Alpen Biopharma & Clinical
> Genomics Group* is a fictional organization created purely for this walkthrough
> and is unaffiliated with any real-world company. Every hostname, endpoint,
> policy file, and region assignment here is synthetic. Nothing in this example
> is a data-processing agreement, a legal opinion, a regulatory determination, or
> authorization to move personal, patient, or genomic data. The commands never
> open a network connection to the hosts they check.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.158` |
| Learning level | **Worked → Guided → Problem-Only** |
| Tier | **Community** for every step; live domain-mode agents need a trial or licence and are optional |
| Model | **None required**; the REPL step uses the offline `mock` test provider |
| Network posture | Offline. `tokn sovereignty check` parses the URL and never connects; `tokn route harness` plans without network access |
| Primary audience | Data Protection Officer (DPO), Clinical / Regulated AI Platform SRE, Domain Security Leads for DE, CH, EU, FR, IN, JP, SG, and LOCAL |
| Expected duration | 45-60 minutes |

![A locked operator policy permits narrower repository rules. A spoofed AWS host fails; a regionless Azure host needs an exact, permitted region binding.](assets/sovereignty-residency-overview.webp)

*Rhein-Alpen checks hosts offline. A region claim alone fails; `policy_digest` identifies the effective policy seen by `tokn route harness`.*

## What you will prove

1. One operator policy gives each endpoint a jurisdiction-specific answer across
   Germany, Switzerland, the EU/EEA, France, India, Japan, Singapore, and an
   air-gapped LOCAL host.
2. Cloud-region evidence is read from one exact host position. A spoofed AWS
   tenant hostname is refused.
3. A regionless Azure OpenAI host is refused even when a region is declared for
   the process. It is accepted only after an operator binds that exact host to a
   permitted region.
4. A locked operator layer can be narrowed by a repository but never widened,
   disabled, unlocked, or made to re-enable telemetry. A malformed policy fails
   closed.
5. `--sovereignty` composes with `tokn route harness`, and the `policy_digest`
   in the plan shows which effective policy the planner saw.

## Trigger condition

Run this procedure:

- before a workspace processes data in a new jurisdiction;
- after changing `$TOKN_HOME/sovereignty.json`, a repository's
  `.nospace/sovereignty.json`, any `TOKN_SOVEREIGNTY*` variable, or a
  `--sovereignty` flag in a launch script;
- before promoting a new TOKN binary into a regulated workspace; or
- before onboarding a regional endpoint for precmed or oncology work (DE),
  finrisk or legalai work (CH, EU), batterypass work (FR), or nucsci work (LOCAL).

Do not continue if a refusal below is allowed, an allowed endpoint is refused
without a documented reason, or a locked policy changes after a repository file
is added.

## Preconditions

1. **Use TOKN `v0.3.158` or newer.** `tokn version` must print `tokn 0.3.158` or
   a later version.
2. **External Dependency Preflight.** Run these checks first. Install anything
   missing, then rerun.

   **Bash**

   ```bash
   tokn version
   python3 --version      # Python 3.9+ runs the verifier
   go version             # optional: only for the Go matrix check
   ```

   **PowerShell**

   ```powershell
   tokn version
   python --version       # Windows usually provides `python`, not `python3`
   go version             # optional
   ```

   Install routes when something is missing:

   - **TOKN:** download `v0.3.158` or newer from your approved TOKN channel (the
     public distribution is `https://github.com/bhakthan/tokn-dist`) and put the
     binary on `PATH`. Confirm with `tokn version`.
   - **Python 3.9+:** `winget install --id Python.Python.3.12 -e` on Windows,
     `brew install python` on macOS, or your distribution's `python3` package on
     Linux.
   - **Go (optional):** `winget install --id GoLang.Go -e` on Windows,
     `brew install go` on macOS, or your distribution's `golang` package on Linux.

   Neither verifier needs OpenSSL, a model provider, a licence, or network access.
3. **Work only under `work/`.** TOKN writes session logs, judgment files, and
   `.nospace/` outputs into the current directory, and the REPL writes usage and
   cache state under `TOKN_HOME`. The steps below keep the operator home and the
   project repository under `work/`, which `.gitignore` excludes.
4. **No credentials.** This example needs no API key. Do not create a populated
   `.env`. `.env.example` is documentation of the variables, not configuration
   that this walkthrough reads.

### Setup

Run this from the example root (`examples/sovereignty-residency`).

**Bash**

```bash
mkdir -p work/home work/site/.nospace
export TOKN_HOME="$PWD/work/home"
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
unset TOKN_SOVEREIGNTY TOKN_SOVEREIGNTY_ALLOW_HOSTS TOKN_SOVEREIGNTY_LOCKED TOKN_SOVEREIGNTY_REGION
cd work/site
```

**PowerShell**

```powershell
New-Item -ItemType Directory -Force work\home, work\site\.nospace | Out-Null
$env:TOKN_HOME = (Resolve-Path work\home).Path
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
Remove-Item Env:TOKN_SOVEREIGNTY, Env:TOKN_SOVEREIGNTY_ALLOW_HOSTS, Env:TOKN_SOVEREIGNTY_LOCKED, Env:TOKN_SOVEREIGNTY_REGION -ErrorAction SilentlyContinue
Set-Location work\site
```

From here on, every command runs from `work/site`. `work/home` is the operator
layer (`TOKN_HOME`), and `work/site/.nospace/` is the repository layer. Policy
fixtures are at `../../policies/` from that directory, and the operator file is at
`../home/sovereignty.json`.

## Boundary model

```text
 OPERATOR LAYERS (trusted; applied first)
   $TOKN_HOME/sovereignty.json
   TOKN_SOVEREIGNTY, TOKN_SOVEREIGNTY_LOCKED, TOKN_SOVEREIGNTY_ALLOW_HOSTS (env)
   --sovereignty <REGION> (flag)
        |
        |   LOCK GATE, active when the operator layer sets locked: true
        |     - region may stay the same or narrow; widening or "off" is refused
        |     - telemetry suppression cannot be turned off
        |     - no new host or resource exceptions; the lock cannot be removed
        v
 REPOSITORY LAYER (least trusted; applied last)
   <repo>/.nospace/sovereignty.json
        |
        v
 EGRESS DECISION (URL evaluation only: no DNS lookup, no connection)
   loopback host ........................................ ALLOWED
   named host in the profile or operator allowlist ...... ALLOWED
   region token in its exact host position .............. ALLOWED if in profile
   regionless Azure AI host ............................. ALLOWED only if the exact
                                                          host is in
                                                          verified_resource_regions
   anything else ........................................ REFUSED (exit 1)
```

The layer order is observed behavior: an unlocked repository file overrides the
operator layer. Only `locked: true` in an operator layer stops that.

---

# Stage 1 — Worked: read every refusal before you trust the lock

## 1.1 Confirm the catalog and the status surface

**Bash and PowerShell**

```text
tokn sovereignty regions
tokn sovereignty regions --json
tokn --sovereignty EU sovereignty status --json
tokn sovereignty status --region EU --json
```

**Expected receipt.** The region list has exactly 12 codes in this order:

```text
AU  CA  CH  DE  EU  FR  IN  JP  LOCAL  SG  UK  US
```

Both `status` commands report `"region": "EU"` under `policy`.

> **Decision Point A — catalog.**
> - **Twelve codes in order, status reports EU:** continue.
> - **Missing or extra code, or a status that reports another region:** stop.
>   Capture `tokn version`, the binary path, and the full output for the release
>   owner.

## 1.2 Germany: precmed and oncology (GDPR, BDSG, BSI C5)

A German clinic runs variant-evidence and oncology review workloads in Frankfurt.
The four checks below all use `--region DE`.

**Bash and PowerShell**

```text
tokn sovereignty check https://bedrock-runtime.eu-central-1.amazonaws.com/v1 --region DE
tokn sovereignty check https://bedrock-runtime.us-east-1.amazonaws.com/v1 --region DE
tokn sovereignty check https://eu-central-1.us-east-1.amazonaws.com/v1 --region DE
tokn sovereignty check https://clinic-de-ai.openai.azure.com/openai/deployments/gpt/chat/completions --region DE
```

| Endpoint | Exit | Observed receipt (shortened) |
|---|---:|---|
| Frankfurt AWS `eu-central-1` | 0 | `ALLOWED [DE]: https://bedrock-runtime.eu-central-1.amazonaws.com/v1` |
| US East AWS `us-east-1` | 1 | `Error: sovereignty violation [DE / GDPR + BDSG + BSI C5]: refused bedrock-runtime.us-east-1.amazonaws.com — detected cloud region "us-east-1" is outside DE …` |
| Spoofed tenant `eu-central-1.us-east-1.amazonaws.com` | 1 | `… refused eu-central-1.us-east-1.amazonaws.com — detected cloud region "us-east-1" is outside DE …` |
| Regionless Azure OpenAI host | 1 | `… regionless Azure endpoint "clinic-de-ai.openai.azure.com" does not prove regional processing residency …` |

On a refusal, TOKN prints its usage block before the `Error:` line. Search for
`sovereignty violation`, not for the usage text.

Now prove that a declared region is not a binding. First install the
declared-only fixture as the operator layer and retry the Azure host.

**Bash**

```bash
cp ../../policies/de-declared-region-only.json ../home/sovereignty.json
tokn sovereignty check https://clinic-de-ai.openai.azure.com/openai/deployments/gpt/chat/completions
echo "exit=$?"
```

**PowerShell**

```powershell
Copy-Item ..\..\policies\de-declared-region-only.json ..\home\sovereignty.json -Force
tokn sovereignty check https://clinic-de-ai.openai.azure.com/openai/deployments/gpt/chat/completions
"exit=$LASTEXITCODE"
```

**Expected receipt:** exit 1 with `does not prove regional processing residency`,
even though this policy declares `germanywestcentral`.

Then install the exact-host binding and retry:

**Bash**

```bash
cp ../../policies/de-precmed-verified-azure.json ../home/sovereignty.json
tokn sovereignty check https://clinic-de-ai.openai.azure.com/openai/deployments/gpt/chat/completions
tokn sovereignty check https://bedrock-runtime.us-east-1.amazonaws.com/v1
```

**PowerShell**

```powershell
Copy-Item ..\..\policies\de-precmed-verified-azure.json ..\home\sovereignty.json -Force
tokn sovereignty check https://clinic-de-ai.openai.azure.com/openai/deployments/gpt/chat/completions
tokn sovereignty check https://bedrock-runtime.us-east-1.amazonaws.com/v1
```

**Expected receipt:** the Azure host prints `ALLOWED [DE]: …`; US East still
refuses with exit 1.

Remove the operator file before the next section so that each jurisdiction starts
clean:

**Bash:** `rm -f ../home/sovereignty.json`  **PowerShell:** `Remove-Item ..\home\sovereignty.json`

> **Decision Point B — regionless Azure.** A regionless Azure AI host may be a
> Global deployment processed outside the region in its name. Accept it only after
> the deployment SKU has been checked with the provider, then bind that one host.
> Do not widen the process-wide `declared_cloud_region` to cover it.

> **Critical thinking — a declared region is not evidence about a resource.**
> `declared_cloud_region` says where the process runs. It does not say where a
> specific Azure resource processes data. The package code states this directly:
> a process-wide declaration does not bind unrelated Azure resources or Global
> deployment SKUs. Only `verified_resource_regions` records an operator's
> verification for one exact host.

> **Critical thinking — the region is read from one position.** The AWS parser
> takes the label immediately before `amazonaws.com`. Tenant text on the left is
> inert, so `eu-central-1.us-east-1.amazonaws.com` is US. The reverse case is
> instructive too: `ap-south-1.eu-central-1.amazonaws.com` is allowed under DE,
> because the label before the AWS suffix is `eu-central-1`. This is an inference
> from the parser rule: only AWS controls the `amazonaws.com` suffix, so the label
> in that position is treated as the region.

## 1.3 Zurich versus the EU/EEA profile (finrisk, legalai)

A Zurich-hosted finance workspace uses a Swiss AWS region. The same URL is judged
against two profiles.

**Bash and PowerShell**

```text
tokn sovereignty check https://bedrock-runtime.eu-central-2.amazonaws.com/v1 --region CH
tokn sovereignty check https://bedrock-runtime.eu-central-2.amazonaws.com/v1 --region EU
```

**Expected receipts:**

- `ALLOWED [CH]: https://bedrock-runtime.eu-central-2.amazonaws.com/v1` (exit 0)
- `Error: sovereignty violation [EU / GDPR (Regulation 2016/679) & EU AI Act]: refused … detected cloud region "eu-central-2" is outside EU …` (exit 1)

> **Decision Point C — is Switzerland inside your analysis?** The EU/EEA profile
> excludes `eu-central-2` on purpose; its registry comment places Swiss regions in
> the CH profile. Whether Swiss processing satisfies your GDPR analysis is a legal
> call for the DPO. This command enforces TOKN's profile and nothing more.

## 1.4 France: a named sovereign host is not a region (batterypass)

**Bash and PowerShell**

```text
tokn sovereignty check https://api.mistral.ai/v1 --region FR
tokn sovereignty check https://bedrock-runtime.eu-west-3.amazonaws.com/v1 --region FR
tokn sovereignty check https://api.openai.com/v1 --region FR
```

**Expected receipts:** the first two print `ALLOWED [FR]: …`; the third exits 1
with `refused api.openai.com — host "api.openai.com" is not verified within FR
(GDPR + CNIL + SecNumCloud)`.

> **Critical thinking — a name is an exception, not a location.** `api.mistral.ai`
> passes because the FR profile names it. No region token is involved, so the
> check cannot prove where Mistral processes a request. The same host is refused
> under `--region DE`. Record why the provider is trusted, and treat a named host
> as an explicit decision, not as residency evidence.

## 1.5 Asia-Pacific sites: India, Japan, Singapore

Each Asia-Pacific site is judged against its own jurisdiction's region list. A
site's permitted region is refused at the other two sites.

**Bash and PowerShell**

```text
tokn sovereignty check https://bedrock-runtime.ap-south-1.amazonaws.com/v1 --region IN
tokn sovereignty check https://bedrock-runtime.ap-northeast-1.amazonaws.com/v1 --region IN
tokn sovereignty check https://bedrock-runtime.ap-northeast-1.amazonaws.com/v1 --region JP
tokn sovereignty check https://bedrock-runtime.ap-south-1.amazonaws.com/v1 --region JP
tokn sovereignty check https://bedrock-runtime.ap-southeast-1.amazonaws.com/v1 --region SG
tokn sovereignty check https://bedrock-runtime.ap-northeast-1.amazonaws.com/v1 --region SG
```

**Expected receipts:** the India `ap-south-1`, Japan `ap-northeast-1`, and Singapore
`ap-southeast-1` checks print `ALLOWED`. The other three exit 1 with
`sovereignty violation`.

> **Critical thinking — geography is not jurisdiction.** Tokyo and Singapore are
> both in Asia-Pacific, but the Singapore site is refused a Tokyo region. Each
> profile carries its own legal framework (DPDP, APPI, PDPA). Assign each workspace
> to one jurisdiction on purpose, rather than to the nearest region.

## 1.6 LOCAL air gap (nucsci)

The nuclear-engineering lab has no outbound path. Its policy allows loopback only.

**Bash and PowerShell**

```text
tokn sovereignty check http://127.0.0.1:11434/api/chat --region LOCAL
tokn sovereignty check http://localhost:8080/v1 --region LOCAL
tokn sovereignty check https://bedrock-runtime.eu-central-1.amazonaws.com/v1 --region LOCAL
tokn sovereignty check https://api.mistral.ai/v1 --region LOCAL
```

**Expected receipts:** the first two print `ALLOWED [LOCAL]: …`; the last two exit
1 with `LOCAL sovereignty permits loopback/on-premise endpoints only`.

> **Critical thinking — a loopback name is a URL-shape check.** The check accepts
> `localhost` and loopback IPs by their text. It does not resolve DNS, so it
> cannot see a hosts-file redirect, an SSH tunnel, or a reverse proxy on the same
> machine. Treat LOCAL as an architecture claim that also needs host-level egress
> denial. This command is the policy check, not the network control.

## 1.7 Operator-first layering under a locked EU policy

Install the locked operator layer. It is the `EU` policy with one named gateway
host, telemetry suppressed, and `locked: true`.

**Bash**

```bash
cp ../../policies/user-eu-locked.json ../home/sovereignty.json
tokn sovereignty status --json
tokn sovereignty check https://gateway.rhein-alpen.example.eu/v1
```

**PowerShell**

```powershell
Copy-Item ..\..\policies\user-eu-locked.json ..\home\sovereignty.json -Force
tokn sovereignty status --json
tokn sovereignty check https://gateway.rhein-alpen.example.eu/v1
```

**Expected receipts:** status shows `"region": "EU"` and `"locked": true`; the
gateway prints `ALLOWED [EU]: …`.

Now the repository attempts to change the policy. Each attempt is a separate file
at `.nospace/sovereignty.json`. Run `tokn sovereignty status --json` after each
one. Every attempt must exit 1.

| Repository file | Attempt | Observed receipt (shortened) |
|---|---|---|
| `project-illegal-widen-us.json` | widen EU to US | `locked sovereignty policy (EU) cannot be relaxed or switched to US` |
| `project-illegal-disable-off.json` | disable with `"region": "off"` | `locked sovereignty policy (EU) cannot be disabled at runtime` |
| `project-illegal-unlock.json` | `"locked": false` | `locked sovereignty policy (EU) cannot be unlocked` |
| `project-illegal-telemetry-on.json` | `"suppress_external_telemetry": false` | `locked sovereignty policy (EU) cannot re-enable external telemetry` |
| `project-unknown-field.json` | extra `"bypass": true` key | `parse sovereignty policy …: json: unknown field "bypass"` |

**Bash**

```bash
cp ../../policies/project-illegal-widen-us.json .nospace/sovereignty.json
tokn sovereignty status --json; echo "exit=$?"
```

**PowerShell**

```powershell
Copy-Item ..\..\policies\project-illegal-widen-us.json .nospace\sovereignty.json -Force
tokn sovereignty status --json
"exit=$LASTEXITCODE"
```

Repeat the same pattern for the other four fixtures.

Next, the operator's own flag is also bound by the lock. With the project file
removed, a widening flag fails:

**Bash:** `rm -f .nospace/sovereignty.json && tokn --sovereignty US sovereignty status --json; echo "exit=$?"`

**PowerShell:** `Remove-Item .nospace\sovereignty.json; tokn --sovereignty US sovereignty status --json; "exit=$LASTEXITCODE"`

**Expected receipt:** exit 1 with `cannot be relaxed or switched to US`.

Then the one allowed repository change: narrowing.

**Bash**

```bash
cp ../../policies/project-de-narrow.json .nospace/sovereignty.json
tokn sovereignty status --json
tokn sovereignty check https://gateway.rhein-alpen.example.eu/v1; echo "exit=$?"
```

**PowerShell**

```powershell
Copy-Item ..\..\policies\project-de-narrow.json .nospace\sovereignty.json -Force
tokn sovereignty status --json
tokn sovereignty check https://gateway.rhein-alpen.example.eu/v1
"exit=$LASTEXITCODE"
```

**Expected receipts:** status reports `"region": "DE"`, `"locked": true`,
`"source": "project-config"`, and no `allowed_hosts` key. The gateway is refused
with exit 1, because the EU-only host exception was discarded by the narrowing.

> **Decision Point D — who owns the lock.** Only the operator layer may lock. A
> repository file is a request. When it asks to widen, unlock, or re-enable
> telemetry, the correct response is a change request to the DPO, not a local edit
> to the lock.

> **Critical thinking — narrowing is not free.** A narrowing repository file
> still removes every host exception that was verified only for the broader
> jurisdiction. Check that a legitimate endpoint did not disappear before you
> accept the narrowing.

## 1.8 Cross-feature: `--sovereignty` in the route planner, under the lock

Keep the locked EU operator layer from 1.7 and make sure no repository file is
present. The planner now sees the lock. A flag that narrows (EU to DE) passes, and
a flag outside the locked jurisdiction's family (EU to CH) is refused.

**Bash**

```bash
rm -f .nospace/sovereignty.json
tokn --sovereignty DE route harness --domain precmed --prompt "summarize de-identified variant evidence" --json
tokn --sovereignty CH route harness --domain finrisk --prompt "summarize a reviewed liquidity stress scenario" --json; echo "exit=$?"
```

**PowerShell**

```powershell
Remove-Item .nospace\sovereignty.json -ErrorAction SilentlyContinue
tokn --sovereignty DE route harness --domain precmed --prompt "summarize de-identified variant evidence" --json
tokn --sovereignty CH route harness --domain finrisk --prompt "summarize a reviewed liquidity stress scenario" --json
"exit=$LASTEXITCODE"
```

**Expected receipts:**

- The DE plan shows `"sovereignty_region": "DE"`, a non-empty `policy_digest`,
  `"execution_authority": "denied"`, and `"status": "needs_operator"`. The precmed
  plan records `"domain": "precmed"` under `intelligence_routing.obligations`, with
  `"safety_critical": true`. `needs_operator` means the plan lists what an
  operator must still supply. It is planning output and grants no execution.
- The CH flag exits 1 with `locked sovereignty policy (EU) cannot be relaxed or
  switched to CH`. No plan is produced.

Then remove the operator file and repeat the CH command. It now plans with
`"sovereignty_region": "CH"`, because nothing locks the policy. This shows the
lock, not the flag, decided the first result.

**Bash:** `rm -f ../home/sovereignty.json && tokn --sovereignty CH route harness --domain finrisk --prompt "summarize a reviewed liquidity stress scenario" --json`

**PowerShell:** `Remove-Item ..\home\sovereignty.json; tokn --sovereignty CH route harness --domain finrisk --prompt "summarize a reviewed liquidity stress scenario" --json`

Without `--sovereignty`, a plan has no `sovereignty_region`. A flag of `--sovereignty EU`
instead of `DE` changes the `policy_digest`, so the digest identifies the effective
policy.

> **Decision Point E — plan is not permission.** A route plan describes what TOKN
> would route and what an operator must still supply. It never grants execution.
> Record the `policy_digest` with the plan, so a reviewer can tell which policy
> produced it.

### Interactive REPL (operator-only `/sovereignty` and `/learn sovereignty`)

Run the REPL in `work/site`. The `mock` provider is an offline test provider, and
`--usage-analytics=false` keeps usage rows out of the operator home.

**Bash and PowerShell**

```text
tokn agent-repl --model-provider mock --repo-root . --usage-analytics=false
```

Before typing commands, install the locked narrowing state again so the REPL is
tested against the policy that matters (DE, locked, with EU's host removed):

**Bash:** `cp ../../policies/user-eu-locked.json ../home/sovereignty.json && cp ../../policies/project-de-narrow.json .nospace/sovereignty.json`

**PowerShell:** `Copy-Item ..\..\policies\user-eu-locked.json ..\home\sovereignty.json -Force; Copy-Item ..\..\policies\project-de-narrow.json .nospace\sovereignty.json -Force`

Then at the `tokn>` prompt, type:

```text
/sovereignty status
/sovereignty set US
/sovereignty off
/sovereignty allow-host partner.example.jp
/sovereignty check https://gateway.rhein-alpen.example.eu/v1
/learn sovereignty
/exit
```

**Expected receipts:**

- `/sovereignty status` shows `Sovereignty: ACTIVE [DE — Germany]` with
  `Locked: true`.
- `/sovereignty set US` prints `✗ sovereignty violation: locked sovereignty policy (DE) cannot be relaxed or switched to US`.
- `/sovereignty off` prints `cannot be disabled at runtime`.
- `/sovereignty allow-host partner.example.jp` prints `prohibits adding host exception "partner.example.jp" at runtime`.
- `/sovereignty check` on the gateway prints `✗ sovereignty violation [DE / …]: refused gateway.rhein-alpen.example.eu`.
- `/learn sovereignty` prints lesson 211/212 for TOKN Sovereignty.

> **Decision Point F — REPL output is not a gate.** A refused REPL command prints
> `✗` and the session keeps running to `/exit`, so the session's own exit status
> does not reflect the refusal. Use the CLI (`tokn sovereignty check …`, exit 1 on
> refusal) for every automated gate, and use the REPL only to inspect and rehearse.

> **Domain grounding.** Domain plugs such as precmed are licence-gated. In the
> community tier, `tokn agent-run --mode precmed` is refused with `requires a TOKN
> trial or paid license`, so the offline route plan above is the community-tier
> evidence for the domain. A live domain-mode check, such as
> `tokn --sovereignty DE agent-repl --mode precmed`, needs a trial licence, and this
> runbook does not run it.

## 1.9 Run the two verifiers

Both verifiers use their own scratch directories and do not read `work/` or your
`TOKN_HOME`. Run them from the example root.

**Bash**

```bash
cd ../..
python3 scripts/verify_sovereignty_runbook.py --tokn tokn
go run scripts/check_policy_matrix.go --tokn tokn
```

**PowerShell**

```powershell
Set-Location ..\..
python scripts\verify_sovereignty_runbook.py --tokn tokn
go run scripts\check_policy_matrix.go --tokn tokn
```

**Expected receipt:** each command exits 0, prints one `PASS` line per check, and
ends with `ALL CHECKS PASSED`. The Python verifier runs 41 checks across the
binary contract, all 12 regions, the domain endpoints, the Azure binding, the
layering matrix, the LOCAL narrowing, and the route composition. The Go matrix checks
every cell of a 9-endpoint by 8-jurisdiction table, plus 4 spoof cases and 2
fail-closed region checks.

> **Decision Point G — the verifier proves the binary, not your policy.** A passing
> verifier shows that this TOKN build behaves as documented on fixtures in this
> example. It does not prove that your real operator layer is correct. Repeat the
> Stage 1 checks against your real `$TOKN_HOME` in a staging workspace before you
> rely on it.

## 1.10 Capture the Stage 1 receipt

Retain only:

- `tokn version` and the binary's path;
- the twelve-region list and both status receipts;
- the four Frankfurt, US East, spoof, and Azure checks, with their exit codes;
- the declared-only refusal and the exact-host binding;
- the Zurich CH and EU pair, the France, Asia-Pacific, and LOCAL receipts;
- the five repository refusals, the flag refusal, and the narrowing receipt;
- the two route plans with their `sovereignty_region` and `policy_digest`;
- the Python and Go verifier `ALL CHECKS PASSED` lines.

Stage 1 is complete when every refusal exits 1 and every allowed endpoint exits 0.
Do not proceed if any single check differs.

---

# Stage 2 — Guided: predict, then verify

Work in `work/site`. Before each run, write down your prediction. Expected results
are in the answer table at the end of this stage.

## Exercise A — an unlocked operator layer is only a default

Install an unlocked operator file that selects France, then a repository file that
selects Germany.

**Bash**

```bash
rm -f .nospace/sovereignty.json
printf '{"region":"FR"}\n' > ../home/sovereignty.json
printf '{"region":"DE"}\n' > .nospace/sovereignty.json
tokn --sovereignty CH sovereignty status --json
```

**PowerShell**

```powershell
Remove-Item .nospace\sovereignty.json -ErrorAction SilentlyContinue
Set-Content -Encoding ascii ..\home\sovereignty.json '{"region":"FR"}'
Set-Content -Encoding ascii .nospace\sovereignty.json '{"region":"DE"}'
tokn --sovereignty CH sovereignty status --json
```

**Predict:** which region is effective, and which source is named? Then change the
operator file to `{"region":"FR","locked":true}`, run `tokn sovereignty status --json`
with no flag, and predict again.

**Bash (second run)**

```bash
printf '{"region":"FR","locked":true}\n' > ../home/sovereignty.json
tokn sovereignty status --json; echo "exit=$?"
```

**PowerShell (second run)**

```powershell
Set-Content -Encoding ascii ..\home\sovereignty.json '{"region":"FR","locked":true}'
tokn sovereignty status --json
"exit=$LASTEXITCODE"
```

**Expected second result:** exit 1 with `cannot be relaxed or switched to DE`.
The repository's DE file is the only thing that changed.

> **Critical thinking.** The repository layer is applied last. Without a lock, it
> replaces the operator's choice, even when the flag says CH. The lock is the only
> control that stops this. The same file, with `locked: true`, becomes a refused
> widening from FR to DE.

## Exercise B — a per-host binding is exact

Start from `de-precmed-verified-azure.json`. Change the bound region from
`germanywestcentral` to `eastus`, and predict whether the Azure host passes.

**Predict:** refused. A binding must also name a region that is in the DE profile.
Then restore the correct region and confirm the host passes again.

## Exercise C — lock arithmetic

With `user-eu-locked.json` installed as the operator layer, predict whether a
repository file that selects `LOCAL` is accepted. Then predict whether a
repository file that selects `DE` is accepted when the operator layer is locked to
`LOCAL`.

> **Critical thinking.** LOCAL is always a legal tightening because it has no
> cloud egress. Once the operator layer is LOCAL, moving back to EU is a widening
> and is refused.

## Exercise D — hunt the spoof

Under `--region DE`, predict the result of each URL before you run it:

1. `https://bedrock-runtime.eu-central-1.amazonaws.com/v1`
2. `https://eu-central-1.example.amazonaws.com/v1`
3. `https://bedrock-runtime.eu-central-1.amazonaws.com.evil.example/v1`
4. `https://bedrock-runtime.ap-south-1.amazonaws.com/v1`
5. `https://ap-south-1.eu-central-1.amazonaws.com/v1`

Run them with `tokn sovereignty check <url> --region DE` and compare. Item 5 is
allowed because the label before `amazonaws.com` is `eu-central-1`. Explain why
that is different from a spoof.

## Exercise E — a host exception must come from the operator layer

Under a locked SG operator layer with no host exceptions, predict whether a
repository file that adds `partner-api.example.jp` is accepted. Then predict whether
the same host passes when it is written into the operator file before the lock.

> **Decision Point H — host exceptions are legal decisions.** Every named host is
> a permanent exception to the region rule. The engineering control is that the
> operator writes it, not that the repository asks for it. Stage 3 depends on this.

## Answer table

| Exercise | Expected result |
|---|---|
| A, unlocked FR operator file, repository DE | `region` is `DE`; `source` is `project-config`. Adding `"locked": true` to the operator file makes the DE repository file refused |
| B, binding `eastus` under DE | Refused with `does not prove regional processing residency` |
| C, locked EU then repository `LOCAL` | Accepted (narrowing). With a LOCAL operator layer, a repository `DE` file is refused |
| D, spoof hunt | 1 allowed; 2, 3, 4 refused; 5 allowed (`eu-central-1` is the label before `amazonaws.com`) |
| E, repository adds a host under locked SG | Refused with `cannot add or retain unverified host exception`. The same host in the operator file before the lock is allowed |

---

# Stage 3 — Problem-only transfer: a Singapore pilot with one named partner

No worked answer is given. Design the workspace from the contract below, then
prove it with the same tools.

## Scenario

Rhein-Alpen opens a Singapore pilot for a PDPA-scoped clinical-data review
workspace. The pilot must reach:

- Singapore AWS Bedrock in `ap-southeast-1`;
- one Azure OpenAI host, `pilot-sg-ai.openai.azure.com`, that must be bound to a
  Singapore-permitted region;
- one named partner API, `partner-api.example.jp`, hosted in Japan. The DPO has
  approved this exception on the basis that the partner has a written processing
  commitment. The approval is recorded outside this example.

Nothing else is approved: no US or EU endpoint, no other host, and no change of
region by a repository.

## Contract

- The operator file lives in `TOKN_HOME` and declares `region: SG`, `locked: true`,
  and `suppress_external_telemetry: true`.
- Host exceptions and per-host bindings are written into the operator file before
  the lock. They must not be added by a repository file or by an environment
  variable after the lock.
- Only the documented policy keys may appear: `region`, `allowed_hosts`,
  `verified_resource_regions`, `declared_cloud_region`,
  `suppress_external_telemetry`, and `locked`.
- The repository file may narrow only. In this scenario it can stay at SG, or
  pin the same SG region, but it cannot add a host.

## Acceptance criteria

1. `tokn sovereignty status --json` shows `region: SG`, `locked: true`, and
   `suppress_external_telemetry: true`. It lists exactly one `allowed_hosts`
   entry, `partner-api.example.jp`.
2. `tokn sovereignty check https://bedrock-runtime.ap-southeast-1.amazonaws.com/v1`
   is allowed. `us-east-1` and `ap-northeast-1` are refused.
3. `tokn sovereignty check https://partner-api.example.jp/v1` is allowed, and
   `tokn sovereignty status --json` shows the host under `allowed_hosts`, which is
   where the exception must be traceable.
4. `tokn sovereignty check https://pilot-sg-ai.openai.azure.com/openai/deployments/x/chat/completions`
   is allowed only through an exact-host binding to a Singapore region. A binding
   to `eastus` is refused.
5. A repository file that adds `allowed_hosts`, selects `JP`, or sets `locked` to
   false makes the command exit 1 with a sovereignty violation. No policy is
   applied from that file.
6. `tokn --sovereignty SG route harness …` reports `sovereignty_region: SG`, and
   you record the `policy_digest` with the review receipt.
7. Every refusal exits 1 and prints `sovereignty violation`, or prints the
   matching lock message.

> **Decision Point I — a Japan-hosted partner under a Singapore policy.** The
> region rule says JP is outside SG. A named host exception is how the approved
> partner is reached. Whether that is lawful for PDPA-scoped data is a legal
> decision for the DPO, not a configuration decision. The configuration records
> the decision; it does not justify it.

> **Critical thinking — exceptions accumulate.** Every host exception widens the
> blast radius of the lock. Prefer a regional endpoint whenever one exists, and
> review the list of exceptions at each trigger.

## Stage 3 checklist

- [ ] Operator file in `TOKN_HOME` only; no repository file adds a host.
- [ ] Acceptance criteria 1-7 observed, each with its exit code.
- [ ] The DPO's approval for the partner exception is referenced by identifier in
      the receipt, not by the content of the approval.
- [ ] The verifier scripts pass against the binary used for the pilot.

---

## Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| `sovereignty violation … detected cloud region "X" is outside DE` | Endpoint region is not in the profile | Use an endpoint in the jurisdiction's regions |
| `… regionless Azure endpoint … does not prove regional processing residency` | No exact-host binding | Verify the SKU with the provider, then bind that exact host to a permitted region |
| `json: unknown field "…"` | Extra or misspelled key | Use only the six documented keys |
| `unknown sovereignty region "X"` | Typo in the code | Use a code from `tokn sovereignty regions` |
| `no sovereignty region active` | No flag, variable, or file selects a region | Pass `--region` or install an operator file |
| `cannot be relaxed`, `cannot be unlocked`, `cannot re-enable telemetry` | A repository file asked to widen under a lock | Remove the change and open a request to the operator owner |
| `python3: command not found` on Windows | `python3` is not on PATH (common on Windows) | Use `python` in the PowerShell blocks |

## Human authority

- A human operator, approved by the DPO, writes and locks `$TOKN_HOME/sovereignty.json`
  and any `TOKN_SOVEREIGNTY*` variables used in production.
- A repository file is a request. The lock refuses widening; the response is a
  change request, not a local edit.
- Every host exception and regional binding is a legal and operational decision.
  TOKN records the name and the verification, not the reason.
- The sovereignty package is designed as operator-only and is not exposed as an LLM
  tool, so a model cannot inspect, relax, or disable an active policy. This is the
  package's stated contract, not something this walkthrough tests.
- The DPO or a named delegate signs the Stage 1 receipt. A passing verifier is
  evidence for that signature, not a substitute for it.

## Cleanup

Return to the example root and remove the scratch state. In the walkthrough, `work/`
holds only synthetic fixtures copied from `policies/`.

**Bash**

```bash
cd ../..
rm -rf work
unset TOKN_HOME TOKN_NO_REGISTER TOKN_NO_UPDATE_CHECK
```

**PowerShell**

```powershell
Set-Location ..\..
Remove-Item -Recurse -Force work -ErrorAction SilentlyContinue
Remove-Item Env:TOKN_HOME, Env:TOKN_NO_REGISTER, Env:TOKN_NO_UPDATE_CHECK -ErrorAction SilentlyContinue
```

Keep the receipts from Stage 1 and Stage 3 in the governance system. Do not copy a
real operator policy into this example directory. If you used a real `TOKN_HOME`
during a staging run, leave it where your operator process keeps it.

## Files in this example

| Path | Purpose |
|---|---|
| `README.md` | This runbook |
| `.env.example` | Placeholder variables for a trusted workstation; not read by the walkthrough |
| `.gitignore` | Excludes `.env`, `.nospace/`, `.tokn/`, `work/`, `out/`, caches, and logs |
| `policies/user-eu-locked.json` | Locked EU operator layer with one named gateway host |
| `policies/project-de-narrow.json` | Valid repository narrowing from locked EU to DE |
| `policies/de-declared-region-only.json` | DE with a declared region and no exact binding (refused for Azure) |
| `policies/de-precmed-verified-azure.json` | DE with an exact-host Azure binding (allowed) |
| `policies/project-illegal-widen-us.json` | Repository attempt to widen to US (refused under lock) |
| `policies/project-illegal-disable-off.json` | Repository attempt to disable (refused under lock) |
| `policies/project-illegal-unlock.json` | Repository attempt to unlock (refused under lock) |
| `policies/project-illegal-telemetry-on.json` | Repository attempt to re-enable telemetry (refused under lock) |
| `policies/project-unknown-field.json` | Unknown key (refused by strict decoding) |
| `policies/local-nucsci-airgap.json` | LOCAL loopback-only policy for the air-gapped lab |
| `scripts/verify_sovereignty_runbook.py` | Primary verifier (Python 3.9+, standard library) |
| `scripts/check_policy_matrix.go` | CI-ready Go matrix verifier (standard library) |
