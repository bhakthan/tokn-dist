#!/usr/bin/env python3
"""Verify the offline Helios tool-service runbook on Python 3.9+."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Iterable, List


RUNBOOK_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_DOMAINS = {
    "atmchem",
    "climsci",
    "drugdisc",
    "genomics",
    "matsci",
    "neurosci",
    "nucsci",
    "physai",
    "synbio",
}


class VerificationError(RuntimeError):
    """A runbook assertion failed."""


def command_environment() -> Dict[str, str]:
    env = os.environ.copy()
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    env["TOKN_LOG_FILE"] = os.devnull
    env.pop("TOKN_TOOLSVC_TOKEN", None)
    return env


def resolve_tokn(requested: str) -> str:
    resolved = shutil.which(requested)
    if not resolved:
        raise VerificationError(
            "TOKN executable not found: {!r}. Pass --tokn PATH or install tokn."
            .format(requested)
        )
    return str(Path(resolved).resolve())


def combined_output(result: subprocess.CompletedProcess[str]) -> str:
    return "{}\n{}".format(result.stdout or "", result.stderr or "")


def decode_json_receipt(text: str, expected_type: type) -> Any:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\[{]", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, expected_type):
            return value
    raise VerificationError("no {} JSON receipt found in command output".format(
        expected_type.__name__
    ))


def run_json(
    tokn: str,
    arguments: List[str],
    env: Dict[str, str],
    expected_type: type,
) -> Any:
    try:
        result = subprocess.run(
            [tokn] + arguments,
            cwd=str(RUNBOOK_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise VerificationError("command timed out: {}".format(" ".join(arguments))) from exc
    output = combined_output(result)
    try:
        receipt = decode_json_receipt(output, expected_type)
    except VerificationError:
        tail = output[-1000:].strip()
        raise VerificationError(
            "command did not emit valid JSON (exit {}): {}\n{}"
            .format(result.returncode, " ".join(arguments), tail)
        )
    return receipt, result.returncode, output


def assert_service_catalog(tokn: str, env: Dict[str, str]) -> None:
    receipt, returncode, output = run_json(
        tokn, ["toolsvc", "list", "--json"], env, list
    )
    if returncode != 0:
        raise VerificationError(
            "toolsvc list --json exited {}:\n{}".format(returncode, output)
        )
    domains = {
        str(item.get("domain", ""))
        for item in receipt
        if isinstance(item, dict)
    }
    if domains != EXPECTED_DOMAINS:
        raise VerificationError(
            "service catalog mismatch: missing={}, unexpected={}".format(
                sorted(EXPECTED_DOMAINS - domains),
                sorted(domains - EXPECTED_DOMAINS),
            )
        )
    print("PASS  service catalog: all 9 domains discovered")


def expect_refusal(
    tokn: str,
    label: str,
    arguments: List[str],
    env: Dict[str, str],
    expected_reason: str,
) -> None:
    try:
        result = subprocess.run(
            [tokn] + arguments,
            cwd=str(RUNBOOK_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            timeout=15,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise VerificationError("{} timed out instead of refusing".format(label)) from exc
    if result.returncode == 0:
        raise VerificationError("{} unexpectedly succeeded".format(label))
    output = combined_output(result).lower()
    if expected_reason.lower() not in output:
        raise VerificationError(
            "{} failed for an unexpected reason; wanted {!r}".format(
                label, expected_reason
            )
        )
    print("PASS  fail closed: {}".format(label))


def assert_fail_closed_matrix(tokn: str, base_env: Dict[str, str]) -> None:
    with_token = dict(base_env)
    with_token["TOKN_TOOLSVC_TOKEN"] = secrets.token_urlsafe(32)

    expect_refusal(
        tokn,
        "unknown domain",
        [
            "toolsvc", "serve",
            "--domain", "nonexistent",
            "--listen", "127.0.0.1:0",
            "--repo-root", ".",
            "--token-env", "TOKN_TOOLSVC_TOKEN",
        ],
        with_token,
        'unsupported tool service domain "nonexistent"',
    )
    expect_refusal(
        tokn,
        "non-loopback without TLS",
        [
            "toolsvc", "serve",
            "--domain", "climsci",
            "--listen", "0.0.0.0:0",
            "--repo-root", ".",
            "--token-env", "TOKN_TOOLSVC_TOKEN",
        ],
        with_token,
        "requires both --tls-cert and --tls-key",
    )
    expect_refusal(
        tokn,
        "non-loopback without bearer token",
        [
            "toolsvc", "serve",
            "--domain", "nucsci",
            "--listen", "0.0.0.0:0",
            "--repo-root", ".",
            "--token-env", "TOKN_TOOLSVC_TOKEN",
            "--tls-cert", "missing-test-cert.pem",
            "--tls-key", "missing-test-key.key",
        ],
        base_env,
        "requires a non-empty bearer token",
    )
    expect_refusal(
        tokn,
        "loopback without token or explicit insecure allowance",
        [
            "toolsvc", "serve",
            "--domain", "climsci",
            "--listen", "127.0.0.1:0",
            "--repo-root", ".",
            "--token-env", "TOKN_TOOLSVC_TOKEN",
        ],
        base_env,
        "requires a bearer token",
    )


def _read_lines(stream: Any, lines: "queue.Queue[str]") -> None:
    for line in iter(stream.readline, ""):
        lines.put(line)


def stop_service(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            process.send_signal(signal.SIGINT)
    except (AttributeError, OSError, ValueError):
        process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)
        raise VerificationError("tool service did not stop within the 8-second deadline")


def assert_authenticated_service(tokn: str, base_env: Dict[str, str]) -> None:
    env = dict(base_env)
    env["TOKN_TOOLSVC_TOKEN"] = secrets.token_urlsafe(32)
    command = [
        tokn,
        "toolsvc", "serve",
        "--domain", "climsci",
        "--listen", "127.0.0.1:0",
        "--repo-root", str(RUNBOOK_ROOT),
        "--token-env", "TOKN_TOOLSVC_TOKEN",
    ]
    creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    process = subprocess.Popen(
        command,
        cwd=str(RUNBOOK_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        bufsize=1,
        creationflags=creation_flags,
    )
    if process.stdout is None:
        process.kill()
        raise VerificationError("could not capture tool service output")

    output_queue: "queue.Queue[str]" = queue.Queue()
    reader = threading.Thread(
        target=_read_lines,
        args=(process.stdout, output_queue),
        daemon=True,
    )
    reader.start()
    lines: List[str] = []
    address = ""
    deadline = time.monotonic() + 15
    try:
        while time.monotonic() < deadline:
            try:
                lines.append(output_queue.get(timeout=0.25))
            except queue.Empty:
                pass
            joined = "".join(lines)
            match = re.search(r"127\.0\.0\.1:(\d+)", joined)
            if match and "climsci: 3 domain hooks" in joined and " active" in joined:
                address = match.group(0)
                break
            if process.poll() is not None:
                raise VerificationError(
                    "tool service exited before readiness:\n{}".format(joined[-2000:])
                )
        if not address:
            raise VerificationError(
                "tool service did not print a loopback address and active hooks:\n{}"
                .format("".join(lines)[-2000:])
            )
        time.sleep(0.5)
        if process.poll() is not None:
            raise VerificationError("tool service was not healthy after readiness")
    finally:
        stop_service(process)
    reader.join(timeout=1)
    print("PASS  authenticated service: bound {}, stayed healthy, stopped".format(address))


def assert_doctor_gate(
    tokn: str,
    env: Dict[str, str],
    arguments: List[str],
    label: str,
    expected_passed: int,
    total: int,
) -> None:
    receipt, returncode, output = run_json(tokn, arguments, env, dict)
    if returncode != 0:
        raise VerificationError("{} exited {}:\n{}".format(label, returncode, output))
    if receipt.get("ok") is not True:
        raise VerificationError("{} reported ok=false".format(label))
    if receipt.get("passed") != expected_passed or receipt.get("total") != total:
        raise VerificationError(
            "{} receipt did not report {}/{} passed".format(
                label, expected_passed, total
            )
        )
    print("PASS  {}: {}/{} invariants passed".format(label, expected_passed, total))


def load_json(path: Path, decimals: bool = False) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if decimals:
        kwargs["parse_float"] = Decimal
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle, **kwargs)
    except (OSError, json.JSONDecodeError) as exc:
        raise VerificationError("cannot parse {}: {}".format(path, exc)) from exc
    if not isinstance(value, dict):
        raise VerificationError("{} must contain a JSON object".format(path))
    return value


def assert_policy_digest() -> None:
    package_path = RUNBOOK_ROOT / "data" / "physai-deployment-package.json"
    package = load_json(package_path)
    policy_reference = package.get("policy_artifact", {})
    if not isinstance(policy_reference, dict):
        raise VerificationError("policy_artifact must be an object")
    declared = str(policy_reference.get("sha256", "")).lower()
    if not re.fullmatch(r"[0-9a-f]{64}", declared):
        raise VerificationError("policy SHA-256 digest must be 64 hexadecimal characters")
    relative_path = str(policy_reference.get("path", "")).replace("/", os.sep)
    policy_path = (RUNBOOK_ROOT / relative_path).resolve()
    try:
        policy_path.relative_to(RUNBOOK_ROOT.resolve())
    except ValueError as exc:
        raise VerificationError("policy artifact escapes the runbook directory") from exc
    try:
        actual = hashlib.sha256(policy_path.read_bytes()).hexdigest()
    except OSError as exc:
        raise VerificationError("cannot read policy artifact: {}".format(exc)) from exc
    if actual != declared:
        raise VerificationError(
            "policy digest mismatch: declared={}, actual={}".format(declared, actual)
        )
    print("PASS  physai handoff: policy SHA-256 matches")


def as_decimal(value: Any, field: str) -> Decimal:
    try:
        return Decimal(str(value))
    except Exception as exc:
        raise VerificationError("{} is not numeric".format(field)) from exc


def assert_usl_safety() -> None:
    path = RUNBOOK_ROOT / "data" / "nucsci-criticality-case.json"
    case = load_json(path, decimals=True)
    analysis = case.get("analysis")
    if not isinstance(analysis, dict):
        raise VerificationError("analysis must be an object")
    keff = as_decimal(analysis.get("keff"), "keff")
    sigma = as_decimal(analysis.get("sigma"), "sigma")
    usl = as_decimal(analysis.get("usl"), "usl")
    upper = keff + (Decimal(2) * sigma)
    if not upper < usl:
        raise VerificationError(
            "criticality USL failed: keff + 2*sigma = {} is not below {}".format(
                upper, usl
            )
        )
    declared_upper = as_decimal(
        analysis.get("upper_confidence_value"), "upper_confidence_value"
    )
    margin = usl - upper
    cooling = analysis.get("post_cooling_margin_check")
    if not isinstance(cooling, dict):
        raise VerificationError("post_cooling_margin_check must be an object")
    if cooling.get("passed") is not True:
        raise VerificationError("post-cooling margin check is not passed")
    cooling_years = as_decimal(
        cooling.get("cooling_time_years"), "cooling_time_years"
    )
    required_years = as_decimal(
        cooling.get("minimum_required_cooling_time_years"),
        "minimum_required_cooling_time_years",
    )
    if cooling_years < required_years:
        raise VerificationError("post-cooling time is below the declared minimum")
    if declared_upper != upper:
        raise VerificationError(
            "declared upper confidence {} does not equal {}".format(
                declared_upper, upper
            )
        )
    declared_margin = as_decimal(
        cooling.get("usl_minus_upper_confidence"),
        "usl_minus_upper_confidence",
    )
    if declared_margin != margin:
        raise VerificationError(
            "declared USL margin {} does not equal {}".format(declared_margin, margin)
        )
    print(
        "PASS  nucsci safety: {} + 2*{} = {} < USL {}".format(
            keff, sigma, upper, usl
        )
    )


def verify(tokn: str) -> None:
    env = command_environment()
    assert_service_catalog(tokn, env)
    assert_fail_closed_matrix(tokn, env)
    assert_authenticated_service(tokn, env)
    assert_doctor_gate(
        tokn,
        env,
        ["doctor", "drift", "--json", "--repo-root", str(RUNBOOK_ROOT)],
        "doctor drift",
        4,
        4,
    )
    assert_doctor_gate(
        tokn,
        env,
        ["doctor", "sync", "--json"],
        "doctor sync",
        2,
        2,
    )
    assert_policy_digest()
    assert_usl_safety()
    print("ALL CHECKS PASSED")


def parse_args(argv: Iterable[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify the Helios zero-trust gRPC domain tool-service runbook."
    )
    parser.add_argument(
        "--tokn",
        default="tokn",
        help="path to TOKN v0.3.157 or newer (default: tokn on PATH)",
    )
    return parser.parse_args(list(argv))


def main(argv: Iterable[str]) -> int:
    try:
        args = parse_args(argv)
        verify(resolve_tokn(args.tokn))
    except VerificationError as exc:
        print("FAIL: {}".format(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("FAIL: interrupted", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
