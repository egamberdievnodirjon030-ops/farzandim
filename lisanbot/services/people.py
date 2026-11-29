"""Odamlar: taklif havolalari, rollar, o'qituvchi stavkasi."""
from __future__ import annotations

from lisanbot.textutil import esc

import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import rules
from ..domain.timeutil import utcnow
from ..models import Enrollment, Invite, Lesson, Role, StudentStatus, User
from .core import Ctx, audit, get_policy

INVITE_TTL_DAYS = 14


async def create_person(session: AsyncSession, role: str, full_name: str, actor: User | None, **fields) -> tuple[User, Invite]:
    user = User(role=role, full_name=full_name.strip()[:200], **fields)
    if role == Role.STUDENT:
        user.status = user.status or StudentStatus.LEAD
    if role == Role.TEACHER:
        user.hired_at = user.hired_at or utcnow()
    session.add(user)
    await session.flush()
    inv = await new_invite(session, user, actor)
    await audit(session, actor, "user.create", "user", user.id, {"role": role})
    return user, inv


async def new_invite(session: AsyncSession, user: User, actor: User | None) -> Invite:
    inv = Invite(token=secrets.token_urlsafe(12)[:16], user_id=user.id, created_by_id=actor.id if actor else None,
                 expires_at=utcnow() + timedelta(days=INVITE_TTL_DAYS))
    session.add(inv)
    await session.flush()
    return inv


def invite_link(ctx: Ctx, inv: Invite) -> str:
    return f"https://t.me/{ctx.bot_username}?start=i_{inv.token}"


async def redeem_invite(session: AsyncSession, token: str, tg_id: int, tg_username: str | None,
                        now: datetime | None = None) -> User | None:
    now = now or utcnow()
    inv = await session.scalar(select(Invite).where(Invite.token == token))
    if inv is None or inv.used_at is not None or inv.expires_at < now:
        return None
    other = await session.scalar(select(User).where(User.tg_id == tg_id))
    user = await session.get(User, inv.user_id)
    if other and other.id != user.id:
        return None  # bu Telegram akkaunt boshqa profilga bog'langan
    user.tg_id = tg_id
    if tg_username:
        user.tg_username = tg_username
    inv.used_at = now
    await audit(session, user, "invite.redeem", "user", user.id)
    return user


async def bootstrap(session: AsyncSession, ctx: Ctx, tg_id: int, name: str, username: str | None) -> User | None:
    """OWNER_TG_IDS / DEVELOPER_TG_IDS dagi odam birinchi /start da avtomatik profil oladi."""
    role = Role.OWNER if tg_id in ctx.config.owner_tg_ids else (
        Role.DEVELOPER if tg_id in ctx.config.developer_tg_ids else None)
    if role is None:
        return None
    user = User(tg_id=tg_id, role=role, full_name=name, tg_username=username, tz=ctx.tz)
    session.add(user)
    await session.flush()
    await audit(session, user, "user.bootstrap", "user", user.id, {"role": role})
    return user


async def by_tg(session: AsyncSession, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.tg_id == tg_id))


async def teacher_rate_for(session: AsyncSession, teacher: User) -> int:
    policy = await get_policy(session)
    prior = int(await session.scalar(select(func.count(Enrollment.id)).where(Enrollment.teacher_id == teacher.id)) or 0)
    done = int(await session.scalar(select(func.count(Lesson.id)).where(
        Lesson.teacher_id == teacher.id, Lesson.status == "done", Lesson.kind != "trial")) or 0)
    return rules.teacher_rate_cents(is_first_student=prior == 0, teacher_lessons_done=done, policy=policy)


async def search_students(session: AsyncSession, q: str, limit: int = 10, sales_id: int | None = None) -> list[User]:
    stmt = select(User).where(User.role == Role.STUDENT)
    if q.strip().isdigit():
        stmt = stmt.where(User.id == int(q))
    else:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), User.phone.ilike(like), User.tg_username.ilike(like)))
    if sales_id:
        stmt = stmt.where(User.sales_id == sales_id)
    return list(await session.scalars(stmt.order_by(User.id.desc()).limit(limit)))


async def teachers(session: AsyncSession) -> list[User]:
    return list(await session.scalars(select(User).where(User.role == Role.TEACHER, User.is_active.is_(True))
                                      .order_by(User.full_name)))


def student_card(student: User, viewer: User) -> str:
    """Huquqlar (3-bo'lim): telefon/Telegram — faqat administrator, menejerlar, Axmadali."""

    lines = [f"👤 <b>{esc(student.full_name)}</b> (#{student.id})",
             f"Holat: {student.status} · Xavf: {student.risk_level or '-'}",
             f"Kurs: {student.course.name if student.course else '-'} · Daraja: {student.level or '-'}",
             f"Maqsad: {esc(student.goal or '-')}",
             f"Shtat/zona: {student.state or '-'} / {student.tz}"]
    if viewer.role in Role.CONTACT_VIEWERS:
        lines.append(f"Kasbi: {esc(student.profession or '-')}")
        lines.append(f"📞 {esc(student.phone or '-')} · ✈️ @{student.tg_username or '-'}")
        if student.personal_discount_pct:
            lines.append(f"Shaxsiy chegirma: {student.personal_discount_pct}%")
    if student.risk_reasons:
        lines.append("⚠️ " + "; ".join(student.risk_reasons))
    return "\n".join(lines)
