"""Тесты обработчиков Telegram-бота без реальной сети."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

import pytest

from app.handlers import (
    MAX_REPLY_LENGTH,
    NO_EMAIL_TEXT,
    build_confirmation_text,
    build_help_text,
    create_router,
    fit_reply_text,
    handle_help,
    handle_other,
    handle_start,
    handle_text,
)

TIMESTAMP_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}$")
_UNSET = object()


class FakeUser:
    def __init__(
        self,
        user_id: int = 42,
        username: str | None = "tester",
        first_name: str | None = "Лев",
        last_name: str | None = "Логинов",
    ) -> None:
        self.id = user_id
        self.username = username
        self.first_name = first_name
        self.last_name = last_name


class FakeMessage:
    def __init__(
        self,
        text: str | None,
        user: Any = _UNSET,
    ) -> None:
        self.text = text
        self.from_user = FakeUser() if user is _UNSET else user
        self.replies: list[str] = []

    async def answer(self, text: str, **kwargs: Any) -> None:
        self.replies.append(text)


class FakeSheets:
    def __init__(self, failing: set[str] | None = None) -> None:
        self.rows: list[list[str]] = []
        self.failing = failing or set()

    async def append_row(self, values: Sequence[str]) -> None:
        row = list(values)
        if len(row) > 1 and row[1] in self.failing:
            raise RuntimeError("sheets unavailable")
        self.rows.append(row)


@pytest.mark.asyncio
async def test_text_with_email_saves_row_and_confirms() -> None:
    message = FakeMessage("Мой email: user@example.com")
    sheets = FakeSheets()

    await handle_text(message, sheets)  # type: ignore[arg-type]

    assert len(sheets.rows) == 1
    row = sheets.rows[0]
    assert len(row) == 5
    assert TIMESTAMP_RE.match(row[0])
    assert row[1] == "user@example.com"
    assert row[2] == "@tester"
    assert row[3] == "Лев Логинов"
    assert row[4] == "Мой email: user@example.com"
    assert len(message.replies) == 1
    assert "user@example.com" in message.replies[0]
    assert "Сохранено" in message.replies[0]


@pytest.mark.asyncio
async def test_multiple_emails_add_multiple_rows() -> None:
    message = FakeMessage("first@example.com и second@example.org")
    sheets = FakeSheets()

    await handle_text(message, sheets)  # type: ignore[arg-type]

    assert [row[1] for row in sheets.rows] == [
        "first@example.com",
        "second@example.org",
    ]
    assert len(message.replies) == 1
    assert "first@example.com" in message.replies[0]
    assert "second@example.org" in message.replies[0]


@pytest.mark.asyncio
async def test_duplicates_and_limit() -> None:
    message = FakeMessage(
        "one@example.com, ONE@example.com, two@example.org, three@example.com",
    )
    sheets = FakeSheets()

    await handle_text(
        message,  # type: ignore[arg-type]
        sheets,
        max_emails_per_message=2,
    )

    assert [row[1] for row in sheets.rows] == [
        "one@example.com",
        "two@example.org",
    ]
    assert "не более 2 адресов" in message.replies[0]


@pytest.mark.asyncio
async def test_text_without_email_does_not_append_and_gives_hint() -> None:
    message = FakeMessage("Привет, как дела?")
    sheets = FakeSheets()

    await handle_text(message, sheets)  # type: ignore[arg-type]

    assert sheets.rows == []
    assert message.replies == [NO_EMAIL_TEXT]
    assert "name@example.com" in message.replies[0]


@pytest.mark.asyncio
async def test_non_text_message_gives_hint() -> None:
    message = FakeMessage(None)
    sheets = FakeSheets()

    await handle_other(message)  # type: ignore[arg-type]

    assert sheets.rows == []
    assert len(message.replies) == 1
    assert "только текстовые" in message.replies[0]
    assert "name@example.com" in message.replies[0]


@pytest.mark.asyncio
async def test_append_error_returns_neutral_reply_without_crashing() -> None:
    message = FakeMessage("bad@example.com")
    sheets = FakeSheets(failing={"bad@example.com"})

    await handle_text(message, sheets)  # type: ignore[arg-type]

    assert sheets.rows == []
    assert len(message.replies) == 1
    reply = message.replies[0]
    assert "Не удалось сохранить" in reply
    assert "bad@example.com" in reply
    assert "sheets unavailable" not in reply
    assert "RuntimeError" not in reply


@pytest.mark.asyncio
async def test_partial_failure_reports_saved_and_failed() -> None:
    message = FakeMessage("ok@example.com bad@example.com")
    sheets = FakeSheets(failing={"bad@example.com"})

    await handle_text(message, sheets)  # type: ignore[arg-type]

    assert [row[1] for row in sheets.rows] == ["ok@example.com"]
    reply = message.replies[0]
    assert "ok@example.com" in reply
    assert "bad@example.com" in reply
    assert "Сохранено" in reply
    assert "Не удалось сохранить" in reply


@pytest.mark.asyncio
async def test_sender_without_username_uses_id() -> None:
    message = FakeMessage(
        "user@example.com",
        user=FakeUser(user_id=777, username=None, first_name="Анна", last_name=None),
    )
    sheets = FakeSheets()

    await handle_text(message, sheets)  # type: ignore[arg-type]

    row = sheets.rows[0]
    assert row[2] == "id:777"
    assert row[3] == "Анна"


@pytest.mark.asyncio
async def test_raw_message_truncated_to_limit() -> None:
    text = "contact: user@example.com and some long trailing text"
    message = FakeMessage(text)
    sheets = FakeSheets()

    await handle_text(
        message,  # type: ignore[arg-type]
        sheets,
        max_raw_message_chars=10,
    )

    assert sheets.rows[0][4] == text[:10]


@pytest.mark.asyncio
async def test_start_and_help_reply_with_instructions() -> None:
    start_message = FakeMessage("/start")
    help_message = FakeMessage("/help")
    url = "https://docs.google.com/spreadsheets/d/test-id/edit"

    await handle_start(start_message, spreadsheet_url=url)  # type: ignore[arg-type]
    await handle_help(
        help_message,
        max_emails_per_message=7,
        spreadsheet_url=url,
    )  # type: ignore[arg-type]

    assert "name@example.com" in start_message.replies[0]
    assert "Задача 2" in start_message.replies[0]
    assert f'href="{url}"' in start_message.replies[0]
    assert "до 7 адресов" in help_message.replies[0]
    assert f'href="{url}"' in help_message.replies[0]


def test_confirmation_text_escapes_html() -> None:
    text = build_confirmation_text(["<b>@example.com"], ["a&b@example.com"], 5)
    assert "&lt;b&gt;@example.com" in text
    assert "<b>" not in text
    assert "a&amp;b@example.com" in text


def test_fit_reply_text_limits_length() -> None:
    long_text = "x" * (MAX_REPLY_LENGTH + 100)
    fitted = fit_reply_text(long_text)
    assert len(fitted) == MAX_REPLY_LENGTH
    assert fitted.endswith("…")
    assert fit_reply_text("коротко") == "коротко"


def test_create_router_registers_message_handlers() -> None:
    router = create_router()
    assert len(router.message.handlers) == 4


@pytest.mark.asyncio
async def test_start_with_email_saves_row() -> None:
    message = FakeMessage("/start user@example.com")
    sheets = FakeSheets()

    await handle_start(message, sheets)  # type: ignore[arg-type]

    assert [row[1] for row in sheets.rows] == ["user@example.com"]
    assert "Сохранено" in message.replies[0]


@pytest.mark.asyncio
async def test_exact_limit_has_no_truncation_note() -> None:
    message = FakeMessage("one@example.com two@example.org")
    sheets = FakeSheets()

    await handle_text(message, sheets, max_emails_per_message=2)  # type: ignore[arg-type]

    assert len(sheets.rows) == 2
    assert "не более" not in message.replies[0]


def test_fit_reply_text_multiline_keeps_whole_lines() -> None:
    text = "первая строка\nвторая строка &amp; ещё\nтретья"
    fitted = fit_reply_text(text, max_length=40)
    assert fitted.endswith("…")
    assert "&amp;…" not in fitted
    assert len(fitted) <= 40


def test_help_text_escapes_spreadsheet_url() -> None:
    url = 'https://example.com/?a=1&b="x"'

    text = build_help_text(5, url)

    assert "&amp;" in text
    assert "&quot;" in text
    assert '"x"' not in text


def test_dispatcher_exposes_spreadsheet_url() -> None:
    from types import SimpleNamespace

    from app.main import build_dispatcher

    config = SimpleNamespace(
        max_emails_per_message=5,
        max_raw_message_chars=500,
        google_spreadsheet_id="test-sheet-id",
    )
    dispatcher = build_dispatcher(config, object())  # type: ignore[arg-type]

    assert dispatcher["spreadsheet_url"] == (
        "https://docs.google.com/spreadsheets/d/test-sheet-id/edit"
    )
