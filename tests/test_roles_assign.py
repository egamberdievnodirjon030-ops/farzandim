"""Rahbar istalgan rol sifatida kirishi va o'quvchini o'qituvchiga biriktirish (bot va ilova)."""
from __future__ import annotations

from sqlalchemy import select

from lisanbot.bot.keyboards import EXIT_ACTING, ROLES_BUTTON, ActCb, AsgCb
from lisanbot.models import AuditLog, Course, Enrollment, Lesson, Role, StudentStatus, User
from lisanbot.services import people

from . import test_bot_e2e as e2e
from . import test_webapp as wa
from .conftest import OWNER_TG
from .test_bot_e2e import Harness
from .test_webapp import call

h = e2e.h  # o'sha fixture lar (bot va ilova)
client = wa.client

TEACHER_TG, ADMIN_TG, FIN_TG, SALES_TG = 2004, 2003, 2001, 2002


def keyboard_texts(msg) -> list[str]:
    kb = getattr(msg, "reply_markup", None)
    rows = getattr(kb, "keyboard", None) or getattr(kb, "inline_keyboard", None) or []
    return [b.text for row in rows for b in row]


async def new_student(ctx, name="Ali Valiyev", tg_id=None) -> int:
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, name, None, course_id=course.id, tz="America/New_York",
                                             state="NY")
        if tg_id:
            st.status = StudentStatus.AGREED
            await people.redeem_invite(s, inv.token, tg_id, None)
        await s.commit()
        return st.id


# ================================================================ bot: rollar bo'yicha kirish
async def test_owner_switches_to_teacher_and_back(h: Harness, ctx, team):
    await h.send(OWNER_TG, "/start")
    assert ROLES_BUTTON in keyboard_texts(h.tg.last(OWNER_TG))
    await h.send(OWNER_TG, ROLES_BUTTON)
    assert any("O'qituvchi · 1" in x for x in keyboard_texts(h.tg.last(OWNER_TG)))
    await h.press(OWNER_TG, ActCb(action="role", role=Role.TEACHER).pack())
    await h.press(OWNER_TG, ActCb(action="pick", id=team["teacher"]).pack())
    texts = h.tg.texts(OWNER_TG)
    assert any("Malika Teacher</b> (O'qituvchi) sifatida" in x for x in texts)
    menu = h.tg.last(OWNER_TG)
    assert "📅 Bugungi darslar" in keyboard_texts(menu) and EXIT_ACTING in keyboard_texts(menu)
    # endi bot rahbarni o'qituvchi deb biladi: rahbar menyusi tugmalari ishlamaydi, o'qituvchinikilari ishlaydi
    await h.send(OWNER_TG, "📅 Bugungi darslar")
    assert "dars yo'q" in h.tg.texts(OWNER_TG)[-1]
    await h.send(OWNER_TG, "/menu")
    assert "Rahbar rejimi" in h.tg.texts(OWNER_TG)[-2]
    # qaytish
    await h.send(OWNER_TG, EXIT_ACTING)
    assert "(Rahbar)" in h.tg.texts(OWNER_TG)[-1] and EXIT_ACTING not in keyboard_texts(h.tg.last(OWNER_TG))
    async with ctx.sessionmaker() as s:
        acts = [a.action for a in await s.scalars(select(AuditLog).where(AuditLog.action.like("owner.act_as%")))]
    assert acts == ["owner.act_as", "owner.act_as_end"]


async def test_owner_as_student_sees_student_menu_but_cannot_consent_for_them(h: Harness, ctx, team):
    sid = await new_student(ctx, tg_id=7101)
    await h.send(OWNER_TG, f"/as {sid}")
    assert any("Ali Valiyev</b> (O'quvchi)" in x for x in h.tg.texts(OWNER_TG))
    await h.send(OWNER_TG, "/start")  # rozilik so'ralmaydi — to'g'ridan-to'g'ri o'quvchi menyusi
    assert EXIT_ACTING in keyboard_texts(h.tg.last(OWNER_TG))
    await h.press(OWNER_TG, "consent")
    assert any("rozilik berilmaydi" in x for x in h.tg.alerts())
    async with ctx.sessionmaker() as s:
        assert (await s.get(User, sid)).consent_at is None
    await h.send(OWNER_TG, "/as off")
    assert "(Rahbar)" in h.tg.texts(OWNER_TG)[-1]


async def test_only_owner_can_switch_and_panel_login_stays_owner(h: Harness, ctx, team):
    await h.send(ADMIN_TG, f"/as {team['teacher']}")  # administrator uchun bunday buyruq yo'q
    async with ctx.sessionmaker() as s:
        assert await people.acting_target(s, await s.get(User, team["admin"])) is None
    await h.send(OWNER_TG, f"/as {team['teacher']}")
    await h.send(OWNER_TG, "/panel")
    from lisanbot.models import LoginCode

    async with ctx.sessionmaker() as s:
        code = await s.scalar(select(LoginCode).order_by(LoginCode.id.desc()))
        assert code.user_id == team["owner"]  # panel o'qituvchiga emas, rahbarga ochiladi


# ================================================================ bot: o'qituvchi biriktirish
async def test_link_student_to_teacher_from_students_list(h: Harness, ctx, team):
    sid = await new_student(ctx)
    await h.send(OWNER_TG, "👥 O'quvchilar")
    msg = h.tg.last(OWNER_TG)
    assert "o'qituvchisiz" in msg.text and any("Ali Valiyev → biriktirish" in x for x in keyboard_texts(msg))
    await h.press(OWNER_TG, AsgCb(action="pick", student=sid).pack())
    assert any("Malika Teacher · 0 o'quvchi" in x for x in keyboard_texts(h.tg.last(OWNER_TG)))
    await h.press(OWNER_TG, AsgCb(action="set", student=sid, teacher=team["teacher"]).pack())
    assert "necha kun" in h.tg.texts(OWNER_TG)[-1]  # paket hali yo'q
    await h.press(OWNER_TG, AsgCb(action="set", student=sid, teacher=team["teacher"], days=3).pack())
    assert "Ali Valiyev</b> → <b>Malika Teacher" in h.tg.texts(OWNER_TG)[-1]
    assert "📅 Jadval tuzish" in keyboard_texts(h.tg.last(OWNER_TG))
    await h.press(OWNER_TG, AsgCb(action="sched", student=sid).pack())
    assert "Du 19:00, Ch 19:00, Ju 19:00" in h.tg.texts(OWNER_TG)[-1]
    await h.send(OWNER_TG, "Du 19:00, Ch 19:00, Ju 19:00")
    assert "✅ Jadval" in h.tg.texts(OWNER_TG)[-1]
    async with ctx.sessionmaker() as s:
        enr = await s.scalar(select(Enrollment).where(Enrollment.student_id == sid))
        assert enr.teacher_id == team["teacher"] and enr.days_per_week == 3 and enr.schedule
        assert await s.scalar(select(Lesson).where(Lesson.enrollment_id == enr.id))
    await h.flush()
    assert any("Yangi o'quvchi: Ali Valiyev" in x for x in h.tg.texts(TEACHER_TG))


async def test_changing_teacher_moves_lessons_and_needs_finance_or_owner(h: Harness, ctx, team):
    sid = await new_student(ctx)
    async with ctx.sessionmaker() as s:
        t2, inv = await people.create_person(s, Role.TEACHER, "Zarina", None, shift="04:00-10:00")
        await people.redeem_invite(s, inv.token, 2005, None)
        await s.commit()
        t2_id = t2.id
    await h.press(ADMIN_TG, AsgCb(action="set", student=sid, teacher=team["teacher"], days=3).pack())  # birinchisi
    await h.send(ADMIN_TG, f"/s {sid}")
    await h.send(ADMIN_TG, f"/schedule {(await _enr(ctx, sid)).id}")
    await h.send(ADMIN_TG, "Du 19:00, Ch 19:00, Ju 19:00")
    await h.press(ADMIN_TG, AsgCb(action="set", student=sid, teacher=t2_id).pack())  # almashtirish — mumkin emas
    assert any("rahbar yoki moliya" in x for x in h.tg.alerts())
    await h.press(FIN_TG, AsgCb(action="set", student=sid, teacher=t2_id).pack())
    assert "dars yangi o'qituvchiga o'tdi" in h.tg.texts(FIN_TG)[-1]
    async with ctx.sessionmaker() as s:
        enr = await _enr(ctx, sid)
        assert enr.teacher_id == t2_id
        future = list(await s.scalars(select(Lesson).where(Lesson.enrollment_id == enr.id, Lesson.status == "scheduled")))
        assert future and all(x.teacher_id == t2_id for x in future)


async def _enr(ctx, sid) -> Enrollment:
    async with ctx.sessionmaker() as s:
        return await s.scalar(select(Enrollment).where(Enrollment.student_id == sid))


# ================================================================ ilova (Mini App / panel)
async def test_app_role_switch(client, ctx, team):
    status, me = await call(client, OWNER_TG, "me")
    assert me["can_switch"] and me["acting"] is None
    status, roles = await call(client, OWNER_TG, "as/roles")
    assert {r["role"]: r["count"] for r in roles["roles"]}["teacher"] == 1
    status, ppl = await call(client, OWNER_TG, "as/people?role=teacher")
    assert ppl["people"][0]["name"] == "Malika Teacher"
    status, _ = await call(client, OWNER_TG, "as", {"id": team["teacher"]})
    assert status == 200
    status, me = await call(client, OWNER_TG, "me")
    assert me["user"]["role"] == "teacher" and me["acting"]["real_name"] == "Axmadali" and me["can_switch"]
    status, _ = await call(client, OWNER_TG, "teacher/students")  # o'qituvchi ekrani ochiladi
    assert status == 200
    status, _ = await call(client, OWNER_TG, "finance")  # o'qituvchi sifatida — moliya yopiq
    assert status == 403
    status, _ = await call(client, OWNER_TG, "as", {"id": None})
    status, me = await call(client, OWNER_TG, "me")
    assert me["user"]["role"] == "owner" and me["acting"] is None
    status, _ = await call(client, 2003, "as", {"id": team["teacher"]})  # administrator — mumkin emas
    assert status == 403
    status, _ = await call(client, OWNER_TG, "as", {"id": team["owner"]})  # o'zi/boshqa rahbar — yo'q
    assert status == 400


async def test_app_student_card_and_assign(client, ctx, team):
    sid = await new_student(ctx)
    status, lst = await call(client, OWNER_TG, "students")
    row = next(x for x in lst["students"] if x["id"] == sid)
    assert row["teacher"] is None
    status, d = await call(client, 2003, f"students/{sid}")
    assert d["enrollment"] is None and d["can_assign"] and d["teachers"][0]["load"] == 0
    status, err = await call(client, 2003, f"students/{sid}/teacher", {"teacher_id": team["teacher"]})
    assert status == 400 and err["code"] == "need_days"
    status, r = await call(client, 2003, f"students/{sid}/teacher", {"teacher_id": team["teacher"], "days": 2})
    assert status == 200 and r["needs_schedule"] and r["teacher"] == "Malika Teacher"
    status, d = await call(client, 2003, f"students/{sid}")
    assert d["enrollment"]["teacher"] == "Malika Teacher" and d["enrollment"]["days"] == 2 and not d["can_assign"]
    status, d = await call(client, OWNER_TG, f"students/{sid}")
    assert d["can_assign"] and d["can_act"]
    status, _ = await call(client, 2002, f"students/{sid}/teacher", {"teacher_id": team["teacher"]})  # sotuv
    assert status == 403
