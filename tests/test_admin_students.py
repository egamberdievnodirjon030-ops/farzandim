# ruff: noqa: F811 — client — pytest fixture
"""Administrator: o'quvchi/o'qituvchi ma'lumotlarini tahrirlash, o'quvchini qo'lda qo'shish; ro'yxatlar filtri va saralashi."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import (
    Course,
    CrmContact,
    CrmLead,
    CrmStage,
    CrmTask,
    Enrollment,
    Payment,
    Role,
    StudentStatus,
    Task,
    User,
)
from lisanbot.services import billing, people
from lisanbot.services import crm as C
from lisanbot.services import crm_inbox as I

from .test_webapp import call, client  # noqa: F401 — fixture

OWNER_TG, FIN_TG, SALES_TG, ADMIN_TG, TEACHER_TG = 1001, 2001, 2002, 2003, 2004


async def _ids(ctx):
    async with ctx.sessionmaker() as s:
        return {c.code: c.id for c in await s.scalars(select(Course))}


async def test_admin_adds_student_by_hand(ctx, team, client):
    cid = (await _ids(ctx))["speaking"]
    assert (await call(client, ADMIN_TG, "students"))[1]["can_add"] is True
    assert (await call(client, SALES_TG, "students"))[1]["can_add"] is False
    async with ctx.sessionmaker() as s:  # sotuvda ochiq lidi bor odam
        sc = await C.load_schema(s, ctx.tz)
        lead, _ = await I.intake(s, ctx, name="Olim T", phone="+1 917 555 0601", channel="form", sc=sc)
        await s.commit()
        lid = lead.id
    body = {"name": "Olim Toshev", "phone": "+19175550601", "telegram": "@olim_t", "course_id": cid, "level": "A2",
            "teacher_id": team["teacher"], "state": "NY", "schedule": "Du 19:00, Ch 19:00", "amount": "200",
            "paid_at": "2026-12-01", "method": "zelle", "lessons_left": "5", "note": "Eski o'quvchi", "source": "Tavsiya"}
    assert (await call(client, SALES_TG, "students/new", body))[0] == 403
    assert (await call(client, TEACHER_TG, "students/new", body))[0] == 403
    status, r = await call(client, ADMIN_TG, "students/new", {**body, "course_id": None})
    assert status == 400
    status, r = await call(client, ADMIN_TG, "students/new", body)
    assert status == 200 and r["ok"] and r["invite"] and r["lessons_left"] == 5, r
    async with ctx.sessionmaker() as s:
        u = await s.get(User, r["id"])
        assert (u.status, u.source, u.level, u.state, u.tg_username) == (StudentStatus.ACTIVE, "Tavsiya", "A2", "NY", "olim_t")
        enr = await s.scalar(select(Enrollment).where(Enrollment.student_id == u.id))
        assert enr.teacher_id == team["teacher"] and enr.course_id == cid and enr.schedule == "Du 19:00, Ch 19:00"
        assert await billing.balance(s, enr.id) == 5 and (await billing.balances(s, [enr.id])) == {enr.id: 5}
        assert (await s.scalar(select(Payment.audit_note))).startswith("Qo'lda kiritildi")
        t = await s.scalar(select(Task).where(Task.kind == "import_check"))
        assert t.assignee_role == Role.FINANCE and "Olim Toshev" in t.title
        assert (await s.get(CrmLead, lid)).user_id == u.id
        await I.job(s, ctx)
        await s.commit()
        assert (await s.get(CrmStage, (await s.get(CrmLead, lid)).stage_id)).kind == C.WON
        sc = await C.load_schema(s, ctx.tz)  # o'quvchilar voronkasida ham kartasi bor
        assert await s.scalar(select(CrmLead.id).where(CrmLead.user_id == u.id, CrmLead.pipeline_id == sc.coded(C.STUDENTS).id))
    # takror: raqami bazada bor — ochilmaydi; faqat ismi bir xil — so'raladi
    status, d = await call(client, ADMIN_TG, "students/new", {**body, "name": "Boshqa", "force": True})
    assert d["ok"] is False and d["same"] == "phone" and d["duplicate"]["id"] == r["id"]
    status, d = await call(client, ADMIN_TG, "students/new", {"name": "Toshev Olim", "course_id": cid})
    assert d["ok"] is False and d["same"] == "name"
    status, d = await call(client, ADMIN_TG, "students/new", {"name": "Toshev Olim", "course_id": cid, "force": True})
    assert status == 200 and d["ok"], d
    status, d = await call(client, ADMIN_TG, "students/new", {"name": "Xato", "course_id": cid, "schedule": "Dushanba"})
    assert status == 400


async def test_admin_edits_student_and_teacher(ctx, team, client):
    ids = await _ids(ctx)
    r = (await call(client, ADMIN_TG, "students/new", {"name": "Eski Ism", "phone": "+19175550602", "course_id": ids["speaking"]}))[1]
    status, p = await call(client, ADMIN_TG, f"people/{r['id']}")
    assert "edit" in p["actions"] and p["form"]["full"] and p["form"]["states"]["TX"] and p["lang"] == "uz"
    status, d = await call(client, ADMIN_TG, f"people/{r['id']}/edit", {
        "full_name": "Yangi Ism", "phone": "+19175550603", "username": "@yangi", "course_id": ids["nursing"], "level": "B1",
        "state": "tx", "tz": "America/Chicago", "lang": "ru", "goal": "Ish", "profession": "Haydovchi", "source": "YouTube", "note": "n"})
    assert status == 200 and d["message"].startswith("Saqlandi"), d
    async with ctx.sessionmaker() as s:
        u = await s.get(User, r["id"])
        assert (u.full_name, u.phone, u.tg_username, u.level, u.state, u.tz, u.lang, u.goal, u.profession, u.source, u.note) == (
            "Yangi Ism", "+19175550603", "yangi", "B1", "TX", "America/Chicago", "ru", "Ish", "Haydovchi", "YouTube", "n")
        enr = await s.scalar(select(Enrollment).where(Enrollment.student_id == u.id))
        assert u.course_id == enr.course_id == ids["nursing"] and enr.tz == "America/Chicago"
        c = await s.scalar(select(CrmContact).where(CrmContact.user_id == u.id))
        assert (c.name, c.phones, c.telegram) == ("Yangi Ism", ["+19175550603"], "@yangi")  # CRM kontakti ham yangilandi
        assert await s.scalar(select(CrmLead.name).where(CrmLead.user_id == u.id)) == "Yangi Ism"
    other = (await call(client, ADMIN_TG, "students/new", {"name": "Ikkinchi", "phone": "+19175550604", "course_id": ids["speaking"]}))[1]
    status, d = await call(client, ADMIN_TG, f"people/{other['id']}/edit", {"phone": "917 555 0603"})
    assert status == 400 and "Yangi Ism" in d["error"]["message"] if isinstance(d.get("error"), dict) else status == 400
    assert (await call(client, ADMIN_TG, f"people/{other['id']}/edit", {"state": "ZZ"}))[0] == 400
    # o'qituvchi: ismi/telefoni va profil maydonlari — ruxsat bor; boshqa xodimlar — yo'q
    status, d = await call(client, ADMIN_TG, f"people/{team['teacher']}/edit", {"full_name": "Ustoz Yangi", "phone": "+998901234567"})
    assert status == 200
    status, d = await call(client, ADMIN_TG, f"staff/{team['teacher']}/profile")
    assert status == 200 and d["can_edit"] is True
    assert (await call(client, ADMIN_TG, f"people/{team['sales']}/edit", {"full_name": "X Y"}))[0] == 403


async def test_students_list_gone_and_fields(ctx, team, client):
    async with ctx.sessionmaker() as s:
        for i, st in enumerate((StudentStatus.LEAD, StudentStatus.LOST, StudentStatus.ENDED)):
            await people.create_person(s, Role.STUDENT, f"O'quvchi {i}", None, invite=False, status=st, sales_id=team["sales"])
        await s.commit()
    d = (await call(client, ADMIN_TG, "students"))[1]
    assert [x["name"] for x in d["students"]] == ["O'quvchi 0"] and d["gone"] == 2
    assert d["students"][0]["sales"] and d["students"][0]["created_at"] and d["students"][0]["balance"] is None
    assert len((await call(client, ADMIN_TG, "students?gone=1"))[1]["students"]) == 2


async def test_board_filters_and_sort(ctx, team, client):
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        now = utcnow()
        for name, ch, price, age, due in (("Bobur", "ig", 100, 40, None), ("Aziza", "call", 300, 3, now - timedelta(hours=2)),
                                          ("Vali", "tg", 200, 0, now + timedelta(days=5))):
            lead, _ = await I.intake(s, ctx, name=name, channel=ch, tg_id=9000 + price, sc=sc)
            await C.accept(s, sc, None, lead, sc.stage_by_code(lead.pipeline_id, "new").id)
            lead.price, lead.created_at, lead.unread = price, now - timedelta(days=age), int(ch == "tg")
            for t in await s.scalars(select(CrmTask).where(CrmTask.lead_id == lead.id)):
                await s.delete(t)
            if due:
                s.add(CrmTask(lead_id=lead.id, text="t", type="call", due_at=due))
        await s.commit()

    async def names(qs):
        d = (await call(client, OWNER_TG, "crm/board?" + qs))[1]
        return [x["name"] for c in d["columns"] for x in c["leads"]]

    assert await names("sort=name") == ["Aziza", "Bobur", "Vali"]
    assert await names("sort=price") == ["Aziza", "Vali", "Bobur"]
    assert await names("sort=new") == ["Vali", "Aziza", "Bobur"]
    assert await names("sort=old") == ["Bobur", "Aziza", "Vali"]
    assert await names("sort=task") == ["Aziza", "Vali", "Bobur"]
    assert await names("channel=call") == ["Aziza"] and await names("unread=1") == ["Vali"]
    assert await names("task=late") == ["Aziza"] and await names("task=none") == ["Bobur"]
    assert await names("days=7&sort=name") == ["Aziza", "Vali"]
    d = (await call(client, OWNER_TG, "crm/board"))[1]
    assert {c["id"] for c in d["channels"]} == {"ig", "call", "tg"}


async def test_contacts_and_report_filters(ctx, team, client):
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        await C.upsert_contact(s, name="Zafar", phone="+19175550701")
        a, _ = await I.intake(s, ctx, name="Anvar", phone="+19175550702", source="Instagram", channel="form", sc=sc,
                              responsible_id=team["sales"])
        await I.intake(s, ctx, name="Botir", telegram="@botir", source="TikTok", channel="form", sc=sc)
        await s.commit()
        src = str((a.fields or {})[str(sc.f("source").id)])

    async def names(qs):
        return [x["name"] for x in (await call(client, OWNER_TG, "crm/contacts?" + qs))[1]["items"]]

    assert await names("sort=name") == ["Anvar", "Botir", "Zafar"]
    assert await names("has=nolead") == ["Zafar"] and await names("has=tg") == ["Botir"]
    assert (await names("sort=leads"))[-1] == "Zafar" and await names("has=nophone") == ["Botir"]
    rep = lambda qs: call(client, OWNER_TG, "crm/report?" + qs)
    assert (await rep(""))[1]["kpi"]["leads"] == 2
    assert (await rep(f"responsible={team['sales']}"))[1]["kpi"]["leads"] == 1
    d = (await rep("responsible=0"))[1]
    assert d["kpi"]["leads"] == 1 and d["opts"]["managers"] and d["opts"]["sources"]
    assert (await rep(f"source={src}"))[1]["kpi"]["leads"] == 1


async def test_marketing_filters(ctx, team, client):
    async with ctx.sessionmaker() as s:
        await people.create_person(s, Role.STUDENT, "Bir", None, invite=False, source="Instagram", sales_id=team["sales"])
        await people.create_person(s, Role.STUDENT, "Ikki", None, invite=False, source="TikTok")
        await s.commit()
        await I.job(s, ctx)
        await s.commit()
    d = (await call(client, OWNER_TG, "marketing?period=30d"))[1]
    assert d["total"]["leads"] == 2 and not d["narrowed"] and d["bot"] is not None
    assert {m["id"] for m in d["opts"]["managers"]} == {team["sales"], 0} and d["opts"]["vias"] == ["Platforma"]
    d = (await call(client, OWNER_TG, f"marketing?period=30d&manager={team['sales']}"))[1]
    assert d["total"]["leads"] == 1 and d["by"]["source"][0]["key"] == "Instagram" and d["spend"] is None and d["bot"] is None
    assert (await call(client, OWNER_TG, "marketing?period=30d&manager=0"))[1]["by"]["source"][0]["key"] == "TikTok"
    assert (await call(client, OWNER_TG, "marketing?period=30d&campaign=yoq"))[1]["total"]["leads"] == 0
