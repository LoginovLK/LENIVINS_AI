"""Настройка логирования: stdout, файл с ротацией и редакция секретов."""

from __future__ import annotations

import logging
import re
import sys
import traceback
from collections.abc import Iterable
from logging.handlers import RotatingFileHandler
from pathlib import Path

REDACTED = "[REDACTED]"
LOG_FILE_NAME = "bot.log"
MAX_LOG_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MIN_SECRET_LENGTH = 6

_PATTERN_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Блочный приватный ключ (PEM) в traceback или сообщении.
    (
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*", re.DOTALL),
        REDACTED,
    ),
    # Токен Telegram-бота в произвольном тексте или URL Bot API.
    (re.compile(r"\d{5,}:[A-Za-z0-9_-]{25,}"), REDACTED),
    # Заголовок Authorization: Bearer ...
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]+"), r"\1 " + REDACTED),
    # OAuth access token Google.
    (re.compile(r"\bya29\.[A-Za-z0-9._-]+"), REDACTED),
)


class RedactionFilter(logging.Filter):
    """Заменяет переданные секреты и токеноподобные строки на [REDACTED]."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        unique = {secret for secret in secrets if len(secret) >= MIN_SECRET_LENGTH}
        self._secrets = tuple(sorted(unique, key=len, reverse=True))

    def redact(self, text: str) -> str:
        result = text
        for secret in self._secrets:
            result = result.replace(secret, REDACTED)
        for pattern, replacement in _PATTERN_REPLACEMENTS:
            result = pattern.sub(replacement, result)
        return result

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - защита логирования от сбоя форматирования
            message = str(record.msg)
        record.msg = self.redact(message)
        record.args = None

        if record.exc_info:
            formatted = "".join(traceback.format_exception(*record.exc_info))
            record.exc_text = self.redact(formatted)
            record.exc_info = None
        elif record.exc_text:
            record.exc_text = self.redact(record.exc_text)
        if record.stack_info:
            record.stack_info = self.redact(record.stack_info)
        return True


def setup_logging(
    log_dir: str | Path,
    level: str = "INFO",
    *,
    secrets: Iterable[str] = (),
) -> logging.Logger:
    """Настраивает корневой логгер: поток stdout и ротируемый файл bot.log."""
    normalized_level = level.upper()
    log_level = getattr(logging, normalized_level, None)
    if not isinstance(log_level, int):
        raise TypeError("Недопустимый уровень логирования")

    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    root.setLevel(log_level)
    redaction = RedactionFilter(secrets=secrets)
    formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(log_level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redaction)

    file_handler = RotatingFileHandler(
        directory / LOG_FILE_NAME,
        maxBytes=MAX_LOG_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redaction)

    root.addHandler(stream_handler)
    root.addHandler(file_handler)

    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    return root
