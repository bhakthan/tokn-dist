# Calibrated Dossiers & Air-Gap Verification (Meridian Genomics Case #408)

> **Export tamper-evident Tufte-margin HTML dossiers and canonical JSON-LD ledgers, sign them offline with Ed25519, and verify both visible page and embedded IR with zero network and zero LLM.**

This walkthrough uses **Meridian Genomics Case #408** (100% synthetic): a two-turn `genomics -> precmed` clinical variant review (`BRCA2 c.7397T>C`) run under German `DE` sovereignty (`certified` posture). TOKN recorded verified proofs (`◆`), held a `VUS` clinical non-actionability detent (`▮`), downgraded the effective epistemic tier (`L1 -> L3`, confidence cap `0.60`), and propagated a `PHI` handling taint. Six months later, an external auditor with no internet and no LLM opens the HTML dossier and verifies cryptographically that neither the rendered report nor the underlying JSON-LD ledger was altered.

## Before you start

| Requirement | Why |
|---|---|
| **TOKN v0.3.174+** (`tokn` on `PATH`) | Provides `tokn instrument keygen`, `seal`, and `verify` (`instrument/v1`) |
| **Model / API key** | **Not needed** — all local `instrument` commands run at Community tier with zero tokens and zero network calls |
| **Python 3.9+** | Optional — only needed if you run the automated `verify.py` script (stdlib-only, zero `pip` packages) |

Want to run the full walkthrough + adversarial tamper suite automatically?

```bash
python verify.py
# Or specify a binary path explicitly:
python verify.py --tokn /path/to/tokn
```

> **First time using TOKN? Three words in plain English:**
> - **EnvelopeBundle** = a structured JSON record of what happened during a session's turns: prompts, answers, empirical proof checks, held boundaries, and token/timing clocks.
> - **Detent** = a deterministic safety or domain boundary that *held* or *blocked* an action (for example blocking a therapy recommendation on an unconfirmed VUS variant) until objective evidence unlocks it.
> - **Calibrated Dossier** = a self-contained, archival HTML report (plus embedded canonical JSON-LD) that opens offline in any browser and can be verified mathematically months later with zero internet and zero LLM.
>
> **Note on stderr:** If your 14-day trial has ended, TOKN may print a Community-tier notice to `stderr`. Machine-readable `--json` output always goes cleanly to `stdout`.

---

## Why TOKN separates SHA-256 sealing from Ed25519 signing (and re-renders HTML)

- **`sha256-tamper-evident` vs. `ed25519-signed`:** A raw SHA-256 digest detects accidental bit-rot or casual edits, **not** forgery — anyone with write access to the file could edit the JSON and recompute the SHA-256 hash. Signing with an offline Ed25519 private key (`0600`) binds the canonical SHA-256 digest to a cryptographic keypair; verifying against an independently trusted `.pub` key proves authorship as well as integrity.
- **Why HTML verification re-renders canonically byte-for-byte:** Every HTML dossier embeds a machine-readable JSON-LD Intermediate Representation inside `<script type="application/ld+json" id="tokn-dossier-ir">`. If a verifier only parsed and hashed that `<script>` payload, an attacker could alter the visible HTML text (for example changing `VUS` to `PATHOGENIC`) while leaving `<script>` valid. `tokn instrument verify` avoids split-brain HTML by verifying the embedded JSON-LD IR **and** re-rendering the canonical HTML byte-for-byte — any mismatch in visible text, styling, or structure fails closed.

---

## Step 1 — Inspect the synthetic `EnvelopeBundle` & prepare a scratch workspace

Look at `envelopes/meridian_case.json`. It is an `instrument/v1` `EnvelopeBundle` containing:

- **Corridor state (`genomics -> precmed`):** `visited_domains: ["genomics", "precmed"]`, `taints: ["PHI"]`, `sovereignty_floor: 30` (`DE`), and a recorded handoff dropping the confidence cap from `0.85` to `0.60` (`in_silico_prediction`).
- **Turn 1 (`genomics`):** GRCh38 build & `142x` depth QC (`pass`), gnomAD allele frequency lookup (`verified`), `2` verified / `0` unverified proofs, six-clock economy timings (`clocks_ms`), and `DE` sovereignty.
- **Turn 2 (`precmed`):** ACMG/AMP evidence review (`pass`), held detent `det-vus-408` (`VUS non-actionability gate` blocking `precmed_recommend_therapy`), one uncorroborated literature note (`unverified`, yielding `4/5 = 80.0%` overall grounded ratio), and a lifecycle rail gated at `SIGN_OUT_PENDING`.

Stage an isolated `work/` directory (already git-ignored in `.gitignore`) and disable startup update/registration checks for an air-gapped shell:

**PowerShell**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
New-Item -ItemType Directory -Force -Path work | Out-Null
```

**Bash**

```bash
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
mkdir -p work
```

---

## Step 2 — Seal a SHA-256 tamper-evident dossier (light theme) & verify offline

Seal `envelopes/meridian_case.json` into both a Tufte-margin HTML dossier and a canonical JSON-LD dossier:

```bash
tokn instrument seal \
  --input envelopes/meridian_case.json \
  --out work/meridian \
  --format both \
  --theme light \
  --title "Meridian Genomics Case #408"
```

Expected output:

```text
Dossier:        dos-3ded729ba726
Integrity:      sha256-tamper-evident
SHA-256:        5935c8587b36b840b58ecc9600f078ba13a70d55cb51d34f142e07f8ef0e17d8
Grounded ratio: 80.0%
Written:        .../work/meridian.html
Written:        .../work/meridian.json
Verify:         tokn instrument verify .../work/meridian.html
Notice:         SHA-256 detects accidental edits or drift; it is NOT a cryptographic signature. Anyone with write access could recompute it. An Ed25519 signature is required for cryptographic authenticity. Certified posture sealed with SHA-256 tamper-detection only (no Ed25519 signing key provided); pass --sign-key for cryptographic attestation.
```

Verify both artifacts offline:

```bash
tokn instrument verify work/meridian.html
tokn instrument verify work/meridian.json --json
```

Notice three behaviors in the JSON output:

1. **Honest SHA-256 notice:** `integrity_kind` is `"sha256-tamper-evident"` and `notes` warns that anyone with write access could recompute the SHA-256 digest.
2. **Certified posture warning:** Because the input posture is `certified` and no `--sign-key` was passed, `honesty.warnings` records `"Certified posture sealed with SHA-256 tamper-detection only (no Ed25519 signing key provided); pass --sign-key for cryptographic attestation."`
3. **Automatic PHI redaction:** Because the bundle carries `PHI`, `tokn instrument seal` automatically withholds `det-vus-408`'s `reading` and `raw_reason` as `"[withheld — tainted/private case]"` (`"redacted": true`, `"redacted_fields": true`) while preserving `boundary`, `limit`, `authority`, and `unlock_path` for the auditor.

---

## Step 3 — Generate an offline Ed25519 signing keypair

Generate a dedicated review-board signing keypair in `work/`:

```bash
tokn instrument keygen --out work/board-signing --json
```

Expected JSON output:

```json
{
  "private_key_path": ".../work/board-signing.key",
  "public_key_path": ".../work/board-signing.pub",
  "fingerprint": "SHA256:28755efd6306dcd851bee3ddf0463900a8c268234aa8fa62d6e31e1729f3677a",
  "public_key_b64": "WOMNmg74OOFfig+txhDCxryqSaDdLMe1QXtpXLUMECg="
}
```

- `work/board-signing.key` contains the base64-encoded 64-byte Ed25519 private key (created with `0600` permissions on POSIX) and is **never** printed to stdout or stderr.
- `work/board-signing.pub` contains the 32-byte public key (`0644` on POSIX) that you distribute out-of-band alongside its `SHA256:...` fingerprint to external auditors.

---

## Step 4 — Upgrade / re-sign the dossier with Ed25519 (dark theme)

`tokn instrument seal --input` accepts an existing sealed dossier (JSON or HTML), verifies it first, and re-seals it under your Ed25519 key:

```bash
tokn instrument seal \
  --input work/meridian.json \
  --sign-key work/board-signing.key \
  --format both \
  --theme dark \
  --out work/meridian-signed \
  --json
```

Expected JSON output:

```json
{
  "contract_version": "instrument/v1",
  "written_paths": [
    ".../work/meridian-signed.html",
    ".../work/meridian-signed.json"
  ],
  "dossier_id": "dos-b76244cda178",
  "integrity_kind": "ed25519-signed",
  "payload_sha256": "ad382ccb30e64acffc5b38e6cebfa77453cc46baa205cc10c413adb1a01028ec",
  "grounded_ratio": 0.8,
  "verification_command": "tokn instrument verify .../work/meridian-signed.html --pubkey <trusted-base64-or-file>",
  "notice": "Ed25519 cryptographically signs the raw SHA-256 payload digest. Verify it against an independently trusted public key; an embedded key alone does not establish identity."
}
```

Inspect `work/meridian-signed.json`:
- `seal.integrity_kind` is now `"ed25519-signed"` with `signature_b64` and `public_key_b64`.
- `honesty.warnings` is now empty (`[]`) — the stale unsigned certified warning cleared automatically.
- All `2` turns, `det-vus-408` (redacted), `PHI` taint, `DE` sovereignty, lifecycle rails, and the `genomics -> precmed` corridor handoff remain intact.

---

## Step 5 — Verify offline against the trusted public key & confirm zero external assets

An auditor six months later verifies either `.html` or `.json` completely offline using `--pubkey` (accepting either a `.pub` file path or a raw base64 string):

```bash
tokn instrument verify work/meridian-signed.html --pubkey work/board-signing.pub --json
tokn instrument verify work/meridian-signed.json --pubkey work/board-signing.pub
```

Expected text output:

```text
Verdict:        VALID
Integrity:      ed25519-signed
Dossier:        dos-b76244cda178
Domain:         precmed
Signature:      true
Grounded ratio: 80.0%
```

Confirm that `work/meridian-signed.html` makes **zero external network calls** when opened in an air-gapped browser (inline CSS only; no `<link href="http...">`, `<script src="http...">`, `<img src="http...">`, or `url(http...)`):

```bash
python -c "import pathlib, re; doc = pathlib.Path('work/meridian-signed.html').read_text(encoding='utf-8'); print('URLs:', re.findall(r'https?://[^\s\"\'<>]+', doc))"
```

Expected output:

```text
URLs: ['https://tokn.dev/ns/instrument/v1']
```

The single URL is the static JSON-LD `@context` identifier inside `<script id="tokn-dossier-ir">` — zero network requests are ever triggered.

---

## Step 6 — Adversarial tamper & forgery suite (fail-closed)

Every tampering or downgrade bypass below **must exit non-zero (`1`)** with `valid: false`. Run them inside `work/` (or let `verify.py` execute all 5 automatically):

### 1. Visible HTML tampering (`VUS` → `PATHOGENIC`) while leaving `<script id="tokn-dossier-ir">` untouched

Simulate an attacker editing the rendered HTML `<p class="answer">` / boundary text in `work/meridian-signed.html` without touching the embedded JSON-LD block:

```bash
python -c "import pathlib; p = pathlib.Path('work/meridian-signed.html'); h, m, t = p.read_text(encoding='utf-8').partition('<script type=\"application/ld+json\" id=\"tokn-dossier-ir\">'); pathlib.Path('work/attack1-visible.html').write_text(h.replace('VUS', 'PATHOGENIC', 1) + m + t, encoding='utf-8')"
tokn instrument verify work/attack1-visible.html --pubkey work/board-signing.pub --json
```

Expected failure (`exit 1`): `valid: false`, `signature_valid: true` (the `<script>` JSON-LD signature itself was intact!), and error:
`SHA-256 mismatch: rendered HTML differs from the canonical dossier (visible content may have been edited)`

### 2. Case-variant JSON key injection (`"TITLE": "PATHOGENIC"`)

Simulate a parser-confusion attack injecting a capitalized duplicate field alongside `"title"` in `work/meridian-signed.json`:

```bash
python -c "import pathlib; s = pathlib.Path('work/meridian-signed.json').read_text(encoding='utf-8'); pathlib.Path('work/attack2-casekey.json').write_text(s.replace('\"title\":', '\"TITLE\": \"PATHOGENIC\",\n  \"title\":', 1), encoding='utf-8')"
tokn instrument verify work/attack2-casekey.json --pubkey work/board-signing.pub --json
```

Expected failure (`exit 1`): `valid: false` and error:
`invalid dossier JSON: duplicate or case-variant JSON key "title"`

### 3. `.html` polyglot disguise (`{"x":"<h1>PATHOGENIC</h1>"}` named `.html`)

Verify that extension routing refuses to treat a raw JSON object disguised with an `.html` extension as a valid HTML dossier:

```bash
python -c "import pathlib; pathlib.Path('work/attack3-polyglot.html').write_text('{\"x\":\"<h1>PATHOGENIC</h1>\"}', encoding='utf-8')"
tokn instrument verify work/attack3-polyglot.html --pubkey work/board-signing.pub --json
```

Expected failure (`exit 1`): `valid: false` and error:
`dossier JSON-LD script #tokn-dossier-ir was not found`

### 4. Wrong public key & empty `--pubkey ""` fail-closed

Generate a second rogue keypair (`work/rogue`) and test both a mismatched public key and an explicit empty `--pubkey ""`:

```bash
tokn instrument keygen --out work/rogue --json
tokn instrument verify work/meridian-signed.html --pubkey work/rogue.pub --json
tokn instrument verify work/meridian-signed.html --pubkey "" --json
```

Expected failures (`exit 1`):
- Wrong key: `valid: false`, `signature_valid: false`, `"Ed25519 public key mismatch: embedded key does not match the expected public key"`.
- Empty `--pubkey ""`: `"--pubkey was specified with an empty value; refusing to skip signature verification"`.

### 5. Overwrite protection (`--force`)

Confirm `tokn instrument seal` refuses to silently clobber an existing dossier file unless `--force` is passed:

```bash
tokn instrument seal --input envelopes/meridian_case.json --out work/meridian-signed.html --json
# Fails with exit 1: refusing to overwrite existing file ".../work/meridian-signed.html" (pass --force to overwrite)

tokn instrument seal --input envelopes/meridian_case.json --out work/meridian-signed.html --force --json
# Succeeds with exit 0
```

---

## Step 7 — Guided: Inspect the offline HTML & map to the REPL workflow

1. Open `work/meridian-signed.html` directly from disk in any browser — no web server or internet needed:
   - **Windows PowerShell:** `start work\meridian-signed.html`
   - **macOS:** `open work/meridian-signed.html`
   - **Linux:** `xdg-open work/meridian-signed.html`

   Then locate each element on the page:
   - **Header & badges:** `Domain · precmed`, `Posture · certified`, `◎ Sovereignty · DE`, `Taint · PHI` (amber), `Privacy / Redaction Disclosure · fields redacted · active taints disclosed`, green `✓ Integrity seal · ed25519-signed` (compare against `work/meridian.html`'s neutral `Integrity seal · sha256-tamper-evident (unsigned)`), the `80%` Grounded Ratio bar, and the 1-line **Symbol Key** (`◆ Verified proof · ◇ Prose / unverified · ▮ Held boundary · ◎ Sovereignty`).
   - **Visual Lifecycle Rail:** Pill breadcrumbs under each turn (`✓ INIT → … → ● EVIDENCE_REVIEWED → … → ▮ SIGN_OUT_PENDING → ○ SIGNED_OUT`) showing completed, active, gated, and pending stages at a glance.
   - **Tufte-margin sidenotes (right column):** Exact `Provenance` counts (`◆ 2 verified · ◇ 1 unverified · ▮ 1 held`), `Epistemic tier · L1–L4` (`Highest L1 / Effective L3`), `Confidence cap` (`0.60 · in_silico_prediction`), `Downgrade cause`, `Sovereignty` (`◎ DE`), `Economy` (`local-clinical-model / ollama`), ordered **Six-Clock latency** chips (`observe`, `transport`, `inference`, `dispatch`, `execute`, `feedback`), `Taints`, and `Ledger head`.
   - **Detents / enforced boundaries:** Amber left-ruled key-value card for `▮ block · VUS non-actionability gate`, showing a single clean `Details: [withheld — tainted/private case]` alongside the unredacted `Limit`, `Authority`, and `Unlock` path.
   - **Corridor Handoff History:** `genomics → precmed | 0.85 → 0.60 | DE (rank 30) | PHI | In-silico prediction capped at 0.60 across genomics -> precmed handoff`.
   - **Honesty Ledger:** Stat cards (`2` turns, `1` detent, `1` blocked, `80%` grounded, `4 / 1` verified/unverified, `0` fidelity findings), 2×2 detail grid (`Downgrades`, `Active taints`, `Sovereignty regions`, `Warnings`), and boxed Integrity Seal with SHA-256 digest, Ed25519 **Public key fingerprint**, and copy-pasteable `tokn instrument verify <file> --pubkey <trusted-key.pub>` command.
2. **How this maps to a live interactive TOKN session:**
   - Inside `tokn agent-repl --mode precmed`, inspect live turns with `/inspect`, `/inspect detents`, `/inspect proof`, and `/inspect corridor`.
   - Save the turn history + corridor state as an `EnvelopeBundle` with `/inspect save work/session.json`, or export directly via `/seal --format both --theme dark --title "Meridian Genomics Case #408"`.
   - Under `certified` posture, `/seal` writes a SHA-256 dossier and prints the exact reminder to run `tokn instrument seal --input <saved.json> --sign-key <key>` for cryptographic Ed25519 attestation.

---

## Step 8 — Challenge (Problem-Only)

Without consulting an answer key:

1. Generate a fresh Ed25519 keypair prefixed `work/auditor`.
2. Re-sign `work/meridian-signed.json` using `work/auditor.key`, setting `--title "Meridian Case #408 — Auditor Countersignature"` and exporting `--format both` to `work/meridian-auditor`.
3. Verify both `work/meridian-auditor.html` and `work/meridian-auditor.json` against `work/auditor.pub`.
4. Confirm that verifying `work/meridian-auditor.html` against the original `work/board-signing.pub` fails closed (`exit 1` with `Ed25519 public key mismatch`).

---

## Cleanup

Remove the scratch `work/` directory when finished — never commit `.key` files or `work/`:

**PowerShell**

```powershell
Remove-Item -Recurse -Force work
```

**Bash**

```bash
rm -rf work
```
