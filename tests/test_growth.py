"""Quo qo'ng'iroqlari va lidlar jadvali (Instagram anketalari) → lidlar, marketing statistikasi."""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import time
from datetime import datetime, timedelta

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import (
    Course, LeadFeed, LeadRow, Lesson, PhoneCall, Role, StudentStatus, Task, User,
)
from lisanbot.services import crm_inbox, leadfeed, payments, people, phones, quo
from lisanbot.services.core import get_setting, put_setting
from lisanbot.web import build_app

from .test_webapp import call

SECRET = base64.b64encode(b"quo-signing-key-0123456789").decode()


def legacy_headers(body: bytes, ts: int | None = None, secret: str = SECRET) -> dict:
    ts = ts or int(time.time() * 1000)
    mac = hmac.new(base64.b64decode(secret), f"{ts}.".encode() + body, hashlib.sha256).digest()
    return {"openphone-signature": f"hmac;1;{ts};{base64.b64encode(mac).decode()}"}


def standard_headers(body: bytes, ts: int | None = None) -> dict:
    ts = ts or int(time.time())
    mac = hmac.new(base64.b64decode(SECRET), f"msg_1.{ts}.".encode() + body, hashlib.sha256).digest()
    return {"webhook-id": "msg_1", "webhook-timestamp": str(ts),
            "webhook-signature": f"v1,AAAA v1,{base64.b64encode(mac).decode()}"}


def call_event(kind="call.completed", *, cid="AC1", direction="outgoing", client="+19175550101", status="completed",
               user="US1", answered=True, at=None, duration=95):
    at = at or utcnow()
    ours = "+13125550000"
    obj = {"id": cid, "object": "call", "direction": direction, "status": status, "userId": user,
           "from": ours if direction == "outgoing" else client, "to": client if direction == "outgoing" else ours,
           "createdAt": at.isoformat() + "Z", "answeredAt": (at + timedelta(seconds=5)).isoformat() + "Z" if answered else None,
           "completedAt": (at + timedelta(seconds=duration + 5)).isoformat() + "Z",
           "media": [{"url": "https://files.example/rec.mp3", "type": "audio/mpeg"}] if answered else []}
    return {"id": "EV1", "object": "event", "type": kind, "data": {"object": obj}}


async def new_lead(ctx, team, name="Otabek", phone="+1 (917) 555-0101", **kw) -> int:
    async with ctx.sessionmaker() as s:
        st, _ = await people.create_person(s, Role.STUDENT, name, None, phone=phone, **kw)
        await s.commit()
        return st.id


# ================================================================ telefon raqamlari
@pytest.mark.parametrize("raw,clean", [("p:+19175550101", "+19175550101"), ("+1 (917) 555-0101", "+19175550101"),
                                       ("998901234567", "+998901234567"), ("0090 123", None), ("", None),
                                       ("00998901234567", "+998901234567")])
def test_phone_clean(raw, clean):
    assert phones.clean(raw) == clean


# ================================================================ Quo imzosi
def test_signature_legacy_and_standard():
    body = b'{"type":"call.completed"}'
    assert quo.signature_ok(SECRET, legacy_headers(body), body)
    assert quo.signature_ok(SECRET, {k.upper(): v for k, v in legacy_headers(body).items()}, body)  # katta harf
    assert quo.signature_ok("whsec_" + SECRET, standard_headers(body), body)
    assert quo.signature_ok(SECRET, standard_headers(body), body)
    assert not quo.signature_ok(SECRET, legacy_headers(body), body + b" ")  # o'zgartirilgan body
    assert not quo.signature_ok(SECRET, legacy_headers(body, secret=base64.b64encode(b"other").decode()), body)
    old = int((time.time() - 2 * 86400) * 1000)
    assert not quo.signature_ok(SECRET, legacy_headers(body, ts=old), body)  # eskirgan
    assert not quo.signature_ok(SECRET, {}, body)
    assert not quo.signature_ok(None, legacy_headers(body), body)


# ================================================================ Quo qo'ng'iroqlari
async def test_outgoing_call_counts_as_first_contact(ctx, team):
    sid = await new_lead(ctx, team)
    async with ctx.sessionmaker() as s:
        await put_setting(s, quo.USERS_KEY, {"US1": {"name": "Durdona Quo", "staff_id": team["sales"]}})
        await s.commit()
    at = utcnow() - timedelta(minutes=3)
    async with ctx.sessionmaker() as s:
        assert await quo.handle_event(s, ctx, call_event(at=at)) == "created"
        await s.commit()
    async with ctx.sessionmaker() as s:
        st = await s.get(User, sid)
        assert st.contacted_at == at and st.claimed_at == at and st.sales_id == team["sales"]
        c = await s.scalar(select(PhoneCall))
        assert (c.student_id, c.staff_id, c.duration_s, c.client_number) == (sid, team["sales"], 95, "+19175550101")
        assert c.recording_url == "https://files.example/rec.mp3"
        # xulosa va matn keyinroq alohida keladi
        await quo.handle_event(s, ctx, {"type": "call.summary.completed", "data": {"object": {
            "object": "callSummary", "callId": "AC1", "summary": ["Narxni so'radi", "Ertaga sinov"],
            "nextSteps": ["Sinovni belgilash"]}}})
        await quo.handle_event(s, ctx, {"type": "call.transcript.completed", "data": {"object": {
            "object": "callTranscript", "callId": "AC1", "dialogue": [
                {"content": "Salom", "identifier": "+13125550000"}, {"content": "Assalomu alaykum", "identifier": "+19175550101"}]}}})
        # bir xil xabar qayta kelsa — ikkinchi yozuv yaratilmaydi
        assert await quo.handle_event(s, ctx, call_event(at=at)) == "updated"
        await s.commit()
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(PhoneCall.id))) == 1
        calls = await quo.student_calls(s, sid)
        assert calls[0]["staff"] == "Durdona" and "Ertaga sinov" in calls[0]["summary"]
        assert "Keyingi qadamlar: Sinovni belgilash" in calls[0]["summary"]
        assert calls[0]["transcript"] == "Xodim: Salom\nMijoz: Assalomu alaykum"


async def test_missed_calls_create_tasks(ctx, team):
    sid = await new_lead(ctx, team, sales_id=team["sales"])
    async with ctx.sessionmaker() as s:
        await quo.handle_event(s, ctx, call_event(cid="AC2", direction="incoming", status="missed", answered=False,
                                                  duration=0))
        await quo.handle_event(s, ctx, call_event(cid="AC3", direction="incoming", client="+13475559999",
                                                  status="no-answer", answered=False, duration=0))
        await s.commit()
    async with ctx.sessionmaker() as s:
        mine = await s.scalar(select(Task).where(Task.dedup_key == "quo:missed:AC2"))
        assert mine.assignee_id == team["sales"] and mine.student_id == sid
        unknown = await s.scalar(select(Task).where(Task.dedup_key == "quo:missed:AC3"))
        assert unknown.assignee_role == Role.SALES and "+13475559999" in unknown.title
        # yangi Quo foydalanuvchisi sozlamalarda xodimga bog'lash uchun paydo bo'ladi
        assert "US1" in await get_setting(s, quo.USERS_KEY)
        st = await s.get(User, sid)
        assert st.contacted_at is None  # kiruvchi javobsiz qo'ng'iroq — aloqa emas


async def test_minimal_payload_fetches_details(ctx, team, monkeypatch):
    sid = await new_lead(ctx, team)

    async def fake_fetch(_ctx, quo_id):
        return call_event(cid=quo_id)["data"]["object"]

    monkeypatch.setattr(quo, "_fetch_call", fake_fetch)
    async with ctx.sessionmaker() as s:
        res = await quo.handle_event(s, ctx, {"type": "call.completed", "resource": {"id": "AC9", "type": "call"}})
        await s.commit()
        assert res == "created"
        assert (await s.scalar(select(PhoneCall))).student_id == sid


async def test_quo_webhook_endpoint(ctx, team):
    ctx.config = ctx.config.__class__(**{**ctx.config.__dict__, "quo_webhook_secret": None})
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        body = json.dumps(call_event()).encode()
        r = await client.post("/webhooks/quo", data=body, headers=legacy_headers(body))
        assert r.status == 404  # sozlanmagan
        ctx.config = ctx.config.__class__(**{**ctx.config.__dict__, "quo_webhook_secret": SECRET})
        r = await client.post("/webhooks/quo", data=body, headers={"openphone-signature": "hmac;1;1;x"})
        assert r.status == 401
        r = await client.post("/webhooks/quo", data=body, headers=legacy_headers(body))
        assert r.status == 200 and (await r.json())["result"] == "created"
    finally:
        await client.close()


# ================================================================ lidlar jadvali
def test_sheet_links():
    sid = "1AbC-dEf_123"
    assert leadfeed.csv_url(f"https://docs.google.com/spreadsheets/d/{sid}/edit?usp=sharing#gid=42") == \
        f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv&gid=42"
    assert leadfeed.csv_url(f"https://docs.google.com/spreadsheets/d/{sid}/edit") == \
        f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
    assert leadfeed.csv_url("https://docs.google.com/spreadsheets/d/e/2PACX-x1/pubhtml?gid=7&single=true") == \
        "https://docs.google.com/spreadsheets/d/e/2PACX-x1/pub?output=csv&gid=7"
    assert leadfeed.csv_url("https://drive.google.com/file/d/FILE1/view?usp=sharing") == \
        "https://drive.google.com/uc?export=download&id=FILE1"
    assert leadfeed.csv_url("https://example.com/leads.csv") == "https://example.com/leads.csv"
    with pytest.raises(ValueError, match="Google Docs"):
        leadfeed.csv_url("https://docs.google.com/document/d/abc/edit")
    with pytest.raises(ValueError):
        leadfeed.csv_url("ftp://example.com/x.csv")


def test_meta_export_utf16_and_detect():
    text = ("id\tcreated_time\tad_id\tad_name\tadset_name\tcampaign_name\tform_name\tis_organic\tplatform\t"
            "qaysi_kurs_sizga_kerak?\tfull_name\tphone_number\n"
            "l:111\t2026-12-01T14:23:11+05:00\tag:1\tReels A\tUSA 25-45\tTruck Dec\tAnketa 1\tfalse\tig\t"
            "Truck Drivers\tAli Valiyev\tp:+19175550101\n")
    headers, rows = leadfeed.parse_csv(b"\xff\xfe" + text.encode("utf-16-le"))
    m = leadfeed.detect(headers)
    assert m == {"name": "full_name", "phone": "phone_number", "date": "created_time", "campaign": "campaign_name",
                 "adset": "adset_name", "ad": "ad_name", "form": "form_name", "platform": "platform", "id": "id"}
    assert rows[0]["phone_number"] == "p:+19175550101"
    # o'zbekcha Google Forms jadvali
    h2, _ = leadfeed.parse_csv("Отметка времени;Ismingiz;Telefon raqamingiz;Qaysi shtat\n".encode())
    assert leadfeed.detect(h2) == {"date": "Отметка времени", "name": "Ismingiz", "phone": "Telefon raqamingiz",
                                   "state": "Qaysi shtat"}


@pytest.mark.parametrize("raw,expected", [
    ("2026-12-01T14:23:11+05:00", datetime(2026, 12, 1, 9, 23, 11)),
    ("12/15/2026, 4:55:55 PM", datetime(2026, 12, 15, 11, 55, 55)),  # Google Sheets sana formati (AM/PM)
    ("12/16/2026, 12:39:17 AM", datetime(2026, 12, 15, 19, 39, 17)),
    ("2026-12-01T09:23:11+0000", datetime(2026, 12, 1, 9, 23, 11)),
    ("01.12.2026 14:23:11", datetime(2026, 12, 1, 9, 23, 11)),  # Toshkent vaqti
    ("12/1/2026 14:23:11", datetime(2026, 12, 1, 9, 23, 11)),  # AQSh: oy/kun
    ("25/12/2026", datetime(2026, 12, 24, 19, 0)),
    ("bugun", None), ("", None)])
def test_parse_date(raw, expected):
    assert leadfeed.parse_date(raw, "Asia/Tashkent") == expected


SHEET = ("Timestamp,Full name,Phone,Campaign,Ad set,Ad,Platform,Qaysi kurs?\n"
         "2026-11-20 10:00,Eski Lid,+1 917 555 0001,Truck Nov,A,R1,ig,Truck\n")


async def make_feed(ctx, owner_id, **kw) -> int:
    async with ctx.sessionmaker() as s:
        f = LeadFeed(title="Instagram dekabr", url="https://docs.google.com/spreadsheets/d/X/edit", source="Instagram",
                     created_by_id=owner_id, **kw)
        s.add(f)
        await s.commit()
        return f.id


async def run_sync(ctx, fid, data: str, now=None) -> dict:
    async with ctx.sessionmaker() as s:
        res = await leadfeed.sync(s, ctx, await s.get(LeadFeed, fid), now, data=data.encode())
        await s.commit()
        return res


async def test_sheet_sync_creates_leads(ctx, team):
    lost = await new_lead(ctx, team, name="Qaytgan", phone="+13475550002", sales_id=team["sales"])
    async with ctx.sessionmaker() as s:
        (await s.get(User, lost)).status = StudentStatus.LOST
        await s.commit()
    fid = await make_feed(ctx, team["owner"])
    # 1) birinchi o'qish: jadvaldagi eski qatorlar faqat statistikaga (sotuvchilarga eski lidlar tushmaydi)
    res = await run_sync(ctx, fid, SHEET)
    assert res["ok"] and res["history"] == 1 and res["new"] == 0
    # 2) targetolog yangi anketalarni qo'shdi
    sheet = SHEET + ("2026-12-02 11:00,Yangi Lid,p:+19175550003,Truck Dec,B,R2,ig,Truck\n"
                     "2026-12-02 11:05,Takror,+1 347 555 0002,Truck Dec,B,R2,fb,\n"
                     "2026-12-02 11:06,Telefonsiz,,Truck Dec,B,R3,ig,\n"
                     ",,,,,,,\n")
    res = await run_sync(ctx, fid, sheet)
    assert (res["new"], res["duplicate"], res["no_phone"], res["history"]) == (1, 1, 1, 0)
    assert (await run_sync(ctx, fid, sheet))["new"] == 0  # qayta o'qilsa — takrorlanmaydi
    async with ctx.sessionmaker() as s:
        st = await s.scalar(select(User).where(User.full_name == "Yangi Lid"))
        assert (st.status, st.source, st.phone, st.sales_id) == (StudentStatus.LEAD, "Instagram", "+19175550003", None)
        row = await s.scalar(select(LeadRow).where(LeadRow.student_id == st.id))
        assert (row.campaign, row.adset, row.ad, row.platform) == ("Truck Dec", "B", "R2", "Instagram")
        assert row.answers is None  # «Qaysi kurs?» — kurs ustuni: lidga kurs biriktirildi
        assert (await s.get(Course, st.course_id)).code == "truck"
        assert row.submitted_at == datetime(2026, 12, 2, 6, 0)
        assert await s.scalar(select(Task).where(Task.ref == f"lead:{st.id}:new"))
        back = await s.scalar(select(Task).where(Task.kind == "lead_back"))
        assert back.assignee_id == team["sales"] and back.student_id == lost
        assert await s.scalar(select(func.count(User.id)).where(User.full_name == "Takror")) == 0
        origin = await leadfeed.lead_origin(s, st.id)
        assert origin[0]["campaign"] == "Truck Dec" and origin[0]["source"] == "Instagram"


async def test_import_existing_and_bad_sheet(ctx, team):
    fid = await make_feed(ctx, team["owner"], import_existing=True)
    assert (await run_sync(ctx, fid, SHEET))["new"] == 1
    fid2 = await make_feed(ctx, team["owner"])
    res = await run_sync(ctx, fid2, "a,b\n1,2\n")
    assert not res["ok"] and "ustun" in res["error"]
    async with ctx.sessionmaker() as s:
        assert (await s.get(LeadFeed, fid2)).last_error
    assert "Havolaga ega har kim" in leadfeed._closed_msg("https://docs.google.com/x")


async def test_marketing_stats(ctx, team):
    now = utcnow()
    fid = await make_feed(ctx, team["owner"], import_existing=True)
    day = (now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
    sheet = ("created_time,full_name,phone_number,campaign_name,ad_name\n"
             f"{day},A One,+19175551001,Camp A,Ad 1\n{day},B Two,+19175551002,Camp A,Ad 2\n"
             f"{day},C Three,+19175551003,Camp B,Ad 3\n")
    await run_sync(ctx, fid, sheet, now)
    async with ctx.sessionmaker() as s:
        await crm_inbox.job(s, ctx)  # serverda har 20 soniyada: lid to'lovdan ancha oldin voronkada
        a = await s.scalar(select(User).where(User.full_name == "A One"))
        a.sales_id, a.claimed_at, a.contacted_at, a.reached_at = team["sales"], now, a.created_at + timedelta(minutes=12), now
        a.status = StudentStatus.AGREED
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        s.add(Lesson(student_id=a.id, teacher_id=team["teacher"], kind="trial", status="done", starts_at=now))
        teacher, sales, admin = [await s.get(User, team[k]) for k in ("teacher", "sales", "admin")]
        enr = await payments.create_enrollment(s, ctx, a, course, 3, teacher, sales)
        pay = await payments.create_payment(s, ctx, a, enr, 1, "zelle", a, now=now)
        await payments.confirm_payment(s, ctx, pay, admin, now=now)
        pay.audited_at = now  # Zelle — rahbar tekshirgach sotuv sanaladi
        await people.create_person(s, Role.STUDENT, "Botdan", None, source="Telegram")  # boshqa manbadan lid
        await s.commit()
        await crm_inbox.job(s, ctx)  # hisob voronkadagi lidlardan: bosh sahifadagi bilan bitta
        await s.commit()
        st = await leadfeed.stats(s, ctx, "7d")
    assert st["total"]["leads"] == 4 and st["total"]["paid"] == 1 and st["total"]["trial"] == 1
    assert {r["key"]: r["leads"] for r in st["by"]["campaign"]} == {"Camp A": 2, "Camp B": 1, "—": 1}
    assert {r["key"] for r in st["by"]["source"]} == {"Instagram", "Telegram"}
    assert st["median_response_min"] == 12
    assert sum(d["total"] for d in st["series"]) == 4 and len(st["series"]) == 7
    assert st["series_keys"][0] == "Instagram"
    durdona = next(m for m in st["managers"] if m["name"] == "Durdona")
    assert (durdona["leads"], durdona["paid"], durdona["fast"], durdona["conv"]) == (1, 1, 1, 100)
    only = await _stats(ctx, "7d", "Telegram")
    assert only["total"]["leads"] == 1
    month = await _stats(ctx, f"{now:%Y-%m}")
    assert month["spend"] == 0 and month["label"] == f"{now:%Y-%m}"


async def _stats(ctx, period, source=None):
    async with ctx.sessionmaker() as s:
        return await leadfeed.stats(s, ctx, period, source)


async def test_growth_api(ctx, team, monkeypatch):
    async def fake_fetch(url):
        assert "export?format=csv" in leadfeed.csv_url(url)
        return SHEET.encode()

    monkeypatch.setattr(leadfeed, "fetch", fake_fetch)
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        url = "https://docs.google.com/spreadsheets/d/SHEET1/edit#gid=0"
        status, p = await call(client, 1001, "leadfeeds/preview", {"url": url})
        assert status == 200 and p["mapping"]["phone"] == "Phone" and p["rows"] == 1 and not p["missing"]
        status, _ = await call(client, 2002, "leadfeeds/preview", {"url": url})
        assert status == 403  # sotuvchi jadval ulay olmaydi
        status, r = await call(client, 1001, "leadfeeds", {"url": url, "title": "IG", "source": "Instagram"})
        assert status == 200 and r["sync"]["history"] == 1 and r["feed"]["counts"] == {"history": 1}
        fid = r["feed"]["id"]
        status, r = await call(client, 2001, f"leadfeeds/{fid}", {"mapping": {"campaign": ""}})
        assert status == 200 and "campaign" not in r["feed"]["mapping"]
        status, r = await call(client, 1001, "leadfeeds", {"url": "https://docs.google.com/document/d/x/edit"})
        assert status == 400 and "Google Docs" in r["error"]
        status, m = await call(client, 1001, "marketing?period=30d")
        assert status == 200 and m["feeds"][0]["title"] == "IG"
        assert (await call(client, 2002, "marketing"))[0] == 403
        status, q = await call(client, 1001, "quo/status")
        assert status == 200 and q["webhook_secret"] is False and q["users"] == []
        status, q = await call(client, 1001, "quo/check", {})
        assert status == 400 and "QUO_API_KEY" in q["error"]
        sid = await new_lead(ctx, team, sales_id=team["sales"])
        status, c = await call(client, 2002, f"students/{sid}/contact")
        assert status == 200 and c == {"calls": [], "origin": [], "quo": False, "twilio": False}
        async with ctx.sessionmaker() as s:  # lidlar ro'yxatida qo'ng'iroqlar soni ko'rinadi
            s.add(PhoneCall(quo_id="ACX1", direction="outgoing", status="completed", client_number="+19175550111",
                            student_id=sid, started_at=utcnow(), duration_s=60))
            await s.commit()
        status, ls = await call(client, 2002, "sales/leads")
        assert status == 200 and next(x for x in ls["leads"] if x["id"] == sid)["calls"] == 1
        status, _ = await call(client, 1001, f"leadfeeds/{fid}/delete", {})
        status, lst = await call(client, 1001, "leadfeeds")
        assert lst["feeds"] == []
    finally:
        await client.close()


# ================================================================ targetolog (marketing) roli
async def test_marketer_role(ctx, team, monkeypatch):
    async def fake_fetch(url):
        return SHEET.encode()

    monkeypatch.setattr(leadfeed, "fetch", fake_fetch)
    async with ctx.sessionmaker() as s:
        from .conftest import make_staff

        mk = await make_staff(s, Role.MARKETING, "Sardor Target", 2007)
        await s.commit()
    assert Role.MARKETING in Role.STAFF
    sid = await new_lead(ctx, team, sales_id=team["sales"])
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        status, me = await call(client, 2007, "me")
        assert status == 200 and me["user"]["role"] == "marketing"
        # marketing statistikasi va lid jadvallari — to'liq
        url = "https://docs.google.com/spreadsheets/d/SHEET9/edit"
        assert (await call(client, 2007, "marketing?period=7d"))[0] == 200
        assert (await call(client, 2007, "leadfeeds/preview", {"url": url}))[0] == 200
        status, r = await call(client, 2007, "leadfeeds", {"url": url, "title": "IG", "source": "TikTok"})
        assert status == 200 and r["feed"]["source"] == "TikTok"
        fid = r["feed"]["id"]
        assert (await call(client, 2007, f"leadfeeds/{fid}", {"title": "IG yangi"}))[0] == 200
        assert (await call(client, 2007, f"leadfeeds/{fid}/sync", {}))[0] == 200
        status, lst = await call(client, 2007, "leadfeeds")
        assert status == 200 and lst["feeds"][0]["title"] == "IG yangi"
        # reklama xarajati: kiritadi, ko'radi, o'chiradi (manbani o'zi yozadi)
        status, a = await call(client, 2007, "analytics/ads", {"source": "TikTok", "usd": "150", "note": "dekabr"})
        assert status == 200
        status, rep = await call(client, 2007, "analytics/ads")
        assert status == 200 and rep["total"]["spend"] == 15000
        assert (await call(client, 2007, f"analytics/ads/{a['id']}/delete", {}))[0] == 200
        assert (await call(client, 2007, f"leadfeeds/{fid}/delete", {}))[0] == 200
        # moliya, LTV, o'quvchi kontaktlari, Quo sozlamalari, xodimlar — yopiq
        for path in ("analytics/ltv", "quo/status", f"students/{sid}/contact", "sales/leads", "finance", "people",
                     "students", "payments"):
            assert (await call(client, 2007, path))[0] == 403, path
        assert (await call(client, 2007, "people", {"role": "sales", "name": "X Y"}))[0] == 403
        # rahbar targetolog taklif qila oladi
        status, d = await call(client, 1001, "people")
        assert "marketing" in {x["role"] for x in d["roles"]}
        status, inv = await call(client, 1001, "people", {"role": "marketing", "name": "Yangi Target"})
        assert status == 200 and inv["invite"]
    finally:
        await client.close()
    async with ctx.sessionmaker() as s:
        text = await leadfeed.digest(s, ctx)
        assert "Marketing" in text and "Oxirgi 7 kun" in text and mk.id


async def test_marketing_digest_scheduled(ctx, team, monkeypatch):
    from lisanbot.models import JobRun, Outbox
    from lisanbot.scheduler import Scheduler
    from lisanbot.services import integrations

    from .conftest import make_staff

    async def no_fx(session):
        return None

    monkeypatch.setattr(integrations, "update_fx", no_fx)
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.MARKETING, "Sardor Target", 2007)
        await s.commit()
    now = datetime(2026, 12, 2, 4, 5)  # 09:05 Toshkent
    fid = await make_feed(ctx, team["owner"], import_existing=True)
    await run_sync(ctx, fid, "created_time,full_name,phone_number,campaign_name\n"
                             "2026-12-01 15:00,A One,+19175551001,Camp A\n", now)
    async with ctx.sessionmaker() as s:
        await crm_inbox.job(s, ctx)  # serverda har 20 soniyada
        await s.commit()
    sch = Scheduler(ctx)
    await sch.tick(now)
    await sch.tick(now)  # ikkinchi marta yuborilmaydi
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(JobRun).where(JobRun.name == "marketing_digest"))
        sent = [o for o in await s.scalars(select(Outbox)) if (o.dedup_key or "").startswith("mkdigest:")]
        assert len(sent) == 1 and sent[0].chat_id == 2007
        assert "Camp A" in sent[0].text and "Kecha (1-dekabr): <b>1</b> ta lid" in sent[0].text


async def test_marketing_stats_one_lead_per_person(ctx, team):
    """Bir odam — bitta lid: qo'lda qo'shilgan + jadvalda ikki marta + jadval ikkinchi marta ulangan → 1 lid."""
    now = utcnow()
    async with ctx.sessionmaker() as s:
        await people.create_person(s, Role.STUDENT, "Qo'lda P", None, phone="+19175552001", source="Instagram")
        await people.create_person(s, Role.STUDENT, "Faqat qo'lda", None, phone="+19175552009", source="Instagram")
        await s.commit()
    d1, d2 = [(now - timedelta(days=k)).strftime("%Y-%m-%d %H:%M") for k in (2, 1)]
    sheet = ("created_time,full_name,phone_number,campaign_name\n"
             f"{d1},P,+19175552001,Camp A\n{d2},P,+19175552001,Camp A\n{d2},Q,+19175552002,Camp B\n"
             f"{d2},Raqamsiz,,Camp B\n")
    await run_sync(ctx, await make_feed(ctx, team["owner"], import_existing=True), sheet, now)
    async with ctx.sessionmaker() as s:  # o'sha jadval yana ulandi (nusxa): eski qatorlar «history»
        f2 = LeadFeed(title="Instagram nusxa", url="https://docs.google.com/spreadsheets/d/X/edit#gid=0",
                      source="Instagram", created_by_id=team["owner"])
        s.add(f2)
        await s.commit()
        fid2 = f2.id
    await run_sync(ctx, fid2, sheet, now)
    async with ctx.sessionmaker() as s:
        await crm_inbox.job(s, ctx)
        await s.commit()
    st = await _stats(ctx, "7d")
    t = st["total"]
    # P, Q, faqat qo'lda qo'shilgan — 3 lid; takroriy va raqamsiz anketa lid emas, alohida ko'rsatiladi
    assert (t["leads"], t["dup"], t["bad"]) == (3, 2, 1)
    assert {r["key"]: r["leads"] for r in st["by"]["via"]} == {"Lid formasi (jadval)": 2, "Platforma": 1}
    assert {r["key"]: (r["leads"], r["dup"]) for r in st["by"]["campaign"]} == {"Camp A": (1, 2), "Camp B": (1, 0), "—": (1, 0)}


# ================================================================ bir jadvalda bir nechta varaq (Meta formalari + Landing)
def book(tabs: dict[str, list[list]]) -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in tabs.items():
        ws = wb.create_sheet(title)
        for r in rows:
            ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


META_H = ["id", "created_time", "ad_name", "adset_name", "campaign_name", "form_name", "is_organic", "platform",
          "ingliz_tili_sizga_nima_uchun_kerak?", "ismingizni_yozing", "phone_number", "lead_status"]
LAND_H = ["Time (CT)", "Name", "Phone", "Course", "Campaign", "Ad", "Source", "Medium", "Page", "Event ID"]
PAGE = ("https://example-landing.app/?course=citizenship&utm_source=meta&utm_medium=paid&utm_campaign=Web+Dec"
        "&utm_term=Broad+%7C+US&utm_content=Citizenship+Motion&fbclid=abc")


def test_sheet_links_whole_book():
    sid = "1AbC-dEf_123"
    assert leadfeed.xlsx_url(f"https://docs.google.com/spreadsheets/d/{sid}/edit?usp=sharing") == \
        f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx"
    assert leadfeed.xlsx_url("https://docs.google.com/spreadsheets/d/e/2PACX-x1/pubhtml") == \
        "https://docs.google.com/spreadsheets/d/e/2PACX-x1/pub?output=xlsx"
    assert leadfeed.xlsx_url(f"https://docs.google.com/spreadsheets/d/{sid}/edit#gid=42") is None  # bitta varaq
    assert leadfeed.xlsx_url("https://example.com/leads.csv") is None
    assert leadfeed.header_tz("Time (CT)", "Asia/Tashkent") == "America/Chicago"
    assert leadfeed.header_tz("Sana", "Asia/Tashkent") == "Asia/Tashkent"


async def test_sheet_download_reads_whole_streamed_file(monkeypatch):
    """Google jadvalni bo'laklab yuboradi: fayl oxirigacha o'qilishi kerak (avval faqat 1-bo'lak olinib,
    «Jadval faylini o'qib bo'lmadi (XLSX)» xatosi chiqardi). Kesilgan XLSX kelsa — CSV ga qaytiladi."""
    import asyncio

    from aiohttp import web

    rows = [["Name", "Phone"]] + [[f"Test {i}", f"+1 555 01{i:05d}"] for i in range(6000)]
    data = book({"Landing": rows})
    assert len(data) > 3 * 16384
    served = {"cut": False}

    async def handler(request):
        resp = web.StreamResponse()
        await resp.prepare(request)
        body = data[:20000] if served["cut"] and request.path.endswith(".xlsx") else data
        if request.path.endswith(".csv"):
            body = "\n".join(",".join(r) for r in rows[:3]).encode()
        for i in range(0, len(body), 8192):
            await resp.write(body[i:i + 8192])
            await asyncio.sleep(0.002)
        await resp.write_eof()
        return resp

    app = web.Application()
    app.router.add_get("/{name}", handler)
    server = TestServer(app)
    await server.start_server()

    async def public(host):
        return None

    monkeypatch.setattr(leadfeed, "_public_host", public)
    try:
        got = await leadfeed._download(str(server.make_url("/book.xlsx")), leadfeed.MAX_XLSX)
        assert got == data
        [(title, headers, parsed)] = leadfeed.parse_book(got)
        assert title == "Landing" and headers == ["Name", "Phone"] and len(parsed) == 6000
        with pytest.raises(ValueError, match="juda katta"):
            await leadfeed._download(str(server.make_url("/book.xlsx")), 30000)
        served["cut"] = True  # yarim XLSX — butun kitob o'rniga bitta varaq (CSV)
        monkeypatch.setattr(leadfeed, "xlsx_url", lambda url: str(server.make_url("/book.xlsx")))
        monkeypatch.setattr(leadfeed, "csv_url", lambda url: str(server.make_url("/sheet.csv")))
        [(title, headers, parsed)] = leadfeed.parse_book(await leadfeed.fetch_book("https://docs.google.com/x"))
        assert title is None and len(parsed) == 2
    finally:
        await server.close()


async def test_sheet_reads_every_tab_and_new_landing_tab(ctx, team):
    """Jadvalga keyin «Landing» (sayt formasi) varag'i qo'shildi — u ham o'qiladi, kurs va CT vaqti bilan."""
    now = datetime(2026, 12, 20, 12, 0)
    fid = await make_feed(ctx, team["owner"])
    tab1 = [META_H, ["l:1", "2026-12-04T12:32:18-05:00", "TruckA", "Trucking", "Lisan | Leads | Dec",
                     "New lead form DEC 1.0", "false", "ig", "truck_driving_uchun_", "Eski Anketa", "p:+14125550101",
                     "CREATED"]]
    # 1) server avval faqat birinchi varaqni o'qib kelgan (eski tartib, CSV)
    csv_text = "\n".join(",".join(r) for r in tab1) + "\n"
    assert (await run_sync(ctx, fid, csv_text, now - timedelta(days=10)))["history"] == 1

    # 2) endi butun jadval: birinchi varaqqa yangi anketa, yangi Citizenship formasi va Landing varag'i
    tab1.append(["l:2", "2026-12-19T10:00:00-05:00", "TruckB", "Trucking", "Lisan | Leads | Dec",
                 "New lead form DEC 1.0", "false", "fb", "truck_driving_uchun_", "Yangi Truck", "p:+14125550102",
                 "CREATED"])
    cit = [META_H[:8] + ["citizenship_interview'ga_tayyorlanmoqchimisiz?", "ismingizni_yozing", "phone_number"],
           ["l:3", "2026-12-18T18:54:29-05:00", "CitH3", "Citizenship", "Lisan | Leads | Dec",
            "DEC CITIZENSHIP LEAD FORM 2.0", "false", "ig", "ha,_imtihonga_tayyorlanishim_kerak", "Fuqaro Lid",
            "p:+12245550103"]]
    land = [LAND_H,
            [datetime(2026, 12, 15, 16, 55, 55), "Guli Test", "+14195550104", "Citizenship", "Web Dec",
             "Citizenship Motion", "meta", "paid", PAGE, "lead_1"],
            [datetime(2026, 12, 16, 0, 39, 17), "Muxtor Test", "+13235550105", "English for Truck Drivers", "Web Dec",
             "Truck Motion", "meta", "paid", PAGE.replace("citizenship", "truck"), "lead_2"],
            [datetime(2026, 11, 20, 9, 0), "Juda Eski", "+13235550106", "General English", "Web Nov", "X", "meta",
             "paid", "", "lead_0"],
            [datetime(2026, 12, 17, 9, 0), "Takror Truck", "+14125550102", "General English", "Web Dec", "Y", "meta",
             "paid", "", "lead_3"]]
    report = [["Oy", "Jami"], ["Dekabr", 34]]
    data = book({"New lead form DEC 1.0": tab1, "DEC CITIZENSHIP LEAD FORM 2.0": cit, "Landing": land,
                 "Hisobot": report})
    async with ctx.sessionmaker() as s:
        res = await leadfeed.sync(s, ctx, await s.get(LeadFeed, fid), now, data=data)
        await s.commit()
    assert res["ok"] and res["tabs"] == 3
    # yangi: birinchi varaqdagi 1, Citizenship 1, Landing 2 (14 kundan eskisi — statistikaga, takror raqam — takror)
    assert (res["new"], res["history"], res["duplicate"]) == (4, 1, 1), res
    async with ctx.sessionmaker() as s:
        codes = {}
        for name in ("Yangi Truck", "Fuqaro Lid", "Guli Test", "Muxtor Test"):
            u = await s.scalar(select(User).where(User.full_name == name))
            codes[name] = (await s.get(Course, u.course_id)).code if u.course_id else None
            assert await s.scalar(select(Task).where(Task.ref == f"lead:{u.id}:new"))
        assert codes == {"Yangi Truck": "truck", "Fuqaro Lid": "citizenship", "Guli Test": "citizenship",
                         "Muxtor Test": "truck"}
        assert await s.scalar(select(func.count(User.id)).where(User.full_name == "Juda Eski")) == 0
        guli = await s.scalar(select(User).where(User.full_name == "Guli Test"))
        row = await s.scalar(select(LeadRow).where(LeadRow.student_id == guli.id))
        assert row.submitted_at == datetime(2026, 12, 15, 22, 55, 55)  # 4:55 PM Chicago = 22:55 UTC
        assert (row.form, row.campaign, row.ad, row.adset, row.platform) == (
            "Landing", "Web Dec", "Citizenship Motion", "Broad | US", "Meta")
        assert not row.answers  # sahifa havolasi, «paid» — texnik ustunlar
        f = await s.get(LeadFeed, fid)
        assert [(t["title"], t["ok"]) for t in f.tabs] == [
            ("New lead form DEC 1.0", True), ("DEC CITIZENSHIP LEAD FORM 2.0", True), ("Landing", True),
            ("Hisobot", False)]
        j = await leadfeed.feed_json(s, f)
        assert j["all_tabs"] and j["mapping"]["phone"] == "phone_number" and len(j["tabs"]) == 4
    # qayta o'qilsa — hech narsa takrorlanmaydi
    async with ctx.sessionmaker() as s:
        res = await leadfeed.sync(s, ctx, await s.get(LeadFeed, fid), now + timedelta(minutes=5), data=data)
        await s.commit()
    assert res["new"] == 0 and res["duplicate"] == 0

    # 3) Landing'ga keyin kelgan anketa — darhol lid (yangi varaq emas, eski sana cheklovi yo'q)
    land.append([datetime(2026, 12, 20, 5, 0), "Kech Lid", "+13235550107", "Nursing", "Web Dec", "N", "meta", "paid",
                 "", "lead_4"])
    data = book({"New lead form DEC 1.0": tab1, "DEC CITIZENSHIP LEAD FORM 2.0": cit, "Landing": land})
    async with ctx.sessionmaker() as s:
        res = await leadfeed.sync(s, ctx, await s.get(LeadFeed, fid), now + timedelta(hours=1), data=data)
        await s.commit()
        u = await s.scalar(select(User).where(User.full_name == "Kech Lid"))
        assert res["new"] == 1 and (await s.get(Course, u.course_id)).code == "nursing"


async def test_preview_lists_tabs(ctx, team):
    data = book({"Meta": [META_H, ["l:9", "2026-12-04T12:32:18-05:00", "A", "B", "C", "F", "false", "ig", "x", "Ali",
                                    "p:+14125550109", "CREATED"]],
                 "Landing": [LAND_H, [datetime(2026, 12, 15, 16, 0), "Vali", "+14195550110", "Citizenship", "W", "A",
                                      "meta", "paid", PAGE, "e1"]]})
    p = await leadfeed.preview("https://docs.google.com/spreadsheets/d/X/edit", data=data)
    assert [t["title"] for t in p["tabs"]] == ["Meta", "Landing"] and p["rows"] == 2
    assert p["mapping"]["phone"] == "phone_number" and {x["tab"] for x in p["sample"]} == {"Meta", "Landing"}
