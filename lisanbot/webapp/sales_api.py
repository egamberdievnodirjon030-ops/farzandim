"""Sotuv voronkasi API: lidni olish, aloqa urinishlari, topshirish va bosqichni orqaga qaytarish."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from ..models import ContactAttempt, Role, User
from ..services import sales
from ..services.perms import can, own_leads

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


def _err(status: int, msg: str):
    from .api import ApiError

    return ApiError(status, msg)


async def _lead(session, user, request) -> User:
    from .api import _int

    st = await session.get(User, _int(request.match_info["id"], "id"))
    if st is None or st.role != Role.STUDENT:
        raise _err(404, "Lid topilmadi")
    if own_leads(user) and st.sales_id not in (None, user.id):
        raise _err(403, "Bu lid boshqa menejerda")
    return st


def _iso(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


async def _call(fn, *a, **kw):
    try:
        return await fn(*a, **kw)
    except PermissionError as e:
        raise _err(403, str(e)) from None


async def claim(session, ctx, user, request, body):
    st = await _lead(session, user, request)
    await _call(sales.claim, session, ctx, user, st)
    return {"ok": True, "sales_id": st.sales_id}


async def attempt(session, ctx, user, request, body):
    st = await _lead(session, user, request)
    fu = None
    if body.get("followup_at"):
        try:
            fu = datetime.fromisoformat(str(body["followup_at"]).replace("Z", "")).replace(tzinfo=None)
        except ValueError:
            raise _err(400, "Sana noto'g'ri") from None
    await _call(sales.log_attempt, session, ctx, user, st, str(body.get("outcome", "")), body.get("note"), fu)
    return {"ok": True, "status": st.status}


async def attempts(session, ctx, user, request, body):
    st = await _lead(session, user, request)
    rows = await session.scalars(select(ContactAttempt).where(ContactAttempt.student_id == st.id)
                                 .order_by(ContactAttempt.at.desc()).limit(50))
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.role != Role.STUDENT))}
    return {"attempts": [{"outcome": a.outcome, "label": sales.OUTCOMES.get(a.outcome, a.outcome), "note": a.note,
                          "at": _iso(a.at), "by": names.get(a.user_id, "?"), "followup_at": _iso(a.followup_at)}
                         for a in rows]}


async def transfer(session, ctx, user, request, body):
    from .api import _int

    st = await _lead(session, user, request)
    new = await session.get(User, _int(body.get("sales_id"), "sales_id"))
    if new is None:
        raise _err(404, "Menejer topilmadi")
    await _call(sales.transfer, session, ctx, user, st, new, str(body.get("reason") or ""))
    return {"ok": True}


async def rollback(session, ctx, user, request, body):
    st = await _lead(session, user, request)
    to = await _call(sales.rollback, session, ctx, user, st, str(body.get("reason") or ""))
    return {"ok": True, "status": to}


async def meta(session, ctx, user, request, body):
    from ..services.core import get_policy

    policy = await get_policy(session)
    team = await session.scalars(select(User).where(User.role == Role.SALES, User.is_active.is_(True))
                                 .order_by(User.full_name))
    return {"sources": policy.lead_sources, "levels": LEVELS, "outcomes": sales.OUTCOMES,
            "sales": [{"id": u.id, "name": u.full_name, "shift": u.shift} for u in team],
            "can_manage": can(user, "leads.transfer")}


def register(add) -> None:
    add("GET", "leads/meta", meta, ("sales.attempt", "sales.trial", "sales.enroll", "leads.transfer"))
    add("POST", "students/{id}/claim", claim, "sales.attempt")
    add("POST", "students/{id}/attempt", attempt, "sales.attempt")
    add("GET", "students/{id}/attempts", attempts, ("sales.attempt", Role.DEVELOPER))
    add("POST", "students/{id}/transfer", transfer, "leads.transfer")
    add("POST", "students/{id}/rollback", rollback, "leads.transfer")
