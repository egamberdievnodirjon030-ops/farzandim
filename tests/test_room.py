"""Ilova ichidagi video dars: token, kirish qoidalari, signal serveri, kutish zali, dars boshlanishi/yakuni, yozuv."""
from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Lesson, Recording, RoomEvent, User
from lisanbot.services import coins
from lisanbot.services.core import set_policy_value
from lisanbot.web import build_app
from lisanbot.webapp.room import ice_servers, read_room_token, room_token, sign, verify

from .test_materials import student_of_teacher
from .test_webapp import call

TEACHER, STUDENT = 2004, 7901


@pytest.fixture
async def client(ctx, tmp_path):
    ctx.config = replace(ctx.config, recordings_dir=str(tmp_path / "rec"), materials_dir=str(tmp_path / "m"))
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def lesson(ctx, team, minutes=2) -> tuple[int, int]:
    sid = await student_of_teacher(ctx, team, STUDENT)
    async with ctx.sessionmaker() as s:
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", starts_at=utcnow() + timedelta(minutes=minutes))
        s.add(les)
        await s.commit()
        return les.id, sid


async def recv(ws, kind, timeout=3.0):
    """Berilgan turdagi xabar kelguncha kutadi (boshqalarini o'tkazib yuboradi)."""
    async def go():
        while True:
            m = await ws.receive_json()
            if m.get("t") == kind:
                return m
    return await asyncio.wait_for(go(), timeout)


def test_tokens():
    tok = room_token("1:A", 5, 9)
    assert read_room_token("1:A", tok) == (5, 9)
    assert read_room_token("1:B", tok) is None  # boshqa bot tokeni
    assert read_room_token("1:A", "6" + tok[1:]) is None  # soxtalashtirilgan (boshqa dars)
    old = sign("1:A", "room", "5.9", ttl=-10)
    assert verify("1:A", "room", old) is None  # muddati o'tgan


async def test_ice_servers_with_coturn_secret(ctx):
    ctx.config = replace(ctx.config, turn_secret="s3cret", public_base_url="https://bot.lisan.uz")
    servers = await ice_servers(ctx, 7)
    turn = servers[-1]
    assert turn["urls"][0] == "turn:bot.lisan.uz:3478?transport=udp" and turn["username"].endswith(":7") and turn["credential"]


async def test_room_access_rules(client, ctx, team):
    lid, sid = await lesson(ctx, team, minutes=40)
    status, r = await call(client, STUDENT, f"lessons/{lid}/room", {})
    assert status == 400 and "daqiqa oldin" in r["error"]  # o'quvchi 15 daqiqa oldin kira oladi
    status, r = await call(client, TEACHER, f"lessons/{lid}/room", {})
    assert status == 200 and r["url"].startswith("/room/?t=") and r["role"] == "teacher"
    status, r = await call(client, 2002, f"lessons/{lid}/room", {})  # sotuv — begona
    assert status == 403
    status, r = await call(client, 2003, f"lessons/{lid}/room", {})  # administrator — kuzatuvchi
    assert r["role"] == "observer"
    resp = await client.get("/app/room/info?t=bad")
    assert resp.status == 403
    resp = await client.get("/room/")
    assert resp.status == 200 and "room.js" in await resp.text()


async def test_signaling_chat_start_end_and_recording(client, ctx, team):
    lid, sid = await lesson(ctx, team, minutes=2)
    t_tok = room_token(ctx.config.bot_token, lid, team["teacher"])
    s_tok = room_token(ctx.config.bot_token, lid, sid)
    info = await (await client.get(f"/app/room/info?t={t_tok}")).json()
    assert info["me"]["role"] == "teacher" and info["ice"][0]["urls"]
    wt = await client.ws_connect(f"/app/room/ws?t={t_tok}")
    w1 = await recv(wt, "welcome")
    assert w1["peers"] == [] and w1["lesson"]["status"] == "scheduled"
    ws_ = await client.ws_connect(f"/app/room/ws?t={s_tok}")
    w2 = await recv(ws_, "welcome")
    assert [p["role"] for p in w2["peers"]] == ["teacher"]
    joined = await recv(wt, "join")
    assert joined["peer"]["role"] == "student"
    # ikkalasi ham kirdi — dars o'zi boshlanadi
    st = await recv(wt, "lesson")
    assert st["status"] == "in_progress"
    # signal (SDP/ICE) faqat manzilga yetadi
    await ws_.send_json({"t": "signal", "to": w1["pid"], "data": {"sdp": {"type": "offer", "sdp": "v=0"}}})
    sig = await recv(wt, "signal")
    assert sig["from"] == w2["pid"] and sig["data"]["sdp"]["type"] == "offer"
    await wt.send_json({"t": "chat", "text": "Salom! <b>bugun</b> 5-dars"})
    msg = await recv(ws_, "chat")
    assert msg["name"] == "Malika Teacher" and "<b>" in msg["text"]  # matn sifatida, ekranda escape qilinadi
    await ws_.send_json({"t": "state", "state": {"hand": True, "mic": False, "evil": "x"}})
    stt = await recv(wt, "state")
    assert stt["state"]["hand"] is True and "evil" not in stt["state"]
    await ws_.send_json({"t": "mute", "pid": "all"})  # o'quvchi boshqara olmaydi
    await wt.send_json({"t": "mute", "pid": w2["pid"]})
    assert (await recv(ws_, "mute"))["by"] == "Malika Teacher"
    # yozuv: o'qituvchi bo'laklarni yuklaydi
    rid = "ab12cd34ef56ab12"
    for seq, chunk in enumerate([b"A" * 1000, b"B" * 500], 1):
        r = await client.post(f"/app/room/rec?t={t_tok}&rid={rid}&seq={seq}", data=chunk, headers={"Content-Type": "video/webm"})
        assert r.status == 200
    r = await client.post(f"/app/room/rec?t={t_tok}&rid={rid}&seq=2", data=b"B" * 500)  # takror — qabul qilinmaydi
    assert (await r.json()).get("dup")
    r = await client.post(f"/app/room/rec?t={s_tok}&rid={rid}&seq=3", data=b"x")  # o'quvchi yozuv yuklamaydi
    assert r.status == 403
    # o'qituvchi darsni yakunlaydi
    await wt.send_json({"t": "end"})
    assert (await recv(ws_, "ended"))["status"] == "done"
    r = await client.post(f"/app/room/rec/done?t={t_tok}&rid={rid}&dur=3000")
    assert r.status == 200
    async with ctx.sessionmaker() as s:
        les = await s.get(Lesson, lid)
        rec = await s.scalar(select(Recording).where(Recording.rid == rid))
        assert les.status == "done" and les.teacher_joined_at is not None
        assert rec.size == 1500 and rec.done and les.recording == "confirmed" and les.recording_url == f"rec:{rec.id}"
        kinds = [e.kind for e in await s.scalars(select(RoomEvent).where(RoomEvent.lesson_id == lid))]
        assert kinds.count("join") == 2
    # yozuvni ko'rish (imzolangan havola, video o'ynatgich uchun)
    status, recs = await call(client, 2003, f"lessons/{lid}/recordings")
    resp = await client.get(recs["recordings"][0]["url"])
    assert resp.status == 200 and len(await resp.read()) == 1500
    resp = await client.get(f"/app/rec/{rec.id}?k=bad")
    assert resp.status == 403
    assert coins  # coin tasdiqlanishi recording_confirmed orqali


async def test_waiting_room_admit(client, ctx, team):
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "video_waiting_room", True, None)
        await s.commit()
    lid, sid = await lesson(ctx, team, minutes=2)
    wt = await client.ws_connect(f"/app/room/ws?t={room_token(ctx.config.bot_token, lid, team['teacher'])}")
    await recv(wt, "welcome")
    ws_ = await client.ws_connect(f"/app/room/ws?t={room_token(ctx.config.bot_token, lid, sid)}")
    await recv(ws_, "lobby")
    knock = await recv(wt, "knock")
    async with ctx.sessionmaker() as s:
        assert (await s.get(Lesson, lid)).status == "scheduled"  # kutish zalida — dars boshlanmaydi
    await wt.send_json({"t": "admit", "pid": knock["pid"]})
    w = await recv(ws_, "welcome")
    assert w["peers"][0]["role"] == "teacher"
    assert (await recv(wt, "lesson"))["status"] == "in_progress"
    assert User


async def test_sales_joins_trial_and_stays_after_teacher_ends(client, ctx, team):
    from lisanbot.models import Course, Role, StudentStatus
    from lisanbot.services import people

    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, "Lid Sinov", None, course_id=course.id,
                                             tz="America/New_York", sales_id=team["sales"])
        await people.redeem_invite(s, inv.token, 7950, None)
        st.status = StudentStatus.TRIAL
        les = Lesson(student_id=st.id, teacher_id=team["teacher"], kind="trial", starts_at=utcnow() + timedelta(minutes=2))
        s.add(les)
        await s.commit()
        lid, sid = les.id, st.id
    status, r = await call(client, 7950, f"lessons/{lid}/room", {})
    assert status == 409 and r["code"] == "consent"  # sinovdan oldin rozilik
    status, _ = await call(client, 7950, "student/consent", {})
    status, r = await call(client, 7950, f"lessons/{lid}/room", {})
    assert status == 200 and r["role"] == "student"
    status, r = await call(client, 2002, f"lessons/{lid}/room", {})  # lidning sotuv menejeri
    assert status == 200 and r["role"] == "sales"
    status, d = await call(client, 2002, "sales/leads")
    assert any(x["id"] == sid and x["trial_room"] and x["trial_id"] == lid for x in d["leads"])

    tok = lambda uid: room_token(ctx.config.bot_token, lid, uid)  # noqa: E731
    wt = await client.ws_connect(f"/app/room/ws?t={tok(team['teacher'])}")
    await recv(wt, "welcome")
    ws_ = await client.ws_connect(f"/app/room/ws?t={tok(sid)}")
    await recv(ws_, "welcome")
    wm = await client.ws_connect(f"/app/room/ws?t={tok(team['sales'])}")
    wel = await recv(wm, "welcome")
    assert {p["role"] for p in wel["peers"]} == {"teacher", "student"}
    assert wel["lesson"]["status"] == "in_progress"  # o'qituvchi va o'quvchi kirgach o'zi boshlandi
    await wt.send_json({"t": "end"})
    assert (await recv(wt, "ended"))["status"] == "done"
    assert (await recv(ws_, "sales-talk"))["by"] == "Malika Teacher"  # o'quvchi menejer bilan qoladi
    await recv(wm, "sales-talk")
    await wm.send_json({"t": "chat", "text": "Darsingiz qanday o'tdi?"})
    assert (await recv(ws_, "chat"))["text"] == "Darsingiz qanday o'tdi?"
    status, r = await call(client, 2002, f"lessons/{lid}/room", {})  # tugagach 1 soatgacha qayta kirish mumkin
    assert status == 200
    status, r = await call(client, TEACHER, f"lessons/{lid}/room", {})
    assert status == 400
    for w in (wt, ws_, wm):
        await w.close()
