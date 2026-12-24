"""Тесты извлечения и валидации email."""

from __future__ import annotations

import pytest

from app.email_extract import extract_emails


def test_extracts_simple_email() -> None:
    assert extract_emails("Отправьте на name@example.com") == ["name@example.com"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("user.name+tag@sub.example.co.uk", ["user.name+tag@sub.example.co.uk"]),
        ("user_name-1@Example.COM", ["user_name-1@example.com"]),
        (
            "A.B-c_d@Sub.Example.Com",
            ["A.B-c_d@sub.example.com"],
        ),
        (
            "Отправьте на name@example.com.",
            ["name@example.com"],
        ),
        (
            "Почта: user@example.ru; ещё one@two.org\nи last@example.com",
            ["user@example.ru", "one@two.org", "last@example.com"],
        ),
        (
            "mailto:user@example.com",
            ["user@example.com"],
        ),
        (
            "user@sub.xn--p1ai",
            ["user@sub.рф"],
        ),
    ],
)
def test_valid_emails_normalized(text: str, expected: list[str]) -> None:
    assert extract_emails(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "просто текст без адреса",
        "a@b",
        "user@example",
        "user@ example.com",
        "user @example.com",
        "user@exam ple.com",
        "user@@example.com",
        ".user@example.com",
        "user.@example.com",
        "user@example.com.x",
        "user@example.com-x",
        "user@-example.com",
        "user@example-.com",
        "user@example..com",
        "foo@bar.test",
    ],
)
def test_invalid_or_garbage_not_extracted(text: str) -> None:
    assert extract_emails(text) == []


def test_deduplicates_case_insensitive_preserving_first_local_case() -> None:
    text = "User@Example.COM, user@example.com, USER@EXAMPLE.COM"
    assert extract_emails(text) == ["User@example.com"]


def test_deduplicates_keeps_order() -> None:
    text = "b@example.com a@example.com B@example.com c@example.com"
    assert extract_emails(text) == [
        "b@example.com",
        "a@example.com",
        "c@example.com",
    ]


def test_respects_max_emails_limit() -> None:
    text = " ".join(f"user{i}@example.com" for i in range(1, 8))
    assert extract_emails(text, max_emails=3) == [
        "user1@example.com",
        "user2@example.com",
        "user3@example.com",
    ]


def test_limit_counts_only_unique_valid_emails() -> None:
    text = (
        "invalid@, user@example.com, USER@example.com, "
        "second@example.org, third@example.com"
    )
    assert extract_emails(text, max_emails=2) == [
        "user@example.com",
        "second@example.org",
    ]


def test_non_positive_limit_returns_empty() -> None:
    assert extract_emails("user@example.com", max_emails=0) == []
