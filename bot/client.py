"""
Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamping
  - HTTP GET / POST with full request/response logging
  - Structured exception hierarchy
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

# ── Public constants ────────────────────────────────────────────────────────
TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds


# ── Exceptions ───────────────────────────────────────────────────────────────
class BinanceClientError(Exception):
    """Base class for all client-layer errors."""


class BinanceAPIError(BinanceClientError):
    """Raised when Binance returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str, http_status: int | None = None):
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API error {code}: {message}")


class BinanceNetworkError(BinanceClientError):
    """Raised on connection / timeout failures."""


# ── Client ───────────────────────────────────────────────────────────────────
class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API.

    Parameters
    ----------
    api_key:    Your Binance Testnet API key.
    api_secret: Your Binance Testnet API secret.
    base_url:   Override for non-testnet environments (default: testnet).
    timeout:    HTTP timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        if not api_key or not api_secret:
            raise BinanceClientError("api_key and api_secret must not be empty.")

        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )

        logger.debug(
            "BinanceFuturesClient initialised | base_url=%s", self._base_url
        )
        # Cache exchange info per instance to avoid repeated network calls
        self._exchange_info_cache: dict[str, dict] = {}

    # ── Signing helpers ───────────────────────────────────────────────────

    @staticmethod
    def _timestamp_ms() -> int:
        return int(time.time() * 1000)

    def _sign(self, params: dict) -> str:
        """Return HMAC-SHA256 hex signature of the query string."""
        query = urlencode(params)
        return hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()  # type: ignore[attr-defined]

    def _build_signed_params(self, params: dict) -> dict:
        """Inject timestamp and append signature."""
        params = {k: v for k, v in params.items() if v is not None}
        params["timestamp"] = self._timestamp_ms()
        params["signature"] = self._sign(params)
        return params

    # ── HTTP helpers ──────────────────────────────────────────────────────

    def _get(self, path: str, params: dict | None = None) -> Any:
        """Signed GET request."""
        signed = self._build_signed_params(params or {})
        url = f"{self._base_url}{path}"
        logger.debug("GET %s | params=%s", url, self._redact(signed))
        try:
            resp = self._session.get(url, params=signed, timeout=self._timeout)
        except requests.RequestException as exc:
            raise BinanceNetworkError(f"Network error on GET {path}: {exc}") from exc
        return self._handle_response(resp)

    def _post(self, path: str, params: dict | None = None) -> Any:
        """Signed POST request (params sent in body)."""
        signed = self._build_signed_params(params or {})
        url = f"{self._base_url}{path}"
        logger.debug("POST %s | body=%s", url, self._redact(signed))
        try:
            resp = self._session.post(url, data=signed, timeout=self._timeout)
        except requests.RequestException as exc:
            raise BinanceNetworkError(f"Network error on POST {path}: {exc}") from exc
        return self._handle_response(resp)

    @staticmethod
    def _handle_response(resp: requests.Response) -> Any:
        """Parse JSON and raise on Binance API errors."""
        logger.debug(
            "Response HTTP %s | body=%.500s", resp.status_code, resp.text
        )
        try:
            data = resp.json()
        except ValueError:
            if not resp.ok:
                raise BinanceAPIError(
                    code=resp.status_code,
                    message=resp.text[:200],
                    http_status=resp.status_code,
                )
            raise BinanceClientError(f"Non-JSON response: {resp.text[:200]}")

        # Binance error payload: {"code": -XXXX, "msg": "..."}
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            raise BinanceAPIError(
                code=data.get("code", -1),
                message=data.get("msg", "Unknown error"),
                http_status=resp.status_code,
            )

        if not resp.ok:
            raise BinanceAPIError(
                code=resp.status_code,
                message=resp.text[:200],
                http_status=resp.status_code,
            )

        return data

    @staticmethod
    def _redact(params: dict) -> dict:
        """Hide signature from logs (keep everything else)."""
        return {k: ("***" if k == "signature" else v) for k, v in params.items()}

    # ── Public API ────────────────────────────────────────────────────────

    def get_server_time(self) -> int:
        """Returns Binance server time in milliseconds (also tests connectivity)."""
        data = self._get("/fapi/v1/time", {})
        return data["serverTime"]

    def get_exchange_info(self) -> dict:
        """Returns exchange info (symbols, filters, etc.)."""
        return self._get("/fapi/v1/exchangeInfo", {})

    def get_symbol_filters(self, symbol: str) -> dict:
        """Return a mapping of filterType -> filter dict for the given symbol.

        Caches the exchange info on first call.
        """
        symbol = symbol.strip().upper()
        if symbol in self._exchange_info_cache:
            return self._exchange_info_cache[symbol]

        info = self.get_exchange_info()
        # exchangeInfo has 'symbols' list
        for s in info.get("symbols", []):
            if s.get("symbol") == symbol:
                filters = {f.get("filterType"): f for f in s.get("filters", [])}
                self._exchange_info_cache[symbol] = filters
                return filters

        raise BinanceClientError(f"Symbol not found in exchangeInfo: {symbol}")

    def get_account(self) -> dict:
        """Returns account information including balances."""
        return self._get("/fapi/v2/account", {})

    def place_order(self, **kwargs) -> dict:
        """
        Place an order on Binance Futures.

        Expected kwargs (validated upstream):
          symbol, side, type, quantity, price, stopPrice, timeInForce, etc.
        """
        return self._post("/fapi/v1/order", kwargs)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Query a specific order by ID."""
        return self._get("/fapi/v1/order", {"symbol": symbol, "orderId": order_id})
