"""Тесты загрузки и валидации конфигурации."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Config, ConfigError, load_config

ENV_NAMES = (
    "TELEGRAM_BOT_TOKEN",
    "GOOGLE_SPREADSHEET_ID",
    "GOOGLE_SHEET_NAME",
    "GOOGLE_SERVICE_ACCOUNT_FILE",
    "LOG_DIR",
    "LOG_LEVEL",
    "HEARTBEAT_FILE",
    "MAX_EMAILS_PER_MESSAGE",
    "MAX_RAW_MESSAGE_CHARS",
)

VALID_TOKEN = "123456789:" + "A" * 35
SPREADSHEET_ID = "spreadsheet-id-for-tests-123"


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def set_required(env: pytest.MonkeyPatch) -> None:
    env.setenv("TELEGRAM_BOT_TOKEN", VALID_TOKEN)
    env.setenv("GOOGLE_SPREADSHEET_ID", SPREADSHEET_ID)


def test_defaults(clean_env: pytest.MonkeyPatch) -> None:
    set_required(clean_env)
    config = load_config()

    assert config.google_sheet_name == "Задача 2"
    assert config.google_service_account_file == "/run/secrets/service-account.json"
    assert config.log_dir == "/var/log/lenivins"
    assert config.log_level == "INFO"
    assert config.heartbeat_file == str(Path("/var/log/lenivins") / "heartbeat")
    assert config.max_emails_per_message == 5
    assert config.max_raw_message_chars == 500


def test_custom_values(clean_env: pytest.MonkeyPatch) -> None:
    set_required(clean_env)
    clean_env.setenv("GOOGLE_SHEET_NAME", "Другой лист")
    clean_env.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "/secrets/key.json")
    clean_env.setenv("LOG_DIR", "/tmp/lenivins-logs")
    clean_env.setenv("LOG_LEVEL", "debug")
    clean_env.setenv("HEARTBEAT_FILE", "/tmp/custom-heartbeat")
    clean_env.setenv("MAX_EMAILS_PER_MESSAGE", "10")
    clean_env.setenv("MAX_RAW_MESSAGE_CHARS", "1000")

    config = load_config()

    assert config.google_sheet_name == "Другой лист"
    assert config.google_service_account_file == "/secrets/key.json"
    assert config.log_dir == "/tmp/lenivins-logs"
    assert config.log_level == "DEBUG"
    assert config.heartbeat_file == "/tmp/custom-heartbeat"
    assert config.max_emails_per_message == 10
    assert config.max_raw_message_chars == 1000


def test_empty_sheet_name_falls_back_to_default(
    clean_env: pytest.MonkeyPatch,
) -> None:
    set_required(clean_env)
    clean_env.setenv("GOOGLE_SHEET_NAME", "   ")
    assert load_config().google_sheet_name == "Задача 2"


def test_heartbeat_default_uses_custom_log_dir(
    clean_env: pytest.MonkeyPatch,
) -> None:
    set_required(clean_env)
    log_dir = "/tmp/lenivins-logs"
    clean_env.setenv("LOG_DIR", log_dir)
    assert load_config().heartbeat_file == str(Path(log_dir) / "heartbeat")


def test_missing_token_raises(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("GOOGLE_SPREADSHEET_ID", SPREADSHEET_ID)
    with pytest.raises(ConfigError, match="TELEGRAM_BOT_TOKEN"):
        load_config()


@pytest.mark.parametrize(
    "bad_token",
    [
        "not-a-token",
        "123:short",
        "123456789:" + "A" * 34,
        "abc456789:" + "A" * 35,
        "123456789:",
    ],
)
def test_invalid_token_format_raises_without_leaking_value(
    clean_env: pytest.MonkeyPatch,
    bad_token: str,
) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", bad_token)
    clean_env.setenv("GOOGLE_SPREADSHEET_ID", SPREADSHEET_ID)
    with pytest.raises(ConfigError) as error_info:
        load_config()
    message = str(error_info.value)
    assert "TELEGRAM_BOT_TOKEN" in message
    if bad_token:
        assert bad_token not in message


def test_invalid_spreadsheet_id_raises(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", VALID_TOKEN)
    clean_env.setenv("GOOGLE_SPREADSHEET_ID", "https://docs.google.com/spreadsheets/d/abc")
    with pytest.raises(ConfigError, match="GOOGLE_SPREADSHEET_ID"):
        load_config()


def test_missing_spreadsheet_id_raises(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", VALID_TOKEN)
    with pytest.raises(ConfigError, match="GOOGLE_SPREADSHEET_ID"):
        load_config()


def test_invalid_log_level_raises(clean_env: pytest.MonkeyPatch) -> None:
    set_required(clean_env)
    clean_env.setenv("LOG_LEVEL", "TRACE")
    with pytest.raises(ConfigError, match="LOG_LEVEL"):
        load_config()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_EMAILS_PER_MESSAGE", "0"),
        ("MAX_EMAILS_PER_MESSAGE", "-1"),
        ("MAX_EMAILS_PER_MESSAGE", "abc"),
        ("MAX_EMAILS_PER_MESSAGE", "1000"),
        ("MAX_RAW_MESSAGE_CHARS", "0"),
        ("MAX_RAW_MESSAGE_CHARS", "abc"),
        ("MAX_RAW_MESSAGE_CHARS", "100000"),
    ],
)
def test_invalid_limits_raise(
    clean_env: pytest.MonkeyPatch,
    name: str,
    value: str,
) -> None:
    set_required(clean_env)
    clean_env.setenv(name, value)
    with pytest.raises(ConfigError, match=name):
        load_config()


def test_token_and_spreadsheet_id_hidden_from_repr_and_str(
    clean_env: pytest.MonkeyPatch,
) -> None:
    set_required(clean_env)
    config = load_config()

    for text in (repr(config), str(config)):
        assert VALID_TOKEN not in text
        assert SPREADSHEET_ID not in text


def test_from_env_accepts_mapping_without_global_env() -> None:
    config = Config.from_env(
        {
            "TELEGRAM_BOT_TOKEN": VALID_TOKEN,
            "GOOGLE_SPREADSHEET_ID": SPREADSHEET_ID,
        },
    )
    assert config.google_sheet_name == "Задача 2"
