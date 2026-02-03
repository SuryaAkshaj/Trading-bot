"""
client.py
---------
Low-level HTTP client for the Binance Futures Testnet (USDT-M) REST API.

Responsibilities
  • HMAC-SHA256 request signing
  • Retry with exponential back-off on transient (5xx / 429) errors
  • Structured logging of every outgoing request & incoming response
  • Surface Binance error payloads as a typed exception

Nothing in this module knows about order semantics — it simply sends
signed requests and returns parsed JSON.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
TESTNET_BASE_URL = "https://testnet.binancefuture.com"

# Retry policy: 3 retries on 500/502/503/504/429, back-off factor 1 s
_RETRY = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET", "POST"],
    raise_on_status=False,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------
class BinanceAPIError(Exception):
    """Wraps a non-OK response from the Binance API."""

    def __init__(self, code: int, msg: str, raw: dict[str, Any]) -> None:
        self.code = code          # Binance error code  (e.g. -1102)
        self.msg  = msg           # Binance error message
        self.raw  = raw           # full response body
        super().__init__(f"Binance [{code}]: {msg}")


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------
class BinanceFuturesClient:
    """
    Stateless HMAC-signed client.  Instantiate once; reuse freely.

    Parameters
    ----------
    api_key   : str   – from Binance Testnet account settings
    secret_key: str   – from Binance Testnet account settings
    base_url  : str   – override for unit-testing (default: testnet)
    """

    def __init__(
        self,
        api_key: str,
        secret_key: str,
        base_url: str = TESTNET_BASE_URL,
    ) -> None:
        self.api_key    = api_key
        self._secret    = secret_key
        self.base_url   = base_url.rstrip("/")

        # Pre-mount retry adapter on both http & https
        self._session   = requests.Session()
        self._session.mount("https://", HTTPAdapter(max_retries=_RETRY))
        self._session.mount("http://",  HTTPAdapter(max_retries=_RETRY))

        logger.info("BinanceFuturesClient initialised → base_url=%s", self.base_url)

    # ── signing helpers ────────────────────────────────────────────────
    @staticmethod
    def _timestamp() -> str:
        return str(int(time.time() * 1000))

    def _sign(self, params: dict[str, Any]) -> str:
        """Return HMAC-SHA256 hex-digest of the query string."""
        payload = urlencode(params, doseq=True)
        return hmac.new(
            self._secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    # ── low-level request ──────────────────────────────────────────────
    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        sign: bool = False,
    ) -> dict[str, Any]:
        """
        Fire a single HTTP request, log it, handle errors, return JSON.

        Parameters
        ----------
        method   : "GET" | "POST"
        endpoint : e.g. "/fapi/v1/order"
        params   : query-string parameters
        sign     : whether to append timestamp + signature
        """
        params = params or {}

        if sign:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        url     = f"{self.base_url}{endpoint}"
        headers = {"X-MBX-APIKEY": self.api_key}

        logger.debug(
            "→ %s %s  params=%s",
            method.upper(),
            endpoint,
            {k: v for k, v in params.items() if k != "signature"},  # hide sig in logs
        )

        try:
            resp = self._session.request(
                method, url, params=params, headers=headers, timeout=10
            )
        except requests.exceptions.RequestException as exc:
            logger.error("Network failure on %s %s: %s", method, endpoint, exc)
            raise  # let caller handle

        logger.debug("← HTTP %d  body=%s", resp.status_code, resp.text[:500])

        # ── parse JSON ─────────────────────────────────────────────────
        try:
            body: dict[str, Any] = resp.json()
        except ValueError:
            logger.error("Non-JSON response: %s", resp.text[:500])
            raise BinanceAPIError(-1, "Non-JSON response from Binance", {"raw": resp.text})

        # ── surface Binance-level errors ───────────────────────────────
        if resp.status_code != 200 or "code" in body:
            code = body.get("code", resp.status_code)
            msg  = body.get("msg", resp.reason)
            logger.error("Binance API error code=%s msg=%s", code, msg)
            raise BinanceAPIError(code, msg, body)

        logger.info("← %s %s  OK", method.upper(), endpoint)
        return body

    # ── public API surface ─────────────────────────────────────────────
    def new_order(self, **params: Any) -> dict[str, Any]:
        """POST /fapi/v1/order  (signed)"""
        return self._request("POST", "/fapi/v1/order", params=params, sign=True)

    def get_order(self, symbol: str, order_id: int) -> dict[str, Any]:
        """GET /fapi/v1/order  (signed)"""
        return self._request(
            "GET", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            sign=True,
        )

    def get_account(self) -> dict[str, Any]:
        """GET /fapi/v1/account  (signed) – useful for balance checks."""
        return self._request("GET", "/fapi/v1/account", sign=True)

    def ping(self) -> dict[str, Any]:
        """GET /fapi/v1/ping  – no signing needed."""
        return self._request("GET", "/fapi/v1/ping")

    def get_exchange_info(self, symbol: str | None = None) -> dict[str, Any]:
        """GET /fapi/v1/exchangeInfo  – symbol filter optional."""
        params = {"symbol": symbol} if symbol else {}
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params)
