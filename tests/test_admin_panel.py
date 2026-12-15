"""Admin panel: botdagi boshqaruv buyruqlari ilova/panelda ham ishlaydi."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import AuditLog, Course, Lesson, Role, StudentStatus, User
from lisanbot.services import people

from . import test_webapp as wa
from .test_webapp import call, init_for

client = wa.client
OWNER, FIN, SALES, ADMIN, TEACHER = 1001, 2001, 2002, 2003, 2004


async def _student(ctx, team, joined=True) -> int:
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, "Ali Valiyev", None, course_id=course.id,
                                             tz="America/New_York", sales_id=team["sales"], phone="+1 917")
        if joined:
            st.status = StudentStatus.AGREED
            await people.redeem_invite(s, inv.token, 7601, None)
        await s.commit()
        return st.id


async def test_staff_invite_unlink_deactivate(client, ctx, team):
    status, d = await call(client, OWNER, "people")
    assert status == 200 and d["can_invite"] and {p["role"] for p in d["people"]} >= {"teacher", "admin"}
    status, r = await call(client, OWNER, "people", {"role": "teacher", "name": "Zarina Teacher", "shift": "04:00-10:00",
                                                     "zoom": "https://zoom.us/j/555666777"})
    assert status == 200 and "start=i_" in r["invite"]
    status, bad = await call(client, OWNER, "people", {"role": "teacher", "name": "X Y", "shift": "25-99"})
    assert status == 400
    status, _ = await call(client, ADMIN, "people", {"role": "teacher", "name": "Q Q"})  # admin qo'sha olmaydi
    assert status == 403
    tid = team["teacher"]
    status, p = await call(client, ADMIN, f"people/{tid}")
    assert "zoom" in p["actions"] and "deactivate" not in p["actions"] and "unlink" in p["actions"]
    status, r = await call(client, ADMIN, f"people/{tid}/zoom", {"link": "https://zoom.us/j/123456789"})
    assert status == 200 and "123456789" in r["message"]
    status, r = await call(client, ADMIN, f"people/{tid}/unlink", {})
    assert status == 200
    status, _ = await call(client, TEACHER, "me")  # uzildi — endi kira olmaydi
    assert status == 403
    status, r = await call(client, OWNER, f"people/{tid}/reinvite", {})
    assert "start=i_" in r["invite"]
    status, _ = await call(client, ADMIN, f"people/{team['finance']}/unlink", {})  # admin boshqa xodimni uzmaydi
    assert status == 403
    status, r = await call(client, OWNER, f"people/{team['sales']}/deactivate", {})
    assert status == 200 and "o'chirildi" in r["message"]
    status, _ = await call(client, SALES, "me")
    assert status == 403
    status, _ = await call(client, OWNER, f"people/{team['sales']}/activate", {})
    status, _ = await call(client, SALES, "me")
    assert status == 200
    status, _ = await call(client, OWNER, f"people/{team['owner']}/deactivate", {})
    assert status == 403  # o'zini o'chirib bo'lmaydi (ro'yxatda ham yo'q)
    status, r = await call(client, OWNER, f"people/{team['sales']}/target", {"value": 100})
    assert status == 200 and "100 coin" in r["message"]
    status, r = await call(client, FIN, f"people/{team['admin']}/shift", {"value": "16:00-23:00"})
    assert status == 200


async def test_student_actions(client, ctx, team):
    sid = await _student(ctx, team)
    status, p = await call(client, OWNER, f"people/{sid}")
    assert {"level", "discount", "lost", "tz", "unlink", "installment"} <= set(p["actions"]) and "zoom" not in p["actions"]
    for action, body, expect in [("level", {"value": "B1"}, "B1"), ("discount", {"value": 50}, "%"),
                                 ("tz", {"value": "America/Chicago"}, "Chicago"),
                                 ("edit", {"phone": "+1 312 555", "goal": "CDL"}, "Saqlandi")]:
        status, r = await call(client, OWNER, f"people/{sid}/{action}", body)
        assert status == 200 and expect in r["message"], (action, r)
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        assert st.level == "B1" and st.tz == "America/Chicago" and st.phone == "+1 312 555"
        assert 0 < st.personal_discount_pct <= 50
    status, r = await call(client, SALES, f"people/{sid}/lost", {"reason": "qimmat"})
    assert status == 400  # avval kamida bitta aloqa urinishi bo'lishi kerak
    status, r = await call(client, SALES, f"students/{sid}/attempt", {"outcome": "no_answer"})
    assert status == 200, r
    status, r = await call(client, SALES, f"people/{sid}/lost", {"reason": "qimmat"})
    assert status == 200
    status, r = await call(client, SALES, f"people/{sid}/restore", {})
    assert status == 200
    status, r = await call(client, SALES, f"people/{sid}/discount", {"value": 10})  # faqat rahbar
    assert status == 403
    status, r = await call(client, OWNER, f"people/{sid}/tz", {"value": "Mars/Base"})
    assert status == 400
    async with ctx.sessionmaker() as s:
        acts = {a.action for a in await s.scalars(select(AuditLog))}
    assert {"student.discount", "user.tz", "student.lost", "student.restore", "user.edit"} <= acts


async def test_settings_export_report_lesson_admin(client, ctx, team):
    status, d = await call(client, OWNER, "settings")
    assert status == 200 and d["can_edit"] and d["health"]["backlog"] >= 0
    pol = {x["key"]: x for x in d["policy"]}
    assert "first_payment_discount_pct" in pol
    status, _ = await call(client, OWNER, "settings/policy", {"key": "first_payment_discount_pct", "value": 15})
    assert status == 200
    status, bad = await call(client, OWNER, "settings/policy", {"key": "first_payment_discount_pct", "value": "abc"})
    assert status == 400
    status, _ = await call(client, ADMIN, "settings/policy", {"key": "first_payment_discount_pct", "value": 5})
    assert status == 403
    status, d = await call(client, OWNER, "settings")
    assert {x["key"]: x for x in d["policy"]}["first_payment_discount_pct"]["value"] == 15
    cid = d["courses"][0]["id"]
    status, _ = await call(client, OWNER, "settings/price", {"course_id": cid, "usd": 12.5})
    assert status == 200
    status, _ = await call(client, ADMIN, "settings/fx", {"rate": "12 850"})
    assert status == 200
    r = await client.get("/app/api/export", headers={"Authorization": "tma " + init_for(FIN)})
    assert r.status == 403  # bazani yuklab olish — faqat Axmadali
    r = await client.get("/app/api/export", headers={"Authorization": "tma " + init_for(OWNER)})
    assert r.status == 200 and (await r.read())[:2] == b"PK"  # xlsx (zip)
    status, rep = await call(client, OWNER, "report")
    assert status == 200 and rep["html"]
    # dars: administrator qo'lda boshqaradi
    sid = await _student(ctx, team)
    async with ctx.sessionmaker() as s:
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", starts_at=utcnow() - timedelta(minutes=5))
        s.add(les)
        await s.commit()
        lid = les.id
    status, r = await call(client, ADMIN, f"admin/lessons/{lid}/start", {})
    assert status == 200 and r["status"] == "in_progress"
    status, r = await call(client, ADMIN, f"admin/lessons/{lid}/finish", {})
    assert status == 200 and r["status"] == "done"
    status, r = await call(client, ADMIN, f"admin/lessons/{lid}/cancel", {})
    assert status == 400
    status, _ = await call(client, SALES, f"admin/lessons/{lid}/verify", {})
    assert status == 403


async def test_owner_can_replace_another_owner(client, ctx, team):
    """Rahbarni almashtirish: yangi rahbar .env orqali, eskisini boshqa rahbar panelda o'chiradi (.env dan olingach)."""
    from .conftest import make_staff

    async with ctx.sessionmaker() as s:
        old = await make_staff(s, Role.OWNER, "Eski Rahbar", 2099)
        await s.commit()
        old_id = old.id
    # boshqa rahbarni ko'radi va o'chira oladi; o'zini — yo'q
    status, d = await call(client, OWNER, f"people/{old_id}")
    assert status == 200 and "deactivate" in d["actions"]
    status, d = await call(client, OWNER, f"people/{team['owner']}")
    assert "deactivate" not in d["actions"]
    assert (await call(client, OWNER, f"people/{team['owner']}/deactivate", {}))[0] == 403
    # moliya rahbarni o'chira olmaydi
    assert (await call(client, FIN, f"people/{old_id}/deactivate", {}))[0] == 403
    # .env da turgan rahbarni — avval .env dan olib tashlash kerak
    status, r = await call(client, 2099, f"people/{team['owner']}/deactivate", {})
    assert status == 400 and "OWNER_TG_IDS" in r["error"]
    # .env da yo'q eski rahbar — o'chiriladi va botga kira olmaydi
    status, r = await call(client, OWNER, f"people/{old_id}/deactivate", {})
    assert status == 200 and "rahbarlikdan olindi" in r["message"]
    async with ctx.sessionmaker() as s:
        assert not (await s.get(User, old_id)).is_active
    assert (await call(client, 2099, "me"))[0] in (401, 403)
