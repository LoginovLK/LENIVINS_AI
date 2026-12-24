"""Тесты heartbeat и healthcheck."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from app.health import (
    DEFAULT_HEARTBEAT_FILE,
    HEARTBEAT_MAX_AGE_SECONDS,
    heartbeat_age_seconds,
    is_heartbeat_fresh,
    write_heartbeat,
)
from app.healthcheck import main


def test_write_heartbeat_creates_file_and_parents(tmp_path: Path) -> None:
    target = tmp_path / "logs" / "nested" / "heartbeat"

    write_heartbeat(target)

    assert target.exists()
    assert target.read_text(encoding="utf-8").strip().isdigit()
    leftovers = list(target.parent.glob(".*.tmp"))
    assert leftovers == []


def test_fresh_heartbeat_detected(tmp_path: Path) -> None:
    target = tmp_path / "heartbeat"
    write_heartbeat(target)

    assert heartbeat_age_seconds(target) is not None
    assert is_heartbeat_fresh(target) is True


def test_old_heartbeat_rejected(tmp_path: Path) -> None:
    target = tmp_path / "heartbeat"
    write_heartbeat(target)
    old_time = time.time() - HEARTBEAT_MAX_AGE_SECONDS - 30
    os.utime(target, (old_time, old_time))

    assert is_heartbeat_fresh(target) is False


def test_missing_heartbeat_rejected(tmp_path: Path) -> None:
    target = tmp_path / "missing-heartbeat"

    assert heartbeat_age_seconds(target) is None
    assert is_heartbeat_fresh(target) is False


def test_heartbeat_boundary(tmp_path: Path) -> None:
    target = tmp_path / "heartbeat"
    target.write_text("0\n", encoding="utf-8")
    mtime = 1_000_000.0
    os.utime(target, (mtime, mtime))

    assert is_heartbeat_fresh(target, now=mtime + 90.0) is True
    assert is_heartbeat_fresh(target, now=mtime + 90.1) is False


def test_healthcheck_returns_zero_for_fresh(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "heartbeat"
    write_heartbeat(target)
    monkeypatch.setenv("HEARTBEAT_FILE", str(target))

    assert main() == 0
    captured = capsys.readouterr()
    assert "ok" in captured.out


def test_healthcheck_returns_one_for_old(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "heartbeat"
    write_heartbeat(target)
    old_time = time.time() - HEARTBEAT_MAX_AGE_SECONDS - 30
    os.utime(target, (old_time, old_time))
    monkeypatch.setenv("HEARTBEAT_FILE", str(target))

    assert main() == 1
    captured = capsys.readouterr()
    assert "устарел" in captured.err


def test_healthcheck_returns_one_for_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("HEARTBEAT_FILE", str(tmp_path / "missing"))

    assert main() == 1
    captured = capsys.readouterr()
    assert "не найден" in captured.err


def test_default_heartbeat_path_constant() -> None:
    assert DEFAULT_HEARTBEAT_FILE == "/var/log/lenivins/heartbeat"


def test_healthcheck_uses_log_dir_when_heartbeat_file_unset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HEARTBEAT_FILE", raising=False)
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    write_heartbeat(tmp_path / "heartbeat")

    assert main() == 0
