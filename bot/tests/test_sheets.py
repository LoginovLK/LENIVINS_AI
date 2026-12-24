"""Тесты асинхронного клиента Google Sheets, форматирования строки и обёртки."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Self

import aiohttp
import pytest

from app.sheets import (
    APPEND_MAX_ATTEMPTS,
    GoogleSheetsClient,
    SheetsService,
    SheetsWriteError,
    build_row,
    format_timestamp_msk,
    truncate_raw_message,
)


class FakeResponse:
    def __init__(
        self,
        status: int = 200,
        json_data: dict[str, Any] | None = None,
        text: str = "",
        headers: dict[str, str] | None = None,
        json_error: Exception | None = None,
    ) -> None:
        self.status = status
        self._json_data = json_data or {}
        self._text = text
        self.headers = headers or {}
        self._json_error = json_error

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self) -> dict[str, Any]:
        if self._json_error is not None:
            raise self._json_error
        return self._json_data

    async def text(self) -> str:
        return self._text


class FakeSession:
    def __init__(self, responses: Sequence[FakeResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        if not self._responses:
            raise AssertionError("unexpected HTTP request")
        return self._responses.pop(0)


class RecordingClient:
    def __init__(self) -> None:
        self.rows: list[list[str]] = []

    async def append_row(self, values: Sequence[str]) -> None:
        self.rows.append(list(values))


class SlowAsyncClient:
    def __init__(self) -> None:
        self.max_active = 0
        self._active = 0
        self.rows: list[list[str]] = []

    async def append_row(self, values: Sequence[str]) -> None:
        self._active += 1
        self.max_active = max(self.max_active, self._active)
        await asyncio.sleep(0.01)
        self._active -= 1
        self.rows.append(list(values))


class FailingClient:
    async def append_row(self, values: Sequence[str]) -> None:
        raise RuntimeError("sheets unavailable")


def make_client(session: FakeSession, **overrides: Any) -> GoogleSheetsClient:
    defaults: dict[str, Any] = {
        "service_account_email": "bot@example.com",
        "signer": object(),
        "encode_assertion": lambda signer, payload: "signed-assertion",
    }
    defaults.update(overrides)
    return GoogleSheetsClient(
        session=session,  # type: ignore[arg-type]
        spreadsheet_id="test-spreadsheet-id",
        sheet_name="Задача 2",
        **defaults,
    )


def token_response(token: str = "ya29.test-token") -> FakeResponse:
    return FakeResponse(
        200,
        {"access_token": token, "expires_in": 3600},
    )


def test_format_timestamp_msk_converts_from_utc() -> None:
    moment = datetime(2026, 12, 24, 21, 5, 9, tzinfo=UTC)
    assert format_timestamp_msk(moment) == "25.12.2026 00:05:09"


def test_truncate_raw_message() -> None:
    assert truncate_raw_message("  1234567890  ", 5) == "12345"
    assert truncate_raw_message("text", 0) == ""


def test_build_row_format() -> None:
    moment = datetime(2026, 12, 24, 9, 0, 0, tzinfo=UTC)
    raw = "  Мой email: user@example.com, ещё немного текста для обрезки  "
    row = build_row(
        email="user@example.com",
        telegram="@user",
        username="Имя",
        raw_message=raw,
        moment=moment,
        max_chars=20,
    )
    assert row == [
        "24.12.2026 12:00:00",
        "user@example.com",
        "@user",
        "Имя",
        "Мой email: user@exam",
    ]


def test_sheets_client_escapes_quotes_in_sheet_name() -> None:
    client = make_client(FakeSession([]))
    assert client.range_name == "'Задача 2'!A:E"
    quoted = GoogleSheetsClient(
        session=FakeSession([]),  # type: ignore[arg-type]
        spreadsheet_id="id",
        sheet_name="O'Brien",
        service_account_email="bot@example.com",
        signer=object(),
    )
    assert quoted.range_name == "'O''Brien'!A:E"


@pytest.mark.asyncio
async def test_append_row_fetches_token_and_posts_values() -> None:
    session = FakeSession([token_response(), FakeResponse(200, {"ok": True})])
    client = make_client(session)

    await client.append_row(
        ["24.12.2026 12:00:00", "a@example.com", "@user", "Имя", "текст"],
    )

    assert len(session.calls) == 2
    token_call, append_call = session.calls
    assert token_call["url"] == "https://oauth2.googleapis.com/token"
    assert token_call["data"]["grant_type"] == (
        "urn:ietf:params:oauth:grant-type:jwt-bearer"
    )
    assert token_call["data"]["assertion"] == "signed-assertion"

    assert append_call["url"].startswith(
        "https://sheets.googleapis.com/v4/spreadsheets/"
        "test-spreadsheet-id/values/",
    )
    assert append_call["url"].endswith(":append")
    assert "%D0%97%D0%B0%D0%B4%D0%B0%D1%87%D0%B0%202" in append_call["url"]
    assert append_call["params"] == {
        "valueInputOption": "RAW",
        "insertDataOption": "INSERT_ROWS",
    }
    assert append_call["json"] == {
        "values": [
            ["24.12.2026 12:00:00", "a@example.com", "@user", "Имя", "текст"],
        ],
    }
    assert append_call["headers"] == {"Authorization": "Bearer ya29.test-token"}


@pytest.mark.asyncio
async def test_access_token_is_cached_between_appends() -> None:
    now = [100.0]
    session = FakeSession(
        [
            token_response(),
            FakeResponse(200, {}),
            FakeResponse(200, {}),
        ],
    )
    client = make_client(session, clock=lambda: now[0])

    await client.append_row(["row-1"])
    now[0] = 200.0
    await client.append_row(["row-2"])

    assert len(session.calls) == 3
    assert session.calls[0]["url"] == "https://oauth2.googleapis.com/token"
    assert session.calls[1]["url"].endswith(":append")
    assert session.calls[2]["url"].endswith(":append")


@pytest.mark.asyncio
async def test_401_refreshes_token_and_retries() -> None:
    session = FakeSession(
        [
            token_response("ya29.first-token"),
            FakeResponse(401, text="unauthorized"),
            token_response("ya29.second-token"),
            FakeResponse(200, {"ok": True}),
        ],
    )
    client = make_client(session)

    await client.append_row(["row"])

    assert len(session.calls) == 4
    assert session.calls[1]["headers"]["Authorization"] == (
        "Bearer ya29.first-token"
    )
    assert session.calls[3]["url"].endswith(":append")
    assert session.calls[3]["headers"]["Authorization"] == (
        "Bearer ya29.second-token"
    )


@pytest.mark.asyncio
async def test_token_endpoint_retries_on_429() -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    session = FakeSession(
        [
            FakeResponse(429, headers={"Retry-After": "1"}),
            token_response(),
            FakeResponse(200, {"ok": True}),
        ],
    )
    client = make_client(session, sleep=fake_sleep)

    await client.append_row(["row"])

    assert sleeps == [1.0]
    assert len(session.calls) == 3
    assert session.calls[0]["url"] == "https://oauth2.googleapis.com/token"
    assert session.calls[1]["url"] == "https://oauth2.googleapis.com/token"


@pytest.mark.asyncio
async def test_token_with_invalid_expires_in_uses_default() -> None:
    session = FakeSession(
        [
            FakeResponse(
                200,
                {"access_token": "ya29.test-token", "expires_in": "soon"},
            ),
            FakeResponse(200, {"ok": True}),
        ],
    )
    client = make_client(session)

    await client.append_row(["row"])

    assert len(session.calls) == 2


@pytest.mark.asyncio
async def test_append_200_with_invalid_json_is_success() -> None:
    session = FakeSession(
        [
            token_response(),
            FakeResponse(200, json_error=ValueError("invalid json")),
        ],
    )
    client = make_client(session)

    await client.append_row(["row"])

    assert len(session.calls) == 2


@pytest.mark.asyncio
async def test_token_endpoint_non_retryable_status_raises() -> None:
    session = FakeSession([FakeResponse(400, text="invalid grant")])
    client = make_client(session)

    with pytest.raises(SheetsWriteError, match="Google OAuth вернул HTTP 400"):
        await client.append_row(["row"])


@pytest.mark.asyncio
async def test_token_endpoint_network_error_retries_then_raises() -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    def failing_post(url: str, **kwargs: Any) -> Any:
        raise aiohttp.ClientConnectionError("token endpoint down")

    class FailingSession:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def post(self, url: str, **kwargs: Any) -> Any:
            self.calls.append(url)
            return failing_post(url, **kwargs)

    session = FailingSession()
    client = make_client(session, sleep=fake_sleep)  # type: ignore[arg-type]

    with pytest.raises(SheetsWriteError, match="Не удалось получить токен"):
        await client.append_row(["row"])

    assert len(session.calls) == APPEND_MAX_ATTEMPTS
    assert len(sleeps) == APPEND_MAX_ATTEMPTS - 1


@pytest.mark.asyncio
async def test_429_retries_with_retry_after() -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    session = FakeSession(
        [
            token_response(),
            FakeResponse(429, headers={"Retry-After": "2"}),
            FakeResponse(200, {"ok": True}),
        ],
    )
    client = make_client(session, sleep=fake_sleep)

    await client.append_row(["row"])

    assert sleeps == [2.0]
    assert len(session.calls) == 3


@pytest.mark.asyncio
async def test_non_retryable_status_raises() -> None:
    session = FakeSession(
        [token_response(), FakeResponse(400, text="bad request")],
    )
    client = make_client(session)

    with pytest.raises(SheetsWriteError, match="HTTP 400"):
        await client.append_row(["row"])


@pytest.mark.asyncio
async def test_network_error_retries_then_raises() -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    session = FakeSession([token_response()])

    original_post = session.post

    def failing_post(url: str, **kwargs: Any) -> Any:
        if url.endswith(":append"):
            session.calls.append({"url": url, **kwargs})
            raise aiohttp.ClientConnectionError("network down")
        return original_post(url, **kwargs)

    session.post = failing_post  # type: ignore[method-assign]
    client = make_client(session, sleep=fake_sleep)

    with pytest.raises(SheetsWriteError, match="Сетевая ошибка"):
        await client.append_row(["row"])

    assert len(sleeps) == APPEND_MAX_ATTEMPTS - 1


@pytest.mark.asyncio
async def test_sheets_service_serializes_calls() -> None:
    client = SlowAsyncClient()
    service = SheetsService(client, "Задача 2")

    await asyncio.gather(
        service.append_row(["one"]),
        service.append_row(["two"]),
    )

    assert client.max_active == 1
    assert client.rows == [["one"], ["two"]]


@pytest.mark.asyncio
async def test_sheets_service_wraps_unexpected_errors() -> None:
    service = SheetsService(FailingClient(), "Задача 2")

    with pytest.raises(SheetsWriteError):
        await service.append_row(["row"])


@pytest.mark.asyncio
async def test_sheets_service_passes_rows() -> None:
    client = RecordingClient()
    service = SheetsService(client, "Задача 2")

    await service.append_row(["a@example.com"])

    assert client.rows == [["a@example.com"]]
