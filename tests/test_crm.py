"""CRM bo'limi: amoCRM yadrosi (sinxron, ziddiyat, majburiy maydonlar), bitta voronka va panel API.

Haqiqiy amoCRM'ga ulanmaydi — soxta mijoz (lisanbot/crm/demo.py) Lisan'ning haqiqiy sxemasi bilan ishlaydi.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.crm import lisan_layout as L
from lisanbot.crm.amo_client import AmoError
from lisanbot.crm.db import Database
from lisanbot.crm.demo import FakeAmoClient
from lisanbot.crm.schema import Schema
from lisanbot.crm.services import CrmService, ValidationError
from lisanbot.crm.sync import SyncEngine, parse_webhook
from lisanbot.crm.utils import jload
from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Role, StudentStatus, User
from lisanbot.services import crm, people
from lisanbot.web import build_app

from .conftest import OWNER_TG
from .test_webapp import call

SALES_TG, TEACHER_TG = 2002, 2004


# ================================================================ yadro (sinxron SQLite + soxta amoCRM)
@pytest.fixture()
def ext(tmp_path):
    db = Database(str(tmp_path / "crm.sqlite3"))
    schema = Schema(db)
    client = FakeAmoClient(seed=3, n_leads=80)
    engine = SyncEngine(db, client, schema)
    engine.full_sync()
    return SimpleNamespace(db=db, schema=schema, client=client, engine=engine,
                           service=CrmService(db, schema, engine, client, None))


def _open_lead(ext, pipeline=L.PIPELINE_UZB):
    row = ext.db.one("""SELECT id FROM leads WHERE pipeline_id=? AND status_id NOT IN (142,143)
                        AND status_id NOT IN (SELECT id FROM statuses WHERE type=1) ORDER BY id LIMIT 1""", (pipeline,))
    return row["id"]


def _cf(remote: dict) -> dict:
    return {f["field_id"]: f["values"] for f in remote["custom_fields_values"]}


def test_full_sync_loads_everything(ext):
    assert ext.db.scalar("SELECT COUNT(*) FROM leads") == len(ext.client.leads)
    assert ext.db.scalar("SELECT COUNT(*) FROM contacts") == len(ext.client.contacts)
    assert len(ext.schema.pipelines()) == 2
    assert [s["title"] for s in ext.schema.lead_sections()][:3] == ["To'lov", "Call-Center", "Sotuv bo'limi"]
    assert {f["name"] for f in ext.schema.required_fields_for(L.PIPELINE_UZB, 143)} == {"Otkaz sababi:"}


def test_update_lead_pushes_to_amo(ext):
    lid = _open_lead(ext)
    teacher = ext.schema.field(L.F.TEACHER)["enums"][2]["id"]
    res = ext.service.update_lead(lid, price="150", cf_raw={str(L.F.TEACHER): str(teacher), str(L.F.AGE): "27"},
                                  actor="Test")
    assert res["push"] == "done"
    remote = ext.client.leads[lid]
    assert remote["price"] == 150
    assert _cf(remote)[L.F.TEACHER][0]["enum_id"] == teacher
    assert _cf(remote)[L.F.AGE][0]["value"] == "27"
    assert ext.db.lead(lid)["pending"] == 0


def test_conflict_same_field_and_force(ext):
    lid = _open_lead(ext)
    ext.client.fail_next = AmoError("offline")
    ext.service.update_lead(lid, cf_raw={str(L.F.ADDRESS): "Chicago, IL"})
    ext.client.remote_edit(lid, L.F.ADDRESS, [{"value": "New York"}])  # bu orada amoCRM'da ham o'zgardi
    assert ext.engine.push_pending()["conflict"] == 1
    item = dict(ext.db.one("SELECT * FROM outbox WHERE status='conflict'"))
    assert "New York" in item["error"]
    assert ext.db.lead(lid)["cf"][str(L.F.ADDRESS)][0]["value"] == "New York"
    item["payload"] = jload(item["payload"])
    assert ext.engine.push_item(item, force=True) == "done"
    assert _cf(ext.client.leads[lid])[L.F.ADDRESS][0]["value"] == "Chicago, IL"


def test_offline_change_survives_pull(ext):
    lid = _open_lead(ext)
    ext.client.fail_next = AmoError("offline")
    assert ext.service.update_lead(lid, name="Yangi nom")["push"] == "pending"
    ext.client.remote_edit(lid, L.F.ADDRESS, [{"value": "Dallas"}])
    ext.engine.incremental_sync()
    local = ext.db.lead(lid)
    assert local["name"] == "Yangi nom" and local["pending"] == 1
    assert local["cf"][str(L.F.ADDRESS)][0]["value"] == "Dallas"
    ext.engine.cycle()
    assert ext.client.leads[lid]["name"] == "Yangi nom" and ext.db.lead(lid)["pending"] == 0


def test_required_fields_and_unsorted(ext):
    lid = _open_lead(ext)
    with pytest.raises(ValidationError) as e:
        ext.service.move_lead(lid, L.PIPELINE_UZB, 143)
    assert [f["id"] for f in e.value.missing] == [L.F.LOSS_REASON]
    reason = ext.schema.field(L.F.LOSS_REASON)["enums"][0]["id"]
    assert ext.service.move_lead(lid, L.PIPELINE_UZB, 143, cf_raw={str(L.F.LOSS_REASON): str(reason)})["push"] == "done"
    assert ext.client.leads[lid]["status_id"] == 143
    lid2 = _open_lead(ext)
    with pytest.raises(ValidationError):
        ext.service.move_lead(lid2, L.PIPELINE_UZB, 89368326)  # «Guruh linki yuborildi» — havola majburiy
    ext.service.move_lead(lid2, L.PIPELINE_UZB, 89368326, cf_raw={str(L.F.GROUP_LINK): "@lisan_group"})
    assert _cf(ext.client.leads[lid2])[L.F.GROUP_LINK][0]["value"] == "https://t.me/lisan_group"
    with pytest.raises(ValidationError):
        ext.service.move_lead(lid2, L.PIPELINE_UZB, 89097566)  # «Неразобранное»ga qo'lda o'tkazib bo'lmaydi


def test_notes_tasks_contacts_deleted(ext):
    lid = _open_lead(ext)
    assert ext.service.add_note(lid, "Qo'ng'iroq qilindi", actor="Durdona")["push"] == "done"
    assert any("Qo'ng'iroq qilindi" in n["display"] for n in ext.service.lead_notes(lid))
    assert ext.service.create_task(lid, "Sinov darsini eslatish", ext.client.now + 3600, 1, 14314894)["push"] == "done"
    task = ext.db.one("SELECT * FROM tasks WHERE entity_id=? AND text=?", (lid, "Sinov darsini eslatish"))
    assert task and task["id"] > 0
    assert ext.service.complete_task(task["id"], "Eslatildi")["push"] == "done"
    assert ext.client.tasks[task["id"]]["is_completed"] is True
    cid = next(iter(ext.client.contacts))
    assert ext.service.update_contact(cid, name="Ism Familiya", phones="+998901112233\n+13125550000")["push"] == "done"
    assert ext.client.contacts[cid]["name"] == "Ism Familiya"
    ext.client.delete_lead(lid)
    ext.engine.incremental_sync()
    assert ext.db.lead(lid)["is_deleted"] == 1


def test_webhook_parse(ext):
    form = {"leads[status][0][id]": "123", "leads[update][0][id]": "456", "contacts[update][0][id]": "789",
            "leads[delete][0][id]": "999", "account[subdomain]": "demo"}
    assert parse_webhook(form) == ({123, 456}, {789}, {999})
    lid = _open_lead(ext)
    ext.client.remote_edit(lid, name="Webhookdan")
    ext.engine.handle_webhook({"leads[update][0][id]": str(lid)})
    assert ext.db.lead(lid)["name"] == "Webhookdan"


def test_amo_client_requests(monkeypatch):
    from lisanbot.crm import amo_client as ac

    class Resp:
        def __init__(self, status, data=None):
            self.status_code, self._d = status, data
            self.text = "" if data is None else str(data)
            self.headers = {}

        def json(self):
            return self._d

    class Sess:
        def __init__(self, script):
            self.script, self.calls, self.headers = list(script), [], {}

        def request(self, method, url, params=None, json=None, timeout=None):
            self.calls.append((method, url, dict(params or {}), json))
            return self.script.pop(0)

    monkeypatch.setattr(ac.time, "sleep", lambda s: None)
    page1 = {"_embedded": {"leads": [{"id": i} for i in range(250)]}, "_links": {"next": {"href": "x"}}}
    sess = Sess([Resp(429, {}), Resp(200, page1), Resp(200, {"_embedded": {"leads": [{"id": 999}]}, "_links": {}})])
    client = ac.AmoClient("lisandemo", "TOKEN", session=sess, min_interval=0)
    assert sess.headers["Authorization"] == "Bearer TOKEN"
    assert len(list(client.iter_leads(updated_from=1700000000))) == 251
    assert sess.calls[1][1] == "https://lisandemo.amocrm.ru/api/v4/leads"
    with pytest.raises(ac.AmoAuthError):
        ac.AmoClient("x", "T", session=Sess([Resp(401, {"title": "Unauthorized"})]), min_interval=0).get_account()


# ================================================================ platforma bilan bog'lanish
@pytest.fixture()
def amo(ctx, tmp_path):
    return crm.setup(ctx, FakeAmoClient(seed=3, n_leads=60), demo=True, db_path=str(tmp_path / "crm.sqlite3"))


async def _cycle(ctx, c, now=None):
    async with ctx.sessionmaker() as s:
        res = await crm.cycle(s, ctx, c, now or utcnow())
        await s.commit()
        return res


async def test_single_funnel_pushes_new_platform_leads(ctx, team, amo):
    t0 = utcnow()
    await _cycle(ctx, amo, t0)  # birinchi sinxron: shu paytdan keyingi lidlar amoCRM'ga yoziladi
    existing_phone = next(p for c in amo.client.contacts.values() for f in c["custom_fields_values"]
                          if f.get("field_code") == "PHONE" or f.get("field_id") == 1423267 for p in [f["values"][0]["value"]])
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        old, _ = await people.create_person(s, Role.STUDENT, "Eski Lid", sales, phone="+19175550111", sales_id=sales.id)
        old.created_at = t0 - timedelta(days=3)  # CRM ulanishidan oldingi lid — amoCRM'ga yozilmaydi
        new, _ = await people.create_person(s, Role.STUDENT, "Botdan Keldi", sales, phone="+19175550222",
                                            sales_id=sales.id, source="Instagram")
        new.tg_username, new.created_at = "botdan_keldi", t0 + timedelta(seconds=5)
        dup, _ = await people.create_person(s, Role.STUDENT, "Chatdan", sales, phone=existing_phone, source="Telegram")
        dup.created_at = t0 + timedelta(seconds=6)
        await s.commit()
        ids = (old.id, new.id, dup.id)
    n_before = len(amo.client.leads)
    res = await _cycle(ctx, amo, t0 + timedelta(minutes=1))
    assert res["created"] == 1 and len(amo.client.leads) == n_before + 1
    async with ctx.sessionmaker() as s:
        old, new, dup = [await s.get(User, i) for i in ids]
        assert old.amo_lead_id is None
        assert dup.amo_lead_id in amo.client.leads  # raqam amoCRM'da bor edi — yangisi yaratilmadi, bog'landi
        remote = amo.client.leads[new.amo_lead_id]
    assert remote["status_id"] == 89285310 and remote["pipeline_id"] == L.PIPELINE_UZB  # «Instagram» bosqichi
    assert remote["responsible_user_id"] == 14314894  # Durdona ↔ Durdona
    vals = _cf(remote)
    assert vals[L.F.SOURCE][0]["value"] == "Instagram"
    assert vals[L.F.SALES_MANAGER][0]["value"] == "Durdona"
    assert vals[L.F.TELEGRAM][0]["value"] == "@botdan_keldi"
    notes = [n["params"].get("text", "") for n in amo.client.notes.get(new.amo_lead_id, [])]
    assert any("Platformadan keldi" in t for t in notes)
    assert (await _cycle(ctx, amo, t0 + timedelta(minutes=2)))["created"] == 0  # ikkinchi marta yaratilmaydi


async def test_russian_lead_goes_to_russ_pipeline(ctx, team, amo):
    t0 = utcnow()
    await _cycle(ctx, amo, t0)
    async with ctx.sessionmaker() as s:
        u, _ = await people.create_person(s, Role.STUDENT, "Ivan", None, phone="+79161234567", source="Telegram")
        u.lang, u.created_at = "ru", t0 + timedelta(seconds=5)
        await s.commit()
        uid = u.id
    await _cycle(ctx, amo, t0 + timedelta(minutes=1))
    async with ctx.sessionmaker() as s:
        remote = amo.client.leads[(await s.get(User, uid)).amo_lead_id]
    assert remote["pipeline_id"] == L.PIPELINE_RUS and remote["status_id"] == 89249130  # «Телеграм»


# ================================================================ panel API va webhook
async def test_crm_api_flow(ctx, team, amo):
    await _cycle(ctx, amo)
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        st, me = await call(client, SALES_TG, "me")
        assert me["crm"]["connected"] is True and me["crm"]["demo"] is True
        st, b = await call(client, SALES_TG, "crm/board")
        assert st == 200 and b["pipeline_id"] == L.PIPELINE_UZB and b["columns"]
        assert b["me_amo"] == "14314894" and b["fids"]["course"] == L.F.COURSE
        st, mine = await call(client, SALES_TG, "crm/board?mine=1")
        assert all(x["responsible"] == "Durdona" for c in mine["columns"] for x in c["leads"])
        lid = next(x["id"] for c in b["columns"] if not c["closed"] and c["type"] != 1 for x in c["leads"])
        st, card = await call(client, SALES_TG, f"crm/leads/{lid}")
        assert st == 200 and card["sections"] and card["amo_url"].endswith(f"/leads/detail/{lid}")
        # majburiy maydon: «Rad etildi» → sabab so'raladi
        st, r = await call(client, SALES_TG, f"crm/leads/{lid}/move", {"pipeline_id": L.PIPELINE_UZB, "status_id": 143})
        assert st == 200 and r["ok"] is False and [f["id"] for f in r["missing"]] == [L.F.LOSS_REASON]
        reason = r["missing"][0]["enums"][0]["id"]
        st, r = await call(client, SALES_TG, f"crm/leads/{lid}/move",
                           {"pipeline_id": L.PIPELINE_UZB, "status_id": 143, "cf": {str(L.F.LOSS_REASON): str(reason)}})
        assert r["ok"] is True and amo.client.leads[lid]["status_id"] == 143
        st, r = await call(client, SALES_TG, f"crm/leads/{lid}", {"price": "250", "cf": {str(L.F.AGE): "31"}})
        assert r["ok"] and amo.client.leads[lid]["price"] == 250
        st, r = await call(client, SALES_TG, f"crm/leads/{lid}/note", {"text": "Narxni so'radi"})
        assert st == 200 and r["push"] == "done"
        st, r = await call(client, SALES_TG, f"crm/leads/{lid}/task", {"text": "Qayta qo'ng'iroq", "due": "2030-01-05T10:00", "type": 1})
        assert st == 200 and r["push"] == "done"
        st, tasks = await call(client, SALES_TG, "crm/tasks?mine=1")
        t = next(x for x in tasks["items"] if x["text"] == "Qayta qo'ng'iroq")
        assert t["lead_id"] == lid and t["responsible"] == "Durdona"
        st, r = await call(client, SALES_TG, f"crm/tasks/{t['id']}/done", {"result": "Gaplashildi"})
        assert st == 200 and amo.client.tasks[t["id"]]["is_completed"] is True
        st, cs = await call(client, SALES_TG, "crm/contacts?q=" + card["contacts"][0]["name"].split()[0])
        assert st == 200 and cs["items"]
        st, rep = await call(client, SALES_TG, "crm/report")
        assert st == 200 and rep["kpi"]["leads"] > 0 and rep["managers"]
        st, r = await call(client, SALES_TG, "crm/leads", {"name": "Yangi Mijoz", "phone": "+13125550199",
                                                           "status_id": 89285314, "cf": {str(L.F.SOURCE): ""}})
        assert st == 200 and amo.client.leads[r["id"]]["responsible_user_id"] == 14314894
        # huquqlar: o'qituvchi CRM'ni ko'rmaydi, sotuv — sinxron sozlamasini
        assert (await call(client, TEACHER_TG, "crm/board"))[0] == 403
        assert (await call(client, SALES_TG, "crm/sync"))[0] == 403
        st, sy = await call(client, OWNER_TG, "crm/sync")
        assert st == 200 and sy["connected"] and sy["leads"] > 0 and sy["demo"]
        st, r = await call(client, OWNER_TG, "crm/sync/run", {"full": True})
        assert st == 200 and r["ok"]
    finally:
        await client.close()


async def test_crm_not_connected(ctx, team):
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        st, me = await call(client, OWNER_TG, "me")
        assert me["crm"]["connected"] is False
        st, r = await call(client, OWNER_TG, "crm/board")
        assert st == 409 and r["code"] == "crm_off"
        st, r = await call(client, OWNER_TG, "crm/sync")
        assert st == 200 and r["connected"] is False
    finally:
        await client.close()


async def test_amocrm_webhook_route_and_student_link(ctx, team, amo):
    ctx.config = ctx.config.__class__(**{**ctx.config.__dict__, "crm_webhook_secret": "wh-secret-123"})
    await _cycle(ctx, amo)
    lid = next(iter(amo.client.leads))
    phone = amo.db.lead_contacts(lid)[0]["phones"][0]
    async with ctx.sessionmaker() as s:  # amoCRM'dagi lid platformada ham bor (eski o'quvchi) — raqam bo'yicha bog'lanadi
        u, _ = await people.create_person(s, Role.STUDENT, "Eski O'quvchi", None, phone=phone)
        u.status = StudentStatus.ACTIVE
        await s.commit()
    await _cycle(ctx, amo)
    async with ctx.sessionmaker() as s:
        u = await s.scalar(select(User).where(User.full_name == "Eski O'quvchi"))
        assert u.amo_lead_id is not None
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        r = await client.post("/webhooks/amocrm/wrong", data={"leads[update][0][id]": str(lid)})
        assert r.status == 404
        amo.client.remote_edit(lid, name="amoCRM'da o'zgardi")
        r = await client.post("/webhooks/amocrm/wh-secret-123", data={"leads[update][0][id]": str(lid)})
        assert r.status == 200
        for _ in range(50):
            if amo.db.lead(lid)["name"] == "amoCRM'da o'zgardi":
                break
            await asyncio.sleep(0.05)
        assert amo.db.lead(lid)["name"] == "amoCRM'da o'zgardi"
        st, card = await call(client, OWNER_TG, f"crm/leads/{u.amo_lead_id}")
        assert st == 200 and card["platform"]["name"] == "Eski O'quvchi"
        st, sd = await call(client, OWNER_TG, f"students/{u.id}")
        assert st == 200 and sd["amo_lead_id"] == u.amo_lead_id
    finally:
        await client.close()
