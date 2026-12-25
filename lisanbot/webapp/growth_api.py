"""Marketing va telefoniya API: lidlar jadvali (Google Sheets), marketing statistikasi, qo'ng'iroqlar (RingCentral, Quo, Twilio)."""
from __future__ import annotations

import aiohttp

from ..domain.timeutil import month_key, utcnow
from ..models import LeadFeed, Role, User
from ..services import leadfeed, quo, ringcentral
from ..services.perms import own_leads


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
    from ..services.exec_dash import no_revenue
    from ..services.perms import can

    q = request.query
    mgr = q.get("manager") or ""
    out = await _call(leadfeed.stats, session, ctx, q.get("period") or month_key(utcnow(), ctx.tz), (q.get("source") or "").strip() or None,
                      campaign=(q.get("campaign") or "").strip() or None, via=(q.get("via") or "").strip() or None,
                      manager=int(mgr) if mgr.isdigit() else None)
    money = can(user, "marketing.spend") or can(user, "finance.view")
    return {**(out if money else no_revenue(out)), "money": money, "can_edit": can(user, "exec.edit")}


# ================================================================ Meta reklama kabineti (balans, xarajat, kampaniyalar)
async def ads_cabinet(session, ctx, user, request, body):
    from ..services import meta_ads

    return await _call(meta_ads.cabinet, session, ctx, request.query.get("period") or "30d")


async def ads_cabinet_sync(session, ctx, user, request, body):
    from ..services import meta_ads

    if not ctx.config.meta_ads_enabled:
        raise _err(400, "Meta reklama kabineti ulanmagan: serverdagi .env ga META_ADS_TOKEN va META_AD_ACCOUNT_IDS yozing")
    accs = await meta_ads.sync_all(session, ctx, force=True)
    errors = [f"{a.name or a.account_id}: {a.error}" for a in accs if a and a.error]
    return {"ok": not errors, "errors": errors}


async def ads_cabinet_check(session, ctx, user, request, body):
    """«Sababini tekshirish»: token, ruxsatlar, token ko'radigan hisoblar va har bir hisob bo'yicha xulosa."""
    from ..services import meta_ads

    if not ctx.config.meta_ads_enabled:
        raise _err(400, "Meta reklama kabineti ulanmagan: serverdagi .env ga META_ADS_TOKEN va META_AD_ACCOUNT_IDS yozing")
    from sqlalchemy import select

    from ..models import MetaAdAccount

    d = await meta_ads.diagnose(ctx)
    names = {a.account_id: a.name for a in await session.scalars(select(MetaAdAccount))}
    for a in d["accounts"]:
        a["name"] = a["name"] or names.get(a["id"])  # Meta javob bermasa — oxirgi ma'lum nomi
    return d


# ================================================================ reklama → Telegram bot
async def adlinks_list(session, ctx, user, request, body):
    from datetime import timedelta

    from ..domain.timeutil import utcnow
    from ..services import adbot

    now = utcnow()
    days = 30
    return {"links": await adbot.links_json(session, ctx, now - timedelta(days=days), now + timedelta(seconds=1)),
            "days": days, "form": await adbot.get_form(session), "fields": adbot.FIELDS,
            "courses": await adbot.course_options(session), "bot": ctx.bot_username,
            "https": (ctx.config.public_base_url or "").startswith("https://"), "url_params": adbot.URL_PARAMS,
            "sources": (await _policy(session)).lead_sources}


async def _link(session, request):
    from ..models import AdLink
    from .api import _int

    lk = await session.get(AdLink, _int(request.match_info["id"], "id"))
    if lk is None:
        raise _err(404, "Havola topilmadi")
    return lk


async def adlink_create(session, ctx, user, request, body):
    from ..services import adbot

    lk = await _call(adbot.link_save, session, user, body)
    return {"ok": True, "id": lk.id, "go_url": adbot.go_url(ctx, lk), "tg_url": adbot.tg_url(ctx, lk)}


async def adlink_update(session, ctx, user, request, body):
    from ..services import adbot

    lk = await _call(adbot.link_save, session, user, body, await _link(session, request))
    return {"ok": True, "id": lk.id}


async def botform_save(session, ctx, user, request, body):
    from ..services import adbot

    return {"ok": True, "form": await _call(adbot.save_form, session, user, body.get("questions"))}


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
    if own_leads(user) and st.sales_id not in (None, user.id):
        raise _err(403, "Bu lid boshqa menejerda")
    from ..services import twilio_voice as tw

    calls = await quo.student_calls(session, st.id, link=lambda c: tw.link_for(ctx, c))
    from .calls_api import attach

    await attach(session, user, calls)
    return {"calls": calls,
            "origin": await leadfeed.lead_origin(session, st.id),
            "quo": ctx.config.quo_enabled, "twilio": ctx.config.twilio_enabled}


# ================================================================ RingCentral
async def rc_status(session, ctx, user, request, body):
    return await ringcentral.status(session, ctx)


async def rc_check(session, ctx, user, request, body):
    res = await _call(ringcentral.check, session, ctx)
    return {"ok": True, **res, "status": await ringcentral.status(session, ctx)}


async def rc_sync(session, ctx, user, request, body):
    if not ctx.config.ringcentral_enabled:
        raise _err(400, "Avval serverdagi .env ga RINGCENTRAL_* kalitlarini yozing")
    res = await ringcentral.sync(ctx, force=True)
    if not res.get("ok"):
        raise _err(502, res.get("error") or "RingCentral javob bermadi")
    return res


async def rc_ended(session, ctx, user, request, body):
    """Telefon oynasida suhbat tugadi — yozuvi va tahlili kutilmasin."""
    ringcentral.call_ended(ctx)
    return {"ok": True}


async def rc_map(session, ctx, user, request, body):
    raw = body.get("staff_id")
    staff_id = int(raw) if str(raw or "").isdigit() else None
    await _call(ringcentral.map_user, session, user, str(body.get("id") or ""), staff_id)
    return {"ok": True}


async def rc_lookup(session, ctx, user, request, body):
    return await ringcentral.lookup(session, ctx, user, request.query.get("phone") or "")


async def rc_login(session, ctx, user, request, body):
    await _call(_rc_login, ctx, user, body.get("state"))
    return {"ok": True}


async def _rc_login(ctx, user, state):
    ringcentral.login_start(ctx, user, state)


async def rc_login_result(session, ctx, user, request, body):
    return ringcentral.login_result(ctx, user, body.get("state"))


# ================================================================ Twilio (panel ichidan qo'ng'iroq)
async def twilio_token(session, ctx, user, request, body):
    from ..services import twilio_voice as tw

    return await tw.token_for(session, ctx, user)


async def twilio_status(session, ctx, user, request, body):
    from ..services import twilio_voice as tw

    return await tw.status(session, ctx)


async def _twilio(fn, session, ctx):
    from ..services import twilio_voice as tw

    if not ctx.config.twilio_enabled:
        raise _err(400, "Avval serverdagi .env ga TWILIO_* kalitlarini yozing")
    try:
        return await fn(session, ctx)
    except tw.TwilioError as e:
        raise _err(400, str(e)) from e
    except (aiohttp.ClientError, TimeoutError) as e:
        raise _err(502, "Twilio bilan aloqa yo'q — keyinroq urinib ko'ring") from e


async def twilio_setup(session, ctx, user, request, body):
    from ..services import twilio_voice as tw

    res = await _twilio(tw.setup, session, ctx)
    return {"ok": True, **res, "status": await tw.status(session, ctx)}


async def twilio_check(session, ctx, user, request, body):
    from ..services import twilio_voice as tw

    res = await _twilio(tw.check, session, ctx)
    return {"ok": True, **res, "status": await tw.status(session, ctx)}


def register(add) -> None:
    from .calls_api import register as register_calls
    from .voice_api import register as register_voice

    register_calls(add)
    register_voice(add)
    add("GET", "marketing", marketing, "marketing.view")
    add("GET", "marketing/ads-cabinet", ads_cabinet, "marketing.ads")
    add("POST", "marketing/ads-cabinet/sync", ads_cabinet_sync, "marketing.ads")
    add("GET", "marketing/ads-cabinet/check", ads_cabinet_check, "marketing.ads")
    add("GET", "leadfeeds", feeds_list, "marketing.view")
    add("POST", "leadfeeds/preview", feed_preview, "marketing.feeds")
    add("POST", "leadfeeds", feed_create, "marketing.feeds")
    add("POST", "leadfeeds/{id}", feed_update, "marketing.feeds")
    add("POST", "leadfeeds/{id}/sync", feed_sync, "marketing.feeds")
    add("POST", "leadfeeds/{id}/delete", feed_delete, "marketing.feeds")
    add("GET", "adlinks", adlinks_list, "marketing.view")
    add("POST", "adlinks", adlink_create, "marketing.feeds")
    add("POST", "adlinks/{id}", adlink_update, "marketing.feeds")
    add("POST", "botform", botform_save, "marketing.feeds")
    add("GET", "quo/status", quo_status, "calls.settings")
    add("POST", "quo/check", quo_check, "calls.settings")
    add("POST", "quo/users", quo_map, "calls.map")
    add("GET", "students/{id}/contact", student_contact, ("students.view", "crm.view"))
    add("GET", "ringcentral/status", rc_status, "calls.settings")
    add("POST", "ringcentral/check", rc_check, "calls.settings")
    add("POST", "ringcentral/sync", rc_sync, "calls.settings")
    add("POST", "ringcentral/users", rc_map, "calls.map")
    add("GET", "ringcentral/lookup", rc_lookup, "calls.use")
    add("POST", "ringcentral/ended", rc_ended, "calls.use")
    add("POST", "ringcentral/login", rc_login, "calls.use")
    add("POST", "ringcentral/login/result", rc_login_result, "calls.use")
    add("GET", "twilio/token", twilio_token, "calls.use")
    add("GET", "twilio/status", twilio_status, "calls.settings")
    add("POST", "twilio/setup", twilio_setup, "calls.settings")
    add("POST", "twilio/check", twilio_check, "calls.settings")
