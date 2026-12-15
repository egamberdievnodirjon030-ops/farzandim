"""Darslar — Google Kalendar ko'rinishi uchun API: ``teacher/lessons?from=&days=&teacher_id=``.

Tekshiriladi:
- oraliq foydalanuvchining soat zonasidagi kunlar bo'yicha olinadi (UTC bo'yicha emas);
- o'qituvchi faqat o'z darslarini ko'radi, o'qituvchilar ro'yxati unga berilmaydi;
- administrator hamma darslarni ko'radi, bitta o'qituvchini tanlay oladi;
- kunlar soni 1..14 oralig'ida, noto'g'ri sana — 400; parametrsiz — eski ro'yxat.
"""
from __future__ import annotations

from datetime import datetime

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.models import Course, Lesson, Role, User
from lisanbot.services import people
from lisanbot.web import build_app

from .conftest import make_staff
from .test_webapp import call

ADMIN_TG, TEACHER_TG, TEACHER2_TG = 2003, 2004, 2050


@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def _setup(ctx, team):
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, _ = await people.create_person(s, Role.STUDENT, "Ali Valiyev", None, course_id=course.id,
                                           tz="America/New_York", sales_id=team["sales"])
        t1 = await s.get(User, team["teacher"])
        t1.tz = "Asia/Tashkent"
        (await s.get(User, team["admin"])).tz = "Asia/Tashkent"
        t2 = await make_staff(s, Role.TEACHER, "Zarina Teacher", TEACHER2_TG)
        # Toshkent = UTC+5. Hammasi 20-dekabr (Toshkent) atrofida.
        rows = {
            "early": Lesson(student_id=st.id, teacher_id=t1.id, starts_at=datetime(2026, 12, 19, 19, 30)),  # 20-dek 00:30
            "late": Lesson(student_id=st.id, teacher_id=t1.id, starts_at=datetime(2026, 12, 20, 18, 30)),   # 20-dek 23:30
            "next": Lesson(student_id=st.id, teacher_id=t1.id, starts_at=datetime(2026, 12, 20, 19, 10)),   # 21-dek 00:10
            "other": Lesson(student_id=st.id, teacher_id=t2.id, starts_at=datetime(2026, 12, 20, 7, 0)),    # 20-dek 12:00
        }
        s.add_all(rows.values())
        await s.commit()
        return {k: v.id for k, v in rows.items()}, t2.id


async def test_calendar_range_in_user_tz_and_teacher_scope(client, ctx, team):
    ids, t2 = await _setup(ctx, team)

    # O'qituvchi: 20-dekabr (Toshkent) — 00:30 va 23:30 darslari; 21-dekabr 00:10 kirmaydi
    status, d = await call(client, TEACHER_TG, "teacher/lessons?from=2026-12-20&days=1")
    assert status == 200
    assert [x["id"] for x in d["lessons"]] == [ids["early"], ids["late"]]
    assert d["range"] == {"from": "2026-12-20", "days": 1}
    assert "teachers" not in d  # o'qituvchiga boshqalar ro'yxati berilmaydi
    assert d["lessons"][0]["duration"] == 60

    # 2 kun — ertangi dars ham; boshqa o'qituvchining darsi hech qachon ko'rinmaydi
    status, d = await call(client, TEACHER_TG, "teacher/lessons?from=2026-12-20&days=2")
    assert [x["id"] for x in d["lessons"]] == [ids["early"], ids["late"], ids["next"]]
    status, d = await call(client, TEACHER_TG, f"teacher/lessons?from=2026-12-20&days=2&teacher_id={t2}")
    assert ids["other"] not in [x["id"] for x in d["lessons"]]

    # Administrator: hamma o'qituvchilar + filtr
    status, d = await call(client, ADMIN_TG, "teacher/lessons?from=2026-12-20&days=1")
    assert status == 200
    assert {x["id"] for x in d["lessons"]} == {ids["early"], ids["late"], ids["other"]}
    names = [x["name"] for x in d["teachers"]]
    assert "Malika Teacher" in names and "Zarina Teacher" in names
    status, d = await call(client, ADMIN_TG, f"teacher/lessons?from=2026-12-20&days=1&teacher_id={t2}")
    assert [x["id"] for x in d["lessons"]] == [ids["other"]]

    # Chegaralar
    status, d = await call(client, ADMIN_TG, "teacher/lessons?from=2026-12-14&days=99")
    assert status == 200 and d["range"]["days"] == 14 and len(d["lessons"]) == 4
    status, _ = await call(client, ADMIN_TG, "teacher/lessons?from=20-12-2026")
    assert status == 400
    status, _ = await call(client, ADMIN_TG, "teacher/lessons?from=2026-12-20&teacher_id=abc")
    assert status == 400
    # Parametrsiz — eski ro'yxat (oraliqsiz)
    status, d = await call(client, TEACHER_TG, "teacher/lessons")
    assert status == 200 and "range" not in d
