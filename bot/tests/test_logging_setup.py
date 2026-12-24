"""Тесты настройки логирования и редакции секретов."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from app.logging_setup import REDACTED, RedactionFilter, setup_logging

VALID_TOKEN = "123456789:" + "A" * 35
OTHER_TOKEN = "987654321:" + "B" * 35


def test_redaction_filter_replaces_secrets_and_patterns() -> None:
    redaction = RedactionFilter(secrets=("custom-secret-value", VALID_TOKEN))

    text = (
        f"token={VALID_TOKEN} secret=custom-secret-value "
        f"url=https://api.telegram.org/bot{OTHER_TOKEN}/getMe "
        "Authorization: Bearer abc.def-123 "
        "oauth=ya29.a0AfH6SMBexample"
    )
    redacted = redaction.redact(text)

    assert VALID_TOKEN not in redacted
    assert OTHER_TOKEN not in redacted
    assert "custom-secret-value" not in redacted
    assert "abc.def-123" not in redacted
    assert "ya29.a0AfH6SMBexample" not in redacted
    assert redacted.count(REDACTED) >= 5
    assert "Authorization: Bearer [REDACTED]" in redacted


def test_setup_logging_writes_redacted_messages_to_file(
    tmp_path: Path,
) -> None:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    try:
        setup_logging(
            tmp_path,
            "INFO",
            secrets=(VALID_TOKEN, "custom-secret-value"),
        )
        logger = logging.getLogger("tests.redaction")
        logger.info("Токен: %s", VALID_TOKEN)
        logger.info("Секрет: %s", "custom-secret-value")
        logger.info("URL: https://api.telegram.org/bot%s/getMe", OTHER_TOKEN)
        logger.info("Header: Authorization: Bearer abc.def-123")
        for handler in root.handlers:
            handler.flush()

        content = (tmp_path / "bot.log").read_text(encoding="utf-8")
        assert VALID_TOKEN not in content
        assert OTHER_TOKEN not in content
        assert "custom-secret-value" not in content
        assert "abc.def-123" not in content
        assert REDACTED in content
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        root.setLevel(old_level)
        for handler in old_handlers:
            root.addHandler(handler)


def test_setup_logging_redacts_exception_traceback(tmp_path: Path) -> None:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    try:
        setup_logging(tmp_path, "DEBUG")
        logger = logging.getLogger("tests.exception")
        try:
            raise RuntimeError(f"boom {VALID_TOKEN}")
        except RuntimeError as exc:
            logger.exception("Ошибка", exc_info=exc)
        for handler in root.handlers:
            handler.flush()

        content = (tmp_path / "bot.log").read_text(encoding="utf-8")
        assert "RuntimeError" in content
        assert VALID_TOKEN not in content
        assert REDACTED in content
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        root.setLevel(old_level)
        for handler in old_handlers:
            root.addHandler(handler)


def test_setup_logging_respects_level_and_creates_dir(
    tmp_path: Path,
) -> None:
    root = logging.getLogger()
    old_handlers = list(root.handlers)
    old_level = root.level
    log_dir = tmp_path / "nested" / "logs"
    try:
        setup_logging(log_dir, "DEBUG")
        logger = logging.getLogger("tests.level")
        logger.debug("отладочное сообщение")
        for handler in root.handlers:
            handler.flush()

        content = (log_dir / "bot.log").read_text(encoding="utf-8")
        assert "DEBUG" in content
        assert "отладочное сообщение" in content
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        root.setLevel(old_level)
        for handler in old_handlers:
            root.addHandler(handler)


def test_setup_logging_rejects_unknown_level(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        setup_logging(tmp_path, "TRACE")


def test_redaction_filter_redacts_pem_key_and_truncated_remainder() -> None:
    redaction = RedactionFilter()
    full = (
        "-----BEGIN PRIVATE KEY-----\n"
        "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n"
        "-----END PRIVATE KEY-----"
    )
    truncated = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC"
    for text in (full, truncated):
        redacted = redaction.redact(text)
        assert "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC" not in redacted
        assert redacted == REDACTED
