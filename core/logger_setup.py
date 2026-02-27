"""Logging setup for Jarvis.

Configures the root logger with two handlers per SRS §7.3:
- **Console handler** — colored output via ``colorama``, level from config.
- **File handler** — writes to ``logs/jarvis.log`` with ``filemode='w'``
  (overwritten on every startup).

Usage::

    from core.logger_setup import setup_logging
    setup_logging(config)
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from colorama import Fore, Style

# ---------------------------------------------------------------------------
# Format string — SRS §7.3
# ---------------------------------------------------------------------------
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


# ---------------------------------------------------------------------------
# Colored console formatter
# ---------------------------------------------------------------------------
_LEVEL_COLORS: dict[int, str] = {
    logging.DEBUG: Fore.CYAN,
    logging.INFO: Fore.GREEN,
    logging.WARNING: Fore.YELLOW,
    logging.ERROR: Fore.RED,
    logging.CRITICAL: Fore.RED + Style.BRIGHT,
}


class _ColoredFormatter(logging.Formatter):
    """Wraps each log record's level name and message in ANSI color codes."""

    def format(self, record: logging.LogRecord) -> str:
        color = _LEVEL_COLORS.get(record.levelno, "")
        reset = Style.RESET_ALL if color else ""
        # Colorize only the rendered output, not the original record
        formatted = super().format(record)
        return f"{color}{formatted}{reset}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def setup_logging(config: dict[str, Any]) -> None:
    """Configure the root logger according to *config*.

    Args:
        config: The full Jarvis configuration dict.  The ``logging``
            sub-dict is read for ``console_level``, ``file_level``,
            and ``log_file``.

    The function is idempotent — it removes any previously attached
    handlers before adding new ones, so it is safe to call more than once
    (e.g. in tests).
    """
    log_cfg = config.get("logging", {})

    console_level = _parse_level(log_cfg.get("console_level", "INFO"))
    file_level = _parse_level(log_cfg.get("file_level", "DEBUG"))
    log_file: str = log_cfg.get("log_file", "logs/jarvis.log")

    root = logging.getLogger()
    # Set the root to the most permissive of the two so nothing is filtered
    root.setLevel(min(console_level, file_level))

    # Remove existing handlers (idempotency)
    root.handlers.clear()

    # --- Console handler ---------------------------------------------------
    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)
    console_handler.setFormatter(_ColoredFormatter(LOG_FORMAT))
    root.addHandler(console_handler)

    # --- File handler ------------------------------------------------------
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(
        filename=str(log_path),
        mode="w",
        encoding="utf-8",
    )
    file_handler.setLevel(file_level)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    root.addHandler(file_handler)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_level(level: str | int) -> int:
    """Convert a level name or int to a ``logging`` level constant.

    Raises:
        ValueError: If the level string is not recognized.
    """
    if isinstance(level, int):
        return level

    numeric = getattr(logging, level.upper(), None)
    if numeric is None:
        raise ValueError(f"Unknown log level: {level!r}")
    return numeric
