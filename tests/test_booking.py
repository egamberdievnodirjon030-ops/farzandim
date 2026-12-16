"""Botda sinov darsiga o'zi yozilish («Sinov darsi uchun savolnoma»): til → raqam → kurs → daraja → shtat → vaqt."""
from __future__ import annotations

from datetime import datetime, timedelta

from aiogram.methods import EditMessageReplyMarkup
from sqlalchemy import select

from lisanbot.domain.timeutil import local, utcnow
from lisanbot.models import (
    Course,
    Lesson,
    Outbox,
    Role,
    StudentStatus,
    Task,
    TrialForm,
    User,
)
from lisanbot.services import booking as B
from lisanbot.services import lessons, people
from lisanbot.services.core import set_policy_value

from . import test_bot_e2e as e2e
from .test_adbot import send_contact
from .test_bot_e2e import Harness
from .test_profile import fill

h = e2e.h
STU, STU2 = 8801, 8802
ALL_DAY = {str(d): "00:00-24:00" for d in range(7)}


async def setup(ctx, team, hours=None, langs=("uz", "ru"), dirs=("general", "truck")):
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "bot_self_booking", True, None)
        await set_policy_value(s, "teacher_profile_required", True, None)
        tch = await s.get(User, team["teacher"])
        fill(tch)
        from lisanbot.services import profile as P

        P.apply(tch, {"hours": hours or ALL_DAY, "lesson_langs": list(langs), "directions": list(dirs)}, can_docs=True)
        await s.commit()


def buttons(h: Harness, chat: int) -> list[tuple[str, str]]:
    m = h.tg.last(chat)
    kb = m.reply_markup.inline_keyboard if m.reply_markup and hasattr(m.reply_markup, "inline_keyboard") else []
    return [(b.text, b.callback_data) for row in kb for b in row]


def said(h: Harness, chat: int, sub: str, last: int = 3) -> bool:
    return any(sub in x for x in h.tg.texts(chat)[-last:])


def form_id(h: Harness, chat: int) -> int:
    return int(next(cb for _, cb in buttons(h, chat) if cb.startswith("bk:")).split(":")[2])


async def walk_to_slots(h: Harness, tg: int, lang="ru", course="general", state="NY", phone="+19175551234") -> int:
    await h.send(tg, "/start")
    fid = form_id(h, tg)
    await h.press(tg, f"bk:l:{fid}:{lang}")
    await send_contact(h, tg, phone)
    await h.press(tg, f"bk:c:{fid}:{course}")
    await h.press(tg, f"bk:v:{fid}:beginner")
    await h.press(tg, f"bk:s:{fid}:{state}")
    return fid


async def test_full_self_booking_flow(h: Harness, ctx, team):
    await setup(ctx, team)
    await h.send(STU, "/start")
    first = h.tg.texts(STU)[-1]
    assert "Tilni tanlang / Выберите язык" in first and "Lisan Academy" in first
    fid = form_id(h, STU)
    assert [t for t, _ in buttons(h, STU)] == ["🇺🇿 O'zbekcha", "🇷🇺 Русский"]
    await h.press(STU, f"bk:l:{fid}:ru")
    assert "поделитесь номером телефона" in h.tg.texts(STU)[-1]
    await send_contact(h, STU, "+19175551234")
    assert h.tg.texts(STU)[-1] == "На каком курсе хотите учиться?"
    # ilovadagi nomlar, o'sha tartibda (Sprint Speaking botda yo'q)
    assert [t for t, _ in buttons(h, STU)] == ["General English", "English for Truck Drivers",
                                               "English for U.S Citizenship", "English for Nursing"]
    async with ctx.sessionmaker() as s:  # lid jim ochildi: sotuvga hali vazifa/xabar yo'q
        st = await s.scalar(select(User).where(User.tg_id == STU))
        assert st.status == StudentStatus.LEAD and st.lang == "ru"
        assert not await s.scalar(select(Task.id).where(Task.student_id == st.id))
    await h.press(STU, f"bk:c:{fid}:general")
    assert "уровень" in h.tg.texts(STU)[-1]
    # kurslar ro'yxati o'chmaydi — tanlangani ✅; sinov band qilinguncha kursni almashtirsa bo'ladi
    ed = [m for m in h.tg.calls if isinstance(m, EditMessageReplyMarkup)][-1]
    assert [b.text for row in ed.reply_markup.inline_keyboard for b in row] == [
        "✅ General English", "English for Truck Drivers", "English for U.S Citizenship", "English for Nursing"]
    await h.press(STU, f"bk:c:{fid}:truck")
    async with ctx.sessionmaker() as s:
        f = await s.get(TrialForm, fid)
        assert f.course == "truck" and f.step == "level"
    await h.press(STU, f"bk:c:{fid}:general")
    await h.press(STU, f"bk:v:{fid}:beginner")
    assert "штате" in h.tg.texts(STU)[-1]
    labels = [t for t, _ in buttons(h, STU)]
    assert labels[:4] == ["New York", "Pennsylvania", "Ohio", "Florida"] and "Arizona" in labels and labels[-1] == "Другой штат"
    await h.press(STU, f"bk:s:{fid}:NY")
    assert "по времени вашего города" in h.tg.texts(STU)[-1]
    slots = [(t, cb) for t, cb in buttons(h, STU) if cb.startswith("bk:t:")]
    assert 3 <= len(slots) <= 6 and buttons(h, STU)[-1][0] == "Нужно другое время"
    assert all(t.split(", ")[0] in ("Сегодня", "Завтра", "Понедельник", "Вторник", "Среда", "Четверг", "Пятница",
                                    "Суббота", "Воскресенье") for t, _ in slots)

    await h.press(STU, slots[0][1])
    conf = h.tg.texts(STU)[-2]
    assert "вы записаны на пробный урок" in conf and "Malika" in conf and "30 минут" in conf
    conf_msg = [m for m in h.tg.calls if getattr(m, "chat_id", None) == STU and "вы записаны" in (getattr(m, "text", "") or "")][-1]
    assert [(b.text, b.callback_data) for row in conf_msg.reply_markup.inline_keyboard for b in row] == \
        [("🔄 Перенести время", f"bk:r:{fid}")]
    assert "в какой ситуации" in h.tg.texts(STU)[-1]
    now = utcnow()
    async with ctx.sessionmaker() as s:
        st = await s.scalar(select(User).where(User.tg_id == STU))
        les = await s.scalar(select(Lesson).where(Lesson.student_id == st.id))
        general = await s.scalar(select(Course).where(Course.code == "general"))
        assert les.kind == "trial" and les.duration_min == 30 and les.status == "scheduled"
        assert st.status == StudentStatus.TRIAL and st.course_id == general.id and st.state == "NY"
        assert st.tz == "America/New_York" and st.level == "Boshlang'ich" and st.contacted_at and st.reached_at
        assert now + timedelta(hours=3) - timedelta(minutes=1) <= les.starts_at <= now + timedelta(days=3)
        ny = local(les.starts_at, "America/New_York")
        assert 7 * 60 <= ny.hour * 60 + ny.minute <= 21 * 60 + 30
    await h.send(STU, "Нужно для работы водителем и разговора с полицией")
    assert "Передали преподавателю" in h.tg.texts(STU)[-1]
    await h.flush()
    card = next(x for x in h.tg.texts(2004) if "Yangi sinov darsi" in x)
    assert "Toshkent vaqti (o'quvchida:" in card and "Eastern" in card and "Ruscha" in card and "Boshlang'ich" in card
    assert "Zoom" not in card and "+1917" not in card  # o'qituvchiga o'quvchi telefoni berilmaydi
    assert any("водителем" in x for x in h.tg.texts(2004))  # «qaysi vaziyatda» keyin yetkaziladi
    card_msg = next(m for m in h.tg.calls if getattr(m, "chat_id", None) == 2004 and "Yangi sinov darsi" in (getattr(m, "text", "") or ""))
    assert [b.callback_data for row in card_msg.reply_markup.inline_keyboard for b in row] == [f"bkt:ok:{fid}", f"bkt:no:{fid}"]
    assert any("Bot orqali sinov darsi" in x for x in h.tg.texts(2002))  # sotuvchiga ma'lumot
    await h.press(2004, f"bkt:ok:{fid}")
    async with ctx.sessionmaker() as s:
        assert (await s.get(TrialForm, fid)).teacher_ack_at is not None

    # «Перенести время»: eski vaqt bo'shaydi, yangi ro'yxat, o'qituvchiga bekor xabari
    await h.press(STU, f"bk:r:{fid}")
    assert "по времени вашего города" in h.tg.texts(STU)[-1]
    new = [cb for _, cb in buttons(h, STU) if cb.startswith("bk:t:")]
    await h.press(STU, new[-1])
    assert "вы записаны" in h.tg.texts(STU)[-1]  # vaziyat allaqachon yozilgan — qayta so'ralmaydi
    await h.flush()
    assert any("Sinov darsi bekor" in x for x in h.tg.texts(2004))
    async with ctx.sessionmaker() as s:
        rows = list(await s.scalars(select(Lesson).where(Lesson.student_id == st.id).order_by(Lesson.id)))
        assert [r.status for r in rows] == ["cancelled", "scheduled"]
        assert (await s.get(User, st.id)).status == StudentStatus.TRIAL
    # qayta /start — sinov vaqti va «Vaqtni o'zgartirish»
    await h.send(STU, "/start")
    assert any("У вас есть пробный урок" in x for x in h.tg.texts(STU)[-2:])


async def test_taken_slot_other_time_no_slot_other_state(h: Harness, ctx, team):
    await setup(ctx, team)
    fid = await walk_to_slots(h, STU, lang="uz")
    slot = next(cb for _, cb in buttons(h, STU) if cb.startswith("bk:t:"))
    start = datetime.utcfromtimestamp(int(slot.split(":")[3]) * 60)  # noqa: DTZ004
    async with ctx.sessionmaker() as s:  # boshqa o'quvchi shu vaqtni oldinroq oldi
        other = (await people.create_person(s, Role.STUDENT, "Boshqa", None))[0]
        s.add(Lesson(student_id=other.id, teacher_id=team["teacher"], kind="trial", starts_at=start, duration_min=30))
        await s.commit()
    await h.press(STU, slot)
    assert h.tg.texts(STU)[-1].startswith("Bu vaqt band bo'ldi")
    assert slot not in [cb for _, cb in buttons(h, STU)]
    await h.press(STU, f"bk:o:{fid}")  # «Boshqa vaqt kerak»
    assert said(h, STU, "menejerimiz siz bilan bog'lanib")
    async with ctx.sessionmaker() as s:
        st = await s.scalar(select(User).where(User.tg_id == STU))
        task = await s.scalar(select(Task).where(Task.student_id == st.id, Task.kind == "trial_booking"))
        assert task and "Taklif qilingan vaqtlar" in task.body and st.status == StudentStatus.LEAD

    # Nursing bo'yicha o'qituvchi yo'q — «mos vaqt topilmadi», menejerga vazifa
    await walk_to_slots(h, STU2, lang="uz", course="nursing", phone="+13125550000")
    assert said(h, STU2, "Hozircha bo'sh vaqt yo'q")
    async with ctx.sessionmaker() as s:
        st2 = await s.scalar(select(User).where(User.tg_id == STU2))
        task2 = await s.scalar(select(Task).where(Task.student_id == st2.id, Task.kind == "trial_booking"))
        assert task2 and "«English for Nursing» yo'nalishi" in task2.body  # sababi yozilgan


async def test_typed_state(h: Harness, ctx, team):
    await setup(ctx, team)
    fid = await walk_to_slots(h, STU, lang="uz", state="other")
    assert h.tg.texts(STU)[-1] == "Shtatingiz nomini yozing ✍️"
    await h.send(STU, "nyu-york")
    assert "shahringiz vaqti bilan" in h.tg.texts(STU)[-1]
    async with ctx.sessionmaker() as s:
        f = await s.get(TrialForm, fid)
        assert f.state == "NY" and f.tz == "America/New_York"
    # matn yozsa — tugmani eslatadi
    await h.send(STU, "salom")
    assert said(h, STU, "tugmalardan birini tanlang")

    fid2 = await walk_to_slots(h, STU2, lang="uz", state="other", phone="+13125550001")
    await h.send(STU2, "Puerto Riko")
    assert said(h, STU2, "Shtatingizni aniqlay olmadik")
    async with ctx.sessionmaker() as s:
        f2 = await s.get(TrialForm, fid2)
        assert f2.step == "manager" and f2.manager_reason == "other_state"


async def test_reminders_teacher_nudge_and_stalled(ctx, team):
    await setup(ctx, team)
    t0 = utcnow().replace(second=0, microsecond=0)
    starts = t0 + timedelta(hours=30)
    async with ctx.sessionmaker() as s:
        st = (await people.create_person(s, Role.STUDENT, "Ali Valiyev", None, tz="America/Chicago", state="TX"))[0]
        st.tg_id = 8810
        les = Lesson(student_id=st.id, teacher_id=team["teacher"], kind="trial", starts_at=starts, duration_min=30)
        s.add(les)
        await s.flush()
        f = TrialForm(tg_id=8810, user_id=st.id, lang="uz", step="done", course="truck", level="none", state="TX",
                      tz="America/Chicago", lesson_id=les.id, teacher_id=team["teacher"], booked_at=t0,
                      created_at=t0, updated_at=t0)
        s.add(f)
        stalled = (await people.create_person(s, Role.STUDENT, "Yarim Anketa", None))[0]
        s.add(TrialForm(tg_id=8811, user_id=stalled.id, lang="ru", step="level", course="general",
                        created_at=t0 - timedelta(hours=1), updated_at=t0 - timedelta(hours=1)))
        await s.commit()
        fid, lid, sid = f.id, les.id, st.id

    async def tick(at):
        async with ctx.sessionmaker() as s:
            r = await B.tick(s, ctx, at)
            await lessons.send_reminders(s, ctx, at)
            await s.commit()
            return r

    r = await tick(t0 + timedelta(minutes=5))
    assert r["stalled"] == 1 and r["rem24"] == 0
    r = await tick(t0 + timedelta(hours=2, minutes=1))  # o'qituvchi 2 soatda tasdiqlamadi
    assert r["nudge"] == 1
    r = await tick(starts - timedelta(hours=23))  # 24 soatlik eslatma
    assert r["rem24"] == 1
    r = await tick(starts - timedelta(hours=19, minutes=59))  # 3 soatda javob yo'q — qo'ng'iroq vazifasi
    assert r["call"] == 1
    r = await tick(starts - timedelta(minutes=55))  # 1 soat oldin — bitta eslatma (umumiysi takrorlamaydi)
    assert r["rem1"] == 1
    async with ctx.sessionmaker() as s:
        kinds = {t.kind for t in await s.scalars(select(Task).where(Task.student_id.in_((sid, stalled.id))))}
        assert {"trial_teacher", "lead_call", "new_lead"} <= kinds
        msgs = [o.text for o in await s.scalars(select(Outbox).where(Outbox.chat_id == 8810))]
        assert sum("ertaga soat" in m for m in msgs) == 1
        assert sum("1 soatdan keyin" in m for m in msgs) == 1, msgs
        rem24 = next(o for o in await s.scalars(select(Outbox).where(Outbox.chat_id == 8810)) if "ertaga" in o.text)
        assert f"bk:y:{fid}" in str(rem24.markup) and f"bk:r:{fid}" in str(rem24.markup)
        assert (await s.get(TrialForm, fid)).rem1_at and (await s.get(Lesson, lid)).status == "scheduled"


async def test_slot_rules(ctx, team):
    """07–22 o'quvchi vaqti, ≥3 soat, ≤3 kun, tanaffus, kunlik sinov limiti, haftada sinovi kam o'qituvchi."""
    await setup(ctx, team, hours={str(d): "16:00-24:00, 04:00-10:00" for d in range(7)})
    now = datetime(2026, 12, 16, 12, 0)  # chorshanba, 17:00 Toshkent
    async with ctx.sessionmaker() as s:
        t1 = await s.get(User, team["teacher"])
        t2 = await people.create_person(s, Role.TEACHER, "Dilnoza Teacher", None)
        t2 = t2[0]
        fill(t2)
        from lisanbot.services import profile as P

        P.apply(t2, {"hours": {str(d): "16:00-24:00, 04:00-10:00" for d in range(7)}, "lesson_langs": ["uz", "ru"],
                     "directions": ["general"]}, can_docs=True)
        st = (await people.create_person(s, Role.STUDENT, "Lid", None))[0]
        f = TrialForm(tg_id=1, user_id=st.id, lang="ru", step="slots", course="general", state="NY",
                      tz="America/New_York")
        s.add(f)
        await s.flush()
        slots = await B.free_slots(s, f, now)
        assert slots
        for sl in slots:
            ny = local(sl.start, "America/New_York")
            assert 7 * 60 <= ny.hour * 60 + ny.minute <= 21 * 60 + 30
            assert now + timedelta(hours=3) <= sl.start <= now + timedelta(days=3)
            assert sl.start.minute in (0, 30)
        assert {sl.teacher_id for sl in slots} == {t1.id}  # teng bo'lsa — kichik ID (barqaror)
        # t1 da shu hafta 2 ta sinov — endi t2 tanlanadi
        for k in range(2):
            s.add(Lesson(student_id=st.id, teacher_id=t1.id, kind="trial", status="done", duration_min=30,
                         starts_at=datetime(2026, 12, 14, 12 + k, 0)))
        await s.flush()
        assert {sl.teacher_id for sl in await B.free_slots(s, f, now)} == {t2.id}
        # t2 band bo'lsa (dars + 10 daqiqa tanaffus) — o'sha vaqtlarda t1
        busy = slots[0].start
        s.add(Lesson(student_id=st.id, teacher_id=t2.id, kind="regular", duration_min=60, starts_at=busy))
        await s.flush()
        got = {sl.start: sl.teacher_id for sl in await B.free_slots(s, f, now)}
        assert got[busy] == t1.id and got.get(busy + timedelta(minutes=60)) == t1.id  # 60+10 daqiqa ichida
        # kuniga eng ko'p sinov: t1 = 1 va o'sha kuni allaqachon sinovi bor → t1 o'sha kuni yo'q
        P.apply(t1, {"max_trials": 1}, can_docs=True)
        s.add(Lesson(student_id=st.id, teacher_id=t1.id, kind="trial", duration_min=30, starts_at=busy + timedelta(hours=2)))
        await s.flush()
        day = local(busy, "Asia/Tashkent").date()
        assert not any(sl.teacher_id == t1.id and local(sl.start, "Asia/Tashkent").date() == day
                       for sl in await B.free_slots(s, f, now))
        # ko'rsatiladigan tanlov: 3–6 ta, har kundan ko'pi bilan 2 ta
        pick = B.pick_display(await B.free_slots(s, f, now), "America/New_York")
        assert 3 <= len(pick) <= 6
        per_day: dict = {}
        for sl in pick:
            per_day[local(sl.start, "America/New_York").date()] = per_day.get(local(sl.start, "America/New_York").date(), 0) + 1
        assert max(per_day.values()) <= 2
        # Arizona — o'z zonasi (America/Phoenix), yozgi vaqtsiz
        f.state, f.tz = "AZ", "America/Phoenix"
        for sl in await B.free_slots(s, f, now):
            az = local(sl.start, "America/Phoenix")
            assert 7 * 60 <= az.hour * 60 + az.minute <= 21 * 60 + 30
        # majburiy maydon (rasm) bo'sh: siyosat yoqilgan — bu o'qituvchilarga sinov biriktirilmaydi, sababi aniq
        t1.profile = {**(t1.profile or {}), "photo": None}
        t2.profile = {**(t2.profile or {}), "photo": None}
        assert await B.free_slots(s, f, now) == []
        assert "majburiy" in await B.no_slot_reason(s, f)
        # rahbar talabni o'chirsa — yana vaqt chiqadi; ixtiyoriy maydonlar esa hech qachon to'sqinlik qilmaydi
        await set_policy_value(s, "teacher_profile_required", False, None)
        assert await B.free_slots(s, f, now)
        # profilda boshqa yo'nalish belgilangan — zaxirada ham chiqmaydi; sababi menejerga yoziladi
        f.course = "nursing"
        assert await B.free_slots(s, f, now) == []
        assert "yo'nalishi" in await B.no_slot_reason(s, f)
        # yo'nalish belgilanmagan o'qituvchi — hamma yo'nalishga mos (zaxira)
        P.apply(t2, {"directions": []}, can_docs=True)
        assert {sl.teacher_id for sl in await B.free_slots(s, f, now)} == {t2.id}
        P.apply(t2, {"hours": {}}, can_docs=True)
        t2.shift = None
        assert "ish vaqti" in await B.no_slot_reason(s, f)


async def test_ad_link_uses_booking_flow(h: Harness, ctx, team):
    from lisanbot.services import adbot

    from .test_adbot import make_link, visit_of

    await setup(ctx, team)
    lk = await make_link(ctx)
    await h.send(STU, f"/start a_{lk.code}")
    assert "Tilni tanlang" in h.tg.texts(STU)[-1]
    fid = form_id(h, STU)
    await h.press(STU, f"bk:l:{fid}:uz")
    await send_contact(h, STU, "+12145550000")
    await h.press(STU, f"bk:c:{fid}:truck")
    await h.press(STU, f"bk:v:{fid}:none")
    await h.press(STU, f"bk:s:{fid}:TX")
    await h.press(STU, next(cb for _, cb in buttons(h, STU) if cb.startswith("bk:t:")))
    assert said(h, STU, "siz sinov darsiga yozildingiz")
    v = await visit_of(ctx, STU)
    assert v.state == "done" and v.done_at and v.notified_at and v.answers["Kurs"] == "English for Truck Drivers"
    async with ctx.sessionmaker() as s:  # 10 daqiqadan keyin ham reklama oqimi «yangi lid» vazifasini ochmaydi
        await adbot.flush(s, ctx, utcnow() + timedelta(minutes=15))
        await s.commit()
        st = await s.scalar(select(User).where(User.tg_id == STU))
        assert st.source == "Instagram" and st.status == StudentStatus.TRIAL and st.tz == "America/Chicago"
        assert not await s.scalar(select(Task.id).where(Task.student_id == st.id, Task.kind == "new_lead"))


async def test_app_dashboard_and_change_time(h: Harness, ctx, team):
    """Ilova: anketa bo'yicha bosh sahifa, vaqt tanlash/o'zgartirish, band vaqt (409), «Boshqa vaqt kerak»."""
    from . import test_webapp as wa

    client = await wa.TestClient(wa.TestServer(wa.build_app(ctx))).__aenter__()
    try:
        await setup(ctx, team)
        await walk_to_slots(h, STU, lang="uz", course="truck", state="TX")
        code, home = await wa.call(client, STU, "student/home")
        a = home["anketa"]
        assert code == 200 and a["course_code"] == "truck" and a["state"] == "Texas" and a["tz"] == "America/Chicago"
        assert a["trial"] is None and not a["can_change"] and a["lang"] == "uz" and a["step"] == "slots"
        code, sl = await wa.call(client, STU, "student/trial/slots")
        assert code == 200 and 3 <= len(sl["slots"]) <= 6 and sl["tz"] == "America/Chicago"
        code, r = await wa.call(client, STU, "student/trial/book", {"start": sl["slots"][0]["start"]})
        assert code == 200 and r["anketa"]["trial"]["status"] == "scheduled" and r["anketa"]["can_change"]
        assert r["anketa"]["trial"]["teacher"].startswith("Malika") and r["anketa"]["trial"]["minutes"] == 30
        async with ctx.sessionmaker() as s:
            st = await s.scalar(select(User).where(User.tg_id == STU))
            assert st.status == StudentStatus.TRIAL
            assert (await B.form_of_student(s, st.id)).step == "done"  # ilovada «qaysi vaziyatda» so'ralmaydi
        # vaqtni o'zgartirish: eski dars bekor, yangisi band
        _, sl2 = await wa.call(client, STU, "student/trial/slots")
        code, _ = await wa.call(client, STU, "student/trial/book", {"start": sl2["slots"][-1]["start"]})
        assert code == 200
        # qoidaga to'g'ri kelmaydigan (allaqachon «band») vaqt — 409
        soon = (utcnow() + timedelta(hours=1)).replace(microsecond=0).isoformat() + "Z"
        code, r = await wa.call(client, STU, "student/trial/book", {"start": soon})
        assert code == 409 and r["code"] == "taken"
        # «Boshqa vaqt kerak»: vaqt bo'shaydi, menejerga vazifa
        code, r = await wa.call(client, STU, "student/trial/other", {})
        assert code == 200 and r["anketa"]["manager"] and r["anketa"]["trial"] is None
        async with ctx.sessionmaker() as s:
            rows = list(await s.scalars(select(Lesson).where(Lesson.student_id == st.id).order_by(Lesson.id)))
            assert [x.status for x in rows] == ["cancelled", "cancelled"]
            assert (await s.get(User, st.id)).status == StudentStatus.LEAD
            assert await s.scalar(select(Task.id).where(Task.ref == f"bk:{st.id}", Task.kind == "trial_booking"))
        # rahbar/xodim o'quvchi o'rnida vaqt tanlay olmaydi; anketasiz o'quvchida 404
        code, _ = await wa.call(client, 2002, "student/trial/slots")
        assert code in (403, 404)
    finally:
        await client.close()


async def test_known_tg_account_never_duplicated(h: Harness, ctx, team):
    """«users_tg_id_key» xatosi bo'lmasin: Telegram akkaunt bazada bor bo'lsa, raqam yuborilganda ikkinchi profil ochilmaydi."""
    await setup(ctx, team)
    async with ctx.sessionmaker() as s:
        # 1) raqamsiz lid (masalan, Telegram Business chatidan tushgan) botga yozadi
        lead = (await people.create_person(s, Role.STUDENT, "Raqamsiz Lid", None, invite=False, tg_id=STU))[0]
        # 2) o'chirilgan xodim (almashtirilgan rahbar / ketgan o'qituvchi) — Telegram ID bazada qolgan
        ex = (await people.create_person(s, Role.TEACHER, "Sobiq Ustoz", None, invite=False, tg_id=STU2))[0]
        ex.is_active = False
        # 3) eski o'chirilgan o'quvchi akkauntni hali ushlab turibdi
        old = (await people.create_person(s, Role.STUDENT, "Eski Lid", None, invite=False, tg_id=8803))[0]
        old.is_active = False
        await s.commit()
        lead_id, ex_id, old_id = lead.id, ex.id, old.id

    for tg, phone in ((STU, "+19175550101"), (STU2, "+19175550102"), (8803, "+19175550103")):
        await h.send(tg, "/start")
        cbs = [cb for _, cb in buttons(h, tg) if cb.startswith("bk:l:")]
        if cbs:
            await h.press(tg, cbs[0].rsplit(":", 1)[0] + ":uz")
        await send_contact(h, tg, phone)
        assert not any("Xatolik" in x for x in h.tg.texts(tg)), (tg, h.tg.texts(tg))

    async with ctx.sessionmaker() as s:
        rows = list(await s.scalars(select(User).where(User.tg_id.in_((STU, STU2, 8803)))))
        by = {u.tg_id: u for u in rows}
        assert len(rows) == 3
        assert by[STU].id == lead_id and by[STU].phone == "+19175550101"  # o'sha lid, raqami yozildi
        assert by[STU2].id == ex_id and not by[STU2].is_active  # o'chirilgan xodimga lid ochilmadi
        assert by[8803].id != old_id and by[8803].status == StudentStatus.LEAD  # eski lid akkauntni bo'shatdi
        assert (await s.get(User, old_id)).tg_id is None
    assert said(h, STU2, "profil o'chirilgan")


async def test_ad_contact_with_known_tg_account(ctx, team):
    """Reklama oqimi (adbot.contact) ham bazadagi akkauntga ikkinchi profil ochmaydi."""
    from lisanbot.models import BotVisit
    from lisanbot.services import adbot

    async with ctx.sessionmaker() as s:
        lead = (await people.create_person(s, Role.STUDENT, "Raqamsiz Lid", None, invite=False, tg_id=STU))[0]
        ex = (await people.create_person(s, Role.SALES, "Sobiq Sotuvchi", None, invite=False, tg_id=STU2))[0]
        ex.is_active = False
        v1, v2 = BotVisit(state="start", tg_id=STU), BotVisit(state="start", tg_id=STU2)
        s.add_all([v1, v2])
        await s.flush()
        st, how = await adbot.contact(s, ctx, v1, phone="+19175550111", name="X", username=None, lang="uz")
        assert how == "dup" and st.id == lead.id and st.phone == "+19175550111" and v1.student_id == lead.id
        st, how = await adbot.contact(s, ctx, v2, phone="+19175550112", name="Y", username=None, lang="uz")
        assert st is None and how == "inactive"
        await s.commit()
        assert await s.scalar(select(User.id).where(User.phone == "+19175550112")) is None
