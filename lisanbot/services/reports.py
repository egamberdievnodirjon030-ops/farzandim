"""Hisobotlar: kunlik reja (10-bo'lim), moliya (12), oylik/payroll (5, 13, 17), retention, eksport."""
from __future__ import annotations

from lisanbot.textutil import esc

import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import pricing, rules
from ..domain.pricing import money
from ..domain.timeutil import local_to_utc, month_key, utcnow
from ..models import (
    CoinEntry, Enrollment, Lesson, Payment, Payout, Role, StatusChange, StudentStatus, Task, Ticket, User,
)
from . import coins
from .core import Ctx, audit, get_policy, get_setting, users_with_role
from .tasks import admin_kpi


def counted(p: Payment) -> bool:
    """Tushumga kiradimi: Stripe — darhol; Zelle va so'm — Axmadali tekshirgach."""
    return p.status == "confirmed" and (p.method not in ("zelle", "uzs") or p.audited_at is not None)


def period_bounds(period: str, tz: str) -> tuple[datetime, datetime]:
    y, m = map(int, period.split("-"))
    start = local_to_utc(date(y, m, 1), time(0, 0), tz)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return start, local_to_utc(date(ny, nm, 1), time(0, 0), tz)


def prev_period(period: str) -> str:
    y, m = map(int, period.split("-"))
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


# ================================================================ kunlik hisobot
async def daily_report(session: AsyncSession, ctx: Ctx, wd: date) -> str:
    tasks = list(await session.scalars(select(Task).where(Task.work_date == wd, Task.status != "cancelled")))
    total = len(tasks)
    done = [x for x in tasks if x.status == "done"]
    on_time = [x for x in done if x.due_at is None or x.done_at <= x.due_at]
    pct = round(100 * len(done) / total) if total else 100
    policy = await get_policy(session)
    rh = int(policy.report_time.split(":")[0])
    start = local_to_utc(wd, time(rh, 0), ctx.tz)
    end = start + timedelta(days=1)
    lstat = dict((await session.execute(
        select(Lesson.status, func.count(Lesson.id)).where(Lesson.starts_at >= start, Lesson.starts_at < end)
        .group_by(Lesson.status))).all())
    day_pays = list(await session.scalars(select(Payment).where(
        Payment.confirmed_at >= start, Payment.confirmed_at < end, Payment.status == "confirmed")))
    pays = len(day_pays)
    pay_sum = sum(p.amount_cents for p in day_pays if counted(p))
    held = sum(p.amount_cents for p in day_pays if not counted(p))
    from .sales import crm_stats

    crm = await crm_stats(session, start, end)
    tickets = list(await session.scalars(select(Ticket).where(Ticket.opened_at >= start, Ticket.opened_at < end)))
    resp = [(x.first_response_at - x.opened_at).total_seconds() / 60 for x in tickets if x.first_response_at]
    red = sum(1 for x in tasks if x.severity == "red")
    lines = [
        f"📊 <b>Kunlik hisobot — {wd:%d.%m.%Y}</b>",
        f"Reja: <b>{pct}%</b> yopildi ({len(done)}/{total}), muddatida: {len(on_time)}",
        f"Darslar: ✅ {lstat.get('done', 0)} · 🚫 o'quvchi kelmadi {lstat.get('no_show_student', 0)} · "
        f"🙋 o'qituvchi kelmadi {lstat.get('no_show_teacher', 0)} · ❌ bekor {lstat.get('cancelled', 0)}",
        f"To'lovlar: {pays} ta tasdiqlandi, jami <b>{money(pay_sum)}</b>"
        + (f" (+{money(held)} Zelle/so'm — Axmadali tekshiruvida)" if held else "") + f" · Qizil xabarlar: {red}",
        f"CRM: yangi lid {crm['new_leads']} (botdan {crm['self_registered']}) · aloqa urinishi {crm['attempts']} "
        f"(gaplashildi {crm['reached']}) · sinov {crm['trials']} · birinchi to'lov {crm['first_payments']} · "
        f"muddat buzilishi {crm['sla_breaches']}",
        f"Murojaatlar: {len(tickets)}" + (f", o'rtacha javob {sum(resp) / len(resp):.0f} daq." if resp else ""),
    ]
    for row in crm["by_sales"]:
        lines.append(f"  • {esc(row['name'])}: urinish {row['attempts']}, gaplashildi {row['reached']}, "
                     f"to'lov {row['paid']}")
    if done:
        lines.append("\n<b>Bajarilganlar:</b>")
        for x in done[:25]:
            c = f" — {esc(x.comment[:80])}" if x.comment else ""
            late = "" if x in on_time else " ⏰"
            lines.append(f"• [{x.group}] {esc(x.title[:80])}{c}{late}")
    missed = [x for x in tasks if x.status == "open"]
    if missed:
        lines.append("\n<b>Ochiq qolganlar:</b>")
        for x in missed[:15]:
            lines.append(f"• [{x.group}] {esc(x.title[:80])}")
    return "\n".join(lines)


async def create_daily_plan(session: AsyncSession, ctx: Ctx, wd: date, now: datetime | None = None) -> int:
    """16:00 da kunlik rejani bot o'zi tuzadi (10-bo'lim)."""
    from .tasks import create_task

    now = now or utcnow()
    policy = await get_policy(session)
    rh, rm = map(int, policy.report_time.split(":"))
    day_end = local_to_utc(wd + timedelta(days=1), time(rh, rm), ctx.tz) - timedelta(minutes=policy.day_end_tasks_before_min)
    n = 0
    items = [
        ("Kechagi yozuvsiz darslarni tekshirish", "verify"),
        ("Qarzdorlar bilan ishlash", "debtors"),
        ("Xavfi yuqori o'quvchilarni ko'rib chiqish", "risk_review"),
    ]
    for title, kind in items:
        t = await create_task(session, ctx, title=title, group="E", kind=kind, due_at=day_end,
                              dedup_key=f"plan:{wd}:{kind}", now=now, notify_now=False)
        n += bool(t)
    return n


# ================================================================ retention
async def active_set(session: AsyncSession, at: datetime) -> set[int]:
    """``at`` paytida ACTIVE yoki FROZEN holatda bo'lgan o'quvchilar."""
    sub = (select(StatusChange.student_id, func.max(StatusChange.id).label("mid"))
           .where(StatusChange.at <= at).group_by(StatusChange.student_id).subquery())
    rows = await session.execute(select(StatusChange.student_id, StatusChange.new)
                                 .join(sub, StatusChange.id == sub.c.mid))
    return {sid for sid, new in rows if new in StudentStatus.RETAINED}


async def kept_sets(session: AsyncSession, start: datetime, end: datetime, now: datetime | None = None) -> tuple[set[int], set[int]]:
    """Oy boshida va oxirida (oy tugamagan bo'lsa — hozir) faol yoki muzlatilgan o'quvchilar. Ta'lim hisobotidagi son shu bilan bir xil."""
    now = now or utcnow()
    begin = await active_set(session, start)
    if end <= now:
        return begin, await active_set(session, end)
    return begin, set(await session.scalars(select(User.id).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_(StudentStatus.RETAINED))))


async def retention(session: AsyncSession, ctx: Ctx, period: str) -> float | None:
    return rules.retention_pct(*await kept_sets(session, *period_bounds(period, ctx.tz)))


# ================================================================ moliya
async def finance_core(session: AsyncSession, ctx: Ctx, period: str) -> dict:
    """Oyning puli (sentda): tushum, xarajat moddalari, foyda. Bitta hisob — hamma ekran shundan foydalanadi."""
    policy = await get_policy(session)
    start, end = period_bounds(period, ctx.tz)
    all_pays = list(await session.scalars(select(Payment).where(Payment.status == "confirmed",
                                                                Payment.confirmed_at >= start, Payment.confirmed_at < end)))
    # Zelle va so'm — Axmadali tekshirgachgina tushum (Stripe darhol)
    pays = [p for p in all_pays if counted(p)]
    held = [p for p in all_pays if not counted(p)]
    gross = sum(p.amount_cents for p in pays)
    by_method: dict[str, int] = defaultdict(int)
    fees = 0
    for p in pays:
        by_method[p.method] += p.amount_cents
        if p.method == "stripe":
            fees += pricing.stripe_fee_cents(p.amount_cents, policy)
    marketing = gross * policy.marketing_pct // 100
    system = gross * policy.system_pct // 100
    rows = dict((await session.execute(
        select(CoinEntry.kind, func.coalesce(func.sum(CoinEntry.amount_cents), 0))
        .where(CoinEntry.period == period, CoinEntry.status != "cancelled").group_by(CoinEntry.kind))).all())
    teacher = sum(int(rows.get(k, 0)) for k in ("lesson", "no_show_pay", "late_fine", "cancel_fine", "no_show_fine"))
    bonuses = sum(int(rows.get(k, 0)) for k in ("renewal", "result", "sales"))
    admins = await users_with_role(session, Role.ADMIN)
    admin_cost = int(rows.get("admin_kpi", 0)) + int(rows.get("retention", 0)) or policy.admin_fixed_cents * len(admins)
    return {
        "period": period, "payments": len(pays), "gross": gross, "by_method": dict(by_method), "fees": fees,
        "marketing": marketing, "system": system, "teacher": teacher, "bonuses": bonuses, "admin": admin_cost,
        "profit": gross - fees - marketing - system - teacher - bonuses - admin_cost,
        "marketing_pct": policy.marketing_pct, "system_pct": policy.system_pct,
        "unaudited": sum(1 for p in all_pays if p.audited_at is None),
        "held": sum(p.amount_cents for p in held), "held_count": len(held),
    }


async def finance_numbers(session: AsyncSession, ctx: Ctx, period: str) -> dict:
    """Moliya ko'rsatkichlari (sentda) — bot matni ham, Mini App ham shundan foydalanadi."""
    policy = await get_policy(session)
    counts = dict((await session.execute(select(User.status, func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True)).group_by(User.status))).all())
    risk = dict((await session.execute(select(User.risk_level, func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_(StudentStatus.RETAINED + (StudentStatus.SUSPENDED,)))
        .group_by(User.risk_level))).all())
    return {
        **await finance_core(session, ctx, period),
        "students": {"active": counts.get("active", 0), "frozen": counts.get("frozen", 0),
                     "suspended": counts.get("suspended", 0),
                     "leads": sum(counts.get(x, 0) for x in StudentStatus.PIPELINE)},
        "risk": {"high": risk.get("high", 0), "medium": risk.get("medium", 0), "low": risk.get("low", 0)},
        "retention": await retention(session, ctx, period), "retention_threshold": policy.retention_threshold_pct,
    }


async def finance_dashboard(session: AsyncSession, ctx: Ctx, period: str) -> str:
    n = await finance_numbers(session, ctx, period)
    st, rk, ret = n["students"], n["risk"], n["retention"]
    return "\n".join([
        f"📊 <b>Moliya — {period}</b> (faqat Axmadali va Umida)",
        f"Tushum: <b>{money(n['gross'])}</b> ({n['payments']} to'lov) — "
        + ", ".join(f"{k}: {money(v)}" for k, v in n["by_method"].items()),
        f"Stripe komissiyasi (taxm.): {money(n['fees'])}",
        f"Marketing {n['marketing_pct']}%: {money(n['marketing'])} · Tizim {n['system_pct']}%: {money(n['system'])}",
        f"O'qituvchilar (darslar − jarimalar): {money(n['teacher'])}",
        f"Bonuslar (renewal/natija/sotuv): {money(n['bonuses'])} · Administrator: {money(n['admin'])}",
        f"<b>Taxminiy foyda: {money(n['profit'])}</b> ({(100 * n['profit'] / n['gross'] if n['gross'] else 0):.0f}%)",
        "",
        f"O'quvchilar: faol {st['active']}, freeze {st['frozen']}, to'xtatilgan {st['suspended']}, lid {st['leads']}",
        f"Xavf: 🔴 {rk['high']} · 🟡 {rk['medium']} · 🟢 {rk['low']}",
        f"Retention: {ret if ret is not None else '—'}% (chegara {n['retention_threshold']}%)",
        f"Axmadali tekshirmagan to'lovlar: {n['unaudited']}"
        + (f" (Zelle/so'm {money(n['held'])} — tekshiruvdan keyin tushumga qo'shiladi)" if n["held"] else ""),
    ])


# ================================================================ oylik (payroll)
async def close_period(session: AsyncSession, ctx: Ctx, period: str, actor: User | None = None) -> list[Payout]:
    """Oy yopilishi: administrator KPI + retention coinlari, so'ng hammaga Payout qoralamasi."""
    policy = await get_policy(session)
    start, end = period_bounds(period, ctx.tz)
    kpi = await admin_kpi(session, ctx, start, end)
    ret = await retention(session, ctx, period)
    for admin in await users_with_role(session, Role.ADMIN):
        s = kpi.get(admin.id, {"earned": 0, "possible": 0})
        amount = rules.admin_payout_cents(s["earned"], s["possible"], policy)
        await coins.add_coin(session, ctx, admin, amount, "admin_kpi", f"kpi:{period}", status="confirmed",
                             when=start, note=f"{s['earned']:.1f}/{s['possible']:.1f} ball", silent=True)
        if ret is not None and ret >= policy.retention_threshold_pct:
            await coins.add_coin(session, ctx, admin, policy.retention_bonus_cents, "retention", f"ret:{period}",
                                 status="confirmed", when=start, note=f"retention {ret}%", silent=True)
    totals = await session.execute(
        select(CoinEntry.user_id, CoinEntry.status, func.sum(CoinEntry.amount_cents))
        .where(CoinEntry.period == period, CoinEntry.status != "cancelled")
        .group_by(CoinEntry.user_id, CoinEntry.status))
    agg: dict[int, dict[str, int]] = defaultdict(lambda: {"confirmed": 0, "pending": 0})
    for uid, st, s in totals:
        agg[uid][st] = int(s or 0)
    out = []
    for uid, d in agg.items():
        po = await session.scalar(select(Payout).where(Payout.user_id == uid, Payout.period == period))
        if po is None:
            po = Payout(user_id=uid, period=period, amount_cents=0, status="draft")
            session.add(po)
        if po.status != "draft":
            out.append(po)
            continue
        po.amount_cents = max(d["confirmed"], 0)
        po.details = {"confirmed": d["confirmed"], "pending": d["pending"]}
        out.append(po)
    await session.flush()
    await audit(session, actor, "payroll.close", "payout", None, {"period": period, "n": len(out)})
    return out


async def payroll_text(session: AsyncSession, ctx: Ctx, period: str) -> str:
    rows = list(await session.scalars(select(Payout).where(Payout.period == period).order_by(Payout.id)))
    if not rows:
        return f"{period}: oylik qoralamasi yo'q. /payroll_close {period}"
    lines = [f"🧾 <b>Oyliklar — {period}</b> (to'lov sanasi: keyingi oyning {(await get_policy(session)).payout_day}-sanasi)"]
    total = 0
    for po in rows:
        pend = (po.details or {}).get("pending", 0)
        warn = f" ⚠️ kutilmoqda {pend / 100:g}" if pend else ""
        icon = {"draft": "📝", "approved": "✅", "paid": "💸"}.get(po.status, "")
        lines.append(f"{icon} {esc(po.user.full_name)} ({po.user.role}): {money(po.amount_cents)}{warn}")
        total += po.amount_cents
    lines.append(f"\nJami: <b>{money(total)}</b>")
    return "\n".join(lines)


async def coins_summary(session: AsyncSession, ctx: Ctx, user: User, period: str | None = None) -> dict:
    """Kassa ma'lumotlari (sentda): tasdiqlangan, kutilmoqda, maqsad, KPI, oxirgi amallar."""
    period = period or month_key(utcnow(), ctx.tz)
    policy = await get_policy(session)
    conf, pend = await coins.balance(session, user.id, period)
    target = None
    if user.role == Role.TEACHER:
        enrs = list(await session.scalars(select(Enrollment).where(Enrollment.teacher_id == user.id,
                                                                   Enrollment.status == "active")))
        target = sum(e.days_per_week * policy.weeks_per_package * e.teacher_rate_cents for e in enrs) or None
    elif user.role == Role.SALES:
        target = await get_setting(session, f"sales_target:{user.id}:{period}")
        target = int(target) if target else None
    elif user.role == Role.ADMIN:
        target = policy.admin_fixed_cents + policy.retention_bonus_cents
    kpi = None
    if user.role == Role.ADMIN:
        start, end = period_bounds(period, ctx.tz)
        s = (await admin_kpi(session, ctx, start, end)).get(user.id)
        if s:
            kpi = {**s, "estimate": rules.admin_payout_cents(s["earned"], s["possible"], policy)}
    entries = [{"id": e.id, "amount": e.amount_cents, "kind": e.kind,
                "label": coins.KIND_LABEL.get(e.kind, e.kind), "status": e.status,
                "at": e.created_at.isoformat() + "Z"}
               for e in reversed((await coins.entries(session, user.id, period))[-30:])]
    return {"period": period, "confirmed": conf, "pending": pend, "target": target, "kpi": kpi, "entries": entries}


async def coins_text(session: AsyncSession, ctx: Ctx, user: User, period: str | None = None) -> str:
    d = await coins_summary(session, ctx, user, period)
    conf, pend, target = d["confirmed"], d["pending"], d["target"]
    bar = ""
    if target:
        pct = min(100, round(100 * (conf + pend) / target)) if target > 0 else 0
        filled = pct // 10
        bar = f"\nMaqsad: {target / 100:g} coin  [{'▰' * filled}{'▱' * (10 - filled)}] {pct}%"
    lines = [f"💰 <b>Kassa — {d['period']}</b>", f"✅ Tasdiqlangan: <b>{conf / 100:g}</b> coin",
             f"⏳ Kutilmoqda: {pend / 100:g} coin{bar}"]
    if d["kpi"]:
        s = d["kpi"]
        lines.append(f"KPI: {s['earned']:.1f}/{s['possible']:.1f} ball → taxminan {s['estimate'] / 100:g} coin "
                     f"(muddatida {s['done'] - s['late']}, kech {s['late']}, bajarilmagan {s['missed']})")
    recent = d["entries"][:8]
    if recent:
        lines.append("\nOxirgi amallar:")
        for e in reversed(recent):
            lines.append(f"• {pricing.coins(e['amount'])} — {e['label']}{' ⏳' if e['status'] == 'pending' else ''}")
    return "\n".join(lines)


# ================================================================ eksport (Google Sheets uchun nusxa)
async def export_xlsx(session: AsyncSession, ctx: Ctx, period: str, finance: bool) -> bytes:
    from openpyxl import Workbook

    start, end = period_bounds(period, ctx.tz)
    wb = Workbook()
    ws = wb.active
    ws.title = "Students"
    ws.append(["id", "name", "status", "risk", "course", "level", "state", "tz", "sales_id"])
    for u in await session.scalars(select(User).where(User.role == Role.STUDENT)):
        ws.append([u.id, u.full_name, u.status, u.risk_level, u.course.code if u.course else None, u.level,
                   u.state, u.tz, u.sales_id])
    ws = wb.create_sheet("Lessons")
    ws.append(["id", "student_id", "teacher_id", "kind", "starts_at_utc", "status", "charged", "late_min",
               "recording", "teacher_pay"])
    for les in await session.scalars(select(Lesson).where(Lesson.starts_at >= start, Lesson.starts_at < end)):
        ws.append([les.id, les.student_id, les.teacher_id, les.kind, les.starts_at, les.status, les.charged,
                   les.late_min, les.recording, les.teacher_pay_cents / 100])
    if finance:
        ws = wb.create_sheet("Payments")
        ws.append(["id", "student_id", "method", "amount_usd", "uzs", "discount_pct", "kind", "lessons", "status",
                   "confirmed_at_utc", "audited"])
        for p in await session.scalars(select(Payment).where(Payment.created_at >= start, Payment.created_at < end)):
            ws.append([p.id, p.student_id, p.method, p.amount_cents / 100, p.amount_uzs, p.discount_pct,
                       p.discount_kind, p.lessons, p.status, p.confirmed_at, bool(p.audited_at)])
        ws = wb.create_sheet("Coins")
        ws.append(["user_id", "kind", "amount", "status", "ref", "created_at_utc"])
        for e in await session.scalars(select(CoinEntry).where(CoinEntry.period == period)):
            ws.append([e.user_id, e.kind, e.amount_cents / 100, e.status, e.ref, e.created_at])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
