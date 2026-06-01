#!/usr/bin/env python3
"""
cli.py — Command-line entry point for the Binance Futures Testnet trading bot.

Usage examples
--------------
# Market BUY
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit SELL
python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3500

# Stop-Market BUY (bonus order type)
python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 65000

Credentials are read from env vars BINANCE_API_KEY / BINANCE_API_SECRET,
or supplied via --api-key / --api-secret flags.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from decimal import Decimal

from bot import (
    BinanceFuturesClient,
    BinanceAPIError,
    BinanceNetworkError,
    place_order,
    validate_order_inputs,
    setup_logging,
    get_logger,
)

logger = get_logger("cli")

# ── ANSI colours (gracefully degraded on Windows) ────────────────────────────
try:
    import colorama
    colorama.init(autoreset=True)
    GREEN  = colorama.Fore.GREEN
    RED    = colorama.Fore.RED
    YELLOW = colorama.Fore.YELLOW
    CYAN   = colorama.Fore.CYAN
    BOLD   = colorama.Style.BRIGHT
    RESET  = colorama.Style.RESET_ALL
except ImportError:
    GREEN = RED = YELLOW = CYAN = BOLD = RESET = ""


# ── Formatting helpers ────────────────────────────────────────────────────────

def _hr(char: str = "─", width: int = 56) -> str:
    return char * width


def print_request_summary(validated: dict) -> None:
    print(f"\n{BOLD}{CYAN}{_hr('═')}")
    print(f"  ORDER REQUEST SUMMARY")
    print(f"{_hr('═')}{RESET}")
    fields = [
        ("Symbol",     validated["symbol"]),
        ("Side",       validated["side"]),
        ("Type",       validated["order_type"]),
        ("Quantity",   str(validated["quantity"])),
    ]
    if validated.get("price"):
        fields.append(("Price",      str(validated["price"])))
    if validated.get("stop_price"):
        fields.append(("Stop Price", str(validated["stop_price"])))

    for label, value in fields:
        print(f"  {BOLD}{label:<12}{RESET} {value}")
    print(f"{CYAN}{_hr()}{RESET}\n")


def print_order_response(result: dict) -> None:
    print(f"\n{BOLD}{GREEN}{_hr('═')}")
    print(f"  ORDER RESPONSE")
    print(f"{_hr('═')}{RESET}")

    avg = result.get("avg_price", "0")
    avg_display = avg if avg and avg != "0" else "N/A (open)"

    price = result.get("price", "0")
    price_display = price if price and price != "0" else "N/A"

    fields = [
        ("Order ID",     str(result.get("order_id", "N/A"))),
        ("Symbol",       str(result.get("symbol", "N/A"))),
        ("Status",       str(result.get("status", "N/A"))),
        ("Side",         str(result.get("side", "N/A"))),
        ("Type",         str(result.get("type", "N/A"))),
        ("Orig Qty",     str(result.get("orig_qty", "N/A"))),
        ("Executed Qty", str(result.get("executed_qty", "0"))),
        ("Avg Price",    avg_display),
        ("Limit Price",  price_display),
    ]
    if result.get("stop_price") and result["stop_price"] != "0":
        fields.append(("Stop Price", str(result["stop_price"])))
    if result.get("time_in_force"):
        fields.append(("Time In Force", str(result["time_in_force"])))

    for label, value in fields:
        print(f"  {BOLD}{label:<14}{RESET} {value}")

    print(f"{GREEN}{_hr()}{RESET}")
    print(f"\n  {BOLD}{GREEN}✓  Order placed successfully!{RESET}\n")


def print_error(message: str) -> None:
    print(f"\n  {BOLD}{RED}✗  {message}{RESET}\n", file=sys.stderr)


# ── Argument parser ───────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet trading bot — place MARKET / LIMIT / STOP_MARKET orders.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py --symbol BTCUSDT --side BUY  --type MARKET     --quantity 0.001
  python cli.py --symbol ETHUSDT --side SELL --type LIMIT       --quantity 0.1 --price 3500
  python cli.py --symbol BTCUSDT --side BUY  --type STOP_MARKET --quantity 0.001 --stop-price 65000
        """,
    )

    # ── Credentials (optional; env vars are preferred) ────────────────────
    creds = parser.add_argument_group("credentials (override env vars)")
    creds.add_argument("--api-key",    default=None, help="Binance API key    (default: $BINANCE_API_KEY)")
    creds.add_argument("--api-secret", default=None, help="Binance API secret (default: $BINANCE_API_SECRET)")

    # ── Order parameters ─────────────────────────────────────────────────
    order = parser.add_argument_group("order parameters")
    order.add_argument("--symbol",     required=True, help="Trading pair, e.g. BTCUSDT")
    order.add_argument("--side",       required=True, choices=["BUY", "SELL", "buy", "sell"], help="BUY or SELL")
    order.add_argument("--type",       required=True, dest="order_type",
                       choices=["MARKET", "LIMIT", "STOP_MARKET",
                                "market", "limit", "stop_market"],
                       help="Order type")
    order.add_argument("--quantity",   required=True, type=str, help="Order quantity")
    order.add_argument("--price",      default=None,  type=str, help="Limit price (LIMIT orders only)")
    order.add_argument("--stop-price", default=None,  type=str, dest="stop_price",
                       help="Stop trigger price (STOP_MARKET orders only)")

    # ── Misc ──────────────────────────────────────────────────────────────
    parser.add_argument("--tif",       default="GTC",
                        choices=["GTC", "IOC", "FOK"],
                        help="Time-in-force for LIMIT orders (default: GTC)")
    parser.add_argument("--json",      action="store_true", dest="output_json",
                        help="Print the raw API response as JSON and exit")
    parser.add_argument("--dry-run",   action="store_true",
                        help="Validate inputs and print request summary without placing the order")
    parser.add_argument("--log-level", default="DEBUG",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        help="Log file verbosity (default: DEBUG)")

    return parser


# ── Main ──────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    setup_logging(args.log_level)
    logger.info("CLI invoked | args=%s", vars(args))

    # ── Resolve credentials (not needed for --dry-run) ────────────────────
    api_key    = args.api_key    or os.environ.get("BINANCE_API_KEY",    "")
    api_secret = args.api_secret or os.environ.get("BINANCE_API_SECRET", "")

    # ── Validate inputs ────────────────────────────────────────────────────
    try:
        validated = validate_order_inputs(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        print_error(f"Validation error: {exc}")
        logger.error("Validation failed | %s", exc)
        return 1

    logger.info("Validation passed | validated=%s", validated)
    print_request_summary(validated)

    # ── Dry run ────────────────────────────────────────────────────────────
    if args.dry_run:
        print(f"  {BOLD}{YELLOW}⚑  Dry run — no order was placed.{RESET}\n")
        logger.info("Dry run; exiting without placing order.")
        return 0

    # ── Credentials are required beyond this point ─────────────────────────
    if not api_key or not api_secret:
        print_error(
            "API credentials not found.\n"
            "  Set env vars BINANCE_API_KEY and BINANCE_API_SECRET,\n"
            "  or pass --api-key and --api-secret."
        )
        logger.error("Missing API credentials.")
        return 1

    # ── Build client ───────────────────────────────────────────────────────
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except Exception as exc:
        print_error(f"Failed to initialise client: {exc}")
        logger.error("Client init failed | %s", exc)
        return 1

    # ── Place order ────────────────────────────────────────────────────────
    try:
        result = place_order(
            client=client,
            symbol=validated["symbol"],
            side=validated["side"],
            order_type=validated["order_type"],
            quantity=validated["quantity"],
            price=validated.get("price"),
            stop_price=validated.get("stop_price"),
            time_in_force=args.tif,
        )
    except BinanceAPIError as exc:
        print_error(f"API error [{exc.code}]: {exc.message}")
        logger.error("Order failed (API) | code=%s msg=%s", exc.code, exc.message)
        return 1
    except BinanceNetworkError as exc:
        print_error(f"Network error: {exc}")
        logger.error("Order failed (network) | %s", exc)
        return 1
    except Exception as exc:
        print_error(f"Unexpected error: {exc}")
        logger.exception("Order failed (unexpected) | %s", exc)
        return 1

    # ── Output ─────────────────────────────────────────────────────────────
    if args.output_json:
        print(json.dumps(result["raw"], indent=2))
    else:
        print_order_response(result)

    return 0


if __name__ == "__main__":
    sys.exit(main())
