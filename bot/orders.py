"""
Order placement logic.

Translates validated user inputs into Binance API parameters,
calls the client, logs every step, and returns a structured result.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from .precision import apply_precision, reduce_precision
from .logging_config import get_logger

logger = get_logger("orders")

# Default time-in-force for LIMIT orders
DEFAULT_TIF = "GTC"  # Good Till Cancelled


def _fmt_decimal(value: Optional[Decimal]) -> Optional[str]:
    """Format Decimal for the API — no trailing zeros, no scientific notation."""
    if value is None:
        return None
    # Normalise removes trailing zeros; to_eng_string avoids 1E+2 style
    return format(value.normalize(), "f")


def _build_payload(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal],
    stop_price: Optional[Decimal],
    time_in_force: str,
    filters: dict,
) -> dict:
    """Build API payload from validated values and symbol filters."""
    q_qty, q_price, q_stop = apply_precision(filters, quantity, price, stop_price)

    params: dict = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": _fmt_decimal(q_qty),
    }

    if order_type == "LIMIT":
        params["price"] = _fmt_decimal(q_price)
        params["timeInForce"] = time_in_force
    elif order_type == "STOP_MARKET":
        params["stopPrice"] = _fmt_decimal(q_stop)

    return params


def _reduce_payload_precision(params: dict) -> dict:
    """Reduce precision one step further for retrying Binance -1111 errors."""
    next_params = dict(params)

    quantity = next_params.get("quantity")
    reduced_quantity = reduce_precision(Decimal(str(quantity))) if quantity is not None else None
    if reduced_quantity is not None:
        next_params["quantity"] = _fmt_decimal(reduced_quantity)

    for key in ("price", "stopPrice"):
        value = next_params.get(key)
        if value is None:
            continue
        reduced = reduce_precision(Decimal(str(value)))
        if reduced is not None:
            next_params[key] = _fmt_decimal(reduced)

    return next_params


def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: str = DEFAULT_TIF,
) -> dict:
    """
    Build the order payload and submit it.

    Parameters
    ----------
    client       : Authenticated BinanceFuturesClient instance.
    symbol       : e.g. 'BTCUSDT'
    side         : 'BUY' | 'SELL'
    order_type   : 'MARKET' | 'LIMIT' | 'STOP_MARKET'
    quantity     : Order quantity (Decimal).
    price        : Limit price (Decimal, LIMIT only).
    stop_price   : Trigger price (Decimal, STOP_MARKET only).
    time_in_force: 'GTC' | 'IOC' | 'FOK' (LIMIT only).

    Returns
    -------
    dict with keys: order_id, symbol, status, side, type,
                    orig_qty, executed_qty, avg_price, raw
    """
    # ── Apply symbol precision (LOT_SIZE / PRICE_FILTER) ───────────────────
    try:
        filters = client.get_symbol_filters(symbol)
    except Exception:
        # If we cannot fetch filters, fall back to sending raw values —
        # the upstream validation still prevents obviously bad inputs.
        filters = {}

    params = _build_payload(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=time_in_force,
        filters=filters,
    )

    # ── Log request summary ────────────────────────────────────────────────
    logger.info(
        "Placing order | symbol=%s side=%s type=%s qty=%s%s%s",
        symbol,
        side,
        order_type,
        _fmt_decimal(quantity),
        f" price={_fmt_decimal(price)}" if price else "",
        f" stopPrice={_fmt_decimal(stop_price)}" if stop_price else "",
    )
    logger.debug("Order request params: %s", params)

    # ── Submit ─────────────────────────────────────────────────────────────
    try:
        raw = client.place_order(**params)
    except BinanceAPIError as exc:
        if exc.code == -1111:
            logger.warning(
                "Precision error detected; retrying with reduced precision | message=%s",
                exc.message,
            )
            retry_params = _reduce_payload_precision(params)
            if retry_params != params:
                logger.debug("Retrying order request params: %s", retry_params)
                try:
                    raw = client.place_order(**retry_params)
                    params = retry_params
                except BinanceAPIError as retry_exc:
                    logger.error(
                        "API error placing order after precision retry | code=%s message=%s",
                        retry_exc.code,
                        retry_exc.message,
                    )
                    raise
            else:
                logger.error(
                    "Precision retry not possible; values could not be reduced further"
                )
                raise
        else:
            logger.error(
                "API error placing order | code=%s message=%s", exc.code, exc.message
            )
            raise
    except BinanceNetworkError as exc:
        logger.error("Network error placing order | %s", exc)
        raise
    except Exception as exc:
        logger.exception("Unexpected error placing order | %s", exc)
        raise

    # ── Log response ───────────────────────────────────────────────────────
    logger.debug("Order raw response: %s", raw)
    logger.info(
        "Order placed  | orderId=%s status=%s executedQty=%s avgPrice=%s",
        raw.get("orderId"),
        raw.get("status"),
        raw.get("executedQty", "0"),
        raw.get("avgPrice", "N/A"),
    )

    # ── Normalise return value ─────────────────────────────────────────────
    return {
        "order_id": raw.get("orderId"),
        "symbol": raw.get("symbol"),
        "status": raw.get("status"),
        "side": raw.get("side"),
        "type": raw.get("type"),
        "orig_qty": raw.get("origQty"),
        "executed_qty": raw.get("executedQty", "0"),
        "avg_price": raw.get("avgPrice", "0"),
        "price": raw.get("price", "0"),
        "stop_price": raw.get("stopPrice", "0"),
        "time_in_force": raw.get("timeInForce"),
        "raw": raw,
    }
