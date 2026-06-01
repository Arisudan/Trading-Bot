"""
Validation helpers for CLI inputs before any API call is made.
Raises ValueError with a human-readable message on bad input.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Rough sanity caps — not exchange limits, just guards against typos
MAX_QUANTITY = Decimal("1_000_000")
MAX_PRICE = Decimal("10_000_000")
MIN_POSITIVE = Decimal("0.000001")


def validate_symbol(symbol: str) -> str:
    """Uppercase and basic format check for a trading symbol."""
    symbol = symbol.strip().upper()
    if not symbol.isalnum():
        raise ValueError(
            f"Invalid symbol '{symbol}'. Must contain only letters and digits (e.g. BTCUSDT)."
        )
    if len(symbol) < 3 or len(symbol) > 20:
        raise ValueError(
            f"Symbol '{symbol}' length is unusual ({len(symbol)} chars). "
            "Expected something like 'BTCUSDT'."
        )
    return symbol


def validate_side(side: str) -> str:
    """Ensure side is BUY or SELL (case-insensitive)."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Ensure order type is one of the supported types (case-insensitive)."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float | Decimal) -> Decimal:
    """Parse and range-check the order quantity."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Invalid quantity '{quantity}'. Must be a positive number.")

    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {qty}.")
    if qty < MIN_POSITIVE:
        raise ValueError(f"Quantity {qty} is too small (minimum {MIN_POSITIVE}).")
    if qty > MAX_QUANTITY:
        raise ValueError(f"Quantity {qty} exceeds sanity limit of {MAX_QUANTITY}.")
    return qty


def validate_price(price: str | float | Decimal | None) -> Optional[Decimal]:
    """Parse and range-check price. Returns None when price is None/empty."""
    if price is None or str(price).strip() == "":
        return None

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Invalid price '{price}'. Must be a positive number.")

    if p <= 0:
        raise ValueError(f"Price must be greater than zero, got {p}.")
    if p < MIN_POSITIVE:
        raise ValueError(f"Price {p} is too small (minimum {MIN_POSITIVE}).")
    if p > MAX_PRICE:
        raise ValueError(f"Price {p} exceeds sanity limit of {MAX_PRICE}.")
    return p


def validate_order_inputs(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: str | float | Decimal | None = None,
    stop_price: str | float | Decimal | None = None,
) -> dict:
    """
    Run all validations and return a clean dict of validated values.
    Raises ValueError on the first problem found.
    """
    v_symbol = validate_symbol(symbol)
    v_side = validate_side(side)
    v_type = validate_order_type(order_type)
    v_qty = validate_quantity(quantity)
    v_price = validate_price(price)
    v_stop = validate_price(stop_price)

    # Cross-field rules
    if v_type == "LIMIT" and v_price is None:
        raise ValueError("A price is required for LIMIT orders.")

    if v_type == "MARKET" and v_price is not None:
        raise ValueError("Price must not be set for MARKET orders.")

    if v_type == "STOP_MARKET" and v_stop is None:
        raise ValueError("A stop_price is required for STOP_MARKET orders.")

    return {
        "symbol": v_symbol,
        "side": v_side,
        "order_type": v_type,
        "quantity": v_qty,
        "price": v_price,
        "stop_price": v_stop,
    }
