#!/usr/bin/env python3
"""
cli.py
------
Click-based CLI entry-point for the Binance Futures Trading Bot.

Usage examples
  python cli.py place --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.001
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT  --quantity 0.1 --price 1800.50
  python cli.py place --symbol BTCUSDT --side BUY  --type STOP_LIMIT --quantity 0.001 --price 25000 --stop-price 24500
  python cli.py ping
  python cli.py account

Environment variables (set before running)
  BINANCE_API_KEY
  BINANCE_SECRET_KEY
"""

from __future__ import annotations

import os
import sys
from typing import Optional

import click

# ── bootstrap logging BEFORE any bot imports that grab loggers ──────────────
from bot.logging_config import setup_logging

setup_logging()

# ── now safe to import the rest ─────────────────────────────────────────────
from bot.client     import BinanceFuturesClient, BinanceAPIError  # noqa: E402
from bot.orders     import OrderManager                           # noqa: E402
from bot.validators import validate_all                           # noqa: E402

import logging                                                    # noqa: E402

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get_credentials() -> tuple[str, str]:
    """Pull API key + secret from environment; exit with a clear message if missing."""
    api_key    = os.environ.get("BINANCE_API_KEY", "").strip()
    secret_key = os.environ.get("BINANCE_SECRET_KEY", "").strip()

    if not api_key or not secret_key:
        click.secho(
            "✗  BINANCE_API_KEY and BINANCE_SECRET_KEY must be set in the environment.\n"
            "   export BINANCE_API_KEY=<your_key>\n"
            "   export BINANCE_SECRET_KEY=<your_secret>",
            fg="red", err=True,
        )
        sys.exit(1)

    return api_key, secret_key


def _print_separator() -> None:
    click.echo("─" * 60)


def _print_order_summary(params: dict) -> None:
    """Pretty-print the validated order request before sending."""
    click.secho("\n📋  Order Request Summary", fg="cyan", bold=True)
    _print_separator()
    click.echo(f"  Symbol      : {params['symbol']}")
    click.echo(f"  Side        : {params['side']}")
    click.echo(f"  Order Type  : {params['order_type']}")
    click.echo(f"  Quantity    : {params['quantity']}")
    if params.get("price"):
        click.echo(f"  Price       : {params['price']}")
    if params.get("stop_price"):
        click.echo(f"  Stop Price  : {params['stop_price']}")
    _print_separator()


def _print_order_response(resp: dict) -> None:
    """Pretty-print key fields from Binance's response."""
    click.secho("\n✔  Order Response", fg="green", bold=True)
    _print_separator()
    click.echo(f"  Order ID    : {resp.get('orderId')}")
    click.echo(f"  Status      : {resp.get('status')}")
    click.echo(f"  Executed Qty: {resp.get('executedQty')}")
    click.echo(f"  Avg Price   : {resp.get('avgPrice')}")
    click.echo(f"  Client ID   : {resp.get('clientOrderId')}")
    click.echo(f"  Time        : {resp.get('time')}")
    # Show the full raw response at DEBUG verbosity (logged to file already)
    _print_separator()
    click.secho("  ✓ Order placed successfully!", fg="green", bold=True)


# ---------------------------------------------------------------------------
# Click group
# ---------------------------------------------------------------------------
@click.group(context_settings={"help_option_names": ["-h", "--help"]})
def cli() -> None:
    """🤖 Binance Futures Testnet – Trading Bot CLI"""


# ---------------------------------------------------------------------------
# place  – core command
# ---------------------------------------------------------------------------
@cli.command()
@click.option("--symbol",      "-s", required=True,  help="Trading pair  (e.g. BTCUSDT)")
@click.option("--side",        "-d", required=True,  type=click.Choice(["BUY", "SELL"], case_sensitive=False),
              help="Order side")
@click.option("--type",        "-t", "order_type", required=True,
              type=click.Choice(["MARKET", "LIMIT", "STOP_LIMIT"], case_sensitive=False),
              help="Order type")
@click.option("--quantity",    "-q", required=True,  help="Order quantity (e.g. 0.001)")
@click.option("--price",       "-p", default=None,   help="Limit price (required for LIMIT & STOP_LIMIT)")
@click.option("--stop-price",  "-sp", "stop_price", default=None,
              help="Stop-trigger price (required for STOP_LIMIT)")
def place(symbol: str, side: str, order_type: str, quantity: str,
          price: Optional[str], stop_price: Optional[str]) -> None:
    """Place a MARKET, LIMIT, or STOP_LIMIT order on Binance Futures Testnet."""

    # ── validate ───────────────────────────────────────────────────────
    try:
        params = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValueError as exc:
        logger.error("Validation failed: %s", exc)
        click.secho(f"\n✗  Validation Error: {exc}", fg="red", err=True)
        sys.exit(1)

    _print_order_summary(params)

    # ── connect & place ────────────────────────────────────────────────
    api_key, secret_key = _get_credentials()
    client  = BinanceFuturesClient(api_key=api_key, secret_key=secret_key)
    manager = OrderManager(client)

    try:
        response = manager.place_order(params)
    except BinanceAPIError as exc:
        click.secho(f"\n✗  Binance API Error [{exc.code}]: {exc.msg}", fg="red", err=True)
        click.echo(f"   Full response: {exc.raw}")
        sys.exit(1)
    except Exception as exc:
        click.secho(f"\n✗  Unexpected error: {exc}", fg="red", err=True)
        logger.exception("Unhandled exception during order placement")
        sys.exit(1)

    _print_order_response(response)


# ---------------------------------------------------------------------------
# ping  – connectivity check
# ---------------------------------------------------------------------------
@cli.command()
def ping() -> None:
    """Test connectivity to the Binance Futures Testnet."""
    api_key, secret_key = _get_credentials()
    client = BinanceFuturesClient(api_key=api_key, secret_key=secret_key)

    try:
        resp = client.ping()
        click.secho("✔  Ping OK – Testnet is reachable.", fg="green")
        logger.info("Ping response: %s", resp)
    except Exception as exc:
        click.secho(f"✗  Ping failed: {exc}", fg="red", err=True)
        sys.exit(1)


# ---------------------------------------------------------------------------
# account  – balance snapshot
# ---------------------------------------------------------------------------
@cli.command()
def account() -> None:
    """Fetch and display the current Futures Testnet account balances."""
    api_key, secret_key = _get_credentials()
    client = BinanceFuturesClient(api_key=api_key, secret_key=secret_key)

    try:
        info = client.get_account()
    except BinanceAPIError as exc:
        click.secho(f"✗  API Error [{exc.code}]: {exc.msg}", fg="red", err=True)
        sys.exit(1)
    except Exception as exc:
        click.secho(f"✗  Unexpected error: {exc}", fg="red", err=True)
        sys.exit(1)

    click.secho("\n💰  Account Balances", fg="cyan", bold=True)
    _print_separator()

    assets = info.get("assets", [])
    if not assets:
        click.echo("  No asset balances found.")
    else:
        click.echo(f"  {'Asset':<8} {'Balance':>16} {'Free':>16} {'Locked':>16}")
        click.echo(f"  {'─'*8} {'─'*16} {'─'*16} {'─'*16}")
        for a in assets:
            click.echo(
                f"  {a.get('asset','?'):<8} "
                f"{a.get('balance','0'):>16} "
                f"{a.get('free','0'):>16} "
                f"{a.get('locked','0'):>16}"
            )
    _print_separator()
    logger.info("Account info fetched successfully.")


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    cli()
