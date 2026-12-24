# ruff: noqa: F811 — client — pytest fixture
"""Barcha lidlar avval «Saralanmagan»da: ilovadagi kurs so'rovi, platforma, qo'lda, IP telefoniya."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.main import seed
from lisanbot.models import (
    Course,
    CrmLead,
    CrmMessage,
    CrmNote,
    CrmPipeline,
    CrmStage,
    Lesson,
    PhoneCall,
    Role,
    Setting,
    StudentStatus,
    Task,
    Ticket,
    TrialForm,
    User,
)
from lisanbot.services import booking as B
from lisanbot.services import crm as C
from lisanbot.services import crm_inbox as I
from lisanbot.services import people, sales, student_ops

from .test_booking import setup as booking_setup
from .test_webapp import call, client  # noqa: F401 — fixture

SALES_TG, ADMIN_TG = 2002, 2003


class Bot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))
        return SimpleNamespace(message_id=700 + len(self.sent))


async def _student(ctx, tg=7001, status=StudentStatus.LEAD, phone="+19175550301", **kw):
    async with ctx.sessionmaker() as s:
        u, _ = await people.create_person(s, Role.STUDENT, kw.pop("name", "Laylo Test"), None, invite=False, phone=phone,
                                          tg_id=tg, status=status, consent_at=utcnow(), **kw)
        await s.commit()
        return u.id


async def _course_id(ctx, code="speaking"):
    async with ctx.sessionmaker() as s:
        return await s.scalar(select(Course.id).where(Course.code == code))


async def test_course_button_makes_unsorted_lead_with_bot_chat(ctx, team, client):
    ctx.bot = Bot()
    uid, cid = await _student(ctx), await _course_id(ctx)
    status, r = await call(client, 7001, f"catalog/{cid}/ask", {"text": "«Sprint Speaking» kursi haqida batafsil bilmoqchiman"})
    assert status == 200 and r["ok"], r
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(Ticket.id))) == 0  # yordam murojaati emas
        sc = await C.load_schema(s, ctx.tz)
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == uid))
        assert sc.stages[lead.stage_id].kind == C.UNSORTED and lead.channel == "bot" and lead.unread == 1
        assert C.text_of(sc, lead, "course") == "Sprint Speaking"
        lid = lead.id
        await I.job(s, ctx)  # fon ishi shu odamga ikkinchi lid ochmaydi
        await s.commit()
        assert await s.scalar(select(func.count(CrmLead.id)).where(CrmLead.user_id == uid)) == 1
    # yana so'rasa — o'sha lidga qo'shiladi
    assert (await call(client, 7001, f"catalog/{cid}/ask", {"text": "Narxi qancha?"}))[0] == 200
    status, d = await call(client, SALES_TG, f"crm/leads/{lid}")
    assert [m["text"] for m in d["messages"]] == ["«Sprint Speaking» kursi haqida batafsil bilmoqchiman", "Narxi qancha?"]
    assert d["reply"] == {"can": True, "channel": "bot", "why": None} and d["status"]["kind"] == "unsorted"
    # menejer paneldan javob yozadi — odamga bot orqali boradi, uning javobi yana kartaga tushadi
    status, r = await call(client, SALES_TG, f"crm/leads/{lid}/send", {"text": "Salom! <b>1200$</b>"})
    assert status == 200 and r["ok"], r
    assert ctx.bot.sent[-1][0] == 7001 and "&lt;b&gt;1200$" in ctx.bot.sent[-1][1]
    async with ctx.sessionmaker() as s:
        u = await s.get(User, uid)
        assert (await I.bot_chat_reply(s, ctx, u, "Rahmat, o'ylab ko'raman", 55, reply_to=701)).id == lid
        assert await I.bot_chat_reply(s, ctx, u, "Boshqa xabarga javob", 56, reply_to=9999) is None
        await s.commit()
        assert (await s.scalar(select(CrmMessage.text).order_by(CrmMessage.id.desc()).limit(1))) == "Rahmat, o'ylab ko'raman"
    # qabul qilish: Telegram ustuni, mas'ul — qabul qilgan sotuvchi, platformada ham «olingan»
    assert (await call(client, SALES_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"]
    async with ctx.sessionmaker() as s:
        lead, u = await s.get(CrmLead, lid), await s.get(User, uid)
        assert (await s.get(CrmStage, lead.stage_id)).code == "telegram" and lead.responsible_id == team["sales"]
        assert u.sales_id == team["sales"] and u.claimed_at is not None
    # xodim bu tugmani bosa olmaydi
    assert (await call(client, SALES_TG, f"catalog/{cid}/ask", {"text": "x"}))[0] == 403


async def test_studying_student_asking_other_course_is_a_new_lead(ctx, team, client):
    uid = await _student(ctx, status=StudentStatus.ACTIVE)
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)
        await s.commit()
    assert (await call(client, 7001, f"catalog/{await _course_id(ctx, 'nursing')}/ask", {"text": "Nursing haqida"}))[0] == 200
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == uid, CrmLead.pipeline_id == sc.main().id))
        assert sc.stages[lead.stage_id].kind == C.UNSORTED
        u = await s.get(User, uid)
        u.status = StudentStatus.FROZEN
        await s.flush()
        await I.mirror_status(s, ctx, sc)
        u.status = StudentStatus.ACTIVE  # eski kursidagi holat yangi savdoni «To'lov qildi» qilib yubormaydi
        await s.flush()
        await I.mirror_status(s, ctx, sc)
        assert sc.stages[lead.stage_id].kind == C.UNSORTED


async def test_old_course_tickets_become_leads_once(ctx, team):
    ctx.bot = Bot()
    a = await _student(ctx)
    b = await _student(ctx, tg=7002, phone="+19175550302", name="Ikkinchi")
    async with ctx.sessionmaker() as s:
        t1 = await student_ops.open_or_append_ticket(s, ctx, await s.get(User, a), "«Sprint Speaking» kursi haqida batafsil bilmoqchiman")
        t2 = await student_ops.open_or_append_ticket(s, ctx, await s.get(User, b), "«Sprint Speaking» kursi haqida batafsil bilmoqchiman")
        await student_ops.open_or_append_ticket(s, ctx, await s.get(User, b), "Ilovam ochilmayapti")
        await s.commit()
        await I.job(s, ctx)
        await s.commit()
        t1, t2 = await s.get(Ticket, t1.id), await s.get(Ticket, t2.id)
        assert (t1.status, t2.status) == ("closed", "open")  # boshqa savoli bor murojaat joyida qoladi
        assert (await s.scalar(select(Task).where(Task.ref == f"ticket:{t1.id}"))).status == "done"
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == a))
        assert lead.unread == 1 and (await s.get(CrmStage, lead.stage_id)).kind == C.UNSORTED
        t3 = await student_ops.open_or_append_ticket(s, ctx, await s.get(User, a), "«Sprint Speaking» kursi haqida batafsil bilmoqchiman")
        await I.job(s, ctx)
        assert t3.status == "open"  # faqat bir marta


async def test_self_booked_trial_waits_for_acceptance(ctx, team, client):
    uid = await _student(ctx, source="Instagram")
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)
        (await s.get(User, uid)).status = StudentStatus.TRIAL  # o'zi botda sinov vaqtini tanladi
        await s.commit()
        await I.job(s, ctx)
        await s.commit()
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == uid))
        assert (await s.get(CrmStage, lead.stage_id)).kind == C.UNSORTED
        assert "Platformada: sinov darsi belgilandi" in list(await s.scalars(select(CrmNote.text)))
        lid = lead.id
    assert (await call(client, ADMIN_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"]
    async with ctx.sessionmaker() as s:
        lead = await s.get(CrmLead, lid)
        assert (await s.get(CrmStage, lead.stage_id)).code == "trial_set"  # holatiga mos ustunga


async def test_claim_on_platform_takes_lead_out_of_unsorted(ctx, team):
    uid = await _student(ctx, source="Instagram")
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)
        await s.commit()
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == uid))
        lead.created_at = utcnow() - timedelta(minutes=5)
        await sales.claim(s, ctx, await s.get(User, team["sales"]), await s.get(User, uid))
        await s.commit()
        await I.job(s, ctx)
        await s.commit()
        assert (await s.get(CrmStage, lead.stage_id)).code == "instagram" and lead.responsible_id == team["sales"]


async def test_manual_lead_defaults_to_unsorted(ctx, team, client):
    status, r = await call(client, SALES_TG, "crm/leads", {"name": "Qo'lda", "phone": "+19175550310"})
    assert status == 200 and r["ok"], r
    status, d = await call(client, SALES_TG, f"crm/leads/{r['id']}")
    assert d["status"]["kind"] == "unsorted" and d["responsible_user_id"] == team["sales"]
    status, b = await call(client, SALES_TG, "crm/board")
    new = next(c["id"] for c in b["columns"] if c["code"] == "new")
    status, r = await call(client, SALES_TG, "crm/leads", {"name": "Tanlab", "phone": "+19175550311", "status_id": new})
    assert (await call(client, SALES_TG, f"crm/leads/{r['id']}"))[1]["status"]["code"] == "new"
    tp = next(p["id"] for p in (await call(client, ADMIN_TG, "crm/board"))[1]["pipelines"] if p["code"] == "teachers")
    status, r = await call(client, ADMIN_TG, "crm/leads", {"name": "Nomzod", "phone": "+19175550312", "pipeline_id": tp})
    assert (await call(client, ADMIN_TG, f"crm/leads/{r['id']}"))[1]["status"]["code"] == "t_new"


async def test_ip_calls_go_to_unsorted_then_own_column(ctx, team, client):
    async with ctx.sessionmaker() as s:
        s.add(PhoneCall(quo_id="AC0", direction="incoming", client_number="+19175550000"))
        (await s.get(User, team["teacher"])).phone = "+998901112233"
        await s.commit()
        await I.job(s, ctx)
        sc = await C.load_schema(s, ctx.tz)
        old, _ = await I.intake(s, ctx, name="Rad etilgan", phone="+19175550405", channel="form", sc=sc)
        await C.decline(s, sc, await s.get(User, team["sales"]), old)
        base = {"started_at": utcnow(), "completed_at": utcnow()}
        s.add_all([
            PhoneCall(quo_id="rc:1", direction="incoming", client_number="+19175550401", status="missed", **base),
            PhoneCall(quo_id="rc:2", direction="incoming", client_number="+19175550402", status="completed", duration_s=60,
                      staff_id=team["sales"], **base),
            PhoneCall(quo_id="rc:3", direction="outgoing", client_number="+19175550403", status="completed", duration_s=80,
                      staff_id=team["sales"], **base),
            PhoneCall(quo_id="rc:4", direction="outgoing", client_number="+19175550404", status="no-answer", **base),
            PhoneCall(quo_id="rc:5", direction="incoming", client_number="+19175550405", status="missed", **base),
            PhoneCall(quo_id="rc:6", direction="incoming", client_number="+998 90 111 22 33", status="completed", duration_s=30, **base)])
        await s.commit()
        await I.job(s, ctx)
        await s.commit()
        got = {x.name: x for x in await s.scalars(select(CrmLead).where(CrmLead.channel == "call"))}
        assert set(got) == {"+19175550401", "+19175550402", "+19175550403", "Rad etilgan"}  # javobsiz chiquvchi va xodim — yo'q
        assert {sc.stages[x.stage_id].kind for x in got.values()} == {C.UNSORTED}
        assert got["+19175550401"].responsible_id is None
        assert got["+19175550402"].responsible_id == got["+19175550403"].responsible_id == team["sales"]
        lid = got["+19175550401"].id
    assert (await call(client, SALES_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"]
    b = (await call(client, SALES_TG, "crm/board"))[1]
    names = [c["name"] for c in b["columns"]]
    assert names[:5] == ["Saralanmagan", "Instagram", "Telegram", "IP telefoniya", "Yangi lead"]
    assert [x["id"] for x in b["columns"][3]["leads"]] == [lid]


async def test_call_column_added_once_to_old_base(ctx):
    """Eski baza: ishga tushganda ustun va maxsus voronkalar qo'shiladi va saqlanadi; o'chirilsa — qaytmaydi."""
    async with ctx.sessionmaker() as s:
        for st in await s.scalars(select(CrmStage).where(CrmStage.code == "call")):
            await s.delete(st)
        await s.delete(await s.get(Setting, C.CALL_STAGE_KEY))
        await s.commit()
    await seed(ctx)
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        for p in sc.sales():
            codes = [x.code for x in sc.stages_of(p.id)]
            assert codes[1:5] == ["instagram", "telegram", "call", "new"] and codes[-2:] == ["won", "lost"]
            assert len({x.sort for x in sc.stages_of(p.id)}) == len(codes)
        assert not any(x.code == "call" for p in sc.pipelines if p.code for x in sc.stages_of(p.id))
        sc.stage_by_code(sc.main().id, "call").archived = True
        await s.commit()
    await seed(ctx)
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        assert sc.stage_by_code(sc.main().id, "call") is None
        assert C.stage_for_source(sc, sc.main().id, "Qo'ng'iroq", "call").code == "new"  # ustun yo'q — «Yangi lead»


async def test_seed_saves_extra_pipelines_on_old_base(ctx):
    async with ctx.sessionmaker() as s:
        for p in list(await s.scalars(select(CrmPipeline).where(CrmPipeline.code.is_not(None)))):
            for x in await s.scalars(select(CrmStage).where(CrmStage.pipeline_id == p.id)):
                await s.delete(x)
            await s.flush()
            await s.delete(p)
        await s.commit()
    await seed(ctx)
    async with ctx.sessionmaker() as s:
        assert set(await s.scalars(select(CrmPipeline.code).where(CrmPipeline.code.is_not(None)))) == {C.STUDENTS, C.TEACHERS}


# ================================================================ botda kurs tanlab, sinovga o'zi yozilgan odam
async def _book(ctx, uid, days=2):
    """Bot anketasi oxirigacha: kurs, daraja, shtat tanlandi va bo'sh vaqt band qilindi (haqiqiy ``booking.book``)."""
    async with ctx.sessionmaker() as s:
        f = await s.scalar(select(TrialForm).where(TrialForm.user_id == uid))
        if f is None:
            f = TrialForm(tg_id=7001, user_id=uid, lang="uz", course="general", level="beginner", state="NY", tz="America/New_York", step="slots")
            s.add(f)
            await s.flush()
        slots = await B.free_slots(s, f, utcnow())
        assert slots and await B.book(s, ctx, f, slots[-1 if f.lesson_id else 0].start)
        await s.commit()


async def _job(ctx):
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)
        await s.commit()


async def _stage(ctx, lid):
    async with ctx.sessionmaker() as s:
        st = await s.get(CrmStage, (await s.get(CrmLead, lid)).stage_id)
        return st.code or st.kind


async def test_course_chosen_in_bot_stays_unsorted_until_accepted(ctx, team, client):
    await booking_setup(ctx, team)
    uid = await _student(ctx, source="Telegram")
    await _job(ctx)  # raqam berishi bilan lid ochildi
    async with ctx.sessionmaker() as s:
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == uid))
        lead.created_at = lead.stage_at = utcnow() - timedelta(minutes=5)
        lid = lead.id
        await s.commit()
    await _book(ctx, uid)
    await _job(ctx)
    await _job(ctx)
    assert await _stage(ctx, lid) == C.UNSORTED

    async def badge() -> list[str]:  # sinov sanasi doskadagi kartada ko'rinadi
        b = (await call(client, SALES_TG, "crm/board"))[1]
        return [x for c in b["columns"] if c["kind"] == "unsorted" for y in c["leads"] if y["id"] == lid for x in y["badges"] if "Sinov" in x]

    first = await badge()
    assert len(first) == 1
    async with ctx.sessionmaker() as s:
        u = await s.get(User, uid)
        assert u.status == StudentStatus.TRIAL and u.claimed_at is None and u.sales_id is None  # hech bir xodim olmagan
    await _book(ctx, uid)  # vaqtni o'zgartirsa ham
    await _job(ctx)
    assert await _stage(ctx, lid) == C.UNSORTED and len(await badge()) == 1 and await badge() != first
    async with ctx.sessionmaker() as s:  # bekor bo'lsa — sana ham o'chadi
        les = await s.scalar(select(Lesson).where(Lesson.student_id == uid, Lesson.status == "scheduled"))
        les.status = "cancelled"
        await I.sync_trial_dates(s, await C.load_schema(s, ctx.tz))
        assert C.get_val(await C.load_schema(s, ctx.tz), await s.get(CrmLead, lid), "trial_date") is None
        await s.rollback()
    assert (await call(client, SALES_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"]
    assert await _stage(ctx, lid) == "trial_set"  # qabul qilingach — o'z ustuniga
    async with ctx.sessionmaker() as s:
        assert (await s.get(User, uid)).sales_id == team["sales"]


async def test_course_button_returns_working_lead_to_unsorted(ctx, team, client):
    """Lidi allaqachon boshqa ustunda (sinov belgilangan) odam ilovada kurs tanlasa — o'sha lid «Saralanmagan»ga qaytadi."""
    ctx.bot = Bot()
    uid, cid = await _student(ctx, source="Telegram"), await _course_id(ctx)
    ask = lambda: call(client, 7001, f"catalog/{cid}/ask", {"text": "Bu kurs haqida batafsil bilmoqchiman"})
    await _job(ctx)
    async with ctx.sessionmaker() as s:
        lid = await s.scalar(select(CrmLead.id).where(CrmLead.user_id == uid))
        (await s.get(User, uid)).status = StudentStatus.TRIAL
        await s.commit()
    assert (await call(client, SALES_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"]
    await _job(ctx)
    assert await _stage(ctx, lid) == "trial_set"
    assert (await ask())[0] == 200 and await _stage(ctx, lid) == C.UNSORTED
    await _job(ctx)  # xodim avval olgan bo'lsa ham fon ishi uni saralanmagandan o'zi chiqarib yubormaydi
    assert await _stage(ctx, lid) == C.UNSORTED
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(CrmLead.id)).where(CrmLead.user_id == uid)) == 1
        assert (await s.get(CrmLead, lid)).responsible_id == team["sales"]  # menejeri o'zgarmaydi
    assert (await call(client, SALES_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"] and await _stage(ctx, lid) == "trial_set"
    # menejer oldinroq ustunga surib qo'ygan bo'lsa — qabul qilingach o'sha joyiga qaytadi
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        lead = await s.get(CrmLead, lid)
        await C.move(s, sc, None, lead, lead.pipeline_id, sc.stage_by_code(lead.pipeline_id, "wait_pay").id, system=True)
        await s.commit()
    assert (await ask())[0] == 200 and await _stage(ctx, lid) == C.UNSORTED
    assert (await call(client, SALES_TG, f"crm/leads/{lid}/accept", {}))[1]["ok"] and await _stage(ctx, lid) == "wait_pay"


async def test_untouched_self_booked_leads_come_back_once(ctx, team, client):
    await booking_setup(ctx, team)
    ids = {}
    for i, name in enumerate(("Tegilmagan", "Izohli", "Mas'uli bor", "Xodim yozgan")):
        uid = await _student(ctx, tg=7100 + i, phone=f"+1917555050{i}", name=name, source="Telegram")
        ids[name] = uid
        async with ctx.sessionmaker() as s:
            sc = await C.load_schema(s, ctx.tz)
            u = await s.get(User, uid)
            u.status, u.claimed_at = StudentStatus.TRIAL, utcnow()
            if name != "Xodim yozgan":  # sinovga o'zi yozilgan
                les = Lesson(student_id=uid, teacher_id=team["teacher"], kind="trial", starts_at=utcnow() + timedelta(days=1))
                s.add(les)
                await s.flush()
                s.add(TrialForm(tg_id=7100 + i, user_id=uid, lesson_id=les.id, booked_at=utcnow(), step="done"))
            lead, _ = await I.intake(s, ctx, name=name, phone=u.phone, user=u, sc=sc)
            lead.platform_status = u.status
            await C.move(s, sc, None, lead, lead.pipeline_id, sc.stage_by_code(lead.pipeline_id, "trial_set").id, system=True, reason="xodim oldi")
            if name == "Izohli":
                await C.add_note(s, await s.get(User, team["sales"]), lead, "Gaplashdim")
            if name == "Mas'uli bor":
                lead.responsible_id = team["sales"]
            await s.commit()
    kinds = lambda: _stages(ctx)
    await _job(ctx)
    await _job(ctx)
    assert await kinds() == {"Tegilmagan": C.UNSORTED, "Izohli": "trial_set", "Mas'uli bor": "trial_set", "Xodim yozgan": "trial_set"}
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        lead = await s.scalar(select(CrmLead).where(CrmLead.name == "Tegilmagan"))
        await C.move(s, sc, None, lead, lead.pipeline_id, sc.stage_by_code(lead.pipeline_id, "trial_set").id, system=True)
        await s.commit()
    await _job(ctx)
    assert (await kinds())["Tegilmagan"] == "trial_set"  # faqat bir marta


async def _stages(ctx) -> dict[str, str]:
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        return {x.name: sc.stages[x.stage_id].code or sc.stages[x.stage_id].kind for x in await s.scalars(select(CrmLead))}
