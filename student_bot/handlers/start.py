"""/start, bosh menyu, yordam va «Mening ma'lumotlarim» bo‘limlari."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import UZ_TZ, settings
from database import get_student
from keyboards import CB, home_kb, main_menu_kb, my_data_kb
from utils import (
    cleanup_reply_keyboard,
    esc,
    format_profile,
    safe_answer,
    send_or_edit,
)

logger = logging.getLogger(__name__)

router = Router(name="start")
router.message.filter(F.chat.type == ChatType.PRIVATE)

# Boshqa hech bir handler ushlamagan callback'lar uchun (eng oxirida ulanadi)
fallback_router = Router(name="fallback")

HELP_TEXT = (
    "ℹ️ <b>Yordam</b>\n\n"
    "Bu bot 1–6-sinf o‘quvchilarini ro‘yxatdan o‘tkazish uchun mo‘ljallangan.\n\n"
    "<b>Qanday ro‘yxatdan o‘tiladi?</b>\n"
    "1️⃣ «Ro‘yxatdan o‘tish» tugmasini bosing.\n"
    "2️⃣ Majburiy kanallarga a'zo bo‘ling (agar so‘ralsa).\n"
    "3️⃣ So‘ralgan ma'lumotlarni ketma-ket kiriting.\n"
    "4️⃣ Oxirida ma'lumotlarni tekshirib, «Tasdiqlash» tugmasini bosing.\n\n"
    "Har bir bosqichda «Orqaga» va «Bosh menyu» tugmalari mavjud.\n"
    "Ma'lumotlarni keyinchalik yangilash ham mumkin."
)


async def show_main_menu(
    target: Message | CallbackQuery, *, notice: str | None = None
) -> None:
    """Bosh menyuni ko‘rsatadi (callback bo‘lsa — xabarni tahrirlaydi)."""
    user = target.from_user
    if user is None:
        return

    registered = False
    try:
        registered = await get_student(user.id) is not None
    except Exception:
        logger.exception("Foydalanuvchi ro‘yxatdan o‘tganini tekshirib bo‘lmadi")

    status_line = (
        "✅ Siz ro‘yxatdan o‘tgansiz. Ma'lumotlaringizni ko‘rishingiz yoki yangilashingiz mumkin."
        if registered
        else "Boshlash uchun «Ro‘yxatdan o‘tish» tugmasini bosing."
    )
    parts: list[str] = []
    if notice:
        parts.append(notice)
    parts.append(
        f"👋 <b>Assalomu alaykum, {esc(user.first_name)}!</b>\n\n"
        "Bu bot 1–6-sinf o‘quvchilarini ro‘yxatdan o‘tkazish uchun mo‘ljallangan.\n\n"
        f"{status_line}"
    )
    await send_or_edit(
        target,
        "\n\n".join(parts),
        main_menu_kb(registered=registered, is_admin=user.id in settings.admin_ids),
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, bot: Bot) -> None:
    if message.from_user is None:
        return
    await cleanup_reply_keyboard(bot, message.chat.id, state)
    await state.clear()
    await show_main_menu(message)


@router.callback_query(F.data == CB.MAIN)
async def cb_main_menu(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await safe_answer(callback)
    await cleanup_reply_keyboard(bot, callback.from_user.id, state)
    await state.clear()
    await show_main_menu(callback)


@router.callback_query(F.data == CB.HELP)
async def cb_help(callback: CallbackQuery) -> None:
    await safe_answer(callback)
    await send_or_edit(callback, HELP_TEXT, home_kb())


@router.callback_query(F.data == CB.MY_DATA)
async def cb_my_data(callback: CallbackQuery) -> None:
    """Foydalanuvchi faqat O‘Z ma'lumotini ko‘ra oladi (Telegram ID bo‘yicha)."""
    await safe_answer(callback)
    try:
        student = await get_student(callback.from_user.id)
    except Exception:
        logger.exception("Foydalanuvchi ma'lumotini o‘qib bo‘lmadi")
        await send_or_edit(
            callback,
            "⚠️ Ma'lumotni o‘qishda xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring.",
            home_kb(),
        )
        return

    if student is None:
        await show_main_menu(callback, notice="ℹ️ Siz hali ro‘yxatdan o‘tmagansiz.")
        return

    created = student.created_at.astimezone(UZ_TZ)
    text = (
        "👤 <b>Mening ma'lumotlarim</b>\n\n"
        + format_profile(
            full_name=student.full_name,
            phone=student.phone_number,
            grade=student.grade,
            region=student.region,
            district=student.district,
            school=student.school,
            direction=student.direction,
        )
        + f"\n\n🕒 <b>Ro‘yxatdan o‘tgan sana:</b> {created:%d.%m.%Y %H:%M}"
    )
    await send_or_edit(callback, text, my_data_kb())


@fallback_router.callback_query()
async def cb_stale(callback: CallbackQuery) -> None:
    """Eskirgan yoki noto‘g‘ri holatdagi tugmalar (masalan, bot qayta ishga tushgandan keyin)."""
    await safe_answer(
        callback,
        "Bu tugma eskirgan. Iltimos, /start buyrug‘ini yuboring.",
        show_alert=True,
    )
