"""Kunlik reja, qizil/sariq xabarlar va SLA nazorati."""
from __future__ import annotations

from lisanbot.textutil import esc

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..bot.keyboards import task_kb
from ..domain.policy import Policy
from ..domain.rules import task_points
from ..domain.timeutil import business_deadline, fmt_local, is_on_shift, parse_shifts, utcnow, work_date
from ..models import Role, Task, User
from .core import Ctx, enqueue, get_policy, notify, notify_roles, users_with_role
from .perms import can, task_kinds

SEVERITY_ICON = {"red": "🔴", "yellow": "🟡", "info": "🔵"}


def _sla_key(group: str, severity: str, kind: str) -> str:
    if group == "D":
        if kind == "makeup":
            return "D_makeup"
        if kind in ("reschedule", "noshow_reschedule"):
            return "D_reschedule"
        return "D_red" if severity == "red" else "D_yellow"
    return group


async def _deadline(session: AsyncSession, ctx: Ctx, now: datetime, minutes: int,
                    assignee: User | None, role: str | None) -> datetime:
    """SLA soati mas'ul smenasida yuradi. Rol bo'yicha — eng tez javob bera oladigan xodim."""
    if minutes <= 0:
        return now
    people = [assignee] if assignee else (await users_with_role(session, role) if role else [])
    if not people:
        return now + timedelta(minutes=minutes)
    return min(business_deadline(now, minutes, parse_shifts(p.shift), ctx.tz) for p in people)


async def create_task(
    session: AsyncSession,
    ctx: Ctx,
    *,
    title: str,
    group: str,
    kind: str,
    severity: str = "info",
    assignee_role: str | None = Role.ADMIN,
    assignee: User | None = None,
    student_id: int | None = None,
    ref: str | None = None,
    dedup_key: str | None = None,
    body: str | None = None,
    due_at: datetime | None = None,
    sla_minutes: int | None = None,
    weight: int | None = None,
    created_by: User | None = None,
    source: str = "auto",
    now: datetime | None = None,
    notify_now: bool = True,
) -> Task | None:
    """Vazifa yaratadi va mas'ulga darhol xabar beradi. ``dedup_key`` bor bo'lsa takrorlanmaydi."""
    if dedup_key:
        existing = await session.scalar(select(Task).where(Task.dedup_key == dedup_key))
        if existing:
            return None
    now = now or utcnow()
    policy = await get_policy(session)
    if due_at is None:
        minutes = sla_minutes if sla_minutes is not None else policy.sla_minutes.get(_sla_key(group, severity, kind))
        if minutes is not None:
            due_at = await _deadline(session, ctx, now, minutes, assignee, assignee_role)
    if weight is None:
        weight = policy.task_weights.get("payment" if kind == "payment_confirm" else group, 1)
    task = Task(
        title=title[:300], body=body, group=group, kind=kind, severity=severity,
        assignee_role=None if assignee else assignee_role, assignee_id=assignee.id if assignee else None,
        student_id=student_id, ref=ref, dedup_key=dedup_key, weight=weight,
        work_date=work_date(now, ctx.tz, int(policy.report_time.split(":")[0])),
        created_at=now, due_at=due_at, source=source, created_by_id=created_by.id if created_by else None,
    )
    session.add(task)
    await session.flush()
    if notify_now:
        await announce_task(session, ctx, task, policy)
    return task


def task_text(task: Task, tz: str) -> str:
    icon = SEVERITY_ICON.get(task.severity, "🔵")
    due = f"\n⏱ Muddat: {fmt_local(task.due_at, tz)}" if task.due_at else ""
    body = f"\n{esc(task.body)}" if task.body else ""
    return f"{icon} <b>[{task.group}] {esc(task.title)}</b>{body}{due}\n#vazifa{task.id}"


async def announce_task(session: AsyncSession, ctx: Ctx, task: Task, policy: Policy | None = None) -> None:
    text = task_text(task, ctx.tz)
    kb = task_kb(task.id, ackable=task.severity in ("red", "yellow"))
    dedup = f"task:{task.id}"
    if task.assignee_id:
        await notify(session, await session.get(User, task.assignee_id), text, markup=kb, dedup=dedup)
    elif task.assignee_role:
        # Smenadagi xodimlarga; hech kim smenada bo'lmasa — hammasiga
        people = await users_with_role(session, task.assignee_role)
        now = utcnow()
        on = [p for p in people if is_on_shift(now, parse_shifts(p.shift), ctx.tz)] or people
        for p in on:
            await notify(session, p, text, markup=kb, dedup=dedup)
    if task.severity == "red":
        # Spec: qizil — administrator, Axmadali va Umida ga darhol
        await notify_roles(session, [Role.OWNER, Role.FINANCE], text, dedup=dedup + ":red")
    if task.severity in ("red", "yellow") and ctx.config.alerts_chat_id:
        await enqueue(session, ctx.config.alerts_chat_id, text, dedup=dedup + ":chat")


async def ack_task(session: AsyncSession, task: Task, user: User, now: datetime | None = None) -> None:
    if task.ack_at is None:
        task.ack_at = now or utcnow()
        task.ack_by_id = user.id


async def complete_task(session: AsyncSession, task: Task, user: User, comment: str | None = None,
                        now: datetime | None = None) -> bool:
    if task.status != "open":
        return False
    now = now or utcnow()
    task.status = "done"
    task.done_at = now
    task.done_by_id = user.id
    task.comment = comment
    if task.ack_at is None:  # "Bajarildi" ham reaksiya hisoblanadi
        task.ack_at = now
        task.ack_by_id = user.id
    return True


async def close_by_ref(session: AsyncSession, ref: str, user: User | None, comment: str | None = None,
                       kinds: tuple[str, ...] | None = None) -> int:
    """Hodisa o'zi hal bo'lganda (masalan, to'lov tasdiqlandi) tegishli vazifalarni yopish."""
    q = select(Task).where(Task.ref == ref, Task.status == "open")
    if kinds:
        q = q.where(Task.kind.in_(kinds))
    n = 0
    for task in await session.scalars(q):
        task.status = "done"
        task.done_at = utcnow()
        task.done_by_id = user.id if user else None
        task.comment = comment
        if task.ack_at is None:
            task.ack_at = task.done_at
        n += 1
    return n


async def check_breaches(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    """Muddat o'tsa — mas'ulga va Umida ga xabar (14-bo'lim)."""
    now = now or utcnow()
    tasks = await session.scalars(
        select(Task).where(Task.status == "open", Task.due_at.is_not(None), Task.due_at < now,
                           Task.breach_notified.is_(False))
    )
    n = 0
    for task in tasks:
        task.breach_notified = True
        late = int((now - task.due_at).total_seconds() // 60)
        text = f"⏰ <b>SLA buzildi</b> ({late} daq. kechikdi)\n" + task_text(task, ctx.tz)
        if task.assignee_id:
            await notify(session, await session.get(User, task.assignee_id), text, dedup=f"breach:{task.id}")
        elif task.assignee_role:
            await notify_roles(session, [task.assignee_role], text, dedup=f"breach:{task.id}")
        await notify_roles(session, [Role.FINANCE], text, dedup=f"breach:{task.id}:fin")
        n += 1
    return n


async def open_tasks_for(session: AsyncSession, user: User, limit: int = 30) -> list[Task]:
    q = select(Task).where(Task.status == "open")
    if not can(user, "tasks.all"):
        q = q.where((Task.assignee_id == user.id) | (Task.assignee_role == user.role) | Task.kind.in_(task_kinds(user)))
    q = q.order_by(Task.due_at.is_(None), Task.due_at).limit(limit)
    return list(await session.scalars(q))


# ------------------------------------------------------------------ KPI
async def admin_kpi(session: AsyncSession, ctx: Ctx, period_start: datetime, period_end: datetime,
                    now: datetime | None = None) -> dict[int, dict]:
    """Har bir administrator uchun: yig'ilgan / mumkin bo'lgan ball (muddatida 1, kech 0.5, yo'q 0).

    Bajarilmagan vazifa muddati qaysi administrator smenasiga to'g'ri kelsa, unga yoziladi.
    """
    now = now or utcnow()
    admins = await users_with_role(session, Role.ADMIN)
    stats = {a.id: {"earned": 0.0, "possible": 0.0, "done": 0, "late": 0, "missed": 0} for a in admins}
    if not admins:
        return stats
    tasks = await session.scalars(
        select(Task).where(Task.created_at >= period_start, Task.created_at < period_end,
                           (Task.assignee_role == Role.ADMIN) | Task.assignee_id.in_(list(stats)),
                           Task.status != "cancelled")
    )
    for task in tasks:
        if task.status == "done" and task.done_by_id in stats:
            s = stats[task.done_by_id]
            pts = task_points(task.weight, task.done_at, task.due_at)
            s["earned"] += pts
            s["possible"] += task.weight
            s["done"] += 1
            if pts < task.weight:
                s["late"] += 1
        elif task.status == "open" and task.due_at and task.due_at < now:
            owners = [a for a in admins if task.assignee_id == a.id] or [
                a for a in admins if is_on_shift(task.due_at, parse_shifts(a.shift), ctx.tz)
            ] or admins
            for a in owners:
                stats[a.id]["possible"] += task.weight / len(owners)
                stats[a.id]["missed"] += 1
    return stats
