"""Akkauntlar: ota-ona ro'yxatdan o'tadi (telefon + parol) va farzandlarini qo'shadi; xodimlarni administrator qo'shadi.

Sessiya — HttpOnly cookie (Lisan Academy ``panel_auth.py`` dan): ``<id>.<token>``, bazada faqat token xeshi turadi.
Ota-ona sessiyasida ``child_id`` — hozir qaysi farzand o'qiyapti («Kim o'qiydi?» ekrani).
"""
from __future__ import annotations

import hmac
import secrets
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import GRADES, Role, User, WebSession
from ..security import check_password, hash_password, normalize_phone, password_problem, token_hash
from ..timeutil import utcnow
from . import grading as G
from . import settings as SET
from .errors import AppError

SESSION_DAYS = 30
COOKIE = "fz_s"
AVATARS = ("lion", "panda", "fox", "tiger", "koala", "frog", "unicorn", "penguin", "owl", "rabbit", "cat", "dog")
TARGETS = {
    "prezident": "Prezident maktabi",
    "ixtisos": "Ixtisoslashtirilgan maktab",
    "ijod": "Ijod maktabi",
    "umumiy": "Bilimni mustahkamlash",
}


def _name(v) -> str:
    name = " ".join(G.clean_str(v, 120).split())
    if len(name) < 2:
        raise AppError("Ismni to'liq kiriting")
    return name


async def by_phone(session: AsyncSession, phone: str | None) -> User | None:
    p = normalize_phone(phone)
    return await session.scalar(select(User).where(User.phone == p)) if p else None


async def register_parent(session: AsyncSession, name: str, phone: str, password: str) -> User:
    p = normalize_phone(phone)
    if not p:
        raise AppError("Telefon raqamini to'g'ri kiriting, masalan: 90 123 45 67")
    if await by_phone(session, p):
        raise AppError("Bu raqam bilan akkaunt bor — «Kirish» ni bosing", 409)
    if problem := password_problem(password):
        raise AppError(problem)
    u = User(role=Role.PARENT, full_name=_name(name), phone=p, password_hash=hash_password(password))
    session.add(u)
    await session.flush()
    return u


async def login(session: AsyncSession, phone: str, password: str) -> User:
    u = await by_phone(session, phone)
    if u is None or not check_password(password or "", u.password_hash):
        raise AppError("Telefon raqami yoki parol noto'g'ri", 401, "login")
    if not u.is_active:
        raise AppError("Akkaunt o'chirilgan. Administrator bilan bog'laning", 403, "login")
    return u


async def change_password(session: AsyncSession, user: User, old: str, new: str) -> None:
    if not check_password(old or "", user.password_hash):
        raise AppError("Hozirgi parol noto'g'ri")
    if problem := password_problem(new):
        raise AppError(problem)
    user.password_hash = hash_password(new)
    await session.execute(delete(WebSession).where(WebSession.user_id == user.id))


# ---------------------------------------------------------------- sessiyalar
async def create_session(session: AsyncSession, user: User, ip: str | None = None, ua: str | None = None,
                         child_id: int | None = None) -> str:
    token = secrets.token_urlsafe(32)
    now = utcnow()
    ws = WebSession(user_id=user.id, child_id=child_id, secret_hash=token_hash(token), created_at=now,
                    expires_at=now + timedelta(days=SESSION_DAYS), ip=(ip or "")[:64] or None,
                    user_agent=(ua or "")[:200] or None, last_seen_at=now)
    session.add(ws)
    user.last_seen_at = now
    await session.flush()
    return f"{ws.id}.{token}"


async def from_cookie(session: AsyncSession, value: str | None) -> tuple[WebSession, User, User | None] | None:
    """Cookie → (sessiya, akkaunt, tanlangan farzand). Yaroqsiz bo'lsa — None."""
    if not value or "." not in value:
        return None
    sid, token = value.split(".", 1)
    if not sid.isdigit():
        return None
    ws = await session.get(WebSession, int(sid))
    now = utcnow()
    if ws is None or ws.revoked_at or ws.expires_at < now or not hmac.compare_digest(ws.secret_hash, token_hash(token)):
        return None
    user = await session.get(User, ws.user_id)
    if user is None or not user.is_active:
        return None
    child = None
    if ws.child_id:
        child = await session.get(User, ws.child_id)
        if child is None or not child.is_active or child.parent_id != user.id:
            ws.child_id, child = None, None
    stale = timedelta(minutes=10)  # har so'rovda yozmaslik uchun
    if ws.last_seen_at is None or now - ws.last_seen_at > stale:
        ws.last_seen_at = now
        user.last_seen_at = now
    if child is not None and (child.last_seen_at is None or now - child.last_seen_at > stale):
        child.last_seen_at = now
    return ws, user, child


async def revoke(session: AsyncSession, value: str | None) -> None:
    got = await from_cookie(session, value)
    if got:
        got[0].revoked_at = utcnow()


async def cleanup(session: AsyncSession) -> None:
    await session.execute(delete(WebSession).where(WebSession.expires_at < utcnow() - timedelta(days=1)))


# ---------------------------------------------------------------- farzandlar
def _grade(v) -> int:
    g = G.clamp_int(v, None, None, None)
    if g not in GRADES:
        raise AppError("Sinfni tanlang (2–6)")
    return g


async def children(session: AsyncSession, parent: User) -> list[User]:
    return list(await session.scalars(select(User).where(User.parent_id == parent.id, User.role == Role.STUDENT,
                                                         User.is_active.is_(True)).order_by(User.id)))


async def add_child(session: AsyncSession, parent: User, name: str, grade, avatar: str = "", target: str = "") -> User:
    if parent.role != Role.PARENT:
        raise AppError("Farzandni ota-ona akkaunti qo'shadi", 403)
    if len(await children(session, parent)) >= 6:
        raise AppError("Bitta akkauntga 6 tagacha farzand qo'shiladi")
    trial = int(await SET.get(session, "trial_days") or 0)
    child = User(role=Role.STUDENT, full_name=_name(name), parent_id=parent.id, grade=_grade(grade),
                 avatar=avatar if avatar in AVATARS else AVATARS[len(await children(session, parent)) % len(AVATARS)],
                 target=target if target in TARGETS else "prezident",
                 daily_goal=int(await SET.get(session, "daily_goal") or 50),
                 access_until=utcnow() + timedelta(days=trial) if trial else None)
    session.add(child)
    await session.flush()
    return child


async def update_child(session: AsyncSession, child: User, fields: dict) -> User:
    if "full_name" in fields:
        child.full_name = _name(fields["full_name"])
    if "grade" in fields:
        child.grade = _grade(fields["grade"])
    if fields.get("avatar") in AVATARS:
        child.avatar = fields["avatar"]
    if fields.get("target") in TARGETS:
        child.target = fields["target"]
    if "daily_goal" in fields:
        child.daily_goal = G.clamp_int(fields["daily_goal"], 10, 500, child.daily_goal)
    return child


async def own_child(session: AsyncSession, parent: User, cid) -> User:
    child = await session.get(User, G.clamp_int(cid, 1, None, 0) or 0)
    if child is None or child.parent_id != parent.id or child.role != Role.STUDENT or not child.is_active:
        raise AppError("Farzand topilmadi", 404)
    return child


# ---------------------------------------------------------------- xodimlar
async def create_staff(session: AsyncSession, role: str, name: str, phone: str, password: str) -> User:
    if role not in Role.STAFF:
        raise AppError("Rol noto'g'ri")
    p = normalize_phone(phone)
    if not p:
        raise AppError("Telefon raqami noto'g'ri")
    if await by_phone(session, p):
        raise AppError("Bu raqam bilan akkaunt bor", 409)
    if problem := password_problem(password):
        raise AppError(problem)
    u = User(role=role, full_name=_name(name), phone=p, password_hash=hash_password(password))
    session.add(u)
    await session.flush()
    return u


async def ensure_admin(session: AsyncSession, phone: str | None, password: str | None) -> User | None:
    """Ishga tushganda: ADMIN_PHONE/ADMIN_PASSWORD berilgan va bunday akkaunt bo'lmasa — administrator yaratiladi."""
    if not phone or not password:
        return None
    existing = await by_phone(session, phone)
    if existing is not None:
        return existing
    return await create_staff(session, Role.ADMIN, "Administrator", phone, password)


async def has_admin(session: AsyncSession) -> bool:
    return bool(await session.scalar(select(func.count()).select_from(User).where(User.role == Role.ADMIN)))
