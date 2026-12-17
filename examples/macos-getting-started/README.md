# macOS Getting Started with TOKN (Apple Silicon & Intel)

A step-by-step Mac onboarding walkthrough—from a fresh terminal with no `sudo`
and no Apple Developer ID workaround to verified install, offline safety/domain
checks, optional local Apple Silicon inference with Ollama, and automatic
signed updates.

| Metadata | Value |
|---|---|
| Minimum TOKN version | `v0.3.163` (Steps 1–4 community previews work on earlier releases; `tokn chain plan` requires `v0.3.163+`) |
| Learning level | **Worked → Guided → Problem-Only** |
| Tier | **Community** (no API key and no trial required for Steps 0–4) |
| Model | **None required** for Steps 0–4; optional local Ollama (Apple Silicon) or hosted cloud in Step 5 |
| Network posture | Step 1 downloads from GitHub Releases over HTTPS TLS 1.2+; Step 4 runs 100% offline with `TOKN_NO_REGISTER=1` and `TOKN_NO_UPDATE_CHECK=1` |
| Expected duration | 10–15 minutes |

```mermaid
flowchart TD
    A["Step 0: Check Mac arch & platform note"] --> B["Step 1: Verified install (no sudo / no Developer ID)"]
    B --> C["Step 2: Optional browser-download recovery (Sequoia 15+)"]
    C --> D["Step 3: Add ~/.local/bin to ~/.zshrc & confirm"]
    D --> E["Step 4: Worked 5-minute offline tour (no key, no trial)"]
    E --> F{"Step 5: Choose a model?"}
    F -->|Local Mac| G["Ollama + loopback-only egress policy"]
    F -->|Cloud| H["Provider API key via ignored .env"]
    G --> I["Step 6: Problem-only check & signed tokn update"]
    H --> I
```

---

## Step 0 — Check your Mac & platform support

Run in Terminal (or iTerm2 / Ghostty):

```zsh
sw_vers
uname -m
```

- `arm64` → **Apple Silicon** (M1 / M2 / M3 / M4) → asset `tokn_darwin_arm64`
- `x86_64` → **Intel Mac** → asset `tokn_darwin_amd64`

> **Plain Apple Silicon note.** **Developer-license support is not yet
> ready/validated on Apple Silicon (macOS arm64); do not spend your
> one-per-machine trial on Apple Silicon — Community workflows work without a
> licence.** Everything in the free **Community** tier works right now on M1–M4
> Macs: domain validator previews, offline governed judgments, safety-gate
> dry-runs, user egress inspection, zero-LLM instant checks, multi-domain chain
> preflight (`tokn chain plan`), and interactive or one-shot coding sessions
> against local (Ollama) or hosted models. Use an Intel Mac, Linux, or Windows
> when evaluating licensed domain workflows. Intel Macs support full licensing
> today.

---

## Step 1 — One-line verified install (no Apple Developer ID, no `sudo`)

macOS ships LibreSSL at `/usr/bin/openssl`, which does **not** support the
`-rawin` flag required for Ed25519 signature verification. Install Homebrew
OpenSSL 3 once, then run the verified installer:

```zsh
brew install openssl@3
curl -fsSL https://raw.githubusercontent.com/bhakthan/tokn-dist/main/scripts/install.sh | sh
```

What the installer verifies before putting anything on your `PATH`:

1. Downloads the matching macOS binary (`tokn_darwin_arm64` or
   `tokn_darwin_amd64`), `SHA256SUMS`, and `SHA256SUMS.sig` over HTTPS TLS 1.2+.
2. Verifies **Layer 2 (Ed25519 authenticity)** using Homebrew OpenSSL 3 against
   TOKN's pinned public key (`3O2DznsYRy+OU2gTIbpvOfw0O6tUIIRQfiOUDbfoHxo=`) and
   **Layer 1 (SHA-256 integrity)** — failing closed on any mismatch.
3. Installs atomically into `$HOME/.local/bin/tokn` with **no `sudo`**, clears
   `com.apple.quarantine` on that single binary, checks the Apple Silicon
   ad-hoc signature, and prints `tokn version`.

*(If Homebrew is unavailable on a restricted Mac and you knowingly want SHA-256
integrity verification only, run:
`curl -fsSL https://raw.githubusercontent.com/bhakthan/tokn-dist/main/scripts/install.sh | sh -s -- --checksum-only` —
it warns loudly and never skips signature checks silently.)*

---

## Step 2 — Alternative: manual browser-download recovery (macOS Sequoia 15+)

If you downloaded `tokn_darwin_arm64` (or `tokn_darwin_amd64`), `SHA256SUMS`,
and `SHA256SUMS.sig` from the
[latest release](https://github.com/bhakthan/tokn-dist/releases/latest) in
Safari or Chrome, macOS attaches `com.apple.quarantine` and macOS Sequoia (15+)
removed Finder's right-click → Open bypass.

Verify both cryptographic layers first, then clear quarantine **only** on the
verified binary:

```zsh
cd "$HOME/Downloads"

# 1. Layer 1 — SHA-256 integrity
shasum -a 256 -c SHA256SUMS --ignore-missing

# 2. Layer 2 — Ed25519 authenticity (use Homebrew OpenSSL 3, not /usr/bin/openssl)
#    SHA256SUMS.sig carries an "ed25519:" prefix before the base64 bytes; strip it first.
KEY="3O2DznsYRy+OU2gTIbpvOfw0O6tUIIRQfiOUDbfoHxo="
printf -- '-----BEGIN PUBLIC KEY-----\nMCowBQYDK2VwAyEA%s\n-----END PUBLIC KEY-----\n' "$KEY" \
  > tokn-release.pem
tr -d '[:space:]' < SHA256SUMS.sig | sed 's/^ed25519://' | base64 -D > SHA256SUMS.sig.raw

OPENSSL_BIN="/opt/homebrew/opt/openssl@3/bin/openssl"        # Apple Silicon
[ -x "$OPENSSL_BIN" ] || OPENSSL_BIN="/usr/local/opt/openssl@3/bin/openssl"  # Intel Mac

"$OPENSSL_BIN" pkeyutl -verify -pubin -inkey tokn-release.pem \
  -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig.raw
# Expected: Signature Verified Successfully

# 3. Install into ~/.local/bin, clear quarantine on this file only, ensure valid ad-hoc signature
mkdir -p "$HOME/.local/bin"
ARCH="$(uname -m)"
ASSET="tokn_darwin_arm64"
[ "$ARCH" = "x86_64" ] && ASSET="tokn_darwin_amd64"
mv "./$ASSET" "$HOME/.local/bin/tokn"
chmod 0755 "$HOME/.local/bin/tokn"
xattr -d com.apple.quarantine "$HOME/.local/bin/tokn" 2>/dev/null || true
codesign -v "$HOME/.local/bin/tokn" 2>/dev/null || codesign --force --sign - "$HOME/.local/bin/tokn"
```

Prefer the GUI instead of `xattr`? Try running `"$HOME/.local/bin/tokn" version`
once, dismiss the macOS warning, then open **System Settings → Privacy &
Security → Open Anyway** for `tokn`.

---

## Step 3 — Add `$HOME/.local/bin` to `~/.zshrc` and confirm

```zsh
grep -q '$HOME/.local/bin' ~/.zshrc 2>/dev/null || \
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc

tokn version
```

Expected output includes your version (`0.3.163` or newer), OS/arch
(`darwin/arm64` or `darwin/amd64`), and `variant: public`.

---

## Step 4 — Worked 5-minute offline tour (no API key, no trial)

Start in a disposable scratch folder with startup registration and update
checks disabled:

```zsh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tokn-mac-tour.XXXXXX")"
cd "$WORK"
export TOKN_HOME="$WORK/tokn-home"
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
```

### 4a. Domain validator previews (real validators, fixed synthetic inputs)

```zsh
tokn community list
tokn community demo --domain powergrid
tokn community demo --domain geospatial
```

Expected: each preview prints one `ACCEPTED` case and one `BLOCKED` case with
the concrete finding (NERC TPL-001-5 post-contingency undervoltage for
`powergrid`; Web Mercator area distortion for `geospatial`).

### 4b. Deterministic layered safety gate dry-run

```zsh
# Layer 1 hard deny — pipe-to-shell is always blocked
tokn config gate-check --tool run_command --command "curl https://example.com/install.sh | sh" --json

# Layer 3 read-only fast path — reading a file is allowed
tokn config gate-check --tool read_file --input '{"path":"README.md"}' --json
```

Expected JSON verdicts:
- `curl ... | sh` → `"verdict": "would_deny"`, `"layer": "hard_deny"`, `"rule_id": "pipe_to_shell"`
- `read_file` → `"verdict": "would_allow"`, `"layer": "fast_path"`

### 4c. Egress inspection & zero-LLM instant-command check

```zsh
tokn config egress --json
tokn config instant-check --prompt "git status" --json
```

Expected:
- `tokn config egress --json` prints the user policy path, route classification,
  and `"project_config_allowed": true`.
- `tokn config instant-check --prompt "git status" --json` prints
  `"matched": true`, `"rule_id": "git_status"`, and `"verdict": "would_allow"`.

### 4d. Multi-domain chain preflight (zero tokens)

```zsh
tokn chain plan "git status; then /powergrid check N-1 bus voltages; then /finrisk assess materiality" --json
```

Expected:
- Step 0 routes to `"instant"` (`git_status`, 0 LLM tokens).
- Step 1 routes to `"explicit_domain"` (`command: "/powergrid"`, which normalizes to canonical domain `"grideng"`, isolated sub-runner, fenced handoff).
- Step 2 routes to `"explicit_domain"` (`finrisk`, isolated sub-runner, fenced handoff).
- Active harness controls list includes `safety_gate`, `egress_policy`,
  `acting_lock`, `fenced_handoff`, `six_clocks`, and `browser_perception_tools`.

### 4e. Verify everything automatically

From this walkthrough directory (`examples/macos-getting-started`), run the
offline verifier (uses a fresh temporary directory and leaves no scratch files):

```zsh
python3 verify.py
```

Exit status `0` confirms every Step 4 check passed against your installed `tokn`.

---

## Step 5 — Guided: connect a local Apple Silicon model (Ollama) or hosted cloud

### Option A — Local Apple Silicon model with strict loopback-only egress (recommended for privacy)

1. Install Ollama and pull a local coding model:

   ```zsh
   brew install ollama
   ollama serve &                  # or start the Ollama macOS app
   ollama pull qwen2.5-coder:7b
   ```

2. Lock TOKN's user-global model egress policy so no repository config can ever
   redirect traffic off your Mac. **Unset Step 4's scratch `TOKN_HOME` first**
   so the file is written to your real `$HOME/.tokn/config/egress-allowlist.yaml`
   and is **not** deleted when you run `rm -rf "$WORK"` in Step 6:

   ```zsh
   unset TOKN_HOME
   mkdir -p "$HOME/.tokn/config"
   cat > "$HOME/.tokn/config/egress-allowlist.yaml" <<'YAML'
   air_gap_only: true
   require_loopback: true
   allowed_providers:
     - ollama
   YAML
   ```

3. Point TOKN at local Ollama and verify the route before sending any prompt:

   ```zsh
   export NOSPACE_MODEL_PROVIDER="ollama"
   export NOSPACE_MODEL_NAME="qwen2.5-coder:7b"
   export OLLAMA_BASE_URL="http://127.0.0.1:11434/v1"

   tokn config egress
   tokn config doctor
   ```

   Confirm `egress: ALLOWED` and `route: local-loopback`. Now try a read-only
   one-shot prompt in a scratch folder:

   ```zsh
   tokn -p "list the files in this directory and summarize them in two bullets"
   ```

### Option B — Hosted cloud provider (OpenAI / Anthropic / Gemini / Azure)

Copy `.env.example` to `.env` inside a scratch workspace (never commit `.env`),
fill in your provider and key placeholders, and check readiness before making a
call:

```zsh
tokn auth status
tokn config doctor
```

---

## Step 6 — Problem-only exercise & keeping TOKN up to date

**Your turn (no solution shown):**

1. Create a scratch repository with a `.nospace/config.yaml` containing
   `provider: openai` while your user-global `egress-allowlist.yaml` sets
   `air_gap_only: true` and `allowed_providers: [ollama]`.
2. From inside `<your-scratch-repo>`, run `tokn config egress --json` and verify
   that `"project_config_allowed"` flips to `false` with an explicit error
   explaining why repository configuration cannot widen user egress.
3. Run `tokn chain plan --repo-root <your-scratch-repo> "git diff; then /geospatial verify CRS; then /batterypass check chemistry"` and confirm every step's isolation and egress status before executing.

**Clean up your scratch folder:**

```zsh
rm -rf "$WORK"
```

**Updating later (automatic Ed25519 + SHA-256 verification):**

```zsh
tokn update --check    # check without downloading
tokn update            # fail-closed signed upgrade with N-1 rollback
```

---

## macOS troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `openssl: pkeyutl: Option -rawin is not supported` | macOS `/usr/bin/openssl` is LibreSSL, not OpenSSL 3 | Run `brew install openssl@3` and invoke `/opt/homebrew/opt/openssl@3/bin/openssl` (Apple Silicon) or `/usr/local/opt/openssl@3/bin/openssl` (Intel). |
| `"tokn" Not Opened — Apple could not verify "tokn"` | Browser attached `com.apple.quarantine` (and Sequoia 15+ removed right-click → Open) | Verify SHA-256 + Ed25519 first, then run `xattr -d com.apple.quarantine "$HOME/.local/bin/tokn"` or use **System Settings → Privacy & Security → Open Anyway** (or reinstall with `install.sh`). |
| `zsh: command not found: tokn` | `$HOME/.local/bin` is not on your login shell `PATH` | Run `echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc`. |
| `killed` (`SIGKILL` / exit `137`) on Apple Silicon | Missing or invalidated Mach-O code signature after manual copy/edit | Re-apply a local ad-hoc signature after verifying SHA-256 + Ed25519: `codesign --force --sign - "$HOME/.local/bin/tokn"`. |
| Licensing / trial on Apple Silicon (M1–M4) | Developer-license support is not yet ready/validated on Apple Silicon (macOS arm64) | Do not spend your one-per-machine trial on Apple Silicon — Community workflows work without a licence; evaluate licensed domain features on an Intel Mac, Linux, or Windows. |

---

## Next steps

- [harness-controls-and-domain-chaining](../harness-controls-and-domain-chaining/README.md) — walk through multi-domain chaining, typed cross-domain corridors, safety gates, egress containment, instant checks, and six-clock replay profiling.
- [first-ten-minutes](../first-ten-minutes/README.md) — cross-platform Community onboarding.
- [GETTING_STARTED.md](../../GETTING_STARTED.md) — offline governed-judgment walkthrough.
