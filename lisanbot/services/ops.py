"""O'qituvchi va administrator vazifalari (Nozima va o'qituvchi hujjatlari bo'yicha).

- o'qituvchi haftalik bo'sh vaqtini o'z smenasi ichida kiritadi — administrator 3 soatda tasdiqlaydi;
- «Darsga kela olmayman» — administratorga o'rinbosar topish vazifasi (15 daqiqa; darsgacha 2 soatdan ko'p
  bo'lsa 2 soat), bitta darsga o'rinbosar biriktiriladi (to'qnashuv va kunlik limit tekshiriladi);
- o'qituvchining kunlik maksimum darslari (Umida belgilaydi);
- sinov darsi 8 qadamli shablon: o'qituvchi «Bajarildi» deb belgilaydi, sotuv va administrator ko'radi;
- dars yozuvini o'quvchiga ochish (o'quvchi so'raydi — administrator 24 soatda ochadi);
- yo'qotilgan o'quvchilarga 6 oy davomida oyiga bitta foydali xabar (administrator yozadi, Umida tasdiqlaydi);
- mavjud o'quvchilarni jadvaldan (Excel/CSV) ko'chirish.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import rules
from ..domain.timeutil import STATE_TZ, fmt_local, local, local_to_utc, parse_hhmm, parse_shifts, tz_for_state, utcnow
from ..models import (
    Availability, Course, Enrollment, Lesson, Payment, Recording, Role, StatusChange, StudentStatus, Task, TrialStep,
    User, WinbackMessage,
)
from ..textutil import esc
from .core import Ctx, audit, get_policy, notify, notify_roles, set_student_status
from .tasks import close_by_ref, create_task

WEEKDAYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
MANAGE = (Role.ADMIN, Role.FINANCE, Role.OWNER)


def _mins(t: time) -> int:
    return t.hour * 60 + t.minute


def _ranges(a: time, b: time) -> list[tuple[int, int]]:
    """Smena oralig'i daqiqalarda; yarim tundan o'tsa (16:00-00:00, 22:00-02:00) — ikki bo'lak."""
    sa, sb = _mins(a), _mins(b) or 1440
    return [(sa, sb)] if sb > sa else [(sa, 1440), (0, sb)]


def in_shift(start: time, end: time, shift: str | None) -> bool:
    shifts = parse_shifts(shift)
    if not shifts:
        return True
    s, e = _mins(start), _mins(end) or 1440
    return e > s and any(lo <= s and e <= hi for a, b in shifts for lo, hi in _ranges(a, b))


def fmt_slots(rows) -> str:
    return ", ".join(f"{WEEKDAYS[r.weekday]} {r.start}–{r.end}" for r in sorted(rows, key=lambda r: (r.weekday, r.start)))


# ================================================================ bo'sh vaqt
async def availability_of(session: AsyncSession, teacher_id: int) -> dict:
    rows = list(await session.scalars(select(Availability).where(Availability.teacher_id == teacher_id,
                                                                 Availability.status.in_(("pending", "approved")))))
    pack = lambda st: [{"weekday": r.weekday, "day": WEEKDAYS[r.weekday], "start": r.start, "end": r.end}  # noqa: E731
                       for r in sorted(rows, key=lambda r: (r.weekday, r.start)) if r.status == st]
    return {"approved": pack("approved"), "pending": pack("pending")}


async def submit_availability(session: AsyncSession, ctx: Ctx, teacher: User, slots: list[dict],
                              now: datetime | None = None) -> list[Availability]:
    """O'qituvchi haftalik bo'sh vaqtini yuboradi (o'z smenasi ichida). Administrator tasdiqlaguncha «kutilmoqda»."""
    now = now or utcnow()
    if teacher.role != Role.TEACHER:
        raise PermissionError("Faqat o'qituvchi")
    if not slots or len(slots) > 40:
        raise ValueError("Kamida bitta (ko'pi bilan 40 ta) vaqt oralig'ini kiriting")
    rows = []
    for s in slots:
        try:
            wd = int(s.get("weekday"))
            a, b = parse_hhmm(str(s.get("start"))), parse_hhmm(str(s.get("end")))
        except (TypeError, ValueError):
            raise ValueError("Vaqt noto'g'ri (masalan 16:00–20:00)") from None
        if not 0 <= wd <= 6:
            raise ValueError("Hafta kuni noto'g'ri")
        if not in_shift(a, b, teacher.shift):
            raise ValueError(f"{WEEKDAYS[wd]} {a:%H:%M}–{b:%H:%M} smenangizdan tashqarida ({teacher.shift})")
        rows.append(Availability(teacher_id=teacher.id, weekday=wd, start=f"{a:%H:%M}", end=f"{b:%H:%M}", created_at=now))
    await session.execute(delete(Availability).where(Availability.teacher_id == teacher.id,
                                                     Availability.status.in_(("pending", "rejected"))))
    session.add_all(rows)
    await session.flush()
    await create_task(session, ctx, title=f"O'qituvchi bo'sh vaqtini tasdiqlash: {teacher.full_name}",
                      body=f"{fmt_slots(rows)}\nSmena: {teacher.shift or '-'}", group="C", kind="availability",
                      ref=f"avail:{teacher.id}", dedup_key=f"avail:{teacher.id}:{now:%Y%m%d%H%M%S%f}", now=now)
    await audit(session, teacher, "availability.submit", "user", teacher.id, {"slots": len(rows)})
    return rows


async def decide_availability(session: AsyncSession, ctx: Ctx, actor: User, teacher: User, approve: bool,
                              note: str | None = None, now: datetime | None = None) -> int:
    now = now or utcnow()
    if actor.role not in MANAGE:
        raise PermissionError("Bo'sh vaqtni administrator tasdiqlaydi")
    pending = list(await session.scalars(select(Availability).where(Availability.teacher_id == teacher.id,
                                                                    Availability.status == "pending")))
    if not pending:
        raise ValueError("Tasdiqlanadigan bo'sh vaqt yo'q")
    if approve:
        await session.execute(delete(Availability).where(Availability.teacher_id == teacher.id,
                                                         Availability.status == "approved"))
    for r in pending:
        r.status, r.decided_by_id, r.decided_at = ("approved" if approve else "rejected"), actor.id, now
    await close_by_ref(session, f"avail:{teacher.id}", actor, "tasdiqlandi" if approve else "rad etildi")
    await notify(session, teacher, ("✅ Bo'sh vaqtingiz tasdiqlandi: " if approve else "❌ Bo'sh vaqtingiz rad etildi: ")
                 + esc(fmt_slots(pending)) + (f"\nIzoh: {esc(note)}" if note else ""))
    await audit(session, actor, "availability." + ("approve" if approve else "reject"), "user", teacher.id)
    return len(pending)


async def is_available(session: AsyncSession, teacher: User, starts_at: datetime, minutes: int) -> bool | None:
    """Dars o'qituvchining tasdiqlangan bo'sh vaqtiga to'g'ri keladimi. Bo'sh vaqt kiritilmagan bo'lsa — None."""
    rows = list(await session.scalars(select(Availability).where(Availability.teacher_id == teacher.id,
                                                                 Availability.status == "approved")))
    if not rows:
        return None
    lt = local(starts_at, teacher.tz or "Asia/Tashkent")
    s = lt.hour * 60 + lt.minute
    e = s + minutes
    for r in rows:
        if r.weekday == lt.weekday():
            for lo, hi in _ranges(parse_hhmm(r.start), parse_hhmm(r.end)):
                if lo <= s and e <= hi:
                    return True
    return False


# ================================================================ kunlik limit
async def day_limit_error(session: AsyncSession, teacher: User, starts_at: datetime,
                          exclude_id: int | None = None) -> str | None:
    """O'qituvchining shu kundagi darslari kunlik limitga yetgan bo'lsa — xato matni."""
    policy = await get_policy(session)
    limit = teacher.max_lessons_day or policy.teacher_max_lessons_day
    if not limit:
        return None
    tz = teacher.tz or "Asia/Tashkent"
    day = local(starts_at, tz).date()
    lo = local_to_utc(day, time(0, 0), tz)
    hi = local_to_utc(day + timedelta(days=1), time(0, 0), tz)
    q = select(func.count(Lesson.id)).where(Lesson.teacher_id == teacher.id, Lesson.starts_at >= lo, Lesson.starts_at < hi,
                                            Lesson.status.in_(("scheduled", "in_progress", "done")))
    if exclude_id:
        q = q.where(Lesson.id != exclude_id)
    n = int(await session.scalar(q) or 0)
    if n >= limit:
        return f"{teacher.full_name}: {day:%d.%m} kuni darslar kunlik limitga yetgan ({n}/{limit})"
    return None


# ================================================================ o'rinbosar
async def cant_come(session: AsyncSession, ctx: Ctx, teacher: User, les: Lesson, reason: str,
                    now: datetime | None = None) -> Task | None:
    """O'qituvchi darsga kela olmaydi — administratorga o'rinbosar topish vazifasi."""
    now = now or utcnow()
    if les.teacher_id != teacher.id:
        raise PermissionError("Bu dars sizniki emas")
    if les.status != "scheduled" or les.starts_at <= now:
        raise ValueError("Faqat oldindagi rejalashtirilgan darsga")
    if not (reason or "").strip():
        raise ValueError("Sababini yozing")
    left = les.starts_at - now
    sla = 15 if left <= timedelta(hours=2) else 120
    task = await create_task(
        session, ctx, title=f"O'rinbosar kerak: {les.student.full_name} ({fmt_local(les.starts_at, ctx.tz)})",
        body=f"{teacher.full_name} darsga kela olmaydi. Sabab: {reason.strip()[:300]}\nDars: {fmt_local(les.starts_at, ctx.tz)}",
        group="D", kind="substitute", severity="red", sla_minutes=sla, ref=f"sub:{les.id}",
        dedup_key=f"sub:{les.id}:{teacher.id}", student_id=les.student_id, created_by=teacher, now=now)
    await audit(session, teacher, "lesson.cant_come", "lesson", les.id, {"reason": reason.strip()[:300], "sla": sla})
    return task


async def substitute_options(session: AsyncSession, les: Lesson) -> list[dict]:
    """O'rinbosar bo'la oladigan o'qituvchilar: band emas, kunlik limit to'lmagan; bo'sh vaqti mosligi ko'rsatiladi."""
    from .lessons import conflicts

    out = []
    for t in await session.scalars(select(User).where(User.role == Role.TEACHER, User.is_active.is_(True),
                                                      User.id != les.teacher_id).order_by(User.full_name)):
        busy = await conflicts(session, t.id, -1, [les.starts_at], les.duration_min, exclude_ids={les.id})
        limit = await day_limit_error(session, t, les.starts_at)
        out.append({"id": t.id, "name": t.full_name, "shift": t.shift, "busy": bool(busy), "limit": limit,
                    "available": await is_available(session, t, les.starts_at, les.duration_min)})
    out.sort(key=lambda x: (x["busy"] or bool(x["limit"]), x["available"] is False, x["name"]))
    return out


async def assign_substitute(session: AsyncSession, ctx: Ctx, actor: User, les: Lesson, new: User,
                            now: datetime | None = None) -> list[Lesson] | Lesson:
    from .lessons import conflicts

    now = now or utcnow()
    if actor.role not in MANAGE:
        raise PermissionError("O'rinbosarni administrator biriktiradi")
    if les.status != "scheduled":
        raise ValueError("Faqat rejalashtirilgan darsga")
    if new.role != Role.TEACHER or not new.is_active or new.id == les.teacher_id:
        raise ValueError("Boshqa faol o'qituvchini tanlang")
    clash = await conflicts(session, new.id, les.student_id, [les.starts_at], les.duration_min, exclude_ids={les.id})
    if clash:
        return clash
    err = await day_limit_error(session, new, les.starts_at)
    if err:
        raise ValueError(err)
    old = les.teacher
    les.teacher = new
    les.teacher_joined_at = None
    les.note = f"o'rinbosar ({old.full_name} o'rniga)"
    await session.flush()
    await close_by_ref(session, f"sub:{les.id}", actor, f"o'rinbosar: {new.full_name}")
    when_t = fmt_local(les.starts_at, new.tz or ctx.tz)
    await notify(session, new, f"🔁 Sizga o'rinbosar dars: <b>{esc(les.student.full_name)}</b> — {when_t}\n"
                               f"({esc(old.full_name)} o'rniga). Darsga ilovadan kirasiz.")
    await notify(session, old, f"ℹ️ {fmt_local(les.starts_at, old.tz or ctx.tz)} dagi darsingizni "
                               f"{esc(new.full_name)} o'tadi.")
    await notify(session, les.student, f"ℹ️ {fmt_local(les.starts_at, les.student.tz)} dagi darsni "
                                       f"<b>{esc(new.full_name)}</b> o'tadi (o'qituvchingiz o'rniga). Vaqt o'zgarmadi.")
    await audit(session, actor, "lesson.substitute", "lesson", les.id, {"from": old.id, "to": new.id})
    return les


# ================================================================ sinov darsi qadamlari
async def trial_steps(session: AsyncSession, les: Lesson) -> list[dict]:
    policy = await get_policy(session)
    done = {s.step: s.done_at for s in await session.scalars(select(TrialStep).where(TrialStep.lesson_id == les.id))}
    return [{"n": i, "text": txt, "done": i in done} for i, txt in enumerate(policy.trial_template_steps, 1)]


async def mark_step(session: AsyncSession, actor: User, les: Lesson, n: int, done: bool) -> list[dict]:
    policy = await get_policy(session)
    if les.kind != "trial":
        raise ValueError("Faqat sinov darsida")
    if actor.id != les.teacher_id:
        raise PermissionError("Qadamlarni o'qituvchi belgilaydi")
    if not 1 <= n <= len(policy.trial_template_steps):
        raise ValueError("Qadam noto'g'ri")
    row = await session.scalar(select(TrialStep).where(TrialStep.lesson_id == les.id, TrialStep.step == n))
    if done and row is None:
        session.add(TrialStep(lesson_id=les.id, step=n, user_id=actor.id))
    elif not done and row is not None:
        await session.delete(row)
    await session.flush()
    return await trial_steps(session, les)


async def steps_done(session: AsyncSession, lesson_id: int) -> int:
    return int(await session.scalar(select(func.count(TrialStep.id)).where(TrialStep.lesson_id == lesson_id)) or 0)


# ================================================================ dars yozuvini o'quvchiga ochish
async def request_recording(session: AsyncSession, ctx: Ctx, student: User, les: Lesson,
                            now: datetime | None = None) -> Task | None:
    now = now or utcnow()
    if les.student_id != student.id:
        raise PermissionError("Bu dars sizniki emas")
    if les.rec_shared_at:
        raise ValueError("Yozuv allaqachon ochilgan")
    has = await session.scalar(select(Recording.id).where(Recording.lesson_id == les.id, Recording.done.is_(True),
                                                          Recording.storage != "gone").limit(1))
    if not has:
        gone = await session.scalar(select(Recording.id).where(Recording.lesson_id == les.id,
                                                               Recording.storage == "gone").limit(1))
        raise ValueError("Bu dars yozuvi saqlash muddati tugagani uchun o'chirilgan" if gone else "Bu dars yozuvi yo'q")
    return await create_task(session, ctx, title=f"Dars yozuvini o'quvchiga ochish: {student.full_name}",
                             body=f"Dars: {fmt_local(les.starts_at, ctx.tz)} · {les.teacher.full_name}",
                             group="C", kind="rec_share", sla_minutes=24 * 60, ref=f"recshare:{les.id}",
                             dedup_key=f"recshare:{les.id}", student_id=student.id, now=now)


async def share_recording(session: AsyncSession, ctx: Ctx, actor: User, les: Lesson, open_: bool = True,
                          now: datetime | None = None) -> None:
    now = now or utcnow()
    if actor.role not in MANAGE:
        raise PermissionError("Yozuvni administrator ochadi")
    les.rec_shared_at = now if open_ else None
    await close_by_ref(session, f"recshare:{les.id}", actor, "ochildi" if open_ else "yopildi")
    if open_:
        await notify(session, les.student, f"🎬 {fmt_local(les.starts_at, les.student.tz)} dagi dars yozuvi ilovada "
                                           f"ochildi — «Darslar» bo'limida ko'rishingiz mumkin.")
    await audit(session, actor, "recording." + ("share" if open_ else "unshare"), "lesson", les.id)


# ================================================================ yo'qotilgan o'quvchilar: oylik foydali xabar
async def winback_list(session: AsyncSession) -> list[dict]:
    rows = {w.month_no: w for w in await session.scalars(select(WinbackMessage))}
    return [{"month": m, "text": rows[m].text if m in rows else "", "status": rows[m].status if m in rows else "empty"}
            for m in range(1, 7)]


async def winback_save(session: AsyncSession, actor: User, month: int, text: str) -> WinbackMessage:
    if actor.role not in MANAGE:
        raise PermissionError("Ruxsat yo'q")
    if not 1 <= month <= 6:
        raise ValueError("Oy 1–6")
    text = (text or "").strip()
    if len(text) < 10:
        raise ValueError("Matn juda qisqa")
    w = await session.scalar(select(WinbackMessage).where(WinbackMessage.month_no == month))
    if w is None:
        w = WinbackMessage(month_no=month, text=text)
        session.add(w)
    w.text, w.prepared_by_id, w.updated_at = text[:3000], actor.id, utcnow()
    # Umida yoki Axmadali yozsa — darhol tasdiqlangan; administrator yozsa — Umida tasdiqlashi kerak
    w.status = "approved" if actor.role in (Role.FINANCE, Role.OWNER) else "pending"
    w.approved_by_id = actor.id if w.status == "approved" else None
    await session.flush()
    if w.status == "pending":
        await notify_roles(session, [Role.FINANCE], f"📝 Qaytarish xabari ({month}-oy) tasdiqlashni kutmoqda — ilovada "
                                                    f"«Boshqaruv → Qaytarish xabarlari».", dedup=f"wbpend:{month}:{w.updated_at:%Y%m%d%H%M}")
    await audit(session, actor, "winback.save", "winback", w.id, {"month": month, "status": w.status})
    return w


async def winback_approve(session: AsyncSession, actor: User, month: int) -> None:
    if actor.role not in (Role.FINANCE, Role.OWNER):
        raise PermissionError("Umida tasdiqlaydi")
    w = await session.scalar(select(WinbackMessage).where(WinbackMessage.month_no == month))
    if w is None:
        raise ValueError("Matn yo'q")
    w.status, w.approved_by_id = "approved", actor.id
    await audit(session, actor, "winback.approve", "winback", w.id, {"month": month})


async def winback_job(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    """Har kuni: yo'qotilganiga N oy (30 kun) bo'lgan o'quvchiga N-oy xabari (1..6), bir marta."""
    now = now or utcnow()
    msgs = {w.month_no: w.text for w in await session.scalars(select(WinbackMessage).where(
        WinbackMessage.status == "approved"))}
    if not msgs:
        return 0
    sent = 0
    for st in await session.scalars(select(User).where(User.role == Role.STUDENT, User.status == StudentStatus.LOST,
                                                       User.is_active.is_(True), User.tg_id.is_not(None))):
        lost_at = await session.scalar(select(func.max(StatusChange.at)).where(
            StatusChange.student_id == st.id, StatusChange.new == StudentStatus.LOST))
        if lost_at is None:
            continue
        m = (now - lost_at).days // 30
        if 1 <= m <= 6 and m in msgs:
            sent += await notify(session, st, msgs[m], dedup=f"winback:{st.id}:{m}")
    return sent


# ================================================================ mavjud o'quvchilarni ko'chirish (import)
IMPORT_COLUMNS = ["name", "phone", "telegram", "state", "course", "days", "schedule", "teacher",
                  "loyalty_months", "lessons_done", "next_payment", "lang"]
_ALIASES = {
    "fio": "name", "ism": "name", "ism familiya": "name", "name": "name", "o'quvchi": "name",
    "telefon": "phone", "phone": "phone", "tel": "phone",
    "telegram": "telegram", "tg": "telegram", "username": "telegram",
    "shtat": "state", "state": "state",
    "kurs": "course", "course": "course",
    "kun": "days", "kunlar": "days", "haftasiga": "days", "days": "days",
    "jadval": "schedule", "schedule": "schedule",
    "o'qituvchi": "teacher", "teacher": "teacher", "ustoz": "teacher",
    "sodiqlik oylari": "loyalty_months", "oylar": "loyalty_months", "loyalty_months": "loyalty_months",
    "o'tilgan darslar": "lessons_done", "darslar": "lessons_done", "lessons_done": "lessons_done",
    "keyingi to'lov": "next_payment", "to'lov sanasi": "next_payment", "next_payment": "next_payment",
    "til": "lang", "lang": "lang",
}


def _norm_header(h: str) -> str | None:
    k = str(h or "").strip().lower().replace("‘", "'").replace("’", "'").replace("ʻ", "'")
    return _ALIASES.get(k)


def parse_table(name: str, data: bytes) -> list[dict]:
    """Excel (.xlsx) yoki CSV fayldan qatorlar. Birinchi qator — sarlavha (o'zbekcha yoki inglizcha)."""
    rows: list[list] = []
    if name.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        ws = wb.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        text = data.decode("utf-8-sig", errors="replace")
        dialect = csv.Sniffer().sniff(text[:2000], delimiters=",;\t") if text.strip() else csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [r for r in rows if any(str(c or "").strip() for c in r)]
    if not rows:
        raise ValueError("Fayl bo'sh")
    keys = [_norm_header(h) for h in rows[0]]
    if "name" not in keys:
        raise ValueError("Sarlavhada «FIO» (yoki «name») ustuni yo'q")
    out = []
    for r in rows[1:501]:
        item = {}
        for k, v in zip(keys, r, strict=False):
            if k:
                item[k] = v.strftime("%Y-%m-%d") if isinstance(v, (datetime, date)) else ("" if v is None else str(v).strip())
        out.append(item)
    return out


def _parse_date(v: str) -> date | None:
    v = (v or "").strip()
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Sana noto'g'ri: {v}")


async def check_import(session: AsyncSession, rows: list[dict]) -> list[dict]:
    """Har bir qatorni tekshiradi: xatolar va nima yaratilishi (oldindan ko'rish)."""
    courses = {c.code.lower(): c for c in await session.scalars(select(Course))}
    courses.update({c.name.lower(): c for c in courses.copy().values()})
    teachers = {t.full_name.lower(): t for t in await session.scalars(select(User).where(User.role == Role.TEACHER,
                                                                                        User.is_active.is_(True)))}
    out = []
    for i, r in enumerate(rows, 2):
        errs = []
        name = (r.get("name") or "").strip()
        if len(name) < 2:
            errs.append("FIO yo'q")
        state = (r.get("state") or "").strip().upper()
        if state and state not in STATE_TZ:
            errs.append(f"shtat noto'g'ri: {state}")
        course = courses.get((r.get("course") or "").strip().lower()) if r.get("course") else None
        if r.get("course") and course is None:
            errs.append(f"kurs topilmadi: {r.get('course')}")
        teacher = teachers.get((r.get("teacher") or "").strip().lower()) if r.get("teacher") else None
        if r.get("teacher") and teacher is None:
            errs.append(f"o'qituvchi topilmadi: {r.get('teacher')}")
        try:
            days = int(float(r.get("days") or 0))
        except ValueError:
            days, _ = 0, errs.append("kunlar soni noto'g'ri")
        sched = (r.get("schedule") or "").strip()
        if sched:
            try:
                slots = rules.parse_schedule(sched)
                days = days or len(slots)
            except ValueError as e:
                errs.append(f"jadval: {e}")
        if days and not 1 <= days <= 7:
            errs.append("kunlar soni 1–7")
        try:
            months = int(float(r.get("loyalty_months") or 0))
            done = int(float(r.get("lessons_done") or 0))
        except ValueError:
            months, done = 0, 0
            errs.append("oylar/darslar soni noto'g'ri")
        try:
            due = _parse_date(r.get("next_payment") or "")
        except ValueError as e:
            due, _ = None, errs.append(str(e))
        phone = (r.get("phone") or "").strip()[:40] or None
        if phone and await session.scalar(select(User.id).where(User.phone == phone).limit(1)):
            errs.append("bu telefon bazada bor")
        out.append({"row": i, "name": name, "phone": phone, "telegram": (r.get("telegram") or "").lstrip("@")[:64] or None,
                    "state": state or None, "course_id": course.id if course else None,
                    "course": course.name if course else None, "teacher_id": teacher.id if teacher else None,
                    "teacher": teacher.full_name if teacher else None, "days": days or None, "schedule": sched or None,
                    "loyalty_months": max(months, 0), "lessons_done": max(done, 0),
                    "next_payment": due.isoformat() if due else None,
                    "lang": r.get("lang") if r.get("lang") in ("uz", "ru", "en") else "uz", "errors": errs})
    return out


async def run_import(session: AsyncSession, ctx: Ctx, actor: User, rows: list[dict],
                     now: datetime | None = None) -> list[dict]:
    """Xatosiz qatorlardan o'quvchilarni yaratadi: yozilish, jadval, sodiqlik oylari, keyingi to'lov sanasi, havola."""
    from . import people
    from .lessons import generate_lessons

    now = now or utcnow()
    if actor.role not in MANAGE:
        raise PermissionError("Ruxsat yo'q")
    checked = await check_import(session, rows)
    created = []
    for r in checked:
        if r["errors"]:
            created.append({"row": r["row"], "name": r["name"], "error": "; ".join(r["errors"])})
            continue
        state = r["state"]
        tz = tz_for_state(state) if state else "America/New_York"
        course = await session.get(Course, r["course_id"]) if r["course_id"] else await session.scalar(
            select(Course).where(Course.active.is_(True)).order_by(Course.id))
        st, inv = await people.create_person(session, Role.STUDENT, r["name"], actor, state=state, tz=tz,
                                             course_id=course.id, phone=r["phone"], tg_username=r["telegram"],
                                             lang=r["lang"], source="import")
        teacher = await session.get(User, r["teacher_id"]) if r["teacher_id"] else None
        enr = Enrollment(student_id=st.id, teacher_id=teacher.id if teacher else None, course_id=course.id,
                         days_per_week=r["days"] or 3, tz=tz, schedule=r["schedule"],
                         status="active" if r["schedule"] and teacher else "pending_schedule",
                         teacher_rate_cents=await people.teacher_rate_for(session, teacher) if teacher else 400,
                         start_date=local(now, tz).date())
        session.add(enr)
        await session.flush()
        # Sodiqlik oylari va to'langan darslar: keyingi to'lov sanasigacha bo'lgan darslar to'langan hisoblanadi
        lessons_left = 0
        if r["next_payment"] and r["schedule"]:
            slots = rules.parse_schedule(r["schedule"])
            today = local(now, tz).date()
            lessons_left = len(rules.occurrences(slots, today, date.fromisoformat(r["next_payment"]) - timedelta(days=1)))
        if r["loyalty_months"] or lessons_left:
            session.add(Payment(student_id=st.id, enrollment_id=enr.id, months=r["loyalty_months"], lessons=lessons_left,
                                list_cents=0, amount_cents=0, method="import", status="confirmed", confirmed_at=now,
                                audited_at=now, discount_kind="none"))
        st.legacy_lessons = r["lessons_done"]
        await session.flush()
        if enr.status == "active":
            await generate_lessons(session, ctx, enr, now)
        await set_student_status(session, st, StudentStatus.ACTIVE)
        created.append({"row": r["row"], "id": st.id, "name": st.full_name, "invite": people.invite_link(ctx, inv),
                        "phone": st.phone, "telegram": st.tg_username})
    ok = [c for c in created if c.get("id")]
    await audit(session, actor, "students.import", "user", None, {"created": len(ok), "skipped": len(created) - len(ok)})
    if ok:
        await create_task(session, ctx, title=f"Ko'chirilgan o'quvchilarni tekshirish ({len(ok)} ta)",
                          body=f"{actor.full_name} {len(ok)} ta o'quvchini jadvaldan ko'chirdi. Sodiqlik oylari, "
                               f"o'qituvchi va to'lov sanalarini tekshiring.", group="C", kind="import_check",
                          assignee_role=Role.FINANCE, dedup_key=f"import:{now:%Y%m%d%H%M%S%f}", now=now)
    return created
