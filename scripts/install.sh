#!/bin/sh
# =============================================================================
# TOKN Verified Installer (macOS & Linux)
# =============================================================================
# Downloads the latest TOKN binary for this OS/architecture, verifies BOTH
# SHA-256 integrity and Ed25519 release authenticity against TOKN's pinned
# release public key (fail-closed), installs to $HOME/.local/bin/tokn without
# root privileges, and clears macOS Gatekeeper quarantine on the installed
# binary only.
#
# Usage:
#   sh install.sh [--dir <path>] [--checksum-only] [--version-check] [--no-verify-run] [--help]
#
# Environment overrides:
#   TOKN_INSTALL_DIR       Target directory (default: $HOME/.local/bin)
#   TOKN_RELEASE_BASE_URL  Release download base URL (default: GitHub tokn-dist latest)
# =============================================================================
set -eu

# Pinned Ed25519 release public key (verbatim from bhakthan/tokn-dist).
# Hardcoded here — NEVER read from the environment — so a compromised env var
# cannot swap the trust anchor.
TOKN_RELEASE_PUBKEY="3O2DznsYRy+OU2gTIbpvOfw0O6tUIIRQfiOUDbfoHxo="
TOKN_RELEASE_SPKI="MCowBQYDK2VwAyEA${TOKN_RELEASE_PUBKEY}"

TOKN_RELEASE_BASE_URL="${TOKN_RELEASE_BASE_URL:-https://github.com/bhakthan/tokn-dist/releases/latest/download}"
INSTALL_DIR="${TOKN_INSTALL_DIR:-${HOME:+${HOME}/.local/bin}}"
CHECKSUM_ONLY=0
VERIFY_RUN=1
TMPDIR_STAGE=""
STAGE_IN_DIR=""

cleanup() {
  if [ -n "${TMPDIR_STAGE:-}" ]; then
    rm -rf -- "$TMPDIR_STAGE"
    TMPDIR_STAGE=""
  fi
  if [ -n "${STAGE_IN_DIR:-}" ]; then
    rm -rf -- "$STAGE_IN_DIR"
    STAGE_IN_DIR=""
  fi
}

trap 'cleanup' EXIT
trap 'cleanup; exit 129' HUP
trap 'cleanup; exit 130' INT
trap 'cleanup; exit 143' TERM

say() {
  printf 'install.sh: %s\n' "$*"
}

warn() {
  printf 'install.sh: WARNING: %s\n' "$*" >&2
}

die() {
  printf 'install.sh: ERROR: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
TOKN Verified Installer (macOS & Linux)

Usage:
  sh install.sh [options]

Options:
  --dir <path>      Install directory (default: $HOME/.local/bin)
  --checksum-only   Skip Ed25519 signature check if OpenSSL 3.x is unavailable
                    (loud warning; SHA-256 integrity is still enforced)
  --version-check   Run installed binary version check after install (default)
  --no-verify-run   Skip executing the installed binary after install
  -h, --help        Show this help message

Environment:
  TOKN_INSTALL_DIR       Override default install directory
  TOKN_RELEASE_BASE_URL  Override release download base URL (HTTPS required)
EOF
}

# ─── Parse arguments ──────────────────────────────────────────────────────────
while [ "$#" -gt 0 ]; do
  case "$1" in
    --dir)
      [ "$#" -ge 2 ] || die "--dir requires a directory path"
      INSTALL_DIR="$2"
      shift 2
      ;;
    --dir=*)
      INSTALL_DIR="${1#--dir=}"
      shift
      ;;
    --checksum-only)
      CHECKSUM_ONLY=1
      shift
      ;;
    --version-check)
      VERIFY_RUN=1
      shift
      ;;
    --no-verify-run)
      VERIFY_RUN=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'install.sh: ERROR: unknown option: %s\n\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

[ -n "$INSTALL_DIR" ] || die "install directory must not be empty (set HOME or pass --dir <path>)"

# ─── Validate download base URL before any network call ───────────────────────
BASE_URL="${TOKN_RELEASE_BASE_URL%/}"
validate_base_url() {
  url="$1"
  case "$url" in
    https://?*) ;;
    *)
      die "TOKN_RELEASE_BASE_URL must be an https:// URL (got: $url)"
      ;;
  esac
  rest="${url#https://}"
  case "$rest" in
    ""|/*)
      die "TOKN_RELEASE_BASE_URL must include a hostname"
      ;;
  esac
  nl_char="$(printf '\n_')"
  nl_char="${nl_char%_}"
  cr_char="$(printf '\r')"
  tab_char="$(printf '\t')"
  case "$url" in
    *' '*|*"$tab_char"*|*"$cr_char"*|*"$nl_char"*|*[[:space:]]*|*[[:cntrl:]]*|*'?'*|*'#'*|*'@'*|*'{'*|*'}'*|*'['*|*']'*)
      die "TOKN_RELEASE_BASE_URL contains forbidden characters (whitespace, control characters, credentials, query/fragment, or curl globbing metacharacters)"
      ;;
  esac
  if command -v awk >/dev/null 2>&1; then
    if ! printf '%s\n' "$url" | LC_ALL=C awk '
      NR > 1 { exit 1 }
      /[\001-\037\177]/ { exit 1 }
      END { if (NR != 1) exit 1 }
    '; then
      die "TOKN_RELEASE_BASE_URL contains forbidden control characters"
    fi
  fi
}
validate_base_url "$BASE_URL"

# ─── Detect OS and architecture ───────────────────────────────────────────────
RAW_OS="$(uname -s 2>/dev/null || echo unknown)"
case "$RAW_OS" in
  Darwin) OS="darwin" ;;
  Linux)  OS="linux" ;;
  MINGW*|MSYS*|CYGWIN*)
    die "detected Windows ($RAW_OS). Download tokn_windows_amd64.exe from https://github.com/bhakthan/tokn-dist/releases/latest instead."
    ;;
  *)
    die "unsupported operating system: $RAW_OS (supported: macOS/Darwin, Linux)"
    ;;
esac

RAW_ARCH="$(uname -m 2>/dev/null || echo unknown)"
case "$RAW_ARCH" in
  arm64|aarch64) ARCH="arm64" ;;
  x86_64|amd64)  ARCH="amd64" ;;
  *)
    die "unsupported CPU architecture: $RAW_ARCH (supported: arm64/aarch64, x86_64/amd64)"
    ;;
esac

ASSET="tokn_${OS}_${ARCH}"

# ─── Locate OpenSSL 3.x / 1.1.1+ (avoiding macOS LibreSSL which lacks -rawin) ─
find_openssl3() {
  for cand in \
    /opt/homebrew/opt/openssl@3/bin/openssl \
    /usr/local/opt/openssl@3/bin/openssl \
    "$(command -v openssl 2>/dev/null || true)"; do
    [ -n "$cand" ] && [ -f "$cand" ] && [ -x "$cand" ] || continue
    ver="$("$cand" version 2>/dev/null || true)"
    case "$ver" in
      "OpenSSL 3."*|"OpenSSL 4."*|"OpenSSL 1.1.1"*)
        printf '%s\n' "$cand"
        return 0
        ;;
    esac
  done
  return 1
}

# ─── External dependency preflight (list ALL missing tools up front) ──────────
MISSING_DEPS=""
HAS_SHASUM=0
if command -v shasum >/dev/null 2>&1; then
  HAS_SHASUM=1
  HASH_TOOL="shasum"
elif command -v sha256sum >/dev/null 2>&1; then
  HAS_SHASUM=1
  HASH_TOOL="sha256sum"
else
  HASH_TOOL=""
fi

for req in curl mktemp awk; do
  if ! command -v "$req" >/dev/null 2>&1; then
    MISSING_DEPS="${MISSING_DEPS}  - ${req}\n"
  fi
done
if [ "$HAS_SHASUM" -eq 0 ]; then
  MISSING_DEPS="${MISSING_DEPS}  - shasum or sha256sum\n"
fi

OPENSSL3=""
if [ "$CHECKSUM_ONLY" -eq 0 ]; then
  for req in base64 tr; do
    if ! command -v "$req" >/dev/null 2>&1; then
      MISSING_DEPS="${MISSING_DEPS}  - ${req}\n"
    fi
  done
  OPENSSL3="$(find_openssl3 || true)"
  if [ -z "$OPENSSL3" ]; then
    MISSING_DEPS="${MISSING_DEPS}  - OpenSSL 3.x or 1.1.1+ (required for Ed25519 signature verification; macOS ships LibreSSL which lacks -rawin)\n"
  fi
fi

if [ -n "$MISSING_DEPS" ]; then
  printf 'install.sh: ERROR: Missing required dependencies before installation can proceed:\n' >&2
  printf '%b' "$MISSING_DEPS" >&2
  printf '\nInstall missing tools:\n' >&2
  if [ "$OS" = "darwin" ]; then
    printf '  macOS (Homebrew): brew install openssl@3\n' >&2
  else
    printf '  Debian/Ubuntu:    sudo apt install openssl\n' >&2
    printf '  Fedora/RHEL:      sudo dnf install openssl\n' >&2
  fi
  if [ -z "$OPENSSL3" ] && [ "$CHECKSUM_ONLY" -eq 0 ]; then
    printf '\nTo proceed with SHA-256 integrity verification ONLY (skipping Ed25519 authenticity),\n' >&2
    printf 're-run explicitly with: --checksum-only\n' >&2
  fi
  exit 1
fi

if [ "$CHECKSUM_ONLY" -eq 1 ]; then
  warn "running with --checksum-only: Ed25519 release signature authenticity will NOT be checked (SHA-256 integrity only)."
fi

# ─── Helpers ──────────────────────────────────────────────────────────────────
hash_file() {
  if [ "$HASH_TOOL" = "sha256sum" ]; then
    sha256sum "$1" | awk '{print tolower($1)}'
  else
    shasum -a 256 "$1" | awk '{print tolower($1)}'
  fi
}

decode_base64() {
  # GNU base64 accepts -d; macOS BSD base64 accepts -D.
  if printf '%s' "$1" | base64 -d > "$2" 2>/dev/null && [ -s "$2" ]; then
    return 0
  fi
  printf '%s' "$1" | base64 -D > "$2" 2>/dev/null && [ -s "$2" ]
}

# ─── Stage downloads in private temp dir ──────────────────────────────────────
TMPDIR_STAGE="$(mktemp -d)"

BIN_STAGE="$TMPDIR_STAGE/$ASSET"
SUMS_FILE="$TMPDIR_STAGE/SHA256SUMS"
SIG_FILE="$TMPDIR_STAGE/SHA256SUMS.sig"

say "downloading $ASSET and verification metadata from $BASE_URL ..."

curl -fsSLg --proto '=https' --proto-redir '=https' --tlsv1.2 -o "$SUMS_FILE" -- "$BASE_URL/SHA256SUMS" \
  || die "failed to download SHA256SUMS from $BASE_URL/SHA256SUMS"

if [ "$CHECKSUM_ONLY" -eq 0 ]; then
  curl -fsSLg --proto '=https' --proto-redir '=https' --tlsv1.2 -o "$SIG_FILE" -- "$BASE_URL/SHA256SUMS.sig" \
    || die "failed to download SHA256SUMS.sig from $BASE_URL/SHA256SUMS.sig (fail-closed; nothing installed)"
fi

curl -fsSLg --proto '=https' --proto-redir '=https' --tlsv1.2 -o "$BIN_STAGE" -- "$BASE_URL/$ASSET" \
  || die "failed to download $ASSET from $BASE_URL/$ASSET"

# ─── Layer 2: Ed25519 signature authenticity over SHA256SUMS ──────────────────
if [ "$CHECKSUM_ONLY" -eq 0 ]; then
  RAW_SIG="$(tr -d '[:space:]' < "$SIG_FILE")"
  case "$RAW_SIG" in
    ed25519:*) SIG_B64="${RAW_SIG#ed25519:}" ;;
    *:*)
      die "SHA256SUMS.sig uses an unsupported algorithm prefix for this pinned Ed25519 key; refusing to install"
      ;;
    "")
      die "SHA256SUMS.sig is empty; refusing to install"
      ;;
    *)
      SIG_B64="$RAW_SIG"
      ;;
  esac

  PUB_PEM="$TMPDIR_STAGE/release-pub.pem"
  SIG_BIN="$TMPDIR_STAGE/SHA256SUMS.sig.bin"
  printf -- '-----BEGIN PUBLIC KEY-----\n%s\n-----END PUBLIC KEY-----\n' "$TOKN_RELEASE_SPKI" > "$PUB_PEM"

  decode_base64 "$SIG_B64" "$SIG_BIN" \
    || die "failed to base64-decode SHA256SUMS.sig; refusing to install"

  if ! "$OPENSSL3" pkeyutl -verify -pubin -inkey "$PUB_PEM" -rawin -in "$SUMS_FILE" -sigfile "$SIG_BIN" >/dev/null 2>&1; then
    die "Ed25519 signature verification FAILED for SHA256SUMS against pinned key; refusing to install"
  fi
  say "verified Layer 2: Ed25519 release signature OK ($OPENSSL3)"
else
  warn "Layer 2 skipped (--checksum-only): Ed25519 authenticity NOT verified"
fi

# ─── Layer 1: SHA-256 checksum integrity of binary ────────────────────────────
WANT_HASH="$(LC_ALL=C awk -v n="$ASSET" '
  {
    sub(/\r$/, "")
    if ($0 ~ /^[[:space:]]*$/ || $0 ~ /^[[:space:]]*#/) next
    if (NF != 2) next
    f = $2
    sub(/^\*/, "", f)
    sub(/^.*\//, "", f)
    if (f == n) {
      count++
      if (length($1) == 64 && $1 ~ /^[0-9A-Fa-f]+$/) {
        hash = tolower($1)
      } else {
        hash = ""
      }
    }
  }
  END {
    if (count == 1 && hash != "") print hash
  }
' "$SUMS_FILE")"

case "$WANT_HASH" in
  ""|*[!0-9a-f]*)
    die "SHA256SUMS does not contain a unique valid 64-hex SHA-256 entry for $ASSET; refusing to install"
    ;;
esac
if [ "${#WANT_HASH}" -ne 64 ]; then
  die "SHA256SUMS does not contain a unique valid 64-hex SHA-256 entry for $ASSET; refusing to install"
fi

GOT_HASH="$(hash_file "$BIN_STAGE")"
if [ "$GOT_HASH" != "$WANT_HASH" ]; then
  die "SHA-256 mismatch for $ASSET (expected $WANT_HASH, got $GOT_HASH); refusing to install"
fi
say "verified Layer 1: SHA-256 checksum OK ($GOT_HASH)"

# ─── Atomic user-local install (no root privileges) ───────────────────────────
mkdir -p -- "$INSTALL_DIR"
DEST="$INSTALL_DIR/tokn"
STAGE_IN_DIR="$(mktemp "$INSTALL_DIR/.tokn.install.XXXXXX")" \
  || die "failed to create staging file in $INSTALL_DIR"

cp -- "$BIN_STAGE" "$STAGE_IN_DIR" \
  || die "failed to stage binary into $STAGE_IN_DIR"
chmod 0755 "$STAGE_IN_DIR" \
  || die "failed to set executable permissions on $STAGE_IN_DIR"

# ─── macOS Gatekeeper quarantine & Apple Silicon ad-hoc codesign ──────────────
# Prepare quarantine removal and ad-hoc Mach-O signature on the staged file
# BEFORE atomically moving it into place at $DEST so live readers never observe
# an unsigned or quarantined binary.
if [ "$OS" = "darwin" ]; then
  xattr -d com.apple.quarantine "$STAGE_IN_DIR" 2>/dev/null || true
  if ! codesign -v "$STAGE_IN_DIR" 2>/dev/null; then
    codesign --force --sign - "$STAGE_IN_DIR" \
      || die "failed to apply ad-hoc macOS code signature to $STAGE_IN_DIR (install Xcode Command Line Tools: xcode-select --install)"
  fi
fi

mv -f -- "$STAGE_IN_DIR" "$DEST" \
  || die "failed to install binary to $DEST"
STAGE_IN_DIR=""

say "installed to $DEST"

# ─── Post-install smoke verification ──────────────────────────────────────────
if [ "$VERIFY_RUN" -eq 1 ]; then
  if ! "$DEST" version; then
    die "installed binary at $DEST failed version check"
  fi
fi

# ─── PATH guidance if install dir is not already on PATH ──────────────────────
case ":${PATH:-}:" in
  *":$INSTALL_DIR:"*)
    ;;
  *)
    say "note: $INSTALL_DIR is not currently on your PATH."
    if [ "$OS" = "darwin" ]; then
      printf '  Add it to ~/.zshrc:\n    echo '\''export PATH="%s:$PATH"'\'' >> ~/.zshrc && source ~/.zshrc\n' "$INSTALL_DIR"
    else
      printf '  Add it to ~/.bashrc:\n    echo '\''export PATH="%s:$PATH"'\'' >> ~/.bashrc && source ~/.bashrc\n' "$INSTALL_DIR"
    fi
    ;;
esac
