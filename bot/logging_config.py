"""
logging_config.py
-----------------
Configures a root logger that writes structured records to
  logs/trading_bot.log   (DEBUG and above, full detail)
and to the console       (INFO and above, human-readable).

Import and call `setup_logging()` once at application start.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
LOG_DIR  = os.path.join(os.path.dirname(__file__), "..", "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")

FILE_FMT    = "%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s"
CONSOLE_FMT = "%(asctime)s | %(levelname)-8s | %(message)s"
DATE_FMT    = "%Y-%m-%d %H:%M:%S"


def setup_logging(level: int = logging.DEBUG) -> logging.Logger:
    """
    Bootstrap logging for the entire application.

    Returns the root logger so callers *can* use it directly, but every
    module should create its own child logger via
        logger = logging.getLogger(__name__)
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(level)

    # ── file handler (rotating, 5 MB max, 3 backups) ──────────────────
    fh = RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(FILE_FMT, datefmt=DATE_FMT))

    # ── console handler ────────────────────────────────────────────────
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter(CONSOLE_FMT, datefmt=DATE_FMT))

    # Attach only once (guard against multiple calls)
    if not root.handlers:
        root.addHandler(fh)
        root.addHandler(ch)

    return root
