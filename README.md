# Binance Futures Testnet Trading Bot

A Python CLI application that places **MARKET**, **LIMIT**, and **STOP_MARKET** orders on the Binance USDT-M Futures Testnet, with structured logging, input validation, and clean separation of concerns.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── __main__.py          # Module entry point
│   ├── client.py            # Binance REST client (HMAC signing, HTTP, error handling)
│   ├── orders.py            # Order placement logic
│   ├── validators.py        # Input validation (all cross-field rules here)
│   └── logging_config.py   # Rotating file + console logging setup
├── cli.py                   # CLI entry point (argparse)
├── pyproject.toml           # Installable package metadata / console script
├── tests/                   # Unit tests for CLI, client, validators, orders
├── logs/
│   └── trading_bot.log      # Auto-created on first run
├── README.md
└── requirements.txt
```

**Layer separation**
| Layer | File | Responsibility |
|---|---|---|
| CLI | `cli.py` | Argument parsing, credential resolution, user-facing output |
| Business logic | `bot/orders.py` | Build API params, call client, normalise response |
| Validation | `bot/validators.py` | All input validation; raises `ValueError` with clear messages |
| API client | `bot/client.py` | HMAC signing, HTTP, JSON parsing, API error mapping |
| Logging | `bot/logging_config.py` | One-time setup; console INFO+, file DEBUG+ (rotating) |

---

## Setup

### 1. Get Testnet Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account.
3. Go to **API Key** → generate a new key pair.
4. Copy the **API Key** and **Secret Key** — the secret is shown only once.

### 2. Install Dependencies

```bash
# Python 3.8+ required
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

You can also install the project in editable mode and use the console script:

```bash
pip install -e .
```

### 3. Set Credentials

**Recommended — environment variables:**
```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

**Alternative — inline flags (avoid for secrets in shared environments):**
```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET ...
```

### Run With the Virtual Environment

```bash
.\.venv\Scripts\python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run
.\.venv\Scripts\python -m bot --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run
trading-bot --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run
```

---

## How to Run

### Market Order — BUY
```bash
python cli.py \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.001
```

### Limit Order — SELL
```bash
python cli.py \
  --symbol ETHUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.1 \
  --price 3500
```

### Stop-Market Order — BUY (bonus order type)
Triggers a market order when the price reaches the stop price.
```bash
python cli.py \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP_MARKET \
  --quantity 0.001 \
  --stop-price 65000
```

### Dry Run (validate inputs only, no order placed)
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run
```

### Raw JSON output
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --json
```

---

## All CLI Options

```
--symbol        Trading pair, e.g. BTCUSDT           (required)
--side          BUY or SELL                           (required)
--type          MARKET | LIMIT | STOP_MARKET          (required)
--quantity      Order quantity                        (required)
--price         Limit price — required for LIMIT
--stop-price    Trigger price — required for STOP_MARKET
--tif           Time-in-force: GTC | IOC | FOK        (default: GTC)
--dry-run       Validate and print summary; don't place order
--json          Print raw API response as JSON
--log-level     DEBUG | INFO | WARNING | ERROR         (default: DEBUG)
--api-key       Override $BINANCE_API_KEY
--api-secret    Override $BINANCE_API_SECRET
```

---

## Logging

Logs are written to `logs/trading_bot.log` automatically on first run.

| Destination | Level | What's logged |
|---|---|---|
| Console (stdout) | INFO+ | Order summaries, success/failure |
| Log file | DEBUG+ | Full request params, raw API responses (signature redacted), errors |

The log file rotates at **5 MB**, keeping 3 backups (`trading_bot.log.1`, `.2`, `.3`).

**Signatures are never logged in plaintext** — the `signature` field is replaced with `***` in all debug output.

Sample log snippet:
```
2025-06-10 14:22:03  INFO      [trading_bot.orders]  Placing order | symbol=BTCUSDT side=BUY type=MARKET qty=0.001
2025-06-10 14:22:04  INFO      [trading_bot.orders]  Order placed  | orderId=4159968628 status=FILLED executedQty=0.001 avgPrice=67432.10
```

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing credentials | Prints instructions; exits with code 1 |
| Invalid symbol / side / type | `ValueError` from validators; clear message printed |
| Price missing for LIMIT | Caught at validation layer before any HTTP call |
| Binance API error (e.g. -1121 Invalid symbol) | `BinanceAPIError` with code + message printed |
| Network timeout / connection refused | `BinanceNetworkError` with message printed |
| Unexpected exception | Logged with full traceback to file; clean message to console |

All errors exit with code `1`; success exits with code `0`.

---

## Bonus Features Implemented

- **STOP_MARKET order type** — triggers a market order when price hits `--stop-price`
- **`--dry-run` flag** — validates all inputs and shows the request summary without placing the order
- **`--json` flag** — prints the raw Binance API response as formatted JSON (useful for scripting)
- **Coloured terminal output** via `colorama` (gracefully degrades if not installed)
- **Decimal arithmetic** throughout — no floating-point rounding errors on prices/quantities

---

## Assumptions

1. **Testnet only** — the base URL is hardcoded to `https://testnet.binancefuture.com`. To use mainnet, set `TESTNET_BASE_URL` in `bot/client.py` or pass `base_url` to `BinanceFuturesClient`.
2. **USDT-M Futures** — all orders target the `/fapi/v1/order` endpoint (linear/USDT-margined contracts).
3. **`positionSide` defaults to `BOTH`** — hedge mode is not enabled; this matches the default testnet account setting.
4. **Quantity precision** — the bot does not auto-round to the symbol's `LOT_SIZE` filter. If Binance rejects your quantity with error `-1111`, reduce precision (e.g. `0.001` instead of `0.0013`).
5. **`colorama` is optional** — the bot works without it; you just won't see coloured output.
