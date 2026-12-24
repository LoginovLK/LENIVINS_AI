"""Точка входа Telegram-бота: конфигурация, polling, graceful shutdown."""

from __future__ import annotations

import asyncio
import logging
import sys

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import ErrorEvent, Message

from .config import Config, ConfigError, load_config
from .handlers import create_router
from .health import heartbeat_loop
from .logging_setup import setup_logging
from .sheets import SHEETS_TIMEOUT_SECONDS, SheetsService, create_sheets_client

ERROR_REPLY_TEXT = (
    "Произошла внутренняя ошибка. Попробуйте отправить сообщение ещё раз."
)


def build_dispatcher(config: Config, sheets: SheetsService) -> Dispatcher:
    """Создаёт диспетчер, подключает роутер и зависимости обработчиков."""
    dispatcher = Dispatcher()
    dispatcher["sheets"] = sheets
    dispatcher["max_emails_per_message"] = config.max_emails_per_message
    dispatcher["max_raw_message_chars"] = config.max_raw_message_chars
    dispatcher["spreadsheet_url"] = (
        f"https://docs.google.com/spreadsheets/d/{config.google_spreadsheet_id}/edit"
    )
    dispatcher.include_router(create_router())
    dispatcher.errors.register(handle_error)
    return dispatcher


def _extract_message(event: ErrorEvent) -> Message | None:
    update = event.update
    candidate = getattr(update, "message", None)
    if isinstance(candidate, Message):
        return candidate
    if isinstance(update, Message):
        return update
    return None


async def handle_error(event: ErrorEvent) -> bool:
    """Обработчик ошибок диспетчера: логирует и отвечает нейтрально."""
    logger = logging.getLogger(__name__)
    logger.error(
        "Необработанная ошибка при обработке обновления",
        exc_info=event.exception,
    )
    message = _extract_message(event)
    if message is not None:
        try:
            await message.answer(ERROR_REPLY_TEXT)
        except Exception as exc:  # noqa: BLE001 - ответ об ошибке является best-effort
            logger.warning(
                "Не удалось отправить ответ об ошибке: %s",
                type(exc).__name__,
            )
    return True


async def _stop_heartbeat(task: asyncio.Task[None]) -> None:
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        logging.getLogger(__name__).error(
            "Фоновая задача heartbeat завершилась с ошибкой",
            exc_info=exc,
        )


async def _run(config: Config) -> None:
    logger = logging.getLogger(__name__)
    http_timeout = aiohttp.ClientTimeout(
        total=SHEETS_TIMEOUT_SECONDS,
        connect=10,
        sock_read=20,
    )
    http_session = aiohttp.ClientSession(timeout=http_timeout)
    bot: Bot | None = None
    try:
        sheets_client = create_sheets_client(
            service_account_file=config.google_service_account_file,
            spreadsheet_id=config.google_spreadsheet_id,
            sheet_name=config.google_sheet_name,
            session=http_session,
        )
        sheets = SheetsService(
            client=sheets_client,
            sheet_name=config.google_sheet_name,
        )
        bot = Bot(
            token=config.telegram_bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        dispatcher = build_dispatcher(config, sheets)
        heartbeat_task: asyncio.Task[None] = asyncio.create_task(
            heartbeat_loop(config.heartbeat_file),
            name="heartbeat",
        )
        logger.info("Запуск бота, лист «%s»", config.google_sheet_name)
        try:
            await dispatcher.start_polling(
                bot,
                allowed_updates=dispatcher.resolve_used_update_types(),
            )
        finally:
            await _stop_heartbeat(heartbeat_task)
    finally:
        try:
            if bot is not None:
                await bot.session.close()
        finally:
            await http_session.close()
            logger.info("Бот остановлен")


def main() -> int:
    try:
        config = load_config()
    except ConfigError as exc:
        print(f"Ошибка конфигурации: {exc}", file=sys.stderr)
        return 1

    setup_logging(
        config.log_dir,
        config.log_level,
        secrets=(config.telegram_bot_token,),
    )
    logger = logging.getLogger(__name__)
    try:
        asyncio.run(_run(config))
    except KeyboardInterrupt:
        logger.info("Получен сигнал прерывания, работа остановлена")
    except Exception as exc:
        logger.error("Критическая ошибка при работе бота", exc_info=exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
