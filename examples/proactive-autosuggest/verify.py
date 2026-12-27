#!/usr/bin/env python3
"""100% offline verifier for the Proactive Next-Steering Suggestions walkthrough.

Uses only the Python standard library and zero API keys. Verifies:
  1. All required walkthrough and Go fixture files exist.
  2. Public-repo hygiene: no leaked secrets/endpoints/personal paths, UTF-8 without BOM,
     no expiring pinned release URLs, and no stray .nospace/.tokn runtime dirs.
  3. .gitignore excludes .nospace/, .tokn/, .env, *.log, work/, __pycache__/.
  4. custom-prompt.example.md follows PRM006 JSON-only rules (text + reason,
     no scratchpad or reasoning extraction).
  5. README.md covers Cloud, Air-Gap Local (--air-gap --sovereignty LOCAL,
     llama-server -np 2, ollama), all active-run & prompt-time shortcuts,
     /suggest subcommands, /permissions mode autopilot, and prompt overrides.
  6. If `go` is on PATH, `go test -v ./...` in workspace/ fails specifically on
     TestTransferOverdraft (confirming the baseline unfixed bug fixture).
  7. Optional `--tokn <path>` runs `tokn version` and `tokn agent-repl --help`
     inside an isolated temp dir to verify `--air-gap`, `--sovereignty`, and
     `--model-provider` without leaving any `.tokn/` or `.nospace/` files behind.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

REQUIRED_FILES = [
    "README.md",
    ".env.example",
    ".gitignore",
    "custom-prompt.example.md",
    "workspace/go.mod",
    "workspace/ledger.go",
    "workspace/ledger_test.go",
]

SECRET_PATTERNS = [
    ("OpenAI-style secret key", re.compile(r"\bsk-(?:proj|live|svcacct)-[A-Za-z0-9_-]{12,}")),
    ("Anthropic-style secret key", re.compile(r"\bsk-ant-api[0-9]{2}-[A-Za-z0-9_-]{12,}")),
    ("GitHub personal token", re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{12,}")),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Bearer token", re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}")),
    ("Personal Windows path", re.compile(r"[A-Za-z]:[/\\]Users[/\\][^/\\\s`\"']+", re.IGNORECASE)),
    ("Personal macOS/Linux path", re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+")),
    ("Expiring release pin", re.compile(r"tokn-dist/releases/(?:tag|download)/", re.IGNORECASE)),
]

AZURE_ENDPOINT_RE = re.compile(r"https://([a-z0-9-]+)\.openai\.azure\.com", re.IGNORECASE)


def check_files() -> None:
    missing = [rel for rel in REQUIRED_FILES if not (HERE / rel).is_file()]
    if missing:
        raise RuntimeError(f"Missing required files: {', '.join(missing)}")
    print(f"[1/7] files OK ({len(REQUIRED_FILES)} required files present)")


def check_hygiene() -> None:
    forbidden_artifacts = [
        HERE / ".nospace",
        HERE / ".tokn",
        HERE / ".env",
        HERE / "work",
        HERE / "workspace" / ".nospace",
        HERE / "workspace" / ".tokn",
    ]
    found_artifacts = [str(p.relative_to(HERE)) for p in forbidden_artifacts if p.exists()]
    if found_artifacts:
        raise RuntimeError(f"Runtime or secret artifacts present: {', '.join(found_artifacts)}")

    for path in sorted(HERE.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(HERE).as_posix()
        if "__pycache__/" in rel or rel.endswith(".pyc"):
            continue
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            raise RuntimeError(f"UTF-8 BOM found in {rel}; expected UTF-8 without BOM")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise RuntimeError(f"Non-UTF-8 file {rel}: {exc}") from exc

        if path.name != "verify.py":
            for label, rx in SECRET_PATTERNS:
                m = rx.search(text)
                if m:
                    raise RuntimeError(f"{rel}: matched forbidden {label}: {m.group(0)!r}")

        for m in AZURE_ENDPOINT_RE.finditer(text):
            host_prefix = m.group(1).lower()
            if host_prefix != "your-resource":
                raise RuntimeError(f"{rel}: non-placeholder Azure OpenAI host {m.group(0)!r}")

    print("[2/7] public hygiene OK (UTF-8 without BOM, zero secrets/personal paths/artifacts)")


def check_gitignore() -> None:
    lines = {
        line.strip()
        for line in (HERE / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    expected = {".nospace/", ".tokn/", ".env", "*.log", "work/", "__pycache__/", "*.pyc"}
    missing = sorted(expected - lines)
    if missing:
        raise RuntimeError(f".gitignore missing entries: {', '.join(missing)}")
    print("[3/7] .gitignore OK (.nospace/, .tokn/, .env, *.log, work/, __pycache__/, *.pyc)")


def check_prompt_override() -> None:
    prompt_text = (HERE / "custom-prompt.example.md").read_text(encoding="utf-8")
    if '"text"' not in prompt_text or '"reason"' not in prompt_text:
        raise RuntimeError("custom-prompt.example.md must require JSON keys 'text' and 'reason'")
    lower = prompt_text.lower()
    forbidden = [
        "scratchpad",
        "chain-of-thought",
        "chain of thought",
        "reasoning",
        "think step by step",
    ]
    hits = [term for term in forbidden if term in lower]
    if hits:
        raise RuntimeError(
            f"custom-prompt.example.md violates PRM006 (forbidden terms: {', '.join(hits)})"
        )
    print("[4/7] custom-prompt.example.md OK (compact JSON text+reason, PRM006 compliant)")


def check_readme() -> None:
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    required_snippets = [
        # Cloud providers
        "OPENAI_API_KEY",
        "--model-provider openai",
        "ANTHROPIC_API_KEY",
        "--model-provider anthropic",
        "AZURE_OPENAI_ENDPOINT",
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_DEPLOYMENT",
        "AZURE_OPENAI_USE_DEFAULT_CREDENTIAL",
        "--model-provider azure-openai",
        # Air-gap local
        "--air-gap",
        "--sovereignty LOCAL",
        "llama-server",
        "-np 2",
        "--reasoning-budget 0",
        "GGUF_SERVER_URL",
        "--model-provider gguf",
        "ollama",
        "OLLAMA_HOST",
        "--model-provider ollama",
        # Keyboard shortcuts & UI strings
        "Enter",
        "Ctrl+Q",
        "Ctrl+D",
        "Tab",
        "Esc",
        "Alt+D",
        "Next steer",
        "continuing with next steer:",
        "queued next steer:",
        "next-steer suggestion dismissed",
        # Slash commands, env toggle, permissions, prompt override
        "/suggest status",
        "/suggest on",
        "/suggest off",
        "/suggest refresh",
        "/suggest accept",
        "/suggest queue",
        "/suggest dismiss",
        "TOKN_AUTOSUGGEST=off",
        "/learn autosuggest",
        "/permissions mode autopilot",
        ".nospace/prompts/autosuggest/next-steer.md",
    ]
    missing = [s for s in required_snippets if s not in readme]
    if missing:
        raise RuntimeError(f"README.md missing required coverage: {', '.join(missing)}")
    print(f"[5/7] README.md coverage OK ({len(required_snippets)} verified sections/tokens)")


def check_go_fixture() -> None:
    go_bin = shutil.which("go")
    if not go_bin:
        print("[6/7] SKIP go test check (go not found on PATH)")
        return

    proc = subprocess.run(
        [go_bin, "test", "-v", "./..."],
        cwd=str(HERE / "workspace"),
        text=True,
        capture_output=True,
        check=False,
    )
    combined = proc.stdout + "\n" + proc.stderr
    if proc.returncode == 0:
        raise RuntimeError(f"Expected go test to fail on TestTransferOverdraft, but it passed:\n{combined}")

    for marker in (
        "--- PASS: TestTransferValid",
        "--- PASS: TestTransferNonPositive",
        "--- FAIL: TestTransferOverdraft",
        "--- PASS: TestFeeRatio",
    ):
        if marker not in combined:
            raise RuntimeError(f"go test output missing expected marker {marker!r}:\n{combined}")
    print("[6/7] Go fixture OK (TestTransferOverdraft fails as intended; other 3 tests pass)")


def check_tokn_binary(tokn_arg: str | None) -> None:
    if not tokn_arg:
        print("[7/7] SKIP binary check (pass --tokn <path> to validate tokn flags offline)")
        return

    resolved = shutil.which(tokn_arg) or tokn_arg
    if not Path(resolved).is_file() and not shutil.which(tokn_arg):
        raise RuntimeError(f"--tokn binary not found: {tokn_arg}")

    with tempfile.TemporaryDirectory(prefix="tokn-autosuggest-verify-") as tmp:
        tmp_dir = Path(tmp)
        env = os.environ.copy()
        env["TOKN_NO_REGISTER"] = "1"
        env["TOKN_NO_UPDATE_CHECK"] = "1"
        env["TOKN_LOG_FILE"] = str(tmp_dir / "verify.log")

        ver = subprocess.run(
            [resolved, "version"],
            cwd=str(tmp_dir),
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        if ver.returncode != 0:
            raise RuntimeError(f"tokn version failed:\n{ver.stdout}\n{ver.stderr}")
        first_line = ver.stdout.splitlines()[0].strip() if ver.stdout.splitlines() else ""
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", first_line)
        if m:
            ver_tuple = tuple(int(part) for part in m.groups())
            if ver_tuple < (0, 3, 177):
                raise RuntimeError(
                    f"Expected TOKN >= 0.3.177, found {'.'.join(m.groups())}"
                )

        help_proc = subprocess.run(
            [resolved, "agent-repl", "--help"],
            cwd=str(tmp_dir),
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        if help_proc.returncode != 0:
            raise RuntimeError(f"tokn agent-repl --help failed:\n{help_proc.stdout}\n{help_proc.stderr}")
        help_out = help_proc.stdout
        for flag in ("--air-gap", "--sovereignty", "--model-provider", "--mcp-disabled"):
            if flag not in help_out:
                raise RuntimeError(f"tokn agent-repl --help missing flag {flag}")

    if (HERE / ".tokn").exists() or (HERE / ".nospace").exists():
        raise RuntimeError(f"Unexpected .tokn or .nospace created inside {HERE}")
    print(f"[7/7] binary OK ({first_line}; --air-gap, --sovereignty, --model-provider verified)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline verifier for TOKN Proactive Next-Steering Suggestions walkthrough"
    )
    parser.add_argument(
        "--tokn",
        default=None,
        help="Optional path or command name for tokn binary to verify version and flags",
    )
    ns = parser.parse_args()

    check_files()
    check_hygiene()
    check_gitignore()
    check_prompt_override()
    check_readme()
    check_go_fixture()
    check_tokn_binary(ns.tokn)
    print("\nALL PROACTIVE AUTOSUGGEST VERIFICATION CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
