"""Валидаторы полей пользователя и проекта.

Телефон и ссылка на GitHub проверяются одинаково и в профиле пользователя,
ив форме проекта, поэтому валидаторы вынесены в отдельный модуль.
"""

import re

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

PHONE_DIGITS_COUNT = 10

#: Длина номера телефона с кодом страны (``8XXXXXXXXXX`` / ``+7XXXXXXXXXX``).
PHONE_LENGTH = PHONE_DIGITS_COUNT + 1

#: Допустимые форматы телефона: ``8XXXXXXXXXX`` или ``+7XXXXXXXXXX``.
PHONE_RE = re.compile(r"^(\+7|8)\d{%d}$" % PHONE_DIGITS_COUNT)

#: Хосты, которые считаются ссылкой на GitHub.
GITHUB_HOSTS = {"github.com", "www.github.com"}

PHONE_FORMAT_ERROR = "Номер телефона должен быть в формате 8XXXXXXXXXX или +7XXXXXXXXXX."


def normalize_phone(value: str) -> str:
    """Привести номер к единому виду ``+7XXXXXXXXXX``.

    Из строки удаляются пробелы, дефисы и скобки, после чего номер
    приводится к формату с кодом страны ``+7``.
    """
    if not value:
        return ""

    cleaned = re.sub(r"[\s\-()]", "", str(value)).strip()

    if cleaned.startswith("8") and len(cleaned) == PHONE_LENGTH:
        cleaned = "+7" + cleaned[1:]

    return cleaned


def validate_phone(value: str) -> None:
    """Проверить, что номер телефона соответствует допустимому формату."""
    if not value:
        return

    if not PHONE_RE.match(str(value)):
        raise ValidationError(PHONE_FORMAT_ERROR, code="invalid_phone")


def validate_github_url(value: str) -> None:
    """Проверить, что ссылка валидна и ведёт именно на GitHub."""
    if not value:
        return

    URLValidator(schemes=["http", "https"])(value)

    host = re.sub(r"^https?://", "", str(value)).split("/")[0].split(":")[0].lower()
    if host not in GITHUB_HOSTS:
        raise ValidationError(
            "Ссылка должна вести на GitHub (https://github.com/...).",
            code="invalid_github_url",
        )
