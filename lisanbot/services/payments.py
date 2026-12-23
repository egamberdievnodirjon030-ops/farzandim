"""To'lovlar (6, 16-bo'limlar): narx, chegirma, Stripe, Zelle/so'm, tasdiqlash, eslatma, to'xtatish."""
from __future__ import annotations

from lisanbot.textutil import esc

import json
import logging
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..bot.keyboards import PayCb, ikb
from ..domain import pricing
from ..domain.pricing import money
from ..domain.timeutil import as_utc, fmt_local, utcnow
from ..i18n import t
from ..models import Course, Enrollment, Payment, Role, StudentStatus, User
from . import billing, coins
from .core import (
    Ctx, audit, cancel_outbox, get_policy, get_setting, notify, notify_roles, set_student_status,
)
from .lessons import cancel_future_lessons, generate_lessons
from .perms import can
from .tasks import close_by_ref, create_task

log = logging.getLogger(__name__)


# ================================================================ yozilish
async def current_enrollment(session: AsyncSession, student_id: int) -> Enrollment | None:
    return await session.scalar(
        select(Enrollment).where(Enrollment.student_id == student_id, Enrollment.status != "ended")
        .order_by(Enrollment.id.desc()).limit(1)
    )


async def create_enrollment(session: AsyncSession, ctx: Ctx, student: User, course: Course, days_per_week: int,
                            teacher: User | None, actor: User) -> Enrollment:
    from .people import teacher_rate_for

    enr = await current_enrollment(session, student.id)
    rate = await teacher_rate_for(session, teacher) if teacher else (await get_policy(session)).teacher_rate_cents
    if enr is None:
        enr = Enrollment(student_id=student.id, teacher_id=teacher.id if teacher else None, course_id=course.id,
                         days_per_week=days_per_week, tz=student.tz, teacher_rate_cents=rate)
        session.add(enr)
    else:
        enr.course_id = course.id
        enr.days_per_week = days_per_week
        if teacher and enr.teacher_id is None:  # qo'lda biriktirilgan o'qituvchi sinov o'qituvchisi bilan almashmaydi
            enr.teacher_id = teacher.id
            enr.teacher_rate_cents = rate
    await session.flush()
    await audit(session, actor, "enrollment.upsert", "enrollment", enr.id,
                {"course": course.code, "days": days_per_week, "teacher": teacher.id if teacher else None})
    return enr


# ================================================================ narx
async def quote_for(session: AsyncSession, student: User, enr: Enrollment, months: int,
                    now: datetime | None = None) -> pricing.Quote:
    now = now or utcnow()
    policy = await get_policy(session)
    ctx_d = pricing.DiscountContext(
        paid_months_before=await billing.paid_months_before(session, student.id), months=months,
        trial_finished_at=student.trial_finished_at, locked_at=now, personal_pct=student.personal_discount_pct or 0,
        referral=bool(student.referred_by_id),
    )
    return pricing.quote(enr.course.price_cents, enr.days_per_week, months, ctx_d, policy)


async def fx_rate(session: AsyncSession) -> float | None:
    v = await get_setting(session, "fx_usd_uzs")
    return float(v["rate"]) if v and v.get("rate") else None


async def create_payment(session: AsyncSession, ctx: Ctx, student: User, enr: Enrollment, months: int, method: str,
                         actor: User | None, now: datetime | None = None, amount_override: int | None = None,
                         lessons_override: int | None = None, installment: tuple[str, int] | None = None) -> Payment:
    """To'lov yaratadi va chegirmani SHU vaqtga qotiradi (``locked_at``)."""
    now = now or utcnow()
    q = await quote_for(session, student, enr, months, now)
    first = not await billing.has_confirmed_payment(session, student.id)
    p = Payment(
        student_id=student.id, enrollment_id=enr.id, months=months, lessons=lessons_override or q.lessons,
        list_cents=q.list_cents, discount_pct=q.discount.pct, discount_kind=q.discount.kind,
        amount_cents=amount_override if amount_override is not None else q.total_cents, method=method,
        is_first=first, created_by_id=actor.id if actor else None, created_at=now, locked_at=now,
        installment_group=installment[0] if installment else None,
        installment_no=installment[1] if installment else None,
    )
    if installment and installment[1] > 1:
        p.months = 0  # oylar soni faqat 1-qismda hisoblanadi
    session.add(p)
    await session.flush()
    await set_method(session, ctx, p, method, student, enr, now)
    await audit(session, actor, "payment.create", "payment", p.id,
                {"amount": p.amount_cents, "discount": p.discount_pct, "kind": p.discount_kind, "method": method})
    return p


async def set_method(session: AsyncSession, ctx: Ctx, p: Payment, method: str, student: User, enr: Enrollment,
                     now: datetime | None = None) -> Payment:
    """To'lov usulini belgilash: Stripe havolasi yoki so'm summasi (to'lov kunidagi CBU kursi)."""
    now = now or utcnow()
    policy = await get_policy(session)
    p.method = method
    if method in ("zelle", "uzs"):
        # Chegirma tugma bosilgan vaqtga qotadi, lekin chek 2 soat ichida kelishi kerak (oddiy holda 72 soat)
        deadline = pricing.first_payment_deadline(student.trial_finished_at, policy)
        if p.discount_kind.startswith("first") and deadline:
            p.expires_at = max(deadline, now) + timedelta(hours=2)
        else:
            p.expires_at = now + timedelta(hours=72)
    if method == "uzs":
        rate = await fx_rate(session)
        if not rate:
            raise ValueError("USD/UZS kursi yo'q. Administrator /fx bilan kiritsin.")
        p.fx_rate = rate
        p.amount_uzs = pricing.usd_to_uzs(p.amount_cents, rate, policy.uzs_round_to)
    elif method == "stripe":
        await _stripe_checkout(ctx, p, student, enr, now, policy)
    return p


async def _stripe_checkout(ctx: Ctx, p: Payment, student: User, enr: Enrollment, now: datetime, policy) -> None:
    if not ctx.config.stripe_enabled:
        raise ValueError("Stripe ulanmagan (STRIPE_SECRET_KEY)")
    import stripe

    # Stripe: expires_at 30 daqiqa – 24 soat oralig'ida bo'lishi shart
    expires = now + timedelta(hours=23)
    deadline = pricing.first_payment_deadline(student.trial_finished_at, policy)
    if p.discount_kind.startswith("first") and deadline:
        expires = max(now + timedelta(minutes=31), min(deadline, expires))
    p.expires_at = expires
    client = stripe.StripeClient(ctx.config.stripe_secret_key)
    base = f"https://t.me/{ctx.bot_username}"
    s = await client.v1.checkout.sessions.create_async(params={
        "mode": "payment",
        "line_items": [{
            "quantity": 1,
            "price_data": {
                "currency": "usd", "unit_amount": p.amount_cents,
                "product_data": {"name": f"Lisan Academy — {enr.course.name} ({p.lessons} lessons)"},
            },
        }],
        "metadata": {"payment_id": str(p.id), "student_id": str(student.id)},
        "payment_intent_data": {"metadata": {"payment_id": str(p.id)}},
        "expires_at": int(as_utc(expires).timestamp()),
        "success_url": f"{base}?start=paid_{p.id}",
        "cancel_url": base,
    })
    p.stripe_session_id = s.id
    p.stripe_url = s.url


# ================================================================ qo'lda to'lov
async def receiver_for(session: AsyncSession, p: Payment) -> tuple[User | None, str]:
    """Yangi o'quvchi to'lovini sotuv menejeri, keyingilarini administrator qabul qiladi (16-bo'lim)."""
    if p.is_first:
        student = await session.get(User, p.student_id)
        if student and student.sales_id:
            return await session.get(User, student.sales_id), Role.SALES
        return None, Role.SALES
    return None, Role.ADMIN


async def attach_proof(session: AsyncSession, ctx: Ctx, p: Payment, file_id: str, now: datetime | None = None) -> None:
    now = now or utcnow()
    p.proof_file_id = file_id
    p.status = "awaiting"
    assignee, role = await receiver_for(session, p)
    amount = f"{money(p.amount_cents)}" + (f" ({p.amount_uzs:,} so'm, kurs {p.fx_rate:g})" if p.amount_uzs else "")
    task = await create_task(
        session, ctx, title=f"To'lovni tasdiqlash: {p.student.full_name}",
        body=f"{p.method.upper()} · {amount} · {p.lessons} dars · chegirma {p.discount_pct}% ({p.discount_kind})",
        group="B", kind="payment_confirm", assignee=assignee, assignee_role=role, ref=f"pay:{p.id}",
        student_id=p.student_id, dedup_key=f"payconf:{p.id}", now=now, notify_now=False,
    )
    kb = ikb([[("✅ Tasdiqlash", PayCb(action="confirm", id=p.id).pack()),
               ("❌ Rad etish", PayCb(action="reject", id=p.id).pack())]])
    caption = f"💵 #to'lov{p.id} — {esc(p.student.full_name)}\n{amount}\n#vazifa{task.id if task else ''}"
    people = [assignee] if assignee else await _users(session, role)
    for u in people:
        if u and u.tg_id and ctx.bot:
            try:
                await ctx.bot.send_photo(u.tg_id, file_id, caption=caption, reply_markup=kb)
            except Exception:  # noqa: BLE001
                log.exception("proof send failed")
                await notify(session, u, caption, markup=kb)


async def _users(session: AsyncSession, role: str) -> list[User]:
    from .core import users_with_role

    return await users_with_role(session, role)


# ================================================================ tasdiqlash
async def confirm_payment(session: AsyncSession, ctx: Ctx, p: Payment, actor: User | None,
                          now: datetime | None = None) -> bool:
    """To'lovni tasdiqlash (Stripe webhook — actor=None). Idempotent."""
    if p.status == "confirmed":
        return False
    now = now or utcnow()
    policy = await get_policy(session)
    p.status = "confirmed"
    p.confirmed_at = now
    p.confirmed_by_id = actor.id if actor else None
    p.received_by_id = p.received_by_id or (actor.id if actor else None)
    student = await session.get(User, p.student_id)
    enr = await session.get(Enrollment, p.enrollment_id)
    renewal = not p.is_first and (p.installment_no in (None, 1))

    # O'quvchi va yozilish holati
    if student.status != StudentStatus.FROZEN:
        await set_student_status(session, student, StudentStatus.ACTIVE)
    if enr.status == "suspended":
        enr.status = "active"
    if enr.status == "pending_schedule" or not enr.schedule:
        enr.status = "pending_schedule"
        if policy.student_self_schedule and enr.teacher_id:
            # O'quvchi ilovada vaqtlarini o'zi tanlaydi; tanlamasa — selfsched.tick administratorga vazifa beradi
            from .selfsched import pick_prompt

            await pick_prompt(session, enr, student)
        else:
            await create_task(session, ctx, title=f"Yangi o'quvchi: jadval tuzish — {student.full_name}",
                              body=f"{enr.course.name}, haftasiga {enr.days_per_week} kun. /schedule {enr.id}",
                              group="B", kind="schedule", ref=f"enr:{enr.id}", student_id=student.id,
                              dedup_key=f"schedule:{enr.id}", now=now)
    await session.flush()
    await generate_lessons(session, ctx, enr, now)
    await billing.recompute_due(session, enr, now)
    await cancel_outbox(session, f"sales:{student.id}:")
    await close_by_ref(session, f"pay:{p.id}", actor, "tasdiqlandi")
    await close_by_ref(session, f"due:{enr.id}", actor, "to'landi")

    # Bonuslar
    if renewal and enr.teacher_id:
        teacher = await session.get(User, enr.teacher_id)
        await coins.add_coin(session, ctx, teacher, policy.renewal_bonus_cents, "renewal", f"pay:{p.id}",
                             status="confirmed", when=now)
    if student.sales_id and await _first_purchase_closed(session, p):
        sales = await session.get(User, student.sales_id)
        # Zelle va so'm — Axmadali tekshirmaguncha bonus «kutilmoqda» (tushum ham hisoblanmaydi)
        held = await _unaudited_manual(session, student.id)
        await coins.add_coin(session, ctx, sales, policy.sales_bonus_cents, "sales", f"student:{student.id}",
                             status="pending" if held else "confirmed", when=now,
                             note="Axmadali to'lovni tekshirgach tasdiqlanadi" if held else None)

    # Chek
    bal = await billing.balance(session, enr.id)
    due = fmt_local(enr.next_due_at, student.tz) if enr.next_due_at else "—"
    await notify(session, student, t("pay_confirmed", student.lang, amount=money(p.amount_cents), lessons=p.lessons,
                                     balance=bal, due=due, id=p.id))
    # Axmadali har bir to'lovni alohida tekshiradi — lekin to'lov uni kutib turmaydi
    teacher_cost = p.lessons * enr.teacher_rate_cents
    pk = pricing.payment_pockets(p.amount_cents, teacher_cost, p.method, policy)
    kb = ikb([[("✅ Tekshirildi", PayCb(action="audit_ok", id=p.id).pack()),
               ("⚠️ Muammo", PayCb(action="audit_bad", id=p.id).pack())]])
    await notify_roles(session, [Role.OWNER],
                       f"💵 <b>To'lov #{p.id}</b> tasdiqlandi: {esc(student.full_name)}\n"
                       f"{p.method} · {money(p.amount_cents)} · {p.lessons} dars · {p.discount_pct}% ({p.discount_kind})\n"
                       f"Qabul qildi: {esc(actor.full_name) if actor else 'Stripe (avto)'}\n"
                       f"Cho'ntaklar: marketing {money(pk.marketing)}, tizim {money(pk.system)}, "
                       f"o'qituvchi {money(pk.teacher)}, komissiya {money(pk.processing_fee)}, qoldiq {money(pk.remainder)}",
                       markup=kb, dedup=f"audit:{p.id}")
    await audit(session, actor, "payment.confirm", "payment", p.id, {"amount": p.amount_cents})
    from .risk import recompute_risk

    await recompute_risk(session, ctx, student)
    return True


async def _first_purchase_closed(session: AsyncSession, p: Payment) -> bool:
    """Sotuv bonusi: bir oylik to'lov to'liq olingandan keyin (bo'lib to'lansa — qoldiq yopilgach)."""
    if not p.is_first and not p.installment_group:
        return False
    if p.installment_group:
        parts = list(await session.scalars(select(Payment).where(Payment.installment_group == p.installment_group)))
        if not parts[0].is_first and not any(x.is_first for x in parts):
            return False
        return all(x.status == "confirmed" for x in parts) and sum(x.months for x in parts) >= 1
    return p.months >= 1


async def reject_payment(session: AsyncSession, ctx: Ctx, p: Payment, actor: User, reason: str) -> None:
    p.status = "rejected"
    p.audit_note = reason
    await close_by_ref(session, f"pay:{p.id}", actor, f"rad etildi: {reason}")
    await notify(session, p.student, t("pay_rejected", p.student.lang, reason=esc(reason)))
    await audit(session, actor, "payment.reject", "payment", p.id, {"reason": reason})


MANUAL_METHODS = ("zelle", "uzs")


async def _unaudited_manual(session: AsyncSession, student_id: int) -> bool:
    """O'quvchining Axmadali hali tekshirmagan Zelle/so'm to'lovi bormi."""
    return bool(await session.scalar(select(Payment.id).where(
        Payment.student_id == student_id, Payment.status == "confirmed", Payment.method.in_(MANUAL_METHODS),
        Payment.amount_cents > 0, Payment.audited_at.is_(None)).limit(1)))


async def audit_payment(session: AsyncSession, ctx: Ctx, p: Payment, owner: User, ok: bool, note: str | None = None) -> None:
    """Axmadali tekshiruvi. «Tekshirildi» — Zelle/so'm to'lovi tushumga kiradi, sotuv bonusi tasdiqlanadi.
    «Muammo» — to'lov tekshirilmagan bo'lib qoladi (Umidaga qizil vazifa), keyin qayta tekshiriladi."""
    p.audited_by_id = owner.id
    p.audit_note = note
    if ok:
        p.audited_at = utcnow()
        await session.flush()
        if not await _unaudited_manual(session, p.student_id):
            await coins.confirm_ref(session, f"student:{p.student_id}", ("sales",))
        await close_by_ref(session, f"pay:{p.id}", owner, "Axmadali tekshirdi")
    else:
        p.audited_at = None
        await create_task(session, ctx, title=f"To'lov #{p.id} da muammo (Axmadali)",
                          body=note or "Axmadali to'lovni qayta tekshirishni so'radi.", group="D", kind="payment_issue",
                          severity="red", assignee_role=Role.FINANCE, ref=f"pay:{p.id}", student_id=p.student_id,
                          dedup_key=f"payissue:{p.id}")
    await audit(session, owner, "payment.audit", "payment", p.id, {"ok": ok, "note": note})


# ================================================================ bo'lib to'lash
async def create_installments(session: AsyncSession, ctx: Ctx, student: User, enr: Enrollment, months: int,
                              first_cents: int, method: str, owner: User, close_days: int | None = None,
                              now: datetime | None = None) -> list[Payment]:
    """Faqat Axmadali ruxsati bilan, 2 qismgacha; qoldiq 7 kun ichida (istisno 14)."""
    if not can(owner, "payments.audit"):
        raise PermissionError("Bo'lib to'lashga faqat Axmadali ruxsat beradi")
    now = now or utcnow()
    policy = await get_policy(session)
    q = await quote_for(session, student, enr, months, now)
    parts = pricing.split_installments(q.total_cents, first_cents, q.lessons)
    group = secrets.token_hex(6)
    out = []
    for i, (amount, lessons) in enumerate(parts, start=1):
        p = await create_payment(session, ctx, student, enr, months, method if i == 1 else "pending", owner, now,
                                 amount_override=amount, lessons_override=lessons, installment=(group, i))
        if i == 2:
            p.installment_due = now + timedelta(days=close_days or policy.installment_close_days)
        out.append(p)
    return out


# ================================================================ Stripe webhook
async def handle_stripe_event(session: AsyncSession, ctx: Ctx, event: dict) -> str:
    typ = event.get("type", "")
    obj = (event.get("data") or {}).get("object") or {}
    meta = obj.get("metadata") or {}
    pid = meta.get("payment_id")
    p = await session.get(Payment, int(pid)) if pid and str(pid).isdigit() else None
    if typ in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        if p and obj.get("payment_status") == "paid":
            await confirm_payment(session, ctx, p, None)
            return "confirmed"
        return "ignored"
    if typ == "checkout.session.expired":
        if p and p.status == "created":
            p.status = "expired"
        return "expired"
    if typ in ("checkout.session.async_payment_failed", "payment_intent.payment_failed"):
        if p is None and typ == "payment_intent.payment_failed":
            return "ignored"
        if p and p.status in ("created", "failed"):
            p.status = "failed"
            enr = await session.get(Enrollment, p.enrollment_id)
            student = await session.get(User, p.student_id)
            try:
                newp = await create_payment(session, ctx, student, enr, max(p.months, 1), "stripe", None)
                await notify(session, student, t("pay_failed", student.lang, url=newp.stripe_url))
            except Exception:  # noqa: BLE001
                log.exception("stripe retry link failed")
            await create_task(session, ctx, title=f"Stripe to'lovi o'tmadi: {student.full_name}", group="B",
                              kind="payment_failed", ref=f"pay:{p.id}", student_id=student.id,
                              dedup_key=f"payfail:{p.id}")
        return "failed"
    if typ == "charge.dispute.created":
        await create_task(session, ctx, title="Stripe chargeback (nizo) ochildi!",
                          body=json.dumps({k: obj.get(k) for k in ("id", "amount", "reason")}),
                          group="D", kind="dispute", severity="red", assignee_role=Role.FINANCE,
                          dedup_key=f"dispute:{obj.get('id')}")
        return "dispute"
    return "ignored"


# ================================================================ eslatma va to'xtatish
async def payment_due_job(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> None:
    now = now or utcnow()
    policy = await get_policy(session)
    for enr in list(await session.scalars(select(Enrollment).join(User, User.id == Enrollment.student_id).where(
            Enrollment.status == "active", User.is_active.is_(True)))):  # o'chirilganga to'lov eslatmasi yo'q
        due = await billing.recompute_due(session, enr, now)
        if not due:
            continue
        student = enr.student
        key = f"{enr.id}:{due:%Y%m%d%H%M}"
        bal = await billing.balance(session, enr.id)
        nd = policy.admin_payment_notice_days
        if nd and due - timedelta(days=nd) <= now < due - timedelta(days=max(policy.payment_reminder_days or [0])):
            await create_task(session, ctx, title=f"To'lov {nd} kundan keyin: {student.full_name}",
                              body=f"Muddat {fmt_local(due, ctx.tz)} · qolgan darslar {max(bal, 0)}. O'quvchiga bot "
                                   f"{', '.join(map(str, sorted(policy.payment_reminder_days, reverse=True)))} kun oldin eslatadi.",
                              group="C", kind="payment_notice", ref=f"due:{enr.id}", student_id=student.id,
                              dedup_key=f"pay7:{key}", now=now, notify_now=True)
        for d in sorted(policy.payment_reminder_days):
            if due - timedelta(days=d) <= now < due:
                await notify(session, student, t("pay_reminder", student.lang, days=d,
                                                 due=fmt_local(due, student.tz), balance=max(bal, 0)),
                             dedup=f"payrem:{key}:{d}")
                break
        od = billing.overdue_days(enr, now)
        if od < 0:
            continue
        await notify(session, student, t("pay_overdue", student.lang, grace=policy.grace_days), dedup=f"overdue:{key}")
        await create_task(session, ctx, title=f"To'lov kechikdi: {student.full_name}",
                          body=f"Muddat {fmt_local(due, ctx.tz)}. Bot eslatdi — shaxsan bog'laning.",
                          group="C", kind="payment_followup", ref=f"due:{enr.id}", student_id=student.id,
                          dedup_key=f"duetask:{key}", now=now)
        if od >= policy.grace_days:
            await suspend(session, ctx, enr, now)
    # Bo'lib to'lash qoldig'i muddati
    for p in await session.scalars(select(Payment).where(Payment.installment_no == 2,
                                                         Payment.status.in_(("created", "awaiting")),
                                                         Payment.installment_due < now)):
        await create_task(session, ctx, title=f"Bo'lib to'lash qoldig'i muddati o'tdi: {p.student.full_name}",
                          body=f"{money(p.amount_cents)} — Axmadali ga xabar berildi.", group="D", kind="installment",
                          severity="red", assignee_role=Role.FINANCE, ref=f"pay:{p.id}", student_id=p.student_id,
                          dedup_key=f"inst:{p.id}")


async def suspend(session: AsyncSession, ctx: Ctx, enr: Enrollment, now: datetime | None = None) -> None:
    now = now or utcnow()
    if enr.status != "active":
        return
    enr.status = "suspended"
    await cancel_future_lessons(session, enr, "to'lov yo'q (to'xtatildi)", now)
    student = enr.student
    await set_student_status(session, student, StudentStatus.SUSPENDED)
    await notify(session, student, t("suspended", student.lang))
    if enr.teacher_id:
        await notify(session, await session.get(User, enr.teacher_id),
                     f"⛔️ {esc(student.full_name)} bilan darslar to'lov yo'qligi sababli to'xtatildi.")
    await create_task(session, ctx, title=f"Darslar to'xtatildi: {student.full_name}", group="D", kind="suspended",
                      severity="red", ref=f"due:{enr.id}", student_id=student.id, dedup_key=f"susp:{enr.id}:{now:%Y%m%d}",
                      now=now)
    await audit(session, None, "enrollment.suspend", "enrollment", enr.id)
