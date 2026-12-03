"""PostgreSQL bilan ishlash: engine, sessiyalar va so‘rovlar."""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from config import DEFAULT_DISTRICTS, settings
from models import Base, District, Student

logger = logging.getLogger(__name__)

_connect_args: dict[str, Any] = {"ssl": "require"} if settings.database_ssl else {}

engine = create_async_engine(
    settings.database_url,
    pool_size=5,
    max_overflow=5,
    pool_pre_ping=True,
    pool_recycle=1800,
    hide_parameters=True,  # xatoliklarda foydalanuvchi ma'lumotlari logga tushmasin
    connect_args=_connect_args,
)
SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


# --------------------------------------------------------------------------
# Initsializatsiya
# --------------------------------------------------------------------------
async def init_db() -> None:
    """Jadvallarni xavfsiz yaratadi (mavjud bo‘lsa tegmaydi) va hududlarni yozadi."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _seed_districts()
    logger.info("Ma'lumotlar bazasi tayyor.")


async def close_db() -> None:
    await engine.dispose()


async def _seed_districts() -> None:
    async with SessionFactory() as session:
        count = await session.scalar(select(func.count(District.id)))
        if count:
            return
        session.add_all(
            District(name=name, sort_order=index)
            for index, name in enumerate(DEFAULT_DISTRICTS, start=1)
        )
        await session.commit()
        logger.info("Boshlang‘ich hududlar (%d ta) qo‘shildi.", len(DEFAULT_DISTRICTS))


# --------------------------------------------------------------------------
# O‘quvchilar
# --------------------------------------------------------------------------
async def get_student(telegram_id: int) -> Student | None:
    async with SessionFactory() as session:
        result = await session.execute(
            select(Student).where(Student.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()


async def upsert_student(
    telegram_id: int,
    *,
    full_name: str,
    phone_number: str,
    grade: int,
    region: str,
    district: str,
    school: str,
    direction: str,
) -> None:
    """Yangi yozuv yaratadi yoki mavjudini yangilaydi (bitta Telegram ID — bitta yozuv)."""
    values = {
        "full_name": full_name,
        "phone_number": phone_number,
        "grade": grade,
        "region": region,
        "district": district,
        "school": school,
        "direction": direction,
    }
    stmt = pg_insert(Student).values(telegram_id=telegram_id, **values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Student.telegram_id], set_=values
    )
    async with SessionFactory() as session:
        async with session.begin():
            await session.execute(stmt)


async def get_all_students() -> list[Student]:
    async with SessionFactory() as session:
        result = await session.execute(
            select(Student).order_by(Student.created_at, Student.id)
        )
        return list(result.scalars().all())


async def get_stats() -> dict[str, Any]:
    async with SessionFactory() as session:
        total = await session.scalar(select(func.count(Student.id))) or 0
        by_grade = (
            await session.execute(
                select(Student.grade, func.count())
                .group_by(Student.grade)
                .order_by(Student.grade)
            )
        ).all()
        by_direction = (
            await session.execute(
                select(Student.direction, func.count())
                .group_by(Student.direction)
                .order_by(func.count().desc(), Student.direction)
            )
        ).all()
        by_district = (
            await session.execute(
                select(Student.district, func.count())
                .group_by(Student.district)
                .order_by(func.count().desc(), Student.district)
            )
        ).all()
    return {
        "total": total,
        "by_grade": [(row[0], row[1]) for row in by_grade],
        "by_direction": [(row[0], row[1]) for row in by_direction],
        "by_district": [(row[0], row[1]) for row in by_district],
    }


# --------------------------------------------------------------------------
# Hududlar
# --------------------------------------------------------------------------
async def list_districts(active_only: bool = True) -> list[District]:
    stmt = select(District).order_by(District.sort_order, District.id)
    if active_only:
        stmt = stmt.where(District.is_active.is_(True))
    async with SessionFactory() as session:
        result = await session.execute(stmt)
        return list(result.scalars().all())


async def get_district(district_id: int) -> District | None:
    async with SessionFactory() as session:
        return await session.get(District, district_id)


async def add_district(name: str) -> str:
    """Hudud qo‘shadi. Natija: 'created', 'reactivated' yoki 'exists'."""
    async with SessionFactory() as session:
        async with session.begin():
            existing = (
                await session.execute(
                    select(District).where(func.lower(District.name) == name.lower())
                )
            ).scalar_one_or_none()
            if existing is not None:
                if existing.is_active:
                    return "exists"
                existing.is_active = True
                return "reactivated"
            max_order = await session.scalar(select(func.max(District.sort_order)))
            session.add(District(name=name, sort_order=(max_order or 0) + 1))
            return "created"


async def deactivate_district(district_id: int) -> str | None:
    """Hududni ro‘yxatdan olib tashlaydi (eski yozuvlar saqlanib qoladi). Nomini qaytaradi."""
    async with SessionFactory() as session:
        async with session.begin():
            district = await session.get(District, district_id)
            if district is None or not district.is_active:
                return None
            await session.execute(
                update(District).where(District.id == district_id).values(is_active=False)
            )
            return district.name
