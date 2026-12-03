"""Sotuv voronkasi: lidni olish, aloqa urinishlari, topshirish, orqaga qaytarish, muddatlar nazorati."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import AuditLog, ContactAttempt, Course, Outbox, Role, StudentStatus, Task, User
from lisanbot.services import people, sales

from . import test_webapp as wa
from .conftest import make_staff
from .test_webapp import call

client = wa.client
OWNER, FIN, SALES, ADMIN, TEACHER = 1001, 2001, 2002, 2003, 2004


async def _lead(ctx, sales_id=None, minutes_ago=0) -> int:
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, _ = await people.create_person(s, Role.STUDENT, "Lid Lidov", None, course_id=course.id,
                                           tz="America/New_York", sales_id=sales_id, phone="+1 917 000")
        st.created_at = utcnow() - timedelta(minutes=minutes_ago)
        await s.commit()
        return st.id


async def test_claim_attempts_and_close(client, ctx, team):
    lid = await _lead(ctx)
    status, d = await call(client, SALES, "sales/leads")
    assert status == 200 and any(x["id"] == lid and not x["claimed"] for x in d["leads"])  # olinmagan lid ko'rinadi
    status, _ = await call(client, SALES, f"students/{lid}/claim", {})
    assert status == 200
    status, r = await call(client, SALES, f"students/{lid}/attempt", {"outcome": "refused"})
    assert status == 400  # sabab majburiy
    status, r = await call(client, SALES, f"students/{lid}/attempt", {"outcome": "later"})
    assert status == 400  # sana majburiy
    status, r = await call(client, SALES, f"students/{lid}/attempt", {"outcome": "no_answer", "note": "o'chiq"})
    assert status == 200
    async with ctx.sessionmaker() as s:
        tasks = list(await s.scalars(select(Task).where(Task.ref == f"lead:{lid}:call", Task.status == "open")))
        assert len(tasks) == 5  # shu kun, ertasi, 3-kun, 1 hafta, 1 oy
        st = await s.get(User, lid)
        assert st.sales_id == team["sales"] and st.claimed_at and st.contacted_at and not st.reached_at
    status, r = await call(client, SALES, f"students/{lid}/attempt", {"outcome": "reached"})
    assert status == 200
    async with ctx.sessionmaker() as s:
        assert not await s.scalar(select(func.count(Task.id)).where(Task.ref == f"lead:{lid}:call", Task.status == "open"))
    status, d = await call(client, SALES, f"students/{lid}/attempts")
    assert [a["outcome"] for a in d["attempts"]] == ["reached", "no_answer"] and d["attempts"][1]["note"] == "o'chiq"
    status, r = await call(client, SALES, f"students/{lid}/attempt", {"outcome": "refused", "note": "qimmat"})
    assert status == 200
    async with ctx.sessionmaker() as s:
        st = await s.get(User, lid)
        assert st.status == StudentStatus.LOST and st.lost_reason == "qimmat"


async def test_other_managers_lead_hidden_and_transfer(client, ctx, team):
    async with ctx.sessionmaker() as s:
        z = await make_staff(s, Role.SALES, "Zulfiniso", 2010)
        await s.commit()
        zid = z.id
    lid = await _lead(ctx, sales_id=zid)
    status, d = await call(client, SALES, "sales/leads")
    assert all(x["id"] != lid for x in d["leads"])  # boshqa menejerning lidi ko'rinmaydi
    status, _ = await call(client, SALES, f"students/{lid}/attempt", {"outcome": "reached"})
    assert status == 403
    status, _ = await call(client, SALES, f"students/{lid}/transfer", {"sales_id": team["sales"], "reason": "x"})
    assert status == 403  # faqat Umida/Axmadali
    status, _ = await call(client, FIN, f"students/{lid}/transfer", {"sales_id": team["sales"]})
    assert status == 400  # sabab majburiy
    status, r = await call(client, FIN, f"students/{lid}/transfer", {"sales_id": team["sales"], "reason": "ta'til"})
    assert status == 200, r
    status, d = await call(client, SALES, "sales/leads")
    assert any(x["id"] == lid and x["sales"] == "Durdona" for x in d["leads"])
    status, m = await call(client, FIN, "leads/meta")
    assert m["can_manage"] and {x["name"] for x in m["sales"]} >= {"Durdona", "Zulfiniso"} and "A1" in m["levels"]


async def test_rollback_and_lead_fields(client, ctx, team):
    async with ctx.sessionmaker() as s:
        course_id = (await s.scalar(select(Course).where(Course.code == "truck"))).id
    status, r = await call(client, SALES, "sales/leads", {"name": "Yangi Lid", "phone": "+1 555", "course_id": course_id,
                                                          "state": "NY", "level": "B2", "source": "Instagram"})
    assert status == 200, r
    async with ctx.sessionmaker() as s:
        st = await s.scalar(select(User).where(User.full_name == "Yangi Lid"))
        assert st.level == "B2" and st.source == "Instagram" and st.claimed_at and st.sales_id == team["sales"]
        st.status = StudentStatus.TRIAL_DONE
        await s.commit()
        lid = st.id
    status, _ = await call(client, SALES, f"students/{lid}/rollback", {"reason": "xato"})
    assert status == 403
    status, r = await call(client, FIN, f"students/{lid}/rollback", {"reason": "xato bosilgan"})
    assert status == 200 and r["status"] == StudentStatus.TRIAL
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(AuditLog).where(AuditLog.action == "lead.rollback"))


async def test_sla_alerts_once(ctx, team):
    lid = await _lead(ctx, minutes_ago=20)
    async with ctx.sessionmaker() as s:
        assert await sales.sla_check(s, ctx) == 1
        await s.commit()
    async with ctx.sessionmaker() as s:
        assert await sales.sla_check(s, ctx) == 0
        await s.commit()
        n = await s.scalar(select(func.count(Outbox.id)).where(Outbox.dedup_key.like(f"sla:take:{lid}%")))
        assert n >= 2  # Axmadali + Umida (+ sotuv) — takrorlanmaydi
        owner = await s.scalar(select(User).where(User.role == Role.OWNER))
        before = await s.scalar(select(func.count(Outbox.id)).where(Outbox.chat_id == owner.tg_id))
    async with ctx.sessionmaker() as s:
        await sales.sla_check(s, ctx)
        await s.commit()
        after = await s.scalar(select(func.count(Outbox.id)).where(Outbox.chat_id == owner.tg_id))
        assert after == before  # ikkinchi marta yuborilmaydi
    # olindi, lekin 30 daqiqada aloqa yo'q
    async with ctx.sessionmaker() as s:
        st = await s.get(User, lid)
        st.claimed_at, st.sales_id = utcnow() - timedelta(minutes=40), team["sales"]
        await s.commit()
    async with ctx.sessionmaker() as s:
        assert await sales.sla_check(s, ctx) == 1
        await s.commit()
        assert await s.scalar(select(func.count(AuditLog.id)).where(AuditLog.action.like("sla.%"))) == 2
        assert not await s.scalar(select(func.count(ContactAttempt.id)))
