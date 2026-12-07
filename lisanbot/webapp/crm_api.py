"""CRM bo'limi API: amoCRM voronkasi (kanban), lid kartasi, kontaktlar, vazifalar, hisobot va sinxron holati.

Hammasi ``services/crm.py`` orqali: o'qish — mahalliy nusxadan (tez), yozish — darhol amoCRM'ga
(internet bo'lmasa navbatda qoladi va keyingi sinxronda yuboriladi).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select

from ..crm import utils as U
from ..models import Role, User
from ..services import crm as C

WORK = (Role.OWNER, Role.FINANCE, Role.SALES, Role.ADMIN, Role.DEVELOPER)  # voronkada ishlaydiganlar
VIEW = WORK + (Role.MARKETING,)  # hisobotni targetolog ham ko'radi
TECH = (Role.OWNER, Role.FINANCE, Role.DEVELOPER)  # sinxron sozlamalari va xatolar


def _err(status: int, msg: str, code: str = "error"):
    from .api import ApiError

    return ApiError(status, msg, code)


def _crm(ctx) -> C.Crm:
    c = C.get(ctx)
    if c is None:
        raise _err(409, "amoCRM hali ulanmagan: serverdagi .env faylga AMO_SUBDOMAIN va AMO_TOKEN yozing", "crm_off")
    return c


def _id(request, key: str = "id") -> int:
    from .api import _int

    return _int(request.match_info[key], key)


def _actor(user) -> str:
    return user.full_name or "Lisan"


def _invalid(e: C.ValidationError) -> dict:
    """Majburiy maydonlar yetishmasa — 200 bilan qaytadi: panel shu maydonlarni so'rab oladi."""
    return {"ok": False, "error": str(e),
            "missing": [C._field_json(f, None, False) for f in (getattr(e, "missing", None) or [])]}


async def _run(fn, *a, **kw) -> Any:
    try:
        return await C.call(fn, *a, **kw)
    except C.ValidationError:
        raise
    except C.AmoAuthError as e:
        raise _err(502, f"amoCRM tokeni ishlamayapti: {e}", "crm_auth") from None
    except C.AmoError as e:
        raise _err(502, f"amoCRM javob bermadi: {e}") from None
    except ValueError as e:
        raise _err(400, str(e)) from None


def _cf(body: dict) -> dict[str, Any]:
    cf = body.get("cf") or {}
    if not isinstance(cf, dict):
        raise _err(400, "cf noto'g'ri")
    return {str(k): v for k, v in cf.items()}


# ================================================================ holat
def status_json(ctx) -> dict:
    """«me» va bo'sh ekranlar uchun: ulanganmi, demo'mi, nima qilish kerak."""
    c = C.get(ctx)
    cfg = ctx.config
    if c is None:
        return {"connected": False, "subdomain": cfg.amo_subdomain, "has_token": bool(cfg.amo_token)}
    return {"connected": True, "demo": c.demo, "account": c.db.get_meta("account_name", "") or "",
            "synced": bool(c.db.get_meta("last_sync_at", "")), "amo_url": c.base_url}


async def crm_status(session, ctx, user, request, body):
    return status_json(ctx)


def _mine(c: C.Crm, user) -> str:
    """Sotuv menejeri — faqat o'zining lidlari (amoCRM'dagi mas'ul xodim ismi bo'yicha)."""
    uid = C.amo_user_for(c, user.full_name)
    return str(uid) if uid else ""


# ================================================================ voronka
async def board(session, ctx, user, request, body):
    c = _crm(ctx)
    q = request.query
    pid = int(q["pipeline"]) if (q.get("pipeline") or "").isdigit() else None
    responsible = q.get("responsible") or ""
    if q.get("mine") == "1":
        responsible = _mine(c, user) or "-1"
    if responsible and not responsible.lstrip("-").isdigit():
        responsible = ""
    closed = int(q["closed"]) if (q.get("closed") or "").isdigit() else 30
    d = await C.call(C.board, c, pid, q=(q.get("q") or "")[:80], manager=q.get("manager") or "",
                     course=q.get("course") or "", responsible=responsible, closed_days=closed)
    d["me_amo"] = _mine(c, user)
    d["status"] = status_json(ctx)
    d["tz"] = ctx.config.crm_timezone  # amoCRM sanalari shu zonada kiritiladi
    return d


# ================================================================ lid
async def _platform_user(session, lead_id: int) -> dict | None:
    u = await session.scalar(select(User).where(User.amo_lead_id == lead_id).limit(1))
    return C.platform_view(u)


async def lead_get(session, ctx, user, request, body):
    c = _crm(ctx)
    lid = _id(request)
    card = await _run(C.lead_card, c, lid)
    if card is None:
        raise _err(404, "Lid topilmadi yoki amoCRM'da o'chirilgan")
    card["platform"] = await _platform_user(session, lid)
    card["users"] = [{"id": i, "name": u["name"]} for i, u in c.schema.users().items() if u.get("is_active", 1)]
    card["pipelines"] = C.pipelines_json(c)
    card["tz"] = ctx.config.crm_timezone
    card["me_amo"] = _mine(c, user)
    return card


async def lead_save(session, ctx, user, request, body):
    c = _crm(ctx)
    lid = _id(request)
    status = None
    if body.get("status_id"):
        status = (int(body.get("pipeline_id") or 0), int(body["status_id"]))
    try:
        res = await _run(c.service.update_lead, lid, name=body.get("name"), price=body.get("price"),
                         responsible_user_id=body.get("responsible_user_id"), status=status, cf_raw=_cf(body),
                         actor=_actor(user))
    except C.ValidationError as e:
        return _invalid(e)
    return {"ok": True, **res}


async def lead_move(session, ctx, user, request, body):
    c = _crm(ctx)
    lid = _id(request)
    try:
        res = await _run(c.service.move_lead, lid, int(body.get("pipeline_id") or 0), int(body.get("status_id") or 0),
                         cf_raw=_cf(body), actor=_actor(user))
    except C.ValidationError as e:
        return _invalid(e)
    return {"ok": True, **res}


async def lead_note(session, ctx, user, request, body):
    c = _crm(ctx)
    try:
        res = await _run(c.service.add_note, _id(request), (body.get("text") or "")[:4000], actor=_actor(user))
    except C.ValidationError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, **res}


async def lead_task(session, ctx, user, request, body):
    c = _crm(ctx)
    due = U.parse_local_dt(str(body.get("due") or ""))
    resp = body.get("responsible_user_id") or C.amo_user_for(c, user.full_name)
    try:
        res = await _run(c.service.create_task, _id(request), (body.get("text") or "")[:1000], due or 0,
                         int(body.get("type") or 1), int(resp) if resp else None, actor=_actor(user))
    except C.ValidationError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, **res}


async def task_done(session, ctx, user, request, body):
    c = _crm(ctx)
    try:
        res = await _run(c.service.complete_task, _id(request), (body.get("result") or "")[:1000], actor=_actor(user))
    except C.ValidationError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, **res}


async def lead_create(session, ctx, user, request, body):
    c = _crm(ctx)
    resp = body.get("responsible_user_id") or C.amo_user_for(c, user.full_name)
    try:
        new_id = await _run(c.service.create_lead, name=(body.get("name") or "").strip(),
                            contact_name=(body.get("contact_name") or body.get("name") or "").strip(),
                            phone=(body.get("phone") or "").strip(), telegram=(body.get("telegram") or "").strip(),
                            pipeline_id=body.get("pipeline_id") or None, status_id=body.get("status_id") or None,
                            price=body.get("price"), responsible_user_id=resp, cf_raw=_cf(body), actor=_actor(user))
    except C.ValidationError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, "id": new_id}


# ================================================================ kontaktlar, vazifalar
async def contacts(session, ctx, user, request, body):
    c = _crm(ctx)
    return {"items": await C.call(C.contacts_list, c, (request.query.get("q") or "")[:80])}


async def contact_get(session, ctx, user, request, body):
    c = _crm(ctx)
    card = await C.call(C.contact_card, c, _id(request))
    if card is None:
        raise _err(404, "Kontakt topilmadi")
    return card


async def contact_save(session, ctx, user, request, body):
    c = _crm(ctx)
    try:
        res = await _run(c.service.update_contact, _id(request), name=body.get("name"), phones=body.get("phones"),
                         telegram=body.get("telegram"), actor=_actor(user))
    except C.ValidationError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, **res}


async def tasks(session, ctx, user, request, body):
    c = _crm(ctx)
    q = request.query
    responsible = q.get("responsible") or ""
    if q.get("mine") == "1":
        responsible = _mine(c, user) or "-1"
    if responsible and not responsible.lstrip("-").isdigit():
        responsible = ""
    items = await C.call(C.tasks_list, c, done=q.get("done") == "1", responsible=responsible)
    users = [{"id": i, "name": u["name"]} for i, u in c.schema.users().items() if u.get("is_active", 1)]
    return {"items": items, "users": users, "me_amo": _mine(c, user)}


# ================================================================ hisobot va sinxron
async def report(session, ctx, user, request, body):
    c = _crm(ctx)
    q = request.query
    pid = int(q["pipeline"]) if (q.get("pipeline") or "").isdigit() else None
    return await C.call(C.report, c, pid, U.day_bounds(q.get("from")), U.day_bounds(q.get("to"), end=True))


async def sync_view(session, ctx, user, request, body):
    c = C.get(ctx)
    if c is None:
        return {**status_json(ctx), "webhook_secret": bool(ctx.config.crm_webhook_secret),
                "public_url": bool(ctx.config.public_base_url)}
    d = await C.call(C.sync_info, c, ctx)
    linked = await session.scalar(select(User.id).where(User.amo_lead_id.is_not(None)).limit(1))
    return {**status_json(ctx), **d, "linked_any": bool(linked)}


async def sync_run(session, ctx, user, request, body):
    from ..domain.timeutil import utcnow

    c = _crm(ctx)
    if body.get("full"):
        try:
            await C.call(c.engine.full_sync)
        except C.AmoAuthError as e:
            raise _err(502, f"amoCRM tokeni ishlamayapti: {e}", "crm_auth") from None
        except Exception as e:  # noqa: BLE001 — xato matni sinxron sahifasida ko'rinadi
            raise _err(502, f"Sinxron bo'lmadi: {e}") from None
    c.last_cycle = 0
    res = await C.cycle(session, ctx, c, utcnow())
    if res.get("error"):
        raise _err(502, f"Sinxron bo'lmadi: {res['error']}")
    return {"ok": True, **{k: v for k, v in res.items() if k in ("pushed", "pulled", "linked", "created")}}


async def outbox_act(session, ctx, user, request, body):
    c = _crm(ctx)
    action = request.match_info["action"]
    res = await _run(C.outbox_action, c, _id(request), action)
    return {"ok": True, "result": res}


def register(add) -> None:
    add("GET", "crm/status", crm_status, VIEW)
    add("GET", "crm/board", board, WORK)
    add("POST", "crm/leads", lead_create, WORK)
    add("GET", "crm/leads/{id}", lead_get, WORK)
    add("POST", "crm/leads/{id}", lead_save, WORK)
    add("POST", "crm/leads/{id}/move", lead_move, WORK)
    add("POST", "crm/leads/{id}/note", lead_note, WORK)
    add("POST", "crm/leads/{id}/task", lead_task, WORK)
    add("POST", "crm/tasks/{id}/done", task_done, WORK)
    add("GET", "crm/tasks", tasks, WORK)
    add("GET", "crm/contacts", contacts, WORK)
    add("GET", "crm/contacts/{id}", contact_get, WORK)
    add("POST", "crm/contacts/{id}", contact_save, WORK)
    add("GET", "crm/report", report, VIEW)
    add("GET", "crm/sync", sync_view, TECH)
    add("POST", "crm/sync/run", sync_run, TECH)
    add("POST", "crm/outbox/{id}/{action}", outbox_act, TECH)
