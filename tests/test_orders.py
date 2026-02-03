"""
tests/test_orders.py
--------------------
Unit tests for bot.orders.OrderManager  (client is mocked – no network).
Run with:   python -m pytest tests/ -v
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from bot.client import BinanceAPIError
from bot.orders import OrderManager


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture()
def mock_client() -> MagicMock:
    """A MagicMock standing in for BinanceFuturesClient."""
    return MagicMock()


@pytest.fixture()
def manager(mock_client: MagicMock) -> OrderManager:
    return OrderManager(client=mock_client)


# Canonical successful responses from Binance Futures
MARKET_RESPONSE = {
    "symbol":        "BTCUSDT",
    "status":        "FILLED",
    "orderId":       140204935,
    "clientOrderId": "x-123abc",
    "executedQty":   "0.001",
    "avgPrice":      "28350.12",
    "time":          1700000000000,
}

LIMIT_RESPONSE = {
    "symbol":        "ETHUSDT",
    "status":        "NEW",
    "orderId":       140204936,
    "clientOrderId": "x-456def",
    "executedQty":   "0.0",
    "avgPrice":      "0",
    "time":          1700000001000,
}


# ===========================================================================
# MARKET order
# ===========================================================================
class TestMarketOrder:
    def test_payload_shape(self, manager: OrderManager, mock_client: MagicMock):
        mock_client.new_order.return_value = MARKET_RESPONSE

        manager.place_order({
            "symbol":     "BTCUSDT",
            "side":       "BUY",
            "order_type": "MARKET",
            "quantity":   Decimal("0.001"),
            "price":      None,
            "stop_price": None,
        })

        mock_client.new_order.assert_called_once_with(
            symbol="BTCUSDT", side="BUY", type="MARKET", quantity="0.001"
        )

    def test_returns_response(self, manager: OrderManager, mock_client: MagicMock):
        mock_client.new_order.return_value = MARKET_RESPONSE
        result = manager.place_order({
            "symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET",
            "quantity": Decimal("0.001"), "price": None, "stop_price": None,
        })
        assert result["orderId"] == 140204935
        assert result["status"]  == "FILLED"


# ===========================================================================
# LIMIT order
# ===========================================================================
class TestLimitOrder:
    def test_payload_shape(self, manager: OrderManager, mock_client: MagicMock):
        mock_client.new_order.return_value = LIMIT_RESPONSE

        manager.place_order({
            "symbol":     "ETHUSDT",
            "side":       "SELL",
            "order_type": "LIMIT",
            "quantity":   Decimal("0.1"),
            "price":      Decimal("1800.50"),
            "stop_price": None,
        })

        mock_client.new_order.assert_called_once_with(
            symbol="ETHUSDT", side="SELL", type="LIMIT",
            quantity="0.1", price="1800.50", timeInForce="GTC",
        )


# ===========================================================================
# STOP_LIMIT order  (bonus feature)
# ===========================================================================
class TestStopLimitOrder:
    def test_payload_shape(self, manager: OrderManager, mock_client: MagicMock):
        mock_client.new_order.return_value = {
            "symbol": "BTCUSDT", "status": "NEW", "orderId": 999,
            "executedQty": "0.0", "avgPrice": "0", "time": 0,
        }

        manager.place_order({
            "symbol":     "BTCUSDT",
            "side":       "BUY",
            "order_type": "STOP_LIMIT",
            "quantity":   Decimal("0.001"),
            "price":      Decimal("25000"),
            "stop_price": Decimal("24500"),
        })

        mock_client.new_order.assert_called_once_with(
            symbol="BTCUSDT", side="BUY", type="STOP",
            quantity="0.001", price="25000", stopPrice="24500", timeInForce="GTC",
        )


# ===========================================================================
# Error paths
# ===========================================================================
class TestOrderErrors:
    def test_binance_api_error_propagates(self, manager: OrderManager, mock_client: MagicMock):
        mock_client.new_order.side_effect = BinanceAPIError(
            -1102, "Mandatory parameter type not received.", {}
        )
        with pytest.raises(BinanceAPIError, match="-1102"):
            manager.place_order({
                "symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET",
                "quantity": Decimal("0.001"), "price": None, "stop_price": None,
            })

    def test_network_error_propagates(self, manager: OrderManager, mock_client: MagicMock):
        import requests
        mock_client.new_order.side_effect = requests.exceptions.ConnectionError("timeout")
        with pytest.raises(requests.exceptions.ConnectionError):
            manager.place_order({
                "symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET",
                "quantity": Decimal("0.001"), "price": None, "stop_price": None,
            })

    def test_unknown_order_type_raises(self, manager: OrderManager):
        with pytest.raises(ValueError, match="Unsupported"):
            manager.place_order({
                "symbol": "BTCUSDT", "side": "BUY", "order_type": "ALIEN",
                "quantity": Decimal("1"), "price": None, "stop_price": None,
            })
