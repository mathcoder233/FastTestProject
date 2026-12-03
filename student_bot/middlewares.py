"""Middleware'lar: takroriy (tez-tez) tugma bosishni cheklash."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject

from utils import safe_answer


class CallbackThrottleMiddleware(BaseMiddleware):
    """Bir foydalanuvchining juda tez ketma-ket bosgan tugmalarini o‘tkazib yuboradi.

    Takroriy bosish natijasida bir amal ikki marta bajarilmasligi uchun kerak.
    Foydalanuvchiga jimgina javob beriladi (soat belgisi yo‘qoladi).
    """

    def __init__(self, interval: float = 0.6, max_entries: int = 10_000) -> None:
        self.interval = interval
        self.max_entries = max_entries
        self._last_seen: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery) and event.from_user is not None:
            now = time.monotonic()
            user_id = event.from_user.id
            last = self._last_seen.get(user_id)
            if last is not None and now - last < self.interval:
                await safe_answer(event)
                return None
            self._last_seen[user_id] = now
            if len(self._last_seen) > self.max_entries:
                self._prune(now)
        return await handler(event, data)

    def _prune(self, now: float) -> None:
        self._last_seen = {
            uid: ts for uid, ts in self._last_seen.items() if now - ts < 60
        }
