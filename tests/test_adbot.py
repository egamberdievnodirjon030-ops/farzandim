"""Reklama → Telegram bot: bosish → /start → raqam → anketa → lid (Instagram, kampaniya bilan) → statistika."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from aiogram.types import Chat, Contact, Message, Update
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.bot.handlers.adbot import AdQ
from lisanbot.domain.timeutil import utcnow
from lisanbot.models import (
    AdLink,
    BotVisit,
    Course,
    Outbox,
    Role,
    StudentStatus,
    Task,
    User,
)
from lisanbot.services import adbot, crm_inbox, leadfeed, people
from lisanbot.web import build_app

from . import test_bot_e2e as e2e
from .conftest import OWNER_TG
from .test_bot_e2e import Harness
from .test_webapp import call

h = e2e.h  # bot fixture


async def send_contact(h: Harness, tg_id: int, phone: str, owner: int | None = None) -> None:
    chat = Chat(id=tg_id, type="private")
    msg = Message(message_id=next(h._m), date=datetime.now(), chat=chat, from_user=h._user(tg_id),
                  contact=Contact(phone_number=phone, first_name="Aziz", last_name="Karimov", user_id=owner or tg_id))
    await h.dp.feed_update(h.bot, Update(update_id=next(h._u), message=msg))


async def make_link(ctx, **kw) -> AdLink:
    async with ctx.sessionmaker() as s:
        owner = await s.scalar(select(User).where(User.role == Role.OWNER))
        lk = await adbot.link_save(s, owner, {"title": "Truck dekabr", "source": "Instagram", **kw})
        await s.commit()
        return lk


async def visit_of(ctx, tg_id: int) -> BotVisit:
    async with ctx.sessionmaker() as s:
        return await s.scalar(select(BotVisit).where(BotVisit.tg_id == tg_id).order_by(BotVisit.id.desc()))


async def test_instagram_ad_to_bot_full_flow(h: Harness, ctx, team):
    lk = await make_link(ctx, campaign="Qo'lda yozilgan")
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        # 1) reklamadagi tugma: Meta URL parametrlari bilan
        r = await client.get(f"/go/{lk.code}", params={"utm_source": "ig", "utm_campaign": "Truck Dec",
                                                        "utm_term": "Erkaklar 25-45", "utm_content": "Video 1"},
                             headers={"User-Agent": "Mozilla/5.0 (iPhone) Instagram 300.0"})
        html = await r.text()
        assert r.status == 200 and "Telegram'da ochish" in html
        token = re.search(r"start=g_([A-Za-z0-9]+)", html).group(1)
        # Meta'ning havolani tekshiruvchi roboti bosish hisoblanmaydi
        r = await client.get(f"/go/{lk.code}", headers={"User-Agent": "facebookexternalhit/1.1"})
        assert r.status == 200
        assert (await client.get("/go/yoq123")).status == 404
    finally:
        await client.close()
    async with ctx.sessionmaker() as s:
        assert len(list(await s.scalars(select(BotVisit)))) == 1

    # 2) bot: /start → raqam so'raladi
    await h.send(5001, f"/start g_{token}")
    assert "Raqamni yuborish" in h.tg.texts(5001)[-1]
    await h.send(5001, "salom")  # raqam o'rniga matn — qayta so'raydi
    assert "+1 917" in h.tg.texts(5001)[-1]
    await send_contact(h, 5001, "19175550777")
    assert "1/4." in h.tg.texts(5001)[-1] and "kurs" in h.tg.texts(5001)[-1]
    v = await visit_of(ctx, 5001)
    assert v.state == "contact" and v.student_id
    # 3) anketa: kurs (tugma), shtat (matn), daraja va boshlash vaqti (tugma)
    await h.press(5001, AdQ(v=v.id, q=0, o=0).pack())
    assert "2/4." in h.tg.texts(5001)[-1]
    await h.press(5001, AdQ(v=v.id, q=0, o=1).pack())  # eski savol tugmasi — e'tiborsiz
    await h.send(5001, "Brooklyn, NY")
    await h.press(5001, AdQ(v=v.id, q=2, o=1).pack())
    await h.press(5001, AdQ(v=v.id, q=3, o=0).pack())
    assert any("Anketa qabul qilindi" in x for x in h.tg.texts(5001)[-3:])

    async with ctx.sessionmaker() as s:
        v = await s.get(BotVisit, v.id)
        st = await s.get(User, v.student_id)
        truck = await s.scalar(select(Course).where(Course.code == "truck"))
        assert (v.state, v.source, v.platform, v.campaign, v.adset, v.ad) == (
            "done", "Instagram", "ig", "Truck Dec", "Erkaklar 25-45", "Video 1")
        assert (st.status, st.source, st.tg_id, st.phone, st.state, st.course_id) == (
            StudentStatus.LEAD, "Instagram", 5001, "+19175550777", "NY", truck.id)
        assert (st.level, st.goal) == ("Boshlang'ich", "Hoziroq") and st.tz == "America/New_York"
        task = await s.scalar(select(Task).where(Task.student_id == st.id, Task.kind == "new_lead"))
        assert "Truck Dec" in task.body and "Brooklyn, NY" in task.body and "Instagram · bot" in task.title
        sent = [o.text for o in await s.scalars(select(Outbox).where(Outbox.chat_id == 2002))]
        assert any("Instagram → bot" in x and "Truck Dec" in x for x in sent)
        origin = await leadfeed.lead_origin(s, st.id)
        assert origin[0]["form"] == "Telegram bot" and origin[0]["campaign"] == "Truck Dec"
        assert origin[0]["answers"]["Qaysi shtatda yashaysiz? (masalan: New York yoki NY)"] == "Brooklyn, NY"
        # 4) Marketing: Instagram, kampaniya va «Telegram bot» aniq ko'rinadi
        await crm_inbox.job(s, ctx)
        m = await leadfeed.stats(s, ctx, "7d")
        assert {r["key"]: r["leads"] for r in m["by"]["source"]}["Instagram"] == 1
        assert {r["key"]: r["leads"] for r in m["by"]["campaign"]}["Truck Dec"] == 1
        assert {r["key"]: r["leads"] for r in m["by"]["form"]}["Telegram bot"] == 1
        assert m["bot"]["total"] == {"clicks": 1, "started": 1, "contact": 1, "done": 1, "dup": 0, "leads": 1}
        assert m["bot"]["links"][0]["title"] == "Truck dekabr"
        assert "Reklama → bot: 1 bosish" in await leadfeed.digest(s, ctx)
        # takror hisoblanmaydi (bot orqali kelgan o'quvchi «Bot» manbasida ikkinchi marta chiqmaydi)
        assert m["total"]["leads"] == 1


async def test_direct_link_reminder_abandon_duplicate_staff(h: Harness, ctx, team):
    lk = await make_link(ctx, campaign="Nursing", source="Facebook")
    await h.send(OWNER_TG, "salom")
    # xodim o'z havolasini sinab ko'rsa — anketa ochilmaydi, «ishlayapti» deydi
    await h.send(OWNER_TG, f"/start a_{lk.code}")
    assert "Reklama havolasi ishlayapti" in h.tg.texts(OWNER_TG)[-1]

    # raqam bermadi → 20 daqiqadan keyin bitta eslatma («Davom etish» botda qoladi)
    await h.send(5002, f"/start a_{lk.code}")
    await h.send(5002, f"/start a_{lk.code}")  # qayta bosdi — yangi tashrif emas
    async with ctx.sessionmaker() as s:
        assert len(list(await s.scalars(select(BotVisit).where(BotVisit.tg_id == 5002)))) == 1
        res = await adbot.flush(s, ctx, utcnow() + timedelta(minutes=25))
        res2 = await adbot.flush(s, ctx, utcnow() + timedelta(minutes=50))
        await s.commit()
        assert res["reminded"] == 1 and res2["reminded"] == 0
        o = await s.scalar(select(Outbox).where(Outbox.chat_id == 5002))
        assert "Ro'yxatdan o'tish tugamadi" in o.text and "adr:" in str(o.markup)
    v = await visit_of(ctx, 5002)
    await h.press(5002, f"adr:{v.id}")
    assert "Raqamni yuborish" in h.tg.texts(5002)[-1]

    # raqam berdi, anketani tashlab ketdi → 10 daqiqadan keyin baribir sotuvga
    await h.send(5003, f"/start a_{lk.code}")
    await send_contact(h, 5003, "+1 347 555 0303")
    async with ctx.sessionmaker() as s:
        await adbot.flush(s, ctx, utcnow() + timedelta(minutes=11))
        await s.commit()
        v = await s.scalar(select(BotVisit).where(BotVisit.tg_id == 5003))
        task = await s.scalar(select(Task).where(Task.student_id == v.student_id))
        assert "to'ldirmadi" in task.body and "Facebook" in task.title and v.notified_at

    # raqami bazada bor (sotuvchi kiritgan lid) — yangi lid ochilmaydi, o'sha lidga bog'lanadi
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        old, _ = await people.create_person(s, Role.STUDENT, "Eski Lid", sales, phone="+19175550404", sales_id=sales.id)
        await s.commit()
        old_id = old.id
    await h.send(5004, f"/start a_{lk.code}")
    await send_contact(h, 5004, "+19175550404")
    async with ctx.sessionmaker() as s:
        v = await s.scalar(select(BotVisit).where(BotVisit.tg_id == 5004))
        assert v.state == "dup" and v.student_id == old_id
        assert (await s.get(User, old_id)).tg_id == 5004
        assert await s.scalar(select(User).where(User.phone == "+19175550404", User.id != old_id)) is None
        await crm_inbox.job(s, ctx)
        m = await leadfeed.stats(s, ctx, "7d")
        assert m["bot"]["total"]["dup"] == 1 and m["total"]["dup"] == 1
        assert {r["key"] for r in m["by"]["source"]} >= {"Facebook"}

    # birovning kontakti qabul qilinmaydi
    await h.send(5005, f"/start a_{lk.code}")
    await send_contact(h, 5005, "+19175550505", owner=777)
    assert "o'zingizning" in h.tg.texts(5005)[-1]


async def test_adlinks_api_and_form(ctx, team):
    async with ctx.sessionmaker() as s:
        from .conftest import make_staff

        await make_staff(s, Role.MARKETING, "Sardor Target", 2007)
        await s.commit()
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        status, d = await call(client, 2007, "adlinks")
        assert status == 200 and len(d["form"]) == 4 and d["bot"] == "lisan_test_bot" and d["links"] == []
        assert (await call(client, 2002, "adlinks"))[0] == 403  # sotuvchi emas
        status, r = await call(client, 2007, "adlinks", {"title": "IG Truck", "source": "Instagram", "campaign": "Dec"})
        assert status == 200 and r["tg_url"].startswith("https://t.me/lisan_test_bot?start=a_")
        status, _ = await call(client, 2007, f"adlinks/{r['id']}", {"active": False})
        status, d = await call(client, 2007, "adlinks")
        assert d["links"][0]["active"] is False and d["links"][0]["campaign"] == "Dec"
        # anketa savollari: tahrirlash va tekshiruv
        qs = [{"text": "Yoshingiz?", "type": "choice", "options": ["18-25", "26-40", "40+"], "field": ""},
              {"text": "Kasbingiz?", "type": "text"}]
        status, f = await call(client, 2007, "botform", {"questions": qs})
        assert status == 200 and [q["text"] for q in f["form"]] == ["Yoshingiz?", "Kasbingiz?"]
        status, e = await call(client, 2007, "botform", {"questions": [{"text": "X?", "type": "choice", "options": ["a"]}]})
        assert status == 400 and "2 ta" in e["error"]
        assert (await call(client, 2002, "botform", {"questions": []}))[0] == 403
    finally:
        await client.close()
    async with ctx.sessionmaker() as s:
        assert [q["text"] for q in await adbot.get_form(s)] == ["Yoshingiz?", "Kasbingiz?"]


def test_us_state_parsing():
    assert [adbot.us_state(x) for x in ("NY", "New York", "nyu-york", "Brooklyn, NY", "Toshkent")] == \
        ["NY", "NY", "NY", "NY", None]
