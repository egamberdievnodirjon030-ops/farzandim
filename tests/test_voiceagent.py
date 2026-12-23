"""Ovozli yordamchi (ElevenLabs Agents): yaratish, yangilash, suhbat → lid va vazifa, panel. Soxta ElevenLabs bilan."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, timedelta
from urllib.parse import quote

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import (
    CallReview,
    Course,
    CrmContact,
    CrmLead,
    CrmNote,
    Outbox,
    PhoneCall,
    Role,
    Task,
    User,
)
from lisanbot.services import callai, crm, crm_inbox, people, quo
from lisanbot.services import voiceagent as va
from lisanbot.services.core import get_setting, put_setting
from lisanbot.web import build_app

from .test_webapp import call

PHONE = "+12125550177"


def conv(cid="conv_1", number=PHONE, at=None, dur=84, lines=None, **data) -> dict:
    lines = lines if lines is not None else [
        ("agent", "Assalomu alaykum! Lisan Academy."), ("user", "Truck kursi qancha turadi?"),
        ("agent", "[warmly] Bir dars o'n ikki dollar. Ismingiz nima?"), ("user", "Jasur. Ertaga kechqurun tering")]
    at = at or utcnow()
    return {
        "agent_id": "agent_1", "conversation_id": cid, "status": "done", "has_audio": True,
        "metadata": {"start_time_unix_secs": int(at.replace(tzinfo=UTC).timestamp()), "call_duration_secs": dur,
                     "phone_call": {"type": "twilio", "direction": "inbound", "external_number": number, "agent_number": "+13125550000"} if number else None},
        "transcript": [{"role": r, "message": m, "time_in_call_secs": i * 4} for i, (r, m) in enumerate(lines)],
        "analysis": {"call_successful": "success", "transcript_summary": "Jasur truck kursi narxini so'radi.",
                     "data_collection_results": {k: {"data_collection_id": k, "value": v, "rationale": ""} for k, v in data.items()}}}


JASUR = {"name": "Jasur", "phone": "", "course": "English for Truck Drivers", "state": "ny", "callback": "ertaga kechqurun",
         "need": "DOT tekshiruvi uchun ingliz tili kerak.", "topic": "kurs", "human": False}


class Fake:
    """ElevenLabs'ning kerakli qismi."""

    def __init__(self):
        self.agents, self.log, self.convs, self.fail, self.added = {}, [], {}, None, []
        self.numbers = [{"provider": "twilio", "label": "Asosiy", "phone_number": "+13125550000", "phone_number_id": "ph_1", "assigned_agent": None}]
        self.library = [{"public_owner_id": "own/1", "voice_id": "lib1", "name": "Malika", "gender": "female", "language": "uz",
                         "preview_url": "https://example.com/m.mp3"}]

    async def handle(self, request):
        path, method = request.path, request.method
        if request.headers.get("xi-api-key") != "k1":
            return web.json_response({"detail": {"status": "invalid_api_key", "message": "Invalid API key"}}, status=401)
        if self.fail:
            return web.json_response({"detail": {"message": self.fail[1]}}, status=self.fail[0])
        body = await request.json() if request.can_read_body else None
        self.log.append((method, path, body, dict(request.query)))
        tail = path.rsplit("/", 1)[-1]
        if path == "/v1/convai/agents/create":
            aid = f"agent_{len(self.agents) + 1}"
            self.agents[aid] = body
            return web.json_response({"agent_id": aid})
        if path.startswith("/v1/convai/agents/") and method == "PATCH":
            if tail not in self.agents:
                return web.json_response({"detail": {"message": "Agent not found"}}, status=404)
            self.agents[tail] = body
            return web.json_response({"agent_id": tail})
        if path == "/v1/convai/llm/list":
            return web.json_response({"llms": [{"llm": va_llm(), "available_reasoning_efforts": ["low", "none", "high"]}]})
        if path == "/v2/voices":
            return web.json_response({"voices": [{"voice_id": "v9", "name": "Roger", "labels": {"gender": "male", "language": "en"}}], "has_more": False})
        if path == "/v1/shared-voices":
            return web.json_response({"voices": self.library, "has_more": False})
        if path.startswith("/v1/voices/add/"):
            self.added.append(request.raw_path)
            return web.json_response({"voice_id": "mine-" + tail})
        if path == "/v1/convai/phone-numbers":
            return web.json_response(self.numbers)
        if path.startswith("/v1/convai/phone-numbers/"):
            row = next(x for x in self.numbers if x["phone_number_id"] == tail)
            row["assigned_agent"] = {"agent_id": body["agent_id"], "agent_name": "x"}
            return web.json_response(row)
        if path == "/v1/convai/conversation/get-signed-url":
            return web.json_response({"signed_url": "wss://example.com/x?token=t"})
        if path == "/v1/convai/conversations":
            rows = [{"conversation_id": c["conversation_id"], "status": c["status"]} for c in reversed(self.convs.values())]
            return web.json_response({"conversations": rows, "has_more": False})
        if path.endswith("/audio"):
            return web.Response(body=b"ID3-ai", content_type="audio/mpeg")
        if tail in self.convs:
            return web.json_response(self.convs[tail])
        return web.json_response({"detail": {"message": "not found"}}, status=404)


def va_llm() -> str:
    from lisanbot.config import Config

    return Config.voice_llm


@pytest.fixture
async def fake(ctx):
    f = Fake()
    app = web.Application()
    app.router.add_route("*", "/{x:.*}", f.handle)
    srv = TestServer(app)
    await srv.start_server()
    ctx.config = replace(ctx.config, elevenlabs_api_key="k1", elevenlabs_api_url=str(srv.make_url("")).rstrip("/"))
    async with ctx.sessionmaker() as s:
        await put_setting(s, crm_inbox.CALLS_KEY, -1)
        await s.commit()
    yield f
    await srv.close()


async def ready(ctx) -> None:
    async with ctx.sessionmaker() as s:
        await va.setup(s, ctx, None)
        await s.commit()


async def tick(ctx, now=None) -> dict:
    async with ctx.sessionmaker() as s:
        r = await va.job(s, ctx, now)
        await s.commit()
        return r


# ================================================================ yordamchini yaratish
async def test_setup_creates_fast_uzbek_agent(ctx, team, fake):
    await ready(ctx)
    a = fake.agents["agent_1"]
    cc, pf = a["conversation_config"], a["platform_settings"]
    assert cc["agent"]["language"] == "uz" and cc["tts"]["model_id"] == "eleven_v4_turbo" and cc["tts"]["voice_id"] == "mine-lib1"
    assert fake.added == ["/v1/voices/add/own%2F1/lib1"]  # kutubxonadagi o'zbekcha ovoz o'zi qo'shildi
    assert cc["turn"]["turn_eagerness"] == "eager" and cc["turn"]["speculative_turn"] is True
    first, llm = cc["agent"]["first_message"], cc["agent"]["prompt"]
    assert "sun'iy intellekt" in first and "yozib olinadi" in first and cc["agent"]["disable_first_message_interruptions"]
    assert llm["reasoning_effort"] == "none" and llm["built_in_tools"]["end_call"]["params"] == {"system_tool_type": "end_call"}
    for name in ("General English", "Truck", "Citizenship", "Nursing"):
        assert name in llm["prompt"]
    assert "GED" not in llm["prompt"] and "Sprint" not in llm["prompt"] and "bepul" in llm["prompt"] and "$" in llm["prompt"]
    assert pf["auth"]["enable_auth"] and pf["privacy"]["retention_days"] == va.KEEP_DAYS and set(pf["data_collection"]) == set(JASUR)
    await ready(ctx)  # ikkinchi marta — yangisi emas, o'shaning o'zi yangilanadi
    assert list(fake.agents) == ["agent_1"] and len(fake.added) == 1
    fake.agents.clear()  # ElevenLabs'da qo'lda o'chirib yuborilgan
    await ready(ctx)
    assert len(fake.agents) == 1


async def test_price_change_updates_agent_by_itself(ctx, team, fake):
    await ready(ctx)
    now = utcnow()
    assert "synced" not in await tick(ctx, now)
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(Course).where(Course.code == "truck"))
        c.price_cents = 7700
        await s.commit()
    assert "synced" not in await tick(ctx, now + timedelta(minutes=1))  # har daqiqada solishtirilmaydi
    assert (await tick(ctx, now + timedelta(minutes=11)))["synced"]
    assert "$77" in fake.agents["agent_1"]["conversation_config"]["agent"]["prompt"]["prompt"]


# ================================================================ suhbat → lid, vazifa
async def test_call_becomes_lead_note_and_task(ctx, team, fake):
    await ready(ctx)
    fake.convs = {"conv_1": conv(**JASUR), "conv_web": conv("conv_web", number=None, **JASUR),
                  "conv_live": {**conv("conv_live"), "status": "in-progress"}}
    assert (await tick(ctx))["calls"] == 1
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(PhoneCall))
        assert c.quo_id == "el:conv_1" and c.direction == "incoming" and c.duration_s == 84 and "narxini" in c.summary
        sc = await crm.load_schema(s, ctx.tz)
        lead = await s.get(CrmLead, c.lead_id)
        assert lead.name == "Jasur" and sc.stages[lead.stage_id].kind == crm.UNSORTED  # hamma lid avval Saralanmaganga
        contact = await s.scalar(select(CrmContact).where(CrmContact.id == lead.contact_id))
        assert contact.name == "Jasur" and contact.phones == [PHONE]
        assert (lead.fields or {}).get(str(sc.f("course").id)) and lead.fields[str(sc.f("address").id)] == "NY"
        note = await s.scalar(select(CrmNote).where(CrmNote.lead_id == lead.id, CrmNote.kind == "call_in"))
        assert "AI yordamchi" in note.text and "ertaga kechqurun" in note.text and note.meta["call_id"] == c.id
        t = await s.scalar(select(Task).where(Task.kind == "ai_call"))
        assert "Jasur" in t.title and "DOT" in t.body and PHONE in t.body and t.assignee_role == Role.SALES and t.ref == f"crm:{lead.id}"
        hour = va.local(t.due_at, "America/New_York").hour
        assert 9 <= hour < 21
        rv = await s.scalar(select(CallReview))
        assert rv.status == "skipped" and rv.lines[2]["x"].startswith("Bir dars")  # [warmly] belgisi olib tashlangan
        n = await s.scalar(select(func.count(CrmLead.id)))
        await crm_inbox.job(s, ctx)  # umumiy ish shu qo'ng'iroqni ikkinchi marta yozmaydi
        await s.commit()
        assert await s.scalar(select(func.count(CrmLead.id))) == n
        assert await s.scalar(select(func.count(CrmNote.id)).where(CrmNote.kind == "call_in")) == 1
        assert await callai.pick(s, ctx, utcnow()) == []  # menejer tahliliga tushmaydi
    assert (await tick(ctx))["calls"] == 0
    web_reads = [x for x in fake.log if x[1].endswith("/conv_web")]
    assert len(web_reads) == 1  # sinov suhbati qayta-qayta o'qilmaydi


async def test_silent_spam_staff_and_student(ctx, team, fake):
    await ready(ctx)
    async with ctx.sessionmaker() as s:
        st, _ = await people.create_person(s, Role.STUDENT, "Nodira Karimova", None, phone="+17185550123", state="CA")
        st.status = "active"
        (await s.get(User, team["teacher"])).phone = "+13475550100"
        await s.commit()
        sid = st.id
    fake.convs = {c["conversation_id"]: c for c in (
        conv("silent", "+12125550111", lines=[("agent", "Assalomu alaykum!")], topic="boshqa"),
        conv("spam", "+12125550112", topic="keraksiz"), conv("staff", "+13475550100", topic="boshqa"),
        conv("stud", "+17185550123", topic="oquvchi", need="Ertangi darsni ko'chirmoqchi.", human=True),
        conv("hidden", "anonymous", **JASUR))}
    r = await tick(ctx)
    assert r["calls"] == 5
    async with ctx.sessionmaker() as s:
        by = {t.dedup_key: t for t in await s.scalars(select(Task).where(Task.kind == "ai_call"))}
        assert set(by) == {"voice:el:silent", "voice:el:stud", "voice:el:hidden"}
        assert "gapirmasdan" in by["voice:el:silent"].body
        t = by["voice:el:stud"]
        assert t.student_id == sid and t.assignee_role == Role.ADMIN and "Xodim bilan" in t.body
        assert va.local(t.due_at, "America/Los_Angeles").hour >= 9
        assert "yashirin" in by["voice:el:hidden"].body
        assert not await s.scalar(select(CrmContact).where(CrmContact.phone_tail.in_(["125550112", "475550100"])))


async def test_forwarded_call_is_one_request(ctx, team, fake):
    """RingCentral'da javobsiz → yordamchi javob berdi: bitta vazifa, ro'yxatda bitta qator."""
    await ready(ctx)
    now = utcnow()

    async def missed(qid, at):
        async with ctx.sessionmaker() as s:
            c = PhoneCall(quo_id=qid, direction="incoming", status="missed", client_number=PHONE, started_at=at)
            s.add(c)
            await s.flush()
            await quo.after_call(s, ctx, c, None, None, now, via="RingCentral")
            await s.commit()

    await missed("rc:1", now - timedelta(seconds=20))
    fake.convs = {"conv_1": conv(at=now, **JASUR)}
    await tick(ctx)
    async with ctx.sessionmaker() as s:
        old = await s.scalar(select(Task).where(Task.kind == "missed_call"))
        assert old.status == "done" and "yordamchi" in old.comment
    await missed("rc:2", now + timedelta(minutes=1))  # jurnal kechroq keldi
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(Task.id)).where(Task.kind == "missed_call")) == 1
        rows = va.collapse(await s.scalars(select(PhoneCall)))
        assert [c.quo_id for c in rows] == ["el:conv_1"]
    await missed("rc:3", now + timedelta(hours=3))  # keyinroq yana qo'ng'iroq qildi — bu alohida
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count(Task.id)).where(Task.kind == "missed_call")) == 2
        assert len(va.collapse(await s.scalars(select(PhoneCall)))) == 2


async def test_one_broken_call_does_not_stop_the_rest(ctx, team, fake, monkeypatch):
    await ready(ctx)
    fake.convs = {"bad": conv("bad", "+12125550111"), "good": conv("good", **JASUR)}
    real = va.record

    async def record(s, c, cid, d, now):
        if cid == "bad":
            raise RuntimeError("x")
        return await real(s, c, cid, d, now)

    monkeypatch.setattr(va, "record", record)
    assert (await tick(ctx))["calls"] == 1
    for _ in range(3):
        assert (await tick(ctx))["calls"] == 0
    async with ctx.sessionmaker() as s:
        assert "bad" in (await get_setting(s, va.POLL_KEY))["seen"]
        assert await s.scalar(select(func.count(Outbox.id)).where(Outbox.text.contains("Yordamchining suhbati"))) == 1


async def test_errors_are_shown_and_paused(ctx, team, fake):
    await ready(ctx)
    now = utcnow()
    fake.fail = (402, "This request exceeds your quota")
    await tick(ctx, now)
    fake.log.clear()
    fake.fail = None
    assert await tick(ctx, now + timedelta(minutes=5)) == {} and not fake.log  # yarim soat kutadi
    async with ctx.sessionmaker() as s:
        assert "mablag'" in (await va.status(s, ctx))["error"]
    await ready(ctx)  # rahbar «Yangilash»ni bosdi — darhol davom etadi
    async with ctx.sessionmaker() as s:
        assert (await va.status(s, ctx))["error"] is None
    assert "calls" in await tick(ctx, now + timedelta(minutes=6))
    ctx.config = replace(ctx.config, elevenlabs_api_key="wrong")
    assert "noto'g'ri" in await va.probe(ctx)
    ctx.config = replace(ctx.config, elevenlabs_api_key=None)
    assert await tick(ctx) == {}


# ================================================================ panel
async def test_panel(ctx, team, fake):
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        assert (await call(client, 2002, "voice"))[0] == 403  # sotuvchi sozlay olmaydi
        st, d = await call(client, 1001, "voice")
        assert st == 200 and d["key"] and not d["ready"] and "k1" not in str(d)
        st, d = await call(client, 1001, "voice/phone", {"id": "ph_1"})
        assert st == 400 and "yarating" in d["error"]
        st, d = await call(client, 1001, "voice/setup", {})
        assert st == 200 and d["ready"] and d["voice_name"] == "Malika"
        st, d = await call(client, 1001, "voice/options")
        assert d["voices"][0]["name"] == "Malika" and d["voices"][-1]["gender"] == "erkak"
        assert d["numbers"][0]["number"] == "+13125550000" and not d["numbers"][0]["mine"]
        st, d = await call(client, 1001, "voice/phone", {"id": "ph_1"})
        assert st == 200 and d["phone"] == "+13125550000" and fake.numbers[0]["assigned_agent"]["agent_id"] == "agent_1"
        st, d = await call(client, 1001, "voice", {"name": "  Zilola ", "facts": "Yakshanba ham ishlaymiz.", "speed": "normal", "max_min": "5",
                                                   "voice_id": "v9", "voice_name": "Roger"})
        assert st == 200 and d["name"] == "Zilola" and "Zilola" in d["greeting"] and d["phone"]
        a = fake.agents["agent_1"]["conversation_config"]
        assert a["tts"]["voice_id"] == "v9" and a["turn"]["turn_eagerness"] == "normal" and a["conversation"]["max_duration_seconds"] == 300
        assert "Yakshanba ham ishlaymiz." in a["agent"]["prompt"]["prompt"] and a["agent"]["first_message"].count("Zilola") == 1
        for bad in ({"name": " "}, {"model": "eleven_flash_v2_5"}, {"daily": "ko'p"}, {"max_min": 90}):
            assert (await call(client, 1001, "voice", bad))[0] == 400, bad
        assert (await call(client, 1001, "voice/test"))[1]["url"].startswith("wss://")
        fake.convs["w1"] = {**conv("w1", number=None, **JASUR), "status": "processing"}
        assert (await call(client, 1001, "voice/test/w1"))[1] == {"wait": True}
        fake.convs["w1"]["status"] = "done"
        st, d = await call(client, 1001, "voice/test/w1")
        assert ["Ismi", "Jasur"] in d["rows"] and ["Shtat", "NY"] in d["rows"]
        fake.convs["w2"] = {**conv("w2"), "agent_id": "boshqa"}
        assert (await call(client, 1001, "voice/test/w2"))[0] == 400

        fake.convs = {"conv_1": conv(**JASUR)}
        await tick(ctx)
        st, d = await call(client, 1001, "calls?period=7d")
        row = d["calls"][0]
        assert row["agent"] and row["staff"] == va.AGENT and d["managers"] == [] and row["client"] == "Jasur"
        st, d = await call(client, 1001, f"calls/{row['id']}")
        assert d["agent"]["lines"][1] == {"who": "c", "t": 4.0, "x": "Truck kursi qancha turadi?"} and d["report" if "report" in d else "review"] is None
        assert ["Kurs", "English for Truck Drivers"] in d["agent"]["rows"] and d["lead_id"]
        assert (await call(client, 1001, f"calls/{row['id']}/review", {}))[0] == 400
        r = await client.get(d["recording"])
        assert r.status == 200 and await r.read() == b"ID3-ai"
        r = await client.get(f"/app/callrec/{row['id']}?k={quote('soxta')}")
        assert r.status == 403
        page = await (await client.get("/privacy")).text()
        assert "AI voice" in page and "sun'iy intellekt" in page
    finally:
        await client.close()
