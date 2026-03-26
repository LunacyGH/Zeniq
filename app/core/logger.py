"""Logging setup for ZENIQ."""

import os
import logging
from logging.handlers import RotatingFileHandler

_LOG_DIR = os.path.join(os.path.expanduser("~"), ".zeniq", "logs")
_LOG_FILE = os.path.join(_LOG_DIR, "zeniq.log")
_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_BACKUP_COUNT = 3


def setup_logging(level=logging.INFO):
    """Configure application-wide logging."""
    os.makedirs(_LOG_DIR, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        _LOG_FILE, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    file_handler.setLevel(level)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    console_handler.setLevel(logging.WARNING)

    root = logging.getLogger("zeniq")
    root.setLevel(level)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    return root


def get_logger(name):
    """Get a child logger under the zeniq namespace."""
    return logging.getLogger(f"zeniq.{name}")
