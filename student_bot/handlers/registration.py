"""Ro‘yxatdan o‘tish jarayoni (FSM)."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from config import DIRECTIONS, GRADES, REGION_NAME, settings
from database import get_district, get_student, list_districts, upsert_student
from handlers.start import show_main_menu
from keyboards import (
    CB,
    confirm_kb,
    direction_kb,
    districts_kb,
    edit_fields_kb,
    grade_kb,
    nav_kb,
    phone_request_kb,
    subscription_kb,
    success_kb,
)
from services.membership import get_missing_channels
from services.validators import normalize_phone, validate_full_name, validate_school
from states import RegistrationStates
from utils import (
    cleanup_reply_keyboard,
    format_profile,
    not_command,
    safe_answer,
    send_or_edit,
)

logger = logging.getLogger(__name__)

router = Router(name="registration")
router.message.filter(F.chat.type == ChatType.PRIVATE)

# --------------------------------------------------------------------------
# Bosqichlar
# --------------------------------------------------------------------------
STEPS: tuple[str, ...] = ("full_name", "phone", "grade", "district", "school", "direction")

STEP_STATES = {
    "full_name": RegistrationStates.full_name,
    "phone": RegistrationStates.phone,
    "grade": RegistrationStates.grade,
    "district": RegistrationStates.district,
    "school": RegistrationStates.school,
    "direction": RegistrationStates.direction,
}
STATE_TO_STEP = {state.state: step for step, state in STEP_STATES.items()}

# --------------------------------------------------------------------------
# Matnlar
# --------------------------------------------------------------------------
SUBSCRIBE_TEXT = (
    "📢 <b>Majburiy a'zolik</b>\n\n"
    "Ro‘yxatdan o‘tish uchun quyidagi kanallarga a'zo bo‘ling, "
    "so‘ng «✅ A'zolikni tekshirish» tugmasini bosing."
)

PROMPT_NAME = (
    "👤 <b>1/6 — F.I.Sh.</b>\n\n"
    "O‘quvchining <b>ism va familiyasini</b> yuboring.\n"
    "Masalan: <i>Karimov Aziz</i>"
)
PROMPT_PHONE = (
    "📱 <b>2/6 — Telefon raqam</b>\n\n"
    "Telefon raqamingizni yuborish uchun pastdagi "
    "<b>«📱 Telefon raqamni ulashish»</b> tugmasini bosing.\n\n"
    "⚠️ Faqat o‘zingizga tegishli Telegram raqami qabul qilinadi."
)
PHONE_HINT = "👇 Pastdagi tugma orqali raqamingizni ulashing."
PROMPT_GRADE = "🎓 <b>3/6 — Sinf</b>\n\nO‘quvchi o‘qiydigan sinfni tanlang:"
PROMPT_DISTRICT = (
    "📍 <b>4/6 — Tuman yoki shahar</b>\n\n"
    f"🗺 Viloyat: <b>{REGION_NAME}</b>\n\n"
    "Hududingizni tanlang:"
)
PROMPT_SCHOOL = (
    "🏫 <b>5/6 — Maktab</b>\n\n"
    "Maktab raqami yoki nomini yozing.\n"
    "Masalan: <i>12-maktab</i>"
)
PROMPT_DIRECTION = "📚 <b>6/6 — Yo‘nalish</b>\n\nO‘quvchi uchun yo‘nalishni tanlang:"

ERR_NAME = (
    "❗ F.I.Sh. noto‘g‘ri kiritildi. Iltimos, ism va familiyani harflar bilan, "
    "kamida 2 ta so‘z qilib yozing.\nMasalan: <i>Karimov Aziz</i>"
)
ERR_PHONE_TEXT = (
    "❗ Telefon raqamni yozib yuborish shart emas. Iltimos, pastdagi "
    "«📱 Telefon raqamni ulashish» tugmasini bosing."
)
ERR_PHONE_FOREIGN = (
    "❗ Faqat o‘zingizning telefon raqamingiz qabul qilinadi. "
    "Iltimos, pastdagi tugma orqali o‘z raqamingizni ulashing."
)
ERR_PHONE_INVALID = (
    "❗ Telefon raqam formati noto‘g‘ri. Iltimos, pastdagi tugma orqali qayta yuboring."
)
ERR_SCHOOL = (
    "❗ Maktab nomi noto‘g‘ri kiritildi. Iltimos, maktab raqami yoki nomini "
    "matn ko‘rinishida yozing.\nMasalan: <i>12-maktab</i>"
)
ERR_BUTTON = "❗ Iltimos, yuqoridagi tugmalardan birini tanlang."

STEP_ERRORS = {
    RegistrationStates.full_name.state: ERR_NAME,
    RegistrationStates.phone.state: ERR_PHONE_TEXT,
    RegistrationStates.school.state: ERR_SCHOOL,
}

# Bir vaqtning o‘zida ikki marta saqlashdan himoya
_saving: set[int] = set()


# --------------------------------------------------------------------------
# Ko‘rsatish funksiyalari
# --------------------------------------------------------------------------
async def render_step(
    target: Message | CallbackQuery, state: FSMContext, bot: Bot, step: str
) -> None:
    chat_id = target.from_user.id
    if step != "phone":
        await cleanup_reply_keyboard(bot, chat_id, state)
    await state.set_state(STEP_STATES[step])

    if step == "full_name":
        await send_or_edit(target, PROMPT_NAME, nav_kb())

    elif step == "phone":
        # Kontakt tugmasi faqat ReplyKeyboard'da bo‘ladi, shuning uchun 2 ta xabar:
        # 1) inline «Orqaga/Bosh menyu» bilan ko‘rsatma, 2) kontakt tugmasi.
        await send_or_edit(target, PROMPT_PHONE, nav_kb())
        await bot.send_message(chat_id, PHONE_HINT, reply_markup=phone_request_kb())

    elif step == "grade":
        await send_or_edit(target, PROMPT_GRADE, grade_kb())

    elif step == "district":
        districts = await list_districts()
        if not districts:
            await send_or_edit(
                target,
                "⚠️ Hududlar ro‘yxati hozircha bo‘sh. Iltimos, administrator bilan bog‘laning.",
                nav_kb(),
            )
            return
        await send_or_edit(target, PROMPT_DISTRICT, districts_kb(districts))

    elif step == "school":
        await send_or_edit(target, PROMPT_SCHOOL, nav_kb())

    elif step == "direction":
        await send_or_edit(target, PROMPT_DIRECTION, direction_kb())


async def render_confirm(
    target: Message | CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    await cleanup_reply_keyboard(bot, target.from_user.id, state)
    data = await state.get_data()
    await state.set_state(RegistrationStates.confirm)

    header = "📋 <b>Ma'lumotlaringizni tekshiring</b>"
    if data.get("is_update"):
        header += "\n\nℹ️ Siz avval ro‘yxatdan o‘tgansiz. Tasdiqlasangiz, ma'lumotlar yangilanadi."
    text = (
        f"{header}\n\n"
        + format_profile(
            full_name=data["full_name"],
            phone=data["phone"],
            grade=data["grade"],
            region=REGION_NAME,
            district=data["district"],
            school=data["school"],
            direction=data["direction"],
        )
        + "\n\nHammasi to‘g‘ri bo‘lsa, «✅ Tasdiqlash» tugmasini bosing."
    )
    await send_or_edit(target, text, confirm_kb())


async def render_edit_choose(
    target: Message | CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    await cleanup_reply_keyboard(bot, target.from_user.id, state)
    await state.set_state(RegistrationStates.edit_choose)
    await send_or_edit(
        target,
        "✏️ <b>Tahrirlash</b>\n\nQaysi ma'lumotni o‘zgartirmoqchisiz?",
        edit_fields_kb(),
    )


async def show_next(
    target: Message | CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    """Birinchi to‘ldirilmagan bosqichni, hammasi tayyor bo‘lsa — tasdiqlashni ko‘rsatadi."""
    data = await state.get_data()
    for step in STEPS:
        if not data.get(step):
            await render_step(target, state, bot, step)
            return
    await render_confirm(target, state, bot)


async def begin_registration(
    target: Message | CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    """Yangi jarayonni boshlaydi. Avval ro‘yxatdan o‘tgan bo‘lsa — ma'lumotlar tayyor holda chiqadi."""
    user_id = target.from_user.id
    try:
        student = await get_student(user_id)
    except Exception:
        logger.exception("Ro‘yxatni boshlashda bazadan o‘qib bo‘lmadi")
        await send_or_edit(
            target,
            "⚠️ Xatolik yuz berdi. Iltimos, birozdan so‘ng qayta urinib ko‘ring.",
            nav_kb(back=False),
        )
        return

    await cleanup_reply_keyboard(bot, user_id, state)
    if student is None:
        await state.clear()
        await render_step(target, state, bot, "full_name")
        return

    await state.clear()
    await state.set_data(
        {
            "full_name": student.full_name,
            "phone": student.phone_number,
            "grade": student.grade,
            "district": student.district,
            "school": student.school,
            "direction": student.direction,
            "is_update": True,
        }
    )
    await render_confirm(target, state, bot)


async def ensure_membership(
    target: Message | CallbackQuery, bot: Bot, user_id: int
) -> bool:
    missing = await get_missing_channels(bot, user_id, settings.required_channels)
    if not missing:
        return True
    await send_or_edit(target, SUBSCRIBE_TEXT, subscription_kb(missing))
    return False


async def resume_registration(
    target: Message | CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    """A'zolik tasdiqlangach, foydalanuvchi to‘xtagan joydan davom ettiriladi."""
    current = await state.get_state()
    if current == RegistrationStates.confirm.state:
        await render_confirm(target, state, bot)
    elif current == RegistrationStates.edit_choose.state:
        await render_edit_choose(target, state, bot)
    elif current in STATE_TO_STEP:
        await render_step(target, state, bot, STATE_TO_STEP[current])
    else:
        await begin_registration(target, state, bot)


# --------------------------------------------------------------------------
# Boshlash, a'zolik, orqaga
# --------------------------------------------------------------------------
@router.callback_query(F.data == CB.REG_START)
async def cb_start_registration(
    callback: CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    await safe_answer(callback)
    if not await ensure_membership(callback, bot, callback.from_user.id):
        return
    await begin_registration(callback, state, bot)


@router.callback_query(F.data == CB.SUB_CHECK)
async def cb_check_subscription(
    callback: CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    missing = await get_missing_channels(
        bot, callback.from_user.id, settings.required_channels
    )
    if missing:
        await safe_answer(
            callback, "❗ Siz hali barcha kanallarga a'zo bo‘lmagansiz.", show_alert=True
        )
        await send_or_edit(callback, SUBSCRIBE_TEXT, subscription_kb(missing))
        return
    await safe_answer(callback, "✅ A'zolik tasdiqlandi!")
    await resume_registration(callback, state, bot)


@router.callback_query(StateFilter(RegistrationStates), F.data == CB.REG_BACK)
async def cb_back(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await safe_answer(callback)
    current = await state.get_state()
    data = await state.get_data()

    if current == RegistrationStates.edit_choose.state:
        await render_confirm(callback, state, bot)
    elif data.get("edit_field"):
        await state.update_data(edit_field=None)
        await render_confirm(callback, state, bot)
    elif current == RegistrationStates.confirm.state:
        await render_step(callback, state, bot, STEPS[-1])
    elif current in STATE_TO_STEP:
        index = STEPS.index(STATE_TO_STEP[current])
        if index == 0:
            await cleanup_reply_keyboard(bot, callback.from_user.id, state)
            await state.clear()
            await show_main_menu(callback)
        else:
            await render_step(callback, state, bot, STEPS[index - 1])


# --------------------------------------------------------------------------
# 1. F.I.Sh.
# --------------------------------------------------------------------------
@router.message(RegistrationStates.full_name, F.text, not_command)
async def process_full_name(message: Message, state: FSMContext, bot: Bot) -> None:
    value = validate_full_name(message.text)
    if value is None:
        await message.answer(ERR_NAME)
        return
    await state.update_data(full_name=value, edit_field=None)
    await show_next(message, state, bot)


# --------------------------------------------------------------------------
# 2. Telefon raqam (faqat o‘zining kontakti)
# --------------------------------------------------------------------------
@router.message(RegistrationStates.phone, F.contact)
async def process_contact(message: Message, state: FSMContext, bot: Bot) -> None:
    contact = message.contact
    if contact.user_id is None or contact.user_id != message.from_user.id:
        await message.answer(ERR_PHONE_FOREIGN, reply_markup=phone_request_kb())
        return

    phone = normalize_phone(contact.phone_number)
    if phone is None:
        await message.answer(ERR_PHONE_INVALID, reply_markup=phone_request_kb())
        return

    await message.answer(
        f"✅ Telefon raqam qabul qilindi: <code>{phone}</code>",
        reply_markup=ReplyKeyboardRemove(),
    )
    await state.update_data(phone=phone, edit_field=None)
    # Reply klaviatura allaqachon olib tashlandi — qayta olib tashlamaslik uchun
    await state.set_state(None)
    await show_next(message, state, bot)


# --------------------------------------------------------------------------
# 3. Sinf
# --------------------------------------------------------------------------
@router.callback_query(RegistrationStates.grade, F.data.startswith(CB.GRADE))
async def process_grade(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    try:
        grade = int(callback.data.removeprefix(CB.GRADE))
    except ValueError:
        await safe_answer(callback)
        return
    if grade not in GRADES:
        await safe_answer(callback)
        return

    await safe_answer(callback)
    await state.update_data(grade=grade, edit_field=None)
    await show_next(callback, state, bot)


# --------------------------------------------------------------------------
# 4–5. Viloyat (avtomatik) va tuman/shahar
# --------------------------------------------------------------------------
@router.callback_query(RegistrationStates.district, F.data.startswith(CB.DISTRICT))
async def process_district(
    callback: CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    try:
        district_id = int(callback.data.removeprefix(CB.DISTRICT))
    except ValueError:
        await safe_answer(callback)
        return

    district = await get_district(district_id)
    if district is None or not district.is_active:
        await safe_answer(callback, "❗ Bu hudud endi mavjud emas.", show_alert=True)
        await render_step(callback, state, bot, "district")
        return

    await safe_answer(callback)
    await state.update_data(district=district.name, edit_field=None)
    await show_next(callback, state, bot)


# --------------------------------------------------------------------------
# 6. Maktab
# --------------------------------------------------------------------------
@router.message(RegistrationStates.school, F.text, not_command)
async def process_school(message: Message, state: FSMContext, bot: Bot) -> None:
    value = validate_school(message.text)
    if value is None:
        await message.answer(ERR_SCHOOL)
        return
    await state.update_data(school=value, edit_field=None)
    await show_next(message, state, bot)


# --------------------------------------------------------------------------
# 7. Yo‘nalish
# --------------------------------------------------------------------------
@router.callback_query(RegistrationStates.direction, F.data.startswith(CB.DIRECTION))
async def process_direction(
    callback: CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    try:
        index = int(callback.data.removeprefix(CB.DIRECTION))
        direction = DIRECTIONS[index]
    except (ValueError, IndexError):
        await safe_answer(callback)
        return

    await safe_answer(callback)
    await state.update_data(direction=direction, edit_field=None)
    await show_next(callback, state, bot)


# --------------------------------------------------------------------------
# 8. Tasdiqlash / tahrirlash / bekor qilish
# --------------------------------------------------------------------------
@router.callback_query(RegistrationStates.confirm, F.data == CB.CONFIRM_EDIT)
async def cb_edit(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await safe_answer(callback)
    await render_edit_choose(callback, state, bot)


@router.callback_query(RegistrationStates.edit_choose, F.data.startswith(CB.EDIT))
async def cb_edit_field(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    field = callback.data.removeprefix(CB.EDIT)
    if field not in STEPS:
        await safe_answer(callback)
        return
    await safe_answer(callback)
    await state.update_data(edit_field=field)
    await render_step(callback, state, bot, field)


@router.callback_query(RegistrationStates.confirm, F.data == CB.CONFIRM_CANCEL)
async def cb_cancel(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await safe_answer(callback)
    await cleanup_reply_keyboard(bot, callback.from_user.id, state)
    await state.clear()
    await show_main_menu(
        callback, notice="❌ Bekor qilindi. Kiritilgan ma'lumotlar saqlanmadi."
    )


@router.callback_query(RegistrationStates.confirm, F.data == CB.CONFIRM_YES)
async def cb_confirm(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    user_id = callback.from_user.id
    if user_id in _saving:  # takroriy bosish
        await safe_answer(callback)
        return
    _saving.add(user_id)
    try:
        await _save_registration(callback, state, bot)
    finally:
        _saving.discard(user_id)


async def _save_registration(
    callback: CallbackQuery, state: FSMContext, bot: Bot
) -> None:
    user_id = callback.from_user.id
    data = await state.get_data()

    if any(not data.get(step) for step in STEPS):
        await safe_answer(
            callback, "❗ Ba'zi ma'lumotlar to‘ldirilmagan.", show_alert=True
        )
        await show_next(callback, state, bot)
        return

    # A'zolik holati saqlashdan oldin yana tekshiriladi
    missing = await get_missing_channels(bot, user_id, settings.required_channels)
    if missing:
        await safe_answer(
            callback,
            "❗ Kanallarga a'zolik topilmadi. Iltimos, a'zo bo‘ling.",
            show_alert=True,
        )
        await send_or_edit(callback, SUBSCRIBE_TEXT, subscription_kb(missing))
        return

    await safe_answer(callback)
    try:
        existing = await get_student(user_id)
        await upsert_student(
            user_id,
            full_name=data["full_name"],
            phone_number=data["phone"],
            grade=data["grade"],
            region=REGION_NAME,
            district=data["district"],
            school=data["school"],
            direction=data["direction"],
        )
    except Exception:
        logger.exception("Ro‘yxatdan o‘tishni saqlashda xatolik")
        await send_or_edit(
            callback,
            "⚠️ Ma'lumotlarni saqlashda xatolik yuz berdi.\n"
            "Iltimos, birozdan so‘ng «✅ Tasdiqlash» tugmasini qayta bosing.",
            confirm_kb(),
        )
        return

    await state.clear()
    title = (
        "✅ <b>Ma'lumotlaringiz muvaffaqiyatli yangilandi!</b>"
        if existing is not None
        else "🎉 <b>Tabriklaymiz! Siz muvaffaqiyatli ro‘yxatdan o‘tdingiz!</b>"
    )
    text = (
        f"{title}\n\n"
        + format_profile(
            full_name=data["full_name"],
            phone=data["phone"],
            grade=data["grade"],
            region=REGION_NAME,
            district=data["district"],
            school=data["school"],
            direction=data["direction"],
        )
    )
    await send_or_edit(callback, text, success_kb())


# --------------------------------------------------------------------------
# Noto‘g‘ri formatdagi kiritishlar (faqat joriy bosqichga tegishli xabar)
# --------------------------------------------------------------------------
@router.message(StateFilter(RegistrationStates), not_command)
async def invalid_input(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    text = STEP_ERRORS.get(current, ERR_BUTTON)
    if current == RegistrationStates.phone.state:
        await message.answer(text, reply_markup=phone_request_kb())
    else:
        await message.answer(text)
