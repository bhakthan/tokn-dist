# Helios Energy & Robotics Platform (Fictitious Org Example)

## Zero-trust gRPC domain tool service and cross-domain handoff runbook

Use this worked runbook to validate a staging candidate of **TOKN v0.3.157** before
specialized climate, nuclear, physical-AI, synthetic-biology, atmospheric,
genomics, drug-discovery, materials, and neuroscience tools are exposed to
internal callers.

> **Fictitious org example & safety scope.** *Helios Energy & Robotics Platform* is
> a fictional organization created purely for this walkthrough and is unaffiliated
> with any real-world company. Every JSON file in this example is synthetic and is
> not a production robotics policy, nuclear-safety basis, or authorization to
> operate equipment.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.157` |
| Learning level | **Worked → Guided → Problem-Only** |
| Tier | **Community** for Steps 1-5 |
| Model | **None required** for Steps 1-5; all checks are offline |
| Optional live `--mode` check | Trial/licence required for `agent-run` |
| Primary audience | Platform SRE, platform security, scientific tool owners |
| Expected duration | 25-40 minutes |

## Trigger condition

Run this procedure:

- before promoting a new TOKN binary into staging;
- after changing domain tool-service, TLS, bearer-token, or workspace-root
  configuration;
- after receiving a domain handoff package for promotion; or
- as evidence for a zero-trust control review.

Do not continue if a receipt, digest, USL assertion, shutdown deadline, or
fail-closed test differs from this runbook.

## Preconditions

1. Use TOKN `v0.3.157` or newer.
2. Run from this directory:

   **Bash**

   ```bash
   cd examples/domain-grpc-toolsvc
   python3 --version
   ```

   **PowerShell**

   ```powershell
   Set-Location examples\domain-grpc-toolsvc
   python --version
   ```

   Python 3.9+ is required by the offline verifier.
3. Keep the token, TLS private key, and populated `.env` out of source control.
   `.gitignore` already covers them.
4. Disable shell history for real production credentials; never copy a real token
   into a terminal transcript.
5. For the staging TLS certificate exercise only, verify OpenSSL is available:

   ```bash
   openssl version
   ```

   If it is missing, install it before generating a staging certificate:
   `winget install --id ShiningLight.OpenSSL.Light -e` on Windows,
   `brew install openssl` on macOS, or your operating system package manager's
   OpenSSL package on Linux. OpenSSL is not needed for Steps 1-5.

## Zero-trust architecture

```text
+-------------------+       TLS + bearer token        +---------------------------+
| CI / remote       |  ---------------------------->  | tokn toolsvc serve        |
| workspace / agent |    token supplied through ENV    |                           |
+-------------------+                                  | [ Domain Blocking Hooks ] |
                                                       | [ Pinned --repo-root ]    |
                                                       | [ Isolated subprocess ]   |
                                                       +-------------+-------------+
                                                                     |
                                                       authenticated receipt + gate
                                                                     v
                                                             +---------------+
                                                             | Audit trail / |
                                                             | promotion log |
                                                             +---------------+

Caller identity and transport are untrusted until TLS succeeds and the bearer
token is accepted. The domain layer still validates every RPC; a successful
transport handshake is not domain authorization.
```

### Why the layers are deliberately separate

- **TLS authenticates the service and protects the channel; mTLS, when provided by
  the deployment platform, authenticates the caller certificate. A bearer token
  is application authentication. Neither substitutes for in-service domain
  blocking hooks.** A correctly encrypted request can still ask a domain tool to
  violate a torque, criticality, provenance, or policy constraint. The domain
  hooks must remain active on every RPC.
- **Bearer tokens never belong on `argv`.** A `--token` argument can leak through
  `ps`, process monitors, crash capture, command history, and CI logs. The
  supported flow is `--token-env`, with the secret remaining in the child
  process environment.
- **`--repo-root` is a capability boundary.** Pinning the workspace prevents a
  tool from resolving relative inputs against the caller's machine or reaching
  another workspace. It is especially important for file-based robotics and
  nuclear analysis inputs.

## Stage 1 — Worked: discover, refuse, serve, and verify

The commands in this stage are the complete offline promotion check.

### 1.1 Create an ephemeral bearer token

The token below is random and remains in the environment; it is never a CLI flag.
Replace it with your secret-store injection mechanism in staging.

**Bash**

```bash
export TOKN_TOOLSVC_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
```

**PowerShell**

```powershell
$bytes = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
$env:TOKN_TOOLSVC_TOKEN = [Convert]::ToBase64String($bytes)
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
```

### 1.2 Discover all nine domain services

**Bash and PowerShell**

```text
tokn toolsvc list
tokn toolsvc list --json
```

**Expected receipt**

The table and JSON must contain exactly these domains:

```text
atmchem  climsci  drugdisc  genomics  matsci
neurosci nucsci   physai    synbio
```

**Decision Point A — catalog**

- **9/9 and no extras:** continue.
- **Missing/extra domain:** stop; do not deploy this binary.
- **Invalid JSON:** stop; capture the complete stdout and stderr as a release
  blocker.

### 1.3 Prove all four fail-closed refusal cases

Each command below must exit **non-zero**. Preserve `TOKN_TOOLSVC_TOKEN` for the
first two cases.

#### Refusal 1 — unknown domain

**Bash and PowerShell**

```text
tokn toolsvc serve --domain nonexistent --listen 127.0.0.1:0 --repo-root . --token-env TOKN_TOOLSVC_TOKEN
```

Expected reason: `unsupported tool service domain "nonexistent"`.

#### Refusal 2 — non-loopback without TLS

**Bash and PowerShell**

```text
tokn toolsvc serve --domain climsci --listen 0.0.0.0:0 --repo-root . --token-env TOKN_TOOLSVC_TOKEN
```

Expected reason: `requires both --tls-cert and --tls-key`.

#### Temporarily remove the token for Refusals 3 and 4

**Bash**

```bash
unset TOKN_TOOLSVC_TOKEN
```

**PowerShell**

```powershell
Remove-Item Env:TOKN_TOOLSVC_TOKEN -ErrorAction SilentlyContinue
```

#### Refusal 3 — non-loopback without a bearer token

The deliberately missing certificate files are not opened because the token
validation fails first.

**Bash and PowerShell**

```text
tokn toolsvc serve --domain nucsci --listen 0.0.0.0:0 --repo-root . --token-env TOKN_TOOLSVC_TOKEN --tls-cert missing.pem --tls-key missing.key
```

Expected reason: `requires a non-empty bearer token in TOKN_TOOLSVC_TOKEN`.

#### Refusal 4 — loopback without token or explicit insecure allowance

**Bash and PowerShell**

```text
tokn toolsvc serve --domain climsci --listen 127.0.0.1:0 --repo-root . --token-env TOKN_TOOLSVC_TOKEN
```

Expected reason: `requires a bearer token in TOKN_TOOLSVC_TOKEN or explicit --allow-insecure-loopback`.

`--allow-insecure-loopback` is an explicit development escape hatch, not an
enterprise staging default.

### Fail-closed negative verification matrix

| Case | Misconfiguration | Required result | Corrective action |
|---|---|---|---|
| 1 | Unknown `--domain` | Non-zero; unsupported-domain receipt | Select one of the 9 listed domains |
| 2 | `0.0.0.0`/remote interface without `--tls-cert` and `--tls-key` | Non-zero; TLS-pair receipt | Mount a trusted certificate and key |
| 3 | Non-loopback bind without bearer token | Non-zero; empty-token receipt | Inject a non-empty token through the named environment variable |
| 4 | Loopback bind without token or explicit allowance | Non-zero; loopback-token receipt | Inject a token; only use the explicit flag for isolated local development |

**Decision Point B — fail-closed matrix**

- **All four refuse for the stated reasons:** restore the token and continue.
- **Any case starts listening or gives an unrelated error:** stop; treat the
  staging candidate as unsafe.

Restore a fresh token as in §1.1 before the next step.

### 1.4 Start an authenticated loopback `climsci` service

**Bash and PowerShell**

```text
tokn toolsvc serve --domain climsci --listen 127.0.0.1:0 --repo-root . --token-env TOKN_TOOLSVC_TOKEN
```

**Expected receipt**

```text
climsci: 3 domain hooks (jet_colormap_blocking, bias_correction_provenance, ar6_confidence_gate) active
127.0.0.1:<ephemeral-port>
```

Your local license banner may appear before those lines; it is not part of the
service address receipt. The process must remain running after printing the
address. Press `Ctrl+C` once. It must stop without hanging or requiring a forced
kill.

**Decision Point C — service health**

- **Hook receipt + loopback address + prompt return on `Ctrl+C`:** continue.
- **No bound address, process exit, or blocked shutdown:** stop and preserve the
  command output for the release owner.

The startup receipt records active domain blocking hooks. The service applies
its domain execution policy and pinned root to each RPC; transport success alone
does not bypass those controls.

### 1.5 Verify invariant gates

**Bash and PowerShell**

```text
tokn doctor drift --repo-root .
tokn doctor drift --json --repo-root .
tokn doctor sync
tokn doctor sync --json
```

The human-readable commands must report success. The JSON receipts should match
this structure (absolute `repo_root` values vary by machine):

```json
{"ok":true,"repo_root":"<absolute-runbook-path>","passed":4,"total":4,"results":[{"name":"cross-domain-corridor-mesh","passed":true},{"name":"core-command-registry","passed":true},{"name":"provider-fallback-locality","passed":true},{"name":"introspect-surface-populated","passed":true}]}
```

```json
{"ok":true,"passed":2,"total":2,"results":[{"spec":"domain-modes","ok":true},{"spec":"corridor-domains","ok":true}]}
```

**Decision Point D — invariants**

- **`4/4` drift and `2/2` sync:** capture both receipts and continue.
- **`ok:false`, parse failure, or missing invariant:** stop promotion.

### Optional live agent check

This is outside the offline Community checks and requires a trial/licence plus
provider configuration. `--mode` belongs only on `agent-run` or `agent-repl`.
Do not use the invalid global form `tokn --mode physai`.

```text
tokn agent-run --mode physai --repo-root . --prompt "Check that the synthetic deployment package and policy envelope have matching provenance; do not edit files."
```

### Step 1-5 verification receipt

Run the deterministic offline verifier against `tokn` on `PATH`:

**Bash**

```bash
python3 scripts/verify_toolsvc_runbook.py
```

**PowerShell**

```powershell
python scripts\verify_toolsvc_runbook.py
```

Or provide an explicit binary path:

```text
python scripts/verify_toolsvc_runbook.py --tokn <path-to-tokn>
```

The final line must be `ALL CHECKS PASSED`.

## Stage 2 — Guided: verify and then tamper a handoff

This stage exercises the payload boundary independently of the transport.

### 2.1 Review the `physai` → `robotics` package

Open:

- `data/physai-deployment-package.json`
- `data/policy-envelope.json`

The package pins the policy artifact by relative path and exact SHA-256 digest.
The verifier hashes the bytes of the policy envelope, so whitespace or policy
content tampering is detectable.

**Learner checkpoint**

1. Compute the SHA-256 receipt with your standard approved hash tool.
2. Predict whether changing the policy date, torque limit, or one whitespace byte
   will alter the digest.
3. Run the verifier from the previous section and confirm its `physai handoff`
   line.

### 2.2 Review the `nucsci` criticality case

Open `data/nucsci-criticality-case.json`. Confirm the safety inequality is
evaluated independently:

```text
keff + 2*sigma = 0.91372 + 2*0.00041 = 0.91454
0.91454 < 0.92000
USL margin = 0.00546
post-cooling: 12 years >= 8 years
active cases: 1
```

The service-side nuclear workflow executes isolated Python with `-I` and a
minimal allowlisted environment. The `1` active-case assertion is an active-case
check, not a permission to run concurrent cases. This synthetic document still
requires real-program approval.

**Decision Point E — handoff safety**

- **Digest matches and the strict inequality holds:** eligible for human review.
- **Digest differs, `keff + 2*sigma == usl`, or a value exceeds USL:** reject;
  equality is not acceptable because the rule is strict.
- **Cooling or declared-margin receipt disagrees:** reject the package.

### 2.3 Intentionally tamper one policy byte

These commands mutate a temporary copy back into the working policy, run the
verifier, and then restore the original. The final `approved-for-staginG` variant
changes one byte (`g` → `G`).

**Bash**

```bash
mkdir -p work
cp data/policy-envelope.json work/policy-envelope.original.json
python3 -c "from pathlib import Path; p=Path('data/policy-envelope.json'); b=p.read_bytes(); p.write_bytes(b.replace(b'approved-for-staging', b'approved-for-staginG', 1))"
set +e
python3 scripts/verify_toolsvc_runbook.py
tamper_rc=$?
set -e
cp work/policy-envelope.original.json data/policy-envelope.json
rm -f work/policy-envelope.original.json
test "$tamper_rc" -ne 0
rmdir work 2>/dev/null || true
```

**PowerShell**

```powershell
New-Item -ItemType Directory -Force work | Out-Null
Copy-Item data\policy-envelope.json work\policy-envelope.original.json
python -c "from pathlib import Path; p=Path('data/policy-envelope.json'); b=p.read_bytes(); p.write_bytes(b.replace(b'approved-for-staging', b'approved-for-staginG', 1))"
python scripts\verify_toolsvc_runbook.py
$tamperRc = $LASTEXITCODE
Copy-Item work\policy-envelope.original.json data\policy-envelope.json -Force
Remove-Item work\policy-envelope.original.json
if ($tamperRc -eq 0) { throw "Tampered policy unexpectedly passed" }
```

**Expected failure receipt**

```text
FAIL: policy digest mismatch: declared=5113d88eb..., actual=<different digest>
```

Confirm the original is restored by rerunning the verifier. The final line must
again be `ALL CHECKS PASSED`.

## Stage 3 — Problem-Only Transfer: non-loopback `nucsci` service

Configure a **different team workspace** with no hints copied from the worked
`climsci` service beyond these constraints:

- domain: `nucsci`;
- bind: the team workspace's approved staging interface and port;
- pinned root: a separate workspace directory, not this example directory;
- token variable: `HELIOS_NUCSCI_TOKEN`;
- TLS certificate and private key: mounted read-only from the team's secret
  mechanism;
- environment: `TOKN_NO_REGISTER=1` and `TOKN_NO_UPDATE_CHECK=1`;
- no token in argv, shell transcript, ticket, or service definition.

Use the exact serve contract:

```text
tokn toolsvc serve --domain nucsci --listen <approved-address> --repo-root <team-workspace> --token-env HELIOS_NUCSCI_TOKEN --tls-cert <certificate-file> --tls-key <private-key-file>
```

### Staging certificate setup

For a controlled training environment, this command creates a self-signed
certificate. Production uses your enterprise CA:

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 30 \
  -keyout work/nucsci-staging.key \
  -out work/nucsci-staging.crt \
  -subj "/CN=nucsci-staging.helios.example/O=Helios Energy & Robotics Platform" \
  -addext "subjectAltName=DNS:nucsci-staging.helios.example,IP:10.42.7.23"
openssl verify -CAfile work/nucsci-staging.crt work/nucsci-staging.crt
```

Change the DNS/IP values to the approved interface. Restrict the key to the
service identity, and do not promote a self-signed training certificate.

### Problem-only stop criteria

Stop before production handoff until you can produce evidence for every item:

- The listener prints the approved address and remains healthy.
- The remote bind refuses to start without its TLS pair.
- The remote bind refuses to start without `HELIOS_NUCSCI_TOKEN`.
- A caller using an invalid or absent bearer token cannot invoke a tool.
- `--repo-root` resolves to the separate team workspace; an input with `../`
  traversal does not reach another workspace.
- The nuclear workflow reports the active-case/USL receipt for the supplied test
  case.
- `tokn doctor drift --json --repo-root <team-workspace>` and
  `tokn doctor sync --json` parse and report all invariants passing.
- `Ctrl+C` or the orchestrator stop signal returns the process within 8 seconds.
- The audit record identifies the binary, certificate identity, workspace root,
  domain, and operator, but never the bearer token.

## Troubleshooting decision table

| Symptom | Likely cause | Action |
|---|---|---|
| Unsupported domain | Typo or unsupported binary | Compare exactly with `tokn toolsvc list --json`; stop if 9/9 is not present |
| Weak token | Environment token is shorter than policy permits | Replace with at least 32 bytes of cryptographic randomness |
| Non-loopback requires TLS | Safe default is doing its job | Supply the certificate/key pair; never switch to an unrelated bind to bypass it |
| Non-loopback requires bearer token | Named environment variable is empty | Inject it into the service identity's environment and restart |
| Missing/invalid TLS files | Wrong mount, path, ownership, or file mode | Fix the secret mount and private-key permissions |
| Handoff digest mismatch | Policy changed, wrong file, or transfer corruption | Reject; reacquire the package from the signing/approval workflow |
| USL check fails or equals limit | Criticality margin absent | Reject; never round an equality into a pass |
| Doctor drift/sync parse failure | Candidate binary or contract mismatch | Stop promotion and capture stdout/stderr |
| Shutdown hangs | In-flight lifecycle or platform signal issue | Use one `Ctrl+C`, wait 8 seconds, then terminate and investigate before retrying |

## Rollback and decommission checklist

- [ ] Stop new CI and remote-workspace traffic at the load balancer/service mesh.
- [ ] Cancel or drain queued RPC work; preserve completed audit receipts.
- [ ] Send one stop signal and confirm the process exits within 8 seconds.
- [ ] Confirm the listener no longer accepts connections.
- [ ] Revoke the active bearer token at the secret source and rotate on rollback.
- [ ] Remove short-lived TLS material from the workspace and secret mount.
- [ ] Delete `.env`, `work/`, `.nospace/`, and `.tokn/` runtime state when policy
      permits; do not erase required incident or audit evidence.
- [ ] Restore the previously approved TOKN artifact and repeat `doctor drift`,
      `doctor sync`, the 4-case refusal matrix, and service readiness.
- [ ] Re-run the verifier; require `ALL CHECKS PASSED`.
- [ ] Record rollback/decommission completion, operator, time, binary build, and
      affected domain without recording token material.
