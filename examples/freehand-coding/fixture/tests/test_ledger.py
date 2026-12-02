"""Unit tests for the synthetic ledger package.

Includes a verbose replay audit test (>14 KiB stdout when failing) so FreeHand's
>12 KiB redacted spill log and transcript.json summarization flow are exercised
naturally on a realistic coding task.
"""

from decimal import Decimal
import unittest

from ledger import LineItem, Transaction, calculate_invoice_total, reconcile_settlements


class PricingTests(unittest.TestCase):
    def test_coupon_applied_before_tax(self) -> None:
        # Subtotal = 100.00, pre-tax coupon = 20.00 -> taxable base = 80.00
        # 10% tax on 80.00 = 8.00 -> total = 88.00 (buggy post-tax coupon gives 90.00).
        items = [LineItem("SKU-A", Decimal("25.00"), 4)]
        total = calculate_invoice_total(
            items,
            coupon_amount=Decimal("20.00"),
            tax_rate=Decimal("0.10"),
        )
        self.assertEqual(total, Decimal("88.00"))

    def test_coupon_larger_than_subtotal_has_zero_tax(self) -> None:
        items = [LineItem("SKU-B", Decimal("15.00"), 1)]
        total = calculate_invoice_total(
            items,
            coupon_amount=Decimal("25.00"),
            tax_rate=Decimal("0.10"),
        )
        self.assertEqual(total, Decimal("0.00"))

    def test_credit_balance_preserved_when_allowed(self) -> None:
        items = [LineItem("SKU-C", Decimal("25.00"), 1)]
        total = calculate_invoice_total(
            items,
            credit_adjustment=Decimal("40.00"),
            allow_credit=True,
        )
        self.assertEqual(total, Decimal("-15.00"))

    def test_credit_balance_clamped_by_default(self) -> None:
        items = [LineItem("SKU-C", Decimal("25.00"), 1)]
        total = calculate_invoice_total(
            items,
            credit_adjustment=Decimal("40.00"),
            allow_credit=False,
        )
        self.assertEqual(total, Decimal("0.00"))


class ReconcileTests(unittest.TestCase):
    def test_first_write_wins_with_verbose_replay_audit(self) -> None:
        events = []
        # Generate 220 synthetic settlement events + duplicate replays so verbose
        # failure diagnostics exceed FreeHand's 12 KiB inline threshold and spill
        # cleanly into .nospace/freehand/<session>/logs/.
        for i in range(220):
            events.append(
                Transaction(
                    tx_id=f"TX-{i:04d}",
                    currency="USD" if i % 2 == 0 else "EUR",
                    amount=Decimal("10.00"),
                    batch_seq=1,
                )
            )
        # Replayed webhook carries a stale/mutated amount for TX-0000 and TX-0001.
        events.append(Transaction("TX-0000", "USD", Decimal("999.99"), batch_seq=2))
        events.append(Transaction("TX-0001", "EUR", Decimal("888.88"), batch_seq=2))

        totals, dups = reconcile_settlements(events)

        if totals.get("USD") != Decimal("1100.00") or totals.get("EUR") != Decimal("1100.00"):
            trace_lines = [
                f"[replay-audit] batch={tx.batch_seq} tx={tx.tx_id} ccy={tx.currency} amt={tx.amount} status=processed"
                for tx in events
            ]
            # Emit full audit trace (>18 KiB) before failing so the operator/agent
            # sees FreeHand's redacted spill log in action.
            print("\n".join(trace_lines))

        self.assertEqual(dups, ["TX-0000", "TX-0001"])
        self.assertEqual(totals["USD"], Decimal("1100.00"))
        self.assertEqual(totals["EUR"], Decimal("1100.00"))


if __name__ == "__main__":
    unittest.main()
