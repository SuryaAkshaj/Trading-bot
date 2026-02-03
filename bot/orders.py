"""
orders.py
---------
Business logic for placing orders on Binance Futures (USDT-M).

This module sits between the validated CLI input and the raw HTTP client.
It is responsible for:
  • Mapping our internal order dict → Binance API parameter names
  • Choosing the correct timeInForce / stopPrice where needed
  • Logging the request summary and the parsed response
  • Re-raising client errors with context

Supported order types
  MARKET      – no price required
  LIMIT       – price required, GTC by default
  STOP_LIMIT  – price *and* stopPrice required  (bonus feature)
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from .client import BinanceFuturesClient, BinanceAPIError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Order-placement facade
# ---------------------------------------------------------------------------
class OrderManager:
    """
    High-level order manager.  Wrap a BinanceFuturesClient and expose
    a single ``place_order`` method that the CLI calls.
    """

    def __init__(self, client: BinanceFuturesClient) -> None:
        self.client = client

    # ── internal builders ──────────────────────────────────────────────
    @staticmethod
    def _build_market(symbol: str, side: str, quantity: Decimal) -> dict[str, Any]:
        return {
            "symbol":   symbol,
            "side":     side,
            "type":     "MARKET",
            "quantity": str(quantity),
        }

    @staticmethod
    def _build_limit(
        symbol: str, side: str, quantity: Decimal, price: Decimal
    ) -> dict[str, Any]:
        return {
            "symbol":      symbol,
            "side":        side,
            "type":        "LIMIT",
            "quantity":    str(quantity),
            "price":       str(price),
            "timeInForce": "GTC",          # Good Till Cancelled
        }

    @staticmethod
    def _build_stop_limit(
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        stop_price: Decimal,
    ) -> dict[str, Any]:
        return {
            "symbol":      symbol,
            "side":        side,
            "type":        "STOP",
            "quantity":    str(quantity),
            "price":       str(price),
            "stopPrice":   str(stop_price),
            "timeInForce": "GTC",
        }

    # ── public ─────────────────────────────────────────────────────────
    def place_order(self, order_params: dict[str, Any]) -> dict[str, Any]:
        """
        Parameters
        ----------
        order_params : dict produced by ``validators.validate_all``
            Keys: symbol, side, order_type, quantity, price, stop_price

        Returns
        -------
        dict   – raw JSON response from Binance (already logged)

        Raises
        ------
        BinanceAPIError   – API-level problem
        requests.RequestException – network problem
        ValueError        – unexpected order_type (should not happen
                            if validators ran first)
        """
        symbol     = order_params["symbol"]
        side       = order_params["side"]
        order_type = order_params["order_type"]
        quantity   = order_params["quantity"]
        price      = order_params.get("price")
        stop_price = order_params.get("stop_price")

        # ── build payload ──────────────────────────────────────────────
        if order_type == "MARKET":
            payload = self._build_market(symbol, side, quantity)
        elif order_type == "LIMIT":
            payload = self._build_limit(symbol, side, quantity, price)
        elif order_type == "STOP_LIMIT":
            payload = self._build_stop_limit(symbol, side, quantity, price, stop_price)
        else:
            raise ValueError(f"Unsupported order_type: {order_type}")

        # ── log request summary ────────────────────────────────────────
        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s stopPrice=%s",
            side, order_type, symbol, quantity, price, stop_price,
        )
        logger.debug("Binance API payload → %s", payload)

        # ── fire ───────────────────────────────────────────────────────
        try:
            response = self.client.new_order(**payload)
        except BinanceAPIError as exc:
            logger.error(
                "Order FAILED | symbol=%s side=%s type=%s | Binance error: %s",
                symbol, side, order_type, exc,
            )
            raise
        except Exception as exc:
            logger.error(
                "Order FAILED | symbol=%s side=%s type=%s | Unexpected: %s",
                symbol, side, order_type, exc,
            )
            raise

        # ── log response summary ───────────────────────────────────────
        logger.info(
            "Order SUCCESS | orderId=%s status=%s executedQty=%s avgPrice=%s",
            response.get("orderId"),
            response.get("status"),
            response.get("executedQty"),
            response.get("avgPrice"),
        )
        logger.debug("Full Binance response → %s", response)

        return response
