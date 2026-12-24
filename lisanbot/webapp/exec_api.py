"""Rahbar dashboardi: 5 ta ko'rsatkich, reja va KPI shartlari (services/exec_dash.py)."""
from __future__ import annotations

from ..services import exec_dash as X
from .growth_api import _call


def _period(raw, tz: str) -> str:
    from .admin_api import _period as p

    return p(raw, tz)


async def view(session, ctx, user, request, body):
    from ..services.perms import can

    out = await _call(X.build, session, ctx, _period(request.query.get("period"), ctx.tz))
    return {**out, "can_edit": can(user, "exec.edit")}


async def _saved(session, ctx, body):
    await session.flush()
    return await X.build(session, ctx, _period(body.get("period"), ctx.tz)) | {"can_edit": True}


async def plan(session, ctx, user, request, body):
    """Reja: Sotuv (sotuvchi × kanal), Moliya (tushum, xarajat) yoki Ta'lim."""
    await _call(X.save_plan, session, user, str(body.get("section") or ""), _period(body.get("period"), ctx.tz), body)
    return await _saved(session, ctx, body)


async def weeks(session, ctx, user, request, body):
    await _call(X.save_weeks, session, user, body)
    return await _saved(session, ctx, body)


async def parts(session, ctx, user, request, body):
    await _call(X.save_parts, session, user, body)
    return await _saved(session, ctx, body)


async def kpi(session, ctx, user, request, body):
    await _call(X.save_kpi, session, user, _period(body.get("period"), ctx.tz), body)
    return await _saved(session, ctx, body)


async def rules(session, ctx, user, request, body):
    await _call(X.save_rules, session, user, body)
    return await _saved(session, ctx, body)


def register(add) -> None:
    add("GET", "exec", view, "exec.view")
    add("POST", "exec/plan", plan, "exec.edit")
    add("POST", "exec/weeks", weeks, "exec.edit")
    add("POST", "exec/parts", parts, "exec.edit")
    add("POST", "exec/kpi", kpi, "exec.edit")
    add("POST", "exec/rules", rules, "exec.edit")
