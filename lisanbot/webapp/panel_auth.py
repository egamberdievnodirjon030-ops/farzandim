"""Kompyuter paneliga kirish (Telegram tashqarisida).

Oqim (QR): brauzer kod oladi → QR / t.me/<bot>?start=login_<kod> → foydalanuvchi botda «Kirish» ni bosadi →
brauzer (faqat o'zi biladigan ``secret`` bilan) so'rab turadi → tasdiqlangach HttpOnly cookie oladi.
Oqim (havola): botda /panel → bir martalik havola → brauzer cookie oladi.

Cookie bilan keladigan API so'rovlari ``X-Lisan-Panel: 1`` sarlavhasini talab qiladi (CSRF himoyasi).
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from aiohttp import web
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import LoginCode, User, WebSession

COOKIE = "lisan_s"
PANEL_HEADER = "X-Lisan-Panel"
SESSION_DAYS = 7
QR_TTL_MIN = 5
LINK_TTL_MIN = 10


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _client(request: web.Request | None) -> tuple[str | None, str | None]:
    if request is None:
        return None, None
    ip = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()[:64] or None
    return ip, (request.headers.get("User-Agent") or "")[:200] or None


async def new_code(session: AsyncSession, *, user: User | None = None, approved: bool = False,
                   ttl_min: int = QR_TTL_MIN, request: web.Request | None = None) -> tuple[LoginCode, str]:
    """Yangi kod. Qaytaradi (kod, secret) — secret faqat bir marta, so'ragan tomonga beriladi."""
    secret = secrets.token_urlsafe(24)
    ip, ua = _client(request)
    now = utcnow()
    row = LoginCode(code=secrets.token_urlsafe(18)[:24], secret_hash=_hash(secret), user_id=user.id if user else None,
                    created_at=now, expires_at=now + timedelta(minutes=ttl_min),
                    approved_at=now if approved else None, ip=ip, user_agent=ua)
    session.add(row)
    await session.flush()
    return row, secret


async def find_code(session: AsyncSession, code: str) -> LoginCode | None:
    return await session.scalar(select(LoginCode).where(LoginCode.code == code))


async def approve(session: AsyncSession, row: LoginCode, user: User) -> bool:
    now = utcnow()
    if row.used_at or row.expires_at < now:
        return False
    row.user_id, row.approved_at = user.id, now
    return True


async def exchange(session: AsyncSession, code: str, secret: str,
                   request: web.Request | None = None) -> tuple[str, WebSession | None, str | None]:
    """Kodni sessiyaga almashtirish. Qaytaradi (holat, sessiya, cookie qiymati)."""
    row = await find_code(session, code)
    now = utcnow()
    if row is None or not hmac.compare_digest(row.secret_hash, _hash(secret or "")):
        return "invalid", None, None
    if row.used_at:
        return "used", None, None
    if row.expires_at < now:
        return "expired", None, None
    if not row.approved_at or not row.user_id:
        return "pending", None, None
    user = await session.get(User, row.user_id)
    if user is None or not user.is_active or not user.tg_id:
        return "invalid", None, None
    row.used_at = now
    token = secrets.token_urlsafe(32)
    ip, ua = _client(request)
    ws = WebSession(user_id=user.id, secret_hash=_hash(token), tg_id=user.tg_id, created_at=now,
                    expires_at=now + timedelta(days=SESSION_DAYS), ip=ip, user_agent=ua, last_seen_at=now)
    session.add(ws)
    await session.flush()
    return "ok", ws, f"{ws.id}.{token}"


async def user_from_cookie(session: AsyncSession, value: str | None) -> User | None:
    if not value or "." not in value:
        return None
    sid, token = value.split(".", 1)
    if not sid.isdigit():
        return None
    ws = await session.get(WebSession, int(sid))
    now = utcnow()
    if ws is None or ws.revoked_at or ws.expires_at < now or not hmac.compare_digest(ws.secret_hash, _hash(token)):
        return None
    user = await session.get(User, ws.user_id)
    if user is None or not user.is_active or user.tg_id != ws.tg_id:
        return None
    if ws.last_seen_at is None or now - ws.last_seen_at > timedelta(minutes=10):
        ws.last_seen_at = now
    return user


async def revoke(session: AsyncSession, value: str | None) -> None:
    if value and "." in value and value.split(".", 1)[0].isdigit():
        ws = await session.get(WebSession, int(value.split(".", 1)[0]))
        if ws and hmac.compare_digest(ws.secret_hash, _hash(value.split(".", 1)[1])):
            ws.revoked_at = utcnow()


def set_cookie(resp: web.StreamResponse, value: str, secure: bool) -> None:
    resp.set_cookie(COOKIE, value, max_age=SESSION_DAYS * 86400, httponly=True, secure=secure,
                    samesite="Lax", path="/")


def clear_cookie(resp: web.StreamResponse) -> None:
    resp.del_cookie(COOKIE, path="/")


async def cleanup(session: AsyncSession, ctx=None, now: datetime | None = None) -> None:
    now = now or utcnow()
    await session.execute(delete(LoginCode).where(LoginCode.expires_at < now - timedelta(days=1)))
    await session.execute(delete(WebSession).where(WebSession.expires_at < now - timedelta(days=1)))
