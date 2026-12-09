"""O'qituvchi va administrator vazifalari: bo'sh vaqt, o'rinbosar, kunlik limit, sinov qadamlari, chat nazorati,
yozuvni ochish, qaytarish xabarlari, jadvaldan ko'chirish."""
from __future__ import annotations

import base64
from dataclasses import replace
from datetime import timedelta

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.domain.timeutil import local, utcnow
from lisanbot.models import (
    Availability, Enrollment, Lesson, Outbox, Payment, Recording, Role, RoomChat, StatusChange, StudentStatus, Task, User,
)
from lisanbot.services import ops
from lisanbot.web import build_app
from lisanbot.webapp.room import room_token

from .conftest import make_staff
from .test_materials import student_of_teacher
from .test_room import recv
from .test_webapp import call

OWNER, FIN, SALES, ADMIN, TEACHER = 1001, 2001, 2002, 2003, 2004


@pytest.fixture
async def client(ctx, tmp_path):
    ctx.config = replace(ctx.config, recordings_dir=str(tmp_path / "rec"), materials_dir=str(tmp_path / "m"))
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def _lesson(ctx, team, hours: float, kind="regular", student_tg=7801) -> tuple[int, int]:
    sid = await student_of_teacher(ctx, team, student_tg)
    async with ctx.sessionmaker() as s:
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind=kind, starts_at=utcnow() + timedelta(hours=hours))
        s.add(les)
        await s.commit()
        return les.id, sid


async def test_availability_within_shift_and_admin_approval(client, ctx, team):
    status, r = await call(client, TEACHER, "availability", {"slots": [{"weekday": 0, "start": "10:00", "end": "12:00"}]})
    assert status == 400 and "smena" in r["error"]  # smena 16:00-23:00
    status, r = await call(client, TEACHER, "availability", {"slots": [
        {"weekday": 0, "start": "16:00", "end": "20:00"}, {"weekday": 2, "start": "18:00", "end": "23:00"}]})
    assert status == 200, r
    async with ctx.sessionmaker() as s:
        task = await s.scalar(select(Task).where(Task.kind == "availability"))
        assert task.status == "open" and (task.due_at - task.created_at) >= timedelta(minutes=170)  # 3 soat (smena bo'yicha)
    status, d = await call(client, ADMIN, "availability")
    assert [t["name"] for t in d["pending"]] == ["Malika Teacher"] and len(d["pending"][0]["pending"]) == 2
    status, _ = await call(client, SALES, f"availability/{team['teacher']}/decide", {"approve": True})
    assert status == 403
    status, r = await call(client, ADMIN, f"availability/{team['teacher']}/decide", {"approve": True})
    assert status == 200
    status, d = await call(client, TEACHER, "availability")
    assert [x["day"] for x in d["approved"]] == ["Du", "Ch"] and not d["pending"]
    async with ctx.sessionmaker() as s:
        assert (await s.scalar(select(Task).where(Task.kind == "availability"))).status == "done"
        t = await s.get(User, team["teacher"])
        assert ops.in_shift(*map(ops.parse_hhmm, ("22:00", "23:00")), t.shift)
        assert ops.in_shift(*map(ops.parse_hhmm, ("17:00", "00:00")), "16:00-00:00")  # yarim tungacha
        assert await s.scalar(select(func.count(Availability.id)).where(Availability.status == "approved")) == 2


async def test_cant_come_substitute_and_day_limit(client, ctx, team):
    near, sid = await _lesson(ctx, team, 1)
    far, _ = await _lesson(ctx, team, 5, student_tg=7802)
    async with ctx.sessionmaker() as s:
        t2 = await make_staff(s, Role.TEACHER, "Zarina Teacher", 2020, shift="16:00-23:00")
        await s.commit()
        t2_id = t2.id
    status, r = await call(client, TEACHER, f"lessons/{near}/cant-come", {})
    assert status == 400  # sabab majburiy
    for lid in (near, far):
        status, r = await call(client, TEACHER, f"lessons/{lid}/cant-come", {"reason": "kasalman"})
        assert status == 200, r
    async with ctx.sessionmaker() as s:
        slas = {t.ref: round((t.due_at - t.created_at).total_seconds() / 60) for t in
                await s.scalars(select(Task).where(Task.kind == "substitute"))}
        assert slas == {f"sub:{near}": 15, f"sub:{far}": 120}  # darsgacha 2 soatdan ko'p — 2 soat
    status, d = await call(client, ADMIN, f"lessons/{near}/substitutes")
    assert [t["name"] for t in d["teachers"]] == ["Zarina Teacher"] and not d["teachers"][0]["busy"]
    # Zarinaning kunlik limiti 1 — boshqa darsi bor bo'lsa o'rinbosar bo'la olmaydi
    status, _ = await call(client, FIN, f"people/{t2_id}/maxday", {"value": 1})
    assert status == 200
    async with ctx.sessionmaker() as s:
        # o'sha (Toshkent) kunining boshqa soati — kechqurun ishga tushirilsa ham ertangi kunga o'tib ketmasin
        near_at = (await s.get(Lesson, near)).starts_at
        other = near_at + timedelta(hours=2)
        if local(other, "Asia/Tashkent").date() != local(near_at, "Asia/Tashkent").date():
            other = near_at - timedelta(hours=2)
        s.add(Lesson(student_id=sid, teacher_id=t2_id, kind="regular", starts_at=other))
        await s.commit()
    status, r = await call(client, ADMIN, f"lessons/{near}/substitute", {"teacher_id": t2_id})
    assert status == 400 and "limit" in r["error"]
    status, _ = await call(client, FIN, f"people/{t2_id}/maxday", {"value": 0})
    status, r = await call(client, ADMIN, f"lessons/{near}/substitute", {"teacher_id": t2_id})
    assert status == 200 and r["ok"], r
    async with ctx.sessionmaker() as s:
        les = await s.get(Lesson, near)
        assert les.teacher_id == t2_id and "o'rinbosar" in les.note
        assert (await s.scalar(select(Task).where(Task.ref == f"sub:{near}"))).status == "done"
        texts = [o.text for o in await s.scalars(select(Outbox).where(Outbox.chat_id == 7801))]
        assert any("Zarina Teacher" in x for x in texts)  # o'quvchiga xabar
    status, r = await call(client, TEACHER, f"lessons/{near}/cant-come", {"reason": "x"})
    assert status == 403  # endi bu dars uniki emas


async def test_trial_steps_and_room_chat_masking(client, ctx, team):
    lid, sid = await _lesson(ctx, team, 0.03, kind="trial")
    tok = lambda uid: room_token(ctx.config.bot_token, lid, uid)  # noqa: E731
    wt = await client.ws_connect(f"/app/room/ws?t={tok(team['teacher'])}")
    w = await recv(wt, "welcome")
    assert len(w["steps"]) == 8 and not any(x["done"] for x in w["steps"])
    ws_ = await client.ws_connect(f"/app/room/ws?t={tok(sid)}")
    w2 = await recv(ws_, "welcome")
    assert w2["steps"] is None  # o'quvchi shablonni ko'rmaydi
    wa = await client.ws_connect(f"/app/room/ws?t={tok(team['admin'])}")
    await recv(wa, "welcome")
    await wt.send_json({"t": "step", "n": 1, "done": True})
    st = await recv(wa, "steps")
    assert st["steps"][0]["done"] and not st["steps"][1]["done"]
    await ws_.send_json({"t": "step", "n": 2, "done": True})  # o'quvchi belgilay olmaydi
    await ws_.send_json({"t": "chat", "text": "mening raqamim +1 917 555 1234 yozing"})
    assert (await recv(ws_, "masked"))
    msg = await recv(wt, "chat")
    assert "555" not in msg["text"]
    status, d = await call(client, SALES, f"lessons/{lid}/steps")
    assert sum(x["done"] for x in d["steps"]) == 1
    async with ctx.sessionmaker() as s:
        row = await s.scalar(select(RoomChat).where(RoomChat.lesson_id == lid))
        assert row.masked and "555" not in row.text
        assert await s.scalar(select(Task).where(Task.kind == "contact", Task.severity == "red"))
    for x in (wt, ws_, wa):
        await x.close()


async def test_recording_request_and_share(client, ctx, team):
    lid, sid = await _lesson(ctx, team, -2)
    async with ctx.sessionmaker() as s:
        les = await s.get(Lesson, lid)
        les.status = "done"
        rec = Recording(lesson_id=lid, uploader_id=team["teacher"], rid="aa11bb22cc33dd44", path=f"{lid}/x.webm",
                        mime="video/webm", done=True, size=100, duration_s=1800)
        s.add(rec)
        await s.flush()
        les.recording_url = f"rec:{rec.id}"
        await s.commit()
    status, r = await call(client, 7801, f"lessons/{lid}/recordings")
    assert status == 403
    status, r = await call(client, 7801, f"lessons/{lid}/rec-request", {})
    assert status == 200
    async with ctx.sessionmaker() as s:
        t = await s.scalar(select(Task).where(Task.kind == "rec_share"))
        assert round((t.due_at - t.created_at).total_seconds() / 3600) >= 23  # 24 soat (smena hisobida)
    status, _ = await call(client, TEACHER, f"lessons/{lid}/rec-share", {})
    assert status == 403
    status, r = await call(client, ADMIN, f"lessons/{lid}/rec-share", {})
    assert status == 200
    status, d = await call(client, 7801, f"lessons/{lid}/recordings")
    assert status == 200 and len(d["recordings"]) == 1 and "/app/rec/" in d["recordings"][0]["url"]


async def test_winback_messages(client, ctx, team):
    status, r = await call(client, ADMIN, "winback", {"month": 1, "text": "Ingliz tilida 5 ta foydali ibora: ..."})
    assert status == 200 and r["status"] == "pending"
    async with ctx.sessionmaker() as s:
        st = await s.get(User, await student_of_teacher(ctx, team, 7803))
        st.status = StudentStatus.LOST
        s.add(StatusChange(student_id=st.id, old="active", new="lost", at=utcnow() - timedelta(days=35)))
        await s.commit()
        assert await ops.winback_job(s, ctx) == 0  # hali tasdiqlanmagan
    status, _ = await call(client, ADMIN, "winback/1/approve", {})
    assert status == 403
    status, _ = await call(client, FIN, "winback/1/approve", {})
    assert status == 200
    async with ctx.sessionmaker() as s:
        assert await ops.winback_job(s, ctx) == 1
        await s.commit()
        assert await ops.winback_job(s, ctx) == 0  # bir marta
    status, d = await call(client, FIN, "winback")
    assert d["items"][0]["status"] == "approved" and d["items"][1]["status"] == "empty" and d["can_approve"]


async def test_import_students_from_table(client, ctx, team):
    csv_text = ("FIO;Telefon;Shtat;Kurs;Jadval;O'qituvchi;Sodiqlik oylari;O'tilgan darslar;Keyingi to'lov\n"
                f"Bobur Karimov;+1 718 555 0101;NY;truck;Du 19:00, Ch 19:00, Ju 19:00;Malika Teacher;4;37;"
                f"{(utcnow() + timedelta(days=10)).date().isoformat()}\n"
                "Xato Qator;;ZZ;yoq;;Noma'lum;1;2;30.13.2026\n")
    status, d = await call(client, ADMIN, "import/check", {"name": "eski.csv",
                                                           "data": base64.b64encode(csv_text.encode()).decode()})
    assert status == 200 and d["ok"] == 1 and d["bad"] == 1, d
    bad = d["rows"][1]["errors"]
    assert any("shtat" in e for e in bad) and any("o'qituvchi" in e for e in bad)
    status, _ = await call(client, SALES, "import/run", {"rows": [{"name": "X"}]})
    assert status == 403
    raw = [{"name": "Bobur Karimov", "phone": "+1 718 555 0101", "state": "NY", "course": "truck",
            "schedule": "Du 19:00, Ch 19:00, Ju 19:00", "teacher": "Malika Teacher", "loyalty_months": "4",
            "lessons_done": "37", "next_payment": (utcnow() + timedelta(days=10)).date().isoformat()}]
    status, r = await call(client, ADMIN, "import/run", {"rows": raw})
    assert status == 200 and len(r["created"]) == 1 and "start=i_" in r["created"][0]["invite"], r
    async with ctx.sessionmaker() as s:
        st = await s.scalar(select(User).where(User.full_name == "Bobur Karimov"))
        assert st.status == StudentStatus.ACTIVE and st.legacy_lessons == 37 and st.source == "import"
        enr = await s.scalar(select(Enrollment).where(Enrollment.student_id == st.id))
        assert enr.status == "active" and enr.teacher_id == team["teacher"]
        pay = await s.scalar(select(Payment).where(Payment.student_id == st.id))
        assert pay.months == 4 and pay.amount_cents == 0 and 3 <= pay.lessons <= 6
        assert await s.scalar(select(func.count(Lesson.id)).where(Lesson.student_id == st.id)) > 0
        assert await s.scalar(select(Task).where(Task.kind == "import_check", Task.assignee_role == Role.FINANCE))
    status, r = await call(client, ADMIN, "import/run", {"rows": raw})  # takror — telefon bor
    assert not r["created"] and "telefon" in r["skipped"][0]["error"]


async def test_import_roster_new_teachers_payments_and_tashkent_schedule(client, ctx, team):
    """Eski jadval: o'qituvchilar yaratiladi, o'quvchilar lid emas — o'qiyotgan, to'lov va qolgan darslar bilan."""
    now = utcnow()
    paid = (now - timedelta(days=7)).date().isoformat()
    due = (now + timedelta(days=14)).date().isoformat()
    rows = [
        {"name": "Ali Vali", "course": "general", "level": "bigenner", "teacher": "Malika",
         "schedule": "Du 21:00, Ch 21:00, Ju 21:00", "tz": "Toshkent", "amount": "144", "paid_at": paid,
         "method": "zell", "lessons_paid": "12", "next_payment": due, "note": "ko'p dars qoldiradi", "days": "2"},
        {"name": "Sardor", "course": "truck", "teacher": "Zarifa", "schedule": "Se 20:00, Pa 20:00, Sh 20:00",
         "tz": "Toshkent", "amount": "120", "paid_at": paid, "method": "zelle", "lessons_paid": "12", "lessons_left": "7"},
        {"name": "Laylo", "course": "citizenship", "teacher": "zarifa ", "days": "4", "note": "kunlar kelishiladi, 20:00"},
        {"name": "Kimdir", "teacher": "Dilsòz", "level": "elmentary"},
    ]
    status, d = await call(client, ADMIN, "import/check", {"rows": rows})
    assert status == 200 and d["ok"] == 1 and d["missing_teachers"] == ["Dilsòz", "Zarifa"], d
    status, d = await call(client, ADMIN, "import/check", {"rows": rows, "new_teachers": True})
    assert d["ok"] == 4 and d["new_teachers"] == ["Dilsòz", "Zarifa"], d
    ali = d["rows"][0]
    assert ali["teacher"] == "Malika Teacher" and ali["level"] == "A1" and ali["tz"] == "Asia/Tashkent"
    assert any("Malika Teacher" in w for w in ali["warnings"]) and any("jadval olindi" in w for w in ali["warnings"])
    assert any("jadval" in w for w in d["rows"][2]["warnings"])  # kunlari kelishiladi — jadval keyin
    status, r = await call(client, ADMIN, "import/run", {"rows": d["rows"], "new_teachers": True})
    assert status == 200 and len(r["created"]) == 4 and len(r["teachers"]) == 2, r
    assert all("start=i_" in t["invite"] for t in r["teachers"])
    async with ctx.sessionmaker() as s:
        zarifa = list(await s.scalars(select(User).where(User.role == Role.TEACHER, User.full_name == "Zarifa")))
        assert len(zarifa) == 1
        st = await s.scalar(select(User).where(User.full_name == "Ali Vali"))
        assert st.status == StudentStatus.ACTIVE and st.level == "A1" and st.note == "ko'p dars qoldiradi"
        enr = await s.scalar(select(Enrollment).where(Enrollment.student_id == st.id))
        assert enr.tz == "Asia/Tashkent" and enr.status == "active" and enr.teacher_id == team["teacher"]
        assert enr.days_per_week == 3 and enr.next_due_at is not None
        pay = await s.scalar(select(Payment).where(Payment.student_id == st.id))
        assert pay.amount_cents == 14400 and pay.method == "zelle" and pay.status == "confirmed"
        assert local(pay.confirmed_at, "Asia/Tashkent").date().isoformat() == paid and 5 <= pay.lessons <= 6
        les = await s.scalar(select(Lesson).where(Lesson.student_id == st.id).order_by(Lesson.starts_at))
        assert les is not None and local(les.starts_at, "Asia/Tashkent").strftime("%H:%M") == "21:00"
        sardor = await s.scalar(select(User).where(User.full_name == "Sardor"))
        e2 = await s.scalar(select(Enrollment).where(Enrollment.student_id == sardor.id))
        p2 = await s.scalar(select(Payment).where(Payment.student_id == sardor.id))
        assert e2.teacher_id == zarifa[0].id and e2.teacher_rate_cents == 400 and p2.lessons == 7
        laylo = await s.scalar(select(User).where(User.full_name == "Laylo"))
        e3 = await s.scalar(select(Enrollment).where(Enrollment.student_id == laylo.id))
        assert e3.status == "pending_schedule" and e3.teacher_id == zarifa[0].id and e3.days_per_week == 4
        assert await s.scalar(select(func.count(Payment.id)).where(Payment.student_id == laylo.id)) == 0
        task = await s.scalar(select(Task).where(Task.kind == "import_check"))
        assert "ko'p dars qoldiradi" in task.body and "Zarifa" in task.body
    status, r2 = await call(client, ADMIN, "import/run", {"rows": d["rows"], "new_teachers": True})
    assert not r2["created"] and not r2["teachers"] and all("allaqachon" in x["error"] for x in r2["skipped"]), r2
    status, p = await call(client, ADMIN, f"people/{st.id}")
    assert p["note"] == "ko'p dars qoldiradi"
    status, _ = await call(client, ADMIN, f"people/{st.id}/edit", {"note": "interview yaqin"})
    status, p = await call(client, ADMIN, f"people/{st.id}")
    assert status == 200 and p["note"] == "interview yaqin"


def test_import_lessons_left_estimates():
    now = utcnow()
    today = local(now, "Asia/Tashkent").date()
    base = {"tz": "Asia/Tashkent", "schedule": "Du 21:00, Se 21:00, Ch 21:00, Pa 21:00, Ju 21:00, Sh 21:00, Ya 21:00"}
    paid = (today - timedelta(days=5)).isoformat()
    # har kuni dars, 12 taga to'lagan, 5 kun oldin: 5–6 tasi o'tgan
    assert 6 <= ops.lessons_left({**base, "lessons_paid": 12, "paid_at": paid}, now) <= 7
    assert ops.lessons_left({**base, "lessons_paid": 3, "paid_at": paid}, now) == 0  # tugagan
    assert ops.lessons_left({**base, "lessons_left": 4, "lessons_paid": 12}, now) == 4
    nxt = (today + timedelta(days=7)).isoformat()
    assert ops.lessons_left({"tz": "Asia/Tashkent", "days": 3, "next_payment": nxt}, now) == 3  # jadvalsiz taxmin
    assert ops.lessons_left({**base, "next_payment": nxt, "lessons_paid": 5}, now) == 5  # to'langanidan oshmaydi
