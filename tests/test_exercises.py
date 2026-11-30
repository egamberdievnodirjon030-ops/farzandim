"""Mashqlar: o'qituvchi yaratadi, o'quvchi topshiradi (test, qisqa javob, yozma, ovozli), o'qituvchi baholaydi."""
from __future__ import annotations

import json
from dataclasses import replace

import aiohttp
from aiogram.methods import SendMessage

from lisanbot.bot.telegram import make_bot
from lisanbot.services.exercises import normalize

from . import test_bot_e2e as e2e
from . import test_webapp as wa
from .test_materials import student_of_teacher
from .test_webapp import call, init_for

client = wa.client
TEACHER, ADMIN = 2004, 2003

QUIZ = [
    {"type": "choice", "prompt": "I ___ to school yesterday", "options": ["go", "went", "gone"], "answer": 1},
    {"type": "short", "prompt": "Past of 'have'", "accept": "had"},
    {"type": "text", "prompt": "Write 3 sentences about your job", "points": 5},
    {"type": "audio", "prompt": "Introduce yourself (1 min)", "points": 4},
]


def test_normalize_short_answers():
    assert normalize("  Went. ") == normalize("went") and normalize("o‘qituvchi") == normalize("o'qituvchi")


async def test_full_exercise_flow(client, ctx, team, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "m"))
    tg = e2e.FakeTelegram()
    ctx.bot = make_bot("123456:TEST", session=tg)
    sid = await student_of_teacher(ctx, team, 7801)
    other = await student_of_teacher(ctx, team, 7802, "Vali")
    # o'qituvchi: xato bilan, so'ng to'g'ri
    status, err = await call(client, TEACHER, "exercises", {"title": "5-dars", "questions": [{"type": "choice", "prompt": "x", "options": ["a"]}]})
    assert status == 400 and "2 ta variant" in err["error"]
    status, r = await call(client, TEACHER, "exercises", {"title": "5-dars", "student_id": sid, "questions": QUIZ})
    assert status == 200 and r["status"] == "draft"
    eid = r["id"]
    status, lst = await call(client, 7801, "exercises")
    assert lst["exercises"] == []  # qoralama o'quvchiga ko'rinmaydi
    status, r = await call(client, TEACHER, f"exercises/{eid}/publish", {})
    assert status == 200 and r["notified"] == 1
    status, lst = await call(client, 7802, "exercises")
    assert lst["exercises"] == []  # boshqa o'quvchiga berilmagan
    status, d = await call(client, 7801, f"exercises/{eid}")
    assert "answer" not in d["questions"][0] and "accept" not in d["questions"][1]  # javoblar yashirin
    # o'quvchi: javoblar + ovoz yozuvi
    form = aiohttp.FormData()
    form.add_field("answers", json.dumps({"q1": 1, "q2": " Had. ", "q3": "I am a driver. I drive trucks. I like it."}))
    form.add_field("file_q4", b"OggS-voice", filename="ovoz-q4.webm", content_type="audio/webm")
    resp = await client.post(f"/app/api/exercises/{eid}/submit", data=form, headers={"Authorization": "tma " + init_for(7801)})
    body = await resp.json()
    assert resp.status == 200 and body["status"] == "submitted" and body["auto_score"] == 2, body
    status, again = await call(client, 7801, f"exercises/{eid}/submit", {"answers": {"q1": 0}})
    assert status == 400  # ikkinchi marta topshirib bo'lmaydi
    # o'qituvchi: ro'yxat, fayl, baholash
    status, subs = await call(client, TEACHER, f"exercises/{eid}/submissions")
    assert len(subs["submissions"]) == 1 and subs["submissions"][0]["status"] == "submitted"
    sub_id = subs["submissions"][0]["id"]
    r = await client.get(f"/app/api/submissions/{sub_id}/file/q4", headers={"Authorization": "tma " + init_for(TEACHER)})
    assert r.status == 200 and await r.read() == b"OggS-voice"
    r = await client.get(f"/app/api/submissions/{sub_id}/file/q4", headers={"Authorization": "tma " + init_for(7802)})
    assert r.status == 404  # boshqa o'quvchi ko'rmaydi
    status, bad = await call(client, TEACHER, f"submissions/{sub_id}/grade", {"points": {"q3": 9}})
    assert status == 400
    status, g = await call(client, TEACHER, f"submissions/{sub_id}/grade", {"points": {"q3": 4}, "returned": True,
                                                                            "comment": "Audio qisqa, qayta yozing"})
    assert g["status"] == "returned"
    # qayta topshirish (eski ovoz qoladi), so'ng baho
    status, r2 = await call(client, 7801, f"exercises/{eid}/submit", {"answers": {"q1": 1, "q2": "had", "q3": "Better text"}})
    assert status == 200 and r2["status"] == "submitted"
    status, g = await call(client, TEACHER, f"submissions/{sub_id}/grade", {"points": {"q3": 5, "q4": 3}, "comment": "Zo'r!"})
    assert g["status"] == "graded" and g["score"] == 2 + 5 + 3
    status, d = await call(client, 7801, f"exercises/{eid}")
    assert d["mine"]["score"] == 10 and d["questions"][0]["answer"] == 1  # baholangach to'g'ri javoblar ochiladi
    await ctx_flush(ctx)
    texts = [m.text for m in tg.calls if isinstance(m, SendMessage) and m.chat_id == 7801]
    assert any("Yangi mashq" in x for x in texts) and any("10/11" in x for x in texts)
    assert other


async def test_auto_only_quiz_graded_instantly_and_permissions(client, ctx, team):
    sid = await student_of_teacher(ctx, team, 7811)
    status, r = await call(client, TEACHER, "exercises", {"title": "Quiz", "publish": True,
                                                          "questions": QUIZ[:2]})  # hamma o'quvchilarimga
    eid = r["id"]
    status, r = await call(client, 7811, f"exercises/{eid}/submit", {"answers": {"q1": 2, "q2": "had"}})
    assert r["status"] == "graded" and r["score"] == 1 and r["max_score"] == 2
    status, _ = await call(client, 7811, "exercises", {"title": "x", "questions": QUIZ[:1]})  # o'quvchi yaratmaydi
    assert status == 403
    status, _ = await call(client, ADMIN, "exercises", {"title": "Admin quiz", "questions": QUIZ[:1]})
    assert status == 400  # administrator aniq o'quvchini tanlashi kerak
    status, _ = await call(client, ADMIN, "exercises", {"title": "Admin quiz", "student_id": sid, "questions": QUIZ[:1]})
    assert status == 200
    status, _ = await call(client, 7811, f"exercises/{eid}/submit", {"answers": {}})
    assert status == 400


async def ctx_flush(ctx):
    from lisanbot.scheduler import Scheduler

    await Scheduler(ctx).flush_outbox(limit=200)
