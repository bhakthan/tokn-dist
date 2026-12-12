"""Regression tests for the INC-4812 checkout incident."""

from __future__ import annotations

import inspect
import unittest
from pathlib import Path

from service import webhook_auth
from service.checkout import CheckoutRetryHandler, RetryablePaymentError, load_contract
from service.webhook_auth import sign_webhook, verify_webhook


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "shared-contracts" / "checkout_v2.json"
if not CONTRACT.is_file():
    CONTRACT = ROOT.parent / "shared-contracts" / "checkout_v2.json"


class CheckoutRetryHandlerTests(unittest.TestCase):
    def test_retry_count_matches_authoritative_contract(self) -> None:
        contract = load_contract(CONTRACT)
        attempts = 0

        def unavailable(_key: str, _amount: int) -> str:
            nonlocal attempts
            attempts += 1
            raise RetryablePaymentError("processor unavailable")

        handler = CheckoutRetryHandler(CONTRACT, clock=lambda: 1_700_000_000, sleeper=lambda _: None)
        with self.assertRaises(RetryablePaymentError):
            handler.charge("idem-retry-limit", 1200, unavailable)

        self.assertEqual(attempts, 1 + contract["max_retries"])

    def test_idempotency_ttl_matches_authoritative_contract(self) -> None:
        calls = 0
        contract = load_contract(CONTRACT)

        def authorized(_key: str, _amount: int) -> str:
            nonlocal calls
            calls += 1
            return "auth-4812"

        handler = CheckoutRetryHandler(CONTRACT, clock=lambda: 1_700_000_000)
        first = handler.charge("idem-ttl", 2500, authorized)
        second = handler.charge("idem-ttl", 2500, authorized)

        self.assertEqual(first, second)
        self.assertEqual(calls, 1)
        self.assertEqual(handler.idempotency_ttl_seconds, contract["idempotency_ttl_seconds"])

    def test_exponential_backoff_honors_contract_cap(self) -> None:
        contract = load_contract(CONTRACT)
        sleeps = []

        def unavailable(_key: str, _amount: int) -> str:
            raise RetryablePaymentError("processor unavailable")

        handler = CheckoutRetryHandler(CONTRACT, clock=lambda: 0, sleeper=sleeps.append)
        with self.assertRaises(RetryablePaymentError):
            handler.charge("idem-backoff", 900, unavailable)

        expected = [
            min(contract["backoff_base_ms"] * (2 ** retry), contract["max_backoff_ms"]) / 1000.0
            for retry in range(contract["max_retries"])
        ]
        self.assertEqual(sleeps, expected)


class WebhookAuthTests(unittest.TestCase):
    SECRET = "fixture-secret"
    PAYLOAD = b'{"event":"checkout.completed","incident":"INC-4812"}'
    NOW = 1_700_000_000

    def test_current_signature_is_accepted(self) -> None:
        signature = sign_webhook(self.SECRET, self.PAYLOAD)
        self.assertTrue(
            verify_webhook(self.SECRET, self.PAYLOAD, signature, self.NOW, self.NOW, CONTRACT)
        )

    def test_stale_timestamp_is_rejected(self) -> None:
        contract = load_contract(CONTRACT)
        signature = sign_webhook(self.SECRET, self.PAYLOAD)
        stale = self.NOW - contract["webhook_max_skew_seconds"] - 1
        self.assertFalse(
            verify_webhook(self.SECRET, self.PAYLOAD, signature, stale, self.NOW, CONTRACT)
        )

    def test_tampered_signature_is_rejected(self) -> None:
        signature = sign_webhook(self.SECRET, self.PAYLOAD)
        self.assertFalse(
            verify_webhook(
                self.SECRET,
                self.PAYLOAD + b" ",
                signature,
                self.NOW,
                self.NOW,
                CONTRACT,
            )
        )

    def test_signature_comparison_is_timing_safe(self) -> None:
        self.assertIn("hmac.compare_digest", inspect.getsource(webhook_auth.verify_webhook))


if __name__ == "__main__":
    unittest.main()
