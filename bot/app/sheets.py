"""Клиент Google Sheets API и асинхронная обёртка для записи строк."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol

import httplib2
from google.oauth2.service_account import Credentials
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build

from .config import DEFAULT_MAX_RAW_MESSAGE_CHARS

SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
APPEND_RANGE_COLUMNS = "A:E"
APPEND_NUM_RETRIES = 3
SHEETS_TIMEOUT_SECONDS = 30
MSK = timezone(timedelta(hours=3), name="MSK")

logger = logging.getLogger(__name__)


class SheetsWriteError(RuntimeError):
    """Не удалось добавить строку в Google Таблицу."""


class AppendRowClient(Protocol):
    def append_row(self, values: Sequence[str]) -> None:
        """Синхронно добавляет строку на лист."""


def format_timestamp_msk(moment: datetime | None = None) -> str:
    """Форматирует момент времени по МСК (UTC+3) как ДД.ММ.ГГГГ ЧЧ:ММ:СС."""
    value = moment or datetime.now(UTC)
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(MSK).strftime("%d.%m.%Y %H:%M:%S")


def truncate_raw_message(
    text: str,
    max_chars: int = DEFAULT_MAX_RAW_MESSAGE_CHARS,
) -> str:
    """Обрезает исходное сообщение до заданной длины."""
    cleaned = text.strip()
    if max_chars < 1:
        return ""
    return cleaned[:max_chars]


def build_row(
    *,
    email: str,
    telegram: str,
    username: str,
    raw_message: str,
    moment: datetime | None = None,
    max_chars: int = DEFAULT_MAX_RAW_MESSAGE_CHARS,
) -> list[str]:
    """Собирает строку листа: время, email, telegram, имя, сообщение."""
    return [
        format_timestamp_msk(moment),
        email,
        telegram,
        username,
        truncate_raw_message(raw_message, max_chars),
    ]


class SheetsClient:
    """Синхронный клиент Google Sheets: добавляет строки через values.append."""

    def __init__(self, service: Any, spreadsheet_id: str, sheet_name: str) -> None:
        self._service = service
        self._spreadsheet_id = spreadsheet_id
        self._sheet_name = sheet_name

    @property
    def sheet_name(self) -> str:
        return self._sheet_name

    @property
    def range_name(self) -> str:
        escaped = self._sheet_name.replace("'", "''")
        return f"'{escaped}'!{APPEND_RANGE_COLUMNS}"

    def append_row(self, values: Sequence[str]) -> None:
        request = (
            self._service.spreadsheets()
            .values()
            .append(
                spreadsheetId=self._spreadsheet_id,
                range=self.range_name,
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": [list(values)]},
            )
        )
        request.execute(num_retries=APPEND_NUM_RETRIES)


def create_sheets_client(
    service_account_file: str | Path,
    spreadsheet_id: str,
    sheet_name: str,
) -> SheetsClient:
    """Создаёт клиент Google Sheets с авторизацией сервисного аккаунта."""
    credentials = Credentials.from_service_account_file(
        str(service_account_file),
        scopes=[SHEETS_SCOPE],
    )
    http = AuthorizedHttp(
        credentials,
        http=httplib2.Http(timeout=SHEETS_TIMEOUT_SECONDS),
    )
    service = build("sheets", "v4", http=http, cache_discovery=False)
    return SheetsClient(
        service=service,
        spreadsheet_id=spreadsheet_id,
        sheet_name=sheet_name,
    )


class SheetsService:
    """Асинхронная обёртка: последовательные вызовы клиента в отдельном потоке."""

    def __init__(self, client: AppendRowClient, sheet_name: str) -> None:
        self._client = client
        self._sheet_name = sheet_name
        self._lock = asyncio.Lock()

    @property
    def sheet_name(self) -> str:
        return self._sheet_name

    async def append_row(self, values: Sequence[str]) -> None:
        row = [str(value) for value in values]
        async with self._lock:
            try:
                await asyncio.to_thread(self._client.append_row, row)
            except Exception as exc:
                status = getattr(exc, "status_code", None) or getattr(
                    getattr(exc, "resp", None),
                    "status",
                    None,
                )
                suffix = f" (HTTP {status})" if status else ""
                logger.error(
                    "Не удалось добавить строку на лист «%s»: %s%s",
                    self._sheet_name,
                    type(exc).__name__,
                    suffix,
                )
                raise SheetsWriteError(
                    "Не удалось добавить строку в Google Таблицу",
                ) from exc
        logger.info("Строка добавлена на лист «%s»", self._sheet_name)
