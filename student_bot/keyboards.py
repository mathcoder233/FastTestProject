"""Barcha klaviaturalar. Asosiy menyular — InlineKeyboardMarkup.

Yagona istisno: telefon raqamni ulashish uchun ReplyKeyboardMarkup
(KeyboardButton(request_contact=True)).
"""
from __future__ import annotations

from collections.abc import Sequence

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from config import DIRECTIONS, GRADES
from models import District


class CB:
    """Callback data qiymatlari (Telegram limiti — 64 bayt, hammasi qisqa)."""

    MAIN = "menu:main"
    HELP = "menu:help"
    MY_DATA = "my:view"

    REG_START = "reg:start"
    REG_BACK = "reg:back"
    SUB_CHECK = "sub:check"

    CONFIRM_YES = "confirm:yes"
    CONFIRM_EDIT = "confirm:edit"
    CONFIRM_CANCEL = "confirm:cancel"

    GRADE = "grade:"
    DISTRICT = "dist:"
    DIRECTION = "dir:"
    EDIT = "edit:"

    ADMIN_PANEL = "admin:panel"
    ADMIN_STATS = "admin:stats"
    ADMIN_DISTRICTS = "admin:districts"
    ADMIN_ADD_DISTRICT = "admin:adddist"
    ADMIN_DEL_DISTRICT = "admin:deldist:"
    ADMIN_EXPORT = "admin:export"
    EXPORT_CANCEL = "export:cancel"


FIELD_LABELS: dict[str, str] = {
    "full_name": "👤 F.I.Sh.",
    "phone": "📱 Telefon",
    "grade": "🎓 Sinf",
    "district": "📍 Tuman/shahar",
    "school": "🏫 Maktab",
    "direction": "📚 Yo‘nalish",
}


# --------------------------------------------------------------------------
# Ichki yordamchilar
# --------------------------------------------------------------------------
def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def _rows(
    buttons: Sequence[InlineKeyboardButton], per_row: int
) -> list[list[InlineKeyboardButton]]:
    return [list(buttons[i : i + per_row]) for i in range(0, len(buttons), per_row)]


def _nav_row(*, back: bool = True) -> list[InlineKeyboardButton]:
    row: list[InlineKeyboardButton] = []
    if back:
        row.append(_btn("⬅️ Orqaga", CB.REG_BACK))
    row.append(_btn("🏠 Bosh menyu", CB.MAIN))
    return row


def _markup(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


# --------------------------------------------------------------------------
# Asosiy menyu va umumiy
# --------------------------------------------------------------------------
def main_menu_kb(*, registered: bool, is_admin: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if registered:
        rows.append([_btn("👤 Mening ma'lumotlarim", CB.MY_DATA)])
        rows.append([_btn("✏️ Ma'lumotlarni yangilash", CB.REG_START)])
    else:
        rows.append([_btn("📝 Ro‘yxatdan o‘tish", CB.REG_START)])
    rows.append([_btn("ℹ️ Yordam", CB.HELP)])
    if is_admin:
        rows.append([_btn("🛠 Admin panel", CB.ADMIN_PANEL)])
    return _markup(rows)


def home_kb() -> InlineKeyboardMarkup:
    return _markup([[_btn("🏠 Bosh menyu", CB.MAIN)]])


def my_data_kb() -> InlineKeyboardMarkup:
    return _markup(
        [
            [_btn("✏️ Ma'lumotlarni yangilash", CB.REG_START)],
            [_btn("🏠 Bosh menyu", CB.MAIN)],
        ]
    )


def success_kb() -> InlineKeyboardMarkup:
    return _markup(
        [
            [_btn("👤 Mening ma'lumotlarim", CB.MY_DATA)],
            [_btn("🏠 Bosh menyu", CB.MAIN)],
        ]
    )


def subscription_kb(channels: Sequence[str]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"📢 {channel}", url=f"https://t.me/{channel.lstrip('@')}")]
        for channel in channels
    ]
    rows.append([_btn("✅ A'zolikni tekshirish", CB.SUB_CHECK)])
    rows.append([_btn("🏠 Bosh menyu", CB.MAIN)])
    return _markup(rows)


# --------------------------------------------------------------------------
# Ro‘yxatdan o‘tish bosqichlari
# --------------------------------------------------------------------------
def nav_kb(*, back: bool = True) -> InlineKeyboardMarkup:
    return _markup([_nav_row(back=back)])


def grade_kb() -> InlineKeyboardMarkup:
    buttons = [_btn(f"{grade}-sinf", f"{CB.GRADE}{grade}") for grade in GRADES]
    rows = _rows(buttons, 3)
    rows.append(_nav_row())
    return _markup(rows)


def districts_kb(districts: Sequence[District]) -> InlineKeyboardMarkup:
    buttons = [_btn(d.name, f"{CB.DISTRICT}{d.id}") for d in districts]
    rows = _rows(buttons, 2)
    rows.append(_nav_row())
    return _markup(rows)


def direction_kb() -> InlineKeyboardMarkup:
    rows = [[_btn(name, f"{CB.DIRECTION}{index}")] for index, name in enumerate(DIRECTIONS)]
    rows.append(_nav_row())
    return _markup(rows)


def confirm_kb() -> InlineKeyboardMarkup:
    return _markup(
        [
            [_btn("✅ Tasdiqlash", CB.CONFIRM_YES)],
            [
                _btn("✏️ Tahrirlash", CB.CONFIRM_EDIT),
                _btn("❌ Bekor qilish", CB.CONFIRM_CANCEL),
            ],
            _nav_row(),
        ]
    )


def edit_fields_kb() -> InlineKeyboardMarkup:
    buttons = [_btn(label, f"{CB.EDIT}{field}") for field, label in FIELD_LABELS.items()]
    rows = _rows(buttons, 2)
    rows.append(_nav_row())
    return _markup(rows)


def phone_request_kb() -> ReplyKeyboardMarkup:
    """Yagona ReplyKeyboard — faqat kontakt ulashish uchun."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamni ulashish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Pastdagi tugmani bosing 👇",
    )


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------
def admin_panel_kb() -> InlineKeyboardMarkup:
    return _markup(
        [
            [
                _btn("📊 Statistika", CB.ADMIN_STATS),
                _btn("📍 Hududlar", CB.ADMIN_DISTRICTS),
            ],
            [_btn("📥 Excel eksport", CB.ADMIN_EXPORT)],
            [_btn("🏠 Bosh menyu", CB.MAIN)],
        ]
    )


def admin_back_kb() -> InlineKeyboardMarkup:
    return _markup([[_btn("⬅️ Admin panel", CB.ADMIN_PANEL)]])


def admin_districts_kb(districts: Sequence[District]) -> InlineKeyboardMarkup:
    buttons = [_btn(f"❌ {d.name}", f"{CB.ADMIN_DEL_DISTRICT}{d.id}") for d in districts]
    rows = _rows(buttons, 2)
    rows.append([_btn("➕ Hudud qo‘shish", CB.ADMIN_ADD_DISTRICT)])
    rows.append([_btn("⬅️ Admin panel", CB.ADMIN_PANEL)])
    return _markup(rows)


def admin_add_district_cancel_kb() -> InlineKeyboardMarkup:
    return _markup([[_btn("⬅️ Hududlar", CB.ADMIN_DISTRICTS)]])


def export_cancel_kb() -> InlineKeyboardMarkup:
    return _markup([[_btn("❌ Bekor qilish", CB.EXPORT_CANCEL)]])
