"""«Qo'ng'iroqlar» bo'limi: ro'yxat, ko'rsatkichlar, suhbatlarning AI tahlili (services/callai.py) va uning sozlamasi."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select

from ..domain.timeutil import utcnow, work_date
from ..models import CallReview, PhoneCall, User
from ..services import callai, voiceagent
from ..services.core import audit, get_policy
from ..services.perms import can, own_leads

PERIODS = {"today": (0, 1), "yesterday": (1, 1), "7d": (6, 7), "30d": (29, 30)}  # necha kun oldindan, necha kun
LIST_MAX = 600


def _err(status: int, msg: str):
    from .api import ApiError

    return ApiError(status, msg)


def _iso(d) -> str | None:
    return d.isoformat(timespec="seconds") + "Z" if d else None


def brief(rv: CallReview | None) -> dict | None:
    """Ro'yxat va lid kartasi uchun qisqa ko'rinish."""
    if rv is None:
        return None
    r = rv.result or {}
    return {"status": rv.status, "score": rv.score, "level": callai.level(rv.score), "kind": r.get("kind"),
            "outcome": callai.OUTCOMES.get(r.get("outcome")) if rv.score is not None else None,
            "ask": rv.status == "done" and r.get("engine") == "local" and r.get("manager") is None and r.get("kind") != "not_conversation",
            "error": rv.error if rv.status in ("failed", "skipped") else None}


async def attach(session, user, items: list[dict], key: str = "id") -> None:
    """Qo'ng'iroq qatorlariga (o'quvchi kartasi, lid tarixi) tahlil natijasini qo'shadi — ko'rishga haqqi bo'lsa."""
    ids = [x[key] for x in items if x.get(key)]
    if not ids or not can(user, "calls.view"):
        return
    calls = {c.id: c for c in await session.scalars(select(PhoneCall).where(PhoneCall.id.in_(ids)))}
    reviews = await callai.reviews_of(session, list(calls.values()))
    for x in items:
        c = calls.get(x.get(key))
        if c is not None and callai.visible(user, c):
            x["open"], x["review"] = True, brief(reviews.get(c.id))


async def calls_list(session, ctx, user, request, body):
    period = request.query.get("period") or "7d"
    if period not in PERIODS:
        raise _err(400, "Davr noto'g'ri")
    p = await get_policy(session)
    back, days = PERIODS[period]
    wd = work_date(utcnow(), ctx.tz, int(p.report_time.split(":")[0])) - timedelta(days=back)
    start, _ = callai.day_bounds(ctx, wd, p)
    _, end = callai.day_bounds(ctx, wd + timedelta(days=days - 1), p)
    mine = own_leads(user)
    q = select(PhoneCall).where(PhoneCall.started_at >= start, PhoneCall.started_at < end)
    if mine:
        q = q.where(PhoneCall.staff_id == user.id)
    calls = voiceagent.collapse(await session.scalars(q.order_by(PhoneCall.started_at.desc())))
    everyone = calls
    staff_q = request.query.get("staff") or ""
    if not mine and staff_q.isdigit():  # 0 — xodimga bog'lanmagan
        calls = [c for c in calls if (c.staff_id or 0) == int(staff_q)]
    reviews = await callai.reviews_of(session, everyone)
    names = dict((await session.execute(select(User.id, User.full_name).where(
        User.id.in_({c.staff_id for c in everyone if c.staff_id} or {-1})))).all())
    shown = calls[:LIST_MAX]
    clients = await callai.client_names(session, shown)
    per: dict[int, list[PhoneCall]] = defaultdict(list)
    for c in everyone:
        if voiceagent.is_ai(c):
            continue  # yordamchi menejer emas
        per[c.staff_id or 0].append(c)
    managers = []
    for k, xs in per.items():
        w = callai.weak_spot(reviews[c.id] for c in xs if c.id in reviews)
        managers.append({"id": k, "name": names.get(k) or callai.UNMAPPED, **callai.numbers(xs, reviews),
                         "weak": {"name": w[0], "score": w[1]} if w else None})
    managers.sort(key=lambda m: -m["calls"])
    st = await callai.status(session, ctx, full=False)
    from ..services.crm_inbox import telephony_on

    return {"period": period, "telephony": telephony_on(ctx), "start": _iso(start), "end": _iso(end), "mine": mine, "total": len(calls),
            "kpi": callai.numbers(calls, reviews), "managers": [] if mine else managers,
            "calls": [{"id": c.id, "at": _iso(c.started_at), "out": c.direction == "outgoing", "talked": callai.talked(c),
                       "status": c.status, "duration": c.duration_s, "client": clients.get(c.id), "number": c.client_number,
                       "staff_id": c.staff_id, "staff": voiceagent.AGENT if voiceagent.is_ai(c) else names.get(c.staff_id),
                       "agent": voiceagent.is_ai(c), "rec": bool(c.recording_url),
                       "review": brief(reviews.get(c.id))} for c in shown],
            "ai": {k: st[k] for k in ("enabled", "on", "min_s", "error")} | {"settings": can(user, "calls.settings")},
            "unmapped": mine and not await session.scalar(select(PhoneCall.id).where(PhoneCall.staff_id == user.id).limit(1))}


async def _call(session, user, request) -> PhoneCall:
    from .api import _int

    c = await session.get(PhoneCall, _int(request.match_info["id"], "id"))
    if c is None:
        raise _err(404, "Qo'ng'iroq topilmadi")
    if not callai.visible(user, c):
        raise _err(403, "Bu qo'ng'iroq boshqa menejerniki")
    return c


async def _detail(session, ctx, user, c: PhoneCall) -> dict:
    from ..services import twilio_voice as tw

    rv = await session.scalar(select(CallReview).where(CallReview.call_id == c.id))
    staff = await session.get(User, c.staff_id) if c.staff_id else None
    conf = await callai.conf(session)
    out = {"id": c.id, "at": _iso(c.started_at), "out": c.direction == "outgoing", "talked": callai.talked(c), "status": c.status,
           "duration": c.duration_s, "number": c.client_number, "client": (await callai.client_names(session, [c])).get(c.id),
           "staff": staff.full_name if staff else None, "own": c.staff_id == user.id,
           "recording": tw.link_for(ctx, c), "lead_id": await callai.lead_id_of(session, c) if can(user, "crm.view") else None,
           "review": brief(rv), "ai": {"enabled": ctx.config.callai_enabled, "on": conf["on"], "min_s": conf["min_s"]},
           "can_redo": can(user, "calls.settings"), "explain": None}
    if voiceagent.is_ai(c):
        g = ((rv.result if rv else None) or {}).get("got")
        out |= {"staff": voiceagent.AGENT, "own": False, "review": None, "agent": {
            "summary": c.summary, "rows": voiceagent.rows_of(g) if g else [], "keep_days": voiceagent.KEEP_DAYS,
            "lines": [{"who": x["s"], "t": x["t"], "x": x["x"]} for x in (rv.lines if rv else None) or []]}}
        return out
    if rv is not None and rv.status == "done":
        r, m = rv.result or {}, rv.metrics or {}
        mgr = r.get("manager")
        bal = (r.get("criteria") or {}).get("balance") or {}
        if bal.get("score") is not None and not bal.get("why"):
            bal["why"] = "Menejer 35–60% vaqt gapirsa, eng yaxshi. Qolgani mijozniki."
        by = m.get("by") or {}
        other = next((k for k in by if k != mgr), None)
        out["report"] = {
            "summary": r.get("summary_uz"), "need": r.get("client_need"), "next_step": r.get("next_step"),
            "criteria": [{"key": k, "name": name, "weight": w, **((r.get("criteria") or {}).get(k) or {"score": None, "why": ""})}
                         for k, (name, w) in callai.CRITERIA.items()] if rv.score is not None else [],
            "objections": r.get("objections") or [], "strengths": r.get("strengths") or [], "advice": r.get("advice") or [],
            "wrong_facts": r.get("wrong_facts") or [], "share": r.get("share"), "conf": m.get("conf"),
            "me": by.get(mgr) if mgr else None, "them": by.get(other) if mgr and other else None,
            "day_avg": await callai.day_average(session, ctx, c) if rv.score is not None else None,
            "engine": r.get("engine") or "cloud", "human": rv.human if can(user, "calls.settings") else None,
            "speakers": [{"id": k, "pct": v["pct"], "first": next((x["x"][:80] for x in rv.lines or [] if x["s"] == k), "")}
                         for k, v in by.items()] if r.get("engine") == "local" else [], "mgr": mgr, "mgr_how": (m.get("mgr") or {}).get("how"),
            "lines": [{"who": "m" if x["s"] == mgr else "c" if mgr else x["s"], "t": x["t"], "x": x["x"]} for x in rv.lines or []]}
    return out


async def call_get(session, ctx, user, request, body):
    return await _detail(session, ctx, user, await _call(session, user, request))


async def call_review(session, ctx, user, request, body):
    c = await _call(session, user, request)
    redo = bool(body.get("redo"))
    if redo and not can(user, "calls.settings"):
        raise _err(403, "Qayta baholashni rahbar qiladi")
    if voiceagent.is_ai(c):
        raise _err(400, "Bu suhbatni yordamchi olib borgan, menejer bahosi qo'yilmaydi")
    try:
        await callai.request_review(session, ctx, user, c, redo)
    except ValueError as e:
        raise _err(400, str(e)) from None
    return await _detail(session, ctx, user, c)


async def _done(session, user, request) -> tuple[PhoneCall, CallReview]:
    c = await _call(session, user, request)
    rv = await session.scalar(select(CallReview).where(CallReview.call_id == c.id))
    if rv is None:
        raise _err(400, "Bu suhbat hali tahlil qilinmagan")
    return c, rv


async def call_manager(session, ctx, user, request, body):
    """Qaysi so'zlovchi menejer ekanini odam ko'rsatadi."""
    c, rv = await _done(session, user, request)
    try:
        await callai.set_manager(session, user, c, rv, str(body.get("who") or ""))
    except ValueError as e:
        raise _err(400, str(e)) from None
    return await _detail(session, ctx, user, c)


async def call_rate(session, ctx, user, request, body):
    c, rv = await _done(session, user, request)
    try:
        await callai.rate(session, user, c, rv, body.get("score"))
    except (ValueError, TypeError) as e:
        raise _err(400, str(e) if "Ball" in str(e) or "Baho" in str(e) else "Ballni son bilan yozing") from None
    return await _detail(session, ctx, user, c)


async def ai_forget(session, ctx, user, request, body):
    try:
        await callai.forget_voice(session, user, int(body.get("id") or 0))
    except ValueError as e:
        raise _err(400, str(e)) from None
    return await callai.status(session, ctx)


async def ai_status(session, ctx, user, request, body):
    return await callai.status(session, ctx)


async def ai_save(session, ctx, user, request, body):
    try:
        await callai.save(session, user, body)
    except (ValueError, TypeError) as e:
        raise _err(400, str(e) if isinstance(e, ValueError) and "invalid literal" not in str(e) else "Qiymat noto'g'ri") from None
    return await callai.status(session, ctx)


async def ai_check(session, ctx, user, request, body):
    """Nutq xizmati yoki ikkala kalitni eng kichik haqiqiy so'rov bilan tekshirish."""
    res = await callai.probe(ctx, callai.engine_of(ctx, await callai.conf(session)))
    if not any(res.values()):
        await callai.resume(session)
    await audit(session, user, "callai.check", "setting", None, res)
    return {"ok": not any(res.values()), **res, "state": await callai.status(session, ctx)}


def register(add) -> None:
    add("GET", "calls", calls_list, "calls.view")
    add("GET", "calls/{id}", call_get, "calls.view")
    add("POST", "calls/{id}/review", call_review, "calls.view")
    add("POST", "calls/{id}/manager", call_manager, "calls.view")
    add("POST", "calls/{id}/rate", call_rate, "calls.settings")
    add("POST", "callai/forget", ai_forget, "calls.settings")
    add("GET", "callai", ai_status, "calls.settings")
    add("POST", "callai", ai_save, "calls.settings")
    add("POST", "callai/check", ai_check, "calls.settings")
