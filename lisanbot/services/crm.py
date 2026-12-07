"""CRM bo'limi: amoCRM yadrosi (lisanbot/crm) bilan platforma o'rtasidagi qatlam.

- amoCRM yadrosi sinxron (requests + SQLite) — bu yerda hammasi ``asyncio.to_thread`` orqali chaqiriladi.
- Fon ishi (scheduler): har ``CRM_SYNC_INTERVAL`` soniyada amoCRM bilan sinxron, platforma o'quvchilarini
  amoCRM lidlariga raqam bo'yicha bog'lash va **bitta voronka**: bot / jadval / qo'lda qo'shilgan yangi lidlar
  amoCRM'da ham yaratiladi (manba, kurs, Telegram, anketa javoblari bilan).
- Panel uchun ma'lumot: voronka (kanban), lid kartasi, kontaktlar, vazifalar, hisobot, sinxron holati.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..crm import analytics
from ..crm import lisan_layout as L
from ..crm import utils as U
from ..crm.amo_client import AmoAuthError, AmoClient, AmoError
from ..crm.db import Database, lead_from_row
from ..crm.schema import (
    READONLY_TYPES,
    Schema,
    display_value,
    input_value,
    is_header_field,
)
from ..crm.services import CrmService, ValidationError, note_text
from ..crm.sync import SyncEngine
from ..models import Role, StudentStatus, User
from . import phones
from .core import Ctx

log = logging.getLogger(__name__)

PUSH_PER_CYCLE = 10  # bir siklda amoCRM'da yaratiladigan platforma lidlari (7 so'rov/s cheklovi)
WON, LOST = L.STATUS_WON, L.STATUS_LOST


@dataclass
class Crm:
    db: Database
    schema: Schema
    client: Any
    engine: SyncEngine
    service: CrmService
    base_url: str
    demo: bool = False
    last_cycle: float = 0.0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    failures: dict[int, int] = field(default_factory=dict)  # platforma lidi → amoCRM'da yaratilmagan urinishlar


def setup(ctx: Ctx, client: Any, *, demo: bool = False, db_path: str | None = None) -> Crm:
    """CRM yadrosini ishga tushiradi (token bo'lsa — haqiqiy amoCRM, demo/testda — soxta mijoz)."""
    cfg = ctx.config
    U.set_timezone(cfg.crm_timezone)
    path = Path(db_path or cfg.crm_db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = Database(str(path))
    schema = Schema(db)
    engine = SyncEngine(db, client, schema)
    crm = Crm(db=db, schema=schema, client=client, engine=engine,
              service=CrmService(db, schema, engine, client, None),
              base_url=f"https://{cfg.amo_subdomain or 'demo'}.{cfg.amo_domain}", demo=demo)
    ctx.extra["crm"] = crm
    return crm


def get(ctx: Ctx) -> Crm | None:
    crm = ctx.extra.get("crm")
    if crm is not None:
        return crm
    cfg = ctx.config
    if not (cfg.amo_token and cfg.amo_subdomain):
        return None
    return setup(ctx, AmoClient(cfg.amo_subdomain, cfg.amo_token, cfg.amo_domain))


async def call(fn, *a, **kw):
    return await asyncio.to_thread(fn, *a, **kw)


def iso(ts: int | None) -> str | None:
    if not ts:
        return None
    return datetime.fromtimestamp(int(ts), UTC).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"


def label(name: str | None) -> str:
    return (name or "").strip().strip("*").strip().rstrip(":").strip()


# ================================================================ xodim ↔ amoCRM foydalanuvchisi
def amo_user_for(crm: Crm, name: str | None) -> int | None:
    """Platformadagi xodim ismi → amoCRM foydalanuvchisi (Durdona ↔ Durdona). Topilmasa — None."""
    n = (name or "").strip().casefold()
    if not n:
        return None
    users = crm.schema.users()
    for uid, u in users.items():
        if (u.get("name") or "").strip().casefold() == n:
            return uid
    first = n.split()[0]
    for uid, u in users.items():
        un = (u.get("name") or "").strip().casefold()
        if un and (un.split()[0] == first):
            return uid
    return None


def manager_enum_for(crm: Crm, name: str | None) -> int | None:
    f = crm.schema.field(L.F.SALES_MANAGER)
    return enum_match(f, name) if f else None


def enum_match(field: dict | None, text: str | None) -> int | None:
    """Matnni ro'yxat qiymatiga moslaydi: aynan → boshlanishi → umumiy so'z (Truck Drivers ↔ English for truck drivers)."""
    t = (text or "").strip().casefold()
    if not field or not t:
        return None
    enums = [(int(e["id"]), (e.get("value") or "").casefold()) for e in field.get("enums") or []]
    for eid, v in enums:
        if v == t:
            return eid
    for eid, v in enums:
        if v.startswith(t) or t.startswith(v):
            return eid
    stop = {"english", "for", "the", "u.s.", "us", "kurs", "course", "ingliz", "tili"}
    words = {w.strip(".,") for w in t.split()} - stop
    for eid, v in enums:
        if words & ({w.strip(".,") for w in v.split()} - stop):
            return eid
    return None


# ================================================================ telefon → amoCRM lidi
def phone_index(crm: Crm) -> dict[str, int]:
    """Oxirgi 9 raqam → amoCRM lidi (ochiq lid afzal, keyin eng yangisi)."""
    rows = crm.db.all("""SELECT lc.lead_id, c.phones, l.status_id, l.updated_at FROM lead_contacts lc
                         JOIN contacts c ON c.id=lc.contact_id JOIN leads l ON l.id=lc.lead_id
                         WHERE l.is_deleted=0 AND c.is_deleted=0""")
    best: dict[str, tuple[int, int, int]] = {}
    for r in rows:
        rank = (1 if r["status_id"] in (WON, LOST) else 0, -(r["updated_at"] or 0))
        for p in U.jload(r["phones"], []) or []:
            t = phones.tail(p)
            if t and (t not in best or rank < best[t][:2]):
                best[t] = (*rank, r["lead_id"])
    return {t: v[2] for t, v in best.items()}


async def link_students(session: AsyncSession, crm: Crm) -> int:
    """Platformadagi o'quvchi/lidni amoCRM lidiga raqam bo'yicha bog'laydi (User.amo_lead_id)."""
    idx = await call(phone_index, crm)
    if not idx:
        return 0
    n = 0
    rows = await session.scalars(select(User).where(User.role == Role.STUDENT, User.amo_lead_id.is_(None),
                                                    User.phone.is_not(None)))
    for u in rows:
        lid = idx.get(phones.tail(u.phone) or "")
        if lid:
            u.amo_lead_id = lid
            n += 1
    return n


# ================================================================ bitta voronka: platforma → amoCRM
def _stage_for(crm: Crm, pipeline_id: int, source: str | None) -> int | None:
    p = crm.schema.pipeline(pipeline_id)
    if not p:
        return None
    open_ = [s for s in p["statuses"] if s["type"] != 1 and s["id"] not in (WON, LOST)]
    by = {s["name"].strip().casefold(): s["id"] for s in open_}
    src = (source or "").strip().casefold()
    for key, names in (("instagram", ("instagram", "инстаграм")), ("facebook", ("instagram", "инстаграм")),
                       ("telegram", ("telegram", "телеграм"))):
        if src == key:
            for n in names:
                if n in by:
                    return by[n]
    for n in ("yangi lead", "новый лид"):
        if n in by:
            return by[n]
    return open_[0]["id"] if open_ else None


SOURCE_ALIASES = {"tavsiya": "Tanish orqali", "tanish": "Tanish orqali", "referral": "Tanish orqali",
                  "facebook": "Target", "tiktok": "Target", "meta": "Target", "youtube": "Target", "google": "Target"}


async def _lead_payload(session: AsyncSession, ctx: Ctx, crm: Crm, u: User) -> tuple[dict, str]:
    from ..models import Course
    from . import leadfeed

    s = crm.schema
    pipeline_id = L.PIPELINE_RUS if (u.lang == "ru" and s.pipeline(L.PIPELINE_RUS)) else (s.main_pipeline_id() or L.PIPELINE_UZB)
    cf: dict[str, Any] = {}

    def put(fid: int, text: str | None, alias: dict | None = None) -> None:
        f = s.field(fid)
        if not f or not text:
            return
        eid = enum_match(f, text) or enum_match(f, (alias or {}).get(text.strip().casefold()))
        if f["type"] in ("select", "radiobutton"):
            if eid:
                cf[str(fid)] = str(eid)
        else:
            cf[str(fid)] = text

    put(L.F.SOURCE, u.source, SOURCE_ALIASES)
    if u.course_id:
        c = await session.get(Course, u.course_id)
        put(L.F.COURSE, c.name if c else None)
    put(L.F.LEVEL, getattr(u, "level", None))
    if u.tg_username:
        put(L.F.TELEGRAM, "@" + u.tg_username.lstrip("@"))
    if getattr(u, "state", None):
        put(L.F.ADDRESS, u.state)
    sales = await session.get(User, u.sales_id) if u.sales_id else None
    if sales:
        put(L.F.SALES_MANAGER, sales.full_name)
    resp = amo_user_for(crm, sales.full_name) if sales else None
    # anketa / reklama ma'lumoti — izoh bo'lib yoziladi
    lines = [f"Platformadan keldi · manba: {u.source or '—'}"]
    try:
        org = await leadfeed.lead_origin(session, u.id)
    except Exception:  # noqa: BLE001 — izohsiz ham lid yaratilsin
        org = []
    if org:
        o = org[0]
        bits = [x for x in (o.get("campaign"), o.get("adset"), o.get("ad")) if x]
        if bits:
            lines.append("Reklama: " + " · ".join(bits))
        if o.get("form"):
            lines.append(f"Forma: {o['form']}")
        for k, v in (o.get("answers") or {}).items():
            lines.append(f"{k}: {v}")
    payload = {"name": u.full_name or "Lid", "contact_name": u.full_name or "Lid", "phone": u.phone or "",
               "telegram": ("@" + u.tg_username.lstrip("@")) if u.tg_username else "", "pipeline_id": pipeline_id,
               "status_id": _stage_for(crm, pipeline_id, u.source), "responsible_user_id": resp, "cf_raw": cf,
               "actor": "Lisan platforma"}
    return payload, "\n".join(lines)


async def push_platform_leads(session: AsyncSession, ctx: Ctx, crm: Crm, now: datetime) -> int:
    """CRM ulangandan keyin platformada paydo bo'lgan lidlar (bot, jadval, qo'lda) amoCRM'da ham yaratiladi."""
    since = int(crm.db.get_meta("platform_since", "0") or 0)
    if not since or not crm.schema.pipelines():
        return 0
    since_dt = datetime.fromtimestamp(since, UTC).replace(tzinfo=None)
    rows = list(await session.scalars(
        select(User).where(User.role == Role.STUDENT, User.amo_lead_id.is_(None), User.phone.is_not(None),
                           User.is_active.is_(True), User.status.in_(StudentStatus.PIPELINE),
                           User.created_at >= since_dt).order_by(User.id).limit(PUSH_PER_CYCLE * 3)))
    if not rows:
        return 0
    idx = await call(phone_index, crm)
    made = 0
    for u in rows:
        if made >= PUSH_PER_CYCLE or crm.failures.get(u.id, 0) >= 5:
            continue
        lid = idx.get(phones.tail(u.phone) or "")
        if lid:  # bu raqam amoCRM'da bor (masalan Instagram chatidan) — yangisini yaratmaymiz
            u.amo_lead_id = lid
            continue
        payload, note = await _lead_payload(session, ctx, crm, u)
        try:
            new_id = await call(crm.service.create_lead, **payload)
        except (ValidationError, AmoError) as e:
            crm.failures[u.id] = crm.failures.get(u.id, 0) + 1
            log.warning("amoCRM'da lid yaratilmadi (%s): %s", u.id, e)
            continue
        u.amo_lead_id = new_id
        made += 1
        try:
            await call(crm.service.add_note, new_id, note)
        except (ValidationError, AmoError):
            pass
    return made


# ================================================================ fon ishi
async def job(session: AsyncSession, ctx: Ctx, now: datetime) -> None:
    crm = get(ctx)
    if crm is None:
        return
    t = time.monotonic()
    if crm.last_cycle and t - crm.last_cycle < ctx.config.crm_sync_interval:
        return
    crm.last_cycle = t
    await cycle(session, ctx, crm, now)


async def cycle(session: AsyncSession, ctx: Ctx, crm: Crm, now: datetime) -> dict:
    async with crm.lock:
        try:
            res = await call(crm.engine.cycle)
        except AmoAuthError as e:
            await _alert(session, crm, str(e), now)
            return {"error": str(e)}
        except Exception as e:  # noqa: BLE001 — internet uzilishi va h.k.: keyingi siklda qayta urinadi
            log.warning("CRM sinxron xatosi: %s", e)
            return {"error": str(e)}
    if not crm.db.get_meta("platform_since"):
        crm.db.set_meta("platform_since", int(now.replace(tzinfo=UTC).timestamp()))
    res["linked"] = await link_students(session, crm)
    res["created"] = await push_platform_leads(session, ctx, crm, now)
    if res["created"]:
        res["linked"] += await link_students(session, crm)
    return res


async def _alert(session: AsyncSession, crm: Crm, msg: str, now: datetime) -> None:
    from .core import notify_roles

    await notify_roles(session, [Role.OWNER, Role.DEVELOPER],
                       f"⚠️ amoCRM ulanmadi: {msg}\nServerdagi .env → AMO_TOKEN ni yangilang (amoCRM → Интеграции → "
                       f"«Ключи и доступы»).", dedup=f"amo_auth:{now.date()}")


# ================================================================ panel uchun ma'lumot
def _status_json(s: dict) -> dict:
    return {"id": s["id"], "name": s["name"], "color": s.get("color"), "type": s.get("type", 0),
            "closed": s["id"] in (WON, LOST), "won": s["id"] == WON}


def pipelines_json(crm: Crm) -> list[dict]:
    return [{"id": p["id"], "name": p["name"], "main": bool(p["is_main"]),
             "statuses": [_status_json(s) for s in p["statuses"]]} for p in crm.schema.pipelines()]


def _enums(f: dict | None) -> list[dict]:
    return [{"id": e["id"], "value": e["value"]} for e in (f or {}).get("enums") or []]


def board(crm: Crm, pipeline_id: int | None, *, q: str = "", manager: str = "", course: str = "",
          responsible: str = "", closed_days: int = 30) -> dict:
    pid = pipeline_id or crm.schema.main_pipeline_id()
    cols = crm.service.kanban(pid, q=q, manager=manager, course=course, responsible=responsible,
                              closed_days=closed_days, per_column=150) if pid else []
    now = U.now_ts()
    tasks: dict[int, dict] = {}
    for r in crm.db.all("""SELECT entity_id, MIN(complete_till) due, COUNT(*) n FROM tasks
                           WHERE entity_type='leads' AND is_completed=0 GROUP BY entity_id"""):
        tasks[r["entity_id"]] = {"due": iso(r["due"]), "late": (r["due"] or 0) < now, "n": r["n"]}
    out = []
    for c in cols:
        leads = []
        for x in c["leads"]:
            ct = x.get("contact") or {}
            leads.append({"id": x["id"], "name": x["name"], "price": x["price"], "badges": x["badges"],
                          "pending": x["pending"], "responsible": x["responsible"],
                          "contact": ct.get("name"), "phone": (ct.get("phones") or [None])[0],
                          "telegram": ct.get("telegram"), "updated_at": iso(x["updated_at"]),
                          "created_at": iso(x["created_at"]), "task": tasks.get(x["id"])})
        out.append({**_status_json(c["status"]), "count": c["count"], "sum": c["sum"], "more": c["more"], "leads": leads})
    return {"pipeline_id": pid, "pipelines": pipelines_json(crm), "columns": out,
            "managers": _enums(crm.schema.field(L.F.SALES_MANAGER)), "courses": _enums(crm.schema.field(L.F.COURSE)),
            "sources": _enums(crm.schema.field(L.F.SOURCE)),
            "fids": {"course": L.F.COURSE, "source": L.F.SOURCE, "manager": L.F.SALES_MANAGER},
            "users": [{"id": i, "name": u["name"]} for i, u in crm.schema.users().items() if u.get("is_active", 1)]}


def _field_json(f: dict, vals: list | None, readonly: bool) -> dict:
    ro = readonly or f["type"] in READONLY_TYPES
    v = None if ro else input_value(f, vals)
    return {"id": f["id"], "name": label(f["name"]), "type": f["type"], "value": v, "display": display_value(f, vals),
            "enums": _enums(f), "readonly": ro, "code": f.get("code"),
            "required": [{"pipeline_id": int(r.get("pipeline_id", 0)), "status_id": int(r.get("status_id", 0))}
                         for r in f.get("required") or []]}


def lead_card(crm: Crm, lead_id: int) -> dict | None:
    lead = crm.db.lead(lead_id)
    if not lead:
        try:
            crm.engine.refresh_lead(lead_id)
        except AmoError:
            pass
        lead = crm.db.lead(lead_id)
    if not lead or lead["is_deleted"]:
        return None
    sections = []
    for s in crm.schema.lead_sections():
        items = []
        for f in s["fields"]:
            vals = lead["cf"].get(str(f["id"]))
            if s.get("readonly") and not vals:
                continue
            items.append(_field_json(f, vals, bool(s.get("readonly"))))
        if items:
            sections.append({"title": label(s["title"]), "readonly": bool(s.get("readonly")), "items": items})
    st = crm.schema.status(lead["pipeline_id"], lead["status_id"]) or {"id": lead["status_id"], "name": "?"}
    notes = [{"id": n["id"], "text": n["display"], "type": n["note_type"], "author": n["author"],
              "at": iso(n["created_at"]), "pending": n["pending"]} for n in crm.service.lead_notes(lead_id)]
    tasks = [task_json(t) for t in crm.service.lead_tasks(lead_id)]
    contacts = [{"id": c["id"], "name": c["name"], "phones": c["phones"], "emails": c["emails"],
                 "telegram": c["telegram"], "main": bool(c.get("is_main"))} for c in crm.db.lead_contacts(lead_id)]
    outbox = [{"id": o["id"], "op": o["op"], "status": o["status"], "error": o["error"], "at": iso(o["created_at"])}
              for o in crm.db.outbox_items(("pending", "error", "conflict"), entity_id=lead_id, entity="leads")]
    return {"id": lead["id"], "name": lead["name"], "price": int(lead["price"] or 0), "pipeline_id": lead["pipeline_id"],
            "status": _status_json(st), "responsible_user_id": lead["responsible_user_id"],
            "responsible": crm.schema.user_name(lead["responsible_user_id"]), "created_at": iso(lead["created_at"]),
            "updated_at": iso(lead["updated_at"]), "closed_at": iso(lead["closed_at"]), "pending": bool(lead["pending"]),
            "tags": lead.get("tags") or [], "sections": sections, "contacts": contacts, "notes": notes, "tasks": tasks,
            "outbox": outbox, "amo_url": f"{crm.base_url}/leads/detail/{lead['id']}",
            "task_types": [{"id": i, "name": t["name"]} for i, t in crm.schema.task_types().items()]}


def task_json(t: dict) -> dict:
    return {"id": t["id"], "text": t["text"], "type": t["type_name"], "due": iso(t["complete_till"]),
            "done": bool(t["is_completed"]), "result": t.get("result"), "responsible": t["responsible"],
            "responsible_user_id": t.get("responsible_user_id"), "late": t["overdue"], "today": t["today"],
            "lead_id": t["entity_id"] if t.get("entity_type") == "leads" else None, "lead": t.get("lead_name"),
            "pending": bool(t.get("pending")) or t["id"] < 0}


def tasks_list(crm: Crm, *, done: bool = False, responsible: str = "") -> list[dict]:
    return [task_json(t) for t in crm.service.tasks(include_completed=done, responsible=responsible)]


def contacts_list(crm: Crm, q: str = "") -> list[dict]:
    return [{"id": c["id"], "name": c["name"], "phones": c["phones"], "emails": c["emails"], "telegram": c["telegram"],
             "leads": c["lead_count"], "updated_at": iso(c["updated_at"]), "pending": bool(c["pending"])}
            for c in crm.service.contacts(q, limit=300)]


def contact_card(crm: Crm, contact_id: int) -> dict | None:
    c = crm.db.contact(contact_id)
    if not c or c["is_deleted"]:
        return None
    leads = [{"id": x["id"], "name": x["name"], "status": x["status_name"], "price": x["price"],
              "updated_at": iso(x["updated_at"])} for x in crm.service.contact_leads(contact_id)]
    return {"id": c["id"], "name": c["name"], "phones": c["phones"], "emails": c["emails"], "telegram": c["telegram"],
            "pending": bool(c["pending"]), "leads": leads, "amo_url": f"{crm.base_url}/contacts/detail/{c['id']}"}


def report(crm: Crm, pipeline_id: int | None, date_from: int | None, date_to: int | None) -> dict:
    d = analytics.dashboard(crm.db, crm.schema, pipeline_id=pipeline_id, date_from=date_from, date_to=date_to)
    for r in d["upcoming_trials"]:
        r["when"] = iso(r["when"])
    for r in d["ending"]:
        r["end"] = iso(r["end"])
    d["loss_reasons"] = [{"name": n, "count": c} for n, c in d["loss_reasons"]]
    d["teachers"] = [{"name": n, "count": c} for n, c in d["teachers"]]
    d["pipelines"] = pipelines_json(crm)
    return d


def sync_info(crm: Crm, ctx: Ctx) -> dict:
    st = crm.service.sync_status()
    items = []
    for o in crm.db.outbox_items(("pending", "error", "conflict"), limit=100):
        name = ""
        if o["entity"] == "leads":
            row = crm.db.one("SELECT name FROM leads WHERE id=?", (o["entity_id"],))
            name = row["name"] if row else ""
        items.append({"id": o["id"], "entity": o["entity"], "entity_id": o["entity_id"], "name": name,
                      "op": o["op"], "status": o["status"], "error": o["error"], "actor": o["actor"],
                      "attempts": o["attempts"], "at": iso(o["created_at"])})
    log_rows = [{"kind": r["kind"], "ok": bool(r["ok"]), "at": iso(r["finished_at"]),
                 "details": (r["details"] or "")[:300]}
                for r in crm.db.all("SELECT * FROM sync_log ORDER BY id DESC LIMIT 12")]
    base = (ctx.config.public_base_url or "").rstrip("/")
    hook = f"{base}/webhooks/amocrm/{ctx.config.crm_webhook_secret}" if base and ctx.config.crm_webhook_secret else None
    return {**{k: v for k, v in st.items() if not k.startswith("last_") or k == "last_error"},
            "last_sync_at": iso(st["last_sync_at"]), "last_full_sync_at": iso(st["last_full_sync_at"]),
            "outbox": items, "log": log_rows, "webhook_url": hook, "demo": crm.demo, "amo_url": crm.base_url,
            "interval": ctx.config.crm_sync_interval}


def outbox_action(crm: Crm, item_id: int, action: str) -> str:
    row = crm.db.one("SELECT * FROM outbox WHERE id=?", (item_id,))
    if not row:
        raise ValueError("Yozuv topilmadi")
    item = dict(row)
    item["payload"] = U.jload(item["payload"], {})
    if action == "discard":
        crm.db.set_outbox_status(item_id, "discarded")
        if item["entity"] == "leads":
            try:
                crm.engine.refresh_lead(item["entity_id"])
            except AmoError:
                pass
        crm.db.refresh_pending_flags()
        return "discarded"
    if action not in ("retry", "force"):
        raise ValueError("Noma'lum amal")
    res = crm.engine.push_item(item, force=action == "force")
    crm.db.refresh_pending_flags()
    return res


def platform_view(u: User | None) -> dict | None:
    if u is None:
        return None
    return {"id": u.id, "name": u.full_name, "status": u.status, "phone": u.phone, "source": u.source,
            "tg": bool(u.tg_id)}


__all__ = [
    "AmoAuthError",
    "AmoError",
    "Crm",
    "ValidationError",
    "board",
    "call",
    "contact_card",
    "contacts_list",
    "cycle",
    "get",
    "is_header_field",
    "job",
    "lead_card",
    "lead_from_row",
    "note_text",
    "outbox_action",
    "report",
    "setup",
    "sync_info",
    "tasks_list",
]
