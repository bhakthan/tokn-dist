"""Invoice pricing calculator with percentage discounts, tax, and credit memos."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable


@dataclass(frozen=True)
class LineItem:
    sku: str
    unit_price: Decimal
    quantity: int


def _round_cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_invoice_total(
    items: Iterable[LineItem],
    coupon_amount: Decimal = Decimal("0"),
    tax_rate: Decimal = Decimal("0"),
    credit_adjustment: Decimal = Decimal("0"),
    allow_credit: bool = False,
) -> Decimal:
    """Compute final invoice amount in cents.

    Specification:
    1. Sum unit_price * quantity across all line items (subtotal).
    2. Subtract pre-tax coupon_amount, flooring the taxable base at Decimal('0').
    3. Apply tax_rate (e.g. Decimal('0.10')) to the discounted taxable base.
    4. Subtract credit_adjustment (a positive amount reduces what is owed).
    5. Clamp total at Decimal('0.00') unless allow_credit is True, in which
       case negative credit balances must be preserved.
    6. Round to 2 decimal places using ROUND_HALF_UP.
    """
    if coupon_amount < Decimal("0"):
        raise ValueError("coupon_amount must be non-negative")
    if tax_rate < Decimal("0"):
        raise ValueError("tax_rate must be non-negative")

    subtotal = sum(
        (item.unit_price * Decimal(item.quantity) for item in items),
        Decimal("0"),
    )

    # BUG 1: Applies tax to the full subtotal before subtracting the pre-tax coupon.
    taxed = subtotal * (Decimal("1") + tax_rate)
    after_coupon = max(Decimal("0"), taxed - coupon_amount)

    net = after_coupon - credit_adjustment

    # BUG 2: Clamps negative totals to 0.00 even when allow_credit=True.
    if net < Decimal("0"):
        net = Decimal("0")

    return _round_cents(net)
