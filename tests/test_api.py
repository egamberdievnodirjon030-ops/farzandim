"""API oqimlari: ro'yxatdan o'tish, farzand tanlash, xarita, o'yin, imtihon, obuna to'lovi, admin panel."""
from __future__ import annotations

from datetime import timedelta

from aiohttp import FormData

from sqlalchemy import select

from farzandim.models import Course, User
from farzandim.services import lms as L
from farzandim.services.seed import correct_answer, wrong_answer
from farzandim.timeutil import utcnow

from .conftest import H, api

PARENT = ("900000002", "demo123")
ADMIN = ("900000001", "admin123")
TEACHER = ("900000003", "teacher123")


async def _lesson_tasks(ctx, lid: int) -> dict[int, dict]:
    async with ctx.sessionmaker() as s:
        return {t.id: L.task_dict(t) for t in await L.lesson_tasks(s, lid)}


async def _course(ctx, title: str) -> Course:
    async with ctx.sessionmaker() as s:
        return await s.scalar(select(Course).where(Course.title == title))


async def _new_family(make_client, grade=4, name="Test bola"):
    c = await make_client()
    r = await c.post("/auth/register", json={"name": "Test Ota", "phone": "+998 91 234 56 78",
                                             "password": "parol123", "child_name": name, "grade": grade})
    assert r.status == 200, await r.text()
    child_id = (await r.json())["child_id"]
    await api(c, "POST", "parent/switch", json={"child_id": child_id})
    return c, child_id


async def test_api_requires_header_and_login(make_client):
    c = await make_client()
    r = await c.get("/api/me")
    assert r.status == 401
    await api(c, "GET", "me", status=401)
    r = await c.post("/auth/login", json={"phone": PARENT[0], "password": "xato"})
    assert r.status == 401
    assert (await c.get("/health")).status == 200
    page = await c.get("/")
    assert page.status == 200 and "Farzandim" in await page.text()


async def test_parent_switches_child_and_roles_are_enforced(make_client):
    c = await make_client(*PARENT)
    me = await api(c, "GET", "me")
    assert me["account"]["role"] == "parent" and me["child"] is None
    assert {k["name"] for k in me["children"]} == {"Aziza Karimova", "Bobur Karimov"}
    await api(c, "GET", "home", status=403)  # ota-ona o'zi o'yin o'ynamaydi
    aziza = next(k for k in me["children"] if k["grade"] == 4)
    await api(c, "POST", "parent/switch", json={"child_id": aziza["id"]})
    home = await api(c, "GET", "home")
    assert home["summary"]["xp"] > 0 and home["summary"]["streak"] >= 4
    assert all(card["grade"] in (4, None) for card in home["courses"])
    assert home["continue"] is not None
    await api(c, "GET", "parent/home")  # farzand tanlangan bo'lsa ham ota-ona paneli ochiladi
    await api(c, "GET", "admin/overview", status=403)
    rating = await api(c, "GET", "rating")
    assert rating["rows"][0]["xp"] >= rating["rows"][-1]["xp"]
    assert any(r.get("me") for r in rating["rows"]) or rating["me"]
    # boshqa oilaning farzandi tanlanmaydi
    other = await make_client("900000009", "demo123")
    await api(other, "POST", "parent/switch", json={"child_id": aziza["id"]}, status=404)


async def test_game_flow_hearts_xp_stars_and_unlock(seeded, make_client):
    c, _ = await _new_family(make_client, grade=2)
    course = await _course(seeded, "Matematika · 2-sinf")
    o = await api(c, "GET", f"courses/{course.id}")
    lessons = [x for m in o["modules"] for x in m["lessons"]]
    assert [x["state"] for x in lessons] == ["current", "locked", "locked"]
    await api(c, "GET", f"lessons/{lessons[1]['id']}", status=403)

    first = lessons[0]["id"]
    view = await api(c, "GET", f"lessons/{first}")
    assert view["blocks"][0]["type"] == "video" and view["practice"]["has"]
    read = await api(c, "POST", f"lessons/{first}/read")
    assert read["needs_practice"] and not read["completed"]

    tasks = await _lesson_tasks(seeded, first)
    # 1) 3 ta xato — yuraklar tugaydi, dars tugamaydi
    aid = (await api(c, "POST", f"lessons/{first}/start"))["id"]
    game = await api(c, "GET", f"attempts/{aid}")
    assert game["attempt"]["hearts_left"] == 3
    assert "correct" not in str(game["tasks"][0].get("options", ""))  # javoblar bolaga yuborilmaydi
    out = None
    for t in game["tasks"][:3]:
        out = await api(c, "POST", f"attempts/{aid}/check/{t['id']}", json={"answer": wrong_answer(tasks[t["id"]])})
        assert out["result"]["correct"] is False
    assert out["finished"] and out["summary"]["ended"] == "no_hearts" and out["hearts_left"] == 0
    o = await api(c, "GET", f"courses/{course.id}")
    assert o["modules"][0]["lessons"][0]["state"] == "current"

    # 2) hammasi to'g'ri — 3 yulduz, combo bonus, keyingi dars ochiladi
    aid = (await api(c, "POST", f"lessons/{first}/start", json={"restart": True}))["id"]
    game = await api(c, "GET", f"attempts/{aid}")
    xp = 0
    for t in game["tasks"]:
        out = await api(c, "POST", f"attempts/{aid}/check/{t['id']}", json={"answer": correct_answer(tasks[t["id"]])})
        assert out["result"]["correct"], t["title"]
        xp += out["xp_gain"]
    assert out["combo"] == len(tasks) and xp == 10 * len(tasks) + 5 * (len(tasks) - 2)
    s = out["summary"]
    assert s["stars"] == 3 and s["percent"] == 100 and s["completed"]["now"]
    assert s["xp"] == xp + 15 + 20  # mukammal natija bonusi + dars tugadi
    assert s["next"]["id"] == lessons[1]["id"]
    assert any(b["key"] for b in s["new_badges"])
    # bir savolga ikki marta javob berib bo'lmaydi
    await api(c, "POST", f"attempts/{aid}/check/{game['tasks'][0]['id']}",
              json={"answer": correct_answer(tasks[game["tasks"][0]["id"]])}, status=409)

    o = await api(c, "GET", f"courses/{course.id}")
    assert [x["state"] for x in o["modules"][0]["lessons"]] == ["done", "current", "locked"]

    # 3) takrorlash — yarim XP, bonuslarsiz
    aid = (await api(c, "POST", f"lessons/{first}/start"))["id"]
    game = await api(c, "GET", f"attempts/{aid}")
    t0 = game["tasks"][0]
    out = await api(c, "POST", f"attempts/{aid}/check/{t0['id']}", json={"answer": correct_answer(tasks[t0["id"]])})
    assert out["xp_gain"] == 5


async def test_premium_lock_after_trial(seeded, make_client):
    c, child_id = await _new_family(make_client, grade=2)
    async with seeded.sessionmaker() as s:
        kid = await s.get(User, child_id)
        assert kid.access_until > utcnow()  # sinov muddati
        kid.access_until = utcnow() - timedelta(days=1)
        await s.commit()
    course = await _course(seeded, "Matematika · 2-sinf")
    o = await api(c, "GET", f"courses/{course.id}")
    flags = [x["premium"] for x in o["modules"][0]["lessons"]]
    assert flags == [False, False, True]
    async with seeded.sessionmaker() as s:  # oldingi darslarni tugatilgan deb belgilaymiz
        kid = await s.get(User, child_id)
        for lid in [x["id"] for x in o["modules"][0]["lessons"]][:2]:
            x = await L.get_lesson(s, lid)
            await L.open_lesson(s, "Asia/Tashkent", kid, x)
            p = (await L.progress_map(s, kid.id, course.id))[lid]
            p.read_at = p.completed_at = utcnow()
        await s.commit()
    r = await api(c, "GET", f"lessons/{o['modules'][0]['lessons'][2]['id']}", status=402)
    assert r["code"] == "premium"


async def test_exam_mode(seeded, make_client):
    c, _ = await _new_family(make_client, grade=4)
    course = await _course(seeded, "Prezident maktabiga tayyorgarlik · 4-sinf")
    o = await api(c, "GET", f"courses/{course.id}")
    intro, exam = o["modules"][0]["lessons"]
    assert intro["tasks"] == 0 and exam["mode"] == "exam"
    r = await api(c, "POST", f"lessons/{intro['id']}/read")
    assert r["completed"] and r["xp"] == 20

    aid = (await api(c, "POST", f"lessons/{exam['id']}/start"))["id"]
    game = await api(c, "GET", f"attempts/{aid}")
    assert game["attempt"]["deadline_at"] and game["attempt"]["hearts_left"] is None
    tasks = await _lesson_tasks(seeded, exam["id"])
    for i, t in enumerate(game["tasks"]):
        ans = correct_answer(tasks[t["id"]]) if i < 7 else wrong_answer(tasks[t["id"]])
        await api(c, "POST", f"attempts/{aid}/answer/{t['id']}", json={"answer": ans})
    # imtihonda javobni o'zgartirish mumkin, darhol tekshirish yo'q
    await api(c, "POST", f"attempts/{aid}/check/{game['tasks'][0]['id']}", json={"answer": {"text": "1"}}, status=400)
    s = await api(c, "POST", f"attempts/{aid}/submit")
    assert s["percent"] == 70 and s["passed"] and s["stars"] == 2 and s["xp"] >= 70
    # sertifikat bali faqat mashqli darslardan: kirish (videoli) dars 0% bo'lib pasaytirmaydi
    assert s["certificate"]
    certs = (await api(c, "GET", "profile"))["certificates"]
    assert [x["score"] for x in certs if x["code"] == s["certificate"]] == [70]
    review = await api(c, "GET", f"attempts/{aid}")
    assert review["tasks"][0]["result"]["solution"]
    view = await api(c, "GET", f"lessons/{exam['id']}")
    assert view["practice"]["attempts_left"] == 2


async def test_billing_receipt_and_admin_approval(seeded, make_client):
    parent = await make_client(*PARENT)
    me = await api(parent, "GET", "me")
    bobur = next(k for k in me["children"] if k["grade"] == 2)
    bill = await api(parent, "GET", "parent/billing")
    assert [p["key"] for p in bill["plans"]] == ["m1", "m3", "m9"]

    await api(parent, "POST", "parent/payments", json={"child_id": bobur["id"], "plan": "m3"}, status=400)
    form = FormData()
    form.add_field("file", b"\x89PNG\r\n\x1a\nfake", filename="chek.png", content_type="image/png")
    r = await parent.post("/api/parent/receipt", headers=H, data=form)
    receipt = await r.json()
    assert r.status == 200, receipt
    pay = await api(parent, "POST", "parent/payments",
                    json={"child_id": bobur["id"], "plan": "m3", "receipt_id": receipt["id"]})
    assert pay["payment"]["status"] == "pending" and pay["payment"]["amount"] == 399000
    await api(parent, "POST", "parent/payments",
              json={"child_id": bobur["id"], "plan": "m1", "receipt_id": receipt["id"]}, status=409)

    teacher = await make_client(*TEACHER)
    await api(teacher, "GET", "admin/payments", status=403)
    ov = await api(teacher, "GET", "admin/overview")
    assert "revenue_month" not in ov

    admin = await make_client(*ADMIN)
    pending = await api(admin, "GET", "admin/payments")
    mine = next(p for p in pending["payments"] if p["id"] == pay["payment"]["id"])
    assert mine["receipt"]["url"].startswith("/m/")
    before = utcnow()
    await api(admin, "POST", f"admin/payments/{mine['id']}/approve")
    async with seeded.sessionmaker() as s:
        kid = await s.get(User, bobur["id"])
        assert kid.access_until >= before + timedelta(days=89)
    ov = await api(admin, "GET", "admin/overview")
    assert ov["revenue_month"] >= 399000 and ov["students"] >= 7


async def test_admin_builds_lesson_with_video_and_import(seeded, make_client, tmp_path):
    admin = await make_client(*ADMIN)
    course = (await api(admin, "POST", "admin/courses",
                        json={"title": "Test kurs", "subject": "logic", "grade": 3, "status": "published"}))["course"]
    full = await api(admin, "GET", f"admin/courses/{course['id']}")
    mid = full["modules"][0]["id"]
    lid = (await api(admin, "POST", f"admin/modules/{mid}/lessons", json={"title": "Yangi dars"}))["id"]

    # video 2 bo'lakda yuklanadi
    data = b"\x00\x00\x00\x18ftypmp42" + b"x" * 5000
    uid = "abcdef0123456789"
    for seq, chunk in ((1, data[:3000]), (2, data[3000:])):
        r = await admin.post(f"/api/admin/media/chunk?uid={uid}&seq={seq}", headers=H, data=chunk)
        assert r.status == 200, await r.text()
    r = await admin.post(f"/api/admin/media/chunk?uid={uid}&seq=5", headers=H, data=b"z")
    assert r.status == 409
    media = (await api(admin, "POST", "admin/media",
                       json={"upload": {"uid": uid, "name": "dars.mp4", "mime": "video/mp4"}, "title": "Dars"}))["media"]
    assert media["kind"] == "video" and media["size"] == len(data)
    await api(admin, "POST", f"admin/lessons/{lid}/blocks", json={"type": "video", "data": {"media_id": media["id"]}})

    # video Range bilan beriladi, imzosiz havola ishlamaydi
    r = await admin.get(media["url"], headers={"Range": "bytes=0-99"})
    assert r.status == 206 and len(await r.read()) == 100
    assert (await admin.get(f"/m/{media['id']}?k=buzilgan")).status == 403

    prev = await api(admin, "POST", f"admin/lessons/{lid}/tasks/import",
                     json={"text": "? 2 + 2 = ?\n= 4\n\n? Juftini toping\na = 1\nb = 2", "dry_run": True})
    assert prev["created"] == 0 and [p["type"] for p in prev["preview"]] == ["short", "matching"]
    done = await api(admin, "POST", f"admin/lessons/{lid}/tasks/import", json={"text": "? 2 + 2 = ?\n= 4"})
    assert done["created"] == 1
    bad = await api(admin, "POST", f"admin/lessons/{lid}/tasks/import", json={"text": "? Savol\nnimadir"})
    assert bad["errors"]
    await api(admin, "POST", f"admin/lessons/{lid}", json={"status": "published", "practice": {"hearts": 5}})
    edit = await api(admin, "GET", f"admin/lessons/{lid}")
    assert edit["lesson"]["practice"]["hearts"] == 5 and len(edit["tasks"]) == 1
    assert edit["blocks"][0]["media"]["url"]

    # o'qituvchi kursni o'chira olmaydi, administrator o'chiradi
    teacher = await make_client(*TEACHER)
    await api(teacher, "POST", f"admin/courses/{course['id']}/delete", status=403)
    await api(admin, "POST", f"admin/courses/{course['id']}/delete")


async def test_certificate_after_course(seeded, make_client):
    c, _ = await _new_family(make_client, grade=5)
    course = await _course(seeded, "Ingliz tili · 5-sinf")  # bitta darsli kurs
    o = await api(c, "GET", f"courses/{course.id}")
    lid = o["modules"][0]["lessons"][0]["id"]
    await api(c, "POST", f"lessons/{lid}/read")
    aid = (await api(c, "POST", f"lessons/{lid}/start"))["id"]
    tasks = await _lesson_tasks(seeded, lid)
    for tid in list(tasks):
        out = await api(c, "POST", f"attempts/{aid}/check/{tid}", json={"answer": correct_answer(tasks[tid])})
    code = out["summary"]["certificate"]
    assert code and code.startswith("FZ-")
    page = await c.get(f"/cert/{code}")
    assert page.status == 200 and "Test bola" in await page.text()
    prof = await api(c, "GET", "profile")
    assert prof["certificates"][0]["code"] == code
    assert (await c.get("/cert/FZ-XXXX-0000")).status == 404


async def test_live_lessons_hide_link_until_start(seeded, make_client):
    admin = await make_client(*ADMIN)
    soon = (utcnow() + timedelta(hours=5, minutes=10)).strftime("%Y-%m-%dT%H:%M")  # Toshkent vaqti (+5)
    await api(admin, "POST", "admin/live", json={"title": "Test jonli dars", "grade": 4, "starts_at": soon,
                                                 "url": "https://meet.example.com/abc", "is_free": True})
    parent = await make_client(*PARENT)
    me = await api(parent, "GET", "me")
    aziza = next(k for k in me["children"] if k["grade"] == 4)
    await api(parent, "POST", "parent/switch", json={"child_id": aziza["id"]})
    items = (await api(parent, "GET", "live"))["items"]
    test = next(i for i in items if i["title"] == "Test jonli dars")
    assert test["state"] == "soon" and test["url"] == "https://meet.example.com/abc"
    later = next(i for i in items if i["title"] != "Test jonli dars")
    assert not later.get("url")
