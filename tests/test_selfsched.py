"""O'quvchi darslarini o'zi belgilaydi (ilovada, menejersiz): haftalik jadval va darsni ko'chirish."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lisanbot.domain.timeutil import local, utcnow
from lisanbot.models import (
    Course,
    Enrollment,
    Lesson,
    Outbox,
    RescheduleRequest,
    Role,
    StudentStatus,
    Task,
    User,
)
from lisanbot.services import payments, people, selfsched
from lisanbot.services import profile as P
from lisanbot.services.core import set_policy_value

from . import test_webapp as wa
from .test_webapp import call

client = wa.client
STU = 7101
ALL_DAY = {str(d): "00:00-24:00" for d in range(7)}


async def setup(ctx, team, now, days=2):
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "student_self_schedule", True, None)
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        P.apply(teacher, {"hours": ALL_DAY}, can_docs=True)
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, "Ali Valiyev", sales, state="NY", tz="America/New_York",
                                             course_id=course.id, phone="+19175550101", sales_id=sales.id)
        st.status = StudentStatus.AGREED
        await people.redeem_invite(s, inv.token, STU, None)
        st.consent_at = now
        enr = await payments.create_enrollment(s, ctx, st, course, days, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        await payments.confirm_payment(s, ctx, p, admin, now=now)
        await s.commit()
        return st.id, enr.id


def pick(w, i, j):
    return [{"wd": w["options"][i]["wd"], "time": w["options"][i]["times"][0]},
            {"wd": w["options"][j]["wd"], "time": w["options"][j]["times"][-1]}]


async def future(ctx, sid):
    async with ctx.sessionmaker() as s:
        return list(await s.scalars(select(Lesson).where(
            Lesson.student_id == sid, Lesson.status == "scheduled").order_by(Lesson.starts_at)))


async def test_student_picks_week_changes_it_and_moves_a_lesson(client, ctx, team):
    now = utcnow()
    sid, eid = await setup(ctx, team, now)
    async with ctx.sessionmaker() as s:
        assert (await s.get(Enrollment, eid)).status == "pending_schedule"
        # administratorga vazifa yo'q — o'quvchiga «ilovada tanlang» xabari
        assert not await s.scalar(select(Task.id).where(Task.kind == "schedule", Task.ref == f"enr:{eid}"))
        assert await s.scalar(select(Outbox.id).where(Outbox.dedup_key.like(f"pickweek:{eid}:%")))

    code, w = await call(client, STU, "student/week")
    assert code == 200 and w["days"] == 2 and w["pending"] and len(w["options"]) >= 3
    assert all(6 <= int(tm[:2]) <= 22 for o in w["options"] for tm in o["times"])
    code, r = await call(client, STU, "student/week", {"slots": pick(w, 0, 1)[:1]})
    assert code == 400  # haftasiga 2 kun
    first = pick(w, 0, 1)
    code, r = await call(client, STU, "student/week", {"slots": first})
    assert code == 200 and r["ok"]
    rows = await future(ctx, sid)
    assert len(rows) >= 3 and all(x.kind == "regular" for x in rows)
    async with ctx.sessionmaker() as s:
        enr = await s.get(Enrollment, eid)
        assert enr.status == "active" and enr.schedule
        assert {local(x.starts_at, "America/New_York").weekday() for x in rows} == {o["wd"] for o in first}
        assert await s.scalar(select(Outbox.id).where(Outbox.chat_id == 2004, Outbox.text.like("%Yangi jadval%")))

    # jadvalni o'zgartirish va qaytarish (bekor qilingan darslar qayta tiklanadi — bir vaqtga ikkita dars yo'q)
    code, w2 = await call(client, STU, "student/week")
    assert not w2["pending"] and len(w2["current"]) == 2
    code, r = await call(client, STU, "student/week", {"slots": pick(w2, 0, 2)})
    assert code == 200
    code, r = await call(client, STU, "student/week", {"slots": first})
    assert code == 200
    assert {local(x.starts_at, "America/New_York").weekday() for x in await future(ctx, sid)} == {o["wd"] for o in first}

    # darsni o'zi ko'chiradi — darhol, so'rovsiz
    target = next(x for x in await future(ctx, sid) if x.starts_at > now + timedelta(hours=7))
    code, mv = await call(client, STU, f"student/lesson/{target.id}/slots")
    assert code == 200 and mv["ok"] and mv["slots"]
    new_start = mv["slots"][len(mv["slots"]) // 2]["start"]
    code, r = await call(client, STU, f"student/lesson/{target.id}/move", {"start": new_start})
    assert code == 200 and r["ok"] and r["starts_at"] == new_start
    async with ctx.sessionmaker() as s:
        assert (await s.get(Lesson, target.id)).status == "cancelled"
        new = await s.get(Lesson, r["lesson_id"])
        assert new.status == "scheduled" and new.makeup_of_id == target.id
        req = await s.scalar(select(RescheduleRequest).where(RescheduleRequest.lesson_id == target.id))
        assert req.status == "done" and req.side == "student"
        assert not await s.scalar(select(Task.id).where(Task.kind == "reschedule", Task.student_id == sid))
        assert await s.scalar(select(Outbox.id).where(Outbox.chat_id == 2004, Outbox.text.like("%Dars ko'chirildi%")))
    # taklif qilinmagan vaqt — 409; chegaradan oshsa — limit
    other = next(x for x in await future(ctx, sid) if x.starts_at > now + timedelta(hours=7) and x.id != r["lesson_id"])
    soon = (now + timedelta(hours=1)).replace(second=0, microsecond=0).isoformat() + "Z"
    code, _ = await call(client, STU, f"student/lesson/{other.id}/move", {"start": soon})
    assert code == 409
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "student_reschedules_per_package", 1, None)
        await s.commit()
    code, mv = await call(client, STU, f"student/lesson/{other.id}/slots")
    assert code == 200 and not mv["ok"] and mv["reason"] == "limit"


async def test_off_and_fallback_task(client, ctx, team):
    now = utcnow()
    _sid, eid = await setup(ctx, team, now)
    async with ctx.sessionmaker() as s:  # 24 soatda tanlamasa — administratorga «jadval tuzish» vazifasi
        assert await selfsched.tick(s, ctx, now + timedelta(hours=2)) == 0
        assert await selfsched.tick(s, ctx, now + timedelta(hours=25)) == 1
        assert await selfsched.tick(s, ctx, now + timedelta(hours=26)) == 0
        assert await s.scalar(select(Task.id).where(Task.kind == "schedule", Task.ref == f"enr:{eid}"))
        await set_policy_value(s, "student_self_schedule", False, None)
        await s.commit()
    code, _r = await call(client, STU, "student/week")
    assert code == 403
    code, _r = await call(client, 2002, "student/week")
    assert code == 403  # xodim — o'quvchi yo'llari yopiq
