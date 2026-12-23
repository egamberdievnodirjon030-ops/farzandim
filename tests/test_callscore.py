"""O'z serverimizda (kalitsiz) suhbat tahlili: qoidalar bo'yicha ball, menejer ovozi, rahbar bahosidan o'rganish."""
from __future__ import annotations

import hashlib
import importlib.util
import random
import threading
from dataclasses import replace
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import User
from lisanbot.services import callai, callscore
from lisanbot.services.core import get_setting, put_setting
from lisanbot.textutil import norm
from lisanbot.web import build_app

from .test_callai import OWNER, SALES, add_call, add_lead, get_review, outbox, words
from .test_webapp import call

GOOD = words(("speaker_1", "Assalomu alaykum! Men Durdona, Lisan Academy'dan. Hozir gaplashishga qulaymi?"), ("speaker_0", "Ha, qulay."),
             ("speaker_1", "Rizoiddin aka, ingliz tili sizga nima uchun kerak?"), ("speaker_0", "CDL olmoqchiman, haydovchiman."),
             ("speaker_1", "Hozir darajangiz qanday, oldin o'qiganmisiz?"), ("speaker_0", "Ozgina bilaman, maktabda o'qiganman."),
             ("speaker_1", "Haydovchilar uchun kursimiz bor, darslar onlayn va yakkama-yakka. Bir dars o'n besh dollar."),
             ("speaker_0", "Qimmat ekan."), ("speaker_1", "Tushunaman. Avval bepul sinov darsida ko'ring. Qaysi kuni bo'shsiz?"),
             ("speaker_0", "Mayli, payshanba bo'ladi."), ("speaker_1", "Payshanba soat yettiga yozdim, havolani botga yuboraman. Rahmat sizga!"))
WEAK = words(("speaker_0", "Alo, kurs bo'yicha yozgan ekansiz."), ("speaker_1", "Ha, qancha turadi?"),
             ("speaker_0", "Darsi yigirma dollar, haftada uch marta, hammasi onlayn, platformamiz bor, ustozlarimiz ham bor."),
             ("speaker_1", "Qimmat ekan, o'ylab ko'raman."), ("speaker_0", "Xo'p mayli."), ("speaker_1", "Xayr."))


def run(stt, outgoing=True, **kw):
    lines, m = callai.build(stt)
    who, sure = callscore.who_is_manager(lines, m, outgoing, kw.get("manager_name", ""))
    score, res = callai.evaluate(callscore.score(lines, m, who, outgoing=outgoing, **kw), m)
    return who, sure, score, res


# ================================================================ qoidalar
def test_good_and_weak_calls_are_told_apart():
    who, sure, hi, r = run(GOOD, manager_name="Durdona", client="Rizoiddin Karimov")
    assert who == "A" and sure == 1 and r["kind"] == "sales" and r["outcome"] == "trial_booked"
    c = {k: v["score"] for k, v in r["criteria"].items()}
    assert c["contact"] == 100 and c["offer"] == 100 and c["next_step"] == 100 and c["objections"] >= 70 and c["needs"] >= 50
    assert "CDL" in r["client_need"] and "yettiga" in r["next_step"] and r["objections"] == [{"text": "Qimmat ekan.", "handled": True}]
    who, _, lo, w = run(WEAK, manager_name="Durdona")
    assert who == "A" and w["outcome"] == "thinking" and lo < 50 and hi > 75
    assert w["criteria"]["needs"]["score"] == 0 and w["criteria"]["next_step"]["score"] == 0 and not w["objections"][0]["handled"]
    assert w["advice"][0]["what"].startswith("Avval mijozga til nima uchun") and "«Qimmat»" in w["advice"][1]["what"]
    assert set(r) - {"share"} >= set(callai.SCHEMA["properties"])  # panel va bot Claude tahlili kabi o'qiydi


def test_cyrillic_and_misheard_words():
    cyr = words(("a", "Ассалому алайкум, мен Дурдона, Лисан академиясидан. Гаплашишга қулайми?"), ("b", "Ҳа, қулай."),
                ("a", "Инглиз тили сизга нима учун керак?"), ("b", "Ишим учун керак, мижозлар билан гаплашаман."),
                ("a", "Бепул синов дарсига эртага соат ўнда ёзайми?"), ("b", "Майли, бўлади."))
    who, _, score, r = run(cyr, manager_name="Durdona")
    assert who == "A" and r["outcome"] == "trial_booked" and r["criteria"]["contact"]["score"] >= 80 and score > 55
    assert callscore.find(norm("payshamba kuni").split(), callscore.DATE) == "payshanba"  # bitta harf farqi
    assert callscore.find(norm("bepul sinov kuni darsi").split(), ("sinov dars",)) and not callscore.find(["sinov"], ("sinov dars",))
    assert not callscore.find(norm("to'g'ri aytasiz").split(), callscore.RUDE + callscore.NO + callscore.PAY)


def test_who_is_manager_without_name_and_undecided():
    lines, m = callai.build(WEAK)
    assert callscore.who_is_manager(lines, m, True)[0] == "A"
    same = words(("x", "Alo salom yaxshimisiz ishlar qalay uydagilar yaxshimi"),
                 ("y", "Yaxshi rahmat o'zingiz qalaysiz bolalar yaxshimi"), ("x", "Rahmat hammasi joyida"))
    lines, m = callai.build(same)
    who, _ = callscore.who_is_manager(lines, m, True)
    assert who is None
    score, r = callai.evaluate(callscore.score(lines, m, None), m)
    assert score is None and r["manager"] is None and "Menejer kim?" in r["summary_uz"]


def test_voicemail_one_voice_and_service():
    vm = words(("a", "Hello you have reached the voicemail of John please leave a message after the tone thank you bye bye now"))
    assert callscore.score(*callai.build(vm), "A")["kind"] == "not_conversation"
    one = words(("a", " ".join(["gapiraman"] * 90)))
    assert "bitta odam" in callscore.score(*callai.build(one), "A")["summary_uz"]
    lines, m = callai.build(words(("a", "Assalomu alaykum Lisan akademiyadan qulaymi gaplashishga"), ("b", "Ha ustozim bugun darsimga kelmadi nega"),
                                  ("a", "Uzr so'rayman hozir tekshiraman va sizga telefon qilaman")))
    r = callscore.score(lines, m, "A")
    assert r["kind"] == "service" and r["criteria"]["offer"]["score"] is None and r["outcome"] == "callback"


def test_voice_measures_change_tone():
    lines, m = callai.build(GOOD)
    base = callscore.score(lines, m, "A")["criteria"]["tone"]["score"]
    flat = callscore.score(lines, m | {"voice": {"A": {"lively": 1.1, "cuts": 6}}}, "A")["criteria"]["tone"]
    live = callscore.score(lines, m | {"voice": {"A": {"lively": 3.4, "cuts": 0}}}, "A")["criteria"]["tone"]
    assert flat["score"] < base < live["score"] and "6 marta" in flat["why"] and "jonli" in live["why"]


# ================================================================ rahbar bahosidan o'rganish
def test_fit_learns_owner_taste_and_ignores_noise():
    rnd, base = random.Random(3), callai.weights()
    keys = list(base)
    calls = [{k: rnd.randint(10, 100) for k in keys} for _ in range(40)]
    owner = lambda p: 0.5 * p["next_step"] + 0.4 * p["needs"] + 0.1 * p["contact"]  # rahbar uchun natija muhim
    few = callscore.fit([(p, owner(p)) for p in calls[:9]], base)
    assert few["n"] == 9 and not few["on"] and few["now"] is None
    m = callscore.fit([(p, owner(p) + rnd.uniform(-3, 3)) for p in calls], base)
    assert m["on"] and m["now"] < m["was"] / 2 and min(m["w"]) >= 0
    assert m["w"][keys.index("next_step")] > base["next_step"] / 100 * 2
    new = {k: rnd.randint(10, 100) for k in keys}
    assert abs(callscore.predict(m, callscore.vector(new, base)) - owner(new)) < 12
    junk = callscore.fit([(p, callai.total_score(p) + rnd.uniform(-2, 2)) for p in calls], base)
    assert not junk["on"] or junk["now"] <= junk["was"]
    # suhbatda bo'lmagan mezon qolganlarining o'rtachasi bilan to'ldiriladi — jami o'zgarmaydi
    p = {**calls[0], "objections": None}
    assert abs(sum(w * v for w, v in zip(base.values(), callscore.vector(p, base), strict=True)) / 100 - callai.total_score(p)) < 0.06


def test_voice_profile():
    a, b = [1.0, 0.1, 0.0, 0.2], [0.0, 1.0, 0.3, 0.0]
    p = callscore.learn_voice(None, a)
    p = callscore.learn_voice(p, [0.9, 0.2, 0.1, 0.2])
    assert p["n"] == 2 and callscore.same_voice(p, {"A": b, "B": [0.95, 0.12, 0.05, 0.2]}) == "B"
    assert callscore.same_voice(p, {"A": a, "B": [0.98, 0.1, 0.02, 0.2]}) is None  # ikkalasi o'xshash — ishonchsiz
    assert callscore.same_voice(None, {"A": a, "B": b}) is None and callscore.cosine(a, [1.0]) == 0


# ================================================================ nutq xizmati (speech/server.py) — modelsiz qismi
def speech():
    spec = importlib.util.spec_from_file_location("speech_server", Path(__file__).parents[1] / "speech" / "server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_speech_assigns_words_to_speakers():
    sp = speech()
    segs = [(0.0, 2.0, "s0"), (2.4, 4.0, "s1"), (4.2, 6.0, "s0")]
    w = lambda t, a, b: {"text": t, "start": a, "end": b, "logprob": -0.1}
    out = sp.assign([w("Salom", 0.2, 0.8), w("qulaymi", 1.0, 1.9), w("Ha", 2.5, 2.8), w("qulay", 2.9, 3.5), w("yaxshi", 4.3, 5.0), w("a", 7.0, 7.2)], segs)
    assert [x["speaker_id"] for x in out if x["type"] == "word"] == ["s0", "s0", "s1", "s1", "s0", "s0"]
    lines, _ = callai.build({"words": out})
    assert [(x["s"], x["x"]) for x in lines] == [("A", "Salom qulaymi"), ("B", "Ha qulay"), ("A", "yaxshi a")]
    # gap o'rtasida bitta so'z adashsa — qo'shnilariga qaytadi
    flip = sp.assign([w("bir", 0.0, 0.5), w("ikki", 0.55, 0.9), w("uch", 0.95, 1.4)], [(0.0, 0.5, "a"), (0.5, 0.9, "b"), (0.9, 2.0, "a")])
    assert {x["speaker_id"] for x in flip} == {"a"}
    assert sp.assign([w("bir", 0, 1)], [])[0]["speaker_id"] == "speaker_0"
    assert sp.cuts([(0, 10, "c"), (6, 14, "m"), (20, 30, "c"), (24, 24.6, "m")], "m") == 1  # «ha-ha» deb qo'yish bo'lish emas


def test_speech_letters_to_words_and_pieces():
    sp = speech()
    got = sp.to_words(list("ha, kurs") + [" "] + list("bor."), [0.1 * i for i in range(13)], 10.0)
    assert [(x["text"], x["start"]) for x in got] == [("ha,", 10.0), ("kurs", 10.4), ("bor.", 10.9)] and got[0]["end"] < got[1]["start"]
    assert [x["text"] for x in sp.sentences(got)] == ["Ha,", "kurs", "bor."]
    # uzun gap so'zlovchi almashgan joydan bo'linadi, hech bir bo'lak limitdan oshmaydi va hamma gap qamrab olinadi
    segs = [(0.0, 15.0, "a"), (15.2, 30.0, "b"), (30.1, 90.0, "a"), (100.0, 101.0, "b")]
    p = sp.pieces(segs, 101.5)
    assert all(b - a <= 24.6 for a, b in p) and p[0][1] < 15.6 and p[-1] == (99.75, 101.25)
    assert all(any(a <= t <= b for a, b in p) for x, y, _ in segs for t in (x, (x + y) / 2, y))
    assert sp.pieces([], 5) == []


def test_speech_model_download_resumes_and_is_verified(tmp_path):
    """Yuklash uzilsa — kelgan joyidan davom etadi; fayl kutilganidan boshqa bo'lsa — ishlatilmaydi."""
    sp = speech()
    body, seen = bytes(range(256)) * 9000, []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            at = int((self.headers.get("Range") or "bytes=0-")[6:-1])
            seen.append(at)
            self.send_response(206 if at else 200)
            self.send_header("Content-Length", str(len(body) - at))
            self.end_headers()
            self.wfile.write(body[at:])

        def log_message(self, *_):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url, good, done = f"http://127.0.0.1:{srv.server_port}/m", hashlib.sha256(body).hexdigest(), []
        (tmp_path / "m.onnx.part").write_bytes(body[:700_000])
        sp.fetch(url, tmp_path / "m.onnx", good, lambda a, b: done.append((a, b)))
        assert seen == [700_000] and (tmp_path / "m.onnx").read_bytes() == body and done[-1] == (len(body), len(body))
        with pytest.raises(RuntimeError):
            sp.fetch(url, tmp_path / "bad.onnx", "0" * 64, lambda *_: None)
        assert not (tmp_path / "bad.onnx").exists() and not (tmp_path / "bad.onnx.part").exists()
    finally:
        srv.shutdown()


def test_speech_two_people_are_separated():
    np = pytest.importorskip("numpy")  # faqat speech konteynerida bor
    sp = speech()
    rng = np.random.default_rng(3)
    a, b = rng.normal(size=64), rng.normal(size=64)
    truth = np.array([0, 1] * 10)
    vecs = np.stack([(a if t == 0 else b) + rng.normal(size=64) * 0.8 for t in truth]).astype("float32")
    got = sp.split_two(vecs, np.full(20, 3.0, "float32"), np.repeat(np.arange(10), 2))
    assert (got == truth).all() or (got == 1 - truth).all()
    who = np.array([0] * 100 + [-1] * 60 + [1] * 200)
    assert [x[2] for x in sp.runs(who, 6.0)] == ["speaker_0", "speaker_1"]


# ================================================================ butun yo'l: qo'ng'iroq → soxta nutq xizmati → ball
class Speech:
    def __init__(self):
        self.stt, self.ready, self.posts, self.err, self.spans = GOOD, True, 0, None, []
        self.voices = {"speaker_1": {"emb": [1.0, 0.1, 0.0], "lively": 3.0, "cuts": 0}, "speaker_0": {"emb": [0.0, 1.0, 0.2], "lively": 2.0, "cuts": 1}}

    def app(self):
        app = web.Application(client_max_size=2 ** 26)
        app.router.add_get("/rec/{n}.mp3", lambda _: web.Response(body=b"ID3" + b"0" * 5000, content_type="audio/mpeg"))
        app.router.add_get("/health", self.health)
        app.router.add_post("/transcribe", self.transcribe)
        app.router.add_post("/voice", self.voice)
        return app

    async def health(self, _):
        return web.json_response({"ready": self.ready, "state": "ready" if self.ready else "download", "pct": 40, "error": None, "model": "uz", "speed": 1.4})

    async def voice(self, request):
        if not self.ready:
            return web.json_response({"error": "download"}, status=503)
        self.spans.append(request.query["spans"])
        return web.json_response({"emb": [1.0, 0.1, 0.0]})

    async def transcribe(self, request):
        self.posts += 1
        assert len(await request.read()) > 0
        if not self.ready:
            return web.json_response({"error": "download"}, status=503)
        if self.err:
            return web.json_response({"error": self.err}, status=422)
        return web.json_response({**self.stt, "speakers": self.voices})


@pytest.fixture
async def local(ctx, team):
    f = Speech()
    async with TestServer(f.app()) as srv:
        f.base = str(srv.make_url("")).rstrip("/")
        ctx.config = replace(ctx.config, speech_url=f.base, elevenlabs_api_key=None, anthropic_api_key=None, twilio_api_url=f.base,
                             twilio_account_sid="AC1", twilio_auth_token="t", twilio_api_key="k", twilio_api_secret="s", twilio_number="+13125550000")
        async with ctx.sessionmaker() as s:
            await put_setting(s, callai.STATE_KEY, {"since": (utcnow() - timedelta(hours=30)).isoformat(timespec="seconds")})
            await s.commit()
        yield f


async def test_local_analysis_without_keys(ctx, team, local):
    assert ctx.config.callai_enabled and not ctx.config.callai_cloud
    await add_lead(ctx)
    cid = await add_call(ctx, local)
    assert await callai.run(ctx) == 1
    rv = await get_review(ctx, cid)
    assert rv.status == "done" and rv.score > 75 and rv.result["engine"] == "local" and rv.metrics["mgr"]["who"] == "A"
    assert "emb" not in str(rv.metrics) and "ids" not in rv.metrics  # mijozning ovoz izi hech qayerda saqlanmaydi
    async with ctx.sessionmaker() as s:
        sales = await s.scalar(select(User).where(User.tg_id == SALES))
        assert (await get_setting(s, callai.VOICE_KEY))[str(sales.id)]["n"] == 1
    msg = (await outbox(ctx, SALES))[-1]
    assert "Umumiy ball" in msg and "so'z va ovoz bo'yicha" in msg and "Rizoiddin Karimov" in msg
    # keyingi suhbatda gapidan bilib bo'lmaydi — ovozidan taniydi
    local.stt = words(("speaker_0", "Alo salom yaxshimisiz ishlar qalay bolalar katta bo'lyaptimi"), ("speaker_1", "Yaxshi rahmat o'zingiz qalaysiz hammasi joyidami"),
                      ("speaker_0", "Rahmat hammasi joyida ishlab yuribmiz"))
    two = await add_call(ctx, local, n=2, ago=5)
    await callai.run(ctx)
    rv = await get_review(ctx, two)
    assert rv.metrics["mgr"]["how"] == "voice" and rv.metrics["mgr"]["who"] == "B" and rv.score is not None


async def test_not_ready_service_keeps_queue(ctx, team, local):
    local.ready = False
    cid = await add_call(ctx, local)
    assert await callai.run(ctx) == 0
    rv = await get_review(ctx, cid)
    assert rv.status == "queued" and rv.attempts == 0 and "tayyor emas" in rv.error
    assert not [m for m in await outbox(ctx, OWNER) if "to'xtadi" in m]  # model yuklanayotgani uchun rahbar bezovta qilinmaydi
    async with TestClient(TestServer(build_app(ctx))) as client:
        _, st = await call(client, OWNER, "callai")
        assert st["engine"] == "local" and not st["speech"]["ready"] and "40%" in st["speech"]["text"]
    await callai.run(ctx, utcnow() + timedelta(hours=3))  # 2 soatdan oshdi — endi rahbar biladi
    assert len([m for m in await outbox(ctx, OWNER) if "to'xtadi" in m]) == 1
    local.ready = True
    assert await callai.run(ctx, utcnow() + timedelta(hours=3, minutes=6)) == 1


async def test_broken_recording_does_not_block_queue(ctx, team, local):
    local.err = "InvalidDataError"
    cid = await add_call(ctx, local)
    for h in range(8):
        await callai.run(ctx, utcnow() + timedelta(hours=h))
    rv = await get_review(ctx, cid)
    assert rv.status == "failed" and "InvalidDataError" in rv.error


async def test_owner_marks_manager_and_rates(ctx, team, local):
    local.voices = {}
    local.stt = words(("speaker_0", "Alo salom yaxshimisiz ishlar qalay bolalar katta bo'lyaptimi"), ("speaker_1", "Yaxshi rahmat o'zingiz qalaysiz hammasi joyidami"),
                      ("speaker_0", "Rahmat hammasi joyida ishlab yuribmiz"))
    cid = await add_call(ctx, local)
    await callai.run(ctx)
    assert "Menejer kim?" in (await outbox(ctx, SALES))[-1]
    async with TestClient(TestServer(build_app(ctx))) as client:
        _, d = await call(client, SALES, f"calls/{cid}")
        assert d["review"]["score"] is None and d["review"]["ask"] and d["report"]["mgr"] is None and [x["id"] for x in d["report"]["speakers"]] == ["A", "B"]
        assert (await call(client, OWNER, f"calls/{cid}/rate", body={"score": 50}))[0] == 400  # hali ball yo'q
        assert (await call(client, SALES, f"calls/{cid}/manager", body={"who": "Z"}))[0] == 400
        st, d = await call(client, SALES, f"calls/{cid}/manager", body={"who": "B"})
        assert st == 200 and d["review"]["score"] is not None and not d["review"]["ask"] and d["report"]["mgr"] == "B" and d["report"]["lines"][1]["who"] == "m"
        assert (await call(client, SALES, f"calls/{cid}/rate", body={"score": 50}))[0] == 403
        assert (await call(client, OWNER, f"calls/{cid}/rate", body={"score": 140}))[0] == 400
        st, d = await call(client, OWNER, f"calls/{cid}/rate", body={"score": 55})
        assert st == 200 and d["report"]["human"] == 55
        _, st = await call(client, OWNER, "callai")
        assert st["learn"]["n"] == 1 and not st["learn"]["on"] and st["voices"] == [] and st["cloud"] is False
        _, d = await call(client, OWNER, f"calls/{cid}/rate", body={"score": None})
        assert d["report"]["human"] is None
    # odam ko'rsatgan menejerning ovozi yozuvdan yodlanadi: faqat uning gaplari so'raladi, xizmat tayyor bo'lmasa — kutadi
    local.ready = False
    await callai.run(ctx)
    assert local.spans == []
    local.ready = True
    await callai.run(ctx)
    rv = await get_review(ctx, cid)
    want = ",".join(f"{x['t']}-{x['e']}" for x in rv.lines if x["s"] == "B")
    assert local.spans == [want] and rv.metrics["mgr"] == {"who": "B", "how": "hand", "learned": True}
    async with ctx.sessionmaker() as s:
        sales = await s.scalar(select(User).where(User.tg_id == SALES))
        assert (await get_setting(s, callai.VOICE_KEY))[str(sales.id)]["n"] == 1 and await get_setting(s, callai.LEARN_KEY) == []
    await callai.run(ctx)
    assert len(local.spans) == 1


async def test_engine_choice_and_forget_voice(ctx, team, local):
    await add_call(ctx, local)
    await callai.run(ctx)
    async with TestClient(TestServer(build_app(ctx))) as client:
        _, st = await call(client, OWNER, "callai")
        uid = st["voices"][0]["id"]
        st, body = await call(client, OWNER, "callai/forget", body={"id": uid})
        assert st == 200 and body["voices"] == [] and (await call(client, OWNER, "callai/forget", body={"id": uid}))[0] == 400
        _, r = await call(client, OWNER, "callai/check", body={})
        assert r["ok"] and r["state"]["engine"] == "local"
        assert (await call(client, OWNER, "callai", body={"engine": "x"}))[0] == 400
        _, st = await call(client, OWNER, "callai", body={"engine": "cloud"})
        assert st["engine"] == "local"  # kalitlar yo'q — o'zimizniki ishlayveradi
        ctx.config = replace(ctx.config, elevenlabs_api_key="a", anthropic_api_key="b")
        _, st = await call(client, OWNER, "callai")
        assert st["engine"] == "cloud" and st["cloud"]
