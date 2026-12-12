#!/usr/bin/env python3
"""Deterministic, dependency-free checks for the orchestration runbook."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
MINIMUM_VERSION = (0, 3, 157)
REQUIRED_ENV = {
    "MODEL_PROVIDER": "ollama",
    "MODEL_BASE_URL": "http://127.0.0.1:11434",
    "MODEL_NAME": "replace-with-local-model-name",
    "MODEL_API_KEY": "replace-with-provider-api-key",
    "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": "https://otel.example.internal:4317",
    "IMAP_RECEIVE": "false",
    "TOKN_NO_REGISTER": "1",
    "TOKN_NO_UPDATE_CHECK": "1",
}


def normalized_text(path: Path) -> str:
    data = path.read_bytes()
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def check_version(tokn_arg: str) -> tuple[bool, str]:
    executable = tokn_arg
    candidate = Path(tokn_arg)
    if candidate.exists():
        executable = str(candidate.resolve())
    elif Path(tokn_arg).is_absolute() or shutil.which(tokn_arg) is None:
        return False, f"TOKN executable not found: {tokn_arg}"

    result = subprocess.run(
        [executable, "version"],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = (result.stdout + "\n" + result.stderr).strip()
    match = re.search(r"(?m)^tokn\s+v?(\d+)\.(\d+)\.(\d+)", output)
    if result.returncode != 0 or match is None:
        detail = output.splitlines()[0] if output else f"exit {result.returncode}"
        return False, f"cannot read TOKN version ({detail})"
    version = tuple(int(part) for part in match.groups())
    rendered = ".".join(str(part) for part in version)
    if version < MINIMUM_VERSION:
        return False, f"TOKN {rendered} is below 0.3.157"
    return True, f"TOKN version {rendered} (minimum 0.3.157)"


def check_openapi(path: Path) -> tuple[bool, str]:
    text = normalized_text(path)
    lines = text.splitlines()
    required_exact_lines = {
        "openapi: 3.0.3",
        "info:",
        "paths:",
        "components:",
        "  /v1/transfers:",
        "  /v1/transfers/{id}:",
        "    post:",
        "    get:",
        "      operationId: createTransfer",
        "      operationId: getTransfer",
        "        \"201\":",
        "        \"200\":",
        "    IdempotencyKey:",
        "        maxLength: 128",
        "  schemas:",
        "  responses:",
    }
    missing = sorted(required_exact_lines.difference(lines))
    if "\t" in text:
        return False, "OpenAPI document contains tab indentation"
    if missing:
        return False, "OpenAPI structure missing: " + ", ".join(missing)
    if not re.search(r"(?m)^  title:\s+\S", text):
        return False, "OpenAPI info.title is missing"
    if not re.search(r"(?m)^  version:\s+\S", text):
        return False, "OpenAPI info.version is missing"
    refs = sorted(set(re.findall(r'\$ref: "([^"]+)"', text)))
    unresolved = [
        ref
        for ref in refs
        if ref.startswith("#/components/")
        and ref.rsplit("/", 1)[-1] not in text
    ]
    if unresolved:
        return False, "OpenAPI unresolved component references: " + ", ".join(unresolved)
    if text.count("      operationId: ") != 2:
        return False, "OpenAPI must define exactly two operations"
    if "\x00" in text:
        return False, "OpenAPI document contains NUL bytes"
    return True, "OpenAPI 3.0.3 structure: 2 required paths and 2 operations"


def check_spec_hash(path: Path) -> tuple[bool, str]:
    normalized = normalized_text(path).encode("utf-8")
    digest = hashlib.sha256(normalized).hexdigest()
    return True, f"deterministic spec SHA-256: {digest}"


def check_experiments(path: Path) -> tuple[bool, str]:
    try:
        document: Any = json.loads(normalized_text(path))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"experiment JSON is invalid: {exc}"
    if not isinstance(document, dict) or document.get("benchmark") != "ledger-api-quarterly-release":
        return False, "experiment fixture benchmark identity is invalid"
    trials = document.get("trials")
    if not isinstance(trials, list) or len(trials) != 6:
        return False, "experiment fixture must contain exactly 6 trials"
    identifiers: set[str] = set()
    parameter_pairs: set[tuple[int, int]] = set()
    for index, trial in enumerate(trials, 1):
        if not isinstance(trial, dict):
            return False, f"trial {index} is not an object"
        required = {
            "id",
            "parameters",
            "p99_ms",
            "error_rate",
            "throughput_rps",
            "kept",
        }
        if not required.issubset(trial):
            return False, f"trial {index} is missing required fields"
        identifier = trial["id"]
        if not isinstance(identifier, str) or not identifier or identifier in identifiers:
            return False, f"trial {index} has an invalid or duplicate id"
        identifiers.add(identifier)
        params = trial["parameters"]
        if not isinstance(params, dict):
            return False, f"trial {identifier} parameters are invalid"
        pool_size = params.get("pool_size")
        batch = params.get("batch")
        if not isinstance(pool_size, int) or not isinstance(batch, int):
            return False, f"trial {identifier} must use integer parameters"
        pair = (pool_size, batch)
        if pair in parameter_pairs:
            return False, f"trial {identifier} duplicates a parameter combination"
        parameter_pairs.add(pair)
        if not isinstance(trial["p99_ms"], (int, float)) or trial["p99_ms"] <= 0:
            return False, f"trial {identifier} p99_ms must be positive"
        if not isinstance(trial["error_rate"], (int, float)) or not 0 <= trial["error_rate"] <= 1:
            return False, f"trial {identifier} error_rate must be between 0 and 1"
        if not isinstance(trial["throughput_rps"], (int, float)) or trial["throughput_rps"] <= 0:
            return False, f"trial {identifier} throughput_rps must be positive"
        if not isinstance(trial["kept"], bool):
            return False, f"trial {identifier} kept must be boolean"
    return True, "load-test fixture: 6 unique trials with complete benchmark metrics"


def check_deploy_record(path: Path) -> tuple[bool, str]:
    try:
        record = json.loads(normalized_text(path))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"deploy audit JSON is invalid: {exc}"
    required = {
        "deployed_at",
        "provider",
        "agent_name",
        "agent_id",
        "region",
        "strategy",
        "otel_sinks",
    }
    if not isinstance(record, dict) or not required.issubset(record):
        return False, "deploy audit record is missing required schema fields"
    for field in required - {"otel_sinks"}:
        if not isinstance(record[field], str) or not record[field].strip():
            return False, f"deploy audit field {field} must be a non-empty string"
    if record["agent_name"] != "ledger-reviewer":
        return False, "deploy audit agent_name does not match ledger-reviewer"
    if record["strategy"] not in {"direct", "blue-green", "canary"}:
        return False, "deploy audit strategy is invalid"
    sinks = record["otel_sinks"]
    if not isinstance(sinks, list) or not sinks or not all(isinstance(item, str) and item for item in sinks):
        return False, "deploy audit otel_sinks must be a non-empty string list"
    try:
        datetime.fromisoformat(record["deployed_at"].replace("Z", "+00:00"))
    except ValueError:
        return False, "deploy audit deployed_at is not an ISO-8601 timestamp"
    serialized = json.dumps(record, sort_keys=True).lower()
    forbidden_markers = ("password", "secret", "api_key", "private_key", "bearer ")
    if any(marker in serialized for marker in forbidden_markers):
        return False, "deploy audit record contains a credential-like field or value"
    return True, "deploy audit schema: required fields, timestamp, strategy, and sinks"


def check_agent(path: Path) -> tuple[bool, str]:
    text = normalized_text(path)
    required = (
        "apiVersion: tokn.dev/v1",
        "kind: Agent",
        "  name: ledger-reviewer",
        "  goal: >-",
        "  topology: single",
        "    target: tokn-native",
    )
    missing = [line for line in required if line not in text.splitlines()]
    if missing:
        return False, "forge agent fixture missing: " + ", ".join(missing)
    return True, "forge agent fixture: ledger-reviewer is structurally complete"


def parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in normalized_text(path).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def check_env(path: Path) -> tuple[bool, str]:
    text = normalized_text(path)
    values = parse_env(path)
    if "VITE_DATABASE_URL" in text:
        return False, ".env.example must never define VITE_DATABASE_URL"
    if values != REQUIRED_ENV:
        missing = sorted(REQUIRED_ENV.keys() - values.keys())
        unexpected = sorted(values.keys() - REQUIRED_ENV.keys())
        wrong = sorted(key for key in REQUIRED_ENV if key in values and values[key] != REQUIRED_ENV[key])
        details = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if unexpected:
            details.append("unexpected " + ", ".join(unexpected))
        if wrong:
            details.append("wrong placeholder " + ", ".join(wrong))
        return False, ".env.example entries are invalid: " + "; ".join(details)
    if re.search(r"(?i)(?:password|client_secret|private_key|connection_string)\s*=\s*(?!replace-)", text):
        return False, ".env.example appears to contain a real credential"
    if "example.invalid" not in text or "example.internal" not in text:
        return False, ".env.example external endpoints must use reserved example domains"
    return True, "environment hygiene: placeholders only, no VITE_DATABASE_URL"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokn", default="tokn", help="TOKN executable (default: tokn)")
    args = parser.parse_args()

    checks = (
        ("version", lambda: check_version(args.tokn)),
        ("openapi", lambda: check_openapi(ROOT / "specs" / "ledger-api.yaml")),
        ("spec-hash", lambda: check_spec_hash(ROOT / "specs" / "ledger-api.yaml")),
        ("experiments", lambda: check_experiments(ROOT / "data" / "load-test-experiments.json")),
        ("deploy", lambda: check_deploy_record(ROOT / "sample-deploys" / "latest.json")),
        ("agent", lambda: check_agent(ROOT / "agents" / "ledger-reviewer" / "agent.yaml")),
        ("env", lambda: check_env(ROOT / ".env.example")),
    )

    failures = 0
    for _, check in checks:
        try:
            passed, message = check()
        except (OSError, UnicodeError) as exc:
            passed, message = False, str(exc)
        print(f"{'PASS' if passed else 'FAIL'} {message}")
        failures += not passed

    if failures:
        print(f"VERIFICATION FAILED: {failures} check(s)")
        return 1
    print("VERIFICATION PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
