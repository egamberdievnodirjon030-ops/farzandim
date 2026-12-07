"""Ikki tomonlama sinxronlash.

amoCRM -> loyiha:  har N soniyada o'zgargan lid/kontakt/vazifalar o'qiladi (updated_at bo'yicha),
                   webhook ulangan bo'lsa — darhol.
loyiha -> amoCRM:  har bir o'zgarish avval 'outbox' navbatiga yoziladi va darhol yuboriladi.
                   Internet bo'lmasa, keyingi siklda qayta yuboriladi.

Ziddiyat (conflict) qoidasi: o'zgartirilgan har bir maydon uchun "eski" qiymat saqlanadi.
Yuborishdan oldin amoCRM'dagi joriy qiymat tekshiriladi. Agar shu maydonni amoCRM'da
boshqa kimdir boshqacha qiymatga o'zgartirgan bo'lsa, yozuv yuborilmaydi va
"Sinxronlash" sahifasida ko'rsatiladi (u yerdan "Baribir yozish" yoki "Bekor qilish" mumkin).
"""
from __future__ import annotations

import logging
import re
import threading
import traceback
from typing import Any

from .amo_client import AmoAuthError, AmoError
from .db import Database
from .schema import Schema, api_values, normalize
from .utils import jdump, now_ts

log = logging.getLogger("lisan_crm.sync")

SCHEMA_REFRESH_SEC = 6 * 3600
OVERLAP_SEC = 300


class SyncEngine:
    def __init__(self, db: Database, client, schema: Schema):
        self.db = db
        self.client = client
        self.schema = schema
        self._lock = threading.Lock()        # pull uchun
        self._push_lock = threading.RLock()  # bitta yozuv ikki marta yuborilmasligi uchun

    # ================================================================ PULL
    def sync_schema(self) -> None:
        account = self.client.get_account()
        emb = account.get("_embedded") or {}
        if emb.get("task_types"):
            self.db.replace_task_types(emb["task_types"])
        self.db.replace_users(list(self.client.iter_users()))
        self.db.replace_pipelines(self.client.get_pipelines())
        for entity in ("leads", "contacts"):
            self.db.replace_fields(entity, self.client.get_custom_fields(entity))
        if account.get("name"):
            self.db.set_meta("account_name", account["name"])
        self.db.set_meta("last_schema_sync_at", now_ts())
        self.schema.invalidate()

    def full_sync(self) -> dict:
        with self._lock:
            return self._full_sync_unlocked()

    def _full_sync_unlocked(self) -> dict:
        started = now_ts()
        try:
            self.sync_schema()
            stats = self._pull(updated_from=None)
            self.db.set_meta("last_full_sync_at", started)
            self.db.set_meta("last_sync_at", started)
            self.db.set_meta("last_error", "")
            self.db.log_sync("full", started, True, jdump(stats))
            return stats
        except Exception as exc:
            self._record_error("full", started, exc)
            raise

    def incremental_sync(self) -> dict:
        with self._lock:
            last = int(self.db.get_meta("last_sync_at", "0") or 0)
            if not last:
                # birinchi marta — hammasini yuklab olamiz
                return self._full_sync_unlocked()
            started = now_ts()
            try:
                last_schema = int(self.db.get_meta("last_schema_sync_at", "0") or 0)
                if started - last_schema > SCHEMA_REFRESH_SEC:
                    self.sync_schema()
                stats = self._pull(updated_from=max(0, last - OVERLAP_SEC))
                try:
                    stats["deleted_leads"] = self._pull_deleted(last - OVERLAP_SEC)
                except AmoError as exc:  # hodisalar API'si ishlamasa sinxron to'xtamasin
                    log.warning("O'chirilgan lidlarni olishda xato: %s", exc)
                self.db.set_meta("last_sync_at", started)
                self.db.set_meta("last_error", "")
                self.db.log_sync("incremental", started, True, jdump(stats))
                return stats
            except Exception as exc:
                self._record_error("incremental", started, exc)
                raise

    def _pull(self, updated_from: int | None) -> dict:
        stats = {"leads": 0, "contacts": 0, "tasks": 0}
        seen_leads: list[int] = []
        with self.db.write() as conn:
            for lead in self.client.iter_leads(updated_from=updated_from):
                self.db.upsert_lead(lead, conn)
                seen_leads.append(lead["id"])
        stats["leads"] = len(seen_leads)

        seen_contacts: list[int] = []
        with self.db.write() as conn:
            for ct in self.client.iter_contacts(updated_from=updated_from):
                self.db.upsert_contact(ct, conn)
                seen_contacts.append(ct["id"])
        stats["contacts"] = len(seen_contacts)

        with self.db.write() as conn:
            for t in self.client.iter_tasks(updated_from=updated_from):
                self.db.upsert_task(t, conn)
                stats["tasks"] += 1

        if updated_from is None:
            # to'liq sinxronda amoCRM qaytarmagan yozuvlar o'chirilgan hisoblanadi
            self._mark_missing("leads", seen_leads)
            self._mark_missing("contacts", seen_contacts)

        self._overlay_all_pending()
        return stats

    def _mark_missing(self, table: str, seen: list[int]) -> None:
        with self.db.write() as c:
            c.execute("CREATE TEMP TABLE IF NOT EXISTS _seen(id INTEGER PRIMARY KEY)")
            c.execute("DELETE FROM _seen")
            c.executemany("INSERT OR IGNORE INTO _seen(id) VALUES(?)", [(i,) for i in seen])
            c.execute(f"UPDATE {table} SET is_deleted=1 WHERE id NOT IN (SELECT id FROM _seen) AND id>0")

    def _pull_deleted(self, since: int) -> int:
        ids = self.client.deleted_entity_ids("lead_deleted", since)
        self.db.mark_deleted("leads", ids)
        cids = self.client.deleted_entity_ids("contact_deleted", since)
        self.db.mark_deleted("contacts", cids)
        return len(ids)

    def refresh_lead(self, lead_id: int) -> dict | None:
        remote = self.client.get_lead(lead_id)
        if remote is None:
            self.db.mark_deleted("leads", [lead_id])
            return None
        self.db.upsert_lead(remote)
        for ct in (remote.get("_embedded") or {}).get("contacts") or []:
            if not self.db.contact(ct["id"]):
                self.refresh_contact(ct["id"])
        self._overlay_pending(lead_id)
        return remote

    def refresh_contact(self, contact_id: int) -> dict | None:
        remote = self.client.get_contact(contact_id)
        if remote is None:
            self.db.mark_deleted("contacts", [contact_id])
            return None
        self.db.upsert_contact(remote)
        return remote

    def sync_lead_notes(self, lead_id: int, max_age: int = 120) -> None:
        last = int(self.db.get_meta(f"notes_synced:{lead_id}", "0") or 0)
        if now_ts() - last < max_age:
            return
        self.db.replace_lead_notes(lead_id, self.client.get_lead_notes(lead_id))

    # ============================================================= OVERLAY
    def _overlay_all_pending(self) -> None:
        ids = {it["entity_id"] for it in self.db.outbox_items(("pending", "error"), entity="leads")
               if it["op"] == "update_lead"}
        for lead_id in ids:
            self._overlay_pending(lead_id)
        self.db.refresh_pending_flags()

    def _overlay_pending(self, lead_id: int) -> None:
        """amoCRM'dan kelgan yangi holat ustiga hali yuborilmagan mahalliy o'zgarishlarni qayta qo'yadi."""
        items = [it for it in self.db.outbox_items(("pending", "error"), entity_id=lead_id, entity="leads")
                 if it["op"] == "update_lead"]
        if not items:
            return
        lead = self.db.lead(lead_id)
        if not lead:
            return
        for it in items:
            apply_changes_locally(lead, it["payload"]["changes"])
        self.db.save_local_lead(lead, pending=True)

    # ================================================================ PUSH
    def push_pending(self, entity: str | None = None, entity_id: int | None = None) -> dict:
        stats = {"done": 0, "conflict": 0, "error": 0}
        with self._push_lock:
            for item in self.db.outbox_items(("pending", "error"), entity_id=entity_id, entity=entity):
                if item["status"] == "error" and item["attempts"] >= 20:
                    continue
                result = self.push_item(item)
                stats[result] = stats.get(result, 0) + 1
                if result == "error" and entity_id is not None:
                    break  # tartib buzilmasin: keyingi o'zgarishlar keyinroq yuboriladi
            self.db.refresh_pending_flags()
        return stats

    def push_item(self, item: dict, force: bool = False) -> str:
        with self._push_lock:
            fresh = self.db.one("SELECT status FROM outbox WHERE id=?", (item["id"],))
            if not fresh or (fresh["status"] not in ("pending", "error") and not force):
                return "done"
            return self._push_item_unlocked(item, force)

    def _push_item_unlocked(self, item: dict, force: bool) -> str:
        op = item["op"]
        try:
            if op in ("update_lead", "update_contact"):
                status = self._push_update(item, force=force or item["payload"].get("force", False))
            elif op == "add_note":
                note = self.client.add_lead_note(item["entity_id"], item["payload"]["text"])
                with self.db.write() as c:
                    c.execute("DELETE FROM notes WHERE id=?", (-item["id"],))
                if note:
                    self.db.set_meta(f"notes_synced:{item['entity_id']}", "0")
                status = "done"
            elif op == "create_task":
                p = item["payload"]
                task = self.client.create_task({
                    "text": p["text"], "complete_till": int(p["complete_till"]),
                    "entity_id": item["entity_id"], "entity_type": "leads",
                    "task_type_id": int(p.get("task_type_id") or 1),
                    **({"responsible_user_id": int(p["responsible_user_id"])} if p.get("responsible_user_id") else {}),
                })
                with self.db.write() as c:
                    c.execute("DELETE FROM tasks WHERE id=?", (-item["id"],))
                if task.get("id"):
                    self.db.upsert_task({**task, "entity_id": item["entity_id"], "entity_type": "leads",
                                         "text": p["text"], "complete_till": int(p["complete_till"]),
                                         "task_type_id": int(p.get("task_type_id") or 1),
                                         "responsible_user_id": task.get("responsible_user_id") or p.get("responsible_user_id"),
                                         "created_at": now_ts(), "updated_at": now_ts()})
                status = "done"
            elif op == "complete_task":
                body: dict[str, Any] = {"is_completed": True}
                if item["payload"].get("result"):
                    body["result"] = {"text": item["payload"]["result"]}
                self.client.update_task(item["entity_id"], body)
                status = "done"
            else:
                raise AmoError(f"Noma'lum amal: {op}")
        except AmoAuthError:
            raise
        except AmoError as exc:
            self.db.set_outbox_status(item["id"], "error", str(exc))
            return "error"
        except Exception as exc:  # kutilmagan xato — navbatda qoladi
            log.exception("Outbox #%s yuborilmadi", item["id"])
            self.db.set_outbox_status(item["id"], "error", f"{type(exc).__name__}: {exc}")
            return "error"
        if status == "done":
            self.db.set_outbox_status(item["id"], "done")
        return status

    def _push_update(self, item: dict, force: bool) -> str:
        entity = "leads" if item["op"] == "update_lead" else "contacts"
        changes = item["payload"]["changes"]
        remote = self.client.get_lead(item["entity_id"]) if entity == "leads" \
            else self.client.get_contact(item["entity_id"])
        if remote is None:
            self.db.set_outbox_status(item["id"], "conflict", "amoCRM'da bu yozuv topilmadi (o'chirilgan bo'lishi mumkin)")
            self.db.mark_deleted(entity, [item["entity_id"]])
            return "conflict"

        remote_cf = {str(f["field_id"]): f.get("values") or [] for f in (remote.get("custom_fields_values") or [])}
        conflicts: list[str] = []
        body: dict[str, Any] = {}
        cf_out: list[dict] = []

        for key in ("name", "price", "responsible_user_id"):
            if key in changes:
                old, new = changes[key]["old"], changes[key]["new"]
                cur = remote.get(key)
                if key == "price":
                    cur, old, new = int(cur or 0), int(old or 0), int(new or 0)
                if _same(cur, new):
                    continue
                if not force and not _same(cur, old):
                    conflicts.append(f"{_label(key)}: amoCRM'da «{cur}», siz «{new}» qilmoqchisiz")
                    continue
                body[key] = new

        if "status" in changes:
            old_p, old_s = changes["status"]["old"]
            new_p, new_s = changes["status"]["new"]
            cur = [remote.get("pipeline_id"), remote.get("status_id")]
            if cur != [new_p, new_s]:
                if not force and cur != [old_p, old_s]:
                    conflicts.append(
                        f"Bosqich: amoCRM'da «{self.schema.status_name(cur[0], cur[1])}», "
                        f"siz «{self.schema.status_name(new_p, new_s)}» qilmoqchisiz")
                else:
                    body["status_id"] = int(new_s)
                    body["pipeline_id"] = int(new_p)

        for fid, ch in (changes.get("cf") or {}).items():
            field = self.schema.field(int(fid), entity)
            if not field:
                log.warning("Maydon %s sxemada yo'q — o'tkazib yuborildi", fid)
                continue
            cur = remote_cf.get(str(fid))
            if normalize(cur) == normalize(ch["new"]):
                continue
            if not force and normalize(cur) != normalize(ch["old"]):
                from .schema import display_value
                conflicts.append(f"{field['name']} amoCRM'da «{display_value(field, cur)}», "
                                 f"siz «{display_value(field, ch['new'])}» qilmoqchisiz")
                continue
            cf_out.append({"field_id": int(fid), "values": api_values(field, ch["new"])})

        if conflicts:
            self.db.set_outbox_status(item["id"], "conflict", "; ".join(conflicts))
            # mahalliy nusxani amoCRM holatiga qaytaramiz
            if entity == "leads":
                self.db.upsert_lead(remote)
                self._overlay_pending(item["entity_id"])
            else:
                self.db.upsert_contact(remote)
            return "conflict"

        if cf_out:
            body["custom_fields_values"] = cf_out
        if body:
            if entity == "leads":
                self.client.update_lead(item["entity_id"], body)
            else:
                self.client.update_contact(item["entity_id"], body)
        self.db.set_outbox_status(item["id"], "done")
        # amoCRM'dagi yakuniy holatni olamiz
        if entity == "leads":
            fresh = self.client.get_lead(item["entity_id"])
            if fresh:
                self.db.upsert_lead(fresh)
                self._overlay_pending(item["entity_id"])
        else:
            fresh = self.client.get_contact(item["entity_id"])
            if fresh:
                self.db.upsert_contact(fresh)
        return "done"

    # =============================================================== SIKL
    def cycle(self) -> dict:
        """Avval mahalliy o'zgarishlarni yuboradi, keyin amoCRM'dagi yangiliklarni oladi."""
        pushed = self.push_pending()
        pulled = self.incremental_sync()
        return {"pushed": pushed, "pulled": pulled}

    # ============================================================ WEBHOOK
    def handle_webhook(self, form: dict) -> dict:
        lead_ids, contact_ids, deleted = parse_webhook(form)
        for lid in deleted:
            self.db.mark_deleted("leads", [lid])
        for lid in lead_ids - deleted:
            try:
                self.refresh_lead(lid)
            except AmoError as exc:
                log.warning("Webhook: lid %s yangilanmadi: %s", lid, exc)
        for cid in contact_ids:
            try:
                self.refresh_contact(cid)
            except AmoError as exc:
                log.warning("Webhook: kontakt %s yangilanmadi: %s", cid, exc)
        self.db.refresh_pending_flags()
        return {"leads": len(lead_ids), "contacts": len(contact_ids), "deleted": len(deleted)}

    def _record_error(self, kind: str, started: int, exc: Exception) -> None:
        msg = f"{type(exc).__name__}: {exc}"
        self.db.set_meta("last_error", msg)
        self.db.log_sync(kind, started, False, msg + "\n" + traceback.format_exc()[-1500:])


_WH_RE = re.compile(r"^(leads|contacts)\[(add|update|status|delete|responsible|restore|note)\]\[\d+\]\[id\]$")
_WH_NOTE_RE = re.compile(r"^(leads|contacts)\[note\]\[\d+\]\[note\]\[element_id\]$")


def parse_webhook(form: dict) -> tuple[set[int], set[int], set[int]]:
    """amoCRM webhook (application/x-www-form-urlencoded) maydonlaridan ID'larni ajratadi."""
    leads: set[int] = set()
    contacts: set[int] = set()
    deleted: set[int] = set()
    for key, value in form.items():
        m = _WH_RE.match(key)
        m2 = _WH_NOTE_RE.match(key)
        if not m and not m2:
            continue
        try:
            eid = int(value)
        except (TypeError, ValueError):
            continue
        entity = (m or m2).group(1)
        action = m.group(2) if m else "note"
        target = leads if entity == "leads" else contacts
        if action == "delete" and entity == "leads":
            deleted.add(eid)
        else:
            target.add(eid)
    return leads, contacts, deleted


def apply_changes_locally(entity_row: dict, changes: dict) -> dict:
    for key in ("name", "price", "responsible_user_id"):
        if key in changes:
            entity_row[key] = changes[key]["new"]
    if "status" in changes:
        entity_row["pipeline_id"], entity_row["status_id"] = changes["status"]["new"]
    for fid, ch in (changes.get("cf") or {}).items():
        if ch["new"]:
            entity_row["cf"][str(fid)] = ch["new"]
        else:
            entity_row["cf"].pop(str(fid), None)
    return entity_row


def _same(a, b) -> bool:
    return str(a if a is not None else "").strip() == str(b if b is not None else "").strip()


def _label(key: str) -> str:
    return {"name": "Nomi", "price": "Byudjet", "responsible_user_id": "Mas'ul"}.get(key, key)


class SyncWorker(threading.Thread):
    """Fon rejimida har `interval` soniyada sinxronlaydi. trigger() — darhol."""

    def __init__(self, engine: SyncEngine, interval: int = 60):
        super().__init__(name="lisan-crm-sync", daemon=True)
        self.engine = engine
        self.interval = max(15, int(interval))
        self._wake = threading.Event()
        self._stop = threading.Event()

    def trigger(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def run(self) -> None:
        log.info("Sinxronlash fon jarayoni ishga tushdi (har %s s)", self.interval)
        while not self._stop.is_set():
            try:
                self.engine.cycle()
            except AmoAuthError as exc:
                log.error("amoCRM token xatosi: %s", exc)
            except Exception as exc:  # noqa: BLE001 — fon jarayoni hech qachon to'xtamasin
                log.warning("Sinxronlash xatosi: %s", exc)
            self._wake.wait(self.interval)
            self._wake.clear()
