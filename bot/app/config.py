"""Загрузка и валидация конфигурации из переменных окружения."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_SHEET_NAME = "Задача 2"
DEFAULT_SERVICE_ACCOUNT_FILE = "/run/secrets/service-account.json"
DEFAULT_LOG_DIR = "/var/log/lenivins"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_MAX_EMAILS_PER_MESSAGE = 5
DEFAULT_MAX_RAW_MESSAGE_CHARS = 500

MAX_EMAILS_PER_MESSAGE_LIMIT = 50
MAX_RAW_MESSAGE_CHARS_LIMIT = 4096

_BOT_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]{35,}$")
_SPREADSHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{20,128}$")
_ALLOWED_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


class ConfigError(ValueError):
    """Ошибка конфигурации. Сообщения не содержат значений секретов."""


@dataclass(frozen=True, slots=True)
class Config:
    telegram_bot_token: str = field(repr=False)
    google_spreadsheet_id: str = field(repr=False)
    google_sheet_name: str
    google_service_account_file: str
    log_dir: str
    log_level: str
    heartbeat_file: str
    max_emails_per_message: int
    max_raw_message_chars: int

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Config:
        env = os.environ if environ is None else environ

        token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ConfigError("Не задана переменная окружения TELEGRAM_BOT_TOKEN")
        if not _BOT_TOKEN_RE.fullmatch(token):
            raise ConfigError(
                "TELEGRAM_BOT_TOKEN имеет неверный формат: ожидается <id>:<ключ>",
            )

        spreadsheet_id = env.get("GOOGLE_SPREADSHEET_ID", "").strip()
        if not spreadsheet_id:
            raise ConfigError("Не задана переменная окружения GOOGLE_SPREADSHEET_ID")
        if not _SPREADSHEET_ID_RE.fullmatch(spreadsheet_id):
            raise ConfigError(
                "GOOGLE_SPREADSHEET_ID имеет неверный формат: ожидается идентификатор таблицы из URL",
            )

        sheet_name = env.get("GOOGLE_SHEET_NAME", "").strip() or DEFAULT_SHEET_NAME
        service_account_file = (
            env.get("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
            or DEFAULT_SERVICE_ACCOUNT_FILE
        )
        log_dir = env.get("LOG_DIR", "").strip() or DEFAULT_LOG_DIR
        log_level = (env.get("LOG_LEVEL", "").strip() or DEFAULT_LOG_LEVEL).upper()
        if log_level not in _ALLOWED_LOG_LEVELS:
            allowed = ", ".join(sorted(_ALLOWED_LOG_LEVELS))
            raise ConfigError(f"LOG_LEVEL должен быть одним из: {allowed}")

        heartbeat_file = (
            env.get("HEARTBEAT_FILE", "").strip()
            or str(Path(log_dir) / "heartbeat")
        )
        max_emails = _parse_positive_int(
            env,
            "MAX_EMAILS_PER_MESSAGE",
            DEFAULT_MAX_EMAILS_PER_MESSAGE,
            upper=MAX_EMAILS_PER_MESSAGE_LIMIT,
        )
        max_chars = _parse_positive_int(
            env,
            "MAX_RAW_MESSAGE_CHARS",
            DEFAULT_MAX_RAW_MESSAGE_CHARS,
            upper=MAX_RAW_MESSAGE_CHARS_LIMIT,
        )

        return cls(
            telegram_bot_token=token,
            google_spreadsheet_id=spreadsheet_id,
            google_sheet_name=sheet_name,
            google_service_account_file=service_account_file,
            log_dir=log_dir,
            log_level=log_level,
            heartbeat_file=heartbeat_file,
            max_emails_per_message=max_emails,
            max_raw_message_chars=max_chars,
        )


def _parse_positive_int(
    env: Mapping[str, str],
    name: str,
    default: int,
    *,
    upper: int,
) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} должно быть целым числом") from None
    if value < 1 or value > upper:
        raise ConfigError(f"{name} должно быть в диапазоне от 1 до {upper}")
    return value


def load_config() -> Config:
    """Читает конфигурацию из текущего окружения процесса."""
    return Config.from_env(os.environ)
