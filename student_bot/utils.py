"""Umumiy yordamchi funksiyalar."""
from __future__ import annotations

import html
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardRemove,
)

from states import RegistrationStates

logger = logging.getLogger(__name__)


def esc(value: object) -> str:
    """Foydalanuvchi matnini HTML uchun xavfsiz qiladi."""
    return html.escape(str(value), quote=False)


def not_command(message: Message) -> bool:
    """Xabar /buyruq bo‘lmasa True. Noma'lum buyruqlar jimgina e'tiborsiz qoldiriladi."""
    return not (message.text and message.text.startswith("/"))


async def safe_answer(
    callback: CallbackQuery, text: str | None = None, *, show_alert: bool = False
) -> None:
    """CallbackQuery'ga xavfsiz javob beradi (eskirgan so‘rovlar xato bermaydi)."""
    try:
        await callback.answer(text, show_alert=show_alert)
    except TelegramAPIError as exc:
        logger.debug("CallbackQuery javobini yuborib bo‘lmadi: %s", exc)


async def send_or_edit(
    target: Message | CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message | None:
    """Callback bo‘lsa xabarni tahrirlaydi, aks holda yangi xabar yuboradi."""
    if isinstance(target, CallbackQuery):
        message = target.message
        if isinstance(message, Message):
            try:
                result = await message.edit_text(text, reply_markup=reply_markup)
                return result if isinstance(result, Message) else message
            except TelegramBadRequest as exc:
                if "message is not modified" in str(exc).lower():
                    return message
                logger.debug("Xabarni tahrirlab bo‘lmadi, yangisi yuboriladi: %s", exc)
            return await message.answer(text, reply_markup=reply_markup)
        return await target.bot.send_message(
            target.from_user.id, text, reply_markup=reply_markup
        )
    return await target.answer(text, reply_markup=reply_markup)


async def remove_reply_keyboard(bot: Bot, chat_id: int) -> None:
    """Pastdagi (reply) klaviaturani yo‘qotadi."""
    try:
        message = await bot.send_message(
            chat_id, "🔄", reply_markup=ReplyKeyboardRemove()
        )
        await message.delete()
    except TelegramAPIError as exc:
        logger.debug("Reply klaviaturani olib tashlab bo‘lmadi: %s", exc)


async def cleanup_reply_keyboard(bot: Bot, chat_id: int, state: FSMContext) -> None:
    """Telefon bosqichida turgan foydalanuvchida kontakt tugmasini olib tashlaydi."""
    if await state.get_state() == RegistrationStates.phone.state:
        await remove_reply_keyboard(bot, chat_id)


def format_profile(
    *,
    full_name: str,
    phone: str,
    grade: int,
    region: str,
    district: str,
    school: str,
    direction: str,
) -> str:
    return (
        f"👤 <b>F.I.Sh.:</b> {esc(full_name)}\n"
        f"📱 <b>Telefon raqam:</b> {esc(phone)}\n"
        f"🎓 <b>Sinf:</b> {grade}-sinf\n"
        f"🗺 <b>Viloyat:</b> {esc(region)}\n"
        f"📍 <b>Tuman/shahar:</b> {esc(district)}\n"
        f"🏫 <b>Maktab:</b> {esc(school)}\n"
        f"📚 <b>Yo‘nalish:</b> {esc(direction)}"
    )
