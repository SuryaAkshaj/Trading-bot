"""
tests/test_validators.py
------------------------
Unit tests for bot.validators  (no network required).
Run with:   python -m pytest tests/ -v
"""

from __future__ import annotations

import pytest

from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
    validate_all,
)


# ===========================================================================
# validate_symbol
# ===========================================================================
class TestValidateSymbol:
    def test_valid_usdt_pair(self):
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_valid_busd_pair(self):
        assert validate_symbol("  ethbusd  ") == "ETHBUSD"

    def test_empty_symbol_raises(self):
        with pytest.raises(ValueError, match="must not be empty"):
            validate_symbol("")

    def test_invalid_quote_raises(self):
        with pytest.raises(ValueError, match="must end with"):
            validate_symbol("BTCBNB")


# ===========================================================================
# validate_side
# ===========================================================================
class TestValidateSide:
    def test_buy(self):
        assert validate_side("buy") == "BUY"

    def test_sell(self):
        assert validate_side("  Sell  ") == "SELL"

    def test_invalid_side_raises(self):
        with pytest.raises(ValueError, match="must be one of"):
            validate_side("HOLD")


# ===========================================================================
# validate_order_type
# ===========================================================================
class TestValidateOrderType:
    @pytest.mark.parametrize("inp,expected", [
        ("market", "MARKET"),
        ("LIMIT", "LIMIT"),
        ("stop_limit", "STOP_LIMIT"),
    ])
    def test_valid(self, inp, expected):
        assert validate_order_type(inp) == expected

    def test_invalid_raises(self):
        with pytest.raises(ValueError, match="must be one of"):
            validate_order_type("OCO")


# ===========================================================================
# validate_quantity
# ===========================================================================
class TestValidateQuantity:
    def test_positive(self):
        from decimal import Decimal
        assert validate_quantity("0.001") == Decimal("0.001")

    def test_zero_raises(self):
        with pytest.raises(ValueError, match="must be > 0"):
            validate_quantity("0")

    def test_negative_raises(self):
        with pytest.raises(ValueError, match="must be > 0"):
            validate_quantity("-5")

    def test_non_numeric_raises(self):
        with pytest.raises(ValueError, match="must be a valid number"):
            validate_quantity("abc")


# ===========================================================================
# validate_price
# ===========================================================================
class TestValidatePrice:
    def test_market_ignores_price(self):
        assert validate_price("999", "MARKET") is None

    def test_market_none_ok(self):
        assert validate_price(None, "MARKET") is None

    def test_limit_requires_price(self):
        with pytest.raises(ValueError, match="required"):
            validate_price(None, "LIMIT")

    def test_limit_valid(self):
        from decimal import Decimal
        assert validate_price("1800.50", "LIMIT") == Decimal("1800.50")

    def test_limit_zero_raises(self):
        with pytest.raises(ValueError, match="must be > 0"):
            validate_price("0", "LIMIT")


# ===========================================================================
# validate_stop_price
# ===========================================================================
class TestValidateStopPrice:
    def test_non_stop_returns_none(self):
        assert validate_stop_price("100", "LIMIT") is None

    def test_stop_limit_requires_stop_price(self):
        with pytest.raises(ValueError, match="required"):
            validate_stop_price(None, "STOP_LIMIT")

    def test_stop_limit_valid(self):
        from decimal import Decimal
        assert validate_stop_price("24500", "STOP_LIMIT") == Decimal("24500")


# ===========================================================================
# validate_all  (composite)
# ===========================================================================
class TestValidateAll:
    def test_market_happy_path(self):
        result = validate_all(
            symbol="btcusdt", side="buy", order_type="market", quantity="0.01"
        )
        assert result["symbol"]     == "BTCUSDT"
        assert result["side"]       == "BUY"
        assert result["order_type"] == "MARKET"
        assert result["price"]      is None

    def test_limit_happy_path(self):
        from decimal import Decimal
        result = validate_all(
            symbol="ETHUSDT", side="SELL", order_type="LIMIT",
            quantity="1", price="1800.00",
        )
        assert result["price"] == Decimal("1800.00")

    def test_stop_limit_happy_path(self):
        from decimal import Decimal
        result = validate_all(
            symbol="BTCUSDT", side="BUY", order_type="STOP_LIMIT",
            quantity="0.001", price="25000", stop_price="24500",
        )
        assert result["stop_price"] == Decimal("24500")

    def test_first_failure_bubbles(self):
        with pytest.raises(ValueError, match="must end with"):
            validate_all(
                symbol="BTCBNB", side="BUY", order_type="MARKET", quantity="1"
            )
