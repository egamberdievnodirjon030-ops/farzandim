"""Mahalliy SQLite bazasi: amoCRM ma'lumotlarining nusxasi va yuborilishi kerak bo'lgan o'zgarishlar navbati."""
from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable
from contextlib import contextmanager
from typing import Any

from .utils import jdump, jload, now_ts

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY, name TEXT, email TEXT, is_admin INTEGER, is_active INTEGER, group_id INTEGER);
CREATE TABLE IF NOT EXISTS pipelines(
    id INTEGER PRIMARY KEY, name TEXT, sort INTEGER, is_main INTEGER, is_archive INTEGER);
CREATE TABLE IF NOT EXISTS statuses(
    pipeline_id INTEGER, id INTEGER, name TEXT, sort INTEGER, type INTEGER, color TEXT,
    PRIMARY KEY(pipeline_id, id));
CREATE TABLE IF NOT EXISTS fields(
    entity TEXT, id INTEGER, name TEXT, type TEXT, code TEXT, sort INTEGER,
    enums TEXT, required TEXT, is_api_only INTEGER, PRIMARY KEY(entity, id));
CREATE TABLE IF NOT EXISTS task_types(id INTEGER PRIMARY KEY, name TEXT, code TEXT);
CREATE TABLE IF NOT EXISTS leads(
    id INTEGER PRIMARY KEY, name TEXT, price INTEGER, pipeline_id INTEGER, status_id INTEGER,
    responsible_user_id INTEGER, loss_reason_id INTEGER, created_at INTEGER, updated_at INTEGER,
    closed_at INTEGER, cf TEXT, tags TEXT, is_deleted INTEGER DEFAULT 0, pending INTEGER DEFAULT 0,
    synced_at INTEGER);
CREATE INDEX IF NOT EXISTS ix_leads_status ON leads(pipeline_id, status_id);
CREATE INDEX IF NOT EXISTS ix_leads_updated ON leads(updated_at);
CREATE TABLE IF NOT EXISTS contacts(
    id INTEGER PRIMARY KEY, name TEXT, first_name TEXT, last_name TEXT, responsible_user_id INTEGER,
    created_at INTEGER, updated_at INTEGER, phones TEXT, emails TEXT, telegram TEXT, cf TEXT,
    is_deleted INTEGER DEFAULT 0, pending INTEGER DEFAULT 0, synced_at INTEGER);
CREATE TABLE IF NOT EXISTS lead_contacts(
    lead_id INTEGER, contact_id INTEGER, is_main INTEGER, PRIMARY KEY(lead_id, contact_id));
CREATE INDEX IF NOT EXISTS ix_lc_contact ON lead_contacts(contact_id);
CREATE TABLE IF NOT EXISTS tasks(
    id INTEGER PRIMARY KEY, entity_type TEXT, entity_id INTEGER, task_type_id INTEGER, text TEXT,
    complete_till INTEGER, is_completed INTEGER, responsible_user_id INTEGER, result TEXT,
    created_at INTEGER, updated_at INTEGER, pending INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_tasks_entity ON tasks(entity_type, entity_id);
CREATE TABLE IF NOT EXISTS notes(
    id INTEGER PRIMARY KEY, entity_type TEXT, entity_id INTEGER, note_type TEXT, text TEXT,
    params TEXT, created_by INTEGER, created_at INTEGER);
CREATE INDEX IF NOT EXISTS ix_notes_entity ON notes(entity_type, entity_id);
CREATE TABLE IF NOT EXISTS outbox(
    id INTEGER PRIMARY KEY AUTOINCREMENT, entity TEXT, entity_id INTEGER, op TEXT, payload TEXT,
    base_updated_at INTEGER, status TEXT DEFAULT 'pending', attempts INTEGER DEFAULT 0, error TEXT,
    actor TEXT, created_at INTEGER, done_at INTEGER);
CREATE INDEX IF NOT EXISTS ix_outbox_status ON outbox(status);
CREATE TABLE IF NOT EXISTS sync_log(
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, started_at INTEGER, finished_at INTEGER,
    ok INTEGER, details TEXT);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        self._write_lock = threading.RLock()
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=30000")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def write(self):
        with self._write_lock, self.connect() as conn:
            yield conn

    # ------------------------------------------------------------- yordamchi
    def all(self, sql: str, params: Iterable = ()) -> list[sqlite3.Row]:
        with self.connect() as c:
            return c.execute(sql, tuple(params)).fetchall()

    def one(self, sql: str, params: Iterable = ()) -> sqlite3.Row | None:
        with self.connect() as c:
            return c.execute(sql, tuple(params)).fetchone()

    def scalar(self, sql: str, params: Iterable = ()) -> Any:
        row = self.one(sql, params)
        return row[0] if row else None

    # ----------------------------------------------------------------- meta
    def get_meta(self, key: str, default: str | None = None) -> str | None:
        v = self.scalar("SELECT value FROM meta WHERE key=?", (key,))
        return default if v is None else v

    def set_meta(self, key: str, value: Any) -> None:
        with self.write() as c:
            c.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, str(value)))

    # ---------------------------------------------------------------- sxema
    def replace_users(self, users: list[dict]) -> None:
        with self.write() as c:
            for u in users:
                rights = u.get("rights") or {}
                c.execute("""INSERT INTO users(id,name,email,is_admin,is_active,group_id) VALUES(?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET name=excluded.name, email=excluded.email,
                    is_admin=excluded.is_admin, is_active=excluded.is_active, group_id=excluded.group_id""",
                          (u["id"], u.get("name"), u.get("email"), int(bool(rights.get("is_admin", u.get("is_admin")))),
                           int(bool(rights.get("is_active", u.get("is_active", True)))),
                           rights.get("group_id", u.get("group_id"))))

    def replace_pipelines(self, pipelines: list[dict]) -> None:
        with self.write() as c:
            c.execute("DELETE FROM statuses")
            c.execute("DELETE FROM pipelines")
            for p in pipelines:
                c.execute("INSERT INTO pipelines(id,name,sort,is_main,is_archive) VALUES(?,?,?,?,?)",
                          (p["id"], p["name"], p.get("sort", 0), int(bool(p.get("is_main"))), int(bool(p.get("is_archive")))))
                statuses = (p.get("_embedded") or {}).get("statuses") or p.get("statuses") or []
                for s in statuses:
                    c.execute("INSERT INTO statuses(pipeline_id,id,name,sort,type,color) VALUES(?,?,?,?,?,?)",
                              (p["id"], s["id"], s["name"], s.get("sort", 0), s.get("type", 0), s.get("color")))

    def replace_fields(self, entity: str, fields: list[dict]) -> None:
        with self.write() as c:
            c.execute("DELETE FROM fields WHERE entity=?", (entity,))
            for f in fields:
                c.execute("""INSERT INTO fields(entity,id,name,type,code,sort,enums,required,is_api_only)
                    VALUES(?,?,?,?,?,?,?,?,?)""",
                          (entity, f["id"], f["name"], f["type"], f.get("code"), f.get("sort", 0),
                           jdump(f.get("enums") or []), jdump(f.get("required_statuses") or []),
                           int(bool(f.get("is_api_only")))))

    def replace_task_types(self, types: list[dict]) -> None:
        with self.write() as c:
            c.execute("DELETE FROM task_types")
            for t in types:
                c.execute("INSERT INTO task_types(id,name,code) VALUES(?,?,?)", (t["id"], t["name"], t.get("code")))

    # ------------------------------------------------------------- lidlar
    def upsert_lead(self, lead: dict, conn: sqlite3.Connection | None = None) -> None:
        cf = {str(f["field_id"]): f.get("values") or [] for f in (lead.get("custom_fields_values") or [])}
        tags = [t.get("name") for t in ((lead.get("_embedded") or {}).get("tags") or [])]
        row = (lead["id"], lead.get("name") or "", lead.get("price") or 0, lead.get("pipeline_id"),
               lead.get("status_id"), lead.get("responsible_user_id"), lead.get("loss_reason_id"),
               lead.get("created_at"), lead.get("updated_at"), lead.get("closed_at"), jdump(cf), jdump(tags),
               now_ts())
        sql = """INSERT INTO leads(id,name,price,pipeline_id,status_id,responsible_user_id,loss_reason_id,
                 created_at,updated_at,closed_at,cf,tags,synced_at,is_deleted) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0)
                 ON CONFLICT(id) DO UPDATE SET name=excluded.name, price=excluded.price,
                 pipeline_id=excluded.pipeline_id, status_id=excluded.status_id,
                 responsible_user_id=excluded.responsible_user_id, loss_reason_id=excluded.loss_reason_id,
                 created_at=excluded.created_at, updated_at=excluded.updated_at, closed_at=excluded.closed_at,
                 cf=excluded.cf, tags=excluded.tags, synced_at=excluded.synced_at, is_deleted=0"""
        contacts = (lead.get("_embedded") or {}).get("contacts")

        def _do(c):
            c.execute(sql, row)
            if contacts is not None:
                c.execute("DELETE FROM lead_contacts WHERE lead_id=?", (lead["id"],))
                for ct in contacts:
                    c.execute("INSERT OR REPLACE INTO lead_contacts(lead_id,contact_id,is_main) VALUES(?,?,?)",
                              (lead["id"], ct["id"], int(bool(ct.get("is_main")))))

        if conn is not None:
            _do(conn)
        else:
            with self.write() as c:
                _do(c)

    def lead(self, lead_id: int) -> dict | None:
        row = self.one("SELECT * FROM leads WHERE id=?", (lead_id,))
        return lead_from_row(row) if row else None

    def mark_deleted(self, table: str, ids: list[int]) -> None:
        if not ids:
            return
        assert table in ("leads", "contacts")
        with self.write() as c:
            c.executemany(f"UPDATE {table} SET is_deleted=1 WHERE id=?", [(i,) for i in ids])

    def save_local_lead(self, lead: dict, pending: bool = True) -> None:
        """Mahalliy (hali yuborilmagan) o'zgarishni saqlaydi."""
        with self.write() as c:
            c.execute("""UPDATE leads SET name=?, price=?, pipeline_id=?, status_id=?, responsible_user_id=?,
                         cf=?, pending=? WHERE id=?""",
                      (lead["name"], lead["price"], lead["pipeline_id"], lead["status_id"],
                       lead["responsible_user_id"], jdump(lead["cf"]), int(pending), lead["id"]))

    # ---------------------------------------------------------- kontaktlar
    def upsert_contact(self, ct: dict, conn: sqlite3.Connection | None = None) -> None:
        cfv = ct.get("custom_fields_values") or []
        cf = {str(f["field_id"]): f.get("values") or [] for f in cfv}
        phones = [v.get("value") for f in cfv if f.get("field_code") == "PHONE" for v in f.get("values") or []]
        emails = [v.get("value") for f in cfv if f.get("field_code") == "EMAIL" for v in f.get("values") or []]
        telegram = ""
        for f in cfv:
            if "telegram" in (f.get("field_name") or "").lower():
                vals = f.get("values") or []
                telegram = str(vals[0].get("value")) if vals else ""
        row = (ct["id"], ct.get("name") or "", ct.get("first_name") or "", ct.get("last_name") or "",
               ct.get("responsible_user_id"), ct.get("created_at"), ct.get("updated_at"),
               jdump(phones), jdump(emails), telegram, jdump(cf), now_ts())
        sql = """INSERT INTO contacts(id,name,first_name,last_name,responsible_user_id,created_at,updated_at,
                 phones,emails,telegram,cf,synced_at,is_deleted) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0)
                 ON CONFLICT(id) DO UPDATE SET name=excluded.name, first_name=excluded.first_name,
                 last_name=excluded.last_name, responsible_user_id=excluded.responsible_user_id,
                 created_at=excluded.created_at, updated_at=excluded.updated_at, phones=excluded.phones,
                 emails=excluded.emails, telegram=excluded.telegram, cf=excluded.cf,
                 synced_at=excluded.synced_at, is_deleted=0"""
        if conn is not None:
            conn.execute(sql, row)
        else:
            with self.write() as c:
                c.execute(sql, row)

    def contact(self, contact_id: int) -> dict | None:
        row = self.one("SELECT * FROM contacts WHERE id=?", (contact_id,))
        return contact_from_row(row) if row else None

    def lead_contacts(self, lead_id: int) -> list[dict]:
        rows = self.all("""SELECT c.*, lc.is_main FROM lead_contacts lc JOIN contacts c ON c.id=lc.contact_id
                           WHERE lc.lead_id=? ORDER BY lc.is_main DESC""", (lead_id,))
        out = []
        for r in rows:
            d = contact_from_row(r)
            d["is_main"] = r["is_main"]
            out.append(d)
        return out

    # ----------------------------------------------------------- vazifalar
    def upsert_task(self, t: dict, conn: sqlite3.Connection | None = None) -> None:
        result = (t.get("result") or {}).get("text") if isinstance(t.get("result"), dict) else None
        row = (t["id"], t.get("entity_type"), t.get("entity_id"), t.get("task_type_id"), t.get("text") or "",
               t.get("complete_till"), int(bool(t.get("is_completed"))), t.get("responsible_user_id"), result,
               t.get("created_at"), t.get("updated_at"))
        sql = """INSERT INTO tasks(id,entity_type,entity_id,task_type_id,text,complete_till,is_completed,
                 responsible_user_id,result,created_at,updated_at,pending) VALUES(?,?,?,?,?,?,?,?,?,?,?,0)
                 ON CONFLICT(id) DO UPDATE SET entity_type=excluded.entity_type, entity_id=excluded.entity_id,
                 task_type_id=excluded.task_type_id, text=excluded.text, complete_till=excluded.complete_till,
                 is_completed=excluded.is_completed, responsible_user_id=excluded.responsible_user_id,
                 result=excluded.result, created_at=excluded.created_at, updated_at=excluded.updated_at, pending=0"""
        if conn is not None:
            conn.execute(sql, row)
        else:
            with self.write() as c:
                c.execute(sql, row)

    # ------------------------------------------------------------ izohlar
    def replace_lead_notes(self, lead_id: int, notes: list[dict]) -> None:
        with self.write() as c:
            # manfiy id — hali amoCRM'ga yuborilmagan mahalliy izohlar, ularni saqlab qolamiz
            c.execute("DELETE FROM notes WHERE entity_type='leads' AND entity_id=? AND id>0", (lead_id,))
            for n in notes:
                params = n.get("params") or {}
                c.execute("""INSERT OR REPLACE INTO notes(id,entity_type,entity_id,note_type,text,params,created_by,created_at)
                             VALUES(?,?,?,?,?,?,?,?)""",
                          (n["id"], "leads", lead_id, n.get("note_type"), params.get("text") or "",
                           jdump(params), n.get("created_by"), n.get("created_at")))
            c.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (f"notes_synced:{lead_id}", str(now_ts())))

    # -------------------------------------------------------------- outbox
    def enqueue(self, entity: str, entity_id: int, op: str, payload: dict,
                base_updated_at: int | None, actor: str | None) -> int:
        with self.write() as c:
            cur = c.execute("""INSERT INTO outbox(entity,entity_id,op,payload,base_updated_at,actor,created_at)
                               VALUES(?,?,?,?,?,?,?)""",
                            (entity, entity_id, op, jdump(payload), base_updated_at, actor, now_ts()))
            return cur.lastrowid

    def outbox_items(self, statuses: tuple[str, ...] = ("pending", "error"), entity_id: int | None = None,
                     limit: int = 500, entity: str | None = None) -> list[dict]:
        q = f"SELECT * FROM outbox WHERE status IN ({','.join('?' * len(statuses))})"
        params: list[Any] = list(statuses)
        if entity is not None:
            q += " AND entity=?"
            params.append(entity)
        if entity_id is not None:
            q += " AND entity_id=?"
            params.append(entity_id)
        q += " ORDER BY id LIMIT ?"
        params.append(limit)
        out = []
        for r in self.all(q, params):
            d = dict(r)
            d["payload"] = jload(d["payload"], {})
            out.append(d)
        return out

    def set_outbox_status(self, item_id: int, status: str, error: str | None = None) -> None:
        with self.write() as c:
            c.execute("""UPDATE outbox SET status=?, error=?, attempts=attempts+1,
                         done_at=CASE WHEN ? IN ('done','discarded') THEN ? ELSE done_at END WHERE id=?""",
                      (status, error, status, now_ts(), item_id))

    def refresh_pending_flags(self) -> None:
        with self.write() as c:
            c.execute("""UPDATE leads SET pending = CASE WHEN EXISTS(SELECT 1 FROM outbox o WHERE o.entity='leads'
                         AND o.entity_id=leads.id AND o.status IN ('pending','error')) THEN 1 ELSE 0 END""")
            c.execute("""UPDATE contacts SET pending = CASE WHEN EXISTS(SELECT 1 FROM outbox o WHERE o.entity='contacts'
                         AND o.entity_id=contacts.id AND o.status IN ('pending','error')) THEN 1 ELSE 0 END""")

    # ---------------------------------------------------------- sync log
    def log_sync(self, kind: str, started: int, ok: bool, details: str) -> None:
        with self.write() as c:
            c.execute("INSERT INTO sync_log(kind,started_at,finished_at,ok,details) VALUES(?,?,?,?,?)",
                      (kind, started, now_ts(), int(ok), details[:2000]))
            c.execute("DELETE FROM sync_log WHERE id NOT IN (SELECT id FROM sync_log ORDER BY id DESC LIMIT 300)")


def lead_from_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["cf"] = jload(d.get("cf"), {})
    d["tags"] = jload(d.get("tags"), [])
    return d


def contact_from_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["cf"] = jload(d.get("cf"), {})
    d["phones"] = jload(d.get("phones"), [])
    d["emails"] = jload(d.get("emails"), [])
    return d
