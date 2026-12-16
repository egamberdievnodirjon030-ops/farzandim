"""Dars jarayoni (4-bo'lim): jadval, boshlash/tugatish, no-show, ko'chirish, nazorat."""
from __future__ import annotations

from lisanbot.textutil import esc

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..bot.keyboards import AdmCb, FbCb, LessonCb, TrialCb, ikb, lesson_teacher_kb
from ..domain import rules
from ..domain.timeutil import fmt_local, local, local_to_utc, utcnow
from ..i18n import t
from ..models import Enrollment, Lesson, RescheduleRequest, Role, StudentStatus, TrialReview, User
from . import billing, coins
from .core import Ctx, audit, get_policy, notify, notify_roles, set_student_status
from .tasks import close_by_ref, create_task

HORIZON_DAYS = 14


def lesson_ref(lesson: Lesson) -> str:
    return f"lesson:{lesson.id}"


def who(lesson: Lesson) -> str:
    return f"{esc(lesson.student.full_name)} ↔ {esc(lesson.teacher.full_name)}"


# ================================================================ jadval
async def conflicts(session: AsyncSession, teacher_id: int, student_id: int, starts: list[datetime],
                    minutes: int, exclude_ids: set[int] | None = None) -> list[Lesson]:
    if not starts:
        return []
    lo, hi = min(starts) - timedelta(hours=3), max(starts) + timedelta(hours=3)
    rows = await session.scalars(
        select(Lesson).where(
            (Lesson.teacher_id == teacher_id) | (Lesson.student_id == student_id),
            Lesson.status.in_(("scheduled", "in_progress")), Lesson.starts_at >= lo, Lesson.starts_at <= hi,
        )
    )
    out = []
    for les in rows:
        if exclude_ids and les.id in exclude_ids:
            continue
        if any(rules.overlaps(s, minutes, les.starts_at, les.duration_min) for s in starts):
            out.append(les)
    return out


async def generate_lessons(session: AsyncSession, ctx: Ctx, enr: Enrollment, now: datetime | None = None,
                           horizon_days: int = HORIZON_DAYS) -> int:
    """Faol yozilish uchun kelgusi 14 kunlik darslarni yaratish (idempotent)."""
    if enr.status != "active" or not enr.schedule or not enr.teacher_id:
        return 0
    now = now or utcnow()
    policy = await get_policy(session)
    slots = rules.parse_schedule(enr.schedule)
    today = local(now, enr.tz).date()
    start = max(today, enr.start_date) if enr.start_date else today
    existing = set(await session.scalars(select(Lesson.starts_at).where(Lesson.enrollment_id == enr.id)))
    freezes = await billing.active_freezes(session, enr.id)
    n = 0
    for d, tm in rules.occurrences(slots, start, today + timedelta(days=horizon_days)):
        ts = local_to_utc(d, tm, enr.tz)
        if ts <= now or ts in existing or any(f.start_date <= d <= f.end_date for f in freezes):
            continue
        session.add(Lesson(student_id=enr.student_id, teacher_id=enr.teacher_id, enrollment_id=enr.id,
                           kind="regular", starts_at=ts, duration_min=policy.lesson_minutes))
        existing.add(ts)
        n += 1
    await session.flush()
    return n


async def set_schedule(session: AsyncSession, ctx: Ctx, enr: Enrollment, schedule: str, actor: User,
                       teacher: User | None = None, now: datetime | None = None,
                       keep_before: datetime | None = None) -> list[Lesson]:
    """Administrator (yoki o'quvchining o'zi) jadval tuzadi/o'zgartiradi. To'qnashuv bo'lsa — hech narsa o'zgarmaydi.

    ``keep_before`` — shu vaqtgacha bo'lgan darslar o'z joyida qoladi (o'quvchi jadvalni o'zgartirib, yaqin darsdan
    qochib qutula olmasin)."""
    now = now or utcnow()
    edge = max(now, keep_before or now)
    slots = rules.parse_schedule(schedule)
    if len(slots) != enr.days_per_week:
        raise ValueError(f"Haftasiga {enr.days_per_week} kun bo'lishi kerak, {len(slots)} ta kiritildi")
    teacher = teacher or (await session.get(User, enr.teacher_id) if enr.teacher_id else None)
    if teacher is None:
        raise ValueError("O'qituvchi biriktirilmagan")
    today = local(now, enr.tz).date()
    starts = [local_to_utc(d, tm, enr.tz) for d, tm in rules.occurrences(slots, today, today + timedelta(days=HORIZON_DAYS))]
    starts = [s for s in starts if s > edge]
    # Shu yozilishning eski kelajak darslari to'qnashuv hisoblanmaydi (ular almashtiriladi)
    old = list(await session.scalars(
        select(Lesson).where(Lesson.enrollment_id == enr.id, Lesson.status == "scheduled", Lesson.starts_at > edge)
    ))
    clash = await conflicts(session, teacher.id, enr.student_id, starts, (await get_policy(session)).lesson_minutes,
                            exclude_ids={les.id for les in old})
    if clash:
        return clash
    new_set = set(starts)
    for les in old:
        if les.kind == "regular" and (les.starts_at not in new_set or les.teacher_id != teacher.id):
            les.status = "cancelled"
            les.note = "jadval o'zgardi"
    # Avvalgi o'zgarishda bekor qilingan darslar shu vaqtga qaytsa — qayta tiklanadi (bir vaqtga ikkinchi dars
    # yaratib bo'lmaydi: uq_lesson_slot)
    freezes = await billing.active_freezes(session, enr.id)
    for les in await session.scalars(select(Lesson).where(
            Lesson.enrollment_id == enr.id, Lesson.status == "cancelled", Lesson.kind == "regular",
            Lesson.note == "jadval o'zgardi", Lesson.starts_at.in_(starts))):
        if not any(f.start_date <= local(les.starts_at, enr.tz).date() <= f.end_date for f in freezes):
            les.status, les.note, les.teacher_id = "scheduled", None, teacher.id
    enr.schedule = rules.schedule_to_str(slots)
    enr.teacher_id = teacher.id
    if enr.status == "pending_schedule":
        enr.status = "active"
        enr.start_date = enr.start_date or today
    await session.flush()
    await generate_lessons(session, ctx, enr, now)
    await billing.recompute_due(session, enr, now)
    await audit(session, actor, "enrollment.schedule", "enrollment", enr.id, {"schedule": enr.schedule,
                                                                            "teacher": teacher.id})
    student = await session.get(User, enr.student_id)
    await notify(session, student, f"📅 {enr.schedule} ({enr.tz})\n" + t("upcoming", student.lang))
    await notify(session, teacher, f"📅 Yangi jadval: {esc(student.full_name)} — {enr.schedule} "
                                   f"(o'quvchi zonasi {enr.tz}). Toshkent vaqti DST bilan o'zgarishi mumkin.")
    await close_by_ref(session, f"enr:{enr.id}", actor, "jadval tuzildi", kinds=("schedule",))
    return []


async def book_trial(session: AsyncSession, ctx: Ctx, student: User, teacher: User, starts_at: datetime,
                     actor: User) -> Lesson | list[Lesson]:
    from .ops import day_limit_error
    from .profile import assign_error

    err = await assign_error(session, teacher)
    if err:
        raise ValueError(err)
    policy = await get_policy(session)
    clash = await conflicts(session, teacher.id, student.id, [starts_at], policy.lesson_minutes)
    if clash:
        return clash
    err = await day_limit_error(session, teacher, starts_at)
    if err:
        raise ValueError(err)
    les = Lesson(student_id=student.id, teacher_id=teacher.id, kind="trial", starts_at=starts_at,
                 duration_min=policy.lesson_minutes)
    session.add(les)
    await set_student_status(session, student, StudentStatus.TRIAL)
    await session.flush()
    await audit(session, actor, "trial.book", "lesson", les.id, {"teacher": teacher.id})
    use_app = policy.video_platform != "zoom"
    from ..bot.keyboards import app_kb

    await notify(session, student, t("trial_booked_app" if use_app else "trial_booked", student.lang,
                                     when=fmt_local(starts_at, student.tz), teacher=esc(teacher.full_name)),
                 markup=app_kb(student.lang) if use_app else None)
    await notify(session, teacher, f"🆕 Sinov darsi: {esc(student.full_name)} — "
                                   f"{fmt_local(starts_at, teacher.tz)}\nMaqsad: {esc(student.goal or '-')}")
    return les


# ================================================================ dars bosqichlari
async def start_lesson(session: AsyncSession, ctx: Ctx, les: Lesson, now: datetime | None = None) -> str:
    now = now or utcnow()
    if les.status != "scheduled":
        return "bad_status"
    if now < les.starts_at - timedelta(minutes=15):
        return "too_early"
    policy = await get_policy(session)
    actual = les.teacher_joined_at if les.teacher_joined_at and les.teacher_joined_at <= now else now
    les.late_min = rules.late_minutes(les.starts_at, actual)
    les.status = "in_progress"
    les.started_at = now
    if rules.is_late(les.starts_at, actual, policy):
        await coins.add_coin(session, ctx, les.teacher, -policy.late_fine_cents, "late_fine", lesson_ref(les),
                             status="confirmed", when=les.starts_at, note=f"{les.late_min} daq.")
    await close_by_ref(session, lesson_ref(les), None, "dars boshlandi", kinds=("not_started", "teacher_absent"))
    return "ok"


async def finish_lesson(session: AsyncSession, ctx: Ctx, les: Lesson, now: datetime | None = None,
                        auto: bool = False) -> str:
    now = now or utcnow()
    if les.status != "in_progress":
        return "bad_status"
    policy = await get_policy(session)
    les.status = "done"
    les.ended_at = now
    minutes = int((now - (les.started_at or les.starts_at)).total_seconds() // 60)
    if minutes < policy.min_lesson_minutes or auto:
        await create_task(session, ctx, title=f"Darsni tekshirish: {les.student.full_name}",
                          body=("Avtomatik yopildi — «Tugadi» bosilmagan." if auto else
                                f"Dars {minutes} daqiqa davom etdi (min {policy.min_lesson_minutes})."),
                          group="C", kind="short_lesson", severity="yellow", ref=lesson_ref(les),
                          dedup_key=f"short:{les.id}", student_id=les.student_id)
    use_app = policy.video_platform != "zoom"
    les.recording = "pending" if (ctx.config.zoom_enabled or (use_app and policy.video_auto_record)) else "missing"
    if les.recording_url and les.recording_url.startswith("rec:"):  # ilova yozuvi dars tugashidan oldin yuklangan
        from ..models import Recording

        rec = await session.get(Recording, int(les.recording_url[4:]))
        if rec is not None and rec.done and rec.duration_s >= 300:
            await recording_confirmed(session, ctx, les, les.recording_url, None)
    if les.kind == "trial":
        await _after_trial(session, ctx, les, now)
        return "ok"
    les.charged = True
    enr = await session.get(Enrollment, les.enrollment_id) if les.enrollment_id else None
    if enr and enr.teacher_id not in (None, les.teacher_id):  # o'rinbosar o'qituvchi — o'z stavkasi
        from .people import teacher_rate_for

        rate = await teacher_rate_for(session, les.teacher)
    else:
        rate = enr.teacher_rate_cents if enr else policy.teacher_rate_cents
    les.teacher_pay_cents = rate
    await coins.add_coin(session, ctx, les.teacher, rate, "lesson", lesson_ref(les), status="pending",
                         when=les.starts_at)
    if enr:
        await billing.recompute_due(session, enr, now)
    done = await lessons_done_count(session, les.student_id)
    if rules.feedback_due(done, policy):
        await notify(session, les.student, t("fb_ask", les.student.lang),
                     markup=ikb([[(str(i), FbCb(lesson_id=les.id, score=i).pack()) for i in range(1, 6)]]),
                     dedup=f"fb:{les.id}", send_after=now + timedelta(minutes=5))
    if done == 12:
        await create_task(session, ctx, title=f"Before/After: {les.student.full_name}",
                          body="12 dars o'tildi — sinov yozuvi bilan hozirgi speaking ni solishtirib o'quvchiga yuboring.",
                          group="C", kind="before_after", student_id=les.student_id, dedup_key=f"ba:{les.student_id}")
    return "ok"


async def lessons_done_count(session: AsyncSession, student_id: int) -> int:
    return int(await session.scalar(
        select(func.count(Lesson.id)).where(Lesson.student_id == student_id, Lesson.status == "done",
                                            Lesson.kind != "trial")
    ) or 0)


async def _after_trial(session: AsyncSession, ctx: Ctx, les: Lesson, now: datetime) -> None:
    from ..domain.pricing import first_payment_deadline

    policy = await get_policy(session)
    student = les.student
    student.trial_finished_at = now
    await set_student_status(session, student, StudentStatus.TRIAL_DONE)
    deadline = first_payment_deadline(now, policy)
    sales = await session.get(User, student.sales_id) if student.sales_id else None
    outcome_kb = ikb([[("✅ Rozi — davom etadi", TrialCb(student=student.id, v="yes").pack()),
                       ("❌ Rozi emas", TrialCb(student=student.id, v="no").pack())]])
    # O'qituvchi darsda o'quvchining qarorini biladi — birinchi bo'lib u belgilaydi
    await notify(session, les.teacher, f"🎯 Sinov darsi tugadi: <b>{esc(student.full_name)}</b>.\n"
                                       f"O'quvchi darslarda davom etishga rozimi? Rozi bo'lsa, u botga (ilovaga) "
                                       f"qo'shiladi va sotuv menejeriga havola boradi.",
                 markup=outcome_kb, dedup=f"trialout:{student.id}:{les.id}")
    text = (f"🎯 <b>Sinov darsi tugadi</b>: {esc(student.full_name)}\n"
            f"{policy.first_payment_discount_pct}% chegirma {fmt_local(deadline, ctx.tz)} gacha amal qiladi.\n"
            f"O'quvchi rozi bo'lsa — «✅ Rozi» (botga havola chiqadi), so'ng to'lovga: /pay {student.id}")
    targets = [sales] if sales else await _role_users(session, Role.SALES)
    prefix = f"sales:{student.id}:"
    for s in targets:
        await notify(session, s, text, markup=outcome_kb, dedup=f"{prefix}now")
        await notify(session, s, f"⏳ {esc(student.full_name)}: chegirma tugashiga "
                                 f"{policy.sales_discount_warning_min} daqiqa qoldi! /pay {student.id}",
                     dedup=f"{prefix}warn", send_after=deadline - timedelta(minutes=policy.sales_discount_warning_min))
        for h in policy.sales_followup_hours:
            await notify(session, s, f"🔁 Eslatma: {esc(student.full_name)} hali to'lamadi "
                                     f"(sinovdan {h // 24} kun o'tdi). /pay {student.id}",
                         dedup=f"{prefix}f{h}", send_after=now + timedelta(hours=h))
    if ctx.config.zoom_enabled or ctx.config.ai_enabled:
        session.add(TrialReview(lesson_id=les.id, status="pending"))


async def _role_users(session: AsyncSession, role: str) -> list[User]:
    from .core import users_with_role

    return await users_with_role(session, role)


async def report_student_no_show(session: AsyncSession, ctx: Ctx, les: Lesson, now: datetime | None = None) -> str:
    now = now or utcnow()
    policy = await get_policy(session)
    if les.status != "scheduled":
        return "bad_status"
    if now < les.starts_at + timedelta(minutes=policy.no_show_wait_min):
        return "too_early"
    les.status = "no_show_student"
    les.ended_at = now
    if les.kind == "trial":
        await set_student_status(session, les.student, StudentStatus.LEAD)
        await create_task(session, ctx, title=f"Sinovga kelmadi: {les.student.full_name}", group="B",
                          kind="trial_noshow", assignee_role=Role.SALES,
                          assignee=await session.get(User, les.student.sales_id) if les.student.sales_id else None,
                          ref=lesson_ref(les), student_id=les.student_id, dedup_key=f"tns:{les.id}")
        return "ok"
    pkg = await billing.package_start(session, les.enrollment_id)
    used = int(await session.scalar(
        select(func.count(Lesson.id)).where(Lesson.enrollment_id == les.enrollment_id, Lesson.free_makeup.is_(True),
                                            Lesson.starts_at >= pkg)
    ) or 0)
    dec = rules.student_no_show(used, policy)
    les.charged = dec.burn_lesson
    les.free_makeup = dec.makeup
    enr = await session.get(Enrollment, les.enrollment_id)
    if dec.teacher_pay_pct:
        pay = enr.teacher_rate_cents * dec.teacher_pay_pct // 100
        les.teacher_pay_cents = pay
        await coins.add_coin(session, ctx, les.teacher, pay, "no_show_pay", lesson_ref(les), status="pending",
                             when=les.starts_at)
    await create_task(session, ctx, title=f"No-show: {les.student.full_name}",
                      body=f"O'quvchi darsga kelmadi ({fmt_local(les.starts_at, ctx.tz)}). Bog'laning va sababini yozing.",
                      group="A", kind="noshow", ref=lesson_ref(les), student_id=les.student_id,
                      dedup_key=f"noshow:{les.id}", now=now)
    if dec.makeup:
        await _open_makeup_request(session, ctx, les, "noshow", les.teacher)
    note = t("noshow_makeup_note" if dec.makeup else "noshow_burn_note", les.student.lang)
    await notify(session, les.student, t("noshow_student", les.student.lang, rule=note))
    await billing.recompute_due(session, enr, now)
    return "ok"


async def report_teacher_absent(session: AsyncSession, ctx: Ctx, les: Lesson, now: datetime | None = None) -> str:
    """O'quvchi "O'qituvchi kelmadi" ni bosdi — qizil xabar."""
    now = now or utcnow()
    policy = await get_policy(session)
    if les.status != "scheduled":
        return "bad_status"
    if now < les.starts_at + timedelta(minutes=policy.teacher_no_show_after_min):
        return "too_early"
    task = await create_task(
        session, ctx, title=f"O'qituvchi darsga kelmadi: {les.teacher.full_name}",
        body=f"O'quvchi: {les.student.full_name}, dars {fmt_local(les.starts_at, ctx.tz)}", group="D",
        kind="teacher_absent", severity="red", ref=lesson_ref(les), student_id=les.student_id,
        dedup_key=f"tabs:{les.id}", now=now, notify_now=False,
    )
    if task:
        from .tasks import task_text
        kb = ikb([[("✅ Tasdiqlash: kelmadi", AdmCb(action="tns_yes", id=les.id).pack())],
                  [("❌ Dars bo'lyapti", AdmCb(action="tns_no", id=les.id).pack())]])
        await notify_roles(session, [Role.ADMIN], task_text(task, ctx.tz), markup=kb, dedup=f"task:{task.id}")
        await notify_roles(session, [Role.OWNER, Role.FINANCE], task_text(task, ctx.tz), dedup=f"task:{task.id}:red")
        await notify(session, les.teacher, f"🚨 O'quvchi sizni kutyapti! {fmt_local(les.starts_at, les.teacher.tz)} "
                                           f"dagi dars. Darhol kiring yoki administratorga yozing.")
    return "ok"


async def confirm_teacher_no_show(session: AsyncSession, ctx: Ctx, les: Lesson, actor: User,
                                  now: datetime | None = None) -> str:
    now = now or utcnow()
    if les.status not in ("scheduled", "in_progress"):
        return "bad_status"
    policy = await get_policy(session)
    les.status = "no_show_teacher"
    les.charged = False
    await coins.add_coin(session, ctx, les.teacher, -policy.teacher_no_show_fine_cents, "no_show_fine",
                         lesson_ref(les), status="confirmed", when=les.starts_at)
    await close_by_ref(session, lesson_ref(les), actor, "o'qituvchi kelmagani tasdiqlandi",
                       kinds=("teacher_absent", "not_started"))
    await _open_makeup_request(session, ctx, les, "teacher_noshow", actor)
    await notify(session, les.student, t("teacher_absent_sent", les.student.lang))
    await audit(session, actor, "lesson.teacher_no_show", "lesson", les.id)
    return "ok"


async def _open_makeup_request(session: AsyncSession, ctx: Ctx, les: Lesson, side: str, by: User) -> RescheduleRequest:
    req = RescheduleRequest(lesson_id=les.id, student_id=les.student_id, requested_by_id=by.id, side=side,
                            wish="qayta dars (24 soat ichida)")
    session.add(req)
    await session.flush()
    await create_task(session, ctx, title=f"Qayta dars vaqtini belgilash: {les.student.full_name}",
                      body=f"Sabab: {side}. O'qituvchi bilan kelishib /move {req.id} buyrug'i bilan vaqt qo'ying.",
                      group="D", kind="reschedule", ref=f"resched:{req.id}", student_id=les.student_id,
                      dedup_key=f"resched:{req.id}")
    if side == "teacher_noshow":
        await create_task(session, ctx, title=f"O'tilmagan darsni o'tib berish: {les.student.full_name}",
                          group="D", kind="makeup", assignee=les.teacher, assignee_role=None,
                          ref=f"resched:{req.id}", student_id=les.student_id, dedup_key=f"makeup:{req.id}")
    return req


async def student_skip(session: AsyncSession, ctx: Ctx, les: Lesson, now: datetime | None = None) -> str:
    """O'quvchi kech xabar berdi (< 6 soat) — dars kuyadi (spec)."""
    now = now or utcnow()
    if les.status != "scheduled" or les.kind == "trial":
        return "bad_status"
    policy = await get_policy(session)
    les.status = "no_show_student"
    les.charged = True
    les.note = "o'quvchi kech xabar berdi"
    enr = await session.get(Enrollment, les.enrollment_id)
    pay = enr.teacher_rate_cents * policy.no_show_teacher_pay_pct // 100
    les.teacher_pay_cents = pay
    await coins.add_coin(session, ctx, les.teacher, pay, "no_show_pay", lesson_ref(les), status="confirmed",
                         when=les.starts_at)
    await notify(session, les.teacher, f"ℹ️ {esc(les.student.full_name)} "
                                       f"{fmt_local(les.starts_at, les.teacher.tz)} dagi darsga kela olmaydi (dars kuydi).")
    await billing.recompute_due(session, enr, now)
    return "ok"


# ================================================================ ko'chirish
async def student_reschedule_check(session: AsyncSession, les: Lesson, now: datetime | None = None) -> rules.RescheduleCheck:
    now = now or utcnow()
    policy = await get_policy(session)
    pkg = await billing.package_start(session, les.enrollment_id) if les.enrollment_id else now
    used = int(await session.scalar(
        select(func.count(RescheduleRequest.id)).where(
            RescheduleRequest.student_id == les.student_id, RescheduleRequest.side == "student",
            RescheduleRequest.status != "rejected", RescheduleRequest.created_at >= pkg)
    ) or 0)
    return rules.student_reschedule(now, les.starts_at, used, policy)


async def request_reschedule(session: AsyncSession, ctx: Ctx, les: Lesson, by: User, side: str, wish: str,
                             now: datetime | None = None) -> RescheduleRequest:
    now = now or utcnow()
    policy = await get_policy(session)
    fine = rules.teacher_reschedule_fine(now, les.starts_at, policy) if side == "teacher" else 0
    req = RescheduleRequest(lesson_id=les.id, student_id=les.student_id, requested_by_id=by.id, side=side,
                            wish=wish[:300], fine_cents=fine)
    session.add(req)
    await session.flush()
    who_txt = "O'quvchi" if side == "student" else "O'qituvchi"
    fine_txt = f"\n⚠️ 12 soatdan kam qoldi — tasdiqlansa ${fine / 100:g} jarima." if fine else ""
    await create_task(session, ctx, title=f"Ko'chirish so'rovi ({who_txt}): {les.student.full_name}",
                      body=(f"Dars: {fmt_local(les.starts_at, les.student.tz)} / {fmt_local(les.starts_at, ctx.tz)}\n"
                            f"Istak: {wish}{fine_txt}\nYangi vaqt: /move {req.id}  ·  Rad etish: /reject_move {req.id}"),
                      group="B", kind="reschedule", ref=f"resched:{req.id}", student_id=les.student_id,
                      dedup_key=f"resched:{req.id}", now=now)
    return req


async def move_lesson(session: AsyncSession, ctx: Ctx, req: RescheduleRequest, new_start: datetime, actor: User,
                      now: datetime | None = None) -> Lesson | list[Lesson]:
    now = now or utcnow()
    les = req.lesson
    if new_start <= now:
        raise ValueError("Yangi vaqt o'tib ketgan")
    exclude = {les.id}
    clash = await conflicts(session, les.teacher_id, les.student_id, [new_start], les.duration_min, exclude)
    if clash:
        return clash
    is_makeup = les.status != "scheduled"
    if not is_makeup:
        les.status = "cancelled"
        les.note = f"ko'chirildi (so'rov {req.id})"
    same = await session.scalar(select(Lesson).where(
        Lesson.enrollment_id == les.enrollment_id, Lesson.starts_at == new_start)) if les.enrollment_id else None
    if same is not None and same.id != les.id and same.status == "cancelled":
        # shu vaqtda bekor qilingan dars bor (uq_lesson_slot) — o'shani qayta ishlatamiz
        same.status, same.note, same.charged = "scheduled", None, False
        same.teacher_id, same.duration_min, same.makeup_of_id = les.teacher_id, les.duration_min, les.id
        same.kind = "makeup" if is_makeup else les.kind
        new = same
    else:
        new = Lesson(student_id=les.student_id, teacher_id=les.teacher_id, enrollment_id=les.enrollment_id,
                     kind="makeup" if is_makeup else les.kind, starts_at=new_start, duration_min=les.duration_min,
                     makeup_of_id=les.id)
        session.add(new)
    await session.flush()
    req.status = "done"
    req.new_lesson_id = new.id
    req.decided_by_id = actor.id
    if req.fine_cents:
        await coins.add_coin(session, ctx, les.teacher, -req.fine_cents, "cancel_fine", f"resched:{req.id}",
                             status="confirmed", when=les.starts_at)
    await close_by_ref(session, f"resched:{req.id}", actor, f"yangi vaqt {fmt_local(new_start, ctx.tz)}")
    await notify(session, les.student, t("lesson_moved", les.student.lang, when=fmt_local(new_start, les.student.tz)))
    await notify(session, les.teacher, f"🔁 Dars ko'chirildi: {esc(les.student.full_name)} — "
                                       f"{fmt_local(new_start, les.teacher.tz)}")
    await audit(session, actor, "lesson.move", "lesson", new.id, {"from": les.id, "request": req.id})
    if les.enrollment_id:
        enr = await session.get(Enrollment, les.enrollment_id)
        await billing.recompute_due(session, enr, now)
    return new


async def cancel_future_lessons(session: AsyncSession, enr: Enrollment, reason: str, now: datetime | None = None,
                                until: datetime | None = None) -> int:
    now = now or utcnow()
    q = select(Lesson).where(Lesson.enrollment_id == enr.id, Lesson.status == "scheduled", Lesson.starts_at > now)
    if until:
        q = q.where(Lesson.starts_at <= until)
    n = 0
    for les in await session.scalars(q):
        les.status = "cancelled"
        les.note = reason
        n += 1
    return n


# ================================================================ nazorat (scheduler)
async def can_hold(session: AsyncSession, les: Lesson, now: datetime) -> bool:
    """To'lov bo'yicha dars o'tkazilishi mumkinmi (paket + cheklangan qarz + grace)."""
    if les.kind == "trial" or not les.enrollment_id or les.makeup_of_id:
        return True
    policy = await get_policy(session)
    enr = await session.get(Enrollment, les.enrollment_id)
    b = await billing.balance(session, enr.id)
    if b > 0:
        return True
    credit_used = -b
    od = billing.overdue_days(enr, now)
    return credit_used < policy.max_credit_lessons and od < policy.grace_days


async def send_reminders(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    from ..bot.keyboards import app_kb

    now = now or utcnow()
    use_app = (await get_policy(session)).video_platform != "zoom"
    rows = list(await session.scalars(
        select(Lesson).where(Lesson.status == "scheduled", Lesson.starts_at > now,
                             Lesson.starts_at <= now + timedelta(minutes=60))
    ))
    from ..models import TrialForm

    # botda o'zi yozilgan sinovlar: o'quvchiga 1 soatlik eslatmani services/booking.py o'z matni bilan yuboradi
    self_booked = set(await session.scalars(select(TrialForm.lesson_id).where(
        TrialForm.lesson_id.in_([les.id for les in rows] or [0]))))
    n = 0
    for les in rows:
        st = les.student
        left = (les.starts_at - now).total_seconds() / 60
        link = les.teacher.zoom_link or "—"
        # Ilova ichidagi video dars: eslatma ostida «🎥 Darsga kirish» (Mini App shu darsni ochadi)
        st_kb = app_kb(st.lang, label_key="join_lesson_btn", lesson=les.id) if use_app else None
        t_kb = (app_kb("uz", label_key="join_lesson_btn", lesson=les.id) if use_app else None) \
            or lesson_teacher_kb(les.id, les.status)
        # Sinovga lid ham kiradi (rozilik keyin); oddiy darsga — botda va qoidalarga rozi bo'lgan o'quvchi
        ready = bool(st.tg_id) and (les.kind == "trial" or st.consent_at is not None)
        if left > 20:
            if not await can_hold(session, les, now):
                les.status = "cancelled"
                les.note = "to'lov yo'q"
                await notify(session, st, t("suspended", st.lang), dedup=f"nopay:{les.id}")
                await notify(session, les.teacher, f"❌ {fmt_local(les.starts_at, les.teacher.tz)} dagi dars "
                                                   f"bekor ({esc(st.full_name)} — to'lov yo'q).",
                             dedup=f"nopay:{les.id}")
                continue
            if les.kind == "trial" and not st.tg_id:
                sales = await session.get(User, st.sales_id) if st.sales_id else None
                hint = ("O'quvchi hali botda emas — botga kirish havolasini yuboring (ilova → Lidlar → «Botga havola»), "
                        "sinov darsiga ilovadan video orqali kiradi." if use_app else
                        f"Dars havolasini o'quvchiga yuboring: {link}")
                for s in [sales] if sales else await _role_users(session, Role.SALES):
                    await notify(session, s, f"⏰ 1 soatdan keyin sinov: <b>{esc(st.full_name)}</b> "
                                             f"({fmt_local(les.starts_at, st.tz)}).\n{hint}", dedup=f"trialrem:{les.id}")
            elif not ready:
                await create_task(session, ctx, title=f"Rozilik yo'q: {st.full_name}",
                                  body="O'quvchi botga kirmagan yoki ilovada qoidalarga rozilik bermagan.",
                                  group="A", kind="no_consent", student_id=les.student_id,
                                  ref=lesson_ref(les), dedup_key=f"noconsent:{les.id}", now=now)
            elif les.id not in self_booked:
                text = t("rem_60_app", st.lang, when=fmt_local(les.starts_at, st.tz)) if use_app else \
                    t("rem_60", st.lang, when=fmt_local(les.starts_at, st.tz), link=link)
                n += await notify(session, st, text, markup=st_kb, dedup=f"rem60:{les.id}")
            await notify(session, les.teacher,
                         f"⏰ 1 soatdan keyin: {esc(st.full_name)} "
                         f"({'sinov' if les.kind == 'trial' else les.kind}) — {fmt_local(les.starts_at, les.teacher.tz)}",
                         markup=t_kb, dedup=f"rem60:{les.id}")
        elif left <= 15:
            if ready:
                text = t("rem_15_app", st.lang) if use_app else t("rem_15", st.lang, link=link)
                n += await notify(session, st, text, markup=st_kb, dedup=f"rem15:{les.id}")
            await notify(session, les.teacher, f"🔔 15 daqiqa: {esc(st.full_name)}", markup=t_kb,
                         dedup=f"rem15:{les.id}")
    return n


async def watchdog(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> None:
    now = now or utcnow()
    policy = await get_policy(session)
    # 1) boshlanmagan darslar
    rows = await session.scalars(
        select(Lesson).where(Lesson.status == "scheduled",
                             Lesson.starts_at < now - timedelta(minutes=policy.late_grace_min),
                             Lesson.starts_at > now - timedelta(hours=3))
    )
    for les in rows:
        await notify(session, les.teacher, f"❗️ Dars boshlanmadi: {esc(les.student.full_name)}. "
                                           f"Kirgan bo'lsangiz «Dars boshlandi» ni bosing.",
                     markup=lesson_teacher_kb(les.id, les.status), dedup=f"nostart:{les.id}")
        if now >= les.starts_at + timedelta(minutes=10):
            await create_task(session, ctx, title=f"Dars boshlanmadi: {les.teacher.full_name} — {les.student.full_name}",
                              body=f"Rejadagi vaqt: {fmt_local(les.starts_at, ctx.tz)}. Holatni aniqlang: /lesson {les.id}",
                              group="A", kind="not_started", ref=lesson_ref(les), student_id=les.student_id,
                              dedup_key=f"notstarted:{les.id}", now=now)
            if les.kind != "trial":
                await notify(session, les.student, "🙋", markup=ikb([[(t("btn_teacher_absent", les.student.lang),
                             LessonCb(action="absent", id=les.id).pack())]]), dedup=f"absentbtn:{les.id}")
    # 2) "Tugadi" bosilmagan darslar
    rows = await session.scalars(select(Lesson).where(Lesson.status == "in_progress"))
    for les in rows:
        started = les.started_at or les.starts_at
        if now > started + timedelta(minutes=les.duration_min + 20):
            await notify(session, les.teacher, f"⏹ {esc(les.student.full_name)} bilan dars tugadimi? "
                                               f"«Tugadi» ni bosing.", markup=lesson_teacher_kb(les.id, les.status),
                         dedup=f"nofinish:{les.id}")
        if now > started + timedelta(minutes=les.duration_min + 180):
            await finish_lesson(session, ctx, les, now=started + timedelta(minutes=les.duration_min), auto=True)


async def generate_all(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    n = 0
    for enr in await session.scalars(select(Enrollment).join(User, User.id == Enrollment.student_id).where(
            Enrollment.status == "active", User.is_active.is_(True))):  # o'chirilgan o'quvchiga dars yaratilmaydi
        n += await generate_lessons(session, ctx, enr, now)
    return n


async def recording_confirmed(session: AsyncSession, ctx: Ctx, les: Lesson, url: str | None, actor: User | None) -> None:
    les.recording = "confirmed" if actor is None else "verified"
    if url:
        les.recording_url = url
    await coins.confirm_ref(session, lesson_ref(les))


async def check_missing_recordings(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    """Zoom yozuvi 3 soatda kelmasa — administratorga tekshiruv (4-bo'lim)."""
    now = now or utcnow()
    rows = list(await session.scalars(
        select(Lesson).where(Lesson.status == "done", Lesson.recording == "pending",
                             Lesson.ended_at < now - timedelta(hours=3))
    ))
    for les in rows:
        les.recording = "missing"
    return len(rows)


async def on_task_done(session: AsyncSession, ctx: Ctx, task) -> None:
    """Vazifa bajarilganda bog'liq hodisalar: no-show tekshirildi -> kutish haqi tasdiqlanadi."""
    if task.kind == "noshow" and task.ref:
        await coins.confirm_ref(session, task.ref, kinds=("no_show_pay",))


async def unverified_lessons(session: AsyncSession, limit: int = 50) -> list[Lesson]:
    return list(await session.scalars(
        select(Lesson).where(Lesson.status.in_(("done", "no_show_student")), Lesson.recording == "missing",
                             Lesson.kind != "trial")
        .order_by(Lesson.starts_at).limit(limit)
    ))
