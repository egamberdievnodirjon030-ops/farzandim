"""Instagram Direct (INSTAGRAM_TOKEN): soxta graph.instagram.com serveri bilan to'liq yo'l.

Tekshiriladi: o'zi ulanishi va obuna, webhooksiz xabarlar, ikki yo'ldan kelgan bir xabar, paneldan javob (uzun matn,
echo), 24 soatlik oyna, token uzaytirish va muhrlash, uzilish xabari, imzo, «Test» tugmasi, /privacy, doctor.
"""
from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import hmac
import json
from datetime import timedelta

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot import doctor
from lisanbot.domain.timeutil import utcnow
from lisanbot.models import CrmContact, CrmLead, CrmMessage, Outbox
from lisanbot.services import crm as C
from lisanbot.services import crm_inbox as I
from lisanbot.services import instagram as IG
from lisanbot.services.core import get_setting, put_setting
from lisanbot.web import build_app

from .conftest import OWNER_TG
from .test_webapp import call

ME = {"user_id": "1784001", "id": "9001", "username": "lisan.academy"}
KAMOLA = {"id": "IGU1", "username": "kamola_ny"}


def err(msg, code, sub=None, status=400):
    return web.json_response({"error": {"message": msg, "code": code, "error_subcode": sub}}, status=status)


class FakeInstagram:
    """graph.instagram.com: suhbatlar, xabarlar, token. ``fail[yo'l]`` — o'sha so'rovga xato."""

    def __init__(self):
        self.token, self.calls, self.sent, self.fail = "IGTOKEN1", [], [], {}
        self.convs: dict[str, dict] = {}
        self.nested = True
        self.on_send = None

    def add(self, cid, mid, frm, text, at, to=None):
        c = self.convs.setdefault(cid, {"messages": []})
        c["messages"].append({"id": mid, "from": frm, "to": {"data": [to or {"id": ME["user_id"], "username": ME["username"]}]},
                              "message": text, "created_time": at.strftime("%Y-%m-%dT%H:%M:%S+0000")})
        c["updated_time"] = c["messages"][-1]["created_time"]

    def _msg(self, m, fields):
        return dict(m) if "from" in fields else {"id": m["id"], "created_time": m["created_time"]}

    async def handle(self, req):
        path = req.path.strip("/").removeprefix("v26.0/")
        self.calls.append((req.method, path, dict(req.query)))
        if req.query.get("access_token") != self.token:
            return err("Error validating access token: Session has expired", 190)
        if path in self.fail:
            return err(*self.fail[path])
        if path == "refresh_access_token":
            self.token = "IGTOKEN2"
            return web.json_response({"access_token": "IGTOKEN2", "token_type": "bearer", "expires_in": 5183944})
        if path == "me":
            return web.json_response(ME)
        if path == "me/subscribed_apps":
            return web.json_response({"success": True})
        if path == "me/conversations":
            rows = sorted(self.convs.items(), key=lambda x: x[1]["updated_time"], reverse=True)
            return web.json_response({"data": [{"id": k, "updated_time": v["updated_time"]} for k, v in rows]})
        if path == "me/messages":
            body = await req.json()
            assert len(body["message"]["text"].encode()) <= 1000
            self.sent.append((body["recipient"]["id"], body["message"]["text"]))
            if self.on_send:
                await self.on_send(body, f"out{len(self.sent)}")
            return web.json_response({"recipient_id": body["recipient"]["id"], "message_id": f"out{len(self.sent)}"})
        if path in self.convs:
            f = req.query["fields"]
            if "{" in f and not self.nested:
                return err("Syntax error in fields", 2500)
            return web.json_response({"id": path, "messages": {"data": [self._msg(m, f) for m in
                                                                        reversed(self.convs[path]["messages"])]}})
        for c in self.convs.values():
            for m in c["messages"]:
                if m["id"] == path:
                    return web.json_response(m)
        if path.startswith("IGU"):
            return web.json_response({"name": "Kamola Insta", "username": "kamola_ny", "id": path})
        return err("Unsupported get request", 100)


@pytest.fixture
async def ig(ctx):
    fake = FakeInstagram()
    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", fake.handle)
    srv = TestServer(app)
    await srv.start_server()
    ctx.config = dataclasses.replace(ctx.config, instagram_token="IGTOKEN1", instagram_app_secret="igsecret",
                                     instagram_graph_url=str(srv.make_url("")).rstrip("/"),
                                     public_base_url="https://lisan.example")
    IG._bad_last = 0.0
    I._sent.clear()
    yield fake
    await srv.close()


@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def tick(ctx, now=None):
    async with ctx.sessionmaker() as s:
        r = await IG.job(s, ctx, now)
        await s.commit()
    return r


async def hook(client, payload, secret="igsecret"):
    raw = json.dumps(payload).encode()
    sign = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return await client.post("/webhooks/meta", data=raw, headers={"X-Hub-Signature-256": sign})


def event(mid, frm, text, at, to=ME["user_id"], **msg):
    return {"object": "instagram", "entry": [{"id": ME["user_id"], "time": 1, "messaging": [
        {"sender": {"id": frm}, "recipient": {"id": to}, "timestamp": int(at.timestamp() * 1000) if at else None,
         "message": {"mid": mid, "text": text, **msg}}]}]}


def aware(d):
    from lisanbot.domain.timeutil import UTC

    return d.replace(tzinfo=UTC)


async def texts(ctx):
    async with ctx.sessionmaker() as s:
        rows = await s.scalars(select(CrmMessage).where(CrmMessage.channel == "ig").order_by(CrmMessage.created_at, CrmMessage.id))
        return [(m.direction, m.text, m.status) for m in rows]


# ================================================================ xabarlar
async def test_connects_itself_and_reads_new_messages_without_webhook(ctx, team, ig):
    old = utcnow() - timedelta(days=3)
    ig.add("CV0", "old1", {"id": "IGU0", "username": "eski"}, "Eski yozishma", old)
    r = await tick(ctx)
    assert r == {"new": 0}  # ulangan paytdan oldingi yozishmalar olib kelinmaydi
    assert ("POST", "me/subscribed_apps") in [c[:2] for c in ig.calls]
    now = utcnow()
    ig.add("CV1", "m1", KAMOLA, "Salom, kurs narxi qancha?", now)
    ig.add("CV1", "m2", KAMOLA, "Truck kursi kerak", now + timedelta(seconds=2))
    assert (await tick(ctx, now + timedelta(seconds=40)))["new"] == 2
    assert (await tick(ctx, now + timedelta(seconds=80)))["new"] == 0  # takror yozilmaydi
    async with ctx.sessionmaker() as s:
        sc = await C.load_schema(s, ctx.tz)
        lead = await s.scalar(select(CrmLead).where(CrmLead.channel == "ig"))
        assert await s.scalar(select(func.count()).select_from(CrmLead).where(CrmLead.channel == "ig")) == 1
        assert lead.name == "Kamola Insta" and lead.unread == 2 and sc.stages[lead.stage_id].kind == C.UNSORTED
        c = await s.get(CrmContact, lead.contact_id)
        assert c.ig_id == "IGU1" and c.instagram == "kamola_ny" and C.contact_json(c)["instagram"] == "kamola_ny"
        notes = [o.text for o in await s.scalars(select(Outbox)) if "Instagram" in (o.text or "")]
        assert notes and "Kamola Insta" in notes[0]
    # xodim telefonidan javob yozdi — yozishmaga qo'shiladi, o'qilmagan belgisi o'chadi
    ig.add("CV1", "m3", {"id": ME["user_id"], "username": ME["username"]}, "Assalomu alaykum!", now + timedelta(minutes=2), to=KAMOLA)
    await tick(ctx, now + timedelta(minutes=3))
    assert [x[:2] for x in await texts(ctx)] == [("in", "Salom, kurs narxi qancha?"), ("in", "Truck kursi kerak"), ("out", "Assalomu alaykum!")]
    async with ctx.sessionmaker() as s:
        assert (await s.scalar(select(CrmLead).where(CrmLead.channel == "ig"))).unread == 0


async def test_message_details_fallback_and_hidden_conversation(ctx, team, ig):
    """Meta ichma-ich maydonni bermasa — xabarlar bittalab o'qiladi; ko'rsatilmagan suhbat qolganini to'xtatmaydi."""
    await tick(ctx)
    ig.nested = False
    now = utcnow()
    ig.add("CV1", "m1", KAMOLA, "Birinchi", now)
    ig.add("CV2", "x1", {"id": "IGU2", "username": "boshqa"}, "Yashirin", now + timedelta(seconds=9))
    ig.fail["CV2"] = ("(#200) Requires instagram_business_manage_messages permission", 200)
    assert (await tick(ctx, now + timedelta(minutes=1)))["new"] == 1
    async with ctx.sessionmaker() as s:
        inf = await IG.info(s, ctx)
    assert inf["ok"] and "permission" in inf["denied"]  # sozlamalarda «ba'zi suhbatlar ko'rinmayapti» chiqadi
    n = len(ig.calls)
    await tick(ctx, now + timedelta(minutes=2))
    assert "CV2" not in [c[1] for c in ig.calls[n:]]  # har aylanishda qayta so'ralmaydi
    ig.fail.clear()
    assert (await tick(ctx, now + timedelta(minutes=40)))["new"] == 1  # ruxsat berildi — xabar yo'qolmagan
    async with ctx.sessionmaker() as s:
        assert (await IG.info(s, ctx))["denied"] is None


async def test_webhook_and_polling_write_a_message_once(ctx, team, ig, client):
    await tick(ctx)
    at = utcnow()
    assert (await hook(client, event("mid.w1", "IGU1", "Salom", aware(at)))).status == 200
    assert (await hook(client, event("mid.w1", "IGU1", "Salom", aware(at)))).status == 200  # Meta qayta yubordi
    ig.add("CV1", "boshqa-id", KAMOLA, "Salom", at)  # ro'yxatda shu xabarning ID si boshqacha
    r = await tick(ctx, at + timedelta(minutes=5))
    assert r["new"] == 0 and [x[:2] for x in await texts(ctx)] == [("in", "Salom")]
    async with ctx.sessionmaker() as s:
        assert (await IG.info(s, ctx))["live"] is True
    # webhook ishlab turibdi — suhbatlar har aylanishda emas, 3 daqiqada bir tekshiriladi
    n = len(ig.calls)
    await tick(ctx, at + timedelta(minutes=5, seconds=40))
    assert len(ig.calls) == n
    # xodimning telefondan yozgani (echo) — vaqti bilan
    await hook(client, event("mid.w2", ME["user_id"], "Narxi 100", aware(at + timedelta(seconds=30)), to="IGU1", is_echo=True))
    assert (await texts(ctx))[-1][:2] == ("out", "Narxi 100")


async def test_burst_from_a_new_person_opens_one_lead(ctx, team, ig, client):
    """Yangi odam ketma-ket besh xabar yozdi, Meta ularni bir paytda yubordi — bitta lid, besh xabar."""
    await tick(ctx)
    at = aware(utcnow())
    rs = await asyncio.gather(*(hook(client, event(f"b{i}", "IGU5", f"xabar {i}", at + timedelta(seconds=2 * i))) for i in range(5)))
    assert [r.status for r in rs] == [200] * 5
    async with ctx.sessionmaker() as s:
        leads = list(await s.scalars(select(CrmLead).where(CrmLead.channel == "ig")))
        assert len(leads) == 1 and leads[0].unread == 5
    assert [x[1] for x in await texts(ctx)] == [f"xabar {i}" for i in range(5)]


async def test_attachments_story_reply_ad_and_test_button(ctx, team, ig, client):
    await tick(ctx)
    at = aware(utcnow())
    p = event("a1", "IGU1", None, at, attachments=[{"type": "audio", "payload": {"url": "https://x"}}])
    p["entry"][0]["messaging"][0]["message"]["referral"] = {"ad_id": "77", "ads_context_data": {"ad_title": "Dekabr video"}}
    await hook(client, p)
    await hook(client, event("a2", "IGU1", "zo'r", at + timedelta(seconds=9), reply_to={"story": {"id": "1"}}))
    # Meta sahifasidagi «Test» tugmasi: ulanish belgilanadi, lekin lid ochilmaydi
    test = {"object": "instagram", "entry": [{"id": "0", "time": 1, "changes": [{"field": "messages", "value": {
        "sender": {"id": "12334"}, "recipient": {"id": "23245"}, "timestamp": "1527459824",
        "message": {"mid": "random_mid", "text": "random_text"}}}]}]}
    assert (await hook(client, test)).status == 200
    assert [x[1] for x in await texts(ctx)] == ["📎 Ovozli xabar (Instagram'da oching)", "Hikoyangizga javob: zo'r"]
    async with ctx.sessionmaker() as s:
        lead = await s.scalar(select(CrmLead).where(CrmLead.channel == "ig"))
        assert lead.utm == {"ad": "Dekabr video", "platform": "ig"}
        assert (await IG.info(s, ctx))["hook_test"]


async def test_webhook_accepts_either_secret_and_reports_wrong_one(ctx, team, ig, client):
    await tick(ctx)
    ctx.config = dataclasses.replace(ctx.config, meta_app_secret="appsecret")
    at = aware(utcnow())
    assert (await hook(client, event("s1", "IGU1", "bir", at), "igsecret")).status == 200
    assert (await hook(client, event("s2", "IGU1", "ikki", at + timedelta(seconds=9)), "appsecret")).status == 200
    assert (await hook(client, event("s3", "IGU1", "uch", at), "begona")).status == 403
    async with ctx.sessionmaker() as s:
        assert (await IG.info(s, ctx))["hook_bad"]
    await hook(client, event("s4", "IGU1", "to'rt", at + timedelta(seconds=20)))
    async with ctx.sessionmaker() as s:
        assert (await IG.info(s, ctx))["hook_bad"] is None  # to'g'ri imzo keldi — ogohlantirish o'chdi
    assert len(await texts(ctx)) == 3


# ================================================================ javob
async def _lead(ctx, client, at=None):
    await hook(client, event("in1", "IGU1", "Salom", aware(at or utcnow())))
    async with ctx.sessionmaker() as s:
        return await s.scalar(select(CrmLead.id).where(CrmLead.channel == "ig"))


async def test_reply_from_panel_long_text_and_echo(ctx, team, ig, client):
    await tick(ctx)
    lid = await _lead(ctx, client)
    _, d = await call(client, OWNER_TG, f"crm/leads/{lid}")
    assert d["reply"]["can"] and d["reply"]["via"] == "@lisan.academy" and d["reply"]["open"] == "https://ig.me/m/kamola_ny"

    async def echo(body, mid):  # Meta «echo»ni javobimiz bazaga yozilishidan oldin ham yuborib ulguradi
        r = await hook(client, event("echo-" + mid, ME["user_id"], body["message"]["text"], aware(utcnow()), to="IGU1", is_echo=True))
        assert r.status == 200
    ig.on_send = echo
    long = "Ассалому алайкум! " * 80  # kirill: 1000 belgidan kam emas, baytda ikki barobar
    status, r = await call(client, OWNER_TG, f"crm/leads/{lid}/send", {"text": long})
    assert status == 200 and r["ok"]
    assert len(ig.sent) == 3 and "".join(t + " " for _, t in ig.sent).strip() == long.strip()  # hech narsa yo'qolmadi
    out = [x for x in await texts(ctx) if x[0] == "out"]
    assert len(out) == 3 and all(x[2] == "ok" for x in out)  # echo'lar takror yozilmadi
    async with ctx.sessionmaker() as s:
        lead = await s.get(CrmLead, lid)
        assert lead.unread == 0 and lead.responsible_id == team["owner"]


async def test_reply_errors_are_explained_and_token_is_never_shown(ctx, team, ig, client, monkeypatch):
    await tick(ctx)
    lid = await _lead(ctx, client)
    ig.fail["me/messages"] = ("(#10) This message is sent outside of allowed window.", 10, 2534022)
    _, r = await call(client, OWNER_TG, f"crm/leads/{lid}/send", {"text": "Salom"})
    assert not r["ok"] and "24 soat" in r["error"]
    ctx.config = dataclasses.replace(ctx.config, instagram_graph_url="http://127.0.0.1:1")
    _, r = await call(client, OWNER_TG, f"crm/leads/{lid}/send", {"text": "Salom"})
    assert not r["ok"] and "ulanib bo'lmadi" in r["error"] and "IGTOKEN" not in r["error"]
    assert [x[2] for x in await texts(ctx)] == ["ok", "failed", "failed"]


async def test_reply_window_closes_after_24_hours(ctx, team, ig, client):
    await tick(ctx)
    lid = await _lead(ctx, client, utcnow() - timedelta(hours=25))
    _, d = await call(client, OWNER_TG, f"crm/leads/{lid}")
    assert d["reply"]["can"] is False and d["reply"]["late"] and "24 soat" in d["reply"]["why"]
    assert d["reply"]["open"] == "https://ig.me/m/kamola_ny"
    await hook(client, event("in2", "IGU1", "Yana men", aware(utcnow())))
    _, d = await call(client, OWNER_TG, f"crm/leads/{lid}")
    assert d["reply"]["can"] is True


def test_chunks():
    assert IG.chunks("  ") == [] and IG.chunks("salom") == ["salom"]
    parts = IG.chunks("ж" * 1201)
    assert [len(p.encode()) for p in parts] == [1000, 1000, 402]
    assert all(len(p.encode()) <= 1000 for p in IG.chunks("👍🏽 so'z " * 400))


# ================================================================ token
async def test_token_is_extended_and_sealed(ctx, team, ig):
    t0 = utcnow()
    await tick(ctx, t0)
    assert "refresh_access_token" not in [c[1] for c in ig.calls]  # Meta: token kamida 24 soatlik bo'lsin
    await tick(ctx, t0 + timedelta(hours=26))
    assert ig.token == "IGTOKEN2"
    async with ctx.sessionmaker() as s:
        st = await get_setting(s, IG.STATE_KEY)
        assert "IGTOKEN" not in json.dumps(st)  # bazada ochiq holda turmaydi
        assert await IG.token(s, ctx) == "IGTOKEN2"
        other = dataclasses.replace(ctx, config=dataclasses.replace(ctx.config, bot_token="999:BOSHQA"))
        assert IG.unseal(other, st["sealed"]) is None  # .env siz ochilmaydi
        assert IG.unseal(ctx, st["sealed"][:-6] + "AAAAAA") is None and IG.unseal(ctx, None) is None
        assert IG.expires(st) > t0 + timedelta(days=59)
    n = sum(c[1] == "refresh_access_token" for c in ig.calls)
    await tick(ctx, t0 + timedelta(hours=30))
    assert sum(c[1] == "refresh_access_token" for c in ig.calls) == n  # keyingisi bir haftadan keyin
    # .env ga yangi token yozildi — endi u ishlatiladi
    ig.token = "IGTOKEN9"
    ctx.config = dataclasses.replace(ctx.config, instagram_token="IGTOKEN9")
    assert (await tick(ctx, t0 + timedelta(hours=31))) == {"new": 0}


async def test_broken_token_alerts_once_and_recovers_without_losing_messages(ctx, team, ig):
    t0 = utcnow()
    await tick(ctx, t0)
    ig.token = "BEKOR"
    r = await tick(ctx, t0 + timedelta(minutes=1))
    assert r["error"] == "token"
    assert await tick(ctx, t0 + timedelta(minutes=2)) == {"wait": "token"}  # Meta har 40 soniyada bezovta qilinmaydi
    await tick(ctx, t0 + timedelta(minutes=12))
    async with ctx.sessionmaker() as s:
        rows = [o.text for o in await s.scalars(select(Outbox).where(Outbox.chat_id == OWNER_TG)) if "uzildi" in (o.text or "")]
        assert len(rows) == 1 and "INSTAGRAM_TOKEN" in rows[0]
        inf = await IG.info(s, ctx)
        assert not inf["ok"] and "INSTAGRAM_TOKEN" in inf["error"]
    ig.add("CV1", "m1", KAMOLA, "Uzilgan paytda yozdim", t0 + timedelta(minutes=5))
    ig.token = "IGTOKEN1"
    assert (await tick(ctx, t0 + timedelta(minutes=30)))["new"] == 1
    async with ctx.sessionmaker() as s:
        assert (await IG.info(s, ctx))["ok"]


@pytest.mark.parametrize(("msg", "code", "sub", "kind"), [
    ("API access blocked.", 200, 5258005, "blocked"), ("Error validating access token", 190, None, "token"),
    ("(#10) outside of allowed window", 10, 2534022, "window"), ("Application does not have permission", 10, None, "perm"),
    ("Service temporarily unavailable", 2, None, "net"), ("The requested user cannot be found.", 100, 2534014, "user"),
    ("Application request limit reached", 4, None, "rate"), ("Something", 100, None, "other")])
def test_error_kinds(msg, code, sub, kind):
    e = IG.IgError(msg, code, sub)
    assert e.kind == kind and e.text


# ================================================================ panel, sahifa, doctor
async def test_panel_button_and_settings_card(ctx, team, ig, client):
    status, _ = await call(client, 2002, "crm/settings/instagram", {})
    assert status == 403  # faqat ruxsati bor xodim
    status, r = await call(client, OWNER_TG, "crm/settings/instagram", {})
    assert status == 200 and r["ok"] and r["username"] == "lisan.academy" and len(r["steps"]) == 3
    _, st = await call(client, OWNER_TG, "crm/settings")
    inf = st["integrations"]["instagram"]
    assert inf["on"] and inf["ok"] and inf["username"] == "lisan.academy" and inf["expires"].endswith("Z")
    assert "IGTOKEN" not in json.dumps(st) and "igsecret" not in json.dumps(st)
    ig.fail["me/conversations"] = ("(#10) Application does not have permission for this action", 10)
    _, r = await call(client, OWNER_TG, "crm/settings/instagram", {})
    assert not r["ok"] and [x["ok"] for x in r["steps"]] == [True, True, False] and "ruxsat" in r["steps"][2]["error"]
    ctx.config = dataclasses.replace(ctx.config, instagram_token=None)
    status, r = await call(client, OWNER_TG, "crm/settings/instagram", {})
    assert status == 400 and "INSTAGRAM_TOKEN" in r["error"]
    assert await tick(ctx) == {}


async def test_page_token_path_still_works_when_instagram_is_direct(ctx, team, ig, client, monkeypatch):
    """Ikkalasi ham yozilgan: Instagram o'z tokeni bilan, sahifa orqali faqat Messenger ulanadi."""
    ctx.config = dataclasses.replace(ctx.config, meta_app_secret="appsecret", meta_page_token="PAGETOKEN")

    async def raw(_ctx, method, path, token, **q):
        return {"app": {"id": "111", "name": "Lisan"}, "me": {"id": "222", "name": "Lisan Academy"}}.get(path, {"success": True})
    monkeypatch.setattr(I, "_graph_raw", raw)
    _, r = await call(client, OWNER_TG, "crm/settings/meta_connect", {})
    assert r["ok"] and [x["title"] for x in r["steps"]] == ["Webhook: Messenger (sahifa xabarlari)", "Sahifa «Lisan Academy» ilovaga obuna"]


async def test_privacy_page_is_public(ctx, client):
    r = await client.get("/privacy")
    t = await r.text()
    assert r.status == 200 and 'id="delete"' in t and "Privacy Policy" in t and "Maxfiylik siyosati" in t
    assert "@lisan_test_bot" in t


async def test_doctor_instagram(ctx, team, ig, capsys):
    async def run():
        r = doctor.Report()
        await doctor.check_instagram(r, ctx.config, ctx.sessionmaker)
        out = capsys.readouterr().out
        assert "IGTOKEN" not in out
        return r.failed, out
    failed, out = await run()
    assert not failed and "@lisan.academy ulandi" in out and "webhook hali kelmagan" in out
    async with ctx.sessionmaker() as s:
        await put_setting(s, IG.HOOK_KEY, {"at": utcnow().isoformat(timespec="seconds")})
        await s.commit()
    failed, out = await run()
    assert not failed and "webhook" not in out
    ig.token = "BEKOR"
    failed, out = await run()
    assert failed and "INSTAGRAM_TOKEN" in out
    # sahifa tokeni bo'lmasa ham xato emas — Instagram alohida ulangan
    r = doctor.Report()
    await doctor.check_meta(r, dataclasses.replace(ctx.config, meta_app_secret="s"))
    assert not r.failed and "Messenger" in capsys.readouterr().out
