"""Precision helpers for Binance symbol filters.

Provides functions to quantize quantities and prices according to
`LOT_SIZE` and `PRICE_FILTER` values returned by Binance `exchangeInfo`.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_DOWN
from typing import Optional


def _quantize_by_step(value: Decimal, step: str) -> Decimal:
    """Quantize a Decimal `value` down to the given `step` string."""
    step_d = Decimal(str(step))
    # Use ROUND_DOWN to avoid exceeding allowed precision
    return value.quantize(step_d, rounding=ROUND_DOWN)


def apply_precision(
    filters: dict,
    quantity: Optional[Decimal] = None,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
) -> tuple[Optional[Decimal], Optional[Decimal], Optional[Decimal]]:
    """Return quantized (quantity, price, stop_price) according to filters.

    `filters` is expected to be a mapping where keys are filter types
    like `LOT_SIZE` and `PRICE_FILTER` and values are the filter dicts.
    """
    q = quantity
    p = price
    s = stop_price

    lot = filters.get("LOT_SIZE") or {}
    price_f = filters.get("PRICE_FILTER") or {}

    if q is not None and "stepSize" in lot:
        q = _quantize_by_step(q, lot["stepSize"])

    if p is not None and "tickSize" in price_f:
        p = _quantize_by_step(p, price_f["tickSize"])

    if s is not None and "tickSize" in price_f:
        s = _quantize_by_step(s, price_f["tickSize"])

    return q, p, s


def reduce_precision(value: Optional[Decimal]) -> Optional[Decimal]:
    """Reduce precision by one extra decimal place, keeping ROUND_DOWN semantics.

    Returns None unchanged. If reduction would round to zero, returns None so
    the caller can stop retrying that field.
    """
    if value is None:
        return None

    exponent = value.as_tuple().exponent
    # Already an integer-like Decimal; there is no more fractional precision to trim.
    if exponent >= 0:
        return None

    # Move one decimal place to the left (e.g. 0.123 -> 0.12, 3500.12 -> 3500.1)
    next_exponent = exponent + 1
    reduced = value.quantize(Decimal((0, (1,), next_exponent)), rounding=ROUND_DOWN)
    if reduced == 0:
        return None
    return reduced
