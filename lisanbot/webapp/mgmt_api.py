"""Axmadali va Umida API: xabar matnlari, shikoyatlar, LTV va reklama hisoboti, yozishmalar jurnali, yangi kurs."""
from __future__ import annotations

from ..domain.timeutil import month_key, utcnow
from ..models import AdSpend, Role, User
from ..services import mgmt
from ..services.core import audit
from ..services.perms import can


def _err(status: int, msg: str, code: str = "error"):
    from .api import ApiError

    return ApiError(status, msg, code)


async def _call(fn, *a, **kw):
    try:
        return await fn(*a, **kw)
    except PermissionError as e:
        raise _err(403, str(e)) from None


def _cents(v, name: str = "Summa") -> int:
    try:
        cents = round(float(str(v).replace(",", ".").replace(" ", "")) * 100)
    except (TypeError, ValueError):
        raise _err(400, f"{name} noto'g'ri") from None
    if cents <= 0:
        raise _err(400, f"{name} 0 dan katta bo'lsin")
    return cents


# ================================================================ xabar matnlari
async def texts_get(session, ctx, user, request, body):
    q = (request.query.get("q") or "").strip().lower()
    rows = await mgmt.texts_list(session, user)
    if q:
        rows = [r for r in rows if q in r["key"].lower() or q in r["default"].lower() or q in (r["active"] or "").lower()]
    pending = sum(1 for r in rows if r["pending_id"])
    return {"items": rows, "pending": pending, "can_approve": can(user, "texts.approve")}


async def texts_post(session, ctx, user, request, body):
    status = await _call(mgmt.text_save, session, ctx, user, str(body.get("key") or ""), str(body.get("lang") or "uz"),
                         body.get("text"))
    return {"ok": True, "status": status,
            "message": "Saqlandi — darhol kuchga kirdi" if status == "active" else "Yuborildi — Axmadali tasdiqlaydi"}


async def text_decide(session, ctx, user, request, body):
    from .api import _int

    await _call(mgmt.text_decide, session, user, _int(request.match_info["id"], "id"), bool(body.get("approve")))
    return {"ok": True}


# ================================================================ shikoyatlar
async def complaint_post(session, ctx, user, request, body):
    c = await mgmt.complaint_create(session, ctx, user, str(body.get("text") or ""))
    return {"ok": True, "id": c.id}


async def complaints_get(session, ctx, user, request, body):
    status = request.query.get("status") or None
    return {"items": await mgmt.complaints_list(session, status if status in ("open", "resolved") else None)}


async def complaint_resolve(session, ctx, user, request, body):
    from .api import _int

    await mgmt.complaint_resolve(session, user, _int(request.match_info["id"], "id"), str(body.get("note") or ""))
    return {"ok": True}


# ================================================================ LTV va reklama hisoboti
async def ltv_get(session, ctx, user, request, body):
    return await mgmt.ltv(session, ctx)


async def ads_get(session, ctx, user, request, body):
    from .admin_api import _period

    return await mgmt.ad_report(session, ctx, _period(request.query.get("period"), ctx.tz))


async def ads_post(session, ctx, user, request, body):
    from .admin_api import _period

    period = _period(body.get("period") or month_key(utcnow(), ctx.tz), ctx.tz)
    a = await _call(mgmt.ad_spend_add, session, user, period, str(body.get("source") or ""),
                    _cents(body.get("usd"), "Xarajat"), body.get("note"), body.get("day"), body.get("part"))
    return {"ok": True, "id": a.id}


async def ads_delete(session, ctx, user, request, body):
    from .api import _int

    a = await session.get(AdSpend, _int(request.match_info["id"], "id"))
    if a is None:
        raise _err(404, "Topilmadi")
    if a.auto_key:
        raise _err(400, "Bu xarajat Meta reklama kabinetidan avtomatik olingan — o'chirib bo'lmaydi (har soatda yangilanadi)")
    await audit(session, user, "adspend.delete", "adspend", a.id, {"period": a.period, "amount": a.amount_cents})
    await session.delete(a)
    return {"ok": True}


# ================================================================ yozishmalar jurnali
async def conversations_get(session, ctx, user, request, body):
    return {"items": await mgmt.conversations(session, (request.query.get("q") or "").strip())}


async def conversation_get(session, ctx, user, request, body):
    from .api import _int

    st = await session.get(User, _int(request.match_info["id"], "id"))
    if st is None or st.role != Role.STUDENT:
        raise _err(404, "O'quvchi topilmadi")
    return await mgmt.conversation(session, ctx, user, st)


# ================================================================ yangi kurs (yopiq ro'yxat)
async def course_post(session, ctx, user, request, body):
    c = await _call(mgmt.course_add, session, user, str(body.get("code") or ""), str(body.get("name") or ""),
                    _cents(body.get("usd"), "Dars narxi"))
    return {"ok": True, "id": c.id}


def register(add) -> None:
    add("GET", "texts", texts_get, "texts.edit")
    add("POST", "texts", texts_post, "texts.edit")
    add("POST", "texts/{id}/decide", text_decide, "texts.approve")
    add("POST", "complaints", complaint_post, (Role.STUDENT,))
    add("GET", "complaints", complaints_get, "complaints")
    add("POST", "complaints/{id}/resolve", complaint_resolve, "complaints")
    add("GET", "analytics/ltv", ltv_get, "analytics.ltv")
    add("GET", "analytics/ads", ads_get, "marketing.spend")
    add("POST", "analytics/ads", ads_post, "marketing.spend")
    add("POST", "analytics/ads/{id}/delete", ads_delete, "marketing.spend")
    add("GET", "conversations", conversations_get, "convos")
    add("GET", "conversations/{id}", conversation_get, "convos")
    add("POST", "settings/course", course_post, "settings.courses")
