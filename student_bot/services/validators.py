"""Foydalanuvchi kiritgan ma'lumotlarni tekshirish va tozalash."""
from __future__ import annotations

import re

_WS_RE = re.compile(r"\s+")
_NAME_EXTRA = set(" '’ʻ‘`-.")
_SCHOOL_EXTRA = set(" -'’ʻ‘`.,№\"«»()/#")
_DISTRICT_EXTRA = set(" -'’ʻ‘`.")
_FORMULA_PREFIXES = "=+-@"


def normalize_spaces(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def validate_full_name(text: str) -> str | None:
    """F.I.Sh.: kamida 2 ta so‘z, faqat harflar va ‘ - . belgilari."""
    value = normalize_spaces(text)
    if not 5 <= len(value) <= 100:
        return None
    words = value.split(" ")
    if len(words) < 2:
        return None
    if not value[0].isalpha():
        return None
    if not all(ch.isalpha() or ch in _NAME_EXTRA for ch in value):
        return None
    return " ".join(word[:1].upper() + word[1:] for word in words)


def validate_school(text: str) -> str | None:
    """Maktab raqami yoki nomi (masalan: 12-maktab)."""
    value = normalize_spaces(text)
    if not 2 <= len(value) <= 100:
        return None
    if value[0] in _FORMULA_PREFIXES:
        return None
    if not any(ch.isalnum() for ch in value):
        return None
    if not all(ch.isalnum() or ch in _SCHOOL_EXTRA for ch in value):
        return None
    return value


def validate_district_name(text: str) -> str | None:
    """Administrator qo‘shadigan hudud nomi."""
    value = normalize_spaces(text)
    if not 3 <= len(value) <= 60:
        return None
    if not value[0].isalpha():
        return None
    if not all(ch.isalnum() or ch in _DISTRICT_EXTRA for ch in value):
        return None
    return value


def normalize_phone(raw: str | None) -> str | None:
    """Telefon raqamni xalqaro formatga (+998901234567) keltiradi."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if not 10 <= len(digits) <= 15:
        return None
    return "+" + digits
