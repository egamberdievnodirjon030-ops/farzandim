"""Qo'ng'iroq suhbatlarining AI tahlili: soxta telefoniya, ElevenLabs va Claude serverlari bilan butun yo'l."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.domain.timeutil import local, utcnow, work_date
from lisanbot.models import CallReview, CrmLead, CrmNote, Outbox, PhoneCall, Role, User
from lisanbot.services import callai, crm_inbox, people, phones
from lisanbot.services.core import get_setting, put_setting
from lisanbot.web import build_app

from . import test_bot_e2e as e2e
from .conftest import make_staff
from .test_webapp import call

h = e2e.h
OWNER, FIN, SALES, ADMIN = 1001, 2001, 2002, 2003


def words(*turns, t=0.0, step=0.5):
    """[("speaker_0", "Salom, bu kim?"), …] → Scribe javobi. Har so'z ``step`` soniya, odam almashganda 1 s tanaffus."""
    out = []
    for who, text in turns:
        for w in text.split():
            out += [{"type": "word", "text": w, "start": t, "end": t + step, "speaker_id": who, "logprob": -0.05},
                    {"type": "spacing", "text": " ", "start": t + step, "end": t + step, "speaker_id": who, "logprob": 0}]
            t += step
        t += 1
    return {"language_code": "uzb", "language_probability": 0.98, "text": "", "words": out, "audio_duration_secs": t}


TALK = words(("speaker_1", "Assalomu alaykum, Lisan akademiyasidan Durdona. Gaplashishga qulaymi?"), ("speaker_0", "Ha, qulay."),
             ("speaker_1", "Ingliz tilini nima uchun o'rganmoqchisiz?"), ("speaker_0", "Ishda kerak, haydovchiman, CDL topshiraman."),
             ("speaker_1", "Unda sizga haydovchilar kursi mos keladi, payshanba kuni sinov darsiga yozaman."))


def review(**kw):
    crit = {k: {"score": 80, "why": "yaxshi"} for k in callai.CRITERIA if k != "balance"}
    crit["objections"] = {"score": None, "why": ""}
    return {"kind": "sales", "manager": "A", "outcome": "trial_booked", "criteria": crit, "client_need": "Ish uchun ingliz tili",
            "objections": [], "next_step": "Payshanba sinov darsi", "strengths": ["Samimiy boshladi"],
            "advice": [{"what": "Ko'proq savol bering", "phrase": "Hozir darajangiz qanday?"}], "wrong_facts": [],
            "summary_uz": "Mijoz bilan samimiy aloqa o'rnatdingiz.", **kw}


class Fake:
    """Telefoniya yozuvi, ElevenLabs va Anthropic — bitta soxta serverda."""

    def __init__(self):
        self.stt, self.ai, self.forms, self.prompts, self.recs = TALK, review(), [], [], 0
        self.stt_err = self.ai_err = self.stop = None

    def app(self):
        app = web.Application(client_max_size=2 ** 26)
        app.router.add_get("/rec/{n}.mp3", self.rec)
        app.router.add_post("/v1/speech-to-text", self.on_stt)
        app.router.add_post("/v1/messages", self.on_ai)
        app.router.add_get("/v1/models/{m}", self.on_model)
        return app

    async def rec(self, request):
        self.recs += 1
        return web.Response(body=b"ID3" + b"0" * 5000, content_type="audio/mpeg")

    async def on_stt(self, request):
        assert request.headers["xi-api-key"] == "el-key"
        form = await request.post()
        self.forms.append({"langs": form.getall("secondary_language_codes", []), "size": len(form["file"].file.read()),
                           **{k: form[k] for k in ("model_id", "language_code", "diarize", "num_speakers", "timestamps_granularity")}})
        if self.stt_err:
            return web.json_response(self.stt_err[1], status=self.stt_err[0])
        return web.json_response(self.stt)

    async def on_ai(self, request):
        assert request.headers["Authorization"] == "Bearer an-key"
        if self.ai_err:
            return web.json_response({"type": "error", "error": self.ai_err[1]}, status=self.ai_err[0])
        body = await request.json()
        self.prompts.append(body)
        return web.json_response({"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"],
                                  "content": [{"type": "text", "text": json.dumps(self.ai)}], "stop_reason": self.stop or "end_turn",
                                  "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 10}})

    async def on_model(self, request):
        if request.headers["Authorization"] != "Bearer an-key":
            return web.json_response({"type": "error", "error": {"type": "authentication_error", "message": "invalid"}}, status=401)
        return web.json_response({"type": "model", "id": request.match_info["m"], "display_name": "x", "created_at": "2026-01-01T00:00:00Z"})


@pytest.fixture
async def fake(ctx, team, monkeypatch):
    f = Fake()
    async with TestServer(f.app()) as srv:
        base = str(srv.make_url("")).rstrip("/")
        monkeypatch.setenv("ANTHROPIC_BASE_URL", base)
        ctx.config = replace(ctx.config, elevenlabs_api_key="el-key", elevenlabs_api_url=base, anthropic_api_key="an-key",
                             twilio_api_url=base, twilio_account_sid="AC1", twilio_auth_token="t", twilio_api_key="k",
                             twilio_api_secret="s", twilio_number="+13125550000")
        f.base = base
        async with ctx.sessionmaker() as s:  # funksiya bir soat oldin yoqilgan
            await put_setting(s, callai.STATE_KEY, {"since": (utcnow() - timedelta(hours=30)).isoformat(timespec="seconds")})
            await s.commit()
        yield f


async def add_call(ctx, f, n=1, tg=SALES, ago=10, dur=619, phone="+19175550101", **kw):
    async with ctx.sessionmaker() as s:
        staff = await s.scalar(select(User).where(User.tg_id == tg)) if tg else None
        client = await phones.find_student(s, phone)
        c = PhoneCall(**{"quo_id": f"tw:{n}", "student_id": client.id if client else None, "direction": "outgoing", "status": "completed", "client_number": phone,
                         "staff_id": staff.id if staff else None, "started_at": utcnow() - timedelta(minutes=ago), "duration_s": dur,
                         "completed_at": utcnow(), "recording_url": f"{f.base}/rec/{n}", **kw})
        s.add(c)
        await s.commit()
        return c.id


async def add_lead(ctx, name="Rizoiddin Karimov", phone="+19175550101", sales_tg=SALES):
    async with ctx.sessionmaker() as s:
        sales = await s.scalar(select(User).where(User.tg_id == sales_tg))
        u, _ = await people.create_person(s, Role.STUDENT, name, sales, phone=phone, sales_id=sales.id, tz="America/New_York")
        await s.commit()
        return u.id


async def get_review(ctx, cid):
    async with ctx.sessionmaker() as s:
        return await s.scalar(select(CallReview).where(CallReview.call_id == cid))


async def outbox(ctx, tg):
    async with ctx.sessionmaker() as s:
        return [m.text for m in await s.scalars(select(Outbox).where(Outbox.chat_id == tg).order_by(Outbox.id))]


# ================================================================ hisob
def test_build_measures_each_speaker():
    lines, m = callai.build(TALK)
    assert [x["s"] for x in lines] == ["A", "B", "A", "B", "A"] and lines[1]["x"] == "Ha, qulay."
    a, b = m["by"]["A"], m["by"]["B"]
    assert a["words"] == 23 and b["words"] == 7 and a["pct"] + b["pct"] == 100 and a["pct"] == 77
    assert a["questions"] == 2 and b["questions"] == 0 and a["longest"] == 5.5 and m["conf"] == 95
    glued = {"words": [w for w in TALK["words"] if w["type"] == "word"]}  # «spacing» kelmasa ham so'zlar yopishmaydi
    assert callai.build(glued)[0][1]["x"] == "Ha, qulay."
    assert callai.build({"words": []}) == ([], {"by": {}, "dur": 0.0, "conf": None, "lang": None})


def test_scores():
    assert [callai.balance_score(x) for x in (50, 60, 74, 100, 25, 0, None)] == [100, 100, 65, 0, 80, 30, None]
    assert callai.total_score({"needs": 60, "tone": 90}) == 70.0  # vazni 20 va 10
    assert callai.total_score({"needs": None}) is None
    assert sum(w for _, w in callai.CRITERIA.values()) == 100
    score, out = callai.evaluate(review(criteria={"tone": {"score": 140, "why": ""}}), callai.build(TALK)[1])
    assert out["criteria"]["tone"]["score"] == 100 and out["share"] == 77 and out["criteria"]["balance"]["score"] == 58
    assert score == 79.0
    score, out = callai.evaluate(review(manager="unknown"), callai.build(TALK)[1])
    assert out["share"] is None and out["criteria"]["balance"]["score"] is None and score == 77.4 + 2.6


def test_schema_uses_only_supported_keywords():
    """Structured outputs: hamma obyekt yopiq va hamma maydoni majburiy, chegaraviy kalitlar yo'q."""
    def walk(x):
        assert not set(x) & {"minimum", "maximum", "minLength", "maxLength", "nullable", "default"}
        if x.get("type") == "object":
            assert x["additionalProperties"] is False and x["required"] == list(x["properties"])
            for v in x["properties"].values():
                walk(v)
        if x.get("type") == "array":
            walk(x["items"])
    walk(callai.SCHEMA)


# ================================================================ butun yo'l
async def test_call_is_analyzed_and_manager_gets_message(ctx, team, fake):
    await add_lead(ctx)
    cid = await add_call(ctx, fake)
    async with ctx.sessionmaker() as s:  # avval CRM qo'ng'iroqni lid kartasiga yozadi
        await put_setting(s, crm_inbox.CALLS_KEY, -1)
        await crm_inbox.job(s, ctx)
        await s.commit()
    assert await callai.run(ctx) == 1
    f = fake.forms[0]
    assert (f["model_id"], f["language_code"], f["langs"], f["diarize"], f["num_speakers"], f["timestamps_granularity"]) == \
        ("scribe_v3", "uzb", ["rus", "eng"], "true", "2", "word") and f["size"] > 5000
    p = fake.prompts[0]
    assert p["output_config"]["format"]["schema"] == callai.SCHEMA and p["model"] == ctx.config.anthropic_model
    text = p["messages"][0]["content"]
    assert "Menejer: Durdona" in text and "[0:00] A: Assalomu alaykum" in text and "A: vaqtning 77%" in text
    assert "ingliz" in text.lower() and "/ dars" in text  # rasmiy narxlar

    rv = await get_review(ctx, cid)
    assert rv.status == "done" and rv.score == 77.4 and rv.audio_s == 20 and rv.result["share"] == 77
    msg = (await outbox(ctx, SALES))[-1]
    for part in ("<b>Rizoiddin Karimov</b> bilan bugun soat", "suhbatingiz tahlili", "Umumiy ball: <b>77.4</b> (yaxshi)",
                 "Davomiyligi: 10 daqiqa 19 soniya", "Natija: Sinov darsiga yozildi", "Nutq aniqligi: <b>80</b>",
                 "Muloqot balansi: siz 77%, mijoz 23% gapirgan", "samimiy aloqa", "Masalan: «Hozir darajangiz qanday?»"):
        assert part in msg or "kecha" in msg, part
    assert "o'rtachangiz" not in msg  # kunning birinchi suhbati — solishtiradigan narsa yo'q
    # ikkinchi marta hech narsa qilinmaydi
    assert await callai.run(ctx) == 0 and len(fake.forms) == 1

    client = TestClient(TestServer(build_app(ctx)))
    async with client:
        async with ctx.sessionmaker() as s:
            lead = await s.scalar(select(CrmLead).join(CrmNote).where(CrmNote.kind == "call_out"))
            assert (await s.get(PhoneCall, cid)).lead_id == lead.id
            lid = lead.id
        st, card = await call(client, SALES, f"crm/leads/{lid}")
        note = next(n for n in card["notes"] if n["type"] == "call_out")
        assert st == 200 and note["open"] and note["review"]["score"] == 77.4 and note["call_id"] == cid
        _, d = await call(client, SALES, f"calls/{cid}")
        r = await client.get(d["recording"], headers={"Range": "bytes=3-12"})  # iPhone va oldinga o'tkazish uchun
        assert r.status == 206 and r.headers["Content-Range"] == "bytes 3-12/5003" and await r.read() == b"0" * 10
        n = fake.recs
        r = await client.get(d["recording"])
        assert r.status == 200 and len(await r.read()) == 5003 and fake.recs == n  # qayta yuklanmadi
        assert (await client.get(d["recording"], headers={"Range": "bytes=9000-"})).status == 416
        assert (await client.get(d["recording"], headers={"Range": "bytes=-3"})).headers["Content-Range"] == "bytes 5000-5002/5003"
        rep = d["report"]
        assert d["lead_id"] == lid and d["own"] and d["client"] == "Rizoiddin Karimov" and d["recording"].startswith("/app/callrec/")
        assert rep["me"]["questions"] == 2 and rep["share"] == 77 and [x["who"] for x in rep["lines"]] == list("mcmcm")
        assert [c["name"] for c in rep["criteria"]] == [n for n, _ in callai.CRITERIA.values()]


async def test_second_call_compares_with_day_average(ctx, team, fake):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        a, _ = callai.day_bounds(ctx, work_date(now, ctx.tz, 9), await callai.get_policy(s))
    base = max(a + timedelta(minutes=5), now - timedelta(hours=1))
    one = await add_call(ctx, fake, 1, started_at=base)
    await callai.run(ctx)
    fake.ai = review(criteria={k: {"score": 95, "why": ""} for k in callai.CRITERIA if k != "balance"})
    two = await add_call(ctx, fake, 2, started_at=base + timedelta(minutes=1))
    await callai.run(ctx)
    msg = (await outbox(ctx, SALES))[-1]
    assert "o'rtachangiz 77.4: bu suhbat undan yuqori." in msg and one != two


async def test_what_is_not_analyzed(ctx, team, fake):
    """Qisqa, yozuvsiz, javobsiz, eski, administratorniki, xodimlararo — pul sarflanmaydi."""
    await add_call(ctx, fake, 1, dur=20)
    await add_call(ctx, fake, 2, recording_url=None)
    await add_call(ctx, fake, 3, status="no-answer")
    await add_call(ctx, fake, 4, ago=60 * 31)  # yoqilishidan oldin
    adm = await add_call(ctx, fake, 5, tg=ADMIN)
    async with ctx.sessionmaker() as s:
        t = await s.scalar(select(User).where(User.tg_id == 2004))
        t.phone = "+19175550777"
        await s.commit()
    inner = await add_call(ctx, fake, 6, phone="+19175550777")
    assert await callai.run(ctx) == 0 and not fake.forms
    assert (await get_review(ctx, inner)).status == "skipped" and await get_review(ctx, adm) is None
    async with ctx.sessionmaker() as s:
        own = await s.scalar(select(User).where(User.role == Role.OWNER))
        await callai.save(s, own, {"who": "all"})
        await s.commit()
    assert await callai.run(ctx) == 1 and (await get_review(ctx, adm)).status == "done"


async def test_first_run_ignores_old_calls(ctx, team, fake):
    async with ctx.sessionmaker() as s:
        await put_setting(s, callai.STATE_KEY, {})
        await s.commit()
    old = await add_call(ctx, fake, 1)
    assert await callai.run(ctx) == 0 and await get_review(ctx, old) is None
    new = await add_call(ctx, fake, 2, ago=-1)
    assert await callai.run(ctx, utcnow() + timedelta(minutes=2)) == 1 and (await get_review(ctx, new)).status == "done"


async def test_service_failure_pauses_queue_and_keeps_transcript(ctx, team, fake):
    cid = await add_call(ctx, fake)
    fake.stt_err = (401, {"detail": {"status": "quota_exceeded", "message": "This request exceeds your quota"}})
    now = utcnow()
    assert await callai.run(ctx, now) == 0
    rv = await get_review(ctx, cid)
    assert rv.status == "queued" and rv.attempts == 0 and "mablag'" in rv.error
    assert any("tahlili to'xtadi" in x for x in await outbox(ctx, OWNER))
    fake.stt_err = None
    assert await callai.run(ctx, now + timedelta(minutes=5)) == 0  # pauza
    # hisob to'ldirildi, lekin endi Claude javob bermayapti
    fake.ai_err = (400, {"type": "invalid_request_error", "message": "Your credit balance is too low to access the API"})
    assert await callai.run(ctx, now + timedelta(minutes=31)) == 0
    rv = await get_review(ctx, cid)
    assert rv.lines and rv.status == "queued" and "Anthropic" in rv.error and len(fake.forms) == 2
    fake.ai_err = None
    assert await callai.run(ctx, now + timedelta(minutes=62)) == 1
    assert len(fake.forms) == 2 and fake.recs == 2  # yozuv uchun qayta to'lanmadi
    async with ctx.sessionmaker() as s:
        assert (await get_setting(s, callai.STATE_KEY))["error"] is None


async def test_bad_recording_fails_after_retries_and_can_be_retried(ctx, team, fake):
    cid = await add_call(ctx, fake)
    fake.stt_err = (400, {"detail": {"status": "invalid_audio", "message": "corrupted"}})
    now = utcnow()
    for i in range(7):
        await callai.run(ctx, now + timedelta(hours=5 * i))
    rv = await get_review(ctx, cid)
    assert rv.status == "failed" and rv.attempts == 5 and len(fake.forms) == 5
    fake.stt_err = None
    async with TestClient(TestServer(build_app(ctx))) as client:
        st, d = await call(client, SALES, f"calls/{cid}/review", {})
        assert st == 200 and d["review"]["status"] == "queued"
        assert await callai.run(ctx) == 1
        assert (await call(client, SALES, f"calls/{cid}/review", {"redo": True}))[0] == 403  # qayta baholash — rahbarda
        st, d = await call(client, OWNER, f"calls/{cid}/review", {"redo": True})
        assert st == 200 and d["review"]["status"] == "queued"
        assert await callai.run(ctx) == 1 and len(fake.forms) == 6  # matn tayyor — faqat Claude qayta ishladi


async def test_refusal_and_voicemail(ctx, team, fake):
    cid = await add_call(ctx, fake)
    fake.stop = "refusal"
    now = utcnow()
    assert await callai.run(ctx, now) == 0 and (await get_review(ctx, cid)).status == "queued"
    fake.stop, fake.ai = None, review(kind="not_conversation", manager="unknown")
    assert await callai.run(ctx, now + timedelta(minutes=4)) == 1
    rv = await get_review(ctx, cid)
    assert rv.status == "done" and rv.score is None and not await outbox(ctx, SALES)  # ortiqcha xabar yo'q
    fake.stt = words(("speaker_0", "Allo allo"))
    n = len(fake.prompts)
    two = await add_call(ctx, fake, 2)
    assert await callai.run(ctx, now + timedelta(minutes=5)) == 1 and len(fake.prompts) == n  # gap yo'q — Claude'ga yuborilmadi
    assert (await get_review(ctx, two)).result["kind"] == "not_conversation"


async def test_monthly_limit(ctx, team, fake):
    async with ctx.sessionmaker() as s:
        own = await s.scalar(select(User).where(User.role == Role.OWNER))
        await callai.save(s, own, {"hours": 1})
        c = PhoneCall(quo_id="tw:old", started_at=utcnow() - timedelta(days=20))
        s.add(c)
        await s.flush()
        s.add(CallReview(call_id=c.id, status="done", audio_s=3600))
        await s.commit()
    cid = await add_call(ctx, fake)
    assert await callai.run(ctx) == 0 and await get_review(ctx, cid) is None
    assert sum("belgilangan 1 soat tugadi" in x for x in await outbox(ctx, OWNER)) == 1
    async with TestClient(TestServer(build_app(ctx))) as client:
        st, d = await call(client, SALES, f"calls/{cid}/review", {})
        assert st == 400 and "limit" in d["error"].lower()


# ================================================================ panel
async def test_calls_screen_and_visibility(ctx, team, fake):
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.SALES, "Zarina", 2099)
        await s.commit()
    await add_lead(ctx)
    a = await add_call(ctx, fake, 1)
    await add_call(ctx, fake, 2, dur=0, status="no-answer", recording_url=None)
    b = await add_call(ctx, fake, 3, tg=2099, phone="+19175550303")
    await add_call(ctx, fake, 4, tg=None, phone="+19175550404", recording_url=None)
    await callai.run(ctx)
    async with TestClient(TestServer(build_app(ctx))) as client:
        st, d = await call(client, SALES, "calls?period=7d")
        assert st == 200 and d["mine"] and d["managers"] == [] and {c["id"] for c in d["calls"]} == {a, a + 1}
        assert d["kpi"]["rate"] == 50.0 and d["kpi"]["unreached"] == 1 and d["kpi"]["score"] == 77.4 and not d["unmapped"]
        assert next(c for c in d["calls"] if c["id"] == a)["client"] == "Rizoiddin Karimov"
        assert (await call(client, SALES, f"calls/{b}"))[0] == 403
        assert (await call(client, ADMIN, "calls"))[0] == 403 and (await call(client, 2004, "calls"))[0] == 403
        st, d = await call(client, OWNER, "calls?period=7d")
        assert len(d["calls"]) == 4 and {m["name"] for m in d["managers"]} == {"Durdona", "Zarina", callai.UNMAPPED}
        z = next(m["id"] for m in d["managers"] if m["name"] == "Zarina")
        _, d = await call(client, OWNER, f"calls?period=7d&staff={z}")
        assert [c["id"] for c in d["calls"]] == [b] and len(d["managers"]) == 3
        _, d = await call(client, OWNER, "calls?period=7d&staff=0")
        assert len(d["calls"]) == 1
        assert (await call(client, OWNER, "calls?period=zz"))[0] == 400


async def test_settings_and_check(ctx, team, fake):
    async with TestClient(TestServer(build_app(ctx))) as client:
        assert (await call(client, SALES, "callai"))[0] == 403
        st, d = await call(client, OWNER, "callai", {"on": False, "min_s": 60, "hours": 10, "who": "all"})
        assert st == 200 and (d["on"], d["min_s"], d["hours"], d["who"]) == (False, 60, 10, "all")
        for bad in ({"min_s": 7}, {"hours": 0}, {"hours": "x"}, {"who": "hamma"}):
            assert (await call(client, OWNER, "callai", bad))[0] == 400
        cid = await add_call(ctx, fake)
        assert await callai.run(ctx) == 0 and await get_review(ctx, cid) is None  # o'chirilgan
        before = (await call(client, OWNER, "callai"))[1]["since"]
        st, d = await call(client, OWNER, "callai", {"on": True})
        assert d["since"] > before  # o'chiq paytdagilar birdaniga tushmaydi
        st, d = await call(client, OWNER, "callai/check", {})
        assert d["ok"] and d["stt"] is None and d["ai"] is None and fake.forms[-1]["size"] == 32044
        fake.stt_err = (403, {"detail": {"status": "missing_permissions", "message": "speech_to_text"}})
        ctx.config = replace(ctx.config, anthropic_api_key="bad")
        _, d = await call(client, OWNER, "callai/check", {})
        assert not d["ok"] and "Speech to Text" in d["stt"] and "ANTHROPIC_API_KEY" in d["ai"]


# ================================================================ bot: ism bilan so'rash va kun yakuni
async def test_bot_answers_by_client_name(h, ctx, team, fake):
    await add_lead(ctx)
    await add_lead(ctx, "Aziz Tursunov", "+19175550202")
    await add_lead(ctx, "Aziza Rahimova", "+19175550303")
    await add_call(ctx, fake, 1)
    await add_call(ctx, fake, 2, phone="+19175550202", ago=20)
    await add_call(ctx, fake, 3, phone="+19175550303", ago=30, recording_url=None)
    await callai.run(ctx)
    for q in ("rizoiddin bn suxbatim", "Ризоиддин билан суҳбатим", "Rizoiddinning suhbati qanday bo'ldi?", "Rizoiddin", "0101 suhbat"):
        await h.send(SALES, q)
        t = h.tg.texts(SALES)[-1]
        assert "<b>Rizoiddin Karimov</b>" in t and "Umumiy ball: <b>77.4</b>" in t and "siz 77%" in t, q
    await h.send(SALES, "Aziz bilan suhbat")
    assert "Aziz Tursunov" in h.tg.texts(SALES)[-1]
    await h.send(SALES, "azizaning suhbati")
    assert "yozuvi hali kelmadi" in h.tg.texts(SALES)[-1]
    await h.send(SALES, "Botir bilan suhbatim")
    assert "topilmadi" in h.tg.texts(SALES)[-1]
    await h.send(SALES, "suhbatlarim")
    assert h.tg.texts(SALES)[-1] == "Qaysi suhbat?"
    await h.send(OWNER, "rizoiddin suhbat")
    t = h.tg.texts(OWNER)[-1]
    assert "(menejer: Durdona)" in t and "menejer 77%" in t
    await h.send(SALES, "bugungi natijam")
    assert "Bog'lanish darajasi: <b>100.0%</b>" in h.tg.texts(SALES)[-1]
    # qo'ng'iroqqa aloqasi yo'q gap — avvalgidek (menyu)
    await h.send(SALES, "ertaga majlis soat nechada bo'ladi deb o'ylaysiz")
    assert "Suhbat" not in h.tg.texts(SALES)[-1] and "topilmadi" not in h.tg.texts(SALES)[-1]


async def test_bot_keeps_others_calls_private(h, ctx, team, fake):
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.SALES, "Zarina", 2099)
        await s.commit()
    await add_lead(ctx)
    cid = await add_call(ctx, fake, 1)
    await callai.run(ctx)
    await h.send(2099, "rizoiddin bilan suhbatim")
    assert "77.4" not in h.tg.texts(2099)[-1]
    await h.press(2099, f"cl:{cid}")
    assert "77.4" not in h.tg.texts(2099)[-1]
    await h.press(SALES, f"cl:{cid}")
    assert "77.4" in h.tg.texts(SALES)[-1]
    n = len(h.tg.texts(2004))
    await h.send(2004, "rizoiddin bilan suhbat")  # o'qituvchi — ruxsati yo'q
    assert "77.4" not in " ".join(h.tg.texts(2004)[n:])


async def test_daily_summary(ctx, team, fake):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        p = await callai.get_policy(s)
    wd = work_date(now, ctx.tz, 9) - timedelta(days=1)
    a, _ = callai.day_bounds(ctx, wd, p)
    assert local(a, ctx.tz).hour == 9
    async with ctx.sessionmaker() as s:
        await put_setting(s, callai.STATE_KEY, {"since": (now - timedelta(days=3)).isoformat(timespec="seconds")})
        await s.commit()
    weak = {k: {"score": 40 if k == "needs" else 85, "why": ""} for k in callai.CRITERIA if k != "balance"}
    fake.ai = review(criteria=weak)
    for i in range(2):
        await add_call(ctx, fake, i, started_at=a + timedelta(hours=1 + i), dur=4000)
    await add_call(ctx, fake, 9, started_at=a + timedelta(hours=5), dur=0, status="no-answer", recording_url=None)
    await callai.run(ctx)
    async with ctx.sessionmaker() as s:
        assert await callai.daily(s, ctx, wd) == 2
        await s.commit()
    mine = next(x for x in await outbox(ctx, SALES) if "Qo'ng'iroqlar —" in x)
    for part in ("Mijozga yetib borilmagan qo'ng'iroqlar: <b>1</b>", "Bog'lanish darajasi: <b>66.7%</b>",
                 "Umumiy suhbat vaqti: <b>2 soat 13 daqiqa</b>", "Ehtiyojni aniqlash</b> (40)"):
        assert part in mine, part
    team_text = next(x for x in await outbox(ctx, OWNER) if "Qo'ng'iroqlar —" in x)
    assert "• Durdona: 3 ta, bog'lanish 66.7%" in team_text
    async with ctx.sessionmaker() as s:
        assert await callai.daily(s, ctx, wd) == 0  # ikkinchi marta yuborilmaydi
        assert await callai.day_text(s, ctx, wd - timedelta(days=5), None) is None
