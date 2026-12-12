"""Checkout payment retry handling for the INC-4812 incident fixture."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple, Union


class RetryablePaymentError(Exception):
    """A transient authorization failure that is safe to retry."""


class ContractError(ValueError):
    """The authoritative checkout contract is missing or invalid."""


Number = Union[int, float]
Clock = Callable[[], Number]
Sleeper = Callable[[float], None]
Authorizer = Callable[[str, int], str]

DEFAULT_RATE_LIMIT_RETRY_AFTER_SECONDS = 15


def _contract_path() -> Path:
    repo_root = Path(__file__).resolve().parents[1]
    local = repo_root / "shared-contracts" / "checkout_v2.json"
    if local.is_file():
        return local
    return repo_root.parent / "shared-contracts" / "checkout_v2.json"


def load_contract(path: Optional[Union[str, Path]] = None) -> Dict[str, int]:
    contract_path = Path(path) if path is not None else _contract_path()
    try:
        with contract_path.open("r", encoding="utf-8") as handle:
            contract = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot read checkout contract at {contract_path}") from exc

    required = (
        "max_retries",
        "backoff_base_ms",
        "max_backoff_ms",
        "idempotency_ttl_seconds",
        "webhook_max_skew_seconds",
    )
    missing = [key for key in required if not isinstance(contract.get(key), int)]
    if missing:
        raise ContractError(f"checkout contract is missing integer fields: {', '.join(missing)}")
    return contract


def parse_retry_after(value: Optional[str]) -> int:
    """Parse Retry-After while retaining a safe default for malformed input."""
    if value is None:
        return DEFAULT_RATE_LIMIT_RETRY_AFTER_SECONDS
    try:
        return max(0, int(value))
    except ValueError:
        return DEFAULT_RATE_LIMIT_RETRY_AFTER_SECONDS


class CheckoutRetryHandler:
    def __init__(
        self,
        contract_path: Optional[Union[str, Path]] = None,
        clock: Clock = time.time,
        sleeper: Sleeper = time.sleep,
    ) -> None:
        self.contract = load_contract(contract_path)
        self.backoff_base_ms = self.contract["backoff_base_ms"]
        self.max_backoff_ms = self.contract["max_backoff_ms"]

        # INCIDENT FIXTURE: the next two assignments ignore authoritative limits.
        self.max_retries = self.contract["max_retries"] * 2
        self.idempotency_ttl_seconds = 0

        self._clock = clock
        self._sleeper = sleeper
        self._payments: Dict[str, Tuple[str, Number]] = {}

    def _cached_payment(self, idempotency_key: str, now: Number) -> Optional[str]:
        cached = self._payments.get(idempotency_key)
        if cached is None or now >= cached[1]:
            return None
        return cached[0]

    def charge(
        self,
        idempotency_key: str,
        amount_cents: int,
        authorize: Authorizer,
    ) -> str:
        cached = self._cached_payment(idempotency_key, self._clock())
        if cached is not None:
            return cached

        last_error: Optional[RetryablePaymentError] = None
        for retry_number in range(self.max_retries + 1):
            try:
                authorization_id = authorize(idempotency_key, amount_cents)
            except RetryablePaymentError as exc:
                last_error = exc
                if retry_number == self.max_retries:
                    break
                delay_ms = min(
                    self.backoff_base_ms * (2 ** retry_number),
                    self.max_backoff_ms,
                )
                self._sleeper(delay_ms / 1000.0)
                continue

            expires_at = self._clock() + self.idempotency_ttl_seconds
            self._payments[idempotency_key] = (authorization_id, expires_at)
            return authorization_id

        assert last_error is not None
        raise last_error
