"""Administrator paneli: statistika va hududlarni boshqarish."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import REGION_NAME, settings
from database import add_district, deactivate_district, get_stats, list_districts
from keyboards import (
    CB,
    admin_add_district_cancel_kb,
    admin_back_kb,
    admin_districts_kb,
    admin_panel_kb,
)
from services.validators import validate_district_name
from states import AdminStates
from utils import esc, not_command, safe_answer, send_or_edit

logger = logging.getLogger(__name__)

router = Router(name="admin")
# Faqat administratorlar uchun (boshqalarga jimgina e'tiborsiz)
router.message.filter(F.chat.type == ChatType.PRIVATE, F.from_user.id.in_(settings.admin_ids))
router.callback_query.filter(F.from_user.id.in_(settings.admin_ids))

PANEL_TEXT = "🛠 <b>Admin panel</b>\n\nKerakli bo‘limni tanlang:"
ERR_DB = "⚠️ Ma'lumotlar bazasi bilan ishlashda xatolik yuz berdi. Birozdan so‘ng qayta urinib ko‘ring."


# --------------------------------------------------------------------------
# Panel
# --------------------------------------------------------------------------
@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(PANEL_TEXT, reply_markup=admin_panel_kb())


@router.callback_query(F.data == CB.ADMIN_PANEL)
async def cb_panel(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_answer(callback)
    await state.clear()
    await send_or_edit(callback, PANEL_TEXT, admin_panel_kb())


# --------------------------------------------------------------------------
# Statistika
# --------------------------------------------------------------------------
@router.callback_query(F.data == CB.ADMIN_STATS)
async def cb_stats(callback: CallbackQuery) -> None:
    await safe_answer(callback)
    try:
        stats = await get_stats()
    except Exception:
        logger.exception("Statistikani olishda xatolik")
        await send_or_edit(callback, ERR_DB, admin_back_kb())
        return

    lines = [
        "📊 <b>Statistika</b>",
        "",
        f"👥 Jami ro‘yxatdan o‘tganlar: <b>{stats['total']}</b>",
    ]
    if stats["by_grade"]:
        lines += ["", "🎓 <b>Sinflar bo‘yicha:</b>"]
        lines += [f"• {grade}-sinf — {count}" for grade, count in stats["by_grade"]]
    if stats["by_direction"]:
        lines += ["", "📚 <b>Yo‘nalishlar bo‘yicha:</b>"]
        lines += [f"• {esc(name)} — {count}" for name, count in stats["by_direction"]]
    if stats["by_district"]:
        lines += ["", "📍 <b>Hududlar bo‘yicha:</b>"]
        lines += [f"• {esc(name)} — {count}" for name, count in stats["by_district"]]

    await send_or_edit(callback, "\n".join(lines), admin_back_kb())


# --------------------------------------------------------------------------
# Hududlarni boshqarish
# --------------------------------------------------------------------------
async def _show_districts(target: Message | CallbackQuery) -> None:
    try:
        districts = await list_districts()
    except Exception:
        logger.exception("Hududlarni o‘qishda xatolik")
        await send_or_edit(target, ERR_DB, admin_back_kb())
        return

    text = (
        f"📍 <b>Hududlar — {esc(REGION_NAME)}</b>\n\n"
        f"Hozir faol hududlar: <b>{len(districts)}</b> ta.\n"
        "Ro‘yxatdan olib tashlash uchun hudud tugmasini (❌) bosing, "
        "yangi hudud qo‘shish uchun «➕ Hudud qo‘shish» tugmasini bosing.\n\n"
        "<i>O‘chirilgan hududlar bo‘yicha oldingi ro‘yxatlar saqlanib qoladi.</i>"
    )
    await send_or_edit(target, text, admin_districts_kb(districts))


@router.callback_query(F.data == CB.ADMIN_DISTRICTS)
async def cb_districts(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_answer(callback)
    await state.clear()
    await _show_districts(callback)


@router.callback_query(F.data == CB.ADMIN_ADD_DISTRICT)
async def cb_add_district(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_answer(callback)
    await state.set_state(AdminStates.add_district)
    await send_or_edit(
        callback,
        "➕ <b>Yangi hudud</b>\n\nHudud nomini yuboring.\nMasalan: <i>Misol tumani</i>",
        admin_add_district_cancel_kb(),
    )


@router.message(AdminStates.add_district, F.text, not_command)
async def process_new_district(message: Message, state: FSMContext) -> None:
    name = validate_district_name(message.text)
    if name is None:
        await message.answer(
            "❗ Hudud nomi noto‘g‘ri (3–60 belgi, harf bilan boshlanishi kerak). "
            "Qayta yuboring.",
            reply_markup=admin_add_district_cancel_kb(),
        )
        return

    try:
        result = await add_district(name)
    except Exception:
        logger.exception("Hudud qo‘shishda xatolik")
        await message.answer(ERR_DB, reply_markup=admin_add_district_cancel_kb())
        return

    await state.clear()
    notice = {
        "created": f"✅ Hudud qo‘shildi: <b>{esc(name)}</b>",
        "reactivated": f"✅ Hudud qayta faollashtirildi: <b>{esc(name)}</b>",
        "exists": f"ℹ️ Bu hudud allaqachon ro‘yxatda: <b>{esc(name)}</b>",
    }[result]
    await message.answer(notice)
    await _show_districts(message)


@router.callback_query(F.data.startswith(CB.ADMIN_DEL_DISTRICT))
async def cb_delete_district(callback: CallbackQuery) -> None:
    try:
        district_id = int(callback.data.removeprefix(CB.ADMIN_DEL_DISTRICT))
    except ValueError:
        await safe_answer(callback)
        return

    try:
        name = await deactivate_district(district_id)
    except Exception:
        logger.exception("Hududni o‘chirishda xatolik")
        await safe_answer(callback, "⚠️ Xatolik yuz berdi.", show_alert=True)
        return

    if name is None:
        await safe_answer(callback, "Bu hudud topilmadi yoki allaqachon o‘chirilgan.")
    else:
        await safe_answer(callback, f"✅ O‘chirildi: {name}")
    await _show_districts(callback)
