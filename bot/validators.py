"""
validators.py
-------------
Pure-function input validation.  Nothing here touches the network.

Every public function raises  ``ValueError``  with a human-readable
message when validation fails, so the CLI layer can catch it and print
a friendly error without a traceback.
"""

from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Allowed literal sets
# ---------------------------------------------------------------------------
VALID_SIDES       = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_LIMIT"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _to_decimal(value: str | float, label: str) -> Decimal:
    """Safely convert a raw value to Decimal or raise ValueError."""
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"{label} must be a valid number — got '{value}'.") from exc
    return d


# ---------------------------------------------------------------------------
# Public validators
# ---------------------------------------------------------------------------
def validate_symbol(symbol: str) -> str:
    """
    Symbol must be non-empty and end with a supported quote currency.
    We keep the whitelist small and extensible.
    """
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol must not be empty (e.g. BTCUSDT).")

    ALLOWED_QUOTES = ("USDT", "BUSD")
    if not any(symbol.endswith(q) for q in ALLOWED_QUOTES):
        raise ValueError(
            f"Symbol must end with one of {ALLOWED_QUOTES} — got '{symbol}'."
        )
    logger.debug("validate_symbol OK → %s", symbol)
    return symbol


def validate_side(side: str) -> str:
    """Must be BUY or SELL (case-insensitive)."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(f"Side must be one of {VALID_SIDES} — got '{side}'.")
    logger.debug("validate_side OK → %s", side)
    return side


def validate_order_type(order_type: str) -> str:
    """Must be MARKET, LIMIT, or STOP_LIMIT (case-insensitive)."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Order type must be one of {VALID_ORDER_TYPES} — got '{order_type}'."
        )
    logger.debug("validate_order_type OK → %s", order_type)
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """Must be a positive number."""
    qty = _to_decimal(quantity, "Quantity")
    if qty <= 0:
        raise ValueError(f"Quantity must be > 0 — got '{quantity}'.")
    logger.debug("validate_quantity OK → %s", qty)
    return qty


def validate_price(price: str | float | None, order_type: str) -> Decimal | None:
    """
    Price is *required* for LIMIT and STOP_LIMIT orders and must be positive.
    For MARKET orders it is ignored (returns None).
    """
    order_type = order_type.strip().upper()

    if order_type == "MARKET":
        if price is not None:
            logger.debug("Price supplied for MARKET order — ignoring.")
        return None

    # LIMIT / STOP_LIMIT branch
    if price is None:
        raise ValueError(f"Price is required for {order_type} orders.")

    p = _to_decimal(price, "Price")
    if p <= 0:
        raise ValueError(f"Price must be > 0 — got '{price}'.")
    logger.debug("validate_price OK → %s", p)
    return p


def validate_stop_price(stop_price: str | float | None, order_type: str) -> Decimal | None:
    """
    stopPrice is required only for STOP_LIMIT orders.
    """
    order_type = order_type.strip().upper()

    if order_type != "STOP_LIMIT":
        return None

    if stop_price is None:
        raise ValueError("stopPrice is required for STOP_LIMIT orders.")

    sp = _to_decimal(stop_price, "Stop Price")
    if sp <= 0:
        raise ValueError(f"Stop Price must be > 0 — got '{stop_price}'.")
    logger.debug("validate_stop_price OK → %s", sp)
    return sp


# ---------------------------------------------------------------------------
# Composite validator  (convenience used by CLI)
# ---------------------------------------------------------------------------
def validate_all(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
    stop_price: str | float | None = None,
) -> dict:
    """
    Run every validator in sequence.  Returns a clean dict ready to be
    passed straight to the order layer.

    Raises ValueError on the *first* problem encountered.
    """
    order_type = validate_order_type(order_type)           # normalise early
    return {
        "symbol":     validate_symbol(symbol),
        "side":       validate_side(side),
        "order_type": order_type,
        "quantity":   validate_quantity(quantity),
        "price":      validate_price(price, order_type),
        "stop_price": validate_stop_price(stop_price, order_type),
    }
