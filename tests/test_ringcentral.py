"""RingCentral: JWT token, qo'ng'iroqlar jurnali → PhoneCall, xodimlar, yozuv, panel. Soxta RingCentral serveri bilan."""
from __future__ import annotations

import asyncio
import base64
from dataclasses import replace
from datetime import timedelta
from urllib.parse import parse_qs, quote, urlsplit

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import CrmLead, Outbox, PhoneCall, Role, Task, User
from lisanbot.scheduler import Scheduler
from lisanbot.services import crm_inbox, people, quo
from lisanbot.services import ringcentral as rc
from lisanbot.services.core import get_setting, put_setting, wake
from lisanbot.web import build_app

from .test_webapp import call

US = "+13125550000"


def rec(sid="s-1", direction="Outbound", client="19175550101", result="Call connected", dur=95, at=None, ext="101",
        **kw):
    ours = {"phoneNumber": US, "extensionId": ext} if ext else {"phoneNumber": US}
    other = {"phoneNumber": client}
    return {"id": "R" + sid, "sessionId": "9" + sid, "telephonySessionId": sid, "type": "Voice", "direction": direction,
            "result": result, "duration": dur, "startTime": (at or utcnow()).isoformat(timespec="milliseconds") + "Z",
            "from": other if direction == "Inbound" else ours, "to": ours if direction == "Inbound" else other, **kw}


class FakeRC:
    """RingCentral'ning kerakli qismi: token, foydalanuvchilar, jurnal (sahifalab), yozuv."""

    def __init__(self):
        self.records, self.tokens, self.queries, self.fail, self.valid = [], 0, [], None, set()
        self.exts = [{"id": 101, "name": "Durdona", "extensionNumber": "101", "type": "User"},
                     {"id": 102, "name": "Office Phone", "extensionNumber": "102", "type": "User"}]

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/restapi/oauth/token", self.token)
        app.router.add_get("/restapi/v1.0/account/~/extension", self.extensions)
        app.router.add_get("/restapi/v1.0/account/~/call-log", self.log)
        app.router.add_get("/restapi/v1.0/account/1/recording/7/content", self.media)
        return app

    def denied(self, request):
        return request.headers.get("Authorization", "").removeprefix("Bearer ") not in self.valid

    async def token(self, request):
        form = await request.post()
        assert request.headers["Authorization"] == "Basic " + base64.b64encode(b"cid:sec").decode()
        assert form["grant_type"] == "urn:ietf:params:oauth:grant-type:jwt-bearer"
        if form["assertion"] != "jwt-1":
            return web.json_response({"error": "invalid_grant", "error_description": "Token is expired"}, status=400)
        self.tokens += 1
        self.valid = {f"T{self.tokens}"}
        return web.json_response({"access_token": f"T{self.tokens}", "expires_in": 3600, "token_type": "bearer"})

    async def extensions(self, request):
        if self.denied(request):
            return web.json_response({"errorCode": "OAU-232"}, status=401)
        return web.json_response({"records": self.exts, "paging": {"page": 1, "totalPages": 1}})

    async def log(self, request):
        if self.denied(request):
            return web.json_response({"errorCode": "OAU-232"}, status=401)
        if self.fail:
            return web.json_response(self.fail[1], status=self.fail[0], headers=self.fail[2])
        self.queries.append(dict(request.query))
        page, per = int(request.query.get("page", 1)), int(request.query["perPage"])
        return web.json_response({"records": self.records[(page - 1) * per:page * per],
                                  "paging": {"page": page, "totalPages": max(1, -(-len(self.records) // per))}})

    async def media(self, request):
        if self.denied(request):
            return web.Response(status=401)
        return web.Response(body=b"ID3-audio", content_type="audio/mpeg")


@pytest.fixture
async def fake(ctx):
    f = FakeRC()
    srv = TestServer(f.app())
    await srv.start_server()
    f.url = str(srv.make_url("")).rstrip("/")
    ctx.config = replace(ctx.config, ringcentral_client_id="cid", ringcentral_client_secret="sec", ringcentral_jwt="jwt-1",
                         ringcentral_server_url=f.url, ringcentral_widget_client_id="wid 1")
    yield f
    await srv.close()


async def lead(ctx, name="Otabek", phone="+1 (917) 555-0101", **kw) -> int:
    async with ctx.sessionmaker() as s:
        st, _ = await people.create_person(s, Role.STUDENT, name, None, phone=phone, **kw)
        await s.commit()
        return st.id


async def calls_of(ctx) -> dict[str, PhoneCall]:
    async with ctx.sessionmaker() as s:
        return {c.quo_id: c for c in await s.scalars(select(PhoneCall))}


# ================================================================ jurnal yozuvi
def test_parse_and_merge():
    x = rc.parse(rec(client="(917)555-0101"))
    assert x["client"] == "+19175550101" and x["direction"] == "outgoing" and x["status"] == "completed" and x["duration"] == 95
    assert rc.parse(rec(client="+998901234567"))["client"] == "+998901234567"
    assert rc.parse(rec(result="In Progress")) is None and rc.parse(rec(finished=False)) is None
    assert rc.parse({**rec(), "type": "Fax"}) is None and rc.parse({**rec(), "to": {"extensionId": "102", "phoneNumber": US}}) is None
    assert rc.parse({**rec(), "to": {"name": "Anonymous"}}) is None and rc.parse("x") is None
    miss = rc.parse(rec(direction="Inbound", result="Missed", dur=22))
    assert miss["status"] == "missed" and miss["duration"] == 0 and not miss["answered"]
    assert rc.parse(rec(direction="Inbound", result="Voicemail", dur=22))["status"] == "voicemail"
    assert rc.parse(rec(result="No Answer"))["status"] == "no-answer"
    # navbat orqali: umumiy raqamga keldi, 102 ko'tardi
    q = rec(direction="Inbound", result="Accepted", ext=None, extension={"id": 1},
            legs=[{"result": "Missed", "extension": {"id": 101}}, {"result": "Accepted", "extension": {"id": 102}}])
    assert rc.parse(q)["users"][0] == "102"
    # bitta qo'ng'iroq ikki telefonda jiringladi: bittasi olgan
    m = rc.merge([rc.parse(rec("a", "Inbound", result="Missed", ext="101")), rc.parse(rec("a", "Inbound", result="Accepted", ext="102"))])
    assert len(m) == 1 and m[0]["answered"] and m[0]["users"] == ["102"]


# ================================================================ sinxronlash
async def test_first_sync_is_history_then_live(ctx, team, fake):
    now = utcnow()
    sid = await lead(ctx)
    fake.records = [rec("old-out", at=now - timedelta(days=3)), rec("old-miss", "Inbound", "12125550199", "Missed", 9, now - timedelta(hours=2))]
    async with ctx.sessionmaker() as s:
        await put_setting(s, crm_inbox.CALLS_KEY, -1)
        await s.commit()
    r = await rc.sync(ctx, now)
    assert r["ok"] and r["new"] == 2 and r["history"]
    got = await calls_of(ctx)
    assert got["rc:old-out"].student_id == sid and got["rc:old-out"].staff_id == team["sales"]  # ismi bir xil — o'zi bog'landi
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        assert st.contacted_at is None and st.claimed_at is None  # tarix hech narsani o'zgartirmaydi
        assert not await s.scalar(select(func.count(Task.id)).where(Task.kind == "missed_call"))
        n_leads = await s.scalar(select(func.count(CrmLead.id)))
        await crm_inbox.job(s, ctx)
        await s.commit()
        extra = await s.scalar(select(func.count(CrmLead.id)).where(CrmLead.name.like("%2125550199%")))
        assert extra == 0 and n_leads is not None  # eski notanish raqamdan yangi lid ochilmaydi

    later = now + timedelta(minutes=10)
    fake.records += [rec("new-out", at=now + timedelta(minutes=2)),
                     rec("new-miss", "Inbound", "12125550188", "Missed", 9, now + timedelta(minutes=3))]
    r = await rc.sync(ctx, later)
    assert r["ok"] and r["new"] == 2 and not r["history"]
    assert fake.queries[-1]["dateFrom"].startswith((now - rc.OVERLAP).isoformat(timespec="minutes"))
    assert fake.queries[-1]["view"] == "Detailed" and fake.tokens == 1  # token qayta ishlatiladi
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        assert st.sales_id == team["sales"] and st.contacted_at is not None
        tasks = list(await s.scalars(select(Task).where(Task.kind == "missed_call")))
        assert len(tasks) == 1 and "+12125550188" in tasks[0].title
    assert (await rc.sync(ctx, later))["new"] == 0  # takror yozilmaydi
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(Task.id)).where(Task.kind == "missed_call")) == 1
        rows = await quo.student_calls(s, sid)
        assert rows[0]["via"] == "ringcentral" and rows[0]["staff"] == "Durdona"


async def test_late_recording_and_answered_not_downgraded(ctx, team, fake):
    now = utcnow()
    await rc.sync(ctx, now)
    fake.records = [rec("a", "Inbound", result="Accepted", dur=60, at=now, ext="101")]
    await rc.sync(ctx, now + timedelta(minutes=3))
    fake.records = [rec("a", "Inbound", result="Accepted", dur=60, at=now, ext="101",
                        recording={"id": "7", "contentUri": "https://media.ringcentral.com/restapi/v1.0/account/1/recording/7/content"})]
    await rc.sync(ctx, now + timedelta(minutes=6))
    fake.records = [rec("a", "Inbound", result="Missed", dur=9, at=now, ext="102")]
    await rc.sync(ctx, now + timedelta(minutes=9))
    c = (await calls_of(ctx))["rc:a"]
    assert c.status == "completed" and c.duration_s == 60 and c.quo_user_id == "rc:101" and "recording/7" in c.recording_url


async def test_ended_call_is_analysed_at_once(ctx, team, fake):
    """Suhbat tugadi → jurnal darhol va tez-tez o'qiladi; yozuv kelishi bilan tahlil navbati uyg'onadi."""
    ai, log = wake(ctx, "callai"), wake(ctx, "ringcentral")
    await rc.sync(ctx)
    assert rc.every(ctx) == rc.EVERY == 60 and not ai.is_set()
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        assert (await call(client, 2002, "ringcentral/ended", {}))[0] == 200  # sotuv menejeri
        assert (await call(client, 2004, "ringcentral/ended", {}))[0] == 403  # o'qituvchi
    finally:
        await client.close()
    assert log.is_set() and rc.every(ctx) == rc.SOON_EVERY
    sch = Scheduler(ctx)
    await asyncio.wait_for(sch._nap("ringcentral", 30), 1)  # kutmasdan davom etadi
    assert not log.is_set()
    rc.call_ended(ctx)  # yana bir suhbat: allaqachon tez o'qilyapti, ortiqcha so'rov ketmaydi
    assert not log.is_set()
    fake.records = [rec("now")]
    await rc.sync(ctx)
    assert not ai.is_set()  # yozuvi hali tayyor emas
    fake.records = [rec("now", recording={"id": 7, "contentUri": fake.url + "/restapi/v1.0/account/1/recording/7/content"})]
    await rc.sync(ctx)
    assert ai.is_set()
    await asyncio.wait_for(sch._nap("callai", 30), 1)
    await rc.sync(ctx)
    assert not ai.is_set()  # eski yozuv qayta uyg'otmaydi
    rc._mem(ctx)["soon"] = 0
    assert rc.every(ctx) == rc.EVERY


async def test_pagination(ctx, team, fake, monkeypatch):
    monkeypatch.setattr(rc, "PER_PAGE", 2)
    now = utcnow()
    fake.records = [rec(f"p{i}", at=now - timedelta(minutes=i)) for i in range(5)]
    assert (await rc.sync(ctx, now))["new"] == 5
    assert [q["page"] for q in fake.queries] == ["1", "2", "3"]


# ================================================================ xatolar
async def test_errors_are_explained_and_paused(ctx, team, fake):
    now = utcnow()
    fake.fail = (403, {"errorCode": "CMN-401", "message": "In order to call this API endpoint, application needs to have [ReadCallLog] permission"}, {})
    r = await rc.sync(ctx, now)
    assert not r["ok"] and "ReadCallLog" in r["error"] and "ilova" in r["error"]
    assert (await rc.sync(ctx, now)).get("paused")  # xato bilan ketma-ket so'ralmaydi
    r = await rc.sync(ctx, now + timedelta(minutes=40), force=True)
    async with ctx.sessionmaker() as s:
        assert (await get_setting(s, rc.STATE_KEY))["warned"] is True
        n = await s.scalar(select(func.count(Outbox.id)).where(Outbox.text.contains("RingCentral")))
        assert n >= 1
    await rc.sync(ctx, now + timedelta(minutes=80), force=True)
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(Outbox.id)).where(Outbox.text.contains("RingCentral"))) == n  # bir marta
    fake.fail = (403, {"message": "In order to call this API endpoint, user needs to have [FullCompanyCallLog] permission for requested resource."}, {})
    assert "Super Admin" in (await rc.sync(ctx, now, force=True))["error"]
    fake.fail = (429, {}, {"Retry-After": "30"})
    assert "chegarasi" in (await rc.sync(ctx, now, force=True))["error"]
    fake.fail = None
    fake.valid = set()  # token bekor qilingan — o'zi yangisini oladi
    assert (await rc.sync(ctx, now, force=True))["ok"]
    async with ctx.sessionmaker() as s:
        assert "error" not in await get_setting(s, rc.STATE_KEY)
    ctx.config = replace(ctx.config, ringcentral_jwt="jwt-old")
    ctx.extra.pop("ringcentral")
    err = (await rc.sync(ctx, now, force=True))["error"]
    assert "RINGCENTRAL_JWT" in err and "jwt-old" not in err


async def test_token_only_goes_to_ringcentral(ctx, team, fake):
    path = "/restapi/v1.0/account/1/recording/7/content"
    assert rc.is_recording(ctx, "https://media.ringcentral.com" + path) and rc.is_recording(ctx, fake.url + path)
    for bad in ("https://media.ringcentral.com.evil.example" + path, "http://media.ringcentral.com" + path,
                "https://evil.example" + path, "https://u@media.ringcentral.com" + path, None):
        assert not rc.is_recording(ctx, bad)
        assert await rc.fetch_recording(ctx, bad or "") is None


# ================================================================ panel API
async def test_panel_api(ctx, team, fake):
    sid = await lead(ctx, sales_id=team["sales"])
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        status, r = await call(client, 1001, "ringcentral/check", {})
        assert status == 200 and r["users"] == 2 and r["mapped"] == 1
        assert (await call(client, 2002, "ringcentral/status"))[0] == 403
        await call(client, 1001, "ringcentral/sync", {})
        fake.records = [rec("r1", at=utcnow() + timedelta(seconds=1), ext="102",
                            recording={"contentUri": fake.url + "/restapi/v1.0/account/1/recording/7/content"})]
        status, r = await call(client, 1001, "ringcentral/sync", {})
        assert status == 200 and r["new"] == 1
        status, c = await call(client, 2002, f"students/{sid}/contact")
        assert c["calls"][0]["staff"] == "Office Phone" and c["calls"][0]["recording"].startswith("/app/callrec/")
        got = await client.get(c["calls"][0]["recording"])
        assert got.status == 200 and await got.read() == b"ID3-audio" and got.content_type == "audio/mpeg"
        assert (await client.get(c["calls"][0]["recording"].split("?")[0])).status == 403
        # xodimga bog'lash: avvalgi qo'ng'iroqlar ham o'tadi; sotuvchi bog'lay olmaydi
        assert (await call(client, 2002, "ringcentral/users", {"id": "102", "staff_id": team["admin"]}))[0] == 403
        assert (await call(client, 1001, "ringcentral/users", {"id": "102", "staff_id": team["admin"]}))[0] == 200
        assert (await calls_of(ctx))["rc:r1"].staff_id == team["admin"]
        assert (await call(client, 1001, "ringcentral/users", {"id": "999", "staff_id": team["admin"]}))[0] == 400
        status, st = await call(client, 1001, "ringcentral/status")
        assert st["enabled"] and st["widget"] and not st["missing"] and st["calls_30d"] == 1 and st["ok_at"]
        assert "sec" not in str(st.get("missing")) and "jwt-1" not in str(st)
        status, m = await call(client, 1001, "marketing?period=30d")
        assert m["calls"]["total"] == 1
        # telefon oynasi: raqamni ko'ra oladiganlarda bor, o'qituvchida yo'q; sir chiqmaydi
        ph = (await call(client, 2002, "me"))[1]["phone"]
        assert ph["origin"] == "https://apps.ringcentral.com" and "clientId=wid%201" in ph["src"] and "cid" not in ph["src"]
        assert (await call(client, 2004, "me"))[1]["phone"] is None
        # kiruvchi qo'ng'iroq kimniki
        status, w = await call(client, 2002, "ringcentral/lookup?phone=19175550101")
        assert w["name"] == "Otabek" and w["student_id"] == sid
        assert (await call(client, 2002, "ringcentral/lookup?phone=101"))[1]["name"] is None
        assert (await call(client, 2004, "ringcentral/lookup?phone=19175550101"))[0] == 403
        async with ctx.sessionmaker() as s:
            (await s.get(User, sid)).sales_id = team["admin"]
            await s.commit()
        w = (await call(client, 2002, "ringcentral/lookup?phone=19175550101"))[1]
        assert w["student_id"] is None and w["manager"] == "Nozima"  # boshqa menejerniki: kartasi ochilmaydi
    finally:
        await client.close()


async def test_off_without_keys(ctx, team):
    assert (await rc.sync(ctx))["off"] is True
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        assert (await call(client, 1001, "me"))[1]["phone"] is None
        assert (await call(client, 1001, "ringcentral/sync", {}))[0] == 400
        status, r = await call(client, 1001, "ringcentral/check", {})
        assert status == 400 and "RINGCENTRAL" in r["error"]
    finally:
        await client.close()


async def test_dial_page_for_bot_app(ctx, team):
    """Botdagi ilova: raqam RingCentral ilovasiga oraliq sahifa orqali o'tadi (tashqi skriptsiz, raqam serverga yuborilmaydi)."""
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        r = await client.get("/app/static/dial.html")
        text = await r.text()
        assert r.status == 200 and r.content_type == "text/html"
        assert "rcapp://r/call?number=" in text and "location.hash" in text and "<script src" not in text
    finally:
        await client.close()


STATE = "eyJub3ciOjE3fQ==-rc-widget-YWJjZGVm%3D%3D"  # vidjetdagi kabi: ichida kodlangan %3D bor


async def test_bot_app_login(ctx, team, fake):
    """Botdagi ilova: kirish brauzerda, natija faqat o'sha xodimga, tasdiqdan keyin va bir marta beriladi."""
    ctx.config = replace(ctx.config, public_base_url="https://bot.example.com")
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()

    async def back(state, **q):
        return await client.get(rc.LOGIN_PATH + "?" + "&".join(f"{k}={quote(v, safe='')}" for k, v in {"state": state, **q}.items()))

    async def poll(uid=2002, state=STATE):
        return (await call(client, uid, "ringcentral/login/result", {"state": state}))[1]

    try:
        ph = (await call(client, 2002, "me"))[1]["phone"]
        q = parse_qs(urlsplit(ph["app_src"]).query)
        assert q["disableLoginPopup"] == ["1"] and q["redirectUri"] == ["https://bot.example.com/app/rc/callback"]
        assert "redirectUri" not in ph["src"]  # panel eskicha: o'z oynasida kiradi
        assert (await call(client, 1001, "ringcentral/status"))[1]["app_redirect"] == "https://bot.example.com/app/rc/callback"

        assert (await call(client, 2004, "ringcentral/login", {"state": STATE}))[0] == 403  # o'qituvchi
        assert (await call(client, 2002, "ringcentral/login", {"state": "<x>"}))[0] == 400
        assert (await back(STATE, code="C1")).status == 410  # boshlanmagan kirish
        assert (await call(client, 2002, "ringcentral/login", {"state": STATE}))[0] == 200
        assert (await call(client, 1001, "ringcentral/login", {"state": STATE}))[0] == 403  # birovning kirishi
        assert (await poll())["wait"]

        r = await back(STATE, code="C1", expires_in="60", token_uri="https://evil.example/token", x="1")
        page = await r.text()
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store" and r.headers["X-Frame-Options"] == "DENY"
        assert "<b>Durdona</b> uchun ulanadi" in page and "C1" not in page
        assert (await poll())["wait"]  # tasdiqlanmaguncha berilmaydi
        form = {"state": rc._state(STATE)}
        assert (await client.post(rc.LOGIN_PATH, data=form, headers={"Origin": "https://evil.example"})).status == 410
        assert (await client.post(rc.LOGIN_PATH, data=form, headers={"Sec-Fetch-Site": "cross-site"})).status == 410
        assert (await poll())["wait"]
        assert (await client.post(rc.LOGIN_PATH, data=form)).status == 200
        assert (await back(STATE, code="C2")).status == 410  # tasdiqdan keyin almashtirib bo'lmaydi
        assert (await poll(1001))["gone"]  # boshqa xodim ololmaydi
        got = await poll()
        u = urlsplit(got["callback"])
        assert (u.scheme, u.netloc, u.path) == ("https", "bot.example.com", rc.LOGIN_PATH) and got["age"] == 0
        assert parse_qs(u.query) == {"code": ["C1"], "expires_in": ["60"]}  # begona token manzili o'tmaydi
        assert (await poll())["gone"]  # bir martalik

        # rad etilgan kirish ham ilovaga yetadi; muddati o'tgani — yo'q
        await call(client, 2002, "ringcentral/login", {"state": STATE})
        assert "ruxsat bermadi" in await (await back(STATE, error="access_denied")).text()
        await client.post(rc.LOGIN_PATH, data=form)
        assert "error=access_denied" in (await poll())["callback"]
        await call(client, 2002, "ringcentral/login", {"state": STATE})
        ctx.extra["ringcentral_logins"][rc._state(STATE)]["until"] = 0
        assert (await back(STATE, code="C3")).status == 410 and (await poll())["gone"]
        # yangi kirish eskisini bekor qiladi
        await call(client, 2002, "ringcentral/login", {"state": STATE})
        await call(client, 2002, "ringcentral/login", {"state": STATE + "2"})
        assert len(ctx.extra["ringcentral_logins"]) == 1 and (await poll())["gone"]
    finally:
        await client.close()


async def test_bot_app_phone_needs_https(ctx, team, fake):
    ctx.config = replace(ctx.config, public_base_url=None)
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        ph = (await call(client, 2002, "me"))[1]["phone"]
        assert ph["src"] and ph["app_src"] is None
        assert (await call(client, 2002, "ringcentral/login", {"state": STATE}))[0] == 400
    finally:
        await client.close()
