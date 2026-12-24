"""Извлечение и валидация email-адресов из текста сообщения."""

from __future__ import annotations

import re

from email_validator import EmailNotValidError, validate_email

from .config import DEFAULT_MAX_EMAILS_PER_MESSAGE

# Кандидат в email: локальная часть с точками/плюсами/дефисами, домен с
# поддоменами и TLD не короче двух символов (включая punycode).
_EMAIL_CANDIDATE_RE = re.compile(
    r"""
    (?<![A-Za-z0-9._%+\-@])
    [A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+
    (?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*
    @
    (?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+
    (?:[A-Za-z]{2,63}|xn--[A-Za-z0-9]{1,59})
    (?![A-Za-z0-9-]|\.[A-Za-z0-9])
    """,
    re.VERBOSE,
)


def extract_emails(
    text: str,
    *,
    max_emails: int = DEFAULT_MAX_EMAILS_PER_MESSAGE,
) -> list[str]:
    """Возвращает валидные email из текста без дублей (без учёта регистра).

    Домен приводится к нижнему регистру, локальная часть сохраняется.
    Порядок адресов соответствует порядку появления в тексте.
    """
    if not text or max_emails < 1:
        return []

    found: list[str] = []
    seen: set[str] = set()
    for match in _EMAIL_CANDIDATE_RE.finditer(text):
        candidate = match.group(0).strip()
        try:
            validated = validate_email(candidate, check_deliverability=False)
        except EmailNotValidError:
            continue

        local_part, separator, domain = validated.normalized.rpartition("@")
        if separator:
            normalized = f"{local_part}@{domain.lower()}"
        else:
            normalized = validated.normalized
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        found.append(normalized)
        if len(found) >= max_emails:
            break
    return found
