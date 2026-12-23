"""CRM bo'limi: o'zimizning voronka (amoCRM'siz) va unga ulangan lid manbalari.

Tekshiriladi: standart tuzilma, lid yaratish / bosqich / majburiy maydonlar, saralanmagan murojaatlar,
takroriy murojaat, platforma lidlari va holati, Quo qo'ng'iroqlari, sayt formasi, Telegram biznes chatlari,
Instagram/Messenger (Meta) va panel API (ruxsatlar bilan).
"""
from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import (
    Course,
    CrmContact,
    CrmLead,
    CrmMessage,
    CrmNote,
    CrmPipeline,
    CrmStage,
    CrmTask,
    Enrollment,
    Lesson,
    Payment,
    PhoneCall,
    Role,
    StudentStatus,
    User,
)
from lisanbot.services import crm as C
from lisanbot.services import crm_inbox as I
from lisanbot.services import people
from lisanbot.services.core import get_setting, put_setting
from lisanbot.web import build_app

from .conftest import OWNER_TG
from .test_webapp import call

SALES_TG, TEACHER_TG = 2002, 2004


@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def _sc(s, ctx):
    return await C.load_schema(s, ctx.tz)


def _st(sc, code, pipeline=None):
    return sc.stage_by_code((pipeline or sc.main()).id, code)


async def _notes(s, lead_id):
    return list(await s.scalars(select(CrmNote.text).where(CrmNote.lead_id == lead_id).order_by(CrmNote.id)))


# ================================================================ tuzilma va lid amallari
async def test_default_layout_seeded(ctx):
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        assert [p.name for p in sc.pipelines] == ["Call-Center (UZB)", "Call-Center (RUSS)", "O'qiyotgan o'quvchilar",
                                                  "O'qituvchilar"]
        assert [p.name for p in sc.sales()] == ["Call-Center (UZB)", "Call-Center (RUSS)"]
        main = sc.main()
        kinds = [x.kind for x in sc.stages_of(main.id)]
        assert kinds[0] == C.UNSORTED and kinds[-2:] == [C.WON, C.LOST]
        assert sc.f("course") and sc.f("loss_reason") and sc.f("teacher").type == "staff"
        lost = sc.kind_stage(main.id, C.LOST)
        assert [f.code for f in sc.required_for(lost.id)] == ["loss_reason"]
        assert not await C.ensure_layout(s)  # ikkinchi marta qayta yaratilmaydi


async def test_lead_create_move_required_and_history(ctx, team):
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        sales = await s.get(User, team["sales"])
        c = await C.upsert_contact(s, name="Ali Valiyev", phone="+1 (917) 555-0101", telegram="ali_v")
        course = sc.f("course")
        lead = await C.create_lead(s, sc, sales, name="Ali", contact=c, responsible_id=sales.id,
                                   raw={str(course.id): str(course.options[0]["id"])})
        assert lead.stage_id == sc.first_open(sc.main().id).id
        assert C.text_of(sc, lead, "course") == "General English"
        # oddiy bosqich
        assert await C.move(s, sc, sales, lead, lead.pipeline_id, _st(sc, "trial_set").id)
        # Rad etildi — sababsiz o'tmaydi, maydon so'raladi
        lost = sc.kind_stage(lead.pipeline_id, C.LOST)
        with pytest.raises(C.CrmError) as e:
            await C.move(s, sc, sales, lead, lead.pipeline_id, lost.id)
        assert [m["code"] for m in e.value.missing] == ["loss_reason"]
        task = await C.add_task(s, sc, sales, lead, text="Qayta qo'ng'iroq", due="2030-01-05T10:00")
        assert task.due_at.hour == 5  # Toshkent 10:00 → UTC 05:00
        reason = sc.f("loss_reason")
        assert await C.move(s, sc, sales, lead, lead.pipeline_id, lost.id, {str(reason.id): "Ko'tarmadi"})
        assert lead.closed_at is not None
        assert C.text_of(sc, lead, "loss_reason") == "Ko'tarmadi"
        await s.flush()
        assert task.done and task.result == "Lid yopildi"  # yopilgan lidning vazifasi ham yopiladi
        # saralanmaganga qo'lda qaytarib bo'lmaydi
        with pytest.raises(C.CrmError):
            await C.move(s, sc, sales, lead, lead.pipeline_id, sc.kind_stage(lead.pipeline_id, C.UNSORTED).id)
        # maydon o'zgarishi tarixga yoziladi
        assert await C.update(s, sc, sales, lead, price="250", raw={str(sc.f("age").id): "31"})
        notes = "\n".join(await _notes(s, lead.id))
        assert "Bosqich:" in notes and "Rad etish sababi" in notes and "Byudjet: $0 → $250" in notes and "Yoshi" in notes
        await s.commit()


async def test_intake_duplicate_and_unsorted_accept_decline(ctx, team):
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        sales = await s.get(User, team["sales"])
        a, made = await I.intake(s, ctx, name="Bekzod", phone="+19175550102", source="Instagram", channel="form", sc=sc)
        assert made and sc.stages[a.stage_id].kind == C.UNSORTED  # har qanday manbadan — avval saralanmagan
        b, made2 = await I.intake(s, ctx, name="Bekzod T.", phone="917-555-0102", course="Sprint Speaking",
                                  channel="form", answers={"Savol": "narxi?"}, sc=sc)
        assert not made2 and b.id == a.id  # o'sha raqam — yangi lid ochilmaydi
        assert C.text_of(sc, a, "course") == "Sprint Speaking"
        assert any("Takroriy murojaat" in n and "narxi?" in n for n in await _notes(s, a.id))
        # saralanmagan → qabul qilish / rad etish
        u, _ = await I.intake(s, ctx, name="Yangi", telegram="@new_one", source="Telegram", channel="tg",
                              sc=sc)
        assert sc.stages[u.stage_id].kind == C.UNSORTED and u.responsible_id is None
        await C.accept(s, sc, sales, u)
        assert sc.stages[u.stage_id].code == "telegram" and u.responsible_id == sales.id
        with pytest.raises(C.CrmError):
            await C.accept(s, sc, sales, u)
        v, _ = await I.intake(s, ctx, name="Spam", phone="+15550000000", channel="call", sc=sc)
        k, _ = await I.intake(s, ctx, name="Tel", phone="+15550000001", channel="call", source="Qo'ng'iroq", sc=sc)
        await C.accept(s, sc, sales, k)
        assert sc.stages[k.stage_id].name == "IP telefoniya"
        await C.decline(s, sc, sales, v)  # rad etishda sabab so'ralmaydi
        assert sc.stages[v.stage_id].kind == C.LOST
        # rus tilidagi murojaat — RUSS voronkasiga
        r, _ = await I.intake(s, ctx, name="Иван", phone="+13475550000", lang="ru", channel="form", sc=sc)
        assert sc.pipeline(r.pipeline_id).lang == "ru"
        await s.commit()


# ================================================================ manbalar: platforma, qo'ng'iroqlar
async def test_platform_leads_and_status_mirror(ctx, team):
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        st, _ = await people.create_person(s, Role.STUDENT, "Malika Karimova", sales, invite=False,
                                           phone="+19175550111", source="Instagram", sales_id=sales.id)
        ru, _ = await people.create_person(s, Role.STUDENT, "Ольга", sales, invite=False, phone="+19175550112",
                                           source="Telegram", lang="ru")
        await s.commit()
    async with ctx.sessionmaker() as s:
        res = await I.job(s, ctx)
        await s.commit()
    assert res["created"] == 2
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == st.id))
        assert lead.responsible_id == team["sales"] and sc.stages[lead.stage_id].kind == C.UNSORTED
        ru_lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == ru.id))
        assert sc.pipeline(ru_lead.pipeline_id).lang == "ru"
        u = await s.get(User, st.id)
        u.status = StudentStatus.TRIAL
        await s.commit()
    async with ctx.sessionmaker() as s:
        res = await I.job(s, ctx)
        await s.commit()
    assert res["created"] == 0 and res["moved"] == 1
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == st.id))
        assert sc.stages[lead.stage_id].code == "trial_set"
        assert any("Platformada: sinov darsi belgilandi" in n for n in await _notes(s, lead.id))
        u = await s.get(User, st.id)
        u.status = StudentStatus.ACTIVE
        await s.commit()
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)
        await s.commit()
        sc = await _sc(s, ctx)
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == st.id))
        assert sc.stages[lead.stage_id].kind == C.WON and lead.closed_at is not None


async def test_quo_calls_become_notes(ctx, team):
    async with ctx.sessionmaker() as s:
        s.add(PhoneCall(quo_id="AC0", direction="incoming", client_number="+19175550000"))  # eski — yozilmaydi
        await s.commit()
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)  # birinchi marta faqat oxirgi id eslab qolinadi
        sc = await _sc(s, ctx)
        known, _ = await I.intake(s, ctx, name="Ali", phone="+19175550121", channel="form", sc=sc)
        s.add_all([PhoneCall(quo_id="AC1", direction="outgoing", client_number="+1 917 555 0121", duration_s=95,
                             staff_id=team["sales"], summary="Sinovga rozi"),
                   PhoneCall(quo_id="AC2", direction="incoming", client_number="+19175550999", status="missed")])
        await s.commit()
    async with ctx.sessionmaker() as s:
        res = await I.job(s, ctx)
        await s.commit()
        assert res["calls"] == 2
        txt = await s.scalar(select(CrmNote.text).where(CrmNote.lead_id == known.id, CrmNote.kind == "call_out"))
        assert "1:35" in txt and "Durdona" in txt and "Sinovga rozi" in txt
        new = await s.scalar(select(CrmLead).where(CrmLead.channel == "call"))
        sc = await _sc(s, ctx)
        assert sc.stages[new.stage_id].kind == C.UNSORTED  # notanish raqam — yangi murojaat
        assert await s.scalar(select(func.count()).select_from(CrmLead).where(CrmLead.name == "+19175550000")) == 0


# ================================================================ sayt formasi (webhook)
async def test_form_webhook(ctx, team, client):
    async with ctx.sessionmaker() as s:
        key = await I.secret(s, I.FORM_KEY)
        await s.commit()
    r = await client.post("/webhooks/crm/form/wrong", json={"phone": "+1"})
    assert r.status == 404
    r = await client.post(f"/webhooks/crm/form/{key}", data={"test": "test"})  # Tilda tekshiruvi
    assert r.status == 200
    r = await client.post(f"/webhooks/crm/form/{key}", json={"Name": "Dilnoza", "Phone": "+1 646 555 0101",
                                                             "kurs": "English for Nursing", "utm_source": "instagram",
                                                             "utm_campaign": "dekabr", "Shtat": "NJ"})
    body = await r.json()
    assert r.status == 200 and body["new"]
    r = await client.post(f"/webhooks/crm/form/{key}", json={"name": "Hech kim"})
    assert r.status == 422  # aloqa ma'lumotisiz qabul qilinmaydi
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        lead = await s.get(CrmLead, body["lead_id"])
        assert lead.channel == "form" and lead.utm["utm_campaign"] == "dekabr"
        assert C.text_of(sc, lead, "course") == "English for Nursing" and C.text_of(sc, lead, "source") == "Instagram"
        assert any("shtat: NJ" in n for n in await _notes(s, lead.id))
        new = await I.secret(s, I.FORM_KEY, rotate=True)  # kalitni yangilash — eski manzil ishlamay qoladi
        await s.commit()
    assert new != key
    assert (await client.post(f"/webhooks/crm/form/{key}", json={"phone": "+16465550101"})).status == 404


# ================================================================ Telegram biznes akkaunt
class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text, kw))
        return SimpleNamespace(message_id=900 + len(self.sent))

    async def get_me(self):
        return SimpleNamespace(username="lisan_bot", can_connect_to_business=True)


def _tg_msg(mid, text, *, chat_id=55501, from_id=None, contact=None, conn="BC1", name="Sardor Aliyev", username="sardor_a"):
    chat = SimpleNamespace(id=chat_id, type="private", full_name=name, username=username)
    frm = SimpleNamespace(id=from_id or chat_id, full_name="Sardor Aliyev", language_code="uz")
    return SimpleNamespace(chat=chat, from_user=frm, text=text, caption=None, message_id=mid,
                           business_connection_id=conn, contact=contact)


async def test_telegram_business_chat_and_reply(ctx, team, client):
    ctx.bot = FakeBot()
    async with ctx.sessionmaker() as s:
        conn = SimpleNamespace(id="BC1", is_enabled=True, rights=SimpleNamespace(can_reply=True),
                               user=SimpleNamespace(id=777, full_name="Lisan Academy", username="lisan_academy"))
        await I.tg_connection(s, conn)
        m1 = await I.tg_business_message(s, ctx, _tg_msg(1, "Assalomu alaykum, kurs narxi qancha?"))
        again = await I.tg_business_message(s, ctx, _tg_msg(1, "Assalomu alaykum, kurs narxi qancha?"))
        assert again is None  # Telegram qayta yuborsa — ikki marta yozilmaydi
        await I.tg_business_message(s, ctx, _tg_msg(2, "", contact=SimpleNamespace(phone_number="+19175550133")))
        await I.tg_business_message(s, ctx, _tg_msg(3, "Telefondan javob", from_id=777))  # akkaunt egasi yozdi
        await s.commit()
        lead = await s.get(CrmLead, m1.lead_id)
        sc = await _sc(s, ctx)
        assert sc.stages[lead.stage_id].kind == C.UNSORTED and lead.channel == "tg"
        assert lead.unread == 0  # telefondan javob berilgach — o'qilgan
        dirs = list(await s.scalars(select(CrmMessage.direction).where(CrmMessage.lead_id == lead.id)
                                    .order_by(CrmMessage.id)))
        assert dirs == ["in", "in", "out"]
        c = await s.get(CrmContact, lead.contact_id)
        assert c.phones == ["+19175550133"] and c.telegram == "@sardor_a"
        lead_id = lead.id
        await I.tg_business_message(s, ctx, _tg_msg(4, "Javob kutyapman"))  # mijoz yana yozdi
        await s.commit()
    # chatlar ro'yxati va javob paneldan
    status, d = await call(client, SALES_TG, "crm/chats?unread=1")
    assert status == 200 and [x["lead_id"] for x in d["items"]] == [lead_id]
    status, card = await call(client, SALES_TG, f"crm/leads/{lead_id}")
    assert card["reply"]["can"] and card["status"]["kind"] == C.UNSORTED
    assert [m["dir"] for m in card["messages"]] == ["in", "in", "out", "in"]
    status, r = await call(client, SALES_TG, f"crm/leads/{lead_id}/send", {"text": "Narxi $120, sinov darsi bepul"})
    assert status == 200 and r["ok"]
    chat_id, text, kw = ctx.bot.sent[-1]
    assert chat_id == 55501 and kw["business_connection_id"] == "BC1" and "sinov" in text
    status, d = await call(client, SALES_TG, "crm/chats?unread=1")
    assert d["items"] == []
    # qabul qilish — javob bergan menejerga biriktiriladi
    status, r = await call(client, SALES_TG, f"crm/leads/{lead_id}/accept", {})
    assert r["ok"]
    async with ctx.sessionmaker() as s:
        lead = await s.get(CrmLead, lead_id)
        sc = await _sc(s, ctx)
        assert lead.responsible_id == team["sales"] and sc.stages[lead.stage_id].code == "telegram"
        await put_setting(s, I.TG_BIZ_KEY, {})  # akkaunt uzildi
        await s.commit()
    ctx.bot = None
    status, card = await call(client, SALES_TG, f"crm/leads/{lead_id}")
    assert not card["reply"]["can"] and card["reply"]["why"]


def _conn(cid, uid, name, *, enabled=True, can_reply=True):
    return SimpleNamespace(id=cid, is_enabled=enabled, rights=SimpleNamespace(can_reply=can_reply),
                           user=SimpleNamespace(id=uid, full_name=name, username=name.lower().replace(" ", "_")))


async def test_telegram_business_two_accounts_one_bot(ctx, team, client):
    ctx.bot = FakeBot()
    async with ctx.sessionmaker() as s:
        await I.tg_connection(s, _conn("BC1", 777, "Lisan Academy"))
        await I.tg_connection(s, _conn("BC2", 888, "Lisan Support"))
        a = await I.tg_business_message(s, ctx, _tg_msg(1, "Salom", chat_id=55501, conn="BC1"))
        b = await I.tg_business_message(s, ctx, _tg_msg(1, "Narxi?", chat_id=55502, conn="BC2", name="Aziz Karimov",
                                                        username="aziz_k"))
        await s.commit()
        info = await I.integrations(s, ctx)
    tb = info["tg_business"]
    assert tb["connected"] and len(tb["accounts"]) == 2 and all(x["enabled"] for x in tb["accounts"])
    assert tb["secretary"] is True and a.lead_id != b.lead_id
    assert "id" not in tb["accounts"][0]
    # javob — mijoz yozgan akkaunt orqali
    _, card = await call(client, SALES_TG, f"crm/leads/{b.lead_id}")
    assert card["reply"]["can"] and card["reply"]["via"] == "@lisan_support"
    await call(client, SALES_TG, f"crm/leads/{b.lead_id}/send", {"text": "Narxi $120"})
    await call(client, SALES_TG, f"crm/leads/{a.lead_id}/send", {"text": "Va alaykum assalom"})
    assert [(c, kw["business_connection_id"]) for c, _t, kw in ctx.bot.sent] == [(55502, "BC2"), (55501, "BC1")]
    # ikkinchi akkaunt uzildi — birinchisi ishlayveradi
    async with ctx.sessionmaker() as s:
        await I.tg_connection(s, _conn("BC2", 888, "Lisan Support", enabled=False))
        await s.commit()
    _, card = await call(client, SALES_TG, f"crm/leads/{b.lead_id}")
    assert not card["reply"]["can"] and "uzilgan" in card["reply"]["why"]
    _, card = await call(client, SALES_TG, f"crm/leads/{a.lead_id}")
    assert card["reply"]["can"]
    # o'sha akkaunt qayta ulandi (yangi ulanish id) — eski chatga javob yangisi orqali ketadi
    async with ctx.sessionmaker() as s:
        await I.tg_connection(s, _conn("BC3", 888, "Lisan Support"))
        await s.commit()
        tb = (await I.integrations(s, ctx))["tg_business"]
    assert [x["enabled"] for x in tb["accounts"]] == [True, True]
    _, r = await call(client, SALES_TG, f"crm/leads/{b.lead_id}/send", {"text": "Yana yozdim"})
    assert r["ok"] and ctx.bot.sent[-1][2]["business_connection_id"] == "BC3"


# ================================================================ Instagram / Messenger / Meta lid formalari
def _sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


async def test_meta_webhook_messages_and_leadgen(ctx, team, client, monkeypatch):
    ctx.config = dataclasses.replace(ctx.config, meta_app_secret="appsecret", meta_page_token="PAGETOKEN")
    calls = []

    async def fake_graph(_ctx, method, path, *, params=None, json=None):
        calls.append((method, path, json))
        if path == "me/messages":
            return {"message_id": "m_out_1"}
        if path == "LG1":
            return {"field_data": [{"name": "full_name", "values": ["Shahnoza R."]},
                                   {"name": "phone_number", "values": ["+17185550101"]},
                                   {"name": "qaysi_kurs?", "values": ["Truck"]}],
                    "campaign_name": "Dekabr", "ad_name": "Video 1", "platform": "ig", "form_id": "F1"}
        return {"name": "Kamola Insta"}

    monkeypatch.setattr(I, "_graph", fake_graph)
    async with ctx.sessionmaker() as s:
        verify = await I.secret(s, I.META_VERIFY_KEY)
        await s.commit()
    r = await client.get("/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": verify,
                                                   "hub.challenge": "42"})
    assert r.status == 200 and await r.text() == "42"
    r = await client.get("/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "42"})
    assert r.status == 403
    payload = {"object": "instagram", "entry": [{"id": "PAGE1", "messaging": [
        {"sender": {"id": "IGU1"}, "recipient": {"id": "PAGE1"}, "timestamp": 1765000000000,
         "message": {"mid": "mid1", "text": "Salom, kurslar haqida"}}]}]}
    raw = json.dumps(payload).encode()
    r = await client.post("/webhooks/meta", data=raw, headers={"Content-Type": "application/json"})
    assert r.status == 403  # imzosiz — rad etiladi
    r = await client.post("/webhooks/meta", data=raw, headers={"Content-Type": "application/json",
                                                              "X-Hub-Signature-256": _sign("appsecret", raw)})
    assert r.status == 200
    lg = {"object": "page", "entry": [{"id": "PAGE1", "changes": [{"field": "leadgen", "value": {"leadgen_id": "LG1"}}]}]}
    raw2 = json.dumps(lg).encode()
    r = await client.post("/webhooks/meta", data=raw2, headers={"X-Hub-Signature-256": _sign("appsecret", raw2)})
    assert r.status == 200
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        ig = await s.scalar(select(CrmLead).where(CrmLead.channel == "ig", CrmLead.name == "Kamola Insta"))
        assert ig is not None and sc.stages[ig.stage_id].kind == C.UNSORTED and ig.unread == 1
        form = await s.scalar(select(CrmLead).where(CrmLead.name == "Shahnoza R."))
        assert sc.stages[form.stage_id].kind == C.UNSORTED and form.utm["campaign"] == "Dekabr"
        assert any("qaysi_kurs?: Truck" in n for n in await _notes(s, form.id))
        ig_id = ig.id
    # paneldan Instagram'ga javob
    status, r = await call(client, OWNER_TG, f"crm/leads/{ig_id}/send", {"text": "Salom! Qaysi kurs qiziq?"})
    assert status == 200 and r["ok"]
    assert calls[-1][1] == "me/messages" and calls[-1][2]["recipient"] == {"id": "IGU1"}
    # egasi Instagram ilovasidan yozgan javob (echo) ham yozishmaga qo'shiladi
    echo = {"object": "instagram", "entry": [{"id": "PAGE1", "messaging": [
        {"sender": {"id": "PAGE1"}, "recipient": {"id": "IGU1"},
         "message": {"mid": "mid2", "text": "Ilovadan", "is_echo": True}}]}]}
    raw3 = json.dumps(echo).encode()
    r = await client.post("/webhooks/meta", data=raw3, headers={"X-Hub-Signature-256": _sign("appsecret", raw3)})
    assert r.status == 200
    async with ctx.sessionmaker() as s:
        texts = list(await s.scalars(select(CrmMessage.text).where(CrmMessage.lead_id == ig_id).order_by(CrmMessage.id)))
        assert texts == ["Salom, kurslar haqida", "Salom! Qaysi kurs qiziq?", "Ilovadan"]


# ================================================================ panel API
async def test_crm_api_flow_and_permissions(ctx, team, client):
    status, b = await call(client, OWNER_TG, "crm/board")
    assert status == 200 and len(b["pipelines"]) == 4 and b["code"] is None
    status, sb = await call(client, SALES_TG, "crm/board")  # o'qituvchilar voronkasi sotuvchiga ko'rinmaydi
    assert [p["code"] for p in sb["pipelines"]] == [None, None, C.STUDENTS]
    pid = b["pipeline_id"]
    new_st = next(c["id"] for c in b["columns"] if c["code"] == "new")
    status, r = await call(client, SALES_TG, "crm/leads", {"name": "Jasur", "phone": "+19175550144", "pipeline_id": pid,
                                                          "status_id": new_st,
                                                          "cf": {str(b["fids"]["course"]): b["courses"][1]["id"]}})
    assert status == 200 and r["ok"]
    lid = r["id"]
    # takroriy raqam — ogohlantirish, force bilan baribir yaratiladi
    status, dup = await call(client, SALES_TG, "crm/leads", {"name": "Jasur 2", "phone": "9175550144", "pipeline_id": pid})
    assert dup["ok"] is False and dup["duplicate"]["id"] == lid
    status, r2 = await call(client, SALES_TG, "crm/leads", {"name": "Jasur 2", "phone": "9175550144", "force": True})
    assert r2["ok"]
    status, card = await call(client, SALES_TG, f"crm/leads/{lid}")
    assert card["responsible_user_id"] == team["sales"] and card["can_delete"] is False
    assert [s["title"] for s in card["sections"]] == ["Call-Center", "Sotuv bo'limi", "To'lov"]
    lost = next(s for s in card["pipelines"][0]["statuses"] if s["kind"] == C.LOST)
    status, mv = await call(client, SALES_TG, f"crm/leads/{lid}/move", {"pipeline_id": pid, "status_id": lost["id"]})
    assert status == 200 and mv["ok"] is False and mv["missing"][0]["code"] == "loss_reason"
    miss = mv["missing"][0]
    status, mv = await call(client, SALES_TG, f"crm/leads/{lid}/move",
                            {"pipeline_id": pid, "status_id": lost["id"], "cf": {str(miss["id"]): miss["enums"][0]["id"]}})
    assert mv["ok"]
    status, r = await call(client, SALES_TG, f"crm/leads/{r2['id']}/task",
                           {"text": "Qo'ng'iroq", "due": "2030-02-01T15:00", "type": "call"})
    assert r["ok"]
    status, t = await call(client, SALES_TG, "crm/tasks?mine=1")
    assert [x["type_code"] for x in t["items"]] == ["call"]
    status, r = await call(client, SALES_TG, f"crm/tasks/{t['items'][0]['id']}/done", {"result": "Gaplashdik"})
    assert r["ok"]
    status, r = await call(client, SALES_TG, f"crm/leads/{r2['id']}/note", {"text": "Ertaga sinov"})
    assert r["ok"]
    status, cs = await call(client, SALES_TG, "crm/contacts?q=555014")
    assert cs["items"][0]["leads"] == 2
    status, rep = await call(client, OWNER_TG, "crm/report")
    assert status == 200 and rep["kpi"]["leads"] >= 2 and rep["kpi"]["lost"] == 1
    # platformaga o'quvchi qilib qo'shish va o'quvchi kartasidagi «CRM kartasi»
    status, r = await call(client, SALES_TG, f"crm/leads/{r2['id']}/platform", {})
    assert status == 200 and r["user_id"]
    status, sd = await call(client, OWNER_TG, f"students/{r['user_id']}")
    assert sd["crm_lead_id"] == r2["id"]
    # ruxsatlar: o'qituvchi CRM'ga kirmaydi, sotuvchi o'chira olmaydi va sozlamani o'zgartira olmaydi
    status, _ = await call(client, TEACHER_TG, "crm/board")
    assert status == 403
    status, _ = await call(client, SALES_TG, f"crm/leads/{lid}/delete", {})
    assert status == 403
    status, _ = await call(client, SALES_TG, "crm/settings/option", {"key": "own_only", "on": False})
    assert status == 403
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}/delete", {})
    assert r["ok"]
    status, _ = await call(client, OWNER_TG, f"crm/leads/{lid}")
    assert status == 404


async def test_sales_sees_own_and_unassigned_only(ctx, team, client):
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        owner = await s.get(User, team["owner"])
        other = await C.create_lead(s, sc, owner, name="Rahbarniki", responsible_id=owner.id)
        free = await C.create_lead(s, sc, owner, name="Egasiz")
        await I.intake(s, ctx, name="Yangi murojaat", phone="+19175550155", channel="form",
                       responsible_id=owner.id, sc=sc)
        await s.commit()
    status, b = await call(client, SALES_TG, "crm/board")
    names = {x["name"] for c in b["columns"] for x in c["leads"]}
    assert "Rahbarniki" not in names and {"Egasiz", "Yangi murojaat"} <= names
    status, _ = await call(client, SALES_TG, f"crm/leads/{other.id}")
    assert status == 403
    status, _ = await call(client, SALES_TG, f"crm/leads/{free.id}")
    assert status == 200
    # rahbar sozlamani o'chirsa — sotuvchi hammasini ko'radi
    status, r = await call(client, OWNER_TG, "crm/settings/option", {"key": "own_only", "on": False})
    assert r["ok"]
    status, b = await call(client, SALES_TG, "crm/board")
    assert "Rahbarniki" in {x["name"] for c in b["columns"] for x in c["leads"]}


async def test_settings_pipelines_stages_fields(ctx, team, client):
    status, d = await call(client, OWNER_TG, "crm/settings")
    assert status == 200 and d["can_edit"] and d["integrations"]["form_key"] and d["own_only"] is True
    main = d["pipelines"][0]
    # bosqich qo'shish, nomi va rangi, tartibi
    status, r = await call(client, OWNER_TG, "crm/settings/stage",
                           {"pipeline_id": main["id"], "name": "Qayta aloqa", "color": "#87f2c0"})
    sid = r["id"]
    opens = [s["id"] for s in main["statuses"] if s["kind"] == C.OPEN]
    status, r = await call(client, OWNER_TG, "crm/settings/stages/order", {"ids": [sid, *opens]})
    assert r["ok"]
    status, b = await call(client, OWNER_TG, f"crm/board?pipeline={main['id']}")
    open_cols = [c for c in b["columns"] if c["kind"] == C.OPEN]
    assert open_cols[0]["name"] == "Qayta aloqa" and open_cols[0]["color"] == "#87f2c0"
    # lidi bor bosqich va yopiq bosqich o'chirilmaydi
    status, r = await call(client, OWNER_TG, "crm/leads", {"name": "X", "phone": "+19175550166",
                                                          "pipeline_id": main["id"], "status_id": sid})
    assert r["ok"]
    status, _ = await call(client, OWNER_TG, "crm/settings/stage", {"id": sid, "delete": True})
    assert status == 400
    won = next(s for s in main["statuses"] if s["kind"] == C.WON)
    status, _ = await call(client, OWNER_TG, "crm/settings/stage", {"id": won["id"], "delete": True})
    assert status == 400
    # yangi maydon: variantlar va majburiylik
    status, r = await call(client, OWNER_TG, "crm/settings/field",
                           {"name": "Shtat", "type": "select", "section": "Call-Center",
                            "options": [{"value": "NY"}, {"value": "NJ"}], "required": [won["id"]]})
    fid = r["id"]
    status, d = await call(client, OWNER_TG, "crm/settings")
    f = next(x for x in d["fields"] if x["id"] == fid)
    assert [o["value"] for o in f["options"]] == ["NY", "NJ"] and f["required"] == [won["id"]]
    ny = f["options"][0]["id"]  # variant nomini o'zgartirish id ni saqlaydi
    status, r = await call(client, OWNER_TG, "crm/settings/field",
                           {"id": fid, "options": [{"id": ny, "value": "New York"}, {"value": "PA"}]})
    status, d = await call(client, OWNER_TG, "crm/settings")
    f = next(x for x in d["fields"] if x["id"] == fid)
    assert f["options"][0] == {"id": ny, "value": "New York"} and len(f["options"]) == 2
    # yangi voronka — standart bosqichlar bilan; asosiy voronka o'chirilmaydi
    status, r = await call(client, OWNER_TG, "crm/settings/pipeline", {"name": "Korporativ"})
    status, d = await call(client, OWNER_TG, "crm/settings")
    corp = next(p for p in d["pipelines"] if p["id"] == r["id"])
    assert [s["kind"] for s in corp["statuses"]] == [C.UNSORTED, C.OPEN, C.WON, C.LOST]
    status, _ = await call(client, OWNER_TG, "crm/settings/pipeline", {"id": main["id"], "archive": True})
    assert status == 400
    # sotuvchi sozlamani ko'radi, lekin o'zgartira olmaydi
    status, d = await call(client, SALES_TG, "crm/settings")
    assert status == 200 and d["can_edit"] is False
    assert d["integrations"]["form_key"] is None and d["integrations"]["meta_verify"] is None  # kalitlar yashirin
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(CrmPipeline)) == 5
        assert (await s.get(CrmStage, sid)).color == "#87f2c0"
        assert await get_setting(s, C.OWN_ONLY_KEY, True) is True


async def test_meta_connect_button_sets_webhooks_and_page_subscription(ctx, team, client, monkeypatch):
    ctx.config = dataclasses.replace(ctx.config, meta_app_secret="appsecret", meta_page_token="PAGETOKEN",
                                     public_base_url="https://lisan.example")
    calls = []

    async def fake_graph(_ctx, method, path, token, **q):
        calls.append((method, path, token, q))
        if path == "app":
            return {"id": "111", "name": "Lisan Platforma"}
        if path == "me":
            return {"id": "222", "name": "Lisan Academy", "instagram_business_account": {"username": "lisan.academy"}}
        if path == "111/subscriptions" and q["object"] == "instagram" and fail_ig:
            return {"error": {"message": "Instagram product not added"}}
        return {"success": True}

    monkeypatch.setattr(I, "_graph_raw", fake_graph)
    status, _ = await call(client, SALES_TG, "crm/settings/meta_connect", {})
    assert status == 403  # faqat rahbariyat
    fail_ig = False
    status, r = await call(client, OWNER_TG, "crm/settings/meta_connect", {})
    assert status == 200 and r["ok"] and r["page"] == "Lisan Academy" and r["instagram"] == "lisan.academy"
    async with ctx.sessionmaker() as s:
        verify = await I.secret(s, I.META_VERIFY_KEY)
    subs = [(q["object"], q["fields"], tok) for m, p, tok, q in calls if p == "111/subscriptions"]
    assert subs == [("page", "messages,message_echoes", "111|appsecret"), ("instagram", "messages", "111|appsecret")]
    assert all(q["callback_url"] == "https://lisan.example/webhooks/meta" and q["verify_token"] == verify
               for m, p, tok, q in calls if p == "111/subscriptions")
    assert ("POST", "me/subscribed_apps", "PAGETOKEN") in [(m, p, tok) for m, p, tok, q in calls]
    status, st = await call(client, OWNER_TG, "crm/settings")
    assert st["integrations"]["meta_conn"]["ok"] and st["integrations"]["meta_conn"]["instagram"] == "lisan.academy"
    # Instagram mahsuloti qo'shilmagan — qisman, xato matni bilan
    fail_ig = True
    status, r = await call(client, OWNER_TG, "crm/settings/meta_connect", {})
    assert status == 200 and not r["ok"]
    assert [x["ok"] for x in r["steps"]] == [True, False, True] and "Instagram product" in r["steps"][1]["error"]
    # kalitlar yo'q — tushunarli xato
    ctx.config = dataclasses.replace(ctx.config, meta_page_token=None)
    status, r = await call(client, OWNER_TG, "crm/settings/meta_connect", {})
    assert status == 400 and "META_PAGE_TOKEN" in r["error"]


# ================================================================ o'qiyotgan o'quvchilar va o'qituvchilar voronkalari
def _pay(st_id, enr_id, lessons):
    return Payment(student_id=st_id, enrollment_id=enr_id, lessons=lessons, list_cents=lessons * 2500,
                   amount_cents=lessons * 2500, method="zelle", status="confirmed", confirmed_at=utcnow())


async def _charge(s, st_id, teacher_id, enr_id, n):
    for i in range(n):
        s.add(Lesson(student_id=st_id, teacher_id=teacher_id, enrollment_id=enr_id, kind="regular", status="done",
                     starts_at=utcnow() - timedelta(days=10 - i), charged=True))


async def _student_card(s, sc, uid):
    return await s.scalar(select(CrmLead).where(CrmLead.user_id == uid,
                                                CrmLead.pipeline_id == sc.coded(C.STUDENTS).id))


async def test_students_pipeline_follows_platform(ctx, team, client):
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        course = await s.scalar(select(Course).where(Course.code == "general"))
        st, _ = await people.create_person(s, Role.STUDENT, "Malika Karimova", sales, invite=False, course_id=course.id,
                                           phone="+19175550131", source="Instagram", sales_id=sales.id)
        await s.commit()
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)  # sotuv lidi ochiladi
        await s.commit()
    async with ctx.sessionmaker() as s:
        u = await s.get(User, st.id)
        u.status = StudentStatus.ACTIVE
        enr = Enrollment(student_id=st.id, teacher_id=team["teacher"], course_id=u.course_id, days_per_week=3,
                         tz="America/New_York", status="active")
        s.add(enr)
        await s.flush()
        s.add(_pay(st.id, enr.id, 8))
        await s.commit()
        enr_id = enr.id
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        res = await I.sync_students(s, ctx, sc, force=True)
        await s.commit()
        assert res == {"created": 1, "moved": 0}
        card = await _student_card(s, sc, st.id)
        assert sc.stages[card.stage_id].code == "st_new" and card.responsible_id == team["sales"]
        assert C.text_of(sc, card, "course") == "General English" and C.text_of(sc, card, "teacher") == "Malika Teacher"
        assert C.card_json(sc, card, None)["badges"] == ["General English", "Ustoz: Malika Teacher"]
        assert await I.mirror_status(s, ctx, sc) == 1  # sotuv lidi «To'lov qildi»ga o'tadi, o'quvchi kartasi — yo'q
        sale = await s.scalar(select(CrmLead).where(CrmLead.user_id == st.id, CrmLead.id != card.id))
        assert sc.stages[sale.stage_id].kind == C.WON and sc.stages[card.stage_id].code == "st_new"
        assert await I.sync_students(s, ctx, sc) == {}  # 5 daqiqada bir marta
        await s.commit()
    # 6 dars o'tdi → 2 ta qoldi → «Paket tugayapti»; yangi to'lov → «O'qiyapti»
    async with ctx.sessionmaker() as s:
        await _charge(s, st.id, team["teacher"], enr_id, 6)
        await s.commit()
        sc = await _sc(s, ctx)
        assert await I.sync_students(s, ctx, sc, force=True) == {"created": 0, "moved": 1}
        await s.commit()
        card = await _student_card(s, sc, st.id)
        assert sc.stages[card.stage_id].code == "st_renew"
        assert any("Paket tugayapti (platformadan)" in n for n in await _notes(s, card.id))
        s.add(_pay(st.id, enr_id, 8))
        await s.commit()
        await I.sync_students(s, ctx, sc, force=True)
        await s.commit()
        assert sc.stages[(await _student_card(s, sc, st.id)).stage_id].code == "st_active"
    # qo'lda surilgan karta holat o'zgarmaguncha joyida qoladi; mirror_status bu kartaga tegmaydi
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        card = await _student_card(s, sc, st.id)
        admin = await s.get(User, team["admin"])
        await C.move(s, sc, admin, card, card.pipeline_id, sc.stage_by_code(card.pipeline_id, "st_frozen").id)
        await I.sync_students(s, ctx, sc, force=True)
        assert await I.mirror_status(s, ctx, sc) == 0
        await s.commit()
        assert sc.stages[card.stage_id].code == "st_frozen"
        u = await s.get(User, st.id)
        u.status = StudentStatus.SUSPENDED
        await s.commit()
        await I.sync_students(s, ctx, sc, force=True)
        assert sc.stages[card.stage_id].code == "st_suspended"
        u.status = StudentStatus.LOST
        await s.commit()
        await I.sync_students(s, ctx, sc, force=True)
        await s.commit()
        assert sc.stages[card.stage_id].code == "st_left" and card.closed_at is not None
        assert not [n for n in await _notes(s, card.id) if n.startswith("Platformada")]
    # sotuvchi o'quvchilar voronkasini ko'radi (o'zinikimi — farqi yo'q), lekin unga lid qo'shilmaydi
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        assert C.target_pipeline(sc, None).code is None and sc.main().code is None
        sid = sc.coded(C.STUDENTS).id
    status, b = await call(client, SALES_TG, f"crm/board?pipeline={sid}")
    assert status == 200 and b["code"] == C.STUDENTS
    assert [c["code"] for c in b["columns"]][:3] == ["st_new", "st_active", "st_renew"]
    status, r = await call(client, OWNER_TG, "crm/report")
    assert [p["code"] for p in r["pipelines"]] == [None, None]
    assert not any(x["name"] == "Ketib qoldi" for x in r["funnel"])


async def test_teachers_pipeline_hire_creates_teacher(ctx, team, client):
    async with ctx.sessionmaker() as s:
        sc = await _sc(s, ctx)
        tp = sc.coded(C.TEACHERS)
        st = {x.code: x.id for x in sc.stages_of(tp.id)}
        fid = {code: sc.f(code).id for code in ("cand_directions", "cand_langs", "cand_exp", "cand_interview",
                                                "cand_reject", "course")}
        opt = {code: {o["value"]: o["id"] for o in sc.f(code).options} for code in ("cand_directions", "cand_langs")}
        main_new = sc.stage_by_code(sc.main().id, "new").id
    status, r = await call(client, OWNER_TG, "crm/leads", {"name": "Nodira Saidova", "phone": "+998905550177",
                                                           "pipeline_id": tp.id, "status_id": st["t_new"]})
    assert status == 200 and r["ok"]
    lid = r["id"]
    # sotuvchi nomzodni ko'rmaydi
    status, _ = await call(client, SALES_TG, f"crm/leads/{lid}")
    assert status == 403
    status, b = await call(client, SALES_TG, f"crm/board?pipeline={tp.id}")
    assert b["code"] is None
    # kartada faqat nomzod bo'limi; suhbatga o'tish uchun vaqt majburiy
    status, d = await call(client, OWNER_TG, f"crm/leads/{lid}")
    assert d["code"] == C.TEACHERS and [x["title"] for x in d["sections"]] == [C.TEACHER_SECTION]
    assert d["platform"] is None and d["teacher"] is None
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}/move", {"pipeline_id": tp.id, "status_id": st["t_interview"]})
    assert r["ok"] is False and [m["code"] for m in r["missing"]] == ["cand_interview"]
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}/move", {
        "pipeline_id": tp.id, "status_id": st["t_interview"], "cf": {str(fid["cand_interview"]): "2026-12-23T15:00"}})
    assert r["ok"] and "hired" not in r
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}", {"cf": {
        str(fid["cand_directions"]): [opt["cand_directions"]["General English"],
                                      opt["cand_directions"]["English for truck drivers"]],
        str(fid["cand_langs"]): [opt["cand_langs"]["O'zbekcha"]], str(fid["cand_exp"]): "3"}})
    assert r["ok"]
    status, b = await call(client, OWNER_TG, f"crm/board?pipeline={tp.id}")
    card = next(x for c in b["columns"] for x in c["leads"] if x["id"] == lid)
    assert card["badges"] == ["General English, English for truck drivers", "Suhbat: 23.12.2026 15:00"]
    # sotuv voronkasiga o'tkazib bo'lmaydi; platformaga o'quvchi qilib qo'shilmaydi
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}/move", {"pipeline_id": sc.main().id, "status_id": main_new})
    assert r["ok"] is False and "voronkaga" in r["error"]
    status, _ = await call(client, OWNER_TG, f"crm/leads/{lid}/platform", {})
    assert status == 400
    # Ishga olindi → o'qituvchi profili + botga havola
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}/move", {"pipeline_id": tp.id, "status_id": st["t_hired"]})
    assert r["ok"] and r["hired"]["invite"].startswith("https://t.me/lisan_test_bot?start=i_")
    async with ctx.sessionmaker() as s:
        t = await s.get(User, r["hired"]["id"])
        assert t.role == Role.TEACHER and t.full_name == "Nodira Saidova" and t.phone == "+998905550177"
        assert t.profile["directions"] == ["general", "truck"] and t.profile["lesson_langs"] == ["uz"]
        assert t.profile["exp_years"] == 3
        assert any(n.startswith("Ishga olindi") for n in await _notes(s, lid))
    status, d = await call(client, OWNER_TG, f"crm/leads/{lid}")
    assert d["teacher"]["id"] == r["hired"]["id"]
    # qayta «Ishga olindi» — yangi profil ochilmaydi
    await call(client, OWNER_TG, f"crm/leads/{lid}/move", {"pipeline_id": tp.id, "status_id": st["t_docs"]})
    status, r2 = await call(client, OWNER_TG, f"crm/leads/{lid}/move", {"pipeline_id": tp.id, "status_id": st["t_hired"]})
    assert r2["hired"]["existing"] is True and r2["hired"]["id"] == r["hired"]["id"]
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(User).where(User.full_name == "Nodira Saidova")) == 1
        s.add(CrmTask(lead_id=lid, text="Shartnoma", type="follow", due_at=utcnow(), responsible_id=team["admin"]))
        await s.commit()
    # nomzod vazifalari sotuvchining ro'yxatida ko'rinmaydi
    status, tl = await call(client, SALES_TG, "crm/tasks")
    assert not [x for x in tl["items"] if x["lead_id"] == lid]
    status, tl = await call(client, OWNER_TG, "crm/tasks")
    assert [x for x in tl["items"] if x["lead_id"] == lid]
    assert fid["course"] not in [x["id"] for sec in d["sections"] for x in sec["items"]]


async def test_extra_pipelines_added_to_existing_base(ctx):
    async with ctx.sessionmaker() as s:
        for p in await s.scalars(select(CrmPipeline).where(CrmPipeline.code.is_not(None))):
            p.archived = True if p.code == C.STUDENTS else p.archived
            if p.code == C.TEACHERS:
                for x in await s.scalars(select(CrmStage).where(CrmStage.pipeline_id == p.id)):
                    await s.delete(x)
                await s.flush()
                await s.delete(p)
        await s.commit()
    async with ctx.sessionmaker() as s:
        assert await C.ensure_layout(s) is False
        await s.commit()
        codes = list(await s.scalars(select(CrmPipeline.code).where(CrmPipeline.code.is_not(None))
                                     .order_by(CrmPipeline.id)))
        assert codes == [C.STUDENTS, C.TEACHERS]  # arxivlangani qayta yaratilmaydi, yo'g'i qo'shiladi
        sc = await _sc(s, ctx)
        assert sc.coded(C.STUDENTS) is None and sc.coded(C.TEACHERS) is not None
        assert len([f for f in sc.fields if f.code == "cand_exp"]) == 1


async def test_webhook_secret_survives_parallel_first_open(ctx, monkeypatch):
    """CRM sozlamalari ikki oynada birdan ochilsa: kalitni ikkinchi oyna yozib ulgurgan bo'lsa ham sahifa ochiladi."""
    from lisanbot.models import Setting

    async with ctx.sessionmaker() as s:
        s.add(Setting(key="race_secret", value="birinchi"))
        await s.commit()
    real, calls = I.get_setting, []

    async def stale(session, key, default=None):
        calls.append(key)
        return None if len(calls) == 1 else await real(session, key, default)

    async def insert(session, key, value, actor=None):
        session.add(Setting(key=key, value=value))

    monkeypatch.setattr(I, "get_setting", stale)
    monkeypatch.setattr(I, "put_setting", insert)
    async with ctx.sessionmaker() as s:
        assert await I.secret(s, "race_secret") == "birinchi"
        await s.commit()
