"""Excel eksport: faqat administrator va faqat to‘g‘ri parol bilan."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import time
from datetime import datetime

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from config import UZ_TZ, settings
from database import get_all_students
from keyboards import CB, admin_back_kb, export_cancel_kb
from services.excel import build_students_workbook
from states import ExportStates
from utils import not_command, safe_answer, send_or_edit

logger = logging.getLogger(__name__)

router = Router(name="export")
# Admin bo‘lmaganlar uchun bu router umuman ishlamaydi (jimgina e'tiborsiz qoldiriladi)
router.message.filter(F.chat.type == ChatType.PRIVATE, F.from_user.id.in_(settings.admin_ids))
router.callback_query.filter(F.from_user.id.in_(settings.admin_ids))

MAX_ATTEMPTS = 3
LOCK_SECONDS = 300

_failed_attempts: dict[int, int] = {}
_locked_until: dict[int, float] = {}


def _verify_password(entered: str) -> bool:
    """Parolni doimiy vaqtda (timing-attack'dan himoyalangan holda) solishtiradi."""
    given = hashlib.sha256(entered.strip().encode("utf-8")).digest()
    expected = hashlib.sha256(settings.export_password.encode("utf-8")).digest()
    return hmac.compare_digest(given, expected)


def _lock_remaining(user_id: int) -> int:
    """Bloklanish tugashigacha qolgan soniyalar (0 — bloklanmagan)."""
    remaining = _locked_until.get(user_id, 0.0) - time.monotonic()
    if remaining <= 0:
        _locked_until.pop(user_id, None)
        return 0
    return int(remaining) + 1


async def _ask_password(target: Message | CallbackQuery, state: FSMContext) -> None:
    user_id = target.from_user.id
    await state.clear()

    remaining = _lock_remaining(user_id)
    if remaining:
        await send_or_edit(
            target,
            f"⛔ Ko‘p marta noto‘g‘ri parol kiritildi. "
            f"{(remaining + 59) // 60} daqiqadan so‘ng qayta urinib ko‘ring.",
            admin_back_kb(),
        )
        return

    await state.set_state(ExportStates.password)
    await send_or_edit(
        target,
        "🔐 <b>Excel eksport</b>\n\nEksport parolini yuboring.\n"
        "<i>Xavfsizlik uchun parol xabari avtomatik o‘chiriladi.</i>",
        export_cancel_kb(),
    )


@router.message(Command("export"))
async def cmd_export(message: Message, state: FSMContext) -> None:
    await _ask_password(message, state)


@router.callback_query(F.data == CB.ADMIN_EXPORT)
async def cb_export(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_answer(callback)
    await _ask_password(callback, state)


@router.callback_query(F.data == CB.EXPORT_CANCEL)
async def cb_export_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_answer(callback)
    await state.clear()
    await send_or_edit(callback, "❌ Eksport bekor qilindi.", admin_back_kb())


@router.message(ExportStates.password, F.text, not_command)
async def process_password(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id

    # Parol yozilgan xabarni chatdan o‘chirishga harakat qilamiz (parol log/chatda qolmasin)
    try:
        await message.delete()
    except TelegramAPIError:
        pass

    if _lock_remaining(user_id):
        await state.clear()
        await message.answer(
            "⛔ Eksport vaqtincha bloklangan. Birozdan so‘ng qayta urinib ko‘ring."
        )
        return

    if not _verify_password(message.text):
        attempts = _failed_attempts.get(user_id, 0) + 1
        _failed_attempts[user_id] = attempts
        logger.warning("Eksport uchun noto‘g‘ri parol kiritildi (admin_id=%s)", user_id)

        if attempts >= MAX_ATTEMPTS:
            _failed_attempts.pop(user_id, None)
            _locked_until[user_id] = time.monotonic() + LOCK_SECONDS
            await state.clear()
            await message.answer(
                "⛔ Noto‘g‘ri parol 3 marta kiritildi. Eksport 5 daqiqaga bloklandi."
            )
            return

        await message.answer(
            f"❌ Parol noto‘g‘ri. Qolgan urinishlar: {MAX_ATTEMPTS - attempts}",
            reply_markup=export_cancel_kb(),
        )
        return

    _failed_attempts.pop(user_id, None)
    await state.clear()
    await _send_export(message)


@router.message(ExportStates.password, not_command)
async def password_not_text(message: Message) -> None:
    await message.answer(
        "❗ Iltimos, parolni matn ko‘rinishida yuboring.", reply_markup=export_cancel_kb()
    )


async def _send_export(message: Message) -> None:
    status = await message.answer("⏳ Excel fayl tayyorlanmoqda...")
    try:
        students = await get_all_students()
        if not students:
            await status.edit_text("ℹ️ Hozircha ro‘yxatdan o‘tgan o‘quvchilar yo‘q.")
            return
        content = await asyncio.to_thread(build_students_workbook, students)
    except Exception:
        logger.exception("Excel faylni tayyorlashda xatolik")
        await status.edit_text(
            "⚠️ Excel faylni tayyorlashda xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring."
        )
        return

    filename = f"oquvchilar_{datetime.now(UZ_TZ):%Y-%m-%d_%H-%M}.xlsx"
    await message.answer_document(
        BufferedInputFile(content, filename=filename),
        caption=f"📊 Ro‘yxatdan o‘tgan o‘quvchilar: <b>{len(students)}</b> ta",
    )
    try:
        await status.delete()
    except TelegramAPIError:
        pass
