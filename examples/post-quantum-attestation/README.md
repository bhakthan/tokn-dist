# Post-Quantum Attestation & Trust Roots (NIST FIPS 204 ML-DSA & Hybrid Ed25519+ML-DSA)

> "Sign human-in-the-loop domain attestations, organization packs, factory approvals, and federation verdicts with zero-dependency post-quantum cryptography — 100% offline, with unconditional downgrade rejection."

Starting in v0.3.145, TOKN's signature layer uses **NIST FIPS 204 ML-DSA** (`mldsa65`, `mldsa87`) and **Hybrid Ed25519+ML-DSA** (`hybrid-ed25519-mldsa65`, `hybrid-ed25519-mldsa87`) built directly on Go 1.27 standard-library cryptography — with zero external dependencies, strict RFC 4648 canonical base64, and full offline / air-gap execution.

## Before you start

| Requirement | Why |
|---|---|
| TOKN v0.3.145+ (`tokn` on `PATH`) | Ships FIPS 204 ML-DSA and hybrid signing across `attest`, `org`, `factory`, `council`, and `serve` |
| Model / API key | **Not needed** — every signing, hashing, verification, and downgrade check in this walkthrough runs 100% offline |
| Trial / licence | **Not needed** for `tokn attest`, `tokn org`, `tokn factory keys`, and `tokn council`; required only when running gated domain agent sessions (`healthrcm`, `tradecomp`, `pharmacovig`) |

Never commit `.key` private keys, `.nospace/`, or `.env` files. Run all commands in a temporary scratch workspace using the synthetic non-PHI fixture `sample-claim.json`.

---

## Supported algorithms

| Algorithm | Role in TOKN | Notes |
|---|---|---|
| `hybrid-ed25519-mldsa65` | **Default** for `tokn attest keygen`, `tokn org keygen`, `tokn factory keys gen`, agent identities | Combines classical Ed25519 + NIST FIPS 204 ML-DSA-65; **both** halves must verify |
| `hybrid-ed25519-mldsa87` | **Default** for release & license trust roots | Combines Ed25519 + ML-DSA-87 (Category 5); **both** halves must verify |
| `mldsa65` | Pure post-quantum Category 3 | No classical component |
| `mldsa87` | Pure post-quantum Category 5 | No classical component |
| `ed25519` | Legacy transition verification only | Never accepted when verifying against a PQC or hybrid public key |

---

## 1. Stage the synthetic fixture in a scratch directory

**PowerShell**

```powershell
$EX = (Get-Location).Path
$WORK = Join-Path $env:TEMP ("tokn-pqc-demo-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $WORK | Out-Null
Copy-Item "$EX\sample-claim.json" $WORK
Set-Location $WORK
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
```

**Bash**

```bash
EX="$PWD"
WORK="${TMPDIR:-/tmp}/tokn-pqc-demo-$$"
mkdir -p "$WORK"
cp "$EX/sample-claim.json" "$WORK/"
cd "$WORK"
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
```

`sample-claim.json` contains synthetic non-PHI billing fixture data:

```json
{"claim_id":"CLM-2026-001","lines":[{"cpt":"99213"}]}
```

---

## 2. Generate a Hybrid PQC operator key (`tokn attest keygen`)

```bash
tokn attest keygen --out op.key
```

Expected output:

```text
algorithm:   hybrid-ed25519-mldsa65
private key: .../op.key (keep secret)
public key:  .../op.key.pub

hybrid-ed25519-mldsa65:<ed25519-base64>.<mldsa65-base64>

Set the public key on the machine running TOKN, for example:
  TOKN_HEALTHRCM_ATTESTATION_PUBKEY=hybrid-ed25519-mldsa65:...
  TOKN_PHARMACOVIG_ATTESTATION_PUBKEY=hybrid-ed25519-mldsa65:...
  TOKN_TRADECOMP_ATTESTATION_PUBKEY=hybrid-ed25519-mldsa65:...
```

- `op.key` is created with `0600` permissions; running `tokn attest keygen --out op.key` a second time refuses to overwrite an existing key.
- Select another scheme explicitly with `--alg mldsa65`, `--alg mldsa87`, `--alg hybrid-ed25519-mldsa87`, or `--alg ed25519`.
- Keep private keys off agent execution hosts where possible; provision only `op.key.pub` in `TOKN_HEALTHRCM_ATTESTATION_PUBKEY` (see `.env.example`).

---

## 3. Compute the canonical body hash & sign an attestation

First compute the canonical SHA-256 record hash that the `healthrcm` submission gate binds evidence to:

```bash
tokn attest hash --domain healthrcm --body sample-claim.json
```

Expected output (observed):

```text
f311e5d825fe943c0f1d9fdc78872cafa94df778549763e5b0ea67d1ad276c66
```

Now sign the human-in-the-loop attestation as certified coder `coder-17` (`CPC`):

```bash
tokn attest sign --domain healthrcm --key op.key --body sample-claim.json --id CLM-2026-001 --signer coder-17 --role CPC
```

Expected JSON output:

```json
{
  "body_hash": "f311e5d825fe943c0f1d9fdc78872cafa94df778549763e5b0ea67d1ad276c66",
  "signature": "hybrid-ed25519-mldsa65:<ed25519-sig>.<mldsa65-sig>"
}
```

The same operator workflow supports `tradecomp` (`--kind attestation` or `--kind resolution --subject ... --disposition ...`) and `pharmacovig` (`--kind attestation` or `--kind duplicate --subject ...`).

On the host running TOKN agents, export the public key so the domain gate trusts signatures from `op.key` without trusting the agent's own arguments:

**PowerShell**

```powershell
$env:TOKN_HEALTHRCM_ATTESTATION_PUBKEY = (Get-Content -Raw op.key.pub).Trim()
```

**Bash**

```bash
export TOKN_HEALTHRCM_ATTESTATION_PUBKEY="$(cat op.key.pub)"
```

---

## 4. Verify downgrade protection (fail-closed hybrid verification)

Hybrid keys enforce **strict fail-closed verification**: **both** the Ed25519 half and the ML-DSA half must verify under strict RFC 4648 canonical base64. A classical-only Ed25519 signature (or a tampered/stripped ML-DSA half) is **unconditionally rejected** against a PQC or hybrid public key.

Reproduce this offline using an ephemeral organization pack in your scratch folder:

**PowerShell**

```powershell
tokn org scaffold ./demo-pack
$hybridLines = tokn org keygen
$hybridPub   = ($hybridLines | Where-Object { $_ -match '^public:\s+' })  -replace '^public:\s+',''
$hybridPriv  = ($hybridLines | Where-Object { $_ -match '^private:\s+' }) -replace '^private:\s+',''

$legacyLines = tokn org keygen --alg ed25519
$legacyPriv  = ($legacyLines | Where-Object { $_ -match '^private:\s+' }) -replace '^private:\s+',''

# 1. Sign and verify with the hybrid key -> succeeds
tokn org sign ./demo-pack --key $hybridPriv
tokn org sign ./demo-pack --verify $hybridPub

# 2. Attempt a classical Ed25519 downgrade against the hybrid public key -> MUST FAIL
tokn org sign ./demo-pack --key $legacyPriv
tokn org sign ./demo-pack --verify $hybridPub
```

**Bash**

```bash
tokn org scaffold ./demo-pack
HYBRID_OUT="$(tokn org keygen)"
HYBRID_PUB="$(printf '%s\n' "$HYBRID_OUT" | sed -n 's/^public:[[:space:]]*//p')"
HYBRID_PRIV="$(printf '%s\n' "$HYBRID_OUT" | sed -n 's/^private:[[:space:]]*//p')"

LEGACY_OUT="$(tokn org keygen --alg ed25519)"
LEGACY_PRIV="$(printf '%s\n' "$LEGACY_OUT" | sed -n 's/^private:[[:space:]]*//p')"

# 1. Sign and verify with the hybrid key -> succeeds
tokn org sign ./demo-pack --key "$HYBRID_PRIV"
tokn org sign ./demo-pack --verify "$HYBRID_PUB"

# 2. Attempt a classical Ed25519 downgrade against the hybrid public key -> MUST FAIL
tokn org sign ./demo-pack --key "$LEGACY_PRIV"
tokn org sign ./demo-pack --verify "$HYBRID_PUB"
```

Expected result on step 1: `Signature OK.`
Expected result on step 2 (non-zero exit code):

```text
Error: orgpack: signature does not verify against the provided public key: pqc: signature algorithm does not match public key: expected hybrid-ed25519-mldsa65 signature
```

---

## 5. Organization packs, Factory keys, Council trust roots & A2A PQC JWTs

TOKN applies the same FIPS 204 / hybrid signature guarantees across every cryptographic boundary:

### Organization packs (`tokn org`)

```bash
tokn org keygen                                      # defaults to hybrid-ed25519-mldsa65
tokn org sign ./my-pack --key-file org.key           # sign pack digest
tokn org enroll ./my-pack --key "<public-key>"       # pin publisher key on consumer machines
tokn org sync --require-signature                    # fail closed on unsigned or tampered packs
```

### Software Factory principal inbox keys (`tokn factory keys`)

```bash
tokn factory keys gen --actor alice --out-dir ./factory-keys
```

Writes `alice.key` (`0600`) and `alice.pub` (`0644`) using `hybrid-ed25519-mldsa65` by default and prints the `policies.inbox_auth.approver_keys` YAML block for `factory.yaml`.

### Federation Council trust-root pinning (`tokn council chair`)

```bash
tokn council chair verdict-1.json verdict-2.json \
  --keyring federation-keyring.json \
  --trust-root-key trust-root.pub
```

Pinning `--trust-root-key` requires a real PQC/hybrid (or configured) cryptographic signature chain on signed federation passport manifests before accepting peer verdicts as audit-grade consensus.

### A2A bearer JWT enforcement (`tokn serve --mode=tokn-a2a`)

Require FIPS 204 ML-DSA-65 / ML-DSA-87 bearer JWTs and reject classical RS256 tokens:

```bash
tokn serve --mode=tokn-a2a --workiq-require-pqc \
  --workiq-tenant <tenant-id> --workiq-audience <audience>
```

Or enable via environment variable:

```bash
export WORKIQ_REQUIRE_PQC=1
```

Inside the interactive REPL, run `/learn pqc` anytime for a concise quick reference.

---

## Cleanup

Remove the temporary scratch directory (and any generated private keys inside it) when finished:

**PowerShell**

```powershell
Set-Location $HOME
Remove-Item -Recurse -Force $WORK
```

**Bash**

```bash
cd "$HOME"
rm -rf -- "$WORK"
```
