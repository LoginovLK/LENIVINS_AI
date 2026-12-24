"""Обработчики сообщений Telegram-бота."""

from __future__ import annotations

import html
import logging
import re
from collections.abc import Sequence
from datetime import UTC, datetime

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, User

from .config import (
    DEFAULT_MAX_EMAILS_PER_MESSAGE,
    DEFAULT_MAX_RAW_MESSAGE_CHARS,
)
from .email_extract import extract_emails
from .sheets import SheetsService, build_row

logger = logging.getLogger(__name__)

EXAMPLE_EMAIL = "name@example.com"
MAX_REPLY_LENGTH = 3500

NO_EMAIL_TEXT = (
    "В сообщении не найден email. Отправьте адрес текстом, "
    f"например: {EXAMPLE_EMAIL}."
)
NON_TEXT_MESSAGE_TEXT = (
    "Принимаются только текстовые сообщения с email. "
    f"Отправьте адрес текстом, например: {EXAMPLE_EMAIL}."
)


def build_help_text(
    max_emails: int = DEFAULT_MAX_EMAILS_PER_MESSAGE,
    spreadsheet_url: str | None = None,
) -> str:
    """Текст приветствия и инструкции для /start и /help."""
    lines = [
        "Здравствуйте! Я сохраняю email-адреса в общую Google Таблицу.",
        "",
        f"Отправьте сообщение с email, например: {EXAMPLE_EMAIL}.",
        "Адрес будет добавлен новой строкой на лист «Задача 2».",
        "",
        f"В одном сообщении можно указать до {max_emails} адресов.",
    ]
    if spreadsheet_url:
        safe_url = html.escape(spreadsheet_url, quote=True)
        lines.extend(
            [
                "",
                f'Таблица с результатами: <a href="{safe_url}">открыть Google Таблицу</a>.',
            ],
        )
    return "\n".join(lines)


def build_confirmation_text(
    saved: Sequence[str],
    failed: Sequence[str],
    max_emails: int = DEFAULT_MAX_EMAILS_PER_MESSAGE,
    *,
    truncated: bool = False,
) -> str:
    """Текст ответа о результате сохранения адресов (HTML-экранирование)."""
    parts: list[str] = []
    if saved:
        parts.append(f"Сохранено адресов: {len(saved)}.")
        parts.extend(f"• {html.escape(address)}" for address in saved)
    if failed:
        if parts:
            parts.append("")
        parts.append("Не удалось сохранить:")
        parts.extend(f"• {html.escape(address)}" for address in failed)
        parts.append("Попробуйте отправить эти адреса ещё раз немного позже.")
    if not parts:
        return "Не удалось сохранить адреса. Попробуйте ещё раз немного позже."
    if truncated:
        parts.append("")
        parts.append(
            f"За одно сообщение обрабатывается не более {max_emails} адресов.",
        )
    return "\n".join(parts)


def fit_reply_text(text: str, max_length: int = MAX_REPLY_LENGTH) -> str:
    """Ограничивает длину ответа по строкам, не разрезая HTML-сущности."""
    if len(text) <= max_length:
        return text
    lines = text.splitlines()
    if len(lines) <= 1:
        candidate = text[: max_length - 1]
        candidate = re.sub(r"&[A-Za-z0-9#]*$", "", candidate)
        return candidate + "…"
    kept: list[str] = []
    total = 0
    for line in lines:
        added = len(line) + (1 if kept else 0)
        if total + added > max_length - 1:
            break
        kept.append(line)
        total += added
    if not kept:
        candidate = text[: max_length - 1]
        candidate = re.sub(r"&[A-Za-z0-9#]*$", "", candidate)
        return candidate + "…"
    return "\n".join(kept) + "…"


def describe_sender(user: User | None) -> tuple[str, str]:
    """Возвращает поля Telegram (@username или id:<id>) и имя пользователя."""
    if user is None:
        return "неизвестно", ""
    username = user.username or ""
    telegram = f"@{username}" if username else f"id:{user.id}"
    full_name = " ".join(
        part for part in (user.first_name, user.last_name) if part
    ).strip()
    return telegram, full_name


async def _handle_command(
    message: Message,
    sheets: SheetsService | None,
    max_emails_per_message: int,
    max_raw_message_chars: int,
    spreadsheet_url: str | None = None,
) -> None:
    text = message.text or ""
    if sheets is not None and extract_emails(text, max_emails=max_emails_per_message + 1):
        await handle_text(
            message,
            sheets,
            max_emails_per_message=max_emails_per_message,
            max_raw_message_chars=max_raw_message_chars,
        )
        return
    await message.answer(
        fit_reply_text(
            build_help_text(max_emails_per_message, spreadsheet_url),
        ),
    )


async def handle_start(
    message: Message,
    sheets: SheetsService | None = None,
    max_emails_per_message: int = DEFAULT_MAX_EMAILS_PER_MESSAGE,
    max_raw_message_chars: int = DEFAULT_MAX_RAW_MESSAGE_CHARS,
    spreadsheet_url: str | None = None,
) -> None:
    await _handle_command(
        message,
        sheets,
        max_emails_per_message,
        max_raw_message_chars,
        spreadsheet_url,
    )


async def handle_help(
    message: Message,
    sheets: SheetsService | None = None,
    max_emails_per_message: int = DEFAULT_MAX_EMAILS_PER_MESSAGE,
    max_raw_message_chars: int = DEFAULT_MAX_RAW_MESSAGE_CHARS,
    spreadsheet_url: str | None = None,
) -> None:
    await _handle_command(
        message,
        sheets,
        max_emails_per_message,
        max_raw_message_chars,
        spreadsheet_url,
    )


async def handle_text(
    message: Message,
    sheets: SheetsService,
    max_emails_per_message: int = DEFAULT_MAX_EMAILS_PER_MESSAGE,
    max_raw_message_chars: int = DEFAULT_MAX_RAW_MESSAGE_CHARS,
) -> None:
    text = message.text or ""
    emails = extract_emails(text, max_emails=max_emails_per_message + 1)
    truncated = len(emails) > max_emails_per_message
    if truncated:
        emails = emails[:max_emails_per_message]
    if not emails:
        await message.answer(NO_EMAIL_TEXT)
        return

    telegram, full_name = describe_sender(message.from_user)
    moment = datetime.now(UTC)
    saved: list[str] = []
    failed: list[str] = []
    for address in emails:
        row = build_row(
            email=address,
            telegram=telegram,
            username=full_name,
            raw_message=text,
            moment=moment,
            max_chars=max_raw_message_chars,
        )
        try:
            await sheets.append_row(row)
        except Exception as exc:  # noqa: BLE001 - обработка сбоя записи не должна ронять бота
            logger.warning(
                "Не удалось сохранить адрес в Google Таблицу: %s",
                type(exc).__name__,
            )
            failed.append(address)
        else:
            saved.append(address)

    reply = build_confirmation_text(
        saved,
        failed,
        max_emails_per_message,
        truncated=truncated,
    )
    await message.answer(fit_reply_text(reply))


async def handle_other(message: Message) -> None:
    await message.answer(NON_TEXT_MESSAGE_TEXT)


def create_router() -> Router:
    """Создаёт роутер с обработчиками сообщений."""
    router = Router(name="emails")
    router.message.register(handle_start, CommandStart())
    router.message.register(handle_help, Command("help"))
    router.message.register(handle_text, F.text)
    router.message.register(handle_other)
    return router
