"""Тесты клиента Google Sheets, форматирования строки и обёртки."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Sequence
from datetime import UTC, datetime

import pytest

from app.sheets import (
    SheetsClient,
    SheetsService,
    SheetsWriteError,
    build_row,
    format_timestamp_msk,
    truncate_raw_message,
)


class FakeRequest:
    def __init__(self, record: dict[str, object]) -> None:
        self._record = record

    def execute(self, *, num_retries: int = 0) -> dict[str, object]:
        self._record["num_retries"] = num_retries
        return {}


class FakeValues:
    def __init__(self, record: dict[str, object]) -> None:
        self._record = record

    def append(self, **kwargs: object) -> FakeRequest:
        self._record["append"] = kwargs
        return FakeRequest(self._record)


class FakeSpreadsheets:
    def __init__(self, record: dict[str, object]) -> None:
        self._record = record

    def values(self) -> FakeValues:
        return FakeValues(self._record)


class FakeService:
    def __init__(self, record: dict[str, object]) -> None:
        self._record = record

    def spreadsheets(self) -> FakeSpreadsheets:
        return FakeSpreadsheets(self._record)


class RecordingClient:
    def __init__(self) -> None:
        self.rows: list[list[str]] = []

    def append_row(self, values: Sequence[str]) -> None:
        self.rows.append(list(values))


class SlowRecordingClient:
    def __init__(self) -> None:
        self.max_active = 0
        self._active = 0
        self._guard = threading.Lock()
        self.rows: list[list[str]] = []

    def append_row(self, values: Sequence[str]) -> None:
        with self._guard:
            self._active += 1
            self.max_active = max(self.max_active, self._active)
        time.sleep(0.01)
        with self._guard:
            self._active -= 1
            self.rows.append(list(values))


class FailingClient:
    def append_row(self, values: Sequence[str]) -> None:
        raise RuntimeError("sheets unavailable")


def test_sheets_client_builds_append_request() -> None:
    record: dict[str, object] = {}
    client = SheetsClient(
        service=FakeService(record),
        spreadsheet_id="test-spreadsheet-id",
        sheet_name="Задача 2",
    )

    client.append_row(["24.12.2026 12:00:00", "a@example.com", "@user", "Имя", "текст"])

    append = record["append"]
    assert isinstance(append, dict)
    assert append["spreadsheetId"] == "test-spreadsheet-id"
    assert append["range"] == "'Задача 2'!A:E"
    assert append["valueInputOption"] == "RAW"
    assert append["insertDataOption"] == "INSERT_ROWS"
    assert append["body"] == {
        "values": [
            ["24.12.2026 12:00:00", "a@example.com", "@user", "Имя", "текст"],
        ],
    }
    assert record["num_retries"] == 3


def test_sheets_client_escapes_quotes_in_sheet_name() -> None:
    record: dict[str, object] = {}
    client = SheetsClient(
        service=FakeService(record),
        spreadsheet_id="test-spreadsheet-id",
        sheet_name="O'Brien",
    )
    assert client.range_name == "'O''Brien'!A:E"


def test_format_timestamp_msk_converts_from_utc() -> None:
    moment = datetime(2026, 12, 24, 21, 5, 9, tzinfo=UTC)
    assert format_timestamp_msk(moment) == "25.12.2026 00:05:09"


def test_format_timestamp_msk_treats_naive_as_utc() -> None:
    moment = datetime(2026, 1, 1, 22, 0, 0)
    assert format_timestamp_msk(moment) == "02.01.2026 01:00:00"


def test_truncate_raw_message_strips_and_cuts() -> None:
    assert truncate_raw_message("  abcdefghij  ", 5) == "abcde"
    assert truncate_raw_message("короткий", 500) == "короткий"
    assert truncate_raw_message("текст", 0) == ""


def test_build_row_format() -> None:
    moment = datetime(2026, 12, 24, 9, 0, 0, tzinfo=UTC)
    raw = "  Мой email: user@example.com, ещё немного текста для обрезки  "
    row = build_row(
        email="user@example.com",
        telegram="@test_user",
        username="Лев Логинов",
        raw_message=raw,
        moment=moment,
        max_chars=20,
    )
    assert row == [
        "24.12.2026 12:00:00",
        "user@example.com",
        "@test_user",
        "Лев Логинов",
        raw.strip()[:20],
    ]
    assert len(row[4]) == 20


@pytest.mark.asyncio
async def test_sheets_service_appends_via_inner_client() -> None:
    client = RecordingClient()
    service = SheetsService(client=client, sheet_name="Задача 2")

    await service.append_row(["1", "a@example.com", "@user", "Имя", "текст"])

    assert client.rows == [["1", "a@example.com", "@user", "Имя", "текст"]]
    assert service.sheet_name == "Задача 2"


@pytest.mark.asyncio
async def test_sheets_service_coerces_values_to_strings() -> None:
    client = RecordingClient()
    service = SheetsService(client=client, sheet_name="Задача 2")

    await service.append_row([1, "a@example.com"])  # type: ignore[list-item]

    assert client.rows == [["1", "a@example.com"]]


@pytest.mark.asyncio
async def test_sheets_service_wraps_errors() -> None:
    service = SheetsService(client=FailingClient(), sheet_name="Задача 2")

    with pytest.raises(SheetsWriteError):
        await service.append_row(["1", "a@example.com"])


@pytest.mark.asyncio
async def test_sheets_service_serializes_concurrent_appends() -> None:
    client = SlowRecordingClient()
    service = SheetsService(client=client, sheet_name="Задача 2")

    await asyncio.gather(
        service.append_row(["1", "a@example.com"]),
        service.append_row(["2", "b@example.com"]),
        service.append_row(["3", "c@example.com"]),
    )

    assert client.max_active == 1
    assert sorted(row[0] for row in client.rows) == ["1", "2", "3"]
