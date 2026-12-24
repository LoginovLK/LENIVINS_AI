"""Проверка heartbeat: python -m app.healthcheck (код возврата 0 или 1)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .health import HEARTBEAT_MAX_AGE_SECONDS, heartbeat_age_seconds


def main() -> int:
    try:
        log_dir = os.environ.get("LOG_DIR", "").strip() or "/var/log/lenivins"
        path = os.environ.get("HEARTBEAT_FILE", "").strip() or str(
            Path(log_dir) / "heartbeat",
        )
        age = heartbeat_age_seconds(path)
        if age is None:
            print(
                f"healthcheck: файл heartbeat не найден: {path}",
                file=sys.stderr,
            )
            return 1
        if age > HEARTBEAT_MAX_AGE_SECONDS:
            print(
                "healthcheck: heartbeat устарел "
                f"({age:.0f} с > {HEARTBEAT_MAX_AGE_SECONDS} с)",
                file=sys.stderr,
            )
            return 1
        print(f"healthcheck: ok (heartbeat {max(age, 0.0):.0f} с назад)")
        return 0
    except Exception as exc:  # noqa: BLE001 - healthcheck всегда возвращает код, а не падает
        print(
            f"healthcheck: ошибка проверки: {type(exc).__name__}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
