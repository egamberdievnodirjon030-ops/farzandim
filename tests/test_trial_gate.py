"""O'quvchi botga faqat sinov darsidan keyin, darslarga rozi bo'lgach qo'shiladi."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lisanbot.bot.keyboards import TrialCb
from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Course, Lesson, Role, StudentStatus, Task, User
from lisanbot.services import lessons, people

from . import test_bot_e2e as e2e
from .conftest import OWNER_TG
from .test_bot_e2e import Harness

h = e2e.h
SALES_TG, TEACHER_TG = 2002, 2004


async def lead_with_old_link(ctx, team) -> tuple[int, str]:
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, "Ali Valiyev", None, course_id=course.id,
                                             tz="America/New_York", sales_id=team["sales"])  # eski tartibdagi havola
        await s.commit()
        return st.id, inv.token


async def test_lead_joins_bot_directly_and_full_access_opens_after_agreement(h: Harness, ctx, team):
    sid, token = await lead_with_old_link(ctx, team)
    await h.send(7301, f"/start i_{token}")
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        assert st.tg_id == 7301 and not people.full_access(st)  # botda, lekin hozircha faqat sinov
    await h.send(SALES_TG, f"/agree {sid}")
    await h.flush()
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        assert st.status == StudentStatus.AGREED and people.full_access(st)
    assert any("hamma imkoniyatlar ochildi" in x for x in h.tg.texts(7301))


async def test_only_the_trial_teacher_decides_and_decline_makes_task(h: Harness, ctx, team):
    sid, _ = await lead_with_old_link(ctx, team)
    async with ctx.sessionmaker() as s:
        teacher, st, sales = await s.get(User, team["teacher"]), await s.get(User, sid), await s.get(User, team["sales"])
        await lessons.book_trial(s, ctx, st, teacher, utcnow() + timedelta(days=1), sales)
        other, inv = await people.create_person(s, Role.TEACHER, "Zarina", None)
        await people.redeem_invite(s, inv.token, 2006, None)
        await s.commit()
    await h.press(2006, TrialCb(student=sid, v="yes").pack())
    assert any("sinov darsi sizda emas" in x for x in h.tg.alerts())
    await h.press(TEACHER_TG, TrialCb(student=sid, v="no").pack())
    assert "rozi emas" in h.tg.texts(TEACHER_TG)[-1]
    async with ctx.sessionmaker() as s:
        assert (await s.get(User, sid)).status == StudentStatus.TRIAL
        task = await s.scalar(select(Task).where(Task.kind == "trial_declined"))
        assert task and task.student_id == sid


async def test_trial_reminders_lead_in_bot_and_not_in_bot(h: Harness, ctx, team):
    sid, token = await lead_with_old_link(ctx, team)
    other, _ = await lead_with_old_link(ctx, team)
    await h.send(7302, f"/start i_{token}")  # birinchi lid botda (rozilik hali yo'q — sinovga baribir eslatma)
    async with ctx.sessionmaker() as s:
        teacher, sales = await s.get(User, team["teacher"]), await s.get(User, team["sales"])
        for i, x in enumerate((sid, other)):
            await lessons.book_trial(s, ctx, await s.get(User, x), teacher, utcnow() + timedelta(minutes=40 + i * 70),
                                     sales)
        await s.commit()
        await lessons.send_reminders(s, ctx, utcnow())
        await lessons.send_reminders(s, ctx, utcnow() + timedelta(minutes=70))
        await s.commit()
        assert not await s.scalar(select(Task).where(Task.kind == "no_consent"))
    await h.flush()
    assert any("1 soatdan keyin" in x and "Darsga kirish" in x for x in h.tg.texts(7302))
    assert any("1 soatdan keyin sinov" in x and "botga kirish havolasini" in x for x in h.tg.texts(SALES_TG))
    assert isinstance(Lesson, type)


async def test_owner_menu_still_greets(h: Harness):
    await h.send(OWNER_TG, "/start")
    assert "(Rahbar)" in h.tg.texts(OWNER_TG)[-1]
