"""Menyu soddalashtirildi: yagona Vazifalar, platforma lidlari Voronkada, kurs eksperti roli,
Telegram chatlaridan faqat haqiqiy lidlar va qayta qo'ng'iroq mijozning kunduzgi vaqtiga.

Tekshiriladi:
- qo'ng'iroq vaqti: mijoz zonasi (shtat, zona, telefon), AQShda tun bo'lsa — ertalabga suriladi, smena hisobga olinadi;
- «Bog'lanib bo'lmadi» vazifalari mijozning 9:00–21:00 oralig'iga tushadi;
- Voronka kartasi uchun: sales/leads/{id}, crm/leads/by-user/{id}, sinovda shtat so'raladi;
- Telegram: xodim, o'qituvchi, o'quvchi va akkaunt egasi lid bo'lmaydi; reklama so'zlari; «Shaxsiy chat»; eski chatlar tozalanadi;
- kurs eksperti: faqat biriktirilgan kursning darslari, materiallari va mashqlari.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.domain.timeutil import (
    STATE_TZ,
    US_EDGES,
    call_time,
    client_zones,
    local,
    parse_shifts,
    utcnow,
)
from lisanbot.models import (
    Course,
    CrmContact,
    CrmLead,
    LmsExpert,
    Material,
    Role,
    StudentStatus,
    Task,
    User,
)
from lisanbot.services import crm as C
from lisanbot.services import crm_inbox as I
from lisanbot.services import people, sales
from lisanbot.services.core import put_setting
from lisanbot.web import build_app

from .conftest import OWNER_TG, make_staff
from .test_webapp import call

SALES_TG, ADMIN_TG, TEACHER_TG, EXPERT_TG = 2002, 2003, 2004, 2010


@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


# =================================================================================== qo'ng'iroq vaqti
def test_client_zones():
    assert client_zones("NY", None, None) == (STATE_TZ["NY"],)
    assert client_zones("ca", None, None) == (STATE_TZ["CA"],)  # kichik harf ham
    assert client_zones(None, "America/Chicago", None) == ("America/Chicago",)
    assert client_zones(None, "Asia/Tashkent", "+998 90 123 45 67") == ("Asia/Tashkent",)
    assert client_zones(None, "Asia/Tashkent", "+1 917 555 0100") == US_EDGES  # zona — ofisniki, raqam AQSh
    assert client_zones(None, None, None) == US_EDGES


def test_call_time_moves_to_client_daytime():
    # Toshkent 10:00 (05:00 UTC) + 2 soat = 07:00 UTC — Nyu-Yorkda 02:00 (tun)
    at = datetime(2026, 12, 15, 7, 0)
    us = call_time(at, US_EDGES)
    ny, la = local(us, "America/New_York"), local(us, "America/Los_Angeles")
    assert ny.hour >= 9 and la.hour >= 9 and ny.hour < 21 and la.hour < 21
    assert us == datetime(2026, 12, 15, 17, 0)  # 12:00 Nyu-York = 09:00 Los-Anjeles
    only_ny = call_time(at, (STATE_TZ["NY"],))
    assert local(only_ny, "America/New_York").strftime("%H:%M") == "09:00"
    # kunduz bo'lsa — o'zgarmaydi
    noon = datetime(2026, 12, 15, 18, 0)  # Nyu-Yorkda 13:00
    assert call_time(noon, (STATE_TZ["NY"],)) == noon
    # smena 16:00–23:00 (Toshkent): Nyu-Yorkdagi 9:00 = Toshkent 19:00 — ikkalasiga mos
    shifted = call_time(at, (STATE_TZ["NY"],), shifts=parse_shifts("16:00-23:00"), staff_tz="Asia/Tashkent")
    assert local(shifted, "America/New_York").strftime("%H:%M") == "09:00"
    assert local(shifted, "Asia/Tashkent").strftime("%H:%M") == "19:00"
    # smena mijozning kunduzi bilan kesishmasa — mijozning kunduzi ustun
    early = call_time(at, (STATE_TZ["NY"],), shifts=parse_shifts("08:00-12:00"), staff_tz="Asia/Tashkent")
    assert 9 <= local(early, "America/New_York").hour < 21


async def test_no_answer_tasks_land_in_client_daytime(ctx, team):
    now = datetime(2026, 12, 15, 5, 0)  # Toshkentda 10:00, Nyu-Yorkda 00:00
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        lead, _ = await people.create_person(s, Role.STUDENT, "Lid Tunda", None, course_id=course.id, state="NY",
                                             tz="America/New_York", phone="+1 917 555 0101", sales_id=team["sales"])
        await s.flush()
        await sales.log_attempt(s, ctx, await s.get(User, team["sales"]), lead, "no_answer", now=now)
        await s.commit()
        tasks = list(await s.scalars(select(Task).where(Task.ref == f"lead:{lead.id}:call").order_by(Task.due_at)))
    assert len(tasks) == 5
    for t in tasks:
        h = local(t.due_at, "America/New_York").hour
        assert 9 <= h < 21, (t.title, t.due_at)
        assert "Mijoz vaqti bilan" in (t.body or "")
    assert local(tasks[0].due_at, "America/New_York").strftime("%Y-%m-%d %H:%M") == "2026-12-15 09:00"


# =================================================================================== Voronka kartasidagi platforma qismi
async def test_lead_one_by_user_and_trial_asks_state(client, ctx, team):
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, _ = await people.create_person(s, Role.STUDENT, "Voronka Lidi", None, course_id=course.id,
                                           phone="+1 917 555 0102")
        await s.commit()
        lid = st.id
    status, d = await call(client, SALES_TG, f"sales/leads/{lid}")
    assert status == 200 and d["id"] == lid and d["pipeline"] and d["active"]
    assert (await call(client, TEACHER_TG, f"sales/leads/{lid}"))[0] == 403
    # hali Voronkada emas
    status, r = await call(client, SALES_TG, f"crm/leads/by-user/{lid}")
    assert status == 200 and r["id"] is None
    async with ctx.sessionmaker() as s:
        assert await I.job(s, ctx)  # platforma lidi Voronkaga tushadi
        await s.commit()
        crm_id = await s.scalar(select(CrmLead.id).where(CrmLead.user_id == lid))
    status, r = await call(client, SALES_TG, f"crm/leads/by-user/{lid}")
    assert status == 200 and r["id"] == crm_id
    # sinov: shtat tanlanadi — zona shundan
    _, m = await call(client, SALES_TG, "meta")
    when = local(utcnow() + timedelta(days=2), "America/New_York")
    status, tr = await call(client, SALES_TG, f"sales/leads/{lid}/trial",
                            {"teacher_id": m["teachers"][0]["id"], "at": f"{when:%Y-%m-%d}T19:00", "state": "ny"})
    assert status == 200 and tr["ok"]
    async with ctx.sessionmaker() as s:
        st = await s.get(User, lid)
        assert st.state == "NY" and st.tz == "America/New_York" and st.status == "trial_scheduled"


async def test_dashboard_crm_tasks_link_to_unified_tasks(client, ctx, team):
    status, d = await call(client, SALES_TG, "dashboard")
    assert status == 200
    tabs = {k["id"]: k["tab"] for k in d["kpis"]}
    assert tabs["crm_tasks"] == "tasks" and tabs["leads"] == "crm"  # o'chirilgan menyularga havola yo'q
    assert not {"crm_tasks", "leads", "materials", "exercises"} & set(tabs.values())


# =================================================================================== Telegram: faqat haqiqiy lidlar
class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text, kw))
        return SimpleNamespace(message_id=900 + len(self.sent))

    async def get_me(self):
        return SimpleNamespace(username="lisan_bot", can_connect_to_business=True)


def _tg(mid, text, chat_id, *, name="Mijoz", conn="BC1"):
    chat = SimpleNamespace(id=chat_id, type="private", full_name=name, username=None)
    frm = SimpleNamespace(id=chat_id, full_name=name, language_code="uz")
    return SimpleNamespace(chat=chat, from_user=frm, text=text, caption=None, message_id=mid,
                           business_connection_id=conn, contact=None)


async def _connect(s):
    conn = SimpleNamespace(id="BC1", is_enabled=True, rights=SimpleNamespace(can_reply=True),
                           user=SimpleNamespace(id=777, full_name="Lisan Academy", username="lisan_academy"))
    await I.tg_connection(s, conn)


def test_keyword_hit():
    assert I.keyword_hit("salom", None) and I.keyword_hit("salom", [])
    assert I.keyword_hit("Assalomu alaykum! Kurs NARXI qancha?", ["kurs narxi"])
    assert I.keyword_hit("Reklamadan keldim: ingliz tili", ["ingliz-tili", "CDL"])
    assert not I.keyword_hit("Ertaga uchrashamizmi?", ["kurs narxi", "CDL"])


async def test_staff_students_and_owner_chats_are_not_leads(ctx, team):
    ctx.bot = FakeBot()
    async with ctx.sessionmaker() as s:
        await _connect(s)
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        active, _ = await people.create_person(s, Role.STUDENT, "O'qiyotgan", None, course_id=course.id)
        active.tg_id, active.status = 61001, StudentStatus.ACTIVE
        lost, _ = await people.create_person(s, Role.STUDENT, "Qaytgan lid", None, course_id=course.id)
        lost.tg_id, lost.status = 61002, StudentStatus.LOST
        await s.flush()
        assert await I.tg_skip_reason(s, TEACHER_TG) == "xodim"
        assert await I.tg_skip_reason(s, 61001) == "o'quvchi"
        assert await I.tg_skip_reason(s, 777) == "akkaunt"
        assert await I.tg_skip_reason(s, 61002) is None  # yo'qotilgan lid qaytsa — lid
        assert await I.tg_skip_reason(s, 61003) is None  # begona — lid
        assert await I.tg_business_message(s, ctx, _tg(1, "Ertaga darsni ko'chiramizmi?", TEACHER_TG)) is None
        assert await I.tg_business_message(s, ctx, _tg(2, "Uy vazifani yubordim", 61001)) is None
        assert await I.tg_business_message(s, ctx, _tg(3, "Yana o'qimoqchiman", 61002)) is not None
        assert await I.tg_business_message(s, ctx, _tg(4, "Kurs narxi qancha?", 61003)) is not None
        await s.commit()
        n = await s.scalar(select(CrmLead.id).join(CrmContact, CrmContact.id == CrmLead.contact_id)
                           .where(CrmContact.tg_id.in_([TEACHER_TG, 61001])))
        assert n is None
    ctx.bot = None


async def test_keywords_only_gate_new_conversations(ctx, team):
    ctx.bot = FakeBot()
    async with ctx.sessionmaker() as s:
        await _connect(s)
        await put_setting(s, I.TG_KEYWORDS_KEY, ["kurs", "ingliz tili"])
        assert await I.tg_business_message(s, ctx, _tg(1, "Qalaysan, do'stim?", 62001)) is None  # shaxsiy
        m = await I.tg_business_message(s, ctx, _tg(2, "Ingliz tili kursi haqida", 62002))
        assert m is not None
        # suhbat boshlangan — keyingi xabarlar so'zsiz ham tushadi
        assert await I.tg_business_message(s, ctx, _tg(3, "Rahmat, o'ylab ko'raman", 62002)) is not None
        await s.commit()
    ctx.bot = None


async def test_personal_chat_decline_ignores_later_messages(client, ctx, team):
    ctx.bot = FakeBot()
    async with ctx.sessionmaker() as s:
        await _connect(s)
        m = await I.tg_business_message(s, ctx, _tg(1, "Salom, bugun kechqurun bo'shmisan?", 63001, name="Do'st"))
        await s.commit()
        lead_id = m.lead_id
    status, _ = await call(client, SALES_TG, f"crm/leads/{lead_id}/decline", {"personal": True})
    assert status == 200
    async with ctx.sessionmaker() as s:
        lead = await s.get(CrmLead, lead_id)
        c = await s.get(CrmContact, lead.contact_id)
        assert lead.deleted and c.ignored
        assert await I.tg_business_message(s, ctx, _tg(2, "Javob ber", 63001, name="Do'st")) is None
        await s.commit()
    ctx.bot = None


async def test_job_hides_old_private_chats(ctx, team):
    ctx.bot = FakeBot()
    async with ctx.sessionmaker() as s:
        await _connect(s)
        m = await I.tg_business_message(s, ctx, _tg(1, "Salom", 64001, name="Kelajakdagi xodim"))
        real = await I.tg_business_message(s, ctx, _tg(2, "Narxi qancha?", 64002))
        await s.commit()
        # keyin u o'qituvchi bo'lib ishga kirdi
        await make_staff(s, Role.TEACHER, "Yangi O'qituvchi", 64001)
        await s.commit()
        res = await I.job(s, ctx)
        await s.commit()
        assert res["hidden"] == 1
        assert (await s.get(CrmLead, m.lead_id)).deleted
        assert not (await s.get(CrmLead, real.lead_id)).deleted
        sc = await C.load_schema(s, ctx.tz)
        assert sc.pipelines
    ctx.bot = None


async def test_tg_keywords_setting_api(client, ctx, team):
    status, _ = await call(client, OWNER_TG, "crm/settings/option", {"key": "tg_keywords", "value": ["kurs", " ", "CDL"]})
    assert status == 200
    async with ctx.sessionmaker() as s:
        info = await I.integrations(s, ctx)
    assert info["tg_business"]["keywords"] == ["kurs", "CDL"]
    assert (await call(client, SALES_TG, "crm/settings/option", {"key": "tg_keywords", "value": ["x"]}))[0] == 403


# =================================================================================== kurs eksperti
async def test_expert_edits_only_assigned_course(client, ctx, team):
    async with ctx.sessionmaker() as s:
        expert = await make_staff(s, Role.EXPERT, "Kurs Eksperti", EXPERT_TG)
        await s.commit()
        eid = expert.id
    ids = {}
    for title in ("Speaking", "Grammar"):
        _, d = await call(client, OWNER_TG, "lms/courses", {"title": title})
        _, course = await call(client, OWNER_TG, f"lms/courses/{d['id']}")
        mid = course["tree"][0]["id"]
        _, les = await call(client, OWNER_TG, f"lms/modules/{mid}/lessons", {"title": "1.1"})
        ids[title] = (d["id"], mid, les["id"])
    (a, a_mod, a_les), (b, b_mod, b_les) = ids["Speaking"], ids["Grammar"]

    # biriktirish — faqat rahbariyat
    assert (await call(client, TEACHER_TG, "lms/experts", {"user_id": eid, "course_ids": [a]}))[0] == 403
    assert (await call(client, EXPERT_TG, "lms/experts", {"user_id": eid, "course_ids": [a, b]}))[0] == 403
    assert (await call(client, OWNER_TG, "lms/experts", {"user_id": team["teacher"], "course_ids": [a]}))[0] == 404
    status, r = await call(client, ADMIN_TG, "lms/experts", {"user_id": eid, "course_ids": [a, 999999]})
    assert status == 200 and r["course_ids"] == [a]
    _, lst = await call(client, OWNER_TG, f"lms/experts?user_id={eid}")
    assert {c["id"]: c["on"] for c in lst["courses"]} == {a: True, b: False}

    # bosh sahifa: faqat o'z kursi, statistika va kurs yaratish yo'q
    status, h = await call(client, EXPERT_TG, "lms/home")
    assert status == 200 and [c["id"] for c in h["courses"]] == [a] and h["expert"] and not h["can_edit"]
    status, c = await call(client, EXPERT_TG, f"lms/courses/{a}")
    assert status == 200 and c["can_edit"] and not c["can_manage"]
    assert (await call(client, EXPERT_TG, f"lms/courses/{b}"))[0] in (403, 404)

    # o'z kursi: modul, dars, blok, mashq yaratadi va tahrirlaydi
    assert (await call(client, EXPERT_TG, f"lms/courses/{a}/modules", {"title": "2-modul"}))[0] == 200
    status, les = await call(client, EXPERT_TG, f"lms/modules/{a_mod}/lessons", {"title": "1.2 Yangi"})
    assert status == 200
    status, blk = await call(client, EXPERT_TG, f"lms/lessons/{a_les}/blocks", {"type": "text"})
    assert status == 200
    assert (await call(client, EXPERT_TG, f"lms/blocks/{blk['block']['id']}", {"data": {"html": "<p>Hi</p>"}}))[0] == 200
    status, imp = await call(client, EXPERT_TG, f"lms/lessons/{a_les}/tasks/import", {"text": "? a\n+ b\n- c"})
    assert status == 200 and imp["created"] == 1
    status, ed = await call(client, EXPERT_TG, f"lms/lessons/{a_les}/edit")
    assert status == 200 and ed["can_edit"] and len(ed["tasks"]) == 1
    assert (await call(client, EXPERT_TG, f"lms/lessons/{les['id']}", {"title": "1.2 Tahrir"}))[0] == 200

    # boshqa kurs — yopiq
    assert (await call(client, EXPERT_TG, f"lms/modules/{b_mod}/lessons", {"title": "x"}))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/lessons/{b_les}/blocks", {"type": "text"}))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/lessons/{b_les}/edit"))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/courses/{b}/modules", {"title": "x"}))[0] == 403

    # kurs darajasidagi amallar — faqat rahbariyat
    assert (await call(client, EXPERT_TG, "lms/courses", {"title": "Yangi kurs"}))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/courses/{a}", {"title": "Nomini o'zgartirish"}))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/courses/{a}/delete", {}))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/courses/{a}/students"))[0] == 403
    assert (await call(client, EXPERT_TG, "lms/review"))[0] == 403
    # CRM va boshqa bo'limlar ham yopiq
    assert (await call(client, EXPERT_TG, "crm/board"))[0] == 403
    assert (await call(client, EXPERT_TG, "people"))[0] == 403

    # kutubxonaga fayl qo'shadi, lekin «ochiq» qila olmaydi
    status, lib = await call(client, EXPERT_TG, "lms/library")
    assert status == 200 and lib["can_add"] and not lib["can_upload"]
    status, d = await call(client, EXPERT_TG, "lms/library", {"text": "Lug'at: hello — salom", "title": "Lug'at",
                                                             "public": True})
    assert status == 200
    async with ctx.sessionmaker() as s:
        assert (await s.get(Material, d["item"]["id"])).public is False
    assert (await call(client, EXPERT_TG, f"lms/library/{d['item']['id']}/delete", {}))[0] == 403

    # biriktirish olib tashlansa — kirish yopiladi
    await call(client, OWNER_TG, "lms/experts", {"user_id": eid, "course_ids": []})
    assert (await call(client, EXPERT_TG, f"lms/lessons/{a_les}/blocks", {"type": "text"}))[0] == 403
    async with ctx.sessionmaker() as s:
        assert not list(await s.scalars(select(LmsExpert).where(LmsExpert.user_id == eid)))


async def test_expert_role_can_be_invited(client, ctx, team):
    status, d = await call(client, OWNER_TG, "people")
    assert status == 200 and any(r["role"] == "expert" for r in d["roles"])
    status, r = await call(client, OWNER_TG, "people", {"role": "expert", "name": "Dilnoza Ekspert"})
    assert status == 200 and "start=i_" in r["invite"]
    async with ctx.sessionmaker() as s:
        assert (await s.get(User, r["id"])).role == Role.EXPERT
