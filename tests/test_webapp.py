"""Mini App: initData imzosi, API oqimlari va ruxsatlar."""
from __future__ import annotations

import json
import time
from datetime import timedelta

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.domain.timeutil import local, utcnow
from lisanbot.models import Course, Enrollment, Lesson, Payment, RescheduleRequest, Role, StudentStatus, Task, User
from lisanbot.services import lessons, payments, people
from lisanbot.web import build_app
from lisanbot.webapp.auth import InitDataError, sign, validate

TOKEN = "123456:TEST"


def init_for(tg_id: int, token: str = TOKEN, age: int = 0) -> str:
    return sign({"auth_date": str(int(time.time()) - age), "query_id": "AAH",
                 "user": json.dumps({"id": tg_id, "first_name": "X"}, separators=(",", ":"))}, token)


# ------------------------------------------------------------------ imzo
def test_validate_ok_and_tampered():
    data = init_for(42)
    assert validate(data, TOKEN)["id"] == 42
    with pytest.raises(InitDataError):
        validate(data.replace("42", "43"), TOKEN)
    with pytest.raises(InitDataError):
        validate(init_for(42, token="999:OTHER"), TOKEN)
    with pytest.raises(InitDataError):
        validate(init_for(42, age=2 * 24 * 3600), TOKEN)
    with pytest.raises(InitDataError):
        validate("", TOKEN)


# ------------------------------------------------------------------ yordamchilar
@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def call(client, tg_id, path, body=None, method=None):
    method = method or ("POST" if body is not None else "GET")
    r = await client.request(method, "/app/api/" + path, json=body,
                             headers={"Authorization": "tma " + init_for(tg_id)})
    return r.status, await r.json()


async def setup_student(ctx, team, now):
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, "Ali Valiyev", sales, state="NY", tz="America/New_York",
                                             course_id=course.id, phone="+19175550000", sales_id=sales.id)
        st.status = StudentStatus.AGREED
        await people.redeem_invite(s, inv.token, 7001, None)
        st.consent_at = now
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        await payments.confirm_payment(s, ctx, p, admin, now=now)
        await lessons.set_schedule(s, ctx, enr, "Du 19:00, Ch 19:00, Ju 19:00", admin, now=now)
        await s.commit()
        return st.id, enr.id


# ------------------------------------------------------------------ testlar
async def test_static_and_auth(client, ctx, team):
    r = await client.get("/app/")
    assert r.status == 200 and "app.js" in await r.text()
    r = await client.get("/app/static/app.css")
    assert r.status == 200
    r = await client.get("/app/api/me")
    assert r.status == 401
    r = await client.get("/app/api/me", headers={"Authorization": "tma " + init_for(1001, token="1:BAD")})
    assert r.status == 401
    status, body = await call(client, 999999, "me")  # imzo to'g'ri, lekin ro'yxatda yo'q
    assert status == 403 and body["code"] == "unregistered"
    status, body = await call(client, 1001, "me")
    assert status == 200 and body["user"]["role"] == "owner"


async def test_student_flow(client, ctx, team):
    now = utcnow()
    sid, enr_id = await setup_student(ctx, team, now)
    status, home = await call(client, 7001, "student/home")
    assert status == 200 and home["balance"] == 12 and home["enrollment"]["days"] == 3
    assert home["upcoming"] and home["upcoming"][0]["teacher"] == "Malika Teacher"

    status, plans = await call(client, 7001, "student/plans")
    assert [p["months"] for p in plans["plans"]] == [1, 2, 3]
    assert plans["plans"][0]["pct"] == 5 and plans["plans"][2]["kind"] == "prepay"  # 2-oy: sodiqlik; 3 oy: prepay
    assert "stripe" not in plans["methods"]

    status, pay = await call(client, 7001, "student/pay", {"months": 1, "method": "zelle"})
    assert status == 200 and pay["amount"] == 13680 and pay["details"]
    status, err = await call(client, 7001, "student/pay", {"months": 1, "method": "stripe"})
    assert status == 400

    les = home["upcoming"][-1]
    status, r = await call(client, 7001, "student/reschedule", {"lesson_id": les["id"], "wish": "juma 18:00"})
    assert status == 200 and r["ok"]

    status, r = await call(client, 7001, "student/help", {"text": "Zoom ishlamayapti"})
    assert status == 200 and r["ticket_id"]
    status, tl = await call(client, 2003, "tasks")
    tk = next(x for x in tl["tasks"] if x["kind"] == "ticket")
    assert tk["ref"] == f"ticket:{r['ticket_id']}"
    status, ans = await call(client, 2003, f"tickets/{r['ticket_id']}/answer", {"text": "Havolani yangiladik"})
    assert status == 200 and ans["ok"]
    status, _ = await call(client, 7001, f"tickets/{r['ticket_id']}/answer", {"text": "x"})
    assert status == 403  # o'quvchi xodim endpointiga kira olmaydi

    status, r = await call(client, 7001, "student/message", {"text": "menga +1 917 555 1234 ga yozing"})
    assert status == 200 and r["masked"]

    status, r = await call(client, 7001, "student/freeze", {"days": 5, "reason": "safar"})
    assert status == 200 and r["ok"]

    # boshqa o'quvchining darsiga tegib bo'lmaydi
    async with ctx.sessionmaker() as s:
        other = Lesson(student_id=team["owner"], teacher_id=team["teacher"], starts_at=now + timedelta(days=2))
        s.add(other)
        await s.commit()
        oid = other.id
    status, _ = await call(client, 7001, "student/skip", {"lesson_id": oid})
    assert status == 404
    # o'quvchi moliyani ko'rmaydi
    status, _ = await call(client, 7001, "finance")
    assert status == 403


async def test_teacher_flow(client, ctx, team):
    now = utcnow()
    sid, _ = await setup_student(ctx, team, now)
    async with ctx.sessionmaker() as s:
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", starts_at=now - timedelta(minutes=1))
        s.add(les)
        await s.commit()
        lid = les.id
    tg_teacher = 2004
    status, d = await call(client, tg_teacher, "teacher/lessons")
    assert status == 200 and any(x["id"] == lid for x in d["lessons"])
    status, r = await call(client, tg_teacher, f"teacher/lessons/{lid}/start", {})
    assert r["result"] == "ok" and r["lesson"]["status"] == "in_progress"
    status, r = await call(client, tg_teacher, f"teacher/lessons/{lid}/finish", {})
    assert r["result"] == "ok"
    status, w = await call(client, tg_teacher, "coins")
    assert status == 200 and w["pending"] > 0
    status, st = await call(client, tg_teacher, "teacher/students")
    assert st["students"][0]["name"] == "Ali Valiyev"
    # o'qituvchi o'quvchi telefonini ko'rmaydi va ro'yxatga kira olmaydi
    status, _ = await call(client, tg_teacher, "students")
    assert status == 403
    status, r = await call(client, tg_teacher, "teacher/message", {"student_id": sid, "text": "Uy vazifasi: 3-mashq"})
    assert status == 200 and not r["masked"]


async def test_admin_flow(client, ctx, team):
    now = utcnow()
    sid, enr_id = await setup_student(ctx, team, now)
    tg_admin = 2003
    status, ov = await call(client, tg_admin, "admin/overview")
    assert status == 200 and "tasks" in ov
    status, st = await call(client, tg_admin, "students")
    assert st["students"][0]["phone"] == "+19175550000"

    # jadvalni o'zgartirish va to'qnashuv
    status, e = await call(client, tg_admin, f"admin/enrollments/{enr_id}")
    assert e["days"] == 3 and e["teachers"]
    status, r = await call(client, tg_admin, f"admin/enrollments/{enr_id}/schedule", {"schedule": "Se 18:00, Pa 18:00, Sh 10:00"})
    assert r["ok"] and r["schedule"] == "Se 18:00, Pa 18:00, Sh 10:00"
    status, r = await call(client, tg_admin, f"admin/enrollments/{enr_id}/schedule", {"schedule": "Se 18:00"})
    assert status == 400  # kunlar soni mos emas

    # ko'chirish so'rovi -> yangi vaqt
    async with ctx.sessionmaker() as s:
        les = await s.scalar(select(Lesson).where(Lesson.enrollment_id == enr_id, Lesson.status == "scheduled")
                             .order_by(Lesson.starts_at.desc()))
        st_user = await s.get(User, sid)
        req = await lessons.request_reschedule(s, ctx, les, st_user, "student", "boshqa kun")
        await s.commit()
        rid = req.id
    status, info = await call(client, tg_admin, f"admin/reschedules/{rid}")
    assert info["wish"] == "boshqa kun"
    target = local(utcnow() + timedelta(days=20), "America/New_York")
    status, r = await call(client, tg_admin, f"admin/reschedules/{rid}/move", {"at": f"{target:%Y-%m-%d}T21:30", "zone": "student"})
    assert status == 200 and r["ok"]
    async with ctx.sessionmaker() as s:
        assert (await s.get(RescheduleRequest, rid)).status == "done"

    # vazifa qo'shish va bajarish (jadval/ko'chirish vazifalari yuqorida o'zi yopildi)
    status, tl = await call(client, tg_admin, "tasks")
    assert not [x for x in tl["tasks"] if x["kind"] in ("schedule", "reschedule")]
    status, created = await call(client, tg_admin, "tasks", {"title": "Dilnozaga qo'ng'iroq", "role": "admin"})
    tid = created["id"]
    status, r = await call(client, tg_admin, f"tasks/{tid}/done", {"comment": "qo'ng'iroq qilindi"})
    assert status == 200
    async with ctx.sessionmaker() as s:
        assert (await s.get(Task, tid)).comment == "qo'ng'iroq qilindi"
    # administrator moliyani ko'rmaydi
    status, _ = await call(client, tg_admin, "finance")
    assert status == 403


async def test_sales_flow(client, ctx, team):
    tg_sales = 2002
    status, m = await call(client, tg_sales, "meta")
    course_id = m["courses"][0]["id"]
    status, r = await call(client, tg_sales, "sales/leads", {"name": "Shahzod Ergashev", "state": "TX", "course_id": course_id,
                                                             "goal": "CDL", "phone": "+1 512 000", "tg": "@shz", "lang": "ru"})
    assert status == 200 and "start=i_" in r["invite"] and r["tz"] == "America/Chicago"  # lid botga darhol kira oladi
    lead_id = r["id"]
    status, bad = await call(client, tg_sales, "sales/leads", {"name": "X", "state": "ZZ", "course_id": course_id})
    assert status == 400
    when = local(utcnow() + timedelta(days=1), "America/Chicago")
    status, tr = await call(client, tg_sales, f"sales/leads/{lead_id}/trial",
                            {"teacher_id": m["teachers"][0]["id"], "at": f"{when:%Y-%m-%d}T19:00"})
    assert status == 200 and tr["ok"] and tr["zoom"] == "https://zoom.us/j/1112223333"  # sotuvchi o'zi yuboradi
    status, tr2 = await call(client, tg_sales, f"sales/leads/{lead_id}/trial",
                             {"teacher_id": m["teachers"][0]["id"], "at": f"{when:%Y-%m-%d}T19:30"})
    assert tr2["ok"] is False and tr2["clash"]  # o'qituvchi band
    status, leads = await call(client, tg_sales, "sales/leads")
    assert leads["leads"][0]["status"] == "trial_scheduled" and leads["leads"][0]["can_invite"]
    # o'qituvchi sinovdan keyin «rozi» deb belgilaydi -> lid «agreed», havola sotuvchiga
    status, out = await call(client, 2004, f"students/{lead_id}/trial-outcome", {"agreed": True})
    assert status == 200 and out["status"] == "agreed" and out["invite"] is None  # o'qituvchiga havola ko'rsatilmaydi
    status, leads = await call(client, tg_sales, "sales/leads")
    assert leads["leads"][0]["status"] == "agreed" and leads["leads"][0]["can_invite"]
    status, en = await call(client, tg_sales, f"sales/leads/{lead_id}/enroll", {"days": 4})
    assert status == 200 and en["quotes"][0]["lessons"] == 16 and "start=i_" in en["invite"]
    status, inv = await call(client, tg_sales, f"sales/leads/{lead_id}/invite", {})
    assert "start=i_" in inv["invite"]
    status, _ = await call(client, 2001, f"students/{lead_id}/trial-outcome", {"agreed": False})
    assert status == 200


async def test_finance_and_payments(client, ctx, team):
    now = utcnow()
    sid, enr_id = await setup_student(ctx, team, now)
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        enr = await s.get(Enrollment, enr_id)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        p.status, p.proof_file_id = "awaiting", "F"
        await s.commit()
        pid = p.id
    tg_fin, tg_owner, tg_sales = 2001, 1001, 2002
    status, d = await call(client, tg_fin, "finance")
    # Zelle — Axmadali tekshirmaguncha tushumga kirmaydi (1-oy sodiqlik 5%)
    assert status == 200 and d["gross"] == 0 and d["held"] == 13680 and d["students"]["active"] == 1
    status, q = await call(client, tg_sales, "payments")
    assert q["awaiting"] == []  # sotuvchi faqat yangi o'quvchi to'lovini ko'radi (bu — yangilanish)
    status, r = await call(client, tg_sales, f"payments/{pid}/confirm", {})
    assert status == 403
    status, r = await call(client, tg_fin, f"payments/{pid}/confirm", {})
    assert status == 200 and r["status"] == "confirmed"
    status, q = await call(client, tg_owner, "payments")
    assert q["can_audit"] and len(q["unaudited"]) == 2
    status, r = await call(client, tg_owner, f"payments/{pid}/audit_ok", {})
    assert status == 200
    status, d2 = await call(client, tg_fin, "finance")
    assert d2["gross"] > 0 and d2["held"] == 13680  # tekshirilgani tushumga qo'shildi
    status, r = await call(client, tg_fin, f"payments/{pid}/audit_ok", {})
    assert status == 403  # faqat Axmadali

    period = f"{now:%Y-%m}"
    status, r = await call(client, tg_fin, f"payroll/{period}/close", {})
    assert status == 200 and r["changed"] >= 1
    status, r = await call(client, tg_fin, f"payroll/{period}/approve", {})
    status, pr = await call(client, tg_fin, f"payroll?period={period}")
    assert all(x["status"] == "approved" for x in pr["rows"]) and pr["can_manage"]
    status, r = await call(client, tg_owner, f"payroll/{period}/paid", {})
    assert status == 403  # oylikni faqat Umida to'laydi
    async with ctx.sessionmaker() as s:
        assert (await s.get(Payment, pid)).audited_at is not None


def test_webapp_button_uses_inline_web_app():
    from lisanbot.bot import keyboards
    from lisanbot.config import Config

    assert Config(bot_token="1:x", public_base_url="http://example.com").webapp_url is None  # Telegram faqat https
    url = Config(bot_token="1:x", public_base_url="https://bot.example.com/").webapp_url
    assert url == "https://bot.example.com/app/"
    old = keyboards.WEBAPP_URL
    try:
        keyboards.WEBAPP_URL = None
        assert keyboards.webapp_kb("uz") is None
        keyboards.WEBAPP_URL = url
        kb = keyboards.webapp_kb("ru", tab="pay")
        btn = kb.inline_keyboard[0][0]
        assert btn.web_app.url == url + "?tab=pay" and "приложение" in btn.text
    finally:
        keyboards.WEBAPP_URL = old


# ------------------------------------------------------------------ kompyuter paneli: QR / havola / cookie
async def test_panel_qr_login_flow(client, ctx, team):
    from lisanbot.webapp import panel_auth

    r = await client.get("/panel/")
    assert r.status == 200 and "app.js" in await r.text()
    r = await client.post("/app/auth/start")
    st = await r.json()
    assert st["link"].endswith("start=login_" + st["code"]) and "<svg" in st["qr"]
    # hali tasdiqlanmagan
    r = await client.post("/app/auth/poll", json={"code": st["code"], "secret": st["secret"]})
    assert (await r.json())["status"] == "pending"
    # boshqa brauzer kodni bilsa ham secret siz sessiya ololmaydi
    r = await client.post("/app/auth/poll", json={"code": st["code"], "secret": "wrong"})
    assert (await r.json())["status"] == "invalid"
    # admin botda tasdiqlaydi
    async with ctx.sessionmaker() as s:
        row = await panel_auth.find_code(s, st["code"])
        assert await panel_auth.approve(s, row, await s.get(User, team["admin"]))
        await s.commit()
    r = await client.post("/app/auth/poll", json={"code": st["code"], "secret": st["secret"]})
    assert (await r.json())["status"] == "ok" and panel_auth.COOKIE in r.cookies
    # cookie bilan API: X-Lisan-Panel sarlavhasi shart (CSRF)
    r = await client.get("/app/api/me", headers={"X-Lisan-Panel": "1"})
    assert r.status == 200 and (await r.json())["user"]["role"] == "admin"
    r = await client.get("/app/api/me")
    assert r.status == 401
    # kod bir martalik
    r = await client.post("/app/auth/poll", json={"code": st["code"], "secret": st["secret"]})
    assert (await r.json())["status"] == "used"
    # chiqish — sessiya serverda bekor bo'ladi
    cookie = client.session.cookie_jar.filter_cookies(client.make_url("/"))[panel_auth.COOKIE].value
    r = await client.post("/app/auth/logout", headers={"X-Lisan-Panel": "1"})
    assert r.status == 200
    r = await client.get("/app/api/me", headers={"X-Lisan-Panel": "1", "Cookie": f"{panel_auth.COOKIE}={cookie}"})
    assert r.status == 401


async def test_panel_magic_link_and_revocation(client, ctx, team):
    from lisanbot.webapp import panel_auth

    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        row, secret = await panel_auth.new_code(s, user=owner, approved=True, ttl_min=10)
        await s.commit()
    r = await client.get(f"/app/auth/link?c={row.code}&s={secret}", allow_redirects=False)
    assert r.status == 302 and r.headers["Location"] == "/panel/"
    r = await client.get("/app/api/finance", headers={"X-Lisan-Panel": "1"})
    assert r.status == 200
    r = await client.get(f"/app/auth/link?c={row.code}&s={secret}", allow_redirects=False)
    assert r.status == 200 and "eskirgan" in await r.text()  # ikkinchi marta ishlamaydi
    # /reinvite (Telegram akkaunt almashdi) — eski sessiya darhol yaroqsiz
    async with ctx.sessionmaker() as s:
        (await s.get(User, team["owner"])).tg_id = 55555
        await s.commit()
    r = await client.get("/app/api/finance", headers={"X-Lisan-Panel": "1"})
    assert r.status == 401


async def test_panel_code_expires(client, ctx, team):
    from lisanbot.webapp import panel_auth

    async with ctx.sessionmaker() as s:
        row, secret = await panel_auth.new_code(s, ttl_min=5)
        row.expires_at = utcnow() - timedelta(seconds=1)
        assert not await panel_auth.approve(s, row, await s.get(User, team["admin"]))
        await s.commit()
    r = await client.post("/app/auth/poll", json={"code": row.code, "secret": secret})
    assert (await r.json())["status"] == "expired"


async def test_owner_opens_mini_app_first_without_start(client, ctx):
    # bot hali egasiz: begona odam o'z ID sini va sozlash belgisini oladi
    status, body = await call(client, 888777666, "me")
    assert status == 403 and body["code"] == "unregistered" and body["setup"] and body["tg_id"] == 888777666
    # .env dagi egasi botga /start yozmasdan to'g'ridan-to'g'ri ilovani ochadi — profil o'zi ochiladi
    status, body = await call(client, 1001, "me")
    assert status == 200 and body["user"]["role"] == "owner"
    status, body = await call(client, 888777666, "me")
    assert status == 403 and not body["setup"]  # endi egasi bor — ID ko'rsatilmaydi
