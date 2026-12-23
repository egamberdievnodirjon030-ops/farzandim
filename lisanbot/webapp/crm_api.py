"""CRM bo'limi API: voronka (kanban), lid kartasi va chat, kontaktlar, vazifalar, chatlar, hisobot, sozlamalar.

Hammasi o'zimizning bazada (``services/crm.py``); lid manbalari — ``services/crm_inbox.py``.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from ..models import (
    CrmContact,
    CrmField,
    CrmLead,
    CrmPipeline,
    CrmStage,
    CrmTask,
    Role,
    User,
)
from ..services import crm as C
from ..services import crm_inbox as I
from ..services import instagram
from ..services.core import audit, put_setting
from ..services.perms import can


def _err(status: int, msg: str, code: str = "error"):
    from .api import ApiError

    return ApiError(status, msg, code)


def _id(request, key: str = "id") -> int:
    from .api import _int

    return _int(request.match_info[key], key)


def _qint(v: str | None) -> int | None:
    return int(v) if (v or "").isdigit() else None


def _cf(body: dict) -> dict:
    cf = body.get("cf") or {}
    if not isinstance(cf, dict):
        raise _err(400, "cf noto'g'ri")
    return {str(k): v for k, v in cf.items()}


def _invalid(e: C.CrmError) -> dict:
    """Majburiy maydonlar yetishmasa — 200 bilan qaytadi: panel shu maydonlarni so'rab oladi."""
    return {"ok": False, "error": str(e), "missing": e.missing}


async def _sc(session, ctx) -> C.Schema:
    return await C.load_schema(session, ctx.tz)


async def _lead(session, sc: C.Schema, user, lead_id: int) -> CrmLead:
    lead = await session.get(CrmLead, lead_id)
    if lead is None or lead.deleted:
        raise _err(404, "Lid topilmadi")
    if not C._visible(lead, sc, user, await C.own_only(session)):
        raise _err(403, "Bu lid boshqa menejerga biriktirilgan")
    return lead


# ================================================================ voronka
async def board(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    q = request.query
    resp = user.id if q.get("mine") == "1" else _qint(q.get("responsible") or q.get("manager"))
    d = await C.board(session, sc, user, pipeline_id=_qint(q.get("pipeline")), q=(q.get("q") or "")[:80],
                      responsible=resp, course=q.get("course") or "", source=q.get("source") or "",
                      sort=q.get("sort") or "", channel=q.get("channel") or "", task=q.get("task") or "",
                      days=_qint(q.get("days")), unread=q.get("unread") == "1")
    d["me"] = user.id
    d["tz"] = ctx.tz
    return d


async def lead_create(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    name = (body.get("name") or "").strip()
    phone = (body.get("phone") or "").strip()
    tg = (body.get("telegram") or "").strip()
    if not (name or phone or tg):
        raise _err(400, "Ism yoki telefon kiriting")
    contact = await C.upsert_contact(session, name=body.get("contact_name") or name, phone=phone, telegram=tg,
                                     email=(body.get("email") or "").strip() or None)
    old = await C.open_lead_of(session, contact.id)
    if old is not None and not body.get("force"):
        return {"ok": False, "duplicate": {"id": old.id, "name": old.name,
                                           "status": sc.stages[old.stage_id].name if old.stage_id in sc.stages else ""},
                "error": "Bu odamning ochiq lidi bor"}
    resp = body.get("responsible_user_id") or (user.id if user.id in sc.people else None)
    pid, sid = body.get("pipeline_id") or None, body.get("status_id") or None
    try:
        lead = await C.create_lead(session, sc, user, name=name or phone or tg, contact=contact, pipeline_id=pid, stage_id=sid,
                                   unsorted=not sid and not sc.code_of(_qint(str(pid or ""))),  # tanlanmasa — Saralanmagan
                                   price=body.get("price"), responsible_id=resp, raw=_cf(body), channel="manual")
    except C.CrmError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, "id": lead.id}


async def lead_get(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    if lead.unread and (lead.responsible_id in (None, user.id) or user.role != Role.SALES):
        lead.unread = 0
    card = await C.lead_card(session, sc, lead)
    card["platform"] = C.platform_view(await session.get(User, lead.user_id) if lead.user_id else None)
    from .calls_api import attach

    await attach(session, user, card["notes"], "call_id")  # qo'ng'iroq qatorida AI bahosi
    card["reply"] = await I.reply_info(session, ctx, lead)
    card["users"] = sc.staff_options()
    card["pipelines"] = C.pipelines_json(sc, user)
    if card["code"] == C.TEACHERS:  # nomzod — platforma o'quvchisi emas; ishga olinganda o'qituvchi profili
        u = await session.get(User, lead.user_id) if lead.user_id else None
        card["platform"] = None
        card["teacher"] = {"id": u.id, "name": u.full_name, "tg": bool(u.tg_id)} if u else None
    card["tz"] = ctx.tz
    card["me"] = user.id
    card["can_delete"] = can(user, "crm.delete")
    return card


async def lead_by_user(session, ctx, user, request, body):
    """Platforma o'quvchisi (lid) → Voronkadagi lidi (eng oxirgisi). Yo'q bo'lsa {"id": None}."""
    sc = await _sc(session, ctx)
    lead = await session.scalar(select(CrmLead).where(CrmLead.user_id == _id(request), CrmLead.deleted.is_(False))
                                .order_by(CrmLead.id.desc()))
    if lead is None:
        return {"id": None}
    await _lead(session, sc, user, lead.id)  # boshqa menejerniki bo'lsa — 403
    return {"id": lead.id}


async def lead_save(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    try:
        changed = await C.update(session, sc, user, lead, name=body.get("name"), price=body.get("price"),
                                 responsible_id=body.get("responsible_user_id"), raw=_cf(body))
    except C.CrmError as e:
        return _invalid(e)
    return {"ok": True, "changed": changed}


async def lead_move(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    was = sc.stages.get(lead.stage_id)
    try:
        changed = await C.move(session, sc, user, lead, int(body.get("pipeline_id") or 0), int(body.get("status_id") or 0),
                               _cf(body))
    except C.CrmError as e:
        return _invalid(e)
    out = {"ok": True, "changed": changed}
    st = sc.stages.get(lead.stage_id)
    if changed and was and was.kind == C.UNSORTED and st and st.kind == C.OPEN:
        await I.claim_platform(session, ctx, user, lead)
    if changed and st and st.code == "t_hired" and sc.code_of(lead.pipeline_id) == C.TEACHERS:
        out["hired"] = await I.hire_teacher(session, ctx, sc, user, lead)
    return out


async def lead_accept(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    try:
        await C.accept(session, sc, user, lead, body.get("status_id") or await I.accept_stage(session, sc, lead))
        await I.claim_platform(session, ctx, user, lead)
    except C.CrmError as e:
        raise _err(400, str(e)) from None
    return {"ok": True}


async def lead_decline(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    try:
        await C.decline(session, sc, user, lead, personal=bool(body.get("personal")))
    except C.CrmError as e:
        raise _err(400, str(e)) from None
    return {"ok": True}


async def lead_delete(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    lead.deleted = True
    await audit(session, user, "crm.lead.delete", "crm_lead", lead.id, {"name": lead.name})
    return {"ok": True}


async def lead_note(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    try:
        await C.add_note(session, user, lead, (body.get("text") or "")[:4000])
    except C.CrmError as e:
        raise _err(400, str(e)) from None
    return {"ok": True}


async def lead_task(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    try:
        t = await C.add_task(session, sc, user, lead, text=(body.get("text") or "")[:1000], due=body.get("due"),
                             type_=str(body.get("type") or "follow"), responsible_id=body.get("responsible_user_id"))
    except C.CrmError as e:
        raise _err(400, str(e)) from None
    return {"ok": True, "id": t.id}


async def lead_send(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    try:
        m = await I.send_reply(session, ctx, user, lead, (body.get("text") or "")[:4000])
    except C.CrmError as e:
        raise _err(400, str(e)) from None
    if m.status != "ok":
        return {"ok": False, "error": f"Yuborilmadi: {m.error}"}
    return {"ok": True, "id": m.id}


async def lead_platform(session, ctx, user, request, body):
    """Lidni platformaga o'quvchi (lid) qilib qo'shish — sinov darsi, o'qituvchi, to'lov shu yerda."""
    from ..services import people, phones

    sc = await _sc(session, ctx)
    lead = await _lead(session, sc, user, _id(request))
    if lead.user_id:
        return {"ok": True, "user_id": lead.user_id}
    if sc.code_of(lead.pipeline_id):
        raise _err(400, "Bu voronkadagi karta platformaga o'quvchi qilib qo'shilmaydi")
    c = await session.get(CrmContact, lead.contact_id) if lead.contact_id else None
    phone = (c.phones or [None])[0] if c else None
    st = await phones.find_student(session, phone) if phone else None
    if st is None:
        if not phone:
            raise _err(400, "Avval kontaktga telefon raqamini yozing")
        resp = sc.people.get(lead.responsible_id or 0)
        p = sc.pipeline(lead.pipeline_id)
        st, _ = await people.create_person(session, Role.STUDENT, (c.name if c else "") or lead.name, user, invite=False,
                                           phone=phone, tg_username=(c.telegram or "").lstrip("@") or None if c else None,
                                           source=C.text_of(sc, lead, "source") or C.CHANNELS.get(lead.channel or "", None),
                                           lang="ru" if p and p.lang == "ru" else "uz",
                                           sales_id=resp.id if resp and resp.role == Role.SALES else None)
    lead.user_id, lead.platform_status = st.id, st.status
    if c and not c.user_id:
        c.user_id = st.id
    await C.add_note(session, user, lead, f"Platformaga qo'shildi: {st.full_name} (#{st.id})")
    return {"ok": True, "user_id": st.id}


async def task_done(session, ctx, user, request, body):
    t = await session.get(CrmTask, _id(request))
    if t is None:
        raise _err(404, "Vazifa topilmadi")
    await C.complete_task(session, user, t, (body.get("result") or "")[:1000])
    return {"ok": True}


async def tasks(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    q = request.query
    resp = user.id if q.get("mine") == "1" else _qint(q.get("responsible"))
    items = await C.tasks_list(session, sc, done=q.get("done") == "1", responsible=resp, viewer=user)
    return {"items": items, "users": sc.staff_options(), "me": user.id}


# ================================================================ kontaktlar, chatlar
async def contacts(session, ctx, user, request, body):
    q = request.query
    return {"items": await C.contacts_list(session, (q.get("q") or "")[:80], sort=q.get("sort") or "", has=q.get("has") or "")}


async def contact_get(session, ctx, user, request, body):
    c = await session.get(CrmContact, _id(request))
    if c is None or c.deleted:
        raise _err(404, "Kontakt topilmadi")
    return await C.contact_card(session, await _sc(session, ctx), c)


async def contact_save(session, ctx, user, request, body):
    c = await session.get(CrmContact, _id(request))
    if c is None or c.deleted:
        raise _err(404, "Kontakt topilmadi")
    changed = await C.update_contact(session, user, c, name=body.get("name"), phones_text=body.get("phones"),
                                     telegram=body.get("telegram"), email=body.get("email"))
    return {"ok": True, "changed": changed}


async def chats(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    return {"items": await C.chats(session, sc, user, unread_only=request.query.get("unread") == "1")}


# ================================================================ hisobot
def _day(s: str | None, tz: str, end: bool = False) -> datetime | None:
    try:
        d = date.fromisoformat((s or "")[:10])
    except ValueError:
        return None
    if end:
        d += timedelta(days=1)
    return datetime.combine(d, datetime.min.time(), ZoneInfo(tz)).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


async def report(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    q = request.query
    return await C.report(session, sc, pipeline_id=_qint(q.get("pipeline")), start=_day(q.get("from"), ctx.tz),
                          end=_day(q.get("to"), ctx.tz, end=True), responsible=_qint(q.get("responsible")),
                          source=q.get("source") or "", course=q.get("course") or "")


# ================================================================ sozlamalar
async def settings(session, ctx, user, request, body):
    sc = await _sc(session, ctx)
    counts = dict((await session.execute(select(CrmLead.stage_id, func.count()).where(CrmLead.deleted.is_(False))
                                         .group_by(CrmLead.stage_id))).all())
    pipes = [{**p, "statuses": [{**s, "leads": counts.get(s["id"], 0)} for s in p["statuses"]]}
             for p in C.pipelines_json(sc, user)]
    fields = [{"id": f.id, "code": f.code, "name": f.name, "type": f.type, "section": f.section, "role": f.role,
               "options": list(f.options or []), "required": list(f.required or [])} for f in sc.fields]
    from ..services.core import get_setting

    integ = await I.integrations(session, ctx)
    if not can(user, "crm.settings"):  # webhook kalitlari — faqat rahbariyatga
        integ.update(form_url=None, form_key=None, meta_verify=None)
    return {"pipelines": pipes, "fields": fields, "integrations": integ,
            "own_only": bool(await get_setting(session, C.OWN_ONLY_KEY, True)), "types": list(C.FIELD_TYPES),
            "palette": list(C.PALETTE), "can_edit": can(user, "crm.settings")}


def _need_admin(user) -> None:
    if not can(user, "crm.settings"):
        raise _err(403, "Faqat rahbar, Umida yoki dasturchi o'zgartiradi")


async def set_pipeline(session, ctx, user, request, body):
    _need_admin(user)
    name = (body.get("name") or "").strip()[:120]
    pid = body.get("id")
    if pid:
        p = await session.get(CrmPipeline, int(pid))
        if p is None:
            raise _err(404, "Voronka topilmadi")
        if body.get("archive"):
            if p.is_main:
                raise _err(400, "Asosiy voronkani o'chirib bo'lmaydi")
            p.archived = True
            return {"ok": True}
        if p.code and (body.get("main") or body.get("lang")):
            raise _err(400, "Bu maxsus voronka — unga yangi lidlar tushmaydi (asosiy yoki til voronkasi bo'lmaydi)")
    else:
        if not name:
            raise _err(400, "Nomini yozing")
        n = await session.scalar(select(func.count()).select_from(CrmPipeline)) or 0
        p = CrmPipeline(name=name, sort=n)
        session.add(p)
        await session.flush()
        for i, (sn, color, kind, code) in enumerate((("Saralanmagan", "#c1c1c1", C.UNSORTED, None),
                                                     ("Yangi lead", "#99ccff", C.OPEN, "new"),
                                                     ("To'lov qildi", "#ccff66", C.WON, "won"),
                                                     ("Rad etildi", "#d5d8db", C.LOST, "lost"))):
            session.add(CrmStage(pipeline_id=p.id, name=sn, color=color, kind=kind, code=code, sort=i * 10 + (900 if kind in C.CLOSED else 0)))
    if name:
        p.name = name
    if "lang" in body:
        p.lang = (body.get("lang") or None) if body.get("lang") in ("ru", "uz", "en", None, "") else p.lang
    if body.get("main"):
        for other in await session.scalars(select(CrmPipeline)):
            other.is_main = other.id == p.id
    await session.flush()
    return {"ok": True, "id": p.id}


async def set_stage(session, ctx, user, request, body):
    _need_admin(user)
    sid = body.get("id")
    color = str(body.get("color") or "")
    if sid:
        st = await session.get(CrmStage, int(sid))
        if st is None or st.archived:
            raise _err(404, "Bosqich topilmadi")
        if body.get("delete"):
            if st.kind != C.OPEN:
                raise _err(400, "Saralanmagan, To'lov qildi va Rad etildi bosqichlari o'chirilmaydi")
            n = await session.scalar(select(func.count()).select_from(CrmLead).where(CrmLead.stage_id == st.id,
                                                                                    CrmLead.deleted.is_(False)))
            if n:
                raise _err(400, f"Bu bosqichda {n} ta lid bor — avval ularni boshqa bosqichga o'tkazing")
            st.archived = True
            return {"ok": True}
    else:
        pid = int(body.get("pipeline_id") or 0)
        if not await session.get(CrmPipeline, pid):
            raise _err(404, "Voronka topilmadi")
        last = await session.scalar(select(func.max(CrmStage.sort)).where(CrmStage.pipeline_id == pid,
                                                                          CrmStage.kind == C.OPEN)) or 0
        st = CrmStage(pipeline_id=pid, name="Yangi bosqich", kind=C.OPEN, sort=last + 5, color=C.PALETTE[0])
        session.add(st)
    name = (body.get("name") or "").strip()[:120]
    if name:
        st.name = name
    if color.startswith("#") and 4 <= len(color) <= 9:
        st.color = color
    await session.flush()
    return {"ok": True, "id": st.id}


async def order_stages(session, ctx, user, request, body):
    _need_admin(user)
    ids = [int(x) for x in body.get("ids") or []]
    stages = {s.id: s for s in await session.scalars(select(CrmStage).where(CrmStage.id.in_(ids)))}
    pos = 10
    for i in ids:
        s = stages.get(i)
        if s and s.kind == C.OPEN:
            s.sort = pos
            pos += 10
    return {"ok": True}


async def set_field(session, ctx, user, request, body):
    _need_admin(user)
    fid = body.get("id")
    if fid:
        f = await session.get(CrmField, int(fid))
        if f is None or f.archived:
            raise _err(404, "Maydon topilmadi")
        if body.get("delete"):
            f.archived = True
            return {"ok": True}
    else:
        ftype = body.get("type") or "text"
        if ftype not in C.FIELD_TYPES:
            raise _err(400, "Maydon turi noto'g'ri")
        last = await session.scalar(select(func.max(CrmField.sort))) or 0
        f = CrmField(name="Yangi maydon", type=ftype, sort=last + 10)
        session.add(f)
    name = (body.get("name") or "").strip()[:120]
    if name:
        f.name = name
    if body.get("section") is not None:
        f.section = (body.get("section") or "").strip()[:60] or "Asosiy"
    if f.type == "staff" and body.get("role") in (Role.TEACHER, Role.SALES, Role.ADMIN, None, ""):
        f.role = body.get("role") or None
    if f.type in ("select", "multiselect") and body.get("options") is not None:
        old = {int(o["id"]): o for o in f.options or []}
        nxt = max(old, default=0) + 1
        out = []
        for o in body.get("options") or []:
            v = str((o.get("value") if isinstance(o, dict) else o) or "").strip()[:120]
            if not v:
                continue
            oid = int(o["id"]) if isinstance(o, dict) and str(o.get("id") or "").isdigit() and int(o["id"]) in old else None
            if oid is None:
                oid, nxt = nxt, nxt + 1
            out.append({**old.get(oid, {}), "id": oid, "value": v})
        if not out:
            raise _err(400, "Kamida bitta variant yozing")
        f.options = out
    if body.get("required") is not None:
        f.required = [int(x) for x in body.get("required") or []] or None
    await session.flush()
    return {"ok": True, "id": f.id}


async def set_option(session, ctx, user, request, body):
    _need_admin(user)
    key = body.get("key")
    if key == "own_only":
        await put_setting(session, C.OWN_ONLY_KEY, bool(body.get("on")), user)
    elif key == "tg_keywords":
        raw = body.get("value") or ""
        raw = "\n".join(map(str, raw)) if isinstance(raw, list) else str(raw)  # ro'yxat yoki matn (vergul / qator)
        words = [w.strip() for w in raw.replace(",", "\n").splitlines() if w.strip()]
        await put_setting(session, I.TG_KEYWORDS_KEY, [w[:100] for w in words][:30], user)
    elif key == "rotate_form":
        await I.secret(session, I.FORM_KEY, rotate=True)
    elif key == "rotate_meta":
        await I.secret(session, I.META_VERIFY_KEY, rotate=True)
    else:
        raise _err(400, "Noma'lum sozlama")
    return {"ok": True}


async def meta_connect(session, ctx, user, request, body):
    _need_admin(user)
    try:
        return await I.meta_connect(session, ctx)
    except C.CrmError as e:
        raise _err(400, str(e)) from e


async def instagram_connect(session, ctx, user, request, body):
    """Instagram Direct: tokenni tekshirish va xabarlarga obuna (natija qadamma-qadam)."""
    _need_admin(user)
    if not instagram.on(ctx):
        raise _err(400, "Avval serverdagi .env ga INSTAGRAM_TOKEN yozing va bash deploy/update.sh qiling")
    return await instagram.connect(session, ctx)


def register(add) -> None:
    add("GET", "crm/board", board, "crm.view")
    add("POST", "crm/leads", lead_create, "crm.create")
    add("GET", "crm/leads/by-user/{id}", lead_by_user, "crm.view")
    add("GET", "crm/leads/{id}", lead_get, "crm.view")
    add("POST", "crm/leads/{id}", lead_save, "crm.edit")
    add("POST", "crm/leads/{id}/move", lead_move, "crm.move")
    add("POST", "crm/leads/{id}/accept", lead_accept, "crm.move")
    add("POST", "crm/leads/{id}/decline", lead_decline, "crm.move")
    add("POST", "crm/leads/{id}/delete", lead_delete, "crm.delete")
    add("POST", "crm/leads/{id}/note", lead_note, "crm.edit")
    add("POST", "crm/leads/{id}/task", lead_task, "crm.edit")
    add("POST", "crm/leads/{id}/send", lead_send, "crm.chats")
    add("POST", "crm/leads/{id}/platform", lead_platform, "crm.edit")
    add("POST", "crm/tasks/{id}/done", task_done, "crm.edit")
    add("GET", "crm/tasks", tasks, "crm.view")
    add("GET", "crm/contacts", contacts, "crm.contacts")
    add("GET", "crm/contacts/{id}", contact_get, "crm.contacts")
    add("POST", "crm/contacts/{id}", contact_save, "crm.contacts")
    add("GET", "crm/chats", chats, "crm.chats")
    add("GET", "crm/report", report, "crm.report")
    add("GET", "crm/settings", settings, ("crm.view", "crm.settings"))
    add("POST", "crm/settings/pipeline", set_pipeline, "crm.settings")
    add("POST", "crm/settings/stage", set_stage, "crm.settings")
    add("POST", "crm/settings/stages/order", order_stages, "crm.settings")
    add("POST", "crm/settings/field", set_field, "crm.settings")
    add("POST", "crm/settings/option", set_option, "crm.settings")
    add("POST", "crm/settings/meta_connect", meta_connect, "crm.settings")
    add("POST", "crm/settings/instagram", instagram_connect, "crm.settings")
