"""1) Xodim havolani ochishdan oldin kontakt yuborib qo'ysa — lid bo'lib qolmaydi, o'z roliga o'tadi.
2) O'quvchini o'chirish — to'liq: botdan uziladi, ro'yxatlardan chiqadi, darslari va eslatmalari to'xtaydi,
   faqat «O'chirilganlar» da turadi; qayta yoqsa — darslari qaytadi."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from lisanbot.bot import keyboards
from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Course, Lesson, Outbox, Role, StudentStatus, Task, User
from lisanbot.services import lessons, payments, people

from . import test_bot_e2e as e2e
from .test_bot_e2e import Harness
from .test_materials import student_of_teacher
from .test_minimal_bot import send_contact
from .test_webapp import call, client, setup_student  # noqa: F401 — fixture

h = e2e.h
OWNER, FIN, SALES, ADMIN = 1001, 2001, 2002, 2003


@pytest.fixture(autouse=True)
def https_app(monkeypatch):
    monkeypatch.setattr(keyboards, "WEBAPP_URL", "https://lisan.example/app/")


async def staff_invite(ctx, team, role=Role.SALES, name="Dilnoza Sotuv"):
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        u, inv = await people.create_person(s, role, name, owner)
        await s.commit()
        return u.id, inv.token


async def test_staff_who_shared_contact_first_still_gets_their_role(h: Harness, client, ctx, team):  # noqa: F811
    uid, token = await staff_invite(ctx, team)
    # havolani ochishdan oldin botni o'zi topib, kontakt yubordi — bot lid ochdi
    await h.send(7301, "/start")
    await send_contact(h, 7301, "+998901112233")
    async with ctx.sessionmaker() as s:
        lead = await s.scalar(select(User).where(User.tg_id == 7301))
        assert lead.role == Role.STUDENT and lead.status == StudentStatus.LEAD
        lead_id = lead.id
    # endi shaxsiy havolani ochadi
    await h.send(7301, f"/start i_{token}")
    async with ctx.sessionmaker() as s:
        me = await s.scalar(select(User).where(User.tg_id == 7301))
        assert me.id == uid and me.role == Role.SALES and me.phone == "+998901112233"
        old = await s.get(User, lead_id)
        assert not old.is_active and old.tg_id is None and "Takroriy" in old.lost_reason
        task = await s.scalar(select(Task).where(Task.kind == "new_lead", Task.student_id == lead_id))
        assert task.status == "done"  # sotuvchiga «yangi lid» vazifasi yopildi
    assert "Sotuv" in h.tg.texts(7301)[-2]  # xodim menyusi, o'quvchi emas
    status, d = await call(client, 7301, "me")  # ilova ham xodim sifatida ochiladi
    assert d["user"]["role"] == "sales"


async def test_real_student_account_is_not_taken_over_and_owner_is_told(h: Harness, ctx, team):
    sid = await student_of_teacher(ctx, team, 7302)  # haqiqiy o'quvchi: paketi bor
    uid, token = await staff_invite(ctx, team, Role.ADMIN, "Yangi Admin")
    await h.send(7302, f"/start i_{token}")
    assert "Shaxsiy havola ishlamadi" in "\n".join(h.tg.texts(7302)) and "Ali Valiyev" in "\n".join(h.tg.texts(7302))
    async with ctx.sessionmaker() as s:
        assert (await s.scalar(select(User).where(User.tg_id == 7302))).id == sid  # o'quvchi o'z joyida
        assert (await s.get(User, uid)).tg_id is None
        assert any("Botdan uzish" in o.text for o in await s.scalars(select(Outbox).where(Outbox.chat_id == OWNER)))
    # rahbar o'quvchini botdan uzadi (yoki o'chiradi) — havola endi ishlaydi
    async with ctx.sessionmaker() as s:
        (await s.get(User, sid)).is_active = False
        await s.commit()
    await h.send(7302, f"/start i_{token}")
    async with ctx.sessionmaker() as s:
        assert (await s.scalar(select(User).where(User.tg_id == 7302))).id == uid
        assert (await s.get(User, sid)).tg_id is None


async def test_deleting_student_hides_and_stops_everything_and_restore_brings_back(client, ctx, team):  # noqa: F811
    now = utcnow()
    sid, enr_id = await setup_student(ctx, team, now)
    async with ctx.sessionmaker() as s:
        future = list(await s.scalars(select(Lesson).where(Lesson.student_id == sid, Lesson.status == "scheduled",
                                                           Lesson.starts_at > now)))
        assert future
        s.add(Task(title="Qo'ng'iroq", group="B", kind="x", student_id=sid, work_date=now.date()))
        await s.commit()
    status, d = await call(client, OWNER, "students")
    assert sid in {x["id"] for x in d["students"]} and d["deleted"] == 0
    # Umida — o'quvchini o'chira oladi, xodimni — yo'q
    status, p = await call(client, FIN, f"people/{team['sales']}")
    assert "deactivate" not in p["actions"]
    status, _ = await call(client, FIN, f"people/{team['sales']}/deactivate", {})
    assert status == 403
    status, r = await call(client, FIN, f"people/{sid}/deactivate", {})
    assert status == 200 and "o'chirildi" in r["message"]
    status, d = await call(client, OWNER, "students")
    assert sid not in {x["id"] for x in d["students"]} and d["deleted"] == 1
    status, d = await call(client, OWNER, "students?deleted=1")
    assert [x["id"] for x in d["students"]] == [sid] and d["students"][0]["active"] is False
    async with ctx.sessionmaker() as s:
        assert all(x.status == "cancelled" for x in await s.scalars(select(Lesson).where(
            Lesson.student_id == sid, Lesson.starts_at > now)))
        assert (await s.scalar(select(Task).where(Task.student_id == sid, Task.kind == "x"))).status == "cancelled"
        # jadval yangi dars yaratmaydi, to'lov eslatmasi bormaydi
        assert await lessons.generate_all(s, ctx, now + timedelta(days=3)) == 0
        await payments.payment_due_job(s, ctx, now + timedelta(days=40))
        await s.commit()
    status, _ = await call(client, 7001, "me")
    assert status in (401, 403)  # ilovaga kira olmaydi
    async with ctx.sessionmaker() as s:
        assert (await s.get(User, sid)).tg_id is None  # botdan uzildi
    # qayta yoqish — kelgusi darslar qaytadi
    status, r = await call(client, OWNER, f"people/{sid}/activate", {})
    assert status == 200 and "qaytdi" in r["message"]
    async with ctx.sessionmaker() as s:
        assert len(list(await s.scalars(select(Lesson).where(Lesson.student_id == sid, Lesson.status == "scheduled",
                                                             Lesson.starts_at > now)))) == len(future)
    status, d = await call(client, OWNER, "students")
    assert sid in {x["id"] for x in d["students"]}
    assert "Yangi havola" in r["message"]  # botga qaytish uchun yangi havola kerak


async def test_deleted_lead_disappears_from_sales_pipeline(client, ctx, team):  # noqa: F811
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        sales = await s.get(User, team["sales"])
        lead, _ = await people.create_person(s, Role.STUDENT, "Test Lid", sales, invite=False, course_id=course.id,
                                             sales_id=sales.id)
        await s.commit()
        lid = lead.id
    status, d = await call(client, SALES, "sales/leads")
    ids = {x["id"] for grp in d.values() if isinstance(grp, list) for x in grp if isinstance(x, dict) and "id" in x}
    assert lid in ids
    status, _ = await call(client, OWNER, f"people/{lid}/deactivate", {})
    status, d = await call(client, SALES, "sales/leads")
    ids = {x["id"] for grp in d.values() if isinstance(grp, list) for x in grp if isinstance(x, dict) and "id" in x}
    assert lid not in ids


async def test_lost_students_leave_act_as_list_and_deleting_removes_them_completely(client, ctx, team):  # noqa: F811
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        junk, _ = await people.create_person(s, Role.STUDENT, "Durdona (takroriy)", sales, invite=False)
        junk.status = StudentStatus.LOST
        junk.lost_reason = "xodim ekan"
        junk.tg_id = 7401
        await s.commit()
        jid = junk.id
    status, d = await call(client, OWNER, "as/people?role=student")
    assert jid not in {x["id"] for x in d["people"]}  # «Kimning ko'zi bilan» — yo'qotilgan ko'rinmaydi
    status, d = await call(client, OWNER, "as/roles")
    assert next(r for r in d["roles"] if r["role"] == "student")["count"] == 0
    status, d = await call(client, OWNER, "students?q=Durdona")
    assert jid in {x["id"] for x in d["students"]}
    # o'chirish — to'liq: botdan uziladi, qidiruvda ham chiqmaydi, faqat «O'chirilganlar» da
    status, r = await call(client, OWNER, f"people/{jid}/deactivate", {})
    assert status == 200 and "botdan uzildi" in r["message"]
    async with ctx.sessionmaker() as s:
        j = await s.get(User, jid)
        assert not j.is_active and j.tg_id is None
    status, d = await call(client, OWNER, "students")
    assert "lost" not in d and d["deleted"] == 1 and jid not in {x["id"] for x in d["students"]}
    status, d = await call(client, OWNER, "students?q=Durdona")
    assert jid not in {x["id"] for x in d["students"]}
    status, d = await call(client, OWNER, "students?deleted=1")
    assert [x["id"] for x in d["students"]] == [jid]


async def test_staff_link_takes_over_lost_profile_without_history(h: Harness, client, ctx, team):  # noqa: F811
    """Ikromov holati: admin avval o'quvchi bo'lib qolgan (#30, «yo'qotilgan»), endi shaxsiy havolasini ochadi."""
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        old, _ = await people.create_person(s, Role.STUDENT, "Ikromov Akhmadali", owner, invite=False)
        old.status = StudentStatus.LOST
        old.tg_id = 7402
        await s.commit()
        old_id = old.id
    uid, token = await staff_invite(ctx, team, Role.ADMIN, "Ikromov Akhmadali")
    await h.send(7402, f"/start i_{token}")
    assert not any("Shaxsiy havola ishlamadi" in t for t in h.tg.texts(7402))
    async with ctx.sessionmaker() as s:
        me = await s.scalar(select(User).where(User.tg_id == 7402))
        assert me.id == uid and me.role == Role.ADMIN
        o = await s.get(User, old_id)
        assert not o.is_active and o.tg_id is None
    status, d = await call(client, OWNER, "students")
    assert old_id not in {x["id"] for x in d["students"]}
    status, d = await call(client, OWNER, "students?deleted=1")
    assert old_id in {x["id"] for x in d["students"]}
    status, d = await call(client, 7402, "me")
    assert d["user"]["role"] == "admin"


async def test_teacher_list_explains_when_empty(client, ctx, team):  # noqa: F811
    """Sinov belgilashda o'qituvchi ro'yxati bo'sh qolmasin — sababi (o'chirilganlar soni) ham keladi."""
    status, m = await call(client, SALES, "meta")
    assert [x["id"] for x in m["teachers"]] == [team["teacher"]] and m["teachers_off"] == 0
    status, _ = await call(client, OWNER, f"people/{team['teacher']}/deactivate", {})
    assert status == 200
    status, m = await call(client, SALES, "meta")
    assert m["teachers"] == [] and m["teachers_off"] == 1
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        lead, _ = await people.create_person(s, Role.STUDENT, "Yangi Lid", sales, invite=False)
        await s.commit()
    status, d = await call(client, OWNER, f"students/{lead.id}")
    assert d["teachers"] == [] and d["teachers_off"] == 1
    # qayta yoqilgach — darhol ro'yxatda
    status, _ = await call(client, OWNER, f"people/{team['teacher']}/activate", {})
    status, m = await call(client, SALES, "meta")
    assert [x["id"] for x in m["teachers"]] == [team["teacher"]]
