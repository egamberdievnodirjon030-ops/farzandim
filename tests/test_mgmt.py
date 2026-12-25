"""Axmadali va Umida vazifalari: matn tahriri, shikoyatlar, LTV va reklama hisoboti, yozishmalar jurnali,
yangi kurs, Umida — administrator o'rnida, bazani yuklab olish."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lisanbot import i18n
from lisanbot.domain.timeutil import month_key, utcnow
from lisanbot.models import AuditLog, Course, Lesson, Outbox, Payment, RelayMessage, RoomChat, User
from lisanbot.services import crm as C

from .test_materials import student_of_teacher
from .test_webapp import call, client, init_for, setup_student  # noqa: F401 — fixture

OWNER, FIN, SALES, ADMIN, TEACHER = 1001, 2001, 2002, 2003, 2004


async def test_text_edit_needs_owner_approval_and_price_texts_owner_only(client, ctx, team):  # noqa: F811
    status, d = await call(client, FIN, "texts?q=lead_welcome")
    row = next(x for x in d["items"] if x["key"] == "lead_welcome" and x["lang"] == "uz")
    assert row["can_edit"] and not row["price"]
    # Umida: narx matnini o'zgartira olmaydi
    status, r = await call(client, FIN, "texts", {"key": "pay_confirmed", "lang": "uz", "text": "To'landi"})
    assert status == 403
    # tugma matnlari — hech kim (bot tugmani matni bo'yicha taniydi)
    status, r = await call(client, OWNER, "texts", {"key": "m_schedule", "lang": "uz", "text": "Jadval"})
    assert status == 400
    # noma'lum o'rinbosar — rad etiladi
    status, r = await call(client, FIN, "texts", {"key": "lead_welcome", "lang": "uz", "text": "Salom {ism}!"})
    assert status == 400 and "{ism}" in r["error"]
    status, r = await call(client, FIN, "texts", {"key": "lead_welcome", "lang": "uz", "text": "Xush kelibsiz, {name}! 🎉"})
    assert status == 200 and r["status"] == "pending"
    assert i18n.t("lead_welcome", "uz", name="Ali").startswith("Rahmat")  # hali kuchga kirmagan
    async with ctx.sessionmaker() as s:
        assert any("matnini o'zgartirdi" in o.text for o in await s.scalars(select(Outbox)))
    status, d = await call(client, OWNER, "texts?q=lead_welcome")
    row = next(x for x in d["items"] if x["key"] == "lead_welcome" and x["lang"] == "uz")
    assert d["can_approve"] and row["pending"].startswith("Xush")
    status, _ = await call(client, FIN, f"texts/{row['pending_id']}/decide", {"approve": True})
    assert status == 403  # faqat Axmadali tasdiqlaydi
    status, _ = await call(client, OWNER, f"texts/{row['pending_id']}/decide", {"approve": True})
    assert status == 200
    assert i18n.t("lead_welcome", "uz", name="Ali") == "Xush kelibsiz, Ali! 🎉"
    assert i18n.t("lead_welcome", "ru", name="Ali").startswith("Спасибо")  # boshqa til o'zgarmadi
    # Axmadali — narx matnini darhol o'zgartiradi; bo'sh matn — asl holiga qaytaradi
    status, r = await call(client, OWNER, "texts", {"key": "pay_confirmed", "lang": "uz",
                                                    "text": "✅ To'lov: {amount}, darslar: {lessons}"})
    assert status == 200 and r["status"] == "active"
    assert i18n.t("pay_confirmed", "uz", amount="$1", lessons=2, balance=3, due="-", id=9) == "✅ To'lov: $1, darslar: 2"
    status, _ = await call(client, OWNER, "texts", {"key": "pay_confirmed", "lang": "uz", "text": ""})
    assert i18n.t("pay_confirmed", "uz", amount="$1", lessons=2, balance=3, due="-", id=9).startswith("✅ <b>To'lov tasdiqlandi")
    i18n.OVERRIDES.clear()


async def test_complaints_only_owner_and_finance(client, ctx, team):  # noqa: F811
    await student_of_teacher(ctx, team, 7901)
    status, r = await call(client, 7901, "complaints", {"text": "O'qituvchi darsga kech qoldi va erta tugatdi"})
    assert status == 200
    async with ctx.sessionmaker() as s:
        tg_ids = {o.chat_id for o in await s.scalars(select(Outbox)) if "Shikoyat" in o.text}
    assert tg_ids == {OWNER, FIN}  # administrator va boshqalar ko'rmaydi
    status, _ = await call(client, ADMIN, "complaints")
    assert status == 403
    status, d = await call(client, FIN, "complaints?status=open")
    assert len(d["items"]) == 1 and d["items"][0]["student"] == "Ali Valiyev"
    cid = d["items"][0]["id"]
    status, r = await call(client, FIN, f"complaints/{cid}/resolve", {"note": ""})
    assert status == 400
    status, _ = await call(client, FIN, f"complaints/{cid}/resolve", {"note": "O'qituvchi bilan gaplashildi, 1 dars qo'shildi"})
    status, d = await call(client, OWNER, "complaints")
    assert d["items"][0]["status"] == "resolved" and d["items"][0]["resolved_by"]


async def test_ltv_and_ad_report(client, ctx, team):  # noqa: F811
    now = utcnow()
    sid, _ = await setup_student(ctx, team, now)  # Zelle, hali tekshirilmagan
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        st.source = "Instagram"
        await s.commit()
    status, d = await call(client, FIN, "analytics/ltv")
    assert status == 200 and d["students"] == 0  # tekshirilmagan Zelle — hisobga kirmaydi
    async with ctx.sessionmaker() as s:
        p = await s.scalar(select(Payment).where(Payment.student_id == sid))
        p.audited_at = utcnow()
        await s.commit()
        sc = await C.load_schema(s, ctx.tz)
        await C.create_lead(s, sc, None, name="Ali", unsorted=True, user_id=sid)  # Instagram — o'quvchi ma'lumotidan
        await s.commit()
    status, d = await call(client, OWNER, "analytics/ltv")
    assert d["students"] == 1 and d["ltv"] == 13680 and 0 < d["ltv_profit"] < d["ltv"]
    assert d["by"]["source"][0]["key"] == "Instagram" and d["by"]["sales"][0]["key"] == "Durdona"
    assert d["by"]["teacher"][0]["key"] == "Malika Teacher" and d["by"]["course"][0]["students"] == 1
    period = month_key(now, ctx.tz)
    status, r = await call(client, ADMIN, "analytics/ads", {"period": period, "source": "Instagram", "usd": 100})
    assert status == 403
    status, r = await call(client, FIN, "analytics/ads", {"period": period, "source": "Instagram", "usd": "250.50"})
    assert status == 200
    status, d = await call(client, OWNER, f"analytics/ads?period={period}")
    row = next(x for x in d["rows"] if x["source"] == "Instagram")
    assert row["spend"] == 25050 and row["leads"] == 1 and row["sales"] == 1 and row["cac"] == row["cpl"] == 25050
    assert row["revenue"] == 13680 and row["roi"] == round(100 * (13680 - 25050) / 25050)
    # Marketing hisobotidagi jami son bilan bir xil
    mk = (await call(client, OWNER, f"marketing?period={period}"))[1]["marketing"]["total"]
    assert {k: d["total"][k] for k in ("leads", "cpl", "sales", "cac", "revenue", "roi")} == \
        {k: mk[k] for k in ("leads", "cpl", "sales", "cac", "revenue", "roi")} and d["total"]["spend"] == mk["budget"]
    status, _ = await call(client, FIN, f"analytics/ads/{d['spend'][0]['id']}/delete", {})
    status, d = await call(client, OWNER, f"analytics/ads?period={period}")
    assert d["total"]["spend"] == 0


async def test_conversation_log_is_audited(client, ctx, team):  # noqa: F811
    sid = await student_of_teacher(ctx, team, 7902)
    async with ctx.sessionmaker() as s:
        s.add(RelayMessage(kind="teacher", sender_id=sid, recipient_id=team["teacher"], text="Salom ustoz", masked=False))
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", starts_at=utcnow() - timedelta(hours=1))
        s.add(les)
        await s.flush()
        s.add(RoomChat(lesson_id=les.id, user_id=team["teacher"], text="Uyga vazifa: 5-bet", masked=False))
        s.add(RoomChat(lesson_id=les.id, user_id=sid, text="raqamim ***", masked=True))
        await s.commit()
    status, _ = await call(client, ADMIN, "conversations")
    assert status == 403
    status, d = await call(client, FIN, "conversations")
    assert d["items"][0]["id"] == sid and d["items"][0]["messages"] == 3 and d["items"][0]["flagged"]
    status, d = await call(client, OWNER, f"conversations/{sid}")
    assert [x["channel"] for x in d["items"]] == ["teacher", "room", "room"]
    async with ctx.sessionmaker() as s:
        log = await s.scalar(select(AuditLog).where(AuditLog.action == "conversation.view"))
        assert log.entity_id == sid and log.actor_id == team["owner"]


async def test_course_add_owner_only(client, ctx, team):  # noqa: F811
    status, _ = await call(client, FIN, "settings/course", {"code": "ielts", "name": "IELTS", "usd": 15})
    assert status == 403
    status, r = await call(client, OWNER, "settings/course", {"code": "ielts", "name": "IELTS", "usd": 15})
    assert status == 200
    status, r = await call(client, OWNER, "settings/course", {"code": "ielts", "name": "IELTS 2", "usd": 15})
    assert status == 400
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(Course).where(Course.code == "ielts"))
        assert c.price_cents == 1500 and c.active


async def test_finance_acts_as_admin_only(client, ctx, team):  # noqa: F811
    status, d = await call(client, FIN, "me")
    assert d["can_switch"] and d["act_roles"] == ["admin"]
    status, d = await call(client, FIN, "as/roles")
    assert [r["role"] for r in d["roles"]] == ["admin"]
    status, _ = await call(client, FIN, "as/people?role=teacher")
    assert status == 400
    status, _ = await call(client, FIN, "as", {"id": team["teacher"]})
    assert status == 400
    status, _ = await call(client, ADMIN, "as", {"id": team["teacher"]})
    assert status == 403
    status, _ = await call(client, FIN, "as", {"id": team["admin"]})
    assert status == 200
    status, d = await call(client, FIN, "me")
    assert d["user"]["role"] == "admin" and d["acting"]["real_name"] == "Umida"
    status, _ = await call(client, FIN, "availability")  # administrator ishi
    assert status == 200
    status, _ = await call(client, FIN, "as", {})
    status, d = await call(client, FIN, "me")
    assert d["user"]["role"] == "finance" and d["acting"] is None
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(AuditLog).where(AuditLog.action == "finance.act_as"))
    # Axmadali — hamma rol
    status, d = await call(client, OWNER, "me")
    assert set(d["act_roles"]) >= {"admin", "teacher", "student", "sales", "finance"}


async def test_export_owner_only(client, ctx, team):  # noqa: F811
    for tg in (FIN, ADMIN):
        status, _ = await call(client, tg, "export/send", {"period": "2026-01"})
        assert status == 403
    r = await client.get("/app/api/export", headers={"Authorization": "tma " + init_for(OWNER)})
    assert r.status == 200
