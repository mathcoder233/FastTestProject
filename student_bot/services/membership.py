"""Majburiy kanal a'zoligini tekshirish."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError

logger = logging.getLogger(__name__)

_MEMBER_STATUSES = {
    ChatMemberStatus.CREATOR,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER,
}


async def _is_member(bot: Bot, user_id: int, channel: str) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=channel, user_id=user_id)
    except TelegramAPIError as exc:
        # Odatda bot kanalda administrator emas yoki kanal nomi noto‘g‘ri.
        logger.error("A'zolikni tekshirib bo‘lmadi (%s): %s", channel, exc)
        return False

    if member.status in _MEMBER_STATUSES:
        return True
    if member.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(member, "is_member", False))
    return False


async def get_missing_channels(
    bot: Bot, user_id: int, channels: Sequence[str]
) -> list[str]:
    """Foydalanuvchi a'zo bo‘lmagan kanallar ro‘yxatini qaytaradi."""
    if not channels:
        return []
    results = await asyncio.gather(
        *(_is_member(bot, user_id, channel) for channel in channels)
    )
    return [channel for channel, ok in zip(channels, results) if not ok]


async def validate_channels(bot: Bot, channels: Sequence[str]) -> None:
    """Ishga tushishda kanallar sozlamasini tekshiradi va logga yozadi."""
    if not channels:
        logger.warning("REQUIRED_CHANNELS bo‘sh — majburiy a'zolik o‘chirilgan.")
        return

    me = await bot.get_me()
    for channel in channels:
        try:
            member = await bot.get_chat_member(chat_id=channel, user_id=me.id)
        except TelegramAPIError as exc:
            logger.error("Kanal topilmadi yoki bot unga kira olmaydi (%s): %s", channel, exc)
            continue
        if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            logger.info("Kanal tayyor: %s", channel)
        else:
            logger.warning(
                "Bot %s kanalida administrator emas — a'zolik tekshiruvi ishlamasligi mumkin.",
                channel,
            )
