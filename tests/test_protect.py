"""Materiallar himoyasi: o'qituvchi va o'quvchi faqat ko'radi, yuklab olmaydi; ko'rishlar jurnali."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import ContentView, Enrollment, Lesson
from lisanbot.services import protect
from lisanbot.services.core import set_policy_value

from . import test_webapp as wa
from .conftest import OWNER_TG
from .test_material_view import TEACHER, setup, upload
from .test_materials import student_of_teacher
from .test_webapp import call

client = wa.client
STUDENT = 7971
PDF = b"%PDF-1.4\n" + b"p" * 300
DOCX = ("words.docx", b"PK\x03\x04" + b"d" * 300,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


async def _mats(client, tg):
    _, lst = await call(client, tg, "materials")
    return {m["title"]: m for m in lst["materials"]}


async def test_student_view_only_links_and_no_download(client, ctx, team, tmp_path):
    setup(ctx, tmp_path)
    await student_of_teacher(ctx, team, STUDENT)
    pdf = await upload(client, "grammar.pdf", PDF, "application/pdf", "Grammatika")
    await upload(client, *DOCX, "So'zlar")

    st = await _mats(client, STUDENT)
    assert st["Grammatika"]["view_only"] and st["So'zlar"]["view_only"]
    assert st["So'zlar"]["file_url"] is None  # Word brauzerga berilmaydi — botda himoyalangan xabar
    url = st["Grammatika"]["file_url"]
    # ilova ichida (pdf.js / <video>) — ochiladi, faqat «inline»
    r = await client.get(url, headers={"Sec-Fetch-Dest": "empty", "Sec-Fetch-Site": "same-origin"})
    assert r.status == 200 and await r.read() == PDF and r.headers["Content-Disposition"].startswith("inline")
    assert "Sec-Fetch-Dest" in r.headers["Vary"]  # keshdagi nusxa yangi oynada ochilmasin
    # yuklab olish, yangi oynada ochish, boshqa saytga qo'yish — yo'q
    assert (await client.get(url + "&dl=1")).status == 403
    assert (await client.get(url, headers={"Sec-Fetch-Dest": "document"})).status == 403
    assert (await client.get(url, headers={"Sec-Fetch-Site": "cross-site"})).status == 403
    # imzoni o'zgartirib «:v» ni olib tashlab bo'lmaydi
    assert (await client.get(url.replace("%3Av", "").replace(":v", ""))).status == 403
    r = await client.get(f"/app/api/materials/{pdf}/file", headers={"Authorization": "tma " + wa.init_for(STUDENT)})
    assert r.status == 403

    # yuklab olish faqat Rahbarda: muallif o'qituvchi ham o'z faylini faqat ko'radi
    own = await _mats(client, TEACHER)
    assert own["Grammatika"]["view_only"]
    assert (await client.get(own["Grammatika"]["file_url"] + "&dl=1")).status == 403
    boss = await _mats(client, OWNER_TG)
    assert not boss["Grammatika"]["view_only"] and boss["So'zlar"]["file_url"]
    r = await client.get(boss["Grammatika"]["file_url"] + "&dl=1")
    assert r.status == 200 and r.headers["Content-Disposition"].startswith("attachment")

    # me: belgi (ism + ID) faqat himoyalangan rolda
    _, me = await call(client, STUDENT, "me")
    assert me["protect"]["on"] and f"ID {me['user']['id']}" in me["protect"]["mark"]
    _, me = await call(client, OWNER_TG, "me")
    assert me["protect"] is None

    # rahbar himoyani o'chirsa — o'quvchi ham oddiy havola oladi
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "protect_materials", False, None)
        await s.commit()
    st = await _mats(client, STUDENT)
    assert not st["Grammatika"]["view_only"] and st["So'zlar"]["file_url"]
    _, me = await call(client, STUDENT, "me")
    assert me["protect"] is None


async def test_library_file_view_only_for_teacher_but_not_owner_acting(client, ctx, team, tmp_path):
    setup(ctx, tmp_path)
    auth = {"Authorization": "tma " + wa.init_for(OWNER_TG)}
    r = await client.post("/app/api/lms/library/chunk?uid=abcdef654321&seq=1", data=PDF, headers=auth)
    assert r.status == 200
    _, d = await call(client, OWNER_TG, "lms/library", {"upload": {"uid": "abcdef654321", "name": "Kitob.pdf",
                                                                   "mime": "application/pdf"}})
    assert d["item"]["view_only"] is False  # rahbar — himoyasiz
    # o'qituvchi darsdan tashqarida — kutubxona yopiq
    _, lib = await call(client, TEACHER, "lms/library")
    assert lib["items"] == [] and "dars vaqtida" in lib["locked"]
    # darsi boshlanishiga 10 daqiqa qoldi — ochiladi, lekin faqat ko'radi
    sid = await student_of_teacher(ctx, team, STUDENT)
    async with ctx.sessionmaker() as s:
        s.add(Lesson(student_id=sid, teacher_id=team["teacher"], starts_at=utcnow() + timedelta(minutes=10),
                     duration_min=60, status="scheduled"))
        await s.commit()
    _, lib = await call(client, TEACHER, "lms/library")
    item = lib["items"][0]
    assert item["view_only"] is True and not lib.get("locked")
    assert (await client.get(item["file_url"] + "&dl=1")).status == 403
    # rahbar o'qituvchi sifatida kirsa ham — himoyalanmaydi (haqiqiy roli hisoblanadi)
    await call(client, OWNER_TG, "as", {"id": team["teacher"]})
    _, me = await call(client, OWNER_TG, "me")
    assert me["user"]["role"] == "teacher" and me["protect"] is None


async def test_teacher_lesson_only_can_be_switched_off(client, ctx, team, tmp_path):
    setup(ctx, tmp_path)
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "teacher_materials_lesson_only", False, None)
        await s.commit()
    _, lib = await call(client, TEACHER, "lms/library")
    assert not lib.get("locked")


async def test_view_journal_outside_lesson_and_screenshot_attempts(client, ctx, team, tmp_path):
    setup(ctx, tmp_path)
    sid = await student_of_teacher(ctx, team, STUDENT)
    pdf = await upload(client, "grammar.pdf", PDF, "application/pdf", "Grammatika")

    status, _ = await call(client, STUDENT, f"materials/{pdf}")
    assert status == 200
    await call(client, STUDENT, f"materials/{pdf}")  # 10 daqiqa ichida qayta — takror yozilmaydi
    status, ev = await call(client, STUDENT, "protect/event", {"event": "shot", "material_id": pdf})
    assert status == 200 and ev["logged"]
    status, _ = await call(client, STUDENT, "protect/event", {"event": "hack"})
    assert status == 400
    _, ev = await call(client, OWNER_TG, "protect/event", {"event": "shot"})
    assert ev["logged"] is False  # rahbar — jurnalga yozilmaydi

    async with ctx.sessionmaker() as s:
        rows = list(await s.scalars(select(ContentView).order_by(ContentView.id)))
        assert [(r.event, r.material_id, r.in_lesson) for r in rows] == [("view", pdf, False), ("shot", pdf, False)]
        # hozir darsi bor — «darsda» deb belgilanadi
        enr = await s.scalar(select(Enrollment).where(Enrollment.student_id == sid))
        s.add(Lesson(student_id=sid, teacher_id=team["teacher"], enrollment_id=enr.id if enr else None,
                     starts_at=utcnow() - timedelta(minutes=10), duration_min=60, status="scheduled"))
        await s.commit()
        assert await protect.in_lesson(s, sid) and await protect.in_lesson(s, team["teacher"])
        assert not await protect.in_lesson(s, sid, at=utcnow() + timedelta(hours=3))

    # o'qituvchi rahbar jurnalini ko'rolmaydi; rahbar — ko'radi
    status, _ = await call(client, TEACHER, "protect/journal")
    assert status == 403
    status, j = await call(client, OWNER_TG, "protect/journal?days=7")
    assert status == 200 and j["summary"][0]["id"] == sid
    assert j["summary"][0] == {"id": sid, "name": j["summary"][0]["name"], "role": "student",
                               "views": 1, "outside": 1, "shots": 1}
    assert {x["event"] for x in j["items"]} == {"view", "shot"} and j["items"][0]["title"] == "Grammatika"
    _, j = await call(client, OWNER_TG, "protect/journal?only=shot")
    assert [x["event"] for x in j["items"]] == ["shot"]
