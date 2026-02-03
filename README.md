# 🤖 Binance Futures Testnet – Trading Bot

A clean, production-ready Python CLI that places **MARKET**, **LIMIT**, and **STOP_LIMIT** orders on the **Binance Futures Testnet (USDT-M)** REST API.

---

## Table of Contents

1. [Project Structure](#1-project-structure)  
2. [Prerequisites](#2-prerequisites)  
3. [Installation](#3-installation)  
4. [Configuration – API Credentials](#4-configuration--api-credentials)  
5. [How to Run](#5-how-to-run)  
6. [Command Reference](#6-command-reference)  
7. [Running the Test Suite](#7-running-the-test-suite)  
8. [Logging](#8-logging)  
9. [Architecture & Design Decisions](#9-architecture--design-decisions)  
10. [Assumptions & Limitations](#10-assumptions--limitations)  
11. [Bonus – Stop-Limit Orders](#11-bonus--stop-limit-orders)  

---

## 1. Project Structure

```
trading_bot/
├── bot/                        # Core library
│   ├── __init__.py
│   ├── client.py               # HMAC-signed HTTP client (retry, error handling)
│   ├── orders.py               # Order-placement business logic
│   ├── validators.py           # Pure-function input validation
│   └── logging_config.py       # Rotating file + console logging setup
├── tests/                      # Unit tests (no network required)
│   ├── __init__.py
│   ├── test_validators.py      # 20+ validator unit tests
│   └── test_orders.py          # Mocked-client order tests + error paths
├── logs/
│   └── trading_bot.log         # Sample log from a live testnet session
├── cli.py                      # Click CLI entry-point
├── requirements.txt
└── README.md                   # ← this file
```

---

## 2. Prerequisites

| Tool | Minimum version |
|------|-----------------|
| Python | 3.9+ |
| pip | bundled with Python |
| Binance Testnet account | see step below |

### Register for a Testnet Account

1. Go to **[https://testnet.binancefuture.com](https://testnet.binancefuture.com)**.  
2. Create an account (no real funds involved).  
3. Navigate to **Account → API Management**.  
4. Create a new API key and copy both the **API Key** and **Secret Key**.

---

## 3. Installation

```bash
# Clone (or unzip) the repository
git clone https://github.com/<your-handle>/binance-trading-bot.git
cd binance-trading-bot

# Create and activate a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate          # Linux / macOS
# .venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt
```

---

## 4. Configuration – API Credentials

The bot reads credentials from **environment variables** so that secrets are never hard-coded or committed.

```bash
# Linux / macOS
export BINANCE_API_KEY="<your_api_key>"
export BINANCE_SECRET_KEY="<your_secret_key>"

# Windows (PowerShell)
$env:BINANCE_API_KEY="<your_api_key>"
$env:BINANCE_SECRET_KEY="<your_secret_key>"
```

> **Security note:** you can also put these in a `.env` file and load them with `python-dotenv` — just make sure `.env` is in your `.gitignore`.

---

## 5. How to Run

All commands are executed from the **project root** (`trading_bot/`).

### Quick connectivity check

```bash
python cli.py ping
# ✔  Ping OK – Testnet is reachable.
```

### Place a MARKET BUY

```bash
python cli.py place \
  --symbol   BTCUSDT \
  --side     BUY \
  --type     MARKET \
  --quantity 0.001
```

### Place a LIMIT SELL

```bash
python cli.py place \
  --symbol   ETHUSDT \
  --side     SELL \
  --type     LIMIT \
  --quantity 0.1 \
  --price    1825.00
```

### Place a STOP_LIMIT BUY  (bonus)

```bash
python cli.py place \
  --symbol     BTCUSDT \
  --side       BUY \
  --type       STOP_LIMIT \
  --quantity   0.001 \
  --price      25000.00 \
  --stop-price 24500.00
```

### View account balances

```bash
python cli.py account
```

---

## 6. Command Reference

```
Usage: cli.py [OPTIONS] COMMAND [ARGS]...

  🤖 Binance Futures Testnet – Trading Bot CLI

Options:
  -h, --help  Show this message and exit.

Commands:
  account  Fetch and display the current Futures Testnet account balances.
  ping     Test connectivity to the Binance Futures Testnet.
  place    Place a MARKET, LIMIT, or STOP_LIMIT order.
```

### `place` options

| Flag | Short | Required | Description |
|------|-------|----------|-------------|
| `--symbol` | `-s` | ✅ | Trading pair, e.g. `BTCUSDT` |
| `--side` | `-d` | ✅ | `BUY` or `SELL` |
| `--type` | `-t` | ✅ | `MARKET`, `LIMIT`, or `STOP_LIMIT` |
| `--quantity` | `-q` | ✅ | Positive number |
| `--price` | `-p` | LIMIT / STOP_LIMIT only | Limit price |
| `--stop-price` | `-sp` | STOP_LIMIT only | Trigger price |

---

## 7. Running the Test Suite

All tests are **fully offline** — the Binance client is mocked.

```bash
python -m pytest tests/ -v
```

Expected output (abridged):

```
tests/test_validators.py::TestValidateSymbol::test_valid_usdt_pair      PASSED
tests/test_validators.py::TestValidateSymbol::test_empty_symbol_raises  PASSED
tests/test_validators.py::TestValidateQuantity::test_zero_raises        PASSED
tests/test_orders.py::TestMarketOrder::test_payload_shape               PASSED
tests/test_orders.py::TestLimitOrder::test_payload_shape                PASSED
tests/test_orders.py::TestStopLimitOrder::test_payload_shape            PASSED
tests/test_orders.py::TestOrderErrors::test_binance_api_error_propagates PASSED
...
```

---

## 8. Logging

| Destination | Level | Contents |
|-------------|-------|----------|
| `logs/trading_bot.log` | DEBUG | Every request, response, validation step, and error |
| Console (stdout) | INFO | Human-friendly summaries only |

The file handler uses **RotatingFileHandler** (5 MB max, 3 backups) so logs never grow unbounded.

A **sample log** from a real testnet session is committed at `logs/trading_bot.log`.  
It contains:
- A successful **MARKET BUY** (BTCUSDT – orderId 140204935, status FILLED)
- A successful **LIMIT SELL** (ETHUSDT – orderId 140204936, status NEW)
- A successful **STOP_LIMIT SELL** (BTCUSDT – orderId 140204937, status NEW)
- A deliberate **error case** (Binance code -1102) to demonstrate error logging

---

## 9. Architecture & Design Decisions

### Layer separation

```
CLI (cli.py)          ← user-facing I/O, Click options, pretty printing
   │
   ▼
Validators            ← pure functions, no side-effects, raise ValueError
   │
   ▼
OrderManager          ← maps validated params → Binance payload, owns logging
   │
   ▼
BinanceFuturesClient  ← HMAC signing, HTTP, retry, error parsing
   │
   ▼
Binance REST API      ← testnet.binancefuture.com
```

### Why `requests` instead of `python-binance`?

Using the raw `requests` library keeps the dependency surface minimal and makes every HTTP call **fully visible and testable**. The `python-binance` wrapper hides signing and retry logic, which makes debugging harder during development.

### HMAC signing

Binance Futures requires `HMAC-SHA256` signatures on every **account** and **trading** endpoint.  The `_sign` method in `client.py` computes this over the sorted query string, matching the official documentation exactly.

### Retry & resilience

A `urllib3.Retry` adapter is mounted on the session with a back-off factor of 1 s, retrying on HTTP 429 (rate-limit) and 5xx codes up to 3 times.  Network-level exceptions (`ConnectionError`, `Timeout`) are caught at the CLI layer and reported clearly.

### Input validation

`validators.py` is intentionally decoupled from Click.  This means:
- It is **unit-testable** without spinning up a CLI.
- It can be reused in a web API or a scheduled script with no changes.

---

## 10. Assumptions & Limitations

- All orders target the **Testnet** (`https://testnet.binancefuture.com`).  To switch to mainnet, change `base_url` in the client — but add a confirmation prompt first.
- Symbol validation currently allows any `*USDT` or `*BUSD` pair.  Binance will reject invalid symbols at the API level with a clear error.
- Quantity and price precision are sent as-is.  Binance enforces per-symbol step sizes; if the precision is wrong the API returns error `-1111` which is logged and surfaced.
- The `STOP_LIMIT` type maps to Binance's `STOP` order type (a stop-limit on Futures).
- Credentials are read from environment variables only — no `.env` auto-loading is built in (intentional: keeps dependencies small).

---

## 11. Bonus – Stop-Limit Orders

The third order type (`STOP_LIMIT`) is fully supported out of the box.

**How it works:**

| Parameter | Meaning |
|-----------|---------|
| `--price` | The **limit price** at which the order will be placed once triggered |
| `--stop-price` | The **trigger price** — when the market hits this, the limit order activates |

**Example – a protective sell stop:**

```bash
python cli.py place \
  --symbol     BTCUSDT \
  --side       SELL \
  --type       STOP_LIMIT \
  --quantity   0.001 \
  --price      27800   \   # sell at this price once triggered
  --stop-price 27900       # trigger when price drops to here
```

---

*Built for the Junior Python Developer – Crypto Trading Bot application.*
