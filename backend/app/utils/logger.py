from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from app.config import settings


def setup_logger() -> None:
    """
    Configure loguru for both console and file.
    """

    log_dir = settings.DB_PATH.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()
    logger.add(sys.stdout, level="INFO")
    logger.add(
        log_dir / "app.log",
        rotation="10 MB",
        retention="14 days",
        level="INFO",
        enqueue=True,
    )

