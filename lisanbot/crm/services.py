"""CRM bo'limining biznes amallari: lidni o'zgartirish, bosqichga o'tkazish, izoh, vazifa, kontakt.

Har bir o'zgarish: (1) tekshiriladi, (2) mahalliy bazaga yoziladi, (3) navbatga qo'yiladi,
(4) darhol amoCRM'ga yuborishga harakat qilinadi. Internet bo'lmasa — fon jarayoni keyin yuboradi.
"""
from __future__ import annotations

import logging
from typing import Any

from . import lisan_layout as L
from .amo_client import AmoAuthError, AmoError
from .db import Database
from .schema import (
    READONLY_TYPES,
    Schema,
    api_values,
    display_value,
    is_header_field,
    normalize,
    values_from_input,
)
from .sync import SyncEngine, apply_changes_locally
from .utils import jload, now_ts

log = logging.getLogger("lisan_crm.services")


class ValidationError(Exception):
    def __init__(self, message: str, missing: list[dict] | None = None):
        super().__init__(message)
        self.missing = missing or []


class CrmService:
    def __init__(self, db: Database, schema: Schema, engine: SyncEngine, client, settings):
        self.db = db
        self.schema = schema
        self.engine = engine
        self.client = client
        self.settings = settings

    # ============================================================ LIDLAR
    def get_lead(self, lead_id: int) -> dict:
        lead = self.db.lead(lead_id)
        if not lead or lead["is_deleted"]:
            raise ValidationError("Lid topilmadi yoki amoCRM'da o'chirilgan")
        return lead

    def update_lead(self, lead_id: int, *, name: str | None = None, price: Any = None,
                    responsible_user_id: Any = None, status: tuple[int, int] | None = None,
                    cf_raw: dict[str, Any] | None = None, actor: str | None = None,
                    push_now: bool = True) -> dict:
        lead = self.get_lead(lead_id)
        changes: dict[str, Any] = {}

        if name is not None and name.strip() and name.strip() != (lead["name"] or ""):
            changes["name"] = {"old": lead["name"], "new": name.strip()}
        if price is not None and str(price).strip() != "":
            try:
                p = int(float(str(price).replace(" ", "").replace(",", ".")))
            except ValueError:
                raise ValidationError("Byudjet raqam bo'lishi kerak")
            if p != int(lead["price"] or 0):
                changes["price"] = {"old": int(lead["price"] or 0), "new": p}
        if responsible_user_id not in (None, ""):
            r = int(responsible_user_id)
            if r != (lead["responsible_user_id"] or 0):
                if r not in self.schema.users():
                    raise ValidationError("Bunday foydalanuvchi yo'q")
                changes["responsible_user_id"] = {"old": lead["responsible_user_id"], "new": r}

        cf_changes: dict[str, Any] = {}
        errors: list[str] = []
        for fid, raw in (cf_raw or {}).items():
            field = self.schema.field(int(fid), "leads")
            if not field or field["type"] in READONLY_TYPES or is_header_field(field):
                continue
            try:
                new_vals = values_from_input(field, raw)
            except ValueError as exc:
                errors.append(str(exc) or f"{field['name']}: noto'g'ri qiymat")
                continue
            old_vals = lead["cf"].get(str(fid))
            if normalize(new_vals) != normalize(old_vals):
                cf_changes[str(fid)] = {"old": old_vals, "new": new_vals}
        if errors:
            raise ValidationError("; ".join(errors))
        if cf_changes:
            changes["cf"] = cf_changes

        if status is not None:
            new_p, new_s = int(status[0]), int(status[1])
            if [new_p, new_s] != [lead["pipeline_id"], lead["status_id"]]:
                self._check_status_move(lead, new_p, new_s, cf_changes)
                changes["status"] = {"old": [lead["pipeline_id"], lead["status_id"]], "new": [new_p, new_s]}

        if not changes:
            return {"changed": False}

        apply_changes_locally(lead, changes)
        self.db.save_local_lead(lead, pending=True)
        item_id = self.db.enqueue("leads", lead_id, "update_lead", {"changes": changes},
                                  lead["updated_at"], actor)
        result = self._push_now("leads", lead_id) if push_now else "pending"
        return {"changed": True, "outbox_id": item_id, "push": result}

    def move_lead(self, lead_id: int, pipeline_id: int, status_id: int,
                  cf_raw: dict[str, Any] | None = None, actor: str | None = None) -> dict:
        return self.update_lead(lead_id, status=(pipeline_id, status_id), cf_raw=cf_raw, actor=actor)

    def _check_status_move(self, lead: dict, pipeline_id: int, status_id: int, cf_changes: dict) -> None:
        target = self.schema.status(pipeline_id, status_id)
        if not target:
            raise ValidationError("Bunday bosqich yo'q")
        if target["type"] == 1:
            raise ValidationError("«Неразобранное» bosqichiga qo'lda o'tkazib bo'lmaydi")
        current = self.schema.status(lead["pipeline_id"], lead["status_id"])
        if current and current["type"] == 1:
            raise ValidationError("Bu lid hali «Неразобранное»da. Avval uni amoCRM'da qabul qiling.")
        missing = []
        for f in self.schema.required_fields_for(pipeline_id, status_id):
            vals = cf_changes[str(f["id"])]["new"] if str(f["id"]) in cf_changes else lead["cf"].get(str(f["id"]))
            if not vals:
                missing.append(f)
        if missing:
            raise ValidationError(
                "Bu bosqichga o'tkazish uchun quyidagilarni to'ldiring: " + ", ".join(f["name"] for f in missing),
                missing=missing)

    def create_lead(self, *, name: str, contact_name: str, phone: str = "", telegram: str = "",
                    pipeline_id: int | None = None, status_id: int | None = None,
                    price: Any = None, responsible_user_id: Any = None,
                    cf_raw: dict[str, Any] | None = None, actor: str | None = None) -> int:
        """Yangi lid + kontakt. Bu amal darhol amoCRM'da yaratiladi (internet kerak)."""
        if not (name or contact_name).strip():
            raise ValidationError("Lid nomi yoki kontakt ismi kerak")
        pipeline_id = int(pipeline_id or self.schema.main_pipeline_id())
        pipeline = self.schema.pipeline(pipeline_id)
        if not pipeline:
            raise ValidationError("Voronka topilmadi")
        if not status_id:
            first = next((s for s in pipeline["statuses"] if s["type"] != 1 and s["id"] not in (142, 143)), None)
            status_id = first["id"] if first else None
        lead: dict[str, Any] = {"name": (name or contact_name).strip(), "pipeline_id": pipeline_id}
        if status_id:
            lead["status_id"] = int(status_id)
        if price not in (None, ""):
            lead["price"] = int(float(price))
        if responsible_user_id not in (None, ""):
            lead["responsible_user_id"] = int(responsible_user_id)
        cfv = []
        for fid, raw in (cf_raw or {}).items():
            field = self.schema.field(int(fid), "leads")
            if not field or field["type"] in READONLY_TYPES or is_header_field(field):
                continue
            vals = values_from_input(field, raw)
            if vals:
                cfv.append({"field_id": int(fid), "values": api_values(field, vals)})
        if cfv:
            lead["custom_fields_values"] = cfv

        contact: dict[str, Any] = {"first_name": (contact_name or name).strip()}
        ccf = []
        if phone.strip():
            ccf.append({"field_code": "PHONE", "values": [{"value": phone.strip(), "enum_code": "MOB"}]})
        tg_field = self._contact_telegram_field()
        if telegram.strip() and tg_field:
            tg_vals = values_from_input(tg_field, telegram)
            ccf.append({"field_id": tg_field["id"], "values": api_values(tg_field, tg_vals)})
        if ccf:
            contact["custom_fields_values"] = ccf
        lead["_embedded"] = {"contacts": [contact]}

        try:
            created = self.client.create_leads_complex([lead])
        except AmoError as exc:
            raise ValidationError(f"amoCRM'da yaratib bo'lmadi: {exc}")
        if not created:
            raise ValidationError("amoCRM javob qaytarmadi")
        new_id = int(created[0]["id"])
        if actor:
            try:
                self.client.add_lead_note(new_id, f"Lid Lisan platformasidan yaratildi — {actor}")
            except AmoError:
                pass
        self.engine.refresh_lead(new_id)
        return new_id

    def _contact_telegram_field(self) -> dict | None:
        return next((f for f in self.schema.fields("contacts") if "telegram" in f["name"].lower()), None)

    # ============================================================ IZOHLAR
    def add_note(self, lead_id: int, text: str, actor: str | None = None) -> dict:
        self.get_lead(lead_id)
        text = (text or "").strip()
        if not text:
            raise ValidationError("Izoh bo'sh")
        if actor:
            text = f"{text}\n— {actor}"
        item_id = self.db.enqueue("leads", lead_id, "add_note", {"text": text}, None, actor)
        with self.db.write() as c:
            c.execute("""INSERT INTO notes(id,entity_type,entity_id,note_type,text,params,created_by,created_at)
                         VALUES(?,?,?,?,?,?,?,?)""", (-item_id, "leads", lead_id, "common", text, "{}", None, now_ts()))
        return {"outbox_id": item_id, "push": self._push_now("leads", lead_id)}

    def lead_notes(self, lead_id: int) -> list[dict]:
        try:
            self.engine.sync_lead_notes(lead_id)
        except AmoError as exc:  # token yoki internet muammosi — keshdagi izohlar ko'rsatiladi
            log.info("Izohlar yangilanmadi (offline?): %s", exc)
        rows = self.db.all("""SELECT * FROM notes WHERE entity_type='leads' AND entity_id=?
                              ORDER BY created_at DESC, id DESC LIMIT 200""", (lead_id,))
        out = []
        for r in rows:
            d = dict(r)
            d["params"] = jload(d["params"], {})
            d["display"] = note_text(d)
            d["author"] = self.schema.user_name(d["created_by"])
            d["pending"] = d["id"] < 0
            out.append(d)
        return out

    # ========================================================== VAZIFALAR
    def create_task(self, lead_id: int, text: str, due_ts: int, task_type_id: int = 1,
                    responsible_user_id: int | None = None, actor: str | None = None) -> dict:
        self.get_lead(lead_id)
        if not (text or "").strip():
            raise ValidationError("Vazifa matni bo'sh")
        if not due_ts:
            raise ValidationError("Muddatni kiriting")
        payload = {"text": text.strip(), "complete_till": int(due_ts), "task_type_id": int(task_type_id or 1),
                   "responsible_user_id": int(responsible_user_id) if responsible_user_id else None}
        item_id = self.db.enqueue("leads", lead_id, "create_task", payload, None, actor)
        with self.db.write() as c:
            c.execute("""INSERT INTO tasks(id,entity_type,entity_id,task_type_id,text,complete_till,is_completed,
                         responsible_user_id,created_at,updated_at,pending) VALUES(?,?,?,?,?,?,0,?,?,?,1)""",
                      (-item_id, "leads", lead_id, payload["task_type_id"], payload["text"], payload["complete_till"],
                       payload["responsible_user_id"], now_ts(), now_ts()))
        return {"outbox_id": item_id, "push": self._push_now("leads", lead_id)}

    def complete_task(self, task_id: int, result: str = "", actor: str | None = None) -> dict:
        task = self.db.one("SELECT * FROM tasks WHERE id=?", (task_id,))
        if not task:
            raise ValidationError("Vazifa topilmadi")
        if task_id < 0:
            raise ValidationError("Bu vazifa hali amoCRM'ga yuborilmagan, biroz kuting")
        with self.db.write() as c:
            c.execute("UPDATE tasks SET is_completed=1, result=?, pending=1 WHERE id=?", (result or None, task_id))
        item_id = self.db.enqueue("tasks", task_id, "complete_task", {"result": (result or "").strip()}, None, actor)
        return {"outbox_id": item_id, "push": self._push_now("tasks", task_id)}

    # ========================================================= KONTAKTLAR
    def update_contact(self, contact_id: int, *, name: str | None = None, phones: str | None = None,
                       telegram: str | None = None, actor: str | None = None) -> dict:
        ct = self.db.contact(contact_id)
        if not ct or ct["is_deleted"]:
            raise ValidationError("Kontakt topilmadi")
        changes: dict[str, Any] = {}
        if name is not None and name.strip() and name.strip() != ct["name"]:
            changes["name"] = {"old": ct["name"], "new": name.strip()}
        cf: dict[str, Any] = {}
        if phones is not None:
            pf = next((f for f in self.schema.fields("contacts") if f.get("code") == "PHONE"), None)
            if pf:
                new_vals = values_from_input(pf, phones)
                old_vals = ct["cf"].get(str(pf["id"]))
                if normalize(new_vals) != normalize(old_vals):
                    cf[str(pf["id"])] = {"old": old_vals, "new": new_vals}
        if telegram is not None:
            tf = self._contact_telegram_field()
            if tf:
                new_vals = values_from_input(tf, telegram)
                old_vals = ct["cf"].get(str(tf["id"]))
                if normalize(new_vals) != normalize(old_vals):
                    cf[str(tf["id"])] = {"old": old_vals, "new": new_vals}
        if cf:
            changes["cf"] = cf
        if not changes:
            return {"changed": False}
        # mahalliy nusxa
        if "name" in changes:
            ct["name"] = changes["name"]["new"]
        for fid, ch in cf.items():
            if ch["new"]:
                ct["cf"][fid] = ch["new"]
            else:
                ct["cf"].pop(fid, None)
        phones_list = [v.get("value") for fid, vals in ct["cf"].items()
                       for f in [self.schema.field(int(fid), "contacts")] if f and f.get("code") == "PHONE"
                       for v in vals]
        tf = self._contact_telegram_field()
        tg_val = display_value(tf, ct["cf"].get(str(tf["id"]))) if tf else ct["telegram"]
        with self.db.write() as c:
            c.execute("UPDATE contacts SET name=?, cf=?, phones=?, telegram=?, pending=1 WHERE id=?",
                      (ct["name"], _j(ct["cf"]), _j(phones_list), tg_val, contact_id))
        item_id = self.db.enqueue("contacts", contact_id, "update_contact", {"changes": changes},
                                  ct["updated_at"], actor)
        return {"changed": True, "outbox_id": item_id, "push": self._push_now("contacts", contact_id)}

    # ============================================================ YUBORISH
    def _push_now(self, entity: str, entity_id: int) -> str:
        try:
            stats = self.engine.push_pending(entity=entity, entity_id=entity_id)
        except AmoAuthError as exc:
            log.error("Token xatosi: %s", exc)
            return "auth_error"
        except Exception as exc:  # noqa: BLE001
            log.warning("Darhol yuborilmadi, navbatda qoldi: %s", exc)
            return "pending"
        if stats.get("conflict"):
            return "conflict"
        if stats.get("error"):
            return "pending"
        return "done"

    # ======================================================= RO'YXATLAR
    def kanban(self, pipeline_id: int, *, q: str = "", manager: str = "", course: str = "",
               responsible: str = "", closed_days: int = 30, per_column: int = 200) -> list[dict]:
        pipeline = self.schema.pipeline(pipeline_id)
        if not pipeline:
            return []
        rows = self._search_leads(pipeline_id=pipeline_id, q=q, manager=manager, course=course,
                                  responsible=responsible)
        since_closed = now_ts() - closed_days * 86400 if closed_days else 0
        contacts = self._main_contacts([r["id"] for r in rows])
        by_status: dict[int, list[dict]] = {}
        for lead in rows:
            if lead["status_id"] in (L.STATUS_WON, L.STATUS_LOST) and since_closed:
                ref = lead["closed_at"] or lead["updated_at"] or 0
                if ref < since_closed:
                    continue
            by_status.setdefault(lead["status_id"], []).append(lead)
        columns = []
        for s in pipeline["statuses"]:
            leads = sorted(by_status.get(s["id"], []), key=lambda x: -(x["updated_at"] or 0))
            columns.append({
                "status": s,
                "count": len(leads),
                "sum": sum(int(x["price"] or 0) for x in leads),
                "leads": [self._card(x, contacts.get(x["id"])) for x in leads[:per_column]],
                "more": max(0, len(leads) - per_column),
            })
        return columns

    def _search_leads(self, *, pipeline_id: int | None = None, q: str = "", manager: str = "",
                      course: str = "", responsible: str = "", limit: int = 5000) -> list[dict]:
        sql = "SELECT l.* FROM leads l WHERE l.is_deleted=0"
        params: list[Any] = []
        if pipeline_id:
            sql += " AND l.pipeline_id=?"
            params.append(pipeline_id)
        if responsible:
            sql += " AND l.responsible_user_id=?"
            params.append(int(responsible))
        if q.strip():
            like = f"%{q.strip().lower()}%"
            sql += """ AND (lower(l.name) LIKE ? OR CAST(l.id AS TEXT)=? OR EXISTS(
                        SELECT 1 FROM lead_contacts lc JOIN contacts c ON c.id=lc.contact_id
                        WHERE lc.lead_id=l.id AND (lower(c.name) LIKE ? OR c.phones LIKE ? OR lower(c.telegram) LIKE ?))
                        OR lower(l.cf) LIKE ?)"""
            digits = "".join(ch for ch in q if ch.isdigit())
            params += [like, q.strip(), like, f"%{digits or q.strip()}%", like, like]
        sql += " ORDER BY l.updated_at DESC LIMIT ?"
        params.append(limit)
        from .db import lead_from_row
        leads = [lead_from_row(r) for r in self.db.all(sql, params)]
        if manager:
            leads = [x for x in leads if _has_enum(x, L.F.SALES_MANAGER, manager)]
        if course:
            leads = [x for x in leads if _has_enum(x, L.F.COURSE, course)]
        return leads

    def search(self, q: str, limit: int = 50) -> list[dict]:
        rows = self._search_leads(q=q, limit=limit)
        contacts = self._main_contacts([r["id"] for r in rows])
        return [self._card(r, contacts.get(r["id"])) for r in rows]

    def _main_contacts(self, lead_ids: list[int]) -> dict[int, dict]:
        if not lead_ids:
            return {}
        out: dict[int, dict] = {}
        for i in range(0, len(lead_ids), 500):
            chunk = lead_ids[i:i + 500]
            rows = self.db.all(f"""SELECT lc.lead_id, lc.is_main, c.id, c.name, c.phones, c.telegram
                                   FROM lead_contacts lc JOIN contacts c ON c.id=lc.contact_id
                                   WHERE lc.lead_id IN ({','.join('?' * len(chunk))})
                                   ORDER BY lc.is_main DESC""", chunk)
            for r in rows:
                if r["lead_id"] not in out:
                    out[r["lead_id"]] = {"id": r["id"], "name": r["name"], "phones": jload(r["phones"], []),
                                         "telegram": r["telegram"]}
        return out

    def _card(self, lead: dict, contact: dict | None) -> dict:
        badges = []
        for fid in L.CARD_BADGE_FIELDS:
            f = self.schema.field(fid)
            v = display_value(f, lead["cf"].get(str(fid))) if f else ""
            if v:
                badges.append(v)
        return {
            "id": lead["id"], "name": lead["name"], "price": int(lead["price"] or 0),
            "pipeline_id": lead["pipeline_id"], "status_id": lead["status_id"],
            "status_name": self.schema.status_name(lead["pipeline_id"], lead["status_id"]),
            "contact": contact, "badges": badges, "pending": bool(lead["pending"]),
            "responsible": self.schema.user_name(lead["responsible_user_id"]),
            "updated_at": lead["updated_at"], "created_at": lead["created_at"],
        }

    def lead_tasks(self, lead_id: int) -> list[dict]:
        rows = self.db.all("""SELECT * FROM tasks WHERE entity_type='leads' AND entity_id=?
                              ORDER BY is_completed, complete_till""", (lead_id,))
        return [self._task(dict(r)) for r in rows]

    def tasks(self, *, include_completed: bool = False, responsible: str = "") -> list[dict]:
        sql = "SELECT * FROM tasks WHERE 1=1"
        params: list[Any] = []
        if not include_completed:
            sql += " AND is_completed=0"
        if responsible:
            sql += " AND responsible_user_id=?"
            params.append(int(responsible))
        sql += " ORDER BY is_completed, complete_till LIMIT 1000"
        tasks = [self._task(dict(r)) for r in self.db.all(sql, params)]
        lead_ids = [t["entity_id"] for t in tasks if t["entity_type"] == "leads"]
        names = {}
        if lead_ids:
            for i in range(0, len(lead_ids), 500):
                chunk = lead_ids[i:i + 500]
                for r in self.db.all(f"SELECT id,name FROM leads WHERE id IN ({','.join('?' * len(chunk))})", chunk):
                    names[r["id"]] = r["name"]
        for t in tasks:
            t["lead_name"] = names.get(t["entity_id"], "")
        return tasks

    def _task(self, t: dict) -> dict:
        t["type_name"] = (self.schema.task_types().get(t["task_type_id"] or 0) or {}).get("name", "Vazifa")
        t["responsible"] = self.schema.user_name(t["responsible_user_id"])
        now = now_ts()
        t["overdue"] = not t["is_completed"] and (t["complete_till"] or 0) < now
        t["today"] = not t["is_completed"] and not t["overdue"] and (t["complete_till"] or 0) < now + 86400
        return t

    def contacts(self, q: str = "", limit: int = 300) -> list[dict]:
        sql = "SELECT * FROM contacts WHERE is_deleted=0"
        params: list[Any] = []
        if q.strip():
            like = f"%{q.strip().lower()}%"
            sql += " AND (lower(name) LIKE ? OR phones LIKE ? OR lower(telegram) LIKE ? OR emails LIKE ?)"
            params += [like, like, like, like]
        sql += " ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)
        from .db import contact_from_row
        out = []
        for r in self.db.all(sql, params):
            d = contact_from_row(r)
            d["lead_count"] = self.db.scalar(
                "SELECT COUNT(*) FROM lead_contacts lc JOIN leads l ON l.id=lc.lead_id WHERE lc.contact_id=? AND l.is_deleted=0",
                (d["id"],))
            out.append(d)
        return out

    def contact_leads(self, contact_id: int) -> list[dict]:
        from .db import lead_from_row
        rows = self.db.all("""SELECT l.* FROM lead_contacts lc JOIN leads l ON l.id=lc.lead_id
                              WHERE lc.contact_id=? AND l.is_deleted=0 ORDER BY l.updated_at DESC""", (contact_id,))
        return [self._card(lead_from_row(r), None) for r in rows]

    def sync_status(self) -> dict:
        counts = {r["status"]: r["n"] for r in self.db.all("SELECT status, COUNT(*) n FROM outbox GROUP BY status")}
        return {
            "last_sync_at": int(self.db.get_meta("last_sync_at", "0") or 0),
            "last_full_sync_at": int(self.db.get_meta("last_full_sync_at", "0") or 0),
            "last_error": self.db.get_meta("last_error", "") or "",
            "account_name": self.db.get_meta("account_name", "") or "",
            "pending": counts.get("pending", 0), "error": counts.get("error", 0),
            "conflict": counts.get("conflict", 0),
            "leads": self.db.scalar("SELECT COUNT(*) FROM leads WHERE is_deleted=0") or 0,
            "contacts": self.db.scalar("SELECT COUNT(*) FROM contacts WHERE is_deleted=0") or 0,
        }


def note_text(n: dict) -> str:
    t = n.get("note_type")
    p = n.get("params") or {}
    if t in ("common", "service_message", "extended_service_message", "sms_in", "sms_out", "message_cashier"):
        return p.get("text") or n.get("text") or ""
    if t in ("call_in", "call_out"):
        kind = "Kiruvchi qo'ng'iroq" if t == "call_in" else "Chiquvchi qo'ng'iroq"
        dur = int(p.get("duration") or 0)
        s = f"{kind}, {dur // 60}:{dur % 60:02d}"
        if p.get("phone"):
            s += f" — {p['phone']}"
        if p.get("call_result"):
            s += f" ({p['call_result']})"
        return s
    if t == "geolocation":
        return p.get("address") or "Geolokatsiya"
    if t == "attachment":
        return "Fayl: " + (p.get("original_name") or "")
    return p.get("text") or n.get("text") or t or ""


def _has_enum(lead: dict, field_id: int, enum_id: str) -> bool:
    return any(str(v.get("enum_id")) == str(enum_id) for v in lead["cf"].get(str(field_id)) or [])


def _j(obj) -> str:
    from .utils import jdump
    return jdump(obj)
