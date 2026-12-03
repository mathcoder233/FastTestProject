"""O‘quvchilar ro‘yxatini professional Excel (.xlsx) faylga aylantirish."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import timezone
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from config import UZ_TZ
from models import Student

HEADERS = (
    "№",
    "F.I.Sh.",
    "Telefon raqam",
    "Sinf",
    "Viloyat",
    "Tuman/shahar",
    "Maktab",
    "Yo‘nalish",
    "Ro‘yxatdan o‘tgan sana",
    "Telegram ID",
)

DATE_FORMAT = "DD.MM.YYYY HH:MM"
_DATE_DISPLAY_LEN = 16
_MIN_WIDTH = 6
_MAX_WIDTH = 55


def build_students_workbook(students: Sequence[Student]) -> bytes:
    """Excel faylni xotirada yaratib, bayt ko‘rinishida qaytaradi."""
    wb = Workbook()
    ws = wb.active
    ws.title = "O‘quvchilar"

    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill("solid", start_color="1F4E78", end_color="1F4E78")
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Sarlavha qatori
    for col, title in enumerate(HEADERS, start=1):
        cell = ws.cell(row=1, column=col, value=title)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 32

    widths = [len(title) for title in HEADERS]
    ordered = sorted(students, key=lambda s: (s.created_at, s.id))

    for number, student in enumerate(ordered, start=1):
        created = student.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        created = created.astimezone(UZ_TZ).replace(tzinfo=None)

        values = (
            number,
            student.full_name,
            student.phone_number,
            student.grade,
            student.region,
            student.district,
            student.school,
            student.direction,
            created,
            student.telegram_id,
        )
        row = number + 1
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=row, column=col)
            cell.value = value
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=False)

            if isinstance(value, str):
                # Formula in'ektsiyasidan himoya: matn har doim matn sifatida yoziladi
                cell.data_type = "s"
                display_len = len(value)
            elif col == 9:
                cell.number_format = DATE_FORMAT
                cell.alignment = Alignment(horizontal="center", vertical="center")
                display_len = _DATE_DISPLAY_LEN
            elif col == 4:
                cell.number_format = '0"-sinf"'
                cell.alignment = Alignment(horizontal="center", vertical="center")
                display_len = 7
            elif col == 10:
                cell.number_format = "0"
                cell.alignment = Alignment(horizontal="left", vertical="center")
                display_len = len(str(value))
            else:  # № ustuni
                cell.alignment = Alignment(horizontal="center", vertical="center")
                display_len = len(str(value))

            if col == 3:
                cell.number_format = "@"  # telefon raqam matn formatida (+998...)
            widths[col - 1] = max(widths[col - 1], display_len)

    # Ustun kengliklari
    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = min(
            max(width + 3, _MIN_WIDTH), _MAX_WIDTH
        )

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(HEADERS))}{max(ws.max_row, 1)}"

    wb.properties.title = "Ro‘yxatdan o‘tgan o‘quvchilar"
    wb.properties.creator = "Student Registration Bot"

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
