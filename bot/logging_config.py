"""
Structured logging configuration for the trading bot.
Writes to both console (INFO+) and a rotating log file (DEBUG+).
"""

import logging
import logging.handlers
import os
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "trading_bot.log"

_configured = False


def setup_logging(log_level: str = "DEBUG") -> logging.Logger:
    """
    Configure root logger with:
      - StreamHandler  → INFO and above (clean terminal output)
      - RotatingFileHandler → DEBUG and above (full detail in log file)

    Returns the 'trading_bot' logger.
    """
    global _configured
    if _configured:
        return logging.getLogger("trading_bot")

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger("trading_bot")
    root.setLevel(logging.DEBUG)

    # ── Console handler ────────────────────────────────────────────────────
    console_fmt = logging.Formatter(
        fmt="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_fmt)

    # ── File handler (rotating, max 5 MB × 3 backups) ─────────────────────
    file_fmt = logging.Formatter(
        fmt="%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_fmt)

    root.addHandler(console_handler)
    root.addHandler(file_handler)

    _configured = True
    return root


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'trading_bot' namespace."""
    setup_logging()
    return logging.getLogger(f"trading_bot.{name}")
