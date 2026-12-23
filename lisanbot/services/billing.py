"""Dars balansi va to'lov muddati — "paket modeli".

Spec da ikki xil model aralashgan edi: 4-bo'limda "to'lov davri" (28 kun), 6-bo'limdagi
freeze misolida esa "to'langan darslar soni". Bu yerda bitta model: o'quvchi N ta dars
sotib oladi; keyingi to'lov sanasi = qoplanmagan birinchi darsning vaqti. Freeze, bayram,
ko'chirish va qayta darslar shu bilan avtomatik to'g'ri hisoblanadi.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.rules import occurrences, parse_schedule
from ..domain.timeutil import as_utc, local, local_to_utc, utcnow
from ..models import Enrollment, Freeze, Lesson, Payment


async def paid_lessons(session: AsyncSession, enrollment_id: int) -> int:
    v = await session.scalar(
        select(func.coalesce(func.sum(Payment.lessons), 0))
        .where(Payment.enrollment_id == enrollment_id, Payment.status == "confirmed")
    )
    return int(v or 0)


async def charged_lessons(session: AsyncSession, enrollment_id: int) -> int:
    v = await session.scalar(
        select(func.count(Lesson.id)).where(Lesson.enrollment_id == enrollment_id, Lesson.charged.is_(True))
    )
    return int(v or 0)


async def balance(session: AsyncSession, enrollment_id: int) -> int:
    """Qolgan to'langan darslar. Manfiy — qarzga o'tilgan darslar."""
    return await paid_lessons(session, enrollment_id) - await charged_lessons(session, enrollment_id)


async def balances(session: AsyncSession, enrollment_ids: list[int]) -> dict[int, int]:
    """``balance`` — bir nechta yozilish uchun bitta so'rovda (ro'yxatlar)."""
    ids = enrollment_ids or [0]
    paid = dict((await session.execute(select(Payment.enrollment_id, func.sum(Payment.lessons)).where(
        Payment.enrollment_id.in_(ids), Payment.status == "confirmed").group_by(Payment.enrollment_id))).all())
    used = dict((await session.execute(select(Lesson.enrollment_id, func.count(Lesson.id)).where(
        Lesson.enrollment_id.in_(ids), Lesson.charged.is_(True)).group_by(Lesson.enrollment_id))).all())
    return {i: int(paid.get(i) or 0) - int(used.get(i) or 0) for i in enrollment_ids}


async def paid_months_before(session: AsyncSession, student_id: int) -> int:
    v = await session.scalar(
        select(func.coalesce(func.sum(Payment.months), 0))
        .where(Payment.student_id == student_id, Payment.status == "confirmed")
    )
    return int(v or 0)


async def has_confirmed_payment(session: AsyncSession, student_id: int) -> bool:
    return bool(await session.scalar(
        select(Payment.id).where(Payment.student_id == student_id, Payment.status == "confirmed").limit(1)
    ))


async def package_start(session: AsyncSession, enrollment_id: int) -> datetime:
    """Joriy paket boshlangan vaqt — oxirgi tasdiqlangan to'lov (ko'chirish limiti shu davrga)."""
    v = await session.scalar(
        select(func.max(Payment.confirmed_at))
        .where(Payment.enrollment_id == enrollment_id, Payment.status == "confirmed",
               (Payment.installment_no.is_(None)) | (Payment.installment_no == 1))
    )
    return v or datetime(2000, 1, 1)


async def active_freezes(session: AsyncSession, enrollment_id: int) -> list[Freeze]:
    return list(await session.scalars(
        select(Freeze).where(Freeze.enrollment_id == enrollment_id, Freeze.status == "active")
    ))


async def upcoming_lesson_times(session: AsyncSession, enr: Enrollment, now: datetime, count: int) -> list[datetime]:
    """Kelgusi ``count`` ta dars vaqti: bazadagi rejalashtirilganlar + jadval bo'yicha proyeksiya."""
    rows = list(await session.scalars(
        select(Lesson.starts_at).where(Lesson.enrollment_id == enr.id, Lesson.status == "scheduled",
                                       Lesson.charged.is_(False), Lesson.starts_at >= now)
        .order_by(Lesson.starts_at)
    ))
    if len(rows) >= count or not enr.schedule:
        return rows[:count]
    all_starts = set(await session.scalars(select(Lesson.starts_at).where(Lesson.enrollment_id == enr.id)))
    freezes = await active_freezes(session, enr.id)
    slots = parse_schedule(enr.schedule)
    start_day = local(max([now] + rows), enr.tz).date()
    out = list(rows)
    day = start_day
    for _ in range(26):  # ~half a year of weeks
        for d, t in occurrences(slots, day, day + timedelta(days=6)):
            ts = local_to_utc(d, t, enr.tz)
            if ts <= (out[-1] if out else now) or ts in all_starts:
                continue
            if enr.start_date and d < enr.start_date:
                continue
            if any(f.start_date <= d <= f.end_date for f in freezes):
                continue
            out.append(ts)
            if len(out) >= count:
                return out
        day += timedelta(days=7)
    return out


async def recompute_due(session: AsyncSession, enr: Enrollment, now: datetime | None = None) -> datetime | None:
    """``next_due_at`` ni yangilash. Balans manfiy bo'lsa — eski (o'tib ketgan) sana saqlanadi."""
    now = now or utcnow()
    if not enr.schedule or enr.status in ("ended",):
        enr.next_due_at = None
        return None
    b = await balance(session, enr.id)
    if b <= 0 and enr.next_due_at and enr.next_due_at <= now:
        return enr.next_due_at  # allaqachon muddati o'tgan — sana siljimaydi
    times = await upcoming_lesson_times(session, enr, now, max(b, 0) + 1)
    if len(times) > max(b, 0):
        enr.next_due_at = times[max(b, 0)]
    elif b < 0:
        enr.next_due_at = now
    else:
        enr.next_due_at = None
    return enr.next_due_at


def overdue_days(enr: Enrollment, now: datetime) -> int:
    if not enr.next_due_at or enr.next_due_at > now:
        return -1
    return (as_utc(now) - as_utc(enr.next_due_at)).days
