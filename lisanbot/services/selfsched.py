"""O'quvchi darslarini o'zi belgilaydi (ilovada, menejersiz).

- **Haftalik jadval** — to'lovdan keyin (va keyinroq o'zgartirish uchun): o'qituvchining ish vaqti va bo'sh
  joylaridan o'quvchi o'z shahri vaqtida tanlaydi; darslar darhol yaratiladi, o'qituvchiga xabar boradi.
- **Darsni ko'chirish** — qoidaga sig'sa (``student_reschedule_min_hours`` oldin, paketda
  ``student_reschedules_per_package`` marta): bo'sh vaqtni tanlaydi, dars darhol ko'chadi.

Bo'sh vaqt: o'qituvchi profilidagi ish vaqti (``profile.windows``), o'qituvchi va o'quvchining boshqa darslari
(orasida ``trial_gap_min`` tanaffus), o'qituvchining kunlik dars chegarasi va o'quvchi vaqti bilan
``lesson_local_from``–``lesson_local_to`` oralig'i.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import local, local_to_utc, utcnow
from ..models import Enrollment, Lesson, Payment, RescheduleRequest, User
from . import lessons
from . import profile as P
from .core import Ctx, get_policy, notify

TZ = P.TZ  # o'qituvchilar ish vaqti — Toshkent
STEP = 30  # daqiqa: vaqtlar :00 va :30 da
WD_KEYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]  # rules.parse_schedule shu nomlarni tushunadi


@dataclass
class WeekSlot:
    wd: int  # o'quvchi zonasidagi hafta kuni (0 — dushanba)
    at: time  # o'quvchi zonasidagi vaqt
    first: datetime  # birinchi dars (UTC)


async def enabled(session: AsyncSession) -> bool:
    return bool((await get_policy(session)).student_self_schedule)


def _edge(policy, now: datetime) -> datetime:
    """Shu vaqtgacha hech narsa o'zgarmaydi (yaqin darsdan jadval o'zgartirib qochib bo'lmaydi)."""
    return now + timedelta(hours=max(policy.student_reschedule_min_hours, policy.trial_min_lead_hours))


async def free_starts(session: AsyncSession, teacher: User, student: User, tz: str, lo: datetime, hi: datetime,
                      minutes: int, exclude: set[int] | frozenset[int] = frozenset()) -> list[datetime]:
    """[lo, hi] oralig'idagi hamma mos boshlanish vaqtlari (UTC naive), tartib bilan."""
    p = await get_policy(session)
    gap = timedelta(minutes=p.trial_gap_min)
    rows = await session.scalars(select(Lesson).where(
        (Lesson.teacher_id == teacher.id) | (Lesson.student_id == student.id),
        Lesson.status.in_(("scheduled", "in_progress")),
        Lesson.starts_at >= lo - timedelta(hours=4), Lesson.starts_at <= hi + timedelta(hours=4)))
    busy: list[tuple[datetime, datetime]] = []
    per_day: dict = {}
    for les in rows:
        if les.id in exclude:
            continue
        busy.append((les.starts_at, les.starts_at + timedelta(minutes=les.duration_min or 60)))
        if les.teacher_id == teacher.id:
            d = local(les.starts_at, TZ).date()
            per_day[d] = per_day.get(d, 0) + 1
    limit = teacher.max_lessons_day or p.teacher_max_lessons_day
    w_lo, w_hi = p.lesson_local_from * 60, p.lesson_local_to * 60
    dur = timedelta(minutes=minutes)
    out: set[datetime] = set()
    d, last = local(lo, TZ).date() - timedelta(days=1), local(hi, TZ).date()
    while d <= last:
        for ws, we in P.windows(teacher, d):
            s = max(ws, lo).replace(second=0, microsecond=0)
            if s.minute % STEP:
                s += timedelta(minutes=STEP - s.minute % STEP)
            if s < lo:
                s += timedelta(minutes=STEP)
            while s + dur <= we and s <= hi:
                e = s + dur
                sl = local(s, tz)
                m0 = sl.hour * 60 + sl.minute
                if (w_lo <= m0 and m0 + minutes <= w_hi
                        and (not limit or per_day.get(local(s, TZ).date(), 0) < limit)
                        and not any(bs - gap < e and s < be + gap for bs, be in busy)):
                    out.add(s)
                s += timedelta(minutes=STEP)
        d += timedelta(days=1)
    return sorted(out)


# ================================================================ haftalik jadval
async def week_options(session: AsyncSession, enr: Enrollment, now: datetime | None = None) -> list[WeekSlot]:
    """Haftalik jadval uchun tanlovlar: kelgusi 2 hafta ichidagi hamma takrorlanishi bo'sh bo'lgan (kun, vaqt)."""
    now = now or utcnow()
    p = await get_policy(session)
    teacher = await session.get(User, enr.teacher_id) if enr.teacher_id else None
    if teacher is None:
        return []
    student = await session.get(User, enr.student_id)
    lo = _edge(p, now)
    until = now + timedelta(days=lessons.HORIZON_DAYS + 1)
    own = set(await session.scalars(select(Lesson.id).where(
        Lesson.enrollment_id == enr.id, Lesson.kind == "regular", Lesson.status == "scheduled", Lesson.starts_at > lo)))
    # shu yozilishda bor vaqtlar (har qanday holat) qayta yaratilmaydi — ular «oraliq»ni buzmaydi
    have = set(await session.scalars(select(Lesson.starts_at).where(Lesson.enrollment_id == enr.id)))
    free = set(await free_starts(session, teacher, student, enr.tz, lo, until + timedelta(days=1), p.lesson_minutes, own))
    seen: dict[tuple[int, time], datetime | None] = {}
    for s in sorted(free):
        sl = local(s, enr.tz)
        key = (sl.weekday(), sl.time().replace(tzinfo=None))
        if key in seen:
            continue
        seen[key] = None
        # oldingi takrorlanish hozirdan keyin bo'lsa — u tekshirilmay yaratilib qoladi (yoki band): tanlov emas
        prev = local_to_utc(sl.date() - timedelta(days=7), key[1], enr.tz)
        if prev > now and prev not in have:
            continue
        k, ok = 1, True
        while True:
            nxt = local_to_utc(sl.date() + timedelta(days=7 * k), key[1], enr.tz)
            if nxt > until:
                break
            if nxt not in free:
                ok = False
                break
            k += 1
        if ok:
            seen[key] = s
    return [WeekSlot(wd, at, s) for (wd, at), s in sorted(seen.items()) if s is not None]


def schedule_text(picks: list[tuple[int, time]]) -> str:
    return ", ".join(f"{WD_KEYS[wd]} {at:%H:%M}" for wd, at in sorted(picks))


async def choose_week(session: AsyncSession, ctx: Ctx, enr: Enrollment, student: User,
                      picks: list[tuple[int, time]], now: datetime | None = None) -> str:
    """O'quvchi haftalik jadvalni tanladi. Natija: ok | taken. Xato kiritilsa — ValueError."""
    from .booking import _lock
    from .tasks import close_by_ref

    now = now or utcnow()
    p = await get_policy(session)
    if len(picks) != enr.days_per_week:
        raise ValueError(f"Haftasiga {enr.days_per_week} kun tanlang")
    if len({wd for wd, _ in picks}) != len(picks):
        raise ValueError("Bir kunga bitta dars")
    if enr.teacher_id:
        await _lock(session, enr.teacher_id)
    opts = {(o.wd, o.at) for o in await week_options(session, enr, now)}
    if any(x not in opts for x in picks):
        return "taken"
    clash = await lessons.set_schedule(session, ctx, enr, schedule_text(picks), student, now=now,
                                       keep_before=_edge(p, now))
    if clash:
        return "taken"
    await close_by_ref(session, f"enr:{enr.id}", None, "o'quvchi jadvalni o'zi tanladi", kinds=("schedule",))
    return "ok"


# ================================================================ darsni ko'chirish
async def move_options(session: AsyncSession, les: Lesson, now: datetime | None = None) -> list[datetime]:
    now = now or utcnow()
    p = await get_policy(session)
    teacher = await session.get(User, les.teacher_id)
    student = await session.get(User, les.student_id)
    tz = student.tz or TZ
    lo = now + timedelta(hours=p.trial_min_lead_hours)
    hi = now + timedelta(days=p.self_move_days)
    taken = set(await session.scalars(select(Lesson.starts_at).where(
        Lesson.enrollment_id == les.enrollment_id, Lesson.status != "cancelled"))) if les.enrollment_id else set()
    starts = await free_starts(session, teacher, student, tz, lo, hi, les.duration_min or p.lesson_minutes, {les.id})
    return [s for s in starts if s != les.starts_at and s not in taken]


async def move(session: AsyncSession, ctx: Ctx, les: Lesson, student: User, start: datetime,
               now: datetime | None = None) -> Lesson | str:
    """O'quvchi darsni o'zi ko'chiradi. Natija: yangi dars yoki sabab (past | limit | too_late | taken | bad)."""
    from .booking import _lock

    now = now or utcnow()
    if les.status != "scheduled" or les.kind == "trial":
        return "bad"
    chk = await lessons.student_reschedule_check(session, les, now)
    if not chk.ok:
        return chk.reason
    await _lock(session, les.teacher_id)
    if start not in await move_options(session, les, now):
        return "taken"
    req = RescheduleRequest(lesson_id=les.id, student_id=les.student_id, requested_by_id=student.id, side="student",
                            wish="O'quvchi ilovada yangi vaqtni o'zi tanladi")
    session.add(req)
    await session.flush()
    new = await lessons.move_lesson(session, ctx, req, start, student, now)
    if isinstance(new, list):
        await session.delete(req)
        return "taken"
    return new


# ================================================================ eslatma va zaxira
async def pick_prompt(session: AsyncSession, enr: Enrollment, student: User) -> None:
    """To'lov tasdiqlandi, jadval yo'q: o'quvchiga «ilovada vaqtlaringizni tanlang»."""
    from ..bot.keyboards import app_kb
    from ..i18n import t

    await notify(session, student, t("pick_schedule", student.lang, n=enr.days_per_week),
                 markup=app_kb(student.lang, tab="schedule"), dedup=f"pickweek:{enr.id}")


async def tick(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    """To'lovdan ``schedule_pick_hours`` o'tib ham jadval tanlanmasa — administratorga «jadval tuzish» vazifasi."""
    from .tasks import create_task

    now = now or utcnow()
    p = await get_policy(session)
    if not p.student_self_schedule:
        return 0
    n = 0
    for enr in await session.scalars(select(Enrollment).where(Enrollment.status == "pending_schedule")):
        paid = await session.scalar(select(func.min(Payment.confirmed_at)).where(
            Payment.enrollment_id == enr.id, Payment.status == "confirmed"))
        if paid is None or now - paid < timedelta(hours=p.schedule_pick_hours):
            continue
        st = await session.get(User, enr.student_id)
        n += bool(await create_task(
            session, ctx, title=f"Jadval tanlanmadi: {st.full_name}",
            body=(f"{enr.course.name}, haftasiga {enr.days_per_week} kun. O'quvchi {p.schedule_pick_hours} soatda ilovada "
                  f"vaqt tanlamadi — qo'ng'iroq qilib yordam bering yoki /schedule {enr.id}"),
            group="B", kind="schedule", ref=f"enr:{enr.id}", student_id=st.id, dedup_key=f"schedule:{enr.id}", now=now))
    return n
