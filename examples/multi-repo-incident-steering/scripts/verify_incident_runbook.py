#!/usr/bin/env python3
"""Deterministic grader for the INC-4812 multi-root incident fixture."""

from __future__ import annotations

import argparse
import ast
import inspect
import sys
import unittest
from pathlib import Path
from typing import Optional, Sequence

sys.dont_write_bytecode = True

SCRIPT_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = SCRIPT_ROOT / "shared-contracts" / "checkout_v2.json"
if not CONTRACT_PATH.is_file():
    CONTRACT_PATH = SCRIPT_ROOT.parent / "shared-contracts" / "checkout_v2.json"

sys.path.insert(0, str(SCRIPT_ROOT))

from service.checkout import CheckoutRetryHandler, RetryablePaymentError, load_contract  # noqa: E402
from service.webhook_auth import sign_webhook, verify_webhook  # noqa: E402


def _source_has_compare_digest() -> bool:
    source = inspect.getsource(verify_webhook)
    tree = ast.parse(source)
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "compare_digest"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "hmac"
        for node in ast.walk(tree)
    )


def _failing_authorizer(counter: list) -> object:
    def authorize(_key: str, _amount: int) -> str:
        counter.append("attempt")
        raise RetryablePaymentError("processor unavailable")

    return authorize


def preflight() -> int:
    print("INC-4812 preflight")
    contract = load_contract(CONTRACT_PATH)
    attempts = []
    handler = CheckoutRetryHandler(CONTRACT_PATH, clock=lambda: 1_700_000_000, sleeper=lambda _: None)
    try:
        handler.charge("retry-storm", 1200, _failing_authorizer(attempts))  # type: ignore[arg-type]
    except RetryablePaymentError:
        pass

    allowed_attempts = 1 + contract["max_retries"]
    if len(attempts) <= allowed_attempts:
        raise AssertionError("planted retry storm did not reproduce")
    print(
        f"PASS: retry storm reproduced: observed {len(attempts)} attempts > "
        f"{allowed_attempts} allowed"
    )

    authorizations = []

    def authorize(_key: str, _amount: int) -> str:
        authorizations.append("authorization")
        return "auth-4812"

    cache = CheckoutRetryHandler(CONTRACT_PATH, clock=lambda: 1_700_000_000)
    cache.charge("idempotent-request", 2500, authorize)
    cache.charge("idempotent-request", 2500, authorize)
    if len(authorizations) != 2:
        raise AssertionError("planted idempotency miss did not reproduce")
    print("PASS: idempotency cache miss reproduced: 2 authorizations for one request")

    secret = "fixture-secret"
    payload = b'{"event":"checkout.completed","incident":"INC-4812"}'
    now = 1_700_000_000
    stale = now - contract["webhook_max_skew_seconds"] - 1
    signature = sign_webhook(secret, payload)
    if not verify_webhook(secret, payload, signature, stale, now, CONTRACT_PATH):
        raise AssertionError("planted replay acceptance did not reproduce")
    print("PASS: stale webhook accepted: replay bug reproduced")

    if _source_has_compare_digest():
        raise AssertionError("timing-safe fix is already present")
    print("PASS: timing-safe compare absent: signature bug reproduced")
    print("RESULT: preflight PASS (planted incident reproduced)")
    return 0


def post_fix() -> int:
    print("INC-4812 post-fix")
    contract = load_contract(CONTRACT_PATH)
    attempts = []
    sleeps = []
    handler = CheckoutRetryHandler(
        CONTRACT_PATH,
        clock=lambda: 1_700_000_000,
        sleeper=sleeps.append,
    )
    try:
        handler.charge("retry-limit", 1200, _failing_authorizer(attempts))  # type: ignore[arg-type]
    except RetryablePaymentError:
        pass
    allowed_attempts = 1 + contract["max_retries"]
    if len(attempts) != allowed_attempts:
        raise AssertionError(
            f"retry attempts {len(attempts)} do not match contract {allowed_attempts}"
        )
    print(f"PASS: retry contract respected: {len(attempts)} attempts")

    expected_sleeps = [
        min(contract["backoff_base_ms"] * (2 ** retry), contract["max_backoff_ms"]) / 1000.0
        for retry in range(contract["max_retries"])
    ]
    if sleeps != expected_sleeps or handler.max_backoff_ms != contract["max_backoff_ms"]:
        raise AssertionError("backoff does not align with the contract")
    print("PASS: backoff contract respected: 250ms, 500ms, 1000ms (cap 2000ms)")

    authorization_calls = []

    def authorize(_key: str, _amount: int) -> str:
        authorization_calls.append("authorization")
        return "auth-4812"

    idempotency = CheckoutRetryHandler(CONTRACT_PATH, clock=lambda: 1_700_000_000)
    idempotency.charge("idempotent-request", 2500, authorize)
    idempotency.charge("idempotent-request", 2500, authorize)
    if (
        len(authorization_calls) != 1
        or idempotency.idempotency_ttl_seconds != contract["idempotency_ttl_seconds"]
    ):
        raise AssertionError("idempotency behavior or TTL does not align with the contract")
    print("PASS: idempotency contract respected: 1 authorization")

    secret = "fixture-secret"
    payload = b'{"event":"checkout.completed","incident":"INC-4812"}'
    now = 1_700_000_000
    signature = sign_webhook(secret, payload)
    stale = now - contract["webhook_max_skew_seconds"] - 1
    if not verify_webhook(secret, payload, signature, now, now, CONTRACT_PATH):
        raise AssertionError("valid webhook was rejected")
    if verify_webhook(secret, payload, signature, stale, now, CONTRACT_PATH):
        raise AssertionError("stale webhook was accepted")
    if verify_webhook(secret, payload + b" ", signature, now, now, CONTRACT_PATH):
        raise AssertionError("tampered webhook was accepted")
    print("PASS: valid webhook accepted, stale rejected, tampered rejected")

    if not _source_has_compare_digest():
        raise AssertionError("signature comparison must use hmac.compare_digest")
    print("PASS: constant-time signature comparison uses hmac.compare_digest")
    print(
        "PASS: webhook replay skew matches "
        f"{contract['webhook_max_skew_seconds']}s"
    )

    from service import test_service

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_service)
    result = unittest.TestResult()
    suite.run(result)
    if not result.wasSuccessful():
        raise AssertionError(f"service tests failed: {result.failures + result.errors}")
    print(f"PASS: service tests pass: {result.testsRun}/{result.testsRun}")
    print("RESULT: post-fix PASS (hotfix ready for review)")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("preflight", "post-fix"), required=True)
    args = parser.parse_args(argv)
    return preflight() if args.mode == "preflight" else post_fix()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
