"""Telegram bot: 1–6-sinf o‘quvchilarini ro‘yxatdan o‘tkazish.

Ishga tushirish:  python bot.py
"""
from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    BotCommandScopeChat,
    BotCommandScopeDefault,
    ErrorEvent,
)

from config import settings
from database import close_db, init_db
from handlers import admin, export, registration, start
from middlewares import CallbackThrottleMiddleware
from services.membership import validate_channels

logger = logging.getLogger("bot")


async def on_error(event: ErrorEvent) -> bool:
    """Kutilmagan xatoliklarni logga yozadi va foydalanuvchiga xushmuomala javob beradi."""
    logger.error("Kutilmagan xatolik: %r", event.exception, exc_info=event.exception)
    update = event.update
    try:
        if update.callback_query is not None:
            await update.callback_query.answer(
                "⚠️ Xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring.",
                show_alert=True,
            )
        elif (
            update.message is not None
            and update.message.chat.type == ChatType.PRIVATE
        ):
            await update.message.answer(
                "⚠️ Xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring."
            )
    except TelegramAPIError:
        pass
    return True


async def setup_commands(bot: Bot) -> None:
    start_cmd = BotCommand(command="start", description="Botni ishga tushirish")
    try:
        await bot.set_my_commands([start_cmd], scope=BotCommandScopeDefault())
    except TelegramAPIError as exc:
        logger.warning("Bot buyruqlarini o‘rnatib bo‘lmadi: %s", exc)
        return

    admin_commands = [
        start_cmd,
        BotCommand(command="admin", description="Admin panel"),
        BotCommand(command="export", description="Excel eksport"),
    ]
    for admin_id in settings.admin_ids:
        try:
            await bot.set_my_commands(
                admin_commands, scope=BotCommandScopeChat(chat_id=admin_id)
            )
        except TelegramAPIError as exc:
            # Admin botni hali ishga tushirmagan bo‘lsa — bu normal holat
            logger.info("Admin buyruqlari o‘rnatilmadi (%s): %s", admin_id, exc)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        stream=sys.stdout,
    )
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.callback_query.outer_middleware(CallbackThrottleMiddleware())
    dp.errors.register(on_error)

    # Tartib muhim: fallback eng oxirida bo‘lishi kerak
    dp.include_routers(
        start.router,
        export.router,
        admin.router,
        registration.router,
        start.fallback_router,
    )

    await init_db()
    try:
        me = await bot.get_me()
        logger.info("Bot ishga tushdi: @%s", me.username)
        await validate_channels(bot, settings.required_channels)
        await setup_commands(bot)

        # Polling ishlashi uchun webhook o‘chirilgan bo‘lishi shart
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        await close_db()
        logger.info("Bot to‘xtatildi.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to‘xtatildi (qo‘lda).")
