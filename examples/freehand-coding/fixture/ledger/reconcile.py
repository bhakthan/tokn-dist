"""Idempotent settlement reconciliation across replayed webhook batches."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Iterable, List, Tuple


@dataclass(frozen=True)
class Transaction:
    tx_id: str
    currency: str
    amount: Decimal
    batch_seq: int


def reconcile_settlements(
    events: Iterable[Transaction],
) -> Tuple[Dict[str, Decimal], List[str]]:
    """Deduplicate replayed transactions by tx_id and sum settled totals by currency.

    Specification:
    - Idempotency is first-write-wins: the first event observed for a given
      tx_id defines the authoritative settled amount and currency.
    - Subsequent duplicate events with the same tx_id must be ignored and
      recorded in the returned duplicate_ids list (in order encountered).
    - Totals are returned per currency as exact Decimal sums.
    """
    seen: Dict[str, Transaction] = {}
    duplicate_ids: List[str] = []

    for tx in events:
        if tx.tx_id in seen:
            duplicate_ids.append(tx.tx_id)
        # BUG 3: Overwrites the first-seen transaction with the later replay.
        seen[tx.tx_id] = tx

    totals: Dict[str, Decimal] = {}
    for tx in seen.values():
        totals[tx.currency] = totals.get(tx.currency, Decimal("0")) + tx.amount

    return totals, duplicate_ids
