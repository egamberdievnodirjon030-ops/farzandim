"""O'quvchi tomoni: freeze, feedback, yozishma (o'qituvchi va yordam), kontakt nazorati."""
from __future__ import annotations

from lisanbot.textutil import esc

import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..bot.keyboards import AdmCb, ikb
from ..domain import contacts, rules
from ..domain.timeutil import local, utcnow
from ..i18n import t
from ..models import Enrollment, Feedback, Freeze, Lesson, RelayMessage, Role, StudentStatus, Ticket, User
from . import billing
from .core import Ctx, audit, get_policy, notify, set_student_status, users_with_role
from .lessons import cancel_future_lessons, generate_lessons
from .tasks import close_by_ref, create_task

log = logging.getLogger(__name__)


# ================================================================ freeze
async def request_freeze(session: AsyncSession, ctx: Ctx, student: User, enr: Enrollment, days: int, reason: str,
                         now: datetime | None = None) -> tuple[Freeze | None, str]:
    now = now or utcnow()
    policy = await get_policy(session)
    start = local(now, student.tz).date() + timedelta(days=1)
    past = list(await session.scalars(select(Freeze.start_date).where(
        Freeze.student_id == student.id, Freeze.status.in_(("active", "ended")))))
    ok, why = rules.freeze_allowed(start, days, past, policy)
    if not ok:
        return None, why
    fz = Freeze(enrollment_id=enr.id, student_id=student.id, start_date=start,
                end_date=start + timedelta(days=days - 1), reason=reason[:300])
    session.add(fz)
    await session.flush()
    task = await create_task(session, ctx, title=f"Freeze so'rovi: {student.full_name} ({days} kun)",
                             body=f"{fz.start_date:%d.%m} — {fz.end_date:%d.%m}. Sabab: {reason}", group="B",
                             kind="freeze", ref=f"freeze:{fz.id}", student_id=student.id,
                             dedup_key=f"freeze:{fz.id}", now=now, notify_now=False)
    if task:
        from .tasks import task_text

        kb = ikb([[("✅ Tasdiqlash", AdmCb(action="fz_ok", id=fz.id).pack()),
                   ("❌ Rad etish", AdmCb(action="fz_no", id=fz.id).pack())]])
        for u in await users_with_role(session, Role.ADMIN, Role.FINANCE):
            await notify(session, u, task_text(task, ctx.tz), markup=kb, dedup=f"task:{task.id}")
    return fz, "ok"


async def decide_freeze(session: AsyncSession, ctx: Ctx, fz: Freeze, actor: User, approve: bool,
                        now: datetime | None = None) -> None:
    now = now or utcnow()
    if fz.status != "requested":
        return
    student = await session.get(User, fz.student_id)
    fz.decided_by_id = actor.id
    await close_by_ref(session, f"freeze:{fz.id}", actor, "tasdiqlandi" if approve else "rad etildi")
    if not approve:
        fz.status = "rejected"
        await notify(session, student, t("freeze_denied", student.lang, reason="administrator"))
        return
    fz.status = "active"
    enr = await session.get(Enrollment, fz.enrollment_id)
    enr.status = "frozen"
    from ..domain.timeutil import local_to_utc
    from datetime import time

    until = local_to_utc(fz.end_date, time(23, 59), enr.tz)
    await cancel_future_lessons(session, enr, f"freeze #{fz.id}", now, until=until)
    await set_student_status(session, student, StudentStatus.FROZEN)
    await billing.recompute_due(session, enr, now)
    await notify(session, student, t("freeze_active", student.lang, start=f"{fz.start_date:%d.%m.%Y}",
                                     end=f"{fz.end_date:%d.%m.%Y}"))
    if enr.teacher_id:
        await notify(session, await session.get(User, enr.teacher_id),
                     f"❄️ {esc(student.full_name)}: freeze {fz.start_date:%d.%m} — {fz.end_date:%d.%m}")
    await audit(session, actor, "freeze.approve", "freeze", fz.id)


async def end_freezes(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    now = now or utcnow()
    n = 0
    for fz in list(await session.scalars(select(Freeze).where(Freeze.status == "active"))):
        enr = await session.get(Enrollment, fz.enrollment_id)
        if local(now, enr.tz).date() <= fz.end_date:
            continue
        fz.status = "ended"
        if enr.status == "frozen":
            enr.status = "active"
        student = await session.get(User, fz.student_id)
        await set_student_status(session, student, StudentStatus.ACTIVE)
        await session.flush()
        await generate_lessons(session, ctx, enr, now)
        await billing.recompute_due(session, enr, now)
        await notify(session, student, t("freeze_ended", student.lang))
        n += 1
    return n


# ================================================================ feedback
async def save_feedback(session: AsyncSession, ctx: Ctx, student: User, lesson: Lesson, score: int,
                        now: datetime | None = None) -> Feedback | None:
    now = now or utcnow()
    if await session.scalar(select(Feedback).where(Feedback.lesson_id == lesson.id)):
        return None
    policy = await get_policy(session)
    fb = Feedback(student_id=student.id, teacher_id=lesson.teacher_id, lesson_id=lesson.id, score=score)
    session.add(fb)
    await session.flush()
    color = rules.feedback_color(score, policy)
    if color == "red":
        await create_task(session, ctx, title=f"Qizil feedback ({score}/5): {student.full_name}",
                          body=f"O'qituvchi: {lesson.teacher.full_name}. Umida o'qituvchini almashtirish masalasini ko'radi.",
                          group="D", kind="feedback", severity="red", ref=f"fb:{fb.id}", student_id=student.id,
                          dedup_key=f"fb:{fb.id}", now=now)
    elif color == "yellow":
        await create_task(session, ctx, title=f"Sariq feedback (4/5): {student.full_name}",
                          body="O'quvchi bilan gaplashib, nimani yaxshilash kerakligini aniqlang.",
                          group="D", kind="feedback", severity="yellow", ref=f"fb:{fb.id}", student_id=student.id,
                          dedup_key=f"fb:{fb.id}", now=now)
    from .risk import recompute_risk

    await recompute_risk(session, ctx, student, now)
    return fb


# ================================================================ kontakt va churn nazorati
async def inspect_text(session: AsyncSession, ctx: Ctx, sender: User, text: str, channel: str,
                       now: datetime | None = None) -> tuple[str, bool]:
    """Matnni tekshiradi: kontakt -> qizil xabar (+ yashirish), churn -> qizil xabar.

    Qaytaradi: (yetkaziladigan matn, yashirildimi).
    """
    now = now or utcnow()
    policy = await get_policy(session)
    hits = contacts.find_contacts(text, policy.contact_allowlist)
    strong = contacts.has_strong(hits)
    if not strong and any(h.kind == "keyword" for h in hits) and ctx.config.ai_enabled:
        from .ai import check_contact_text

        strong = await check_contact_text(ctx, text)
    out, masked = text, False
    if strong:
        if policy.contact_policy == "mask":
            out = contacts.mask_contacts(text, hits) if contacts.has_strong(hits) else "[🔒 xabar yashirildi: kontakt]"
            masked = True
        await create_task(session, ctx, title=f"Kontakt almashinuvi: {sender.full_name} ({channel})",
                          body=f"Xabar: {text[:500]}", group="D", kind="contact", severity="red",
                          student_id=sender.id if sender.role == Role.STUDENT else None,
                          dedup_key=f"contact:{sender.id}:{now:%Y%m%d%H%M%S%f}", now=now)
    if sender.role == Role.STUDENT and contacts.is_churn_signal(text):
        sender.churn_flag_at = now
        await create_task(session, ctx, title=f"«To'xtataman / pulni qaytaring»: {sender.full_name}",
                          body=f"Xabar: {text[:500]}\nAxmadali va Umida ushlab qolish yo'lini ko'radi (freeze, o'qituvchi almashtirish).",
                          group="D", kind="churn", severity="red", student_id=sender.id,
                          dedup_key=f"churn:{sender.id}:{now:%Y%m%d}", now=now)
        from .risk import recompute_risk

        await recompute_risk(session, ctx, sender, now)
    return out, masked


# ================================================================ yozishma
async def _send(ctx: Ctx, chat_id: int, text: str):
    if ctx.bot is None:
        return None
    return await ctx.bot.send_message(chat_id, text)


async def relay_to_teacher(session: AsyncSession, ctx: Ctx, student: User, text: str) -> tuple[bool, bool]:
    """O'quvchi -> o'qituvchi. Qaytaradi (yuborildi, yashirildi)."""
    enr = await session.scalar(select(Enrollment).where(Enrollment.student_id == student.id,
                                                        Enrollment.status != "ended").order_by(Enrollment.id.desc()))
    teacher_id = enr.teacher_id if enr else None
    if teacher_id is None:
        trial = await session.scalar(select(Lesson).where(Lesson.student_id == student.id, Lesson.kind == "trial")
                                     .order_by(Lesson.id.desc()))
        teacher_id = trial.teacher_id if trial else None
    teacher = await session.get(User, teacher_id) if teacher_id else None
    if teacher is None or not teacher.tg_id:
        return False, False
    out, masked = await inspect_text(session, ctx, student, text, "o'quvchi→o'qituvchi")
    msg = await _send(ctx, teacher.tg_id, f"✉️ <b>{esc(student.full_name)}</b>:\n{esc(out)}\n\n"
                                          f"<i>Javob uchun Reply qiling.</i>")
    session.add(RelayMessage(kind="teacher", sender_id=student.id, recipient_id=teacher.id,
                             recipient_chat_id=teacher.tg_id, recipient_message_id=msg.message_id if msg else None,
                             text=text, masked=masked, flagged=masked))
    return True, masked


async def relay_teacher_to_student(session: AsyncSession, ctx: Ctx, teacher: User, student: User,
                                   text: str) -> tuple[bool, bool]:
    if not student.tg_id:
        return False, False
    out, masked = await inspect_text(session, ctx, teacher, text, "o'qituvchi→o'quvchi")
    msg = await _send(ctx, student.tg_id, f"{t('relay_from_teacher', student.lang)}\n{esc(out)}\n\n"
                                          f"<i>{t('relay_reply_hint', student.lang)}</i>")
    session.add(RelayMessage(kind="teacher", sender_id=teacher.id, recipient_id=student.id,
                             recipient_chat_id=student.tg_id, recipient_message_id=msg.message_id if msg else None,
                             text=text, masked=masked, flagged=masked))
    return True, masked


async def open_or_append_ticket(session: AsyncSession, ctx: Ctx, student: User, text: str,
                                now: datetime | None = None) -> Ticket:
    """Yordam murojaati. Bot ichida qoladi: administrator Reply qiladi, SLA soati o'zi to'xtaydi."""
    now = now or utcnow()
    ticket = await session.scalar(select(Ticket).where(Ticket.student_id == student.id,
                                                       Ticket.status.in_(("open", "answered")))
                                  .order_by(Ticket.id.desc()))
    new = ticket is None
    if new:
        ticket = Ticket(student_id=student.id, opened_at=now)
        session.add(ticket)
        await session.flush()
        task = await create_task(session, ctx, title=f"Yordam murojaati №{ticket.id}: {student.full_name}",
                                 body=text[:300], group="B", kind="ticket", ref=f"ticket:{ticket.id}",
                                 student_id=student.id, dedup_key=f"ticket:{ticket.id}", now=now, notify_now=False)
        ticket.task_id = task.id if task else None
    else:
        ticket.status = "open"
    await inspect_text(session, ctx, student, text, "yordam")
    header = (f"🆘 <b>Murojaat №{ticket.id}</b> — {esc(student.full_name)} (#{student.id})\n"
              f"{esc(text)}\n\n<i>Javob uchun shu xabarga Reply qiling. Yopish: /close {ticket.id}</i>")
    targets: list[int] = []
    if ctx.config.support_chat_id:
        targets = [ctx.config.support_chat_id]
    else:
        targets = [u.tg_id for u in await users_with_role(session, Role.ADMIN) if u.tg_id]
    for chat in targets:
        msg = await _send(ctx, chat, header)
        session.add(RelayMessage(kind="ticket", ticket_id=ticket.id, sender_id=student.id, recipient_chat_id=chat,
                                 recipient_message_id=msg.message_id if msg else None, text=text))
    return ticket


async def find_relay(session: AsyncSession, chat_id: int, message_id: int) -> RelayMessage | None:
    return await session.scalar(select(RelayMessage).where(RelayMessage.recipient_chat_id == chat_id,
                                                           RelayMessage.recipient_message_id == message_id))


async def answer_ticket(session: AsyncSession, ctx: Ctx, ticket: Ticket, staff: User, text: str,
                        now: datetime | None = None) -> bool:
    now = now or utcnow()
    student = await session.get(User, ticket.student_id)
    if not student or not student.tg_id:
        return False
    msg = await _send(ctx, student.tg_id, f"{t('help_reply', student.lang)}\n{esc(text)}")
    session.add(RelayMessage(kind="ticket", ticket_id=ticket.id, sender_id=staff.id, recipient_id=student.id,
                             recipient_chat_id=student.tg_id, recipient_message_id=msg.message_id if msg else None,
                             text=text))
    if ticket.first_response_at is None:
        ticket.first_response_at = now
        ticket.first_response_by_id = staff.id
    ticket.status = "answered"
    await close_by_ref(session, f"ticket:{ticket.id}", staff, "javob berildi", kinds=("ticket",))
    return True


async def close_ticket(session: AsyncSession, ticket: Ticket, staff: User) -> None:
    ticket.status = "closed"
    ticket.closed_at = utcnow()
    await close_by_ref(session, f"ticket:{ticket.id}", staff, "yopildi", kinds=("ticket",))
