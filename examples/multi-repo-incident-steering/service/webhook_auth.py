"""Webhook authentication for the INC-4812 incident fixture."""

from __future__ import annotations

import hashlib
import hmac
import time
from pathlib import Path
from typing import Callable, Optional, Union

from service.checkout import load_contract


Number = Union[int, float]
Clock = Callable[[], Number]


def _contract_path() -> Path:
    repo_root = Path(__file__).resolve().parents[1]
    local = repo_root / "shared-contracts" / "checkout_v2.json"
    if local.is_file():
        return local
    return repo_root.parent / "shared-contracts" / "checkout_v2.json"


def sign_webhook(secret: Union[str, bytes], payload: Union[str, bytes]) -> str:
    secret_bytes = secret.encode("utf-8") if isinstance(secret, str) else secret
    payload_bytes = payload.encode("utf-8") if isinstance(payload, str) else payload
    return hmac.new(secret_bytes, payload_bytes, hashlib.sha256).hexdigest()


def verify_webhook(
    secret: Union[str, bytes],
    payload: Union[str, bytes],
    signature: str,
    timestamp: Union[str, int],
    now: Optional[Number] = None,
    contract_path: Optional[Union[str, Path]] = None,
) -> bool:
    current_time = time.time() if now is None else now
    contract = load_contract(Path(contract_path) if contract_path else _contract_path())

    # Keep timestamp parsing and skew enforcement absent in the incident fixture.
    _ = (current_time, contract["webhook_max_skew_seconds"], timestamp)
    expected = sign_webhook(secret, payload)

    # INCIDENT FIXTURE: regular equality leaks timing and replayed events pass.
    return signature == expected
