"""Heartbeat-файл для проверки живости контейнера."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import tempfile
import time
from pathlib import Path

DEFAULT_HEARTBEAT_FILE = "/var/log/lenivins/heartbeat"
HEARTBEAT_MAX_AGE_SECONDS = 90
HEARTBEAT_INTERVAL_SECONDS = 20.0

logger = logging.getLogger(__name__)


def write_heartbeat(path: str | Path) -> None:
    """Атомарно записывает текущее время в heartbeat-файл."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f"{int(time.time())}\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp_name)
        raise


def heartbeat_age_seconds(
    path: str | Path,
    *,
    now: float | None = None,
) -> float | None:
    """Возвращает возраст heartbeat-файла в секундах или None, если файла нет."""
    try:
        mtime = os.stat(path).st_mtime
    except OSError:
        return None
    current = time.time() if now is None else now
    return current - mtime


def is_heartbeat_fresh(
    path: str | Path,
    *,
    max_age_seconds: float = HEARTBEAT_MAX_AGE_SECONDS,
    now: float | None = None,
) -> bool:
    """Проверяет, что heartbeat-файл существует и не старше max_age_seconds."""
    age = heartbeat_age_seconds(path, now=now)
    return age is not None and age <= max_age_seconds


async def heartbeat_loop(
    path: str | Path,
    *,
    interval_seconds: float = HEARTBEAT_INTERVAL_SECONDS,
) -> None:
    """Фоновая задача: обновляет heartbeat с заданным интервалом."""
    while True:
        try:
            write_heartbeat(path)
        except OSError as exc:
            logger.warning(
                "Не удалось обновить heartbeat: %s",
                type(exc).__name__,
            )
        await asyncio.sleep(interval_seconds)
