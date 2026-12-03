"""Bot sozlamalari: Environment Variables va doimiy ma'lumotlar."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

load_dotenv()

# --------------------------------------------------------------------------
# Doimiy ma'lumotlar
# --------------------------------------------------------------------------
REGION_NAME = "Farg‘ona viloyati"

GRADES: tuple[int, ...] = (1, 2, 3, 4, 5, 6)

DIRECTIONS: tuple[str, ...] = (
    "Matematika",
    "Ingliz tili",
    "Ingliz tili va tabiiy fanlar",
)

# Boshlang‘ich hududlar ro‘yxati. Birinchi ishga tushirishda bazaga yoziladi,
# keyin administrator /admin → «Hududlar» orqali o‘zgartira oladi.
DEFAULT_DISTRICTS: tuple[str, ...] = (
    "Farg‘ona shahri",
    "Qo‘qon shahri",
    "Marg‘ilon shahri",
    "Quvasoy shahri",
    "Bag‘dod tumani",
    "Beshariq tumani",
    "Buvayda tumani",
    "Dang‘ara tumani",
    "Farg‘ona tumani",
    "Furqat tumani",
    "Oltiariq tumani",
    "Qo‘shtepa tumani",
    "Quva tumani",
    "Rishton tumani",
    "So‘x tumani",
    "Toshloq tumani",
    "Uchko‘prik tumani",
    "O‘zbekiston tumani",
    "Yozyovon tumani",
)

# O‘zbekiston vaqt zonasi (UTC+5, yozgi vaqt yo‘q)
UZ_TZ = timezone(timedelta(hours=5))

_CHANNEL_RE = re.compile(r"^@[A-Za-z][A-Za-z0-9_]{4,31}$")


class ConfigError(RuntimeError):
    """Konfiguratsiya noto‘g‘ri yoki to‘liq emas."""


# --------------------------------------------------------------------------
# Yordamchi funksiyalar
# --------------------------------------------------------------------------
def _require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(f"'{name}' environment variable ko‘rsatilmagan.")
    return value


def _parse_admin_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for part in re.split(r"[,\s;]+", raw.strip()):
        if not part:
            continue
        try:
            ids.append(int(part))
        except ValueError as exc:
            raise ConfigError(
                f"ADMIN_IDS ichida noto‘g‘ri qiymat bor: {part!r}. "
                "Faqat raqamlarni vergul bilan yozing."
            ) from exc
    if not ids:
        raise ConfigError("ADMIN_IDS ichida kamida bitta Telegram ID bo‘lishi kerak.")
    return tuple(dict.fromkeys(ids))


def _parse_channels(raw: str) -> tuple[str, ...]:
    channels: list[str] = []
    for part in re.split(r"[,\s;]+", raw.strip()):
        value = part.strip()
        if not value:
            continue
        for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
            if value.lower().startswith(prefix):
                value = value[len(prefix):]
                break
        value = value.strip("/")
        if not value.startswith("@"):
            value = "@" + value
        if not _CHANNEL_RE.match(value):
            raise ConfigError(
                f"REQUIRED_CHANNELS ichida noto‘g‘ri kanal nomi: {part!r}. "
                "Ochiq kanal @username ko‘rinishida yozilishi kerak."
            )
        if value not in channels:
            channels.append(value)
    return tuple(channels)


def _prepare_database_url(raw: str) -> tuple[str, bool]:
    """DATABASE_URL ni SQLAlchemy + asyncpg formatiga o‘tkazadi.

    Render `postgres://` yoki `postgresql://` beradi, asyncpg uchun esa
    `postgresql+asyncpg://` kerak. `sslmode` parametri asyncpg tomonidan
    qabul qilinmaydi, shuning uchun uni URL'dan olib, alohida qaytaramiz.
    """
    url = raw.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]
    if not url.startswith("postgresql+asyncpg://"):
        raise ConfigError(
            "DATABASE_URL PostgreSQL manzili bo‘lishi kerak (postgresql://...)."
        )

    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    sslmode = query.pop("sslmode", "").lower()
    ssl_required = sslmode in {"require", "verify-ca", "verify-full"}
    url = urlunsplit(parts._replace(query=urlencode(query)))
    return url, ssl_required


# --------------------------------------------------------------------------
# Sozlamalar
# --------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    database_url: str
    database_ssl: bool
    admin_ids: tuple[int, ...]
    export_password: str
    required_channels: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "Settings":
        database_url, ssl_from_url = _prepare_database_url(_require("DATABASE_URL"))
        force_ssl = os.getenv("DATABASE_SSL", "").strip().lower() in {
            "1", "true", "yes", "on",
        }
        return cls(
            bot_token=_require("BOT_TOKEN"),
            database_url=database_url,
            database_ssl=ssl_from_url or force_ssl,
            admin_ids=_parse_admin_ids(_require("ADMIN_IDS")),
            export_password=_require("EXPORT_PASSWORD"),
            required_channels=_parse_channels(os.getenv("REQUIRED_CHANNELS", "")),
        )


settings = Settings.from_env()
