"""Sotuv voronkasi (Durdona, Zulfiniso): lidni olish, aloqa urinishlari, qayta murojaatlar, muddatlar nazorati.

Qoidalar (sotuv menejeri vazifalari hujjati):
- yangi lidni 15 daqiqada olish, aloqani 30 daqiqada o'rnatish, gaplashilgach sinov o'qituvchisini 1 soatda tanlash,
  sinovdan keyin 1 soatda to'lov — buzilsa Axmadali va Umidaga xabar;
- aloqa urinishi yozilmaguncha lidni yopib bo'lmaydi; rad etishda sabab yoziladi;
- «Bog'lanib bo'lmadi» — 5 ta vazifa (shu kun, ertasi, 3-kun, 1 hafta, 1 oy), har biri mijozning mahalliy kunduziga
  (9:00–21:00, AQSh vaqti) va imkon bo'lsa menejer smenasiga suriladi; «Keyinroq» — qayta murojaat sanasi;
- lid birinchi to'lovgacha bitta menejerda; boshqa menejerga topshirish va bosqichni orqaga qaytarish —
  faqat Umida va Axmadali (sabab majburiy).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import call_time, client_zones, fmt_local, parse_shifts, utcnow
from ..models import ContactAttempt, Lesson, Payment, Role, StudentStatus, User
from ..textutil import esc
from .core import Ctx, audit, cancel_outbox, get_policy, notify, notify_roles, set_student_status
from .tasks import close_by_ref, create_task

OUTCOMES = {"reached": "Gaplashildi", "no_answer": "Bog'lanib bo'lmadi", "later": "Keyinroq o'qiydi",
            "refused": "Rad etdi"}
NO_ANSWER_PLAN = [(0, "suhbat kuni"), (1, "ertasi"), (3, "3-kun"), (7, "1 hafta"), (30, "1 oy")]
STAGES = [StudentStatus.LEAD, StudentStatus.TRIAL, StudentStatus.TRIAL_DONE, StudentStatus.AGREED]
MANAGERS = (Role.OWNER, Role.FINANCE)  # lidni topshirish va orqaga qaytarish


def _check_owner(actor: User, lead: User) -> None:
    if lead.role != Role.STUDENT:
        raise ValueError("Lid topilmadi")
    if actor.role == Role.SALES and lead.sales_id not in (None, actor.id):
        raise PermissionError("Bu lid boshqa menejerda — faqat Umida topshira oladi")


async def claim(session: AsyncSession, ctx: Ctx, actor: User, lead: User) -> None:
    """Sotuvchi yangi lidni oladi (15 daqiqa ichida)."""
    _check_owner(actor, lead)
    if lead.sales_id is None and actor.role == Role.SALES:
        lead.sales_id = actor.id
    if lead.claimed_at is None:
        lead.claimed_at = utcnow()
        await close_by_ref(session, f"lead:{lead.id}:new", actor, "olindi")
        await audit(session, actor, "lead.claim", "user", lead.id)


async def log_attempt(session: AsyncSession, ctx: Ctx, actor: User, lead: User, outcome: str,
                      note: str | None = None, followup_at: datetime | None = None,
                      now: datetime | None = None) -> ContactAttempt:
    now = now or utcnow()
    if outcome not in OUTCOMES:
        raise ValueError("Natija noto'g'ri")
    note = (note or "").strip()[:1000] or None
    if outcome == "refused" and not note:
        raise ValueError("Rad etish sababini yozing")
    if outcome == "later" and followup_at is None:
        raise ValueError("Qayta murojaat sanasini tanlang")
    await claim(session, ctx, actor, lead)
    att = ContactAttempt(student_id=lead.id, user_id=actor.id, outcome=outcome, note=note, followup_at=followup_at, at=now)
    session.add(att)
    lead.contacted_at = lead.contacted_at or now
    sales = await session.get(User, lead.sales_id) if lead.sales_id else actor
    if outcome == "reached":
        lead.reached_at = lead.reached_at or now
        await close_by_ref(session, f"lead:{lead.id}:call", actor, "gaplashildi")
    elif outcome == "no_answer":
        zones = client_zones(lead.state, lead.tz, lead.phone, ctx.tz)
        shifts = _shifts(sales)
        for days, label in NO_ANSWER_PLAN:
            # AQShda tun bo'lsa — mijozning ertalabiga suriladi (Toshkentda 10:00 + 2 soat = Nyu-Yorkda tungi 2:00)
            due = call_time(now + timedelta(days=days, hours=2 if days == 0 else 0), zones, shifts=shifts,
                            staff_tz=(sales.tz if sales else None) or ctx.tz)
            await create_task(session, ctx, title=f"Qayta qo'ng'iroq ({label}): {lead.full_name}",
                              body=f"Bog'lanib bo'lmadi ({fmt_local(now, ctx.tz)}). Qayta urinib, natijasini yozing.\n"
                                   f"Mijoz vaqti bilan: {fmt_local(due, zones[0])}",
                              group="B", kind="lead_call", assignee=sales, assignee_role=None, ref=f"lead:{lead.id}:call",
                              student_id=lead.id, due_at=due, dedup_key=f"leadcall:{lead.id}:{days}", now=now,
                              notify_now=days == 0)
    elif outcome == "later":
        lead.followup_at = followup_at
        await create_task(session, ctx, title=f"Qayta murojaat: {lead.full_name}", body=note or "Keyinroq o'qiyman dedi.",
                          group="B", kind="lead_followup", assignee=sales, assignee_role=None,
                          ref=f"lead:{lead.id}:call", student_id=lead.id, due_at=followup_at,
                          dedup_key=f"leadlater:{lead.id}:{followup_at:%Y%m%d%H%M}", now=now, notify_now=False)
    elif outcome == "refused":
        await close_lead(session, ctx, actor, lead, note)
    await session.flush()
    await audit(session, actor, f"lead.{outcome}", "user", lead.id, {"note": note})
    return att


def _shifts(u: User | None) -> list | None:
    try:
        return parse_shifts(u.shift) if u else None
    except ValueError:  # smena noto'g'ri yozilgan — e'tiborsiz
        return None


async def has_attempt(session: AsyncSession, lead: User) -> bool:
    return bool(await session.scalar(select(func.count(ContactAttempt.id)).where(ContactAttempt.student_id == lead.id)))


async def close_lead(session: AsyncSession, ctx: Ctx, actor: User, lead: User, reason: str | None) -> None:
    """Lidni yopish (yo'qotildi): sabab majburiy va kamida bitta aloqa urinishi yozilgan bo'lishi kerak."""
    if not (reason or "").strip():
        raise ValueError("Sababini yozing")
    if lead.status in StudentStatus.PIPELINE and not await has_attempt(session, lead):
        raise ValueError("Avval aloqa urinishini yozing (qo'ng'iroq/xabar natijasi) — keyin lidni yopish mumkin")
    await set_student_status(session, lead, StudentStatus.LOST)
    lead.lost_reason = reason.strip()[:200]
    await cancel_outbox(session, f"sales:{lead.id}:")
    await close_by_ref(session, f"lead:{lead.id}:call", actor, "lid yopildi")
    await audit(session, actor, "student.lost", "user", lead.id, {"reason": lead.lost_reason})


async def transfer(session: AsyncSession, ctx: Ctx, actor: User, lead: User, new_sales: User, reason: str) -> None:
    if actor.role not in MANAGERS:
        raise PermissionError("Lidni boshqa menejerga faqat Umida (yoki Axmadali) topshiradi")
    if new_sales.role != Role.SALES or not new_sales.is_active:
        raise ValueError("Sotuv menejeri topilmadi")
    if not (reason or "").strip():
        raise ValueError("Sababini yozing")
    old = await session.get(User, lead.sales_id) if lead.sales_id else None
    lead.sales_id = new_sales.id
    lead.claimed_at = lead.claimed_at or utcnow()
    await audit(session, actor, "lead.transfer", "user", lead.id,
                {"from": old.id if old else None, "to": new_sales.id, "reason": reason.strip()[:300]})
    await notify(session, new_sales, f"🧲 Sizga lid topshirildi: <b>{esc(lead.full_name)}</b>\nSabab: {esc(reason)}")
    if old and old.id != new_sales.id:
        await notify(session, old, f"ℹ️ {esc(lead.full_name)} boshqa menejerga topshirildi. Sabab: {esc(reason)}")


async def rollback(session: AsyncSession, ctx: Ctx, actor: User, lead: User, reason: str) -> str:
    """Bosqichni bitta orqaga qaytarish (yo'qotilgan — lidga). Sabab majburiy; faqat Umida va Axmadali."""
    if actor.role not in MANAGERS:
        raise PermissionError("Bosqichni orqaga faqat Umida yoki Axmadali qaytaradi")
    if not (reason or "").strip():
        raise ValueError("Sababini yozing")
    if lead.status == StudentStatus.LOST:
        target = StudentStatus.LEAD
    elif lead.status in STAGES[1:]:
        target = STAGES[STAGES.index(lead.status) - 1]
    else:
        raise ValueError("Bu bosqichdan orqaga qaytarib bo'lmaydi")
    if lead.status == StudentStatus.TRIAL and target == StudentStatus.LEAD:  # rejalashtirilgan sinov bekor
        for les in await session.scalars(select(Lesson).where(Lesson.student_id == lead.id, Lesson.kind == "trial",
                                                              Lesson.status == "scheduled")):
            les.status, les.note = "cancelled", f"bosqich orqaga qaytarildi: {reason[:80]}"
    old = lead.status
    await set_student_status(session, lead, target)
    await audit(session, actor, "lead.rollback", "user", lead.id, {"from": old, "to": target, "reason": reason.strip()[:300]})
    return target


# ================================================================ muddatlar nazorati (har daqiqa)
async def sla_check(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    """Sotuv muddatlari buzilsa — Axmadali va Umidaga (va menejerga) xabar. Har holat bir marta."""
    now = now or utcnow()
    p = await get_policy(session)
    n = 0

    from ..models import AuditLog

    async def alert(lead: User, code: str, text: str) -> None:
        nonlocal n
        if await session.scalar(select(AuditLog.id).where(AuditLog.action == f"sla.{code}",
                                                          AuditLog.entity_id == lead.id).limit(1)):
            return  # bu buzilish haqida allaqachon xabar berilgan
        n += 1
        key = f"sla:{code}:{lead.id}"
        await notify_roles(session, [Role.OWNER, Role.FINANCE], f"⏰ <b>Sotuv muddati buzildi</b>: {text}", dedup=key)
        if lead.sales_id:
            await notify(session, await session.get(User, lead.sales_id), f"⏰ {text}", dedup=key)
        else:
            await notify_roles(session, [Role.SALES], f"⏰ {text}", dedup=key)
        await audit(session, None, f"sla.{code}", "user", lead.id, {"code": code})

    pipeline = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True))
    # 1) yangi lid 15 daqiqada olinmadi (faqat oxirgi 2 kundagi lidlar — eski bazada shovqin bo'lmasin)
    for lead in await session.scalars(pipeline.where(
            User.status == StudentStatus.LEAD, User.claimed_at.is_(None), User.sales_id.is_(None),
            User.created_at <= now - timedelta(minutes=p.sla_lead_take_min), User.created_at >= now - timedelta(days=2))):
        await alert(lead, "take", f"yangi lid <b>{esc(lead.full_name)}</b> {p.sla_lead_take_min} daqiqada olinmadi")
    # 2) olindi, lekin 30 daqiqada aloqa urinishi yozilmadi
    for lead in await session.scalars(pipeline.where(
            User.status == StudentStatus.LEAD, User.claimed_at.is_not(None), User.contacted_at.is_(None),
            User.claimed_at <= now - timedelta(minutes=p.sla_contact_min))):
        await alert(lead, "contact", f"<b>{esc(lead.full_name)}</b> bilan {p.sla_contact_min} daqiqada aloqa o'rnatilmadi")
    # 3) gaplashildi, lekin 1 soatda sinov (o'qituvchi) belgilanmadi
    for lead in await session.scalars(pipeline.where(
            User.status == StudentStatus.LEAD, User.reached_at.is_not(None),
            User.reached_at <= now - timedelta(minutes=p.sla_trial_assign_min), User.followup_at.is_(None))):
        await alert(lead, "teacher", f"<b>{esc(lead.full_name)}</b> uchun {p.sla_trial_assign_min} daqiqada sinov "
                                     f"o'qituvchisi tanlanmadi")
    # 4) sinovdan keyin 1 soatda to'lov yo'q
    for lead in await session.scalars(pipeline.where(
            User.status.in_((StudentStatus.TRIAL_DONE, StudentStatus.AGREED)), User.trial_finished_at.is_not(None),
            User.trial_finished_at <= now - timedelta(minutes=p.sla_trial_payment_min),
            User.trial_finished_at >= now - timedelta(days=1))):
        paid = await session.scalar(select(func.count(Payment.id)).where(Payment.student_id == lead.id,
                                                                         Payment.status.in_(("confirmed", "awaiting"))))
        if not paid:
            await alert(lead, "payment", f"<b>{esc(lead.full_name)}</b> sinovdan keyin {p.sla_trial_payment_min} "
                                         f"daqiqada to'lamadi")
    return n


async def crm_stats(session: AsyncSession, start: datetime, end: datetime) -> dict:
    """CRM hisoboti: davr ichidagi lidlar oqimi, menejerlar kesimida."""
    from ..models import AuditLog

    new = list(await session.scalars(select(User).where(User.role == Role.STUDENT, User.is_active.is_(True), User.created_at >= start,
                                                        User.created_at < end)))
    attempts = list(await session.scalars(select(ContactAttempt).where(ContactAttempt.at >= start,
                                                                       ContactAttempt.at < end)))
    trials = int(await session.scalar(select(func.count(Lesson.id)).where(
        Lesson.kind == "trial", Lesson.starts_at >= start, Lesson.starts_at < end)) or 0)
    first_paid = list(await session.scalars(select(Payment).where(
        Payment.is_first.is_(True), Payment.status == "confirmed", Payment.confirmed_at >= start,
        Payment.confirmed_at < end)))
    breaches = int(await session.scalar(select(func.count(AuditLog.id)).where(
        AuditLog.action.like("sla.%"), AuditLog.created_at >= start, AuditLog.created_at < end)) or 0)
    per: dict[int, dict] = {}
    for a in attempts:
        per.setdefault(a.user_id, {"attempts": 0, "reached": 0, "paid": 0})
        per[a.user_id]["attempts"] += 1
        per[a.user_id]["reached"] += a.outcome == "reached"
    for p_ in first_paid:
        st = await session.get(User, p_.student_id)
        if st and st.sales_id:
            per.setdefault(st.sales_id, {"attempts": 0, "reached": 0, "paid": 0})["paid"] += 1
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.id.in_(list(per) or [-1])))}
    return {"new_leads": len(new), "self_registered": sum(1 for u in new if u.sales_id is None),
            "attempts": len(attempts), "reached": sum(a.outcome == "reached" for a in attempts),
            "trials": trials, "first_payments": len(first_paid), "sla_breaches": breaches,
            "by_sales": [{"name": names.get(k, "?"), **v} for k, v in per.items()]}
