"""Demo rejim va testlar uchun soxta amoCRM.

Lisan Academy'ning haqiqiy sxemasini (amocrm_snapshot.json) ishlatadi, ammo lid va kontaktlar
to'qima (haqiqiy o'quvchilar ma'lumoti yo'q). Token olmasdan interfeysni ko'rib chiqish uchun:
    python run_crm.py --demo
"""
from __future__ import annotations

import copy
import itertools
import json
import random
import threading
import time
from pathlib import Path

from . import lisan_layout as L

SNAPSHOT = Path(__file__).with_name("amocrm_snapshot.json")

_FIRST = ["Aziza", "Dilnoza", "Jasur", "Sardor", "Madina", "Nodira", "Bekzod", "Shahzoda", "Umid", "Kamola",
          "Rustam", "Malika", "Sherzod", "Gulnora", "Otabek", "Zarina", "Farrux", "Laylo", "Akmal", "Sevara"]
_LAST = ["Karimova", "Toshmatov", "Yusupova", "Rahimov", "Abdullayeva", "Ergashev", "Nazarova", "Qodirov",
         "Saidova", "Mirzayev", "Xolmatova", "Jo'rayev", "Islomova", "Umarov", "Sobirova"]
_CITIES = ["Chicago, IL", "Brooklyn, NY", "Philadelphia, PA", "Sacramento, CA", "Houston, TX", "Toshkent",
           "Samarqand", "Denver, CO"]
_JOBS = ["Truck driver", "Nurse assistant", "Student", "Uy bekasi", "Dasturchi", "Sotuvchi", "Haydovchi"]


def load_snapshot() -> dict:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


class FakeAmoClient:
    def __init__(self, seed: int = 7, n_leads: int = 140, now: int | None = None):
        self.snap = load_snapshot()
        self.rnd = random.Random(seed)
        self.now = now or int(time.time())
        self._ids = itertools.count(50_000_000)
        self._lock = threading.Lock()
        self.calls: list[tuple[str, object]] = []
        self.fail_next: Exception | None = None
        self.leads: dict[int, dict] = {}
        self.contacts: dict[int, dict] = {}
        self.tasks: dict[int, dict] = {}
        self.notes: dict[int, list[dict]] = {}
        self.events: list[dict] = []
        self._fields = {f["id"]: f for f in self._lead_fields()}
        self._generate(n_leads)

    # ----------------------------------------------------------- sxema
    def _lead_fields(self) -> list[dict]:
        fields = []
        for f in self.snap["lead_fields"]:
            d = {"id": f["id"], "name": f["name"], "type": f["type"], "sort": f["sort"], "code": None,
                 "enums": f.get("enums"), "required_statuses": f.get("required_statuses", []), "is_api_only": False}
            fields.append(d)
        for i, code in enumerate(["UTM_SOURCE", "UTM_CAMPAIGN", "UTM_MEDIUM"]):
            fields.append({"id": 1423281 + i * 2, "name": code.lower(), "type": "tracking_data", "sort": 1000 + i,
                           "code": code, "enums": None, "required_statuses": [], "is_api_only": True})
        return fields

    def get_account(self) -> dict:
        self._hit("account")
        a = self.snap["account"]
        return {"id": a["id"], "name": a["name"] + " (DEMO)", "subdomain": a["subdomain"],
                "_embedded": {"task_types": self.snap["task_types"], "users_groups": self.snap["groups"]}}

    def iter_users(self):
        self._hit("users")
        for u in self.snap["users"]:
            yield {"id": u["id"], "name": u["name"], "email": f"{u['name'].lower().replace(' ', '')}@example.com",
                   "rights": {"is_admin": u["is_admin"], "is_active": u["is_active"], "group_id": u["group_id"]}}

    def get_pipelines(self) -> list[dict]:
        self._hit("pipelines")
        out = []
        for p in self.snap["pipelines"]:
            q = {k: v for k, v in p.items() if k != "statuses"}
            q["_embedded"] = {"statuses": copy.deepcopy(p["statuses"])}
            out.append(q)
        return out

    def get_custom_fields(self, entity: str) -> list[dict]:
        self._hit(f"fields:{entity}")
        if entity == "leads":
            return copy.deepcopy(list(self._fields.values()))
        if entity == "contacts":
            out = []
            for f in self.snap["contact_fields"]:
                enums = None
                if f.get("code") == "PHONE":
                    enums = [{"id": 951797, "value": "WORK"}, {"id": 951801, "value": "MOB"}]
                out.append({"id": f["id"], "name": f["name"], "type": f["type"], "code": f.get("code"), "sort": 1,
                            "enums": enums, "required_statuses": [], "is_api_only": False})
            return out
        return []

    # ---------------------------------------------------------- generatsiya
    def _cfv(self, fid: int, values: list[dict]) -> dict:
        f = self._fields.get(fid, {})
        return {"field_id": fid, "field_name": f.get("name"), "field_code": f.get("code"),
                "field_type": f.get("type"), "values": values}

    def _enum_val(self, fid: int, value: str | None = None) -> list[dict]:
        enums = self._fields[fid]["enums"]
        e = next((x for x in enums if x["value"] == value), None) if value else self.rnd.choice(enums)
        return [{"value": e["value"], "enum_id": e["id"]}]

    def _generate(self, n: int) -> None:
        rnd = self.rnd
        uzb = next(p for p in self.snap["pipelines"] if p["id"] == L.PIPELINE_UZB)
        rus = next(p for p in self.snap["pipelines"] if p["id"] == L.PIPELINE_RUS)
        weights_uzb = {89285310: 8, 89285314: 8, 89097570: 6, 89097574: 12, 89097578: 7, 89368326: 2,
                       89250870: 3, 89097582: 5, 89137554: 3, 89407062: 3, 142: 18, 143: 6}
        for i in range(n):
            pipeline = uzb if i % 9 else rus
            if pipeline is uzb:
                status_id = rnd.choices(list(weights_uzb), weights=list(weights_uzb.values()))[0]
            else:
                status_id = rnd.choice([s["id"] for s in rus["statuses"] if s["type"] != 1])
            created = self.now - rnd.randint(0, 75) * 86400 - rnd.randint(0, 86000)
            updated = min(self.now - 600, created + rnd.randint(3600, 20 * 86400))
            first, last = rnd.choice(_FIRST), rnd.choice(_LAST)
            cid = next(self._ids)
            phone = f"+1{rnd.randint(200, 989)}{rnd.randint(1000000, 9999999)}" if rnd.random() < .7 \
                else f"+998{rnd.randint(90, 99)}{rnd.randint(1000000, 9999999)}"
            tg = f"https://t.me/{first.lower()}_{rnd.randint(10, 999)}"
            self.contacts[cid] = {
                "id": cid, "name": f"{first} {last}", "first_name": first, "last_name": last,
                "responsible_user_id": 14314894, "created_at": created, "updated_at": updated,
                "custom_fields_values": [
                    {"field_id": 1423267, "field_name": "Телефон", "field_code": "PHONE", "field_type": "multitext",
                     "values": [{"value": phone, "enum_code": "MOB"}]},
                    {"field_id": 1532229, "field_name": "Telegram username:", "field_code": None,
                     "field_type": "url", "values": [{"value": tg}]},
                ]}
            manager = rnd.choice(["Durdona", "Durdona", "Nozima"])
            resp = 14314894 if manager == "Durdona" else 14314882
            cf = [self._cfv(L.F.SALES_MANAGER, self._enum_val(L.F.SALES_MANAGER, manager)),
                  self._cfv(L.F.SOURCE, self._enum_val(L.F.SOURCE, rnd.choice(["Instagram", "Instagram", "Telegram", "Target"])))]
            if rnd.random() < .8:
                cf.append(self._cfv(L.F.COURSE, self._enum_val(L.F.COURSE)))
            if rnd.random() < .6:
                cf += [self._cfv(L.F.GENDER, self._enum_val(L.F.GENDER)),
                       self._cfv(L.F.AGE, [{"value": str(rnd.randint(19, 52))}]),
                       self._cfv(L.F.ADDRESS, [{"value": rnd.choice(_CITIES)}]),
                       self._cfv(L.F.JOB, [{"value": rnd.choice(_JOBS)}]),
                       self._cfv(L.F.LEVEL, self._enum_val(L.F.LEVEL, rnd.choice(["Beginner", "Beginner", "Elementary"])))]
            stage_trial = status_id in (89097582, 89137554, 89407062, 142, 89368282, 89368290)
            if stage_trial:
                when = created + rnd.randint(1, 6) * 86400 + 15 * 3600
                if status_id in (89097582, 89368282):
                    when = self.now + rnd.randint(-1, 6) * 86400 + rnd.choice([14, 16, 19]) * 3600
                cf.append(self._cfv(L.F.TRIAL_DATE, [{"value": when}]))
                ts = "Belgilandi" if status_id in (89097582, 89368282) else "O'tdi"
                cf.append(self._cfv(L.F.TRIAL_STATUS, self._enum_val(L.F.TRIAL_STATUS, ts)))
            price = 0
            closed_at = None
            if status_id == 142:
                price = rnd.choice([90, 120, 144, 150, 160, 180, 250])
                partial = rnd.random() < .25
                paid = price - (rnd.choice([30, 60, 72]) if partial else 0)
                start = created + rnd.randint(3, 10) * 86400
                cf += [self._cfv(L.F.PAID_AMOUNT, [{"value": f"{paid}$"}]),
                       self._cfv(L.F.PAY_STATUS, self._enum_val(L.F.PAY_STATUS, "Qisman" if partial else "To'liq to'langan")),
                       self._cfv(L.F.PAY_METHOD, self._enum_val(L.F.PAY_METHOD, "Zell")),
                       self._cfv(L.F.TEACHER, self._enum_val(L.F.TEACHER)),
                       self._cfv(L.F.START_DATE, [{"value": start}]),
                       self._cfv(L.F.WEEKDAYS, self._enum_val(L.F.WEEKDAYS)),
                       self._cfv(L.F.END_DATE, [{"value": start + rnd.choice([30, 45, 60]) * 86400}]),
                       self._cfv(L.F.STUDENT_STATUS, self._enum_val(L.F.STUDENT_STATUS, "Aktiv")),
                       self._cfv(L.F.LESSONS_TOTAL, [{"value": str(rnd.choice([12, 16, 24]))}]),
                       self._cfv(L.F.GROUP_LINK, [{"value": "https://t.me/+demoGroupLink"}])]
                if partial:
                    cf.append(self._cfv(L.F.DEBT_AMOUNT, [{"value": f"{price - paid}$"}]))
                closed_at = updated
            elif status_id == 143:
                cf.append(self._cfv(L.F.LOSS_REASON, self._enum_val(L.F.LOSS_REASON)))
                closed_at = updated
            elif status_id in (89368326, 89368294):
                cf.append(self._cfv(L.F.GROUP_LINK, [{"value": "https://t.me/+demoGroupLink"}]))
            if rnd.random() < .3:
                cf.append(self._cfv(1423281, [{"value": rnd.choice(["instagram", "facebook"])}]))
            lid = next(self._ids)
            self.leads[lid] = {
                "id": lid, "name": f"{first} {last}", "price": price, "pipeline_id": pipeline["id"],
                "status_id": status_id, "responsible_user_id": resp, "loss_reason_id": None,
                "created_at": created, "updated_at": updated, "closed_at": closed_at,
                "custom_fields_values": cf, "_embedded": {"contacts": [{"id": cid, "is_main": True}], "tags": []},
            }
            if rnd.random() < .5:
                self.notes[lid] = [
                    {"id": next(self._ids), "note_type": "call_out", "created_by": resp, "created_at": created + 900,
                     "params": {"duration": rnd.randint(30, 400), "phone": phone}},
                    {"id": next(self._ids), "note_type": "common", "created_by": resp, "created_at": created + 1200,
                     "params": {"text": rnd.choice(["Sinov darsiga yozildi", "Narxni so'radi, o'ylab ko'radi",
                                                    "Kechqurun qayta qo'ng'iroq qilish kerak", "Guruh linki yuborildi"])}},
                ]
            if status_id not in (142, 143) and rnd.random() < .35:
                tid = next(self._ids)
                self.tasks[tid] = {
                    "id": tid, "entity_type": "leads", "entity_id": lid, "task_type_id": 1,
                    "text": rnd.choice(["Qayta qo'ng'iroq qilish", "Sinov darsini eslatish", "To'lov haqida so'rash"]),
                    "complete_till": self.now + rnd.randint(-2, 4) * 86400, "is_completed": False,
                    "responsible_user_id": resp, "created_at": updated, "updated_at": updated, "result": None}

    # ------------------------------------------------------------ yordamchi
    def _hit(self, what, payload=None):
        self.calls.append((what, payload))
        if self.fail_next is not None:
            exc, self.fail_next = self.fail_next, None
            raise exc

    def _tick(self) -> int:
        with self._lock:
            self.now = max(self.now + 1, int(time.time()))
            return self.now

    # --------------------------------------------------------------- lidlar
    def iter_leads(self, updated_from: int | None = None):
        self._hit("leads")
        for l in sorted(self.leads.values(), key=lambda x: x["updated_at"]):
            if updated_from is None or l["updated_at"] >= updated_from:
                yield copy.deepcopy(l)

    def get_lead(self, lead_id: int):
        self._hit("lead", lead_id)
        l = self.leads.get(int(lead_id))
        return copy.deepcopy(l) if l else None

    def update_lead(self, lead_id: int, body: dict) -> dict:
        self._hit("update_lead", (lead_id, body))
        l = self.leads[int(lead_id)]
        for k in ("name", "price", "responsible_user_id", "status_id", "pipeline_id"):
            if k in body:
                l[k] = body[k]
        if body.get("status_id") in (142, 143):
            l["closed_at"] = self._tick()
        for item in body.get("custom_fields_values") or []:
            self._set_cf(l, item["field_id"], item["values"])
        l["updated_at"] = self._tick()
        return {"id": l["id"], "updated_at": l["updated_at"]}

    def _set_cf(self, entity: dict, fid: int, values):
        cfv = entity.setdefault("custom_fields_values", []) or []
        entity["custom_fields_values"] = [f for f in cfv if f["field_id"] != fid]
        if values:
            full = []
            f = self._fields.get(fid)
            for v in values:
                v = dict(v)
                if f and f.get("enums") and v.get("enum_id"):
                    v["value"] = next((e["value"] for e in f["enums"] if e["id"] == v["enum_id"]), "")
                full.append(v)
            entry = self._cfv(fid, full)
            if fid == 1423267:
                entry.update({"field_code": "PHONE", "field_name": "Телефон", "field_type": "multitext"})
            if fid == 1532229:
                entry.update({"field_name": "Telegram username:", "field_type": "url"})
            entity["custom_fields_values"].append(entry)

    def remote_edit(self, lead_id: int, field_id: int | None = None, values=None, **top):
        """Testlar uchun: amoCRM'da kimdir lidni o'zgartirganini imitatsiya qiladi."""
        l = self.leads[int(lead_id)]
        if field_id:
            self._set_cf(l, field_id, values)
        l.update(top)
        l["updated_at"] = self._tick()

    def create_leads_complex(self, items: list[dict]) -> list[dict]:
        self._hit("complex", items)
        out = []
        for it in items:
            lid, cid = next(self._ids), next(self._ids)
            now = self._tick()
            ct = (it.get("_embedded") or {}).get("contacts", [{}])[0]
            self.contacts[cid] = {"id": cid, "name": ct.get("first_name", ""), "first_name": ct.get("first_name", ""),
                                  "last_name": "", "responsible_user_id": it.get("responsible_user_id", 14308826),
                                  "created_at": now, "updated_at": now, "custom_fields_values": []}
            for f in ct.get("custom_fields_values") or []:
                fid = f.get("field_id") or (1423267 if f.get("field_code") == "PHONE" else None)
                if fid:
                    self._set_cf(self.contacts[cid], fid, f["values"])
            pipeline = next(p for p in self.snap["pipelines"] if p["id"] == it["pipeline_id"])
            status = it.get("status_id") or next(s["id"] for s in pipeline["statuses"] if s["type"] != 1)
            self.leads[lid] = {"id": lid, "name": it["name"], "price": it.get("price", 0),
                               "pipeline_id": it["pipeline_id"], "status_id": status,
                               "responsible_user_id": it.get("responsible_user_id", 14308826),
                               "loss_reason_id": None, "created_at": now, "updated_at": now, "closed_at": None,
                               "custom_fields_values": [],
                               "_embedded": {"contacts": [{"id": cid, "is_main": True}], "tags": []}}
            for f in it.get("custom_fields_values") or []:
                self._set_cf(self.leads[lid], f["field_id"], f["values"])
            out.append({"id": lid, "contact_id": cid, "merged": False})
        return out

    def get_lead_notes(self, lead_id: int) -> list[dict]:
        self._hit("notes", lead_id)
        return copy.deepcopy(sorted(self.notes.get(int(lead_id), []), key=lambda n: -n["created_at"]))

    def add_lead_note(self, lead_id: int, text: str) -> dict:
        self._hit("add_note", (lead_id, text))
        n = {"id": next(self._ids), "note_type": "common", "created_by": 14308826, "created_at": self._tick(),
             "params": {"text": text}}
        self.notes.setdefault(int(lead_id), []).append(n)
        self.leads[int(lead_id)]["updated_at"] = self.now
        return copy.deepcopy(n)

    # ------------------------------------------------------------ kontaktlar
    def iter_contacts(self, updated_from: int | None = None):
        self._hit("contacts")
        for c in sorted(self.contacts.values(), key=lambda x: x["updated_at"]):
            if updated_from is None or c["updated_at"] >= updated_from:
                yield copy.deepcopy(c)

    def get_contact(self, contact_id: int):
        self._hit("contact", contact_id)
        c = self.contacts.get(int(contact_id))
        return copy.deepcopy(c) if c else None

    def update_contact(self, contact_id: int, body: dict) -> dict:
        self._hit("update_contact", (contact_id, body))
        c = self.contacts[int(contact_id)]
        if "name" in body:
            c["name"] = body["name"]
        for item in body.get("custom_fields_values") or []:
            self._set_cf(c, item["field_id"], item["values"])
        c["updated_at"] = self._tick()
        return {"id": c["id"]}

    # ------------------------------------------------------------- vazifalar
    def iter_tasks(self, updated_from: int | None = None):
        self._hit("tasks")
        for t in sorted(self.tasks.values(), key=lambda x: x["updated_at"]):
            if updated_from is None or t["updated_at"] >= updated_from:
                yield copy.deepcopy(t)

    def create_task(self, task: dict) -> dict:
        self._hit("create_task", task)
        tid = next(self._ids)
        now = self._tick()
        self.tasks[tid] = {"id": tid, "is_completed": False, "result": None, "created_at": now,
                           "updated_at": now, "responsible_user_id": task.get("responsible_user_id", 14308826),
                           **task}
        return {"id": tid}

    def update_task(self, task_id: int, body: dict) -> dict:
        self._hit("update_task", (task_id, body))
        t = self.tasks[int(task_id)]
        t.update({k: v for k, v in body.items() if k in ("is_completed", "text", "complete_till")})
        if body.get("result"):
            t["result"] = body["result"]
        t["updated_at"] = self._tick()
        return {"id": t["id"]}

    def deleted_entity_ids(self, event_type: str, since: int) -> list[int]:
        self._hit("events", event_type)
        return [e["entity_id"] for e in self.events if e["type"] == event_type and e["created_at"] >= since]

    def delete_lead(self, lead_id: int) -> None:
        """Testlar uchun: amoCRM'da lid o'chirilganini imitatsiya qiladi."""
        self.leads.pop(int(lead_id), None)
        self.events.append({"type": "lead_deleted", "entity_id": int(lead_id), "created_at": self._tick()})
