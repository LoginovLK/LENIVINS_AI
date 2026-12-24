"""Асинхронный клиент Google Sheets API (values.append) через aiohttp."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

import aiohttp
from google.auth import jwt
from google.oauth2 import service_account

from .config import DEFAULT_MAX_RAW_MESSAGE_CHARS

SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
TOKEN_URI = "https://oauth2.googleapis.com/token"
SHEETS_API_BASE = "https://sheets.googleapis.com/v4/spreadsheets"
APPEND_RANGE_COLUMNS = "A:E"
APPEND_MAX_ATTEMPTS = 3
SHEETS_TIMEOUT_SECONDS = 30
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MSK = timezone(timedelta(hours=3), name="MSK")

logger = logging.getLogger(__name__)


class SheetsWriteError(RuntimeError):
    """Не удалось добавить строку в Google Таблицу."""


class AppendRowClient(Protocol):
    async def append_row(self, values: Sequence[str]) -> None:
        """Асинхронно добавляет строку на лист."""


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


def _encode_assertion(signer: Any, payload: dict[str, Any]) -> str:
    encoded = jwt.encode(signer, payload)
    if isinstance(encoded, bytes):
        return encoded.decode("utf-8")
    return str(encoded)


class GoogleSheetsClient:
    """Асинхронный клиент: JWT сервисного аккаунта + REST values.append."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        spreadsheet_id: str,
        sheet_name: str,
        *,
        service_account_email: str,
        signer: Any,
        token_uri: str = TOKEN_URI,
        api_base: str = SHEETS_API_BASE,
        encode_assertion: Callable[[Any, dict[str, Any]], str] = _encode_assertion,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        max_attempts: int = APPEND_MAX_ATTEMPTS,
    ) -> None:
        self._session = session
        self._spreadsheet_id = spreadsheet_id
        self._sheet_name = sheet_name
        self._service_account_email = service_account_email
        self._signer = signer
        self._token_uri = token_uri
        self._api_base = api_base.rstrip("/")
        self._encode_assertion = encode_assertion
        self._clock = clock
        self._sleep = sleep
        self._max_attempts = max(1, max_attempts)
        self._token: str | None = None
        self._token_expires_at = 0.0
        self._token_lock = asyncio.Lock()

    @property
    def sheet_name(self) -> str:
        return self._sheet_name

    @property
    def range_name(self) -> str:
        escaped = self._sheet_name.replace("'", "''")
        return f"'{escaped}'!{APPEND_RANGE_COLUMNS}"

    def invalidate_token(self) -> None:
        self._token = None
        self._token_expires_at = 0.0

    async def _fetch_access_token(self) -> None:
        now = int(time.time())
        payload = {
            "iss": self._service_account_email,
            "scope": SHEETS_SCOPE,
            "aud": self._token_uri,
            "iat": now,
            "exp": now + 3600,
        }
        assertion = self._encode_assertion(self._signer, payload)
        data: dict[str, Any] | None = None
        for attempt in range(self._max_attempts):
            try:
                async with self._session.post(
                    self._token_uri,
                    data={
                        "grant_type": (
                            "urn:ietf:params:oauth:grant-type:jwt-bearer"
                        ),
                        "assertion": assertion,
                    },
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        break
                    if (
                        response.status in RETRY_STATUSES
                        and attempt < self._max_attempts - 1
                    ):
                        logger.warning(
                            "Google OAuth вернул HTTP %s, повтор %s из %s",
                            response.status,
                            attempt + 2,
                            self._max_attempts,
                        )
                        await self._sleep(
                            self._retry_after(response)
                            or self._backoff(attempt),
                        )
                        continue
                    raise SheetsWriteError(
                        f"Google OAuth вернул HTTP {response.status}",
                    )
            except SheetsWriteError:
                raise
            except (TimeoutError, aiohttp.ClientError, ValueError) as exc:
                if attempt < self._max_attempts - 1:
                    await self._sleep(self._backoff(attempt))
                    continue
                logger.error(
                    "Не удалось получить токен Google: %s",
                    type(exc).__name__,
                )
                raise SheetsWriteError(
                    "Не удалось получить токен Google",
                ) from exc

        if data is None:
            raise SheetsWriteError("Не удалось получить токен Google")
        token = data.get("access_token")
        if not token:
            raise SheetsWriteError("Google OAuth не вернул access_token")
        try:
            expires_in = int(data.get("expires_in", 3600))
        except (TypeError, ValueError):
            expires_in = 3600
        self._token = str(token)
        self._token_expires_at = self._clock() + max(60, expires_in)

    async def _access_token(self) -> str:
        if self._token and self._clock() < self._token_expires_at - 60:
            return self._token
        async with self._token_lock:
            if self._token and self._clock() < self._token_expires_at - 60:
                return self._token
            await self._fetch_access_token()
        assert self._token is not None
        return self._token

    async def append_row(self, values: Sequence[str]) -> None:
        row = [str(value) for value in values]
        range_encoded = quote(self.range_name, safe="")
        url = f"{self._api_base}/{self._spreadsheet_id}/values/{range_encoded}:append"
        params = {
            "valueInputOption": "RAW",
            "insertDataOption": "INSERT_ROWS",
        }
        last_error: Exception | None = None
        for attempt in range(self._max_attempts):
            token = await self._access_token()
            headers = {"Authorization": f"Bearer {token}"}
            try:
                async with self._session.post(
                    url,
                    params=params,
                    json={"values": [row]},
                    headers=headers,
                ) as response:
                    if response.status == 200:
                        try:
                            await response.json()
                        except (
                            TimeoutError,
                            aiohttp.ClientError,
                            ValueError,
                        ):
                            logger.warning(
                                "Тело ответа Google Sheets HTTP 200 "
                                "не прочитано; строка считается добавленной",
                            )
                        return
                    if response.status == 401:
                        self.invalidate_token()
                        last_error = SheetsWriteError(
                            "Google Sheets вернул HTTP 401",
                        )
                        if attempt < self._max_attempts - 1:
                            logger.warning(
                                "Google Sheets вернул HTTP 401, "
                                "обновление токена",
                            )
                            continue
                        logger.error("Google Sheets вернул HTTP 401")
                        break
                    if (
                        response.status in RETRY_STATUSES
                        and attempt < self._max_attempts - 1
                    ):
                        logger.warning(
                            "Google Sheets вернул HTTP %s, повтор %s из %s",
                            response.status,
                            attempt + 2,
                            self._max_attempts,
                        )
                        retry_after = self._retry_after(response)
                        await self._sleep(retry_after or self._backoff(attempt))
                        continue
                    logger.error(
                        "Google Sheets вернул HTTP %s",
                        response.status,
                    )
                    raise SheetsWriteError(
                        f"Google Sheets вернул HTTP {response.status}",
                    )
            except SheetsWriteError:
                raise
            except (TimeoutError, aiohttp.ClientError) as exc:
                last_error = exc
                if attempt < self._max_attempts - 1:
                    await self._sleep(self._backoff(attempt))
                    continue
                logger.error(
                    "Сетевая ошибка Google Sheets: %s",
                    type(exc).__name__,
                )
                raise SheetsWriteError(
                    "Сетевая ошибка при обращении к Google Sheets",
                ) from exc

        if isinstance(last_error, SheetsWriteError):
            raise last_error
        raise SheetsWriteError("Не удалось добавить строку в Google Таблицу")

    @staticmethod
    def _backoff(attempt: int) -> float:
        return min(2.0, 0.5 * (2 ** attempt))

    @staticmethod
    def _retry_after(response: Any) -> float | None:
        headers = getattr(response, "headers", None)
        if not headers:
            return None
        raw = headers.get("Retry-After")
        if raw is None:
            return None
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return None
        return min(5.0, max(0.0, value))


def create_sheets_client(
    service_account_file: str | Path,
    spreadsheet_id: str,
    sheet_name: str,
    session: aiohttp.ClientSession,
) -> GoogleSheetsClient:
    """Создаёт асинхронный клиент Google Sheets для сервисного аккаунта."""
    credentials = service_account.Credentials.from_service_account_file(
        str(service_account_file),
        scopes=[SHEETS_SCOPE],
    )
    return GoogleSheetsClient(
        session=session,
        spreadsheet_id=spreadsheet_id,
        sheet_name=sheet_name,
        service_account_email=credentials.service_account_email,
        signer=credentials.signer,
    )


class SheetsService:
    """Сериализует записи и преобразует ошибки клиента в SheetsWriteError."""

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
                await self._client.append_row(row)
            except SheetsWriteError as exc:
                logger.error(
                    "Не удалось добавить строку на лист «%s»: %s",
                    self._sheet_name,
                    exc,
                )
                raise
            except Exception as exc:
                logger.error(
                    "Не удалось добавить строку на лист «%s»: %s",
                    self._sheet_name,
                    type(exc).__name__,
                )
                raise SheetsWriteError(
                    "Не удалось добавить строку в Google Таблицу",
                ) from exc
        logger.info("Строка добавлена на лист «%s»", self._sheet_name)
