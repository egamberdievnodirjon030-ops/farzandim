"""Marketing va telefoniya API: lidlar jadvali (Google Sheets), marketing statistikasi, Quo qo'ng'iroqlari."""
from __future__ import annotations

from ..models import LeadFeed, Role, User
from ..services import leadfeed, quo

TOP = (Role.OWNER, Role.FINANCE)
TECH = TOP + (Role.DEVELOPER,)
MKT = TOP + (Role.MARKETING,)  # targetolog: jadvallarni ulaydi va sozlaydi
MKT_VIEW = TECH + (Role.MARKETING,)
SALESY = (Role.SALES, Role.OWNER, Role.FINANCE, Role.ADMIN, Role.DEVELOPER)


def _err(status: int, msg: str):
    from .api import ApiError

    return ApiError(status, msg)


async def _call(fn, *a, **kw):
    try:
        return await fn(*a, **kw)
    except PermissionError as e:
        raise _err(403, str(e)) from None
    except (ValueError, RuntimeError) as e:
        raise _err(400, str(e)) from None


async def _feed(session, request) -> LeadFeed:
    from .api import _int

    f = await session.get(LeadFeed, _int(request.match_info["id"], "id"))
    if f is None:
        raise _err(404, "Jadval topilmadi")
    return f


# ================================================================ marketing statistikasi
async def marketing(session, ctx, user, request, body):
    return await _call(leadfeed.stats, session, ctx, request.query.get("period") or "30d",
                       (request.query.get("source") or "").strip() or None)


# ================================================================ lidlar jadvallari
async def feeds_list(session, ctx, user, request, body):
    from sqlalchemy import select

    rows = await session.scalars(select(LeadFeed).order_by(LeadFeed.id))
    return {"feeds": [await leadfeed.feed_json(session, f) for f in rows if not f.title.startswith("[o'chirilgan] ")],
            "labels": leadfeed.LABELS, "sources": (await _policy(session)).lead_sources}


async def _policy(session):
    from ..services.core import get_policy

    return await get_policy(session)


async def feed_preview(session, ctx, user, request, body):
    return await _call(leadfeed.preview, str(body.get("url") or ""))


async def feed_create(session, ctx, user, request, body):
    f = await _call(leadfeed.feed_save, session, ctx, user, body)
    res = await leadfeed.sync(session, ctx, f)
    return {"ok": True, "feed": await leadfeed.feed_json(session, f), "sync": res}


async def feed_update(session, ctx, user, request, body):
    f = await _feed(session, request)
    await _call(leadfeed.feed_save, session, ctx, user, body, f)
    res = await leadfeed.sync(session, ctx, f) if f.enabled else None
    return {"ok": True, "feed": await leadfeed.feed_json(session, f), "sync": res}


async def feed_sync(session, ctx, user, request, body):
    f = await _feed(session, request)
    res = await leadfeed.sync(session, ctx, f)
    return {"ok": res.get("ok", False), "feed": await leadfeed.feed_json(session, f), "sync": res}


async def feed_delete(session, ctx, user, request, body):
    f = await _feed(session, request)
    await leadfeed.feed_delete(session, user, f)
    return {"ok": True}


# ================================================================ Quo
async def quo_status(session, ctx, user, request, body):
    return await quo.status(session, ctx)


async def quo_check(session, ctx, user, request, body):
    if not ctx.config.quo_api_key:
        raise _err(400, "QUO_API_KEY yozilmagan — serverdagi .env fayliga qo'shing")
    res = await _call(quo.check, session, ctx)
    return {"ok": True, **res, "status": await quo.status(session, ctx)}


async def quo_map(session, ctx, user, request, body):
    raw = body.get("staff_id")
    staff_id = int(raw) if str(raw or "").isdigit() else None
    await _call(quo.map_user, session, user, str(body.get("quo_user_id") or ""), staff_id)
    return {"ok": True}


# ================================================================ lid kartasi: qo'ng'iroqlar va anketa
async def student_contact(session, ctx, user, request, body):
    from .api import _int

    st = await session.get(User, _int(request.match_info["id"], "id"))
    if st is None or st.role != Role.STUDENT:
        raise _err(404, "O'quvchi topilmadi")
    if user.role == Role.SALES and st.sales_id not in (None, user.id):
        raise _err(403, "Bu lid boshqa menejerda")
    return {"calls": await quo.student_calls(session, st.id), "origin": await leadfeed.lead_origin(session, st.id),
            "quo": ctx.config.quo_enabled}


def register(add) -> None:
    add("GET", "marketing", marketing, MKT_VIEW)
    add("GET", "leadfeeds", feeds_list, MKT_VIEW)
    add("POST", "leadfeeds/preview", feed_preview, MKT)
    add("POST", "leadfeeds", feed_create, MKT)
    add("POST", "leadfeeds/{id}", feed_update, MKT)
    add("POST", "leadfeeds/{id}/sync", feed_sync, MKT)
    add("POST", "leadfeeds/{id}/delete", feed_delete, MKT)
    add("GET", "quo/status", quo_status, TECH)
    add("POST", "quo/check", quo_check, TECH)
    add("POST", "quo/users", quo_map, TOP)
    add("GET", "students/{id}/contact", student_contact, SALESY)
