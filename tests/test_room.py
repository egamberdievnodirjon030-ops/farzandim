"""Ilova ichidagi video dars: token, kirish qoidalari, signal serveri, chat, mikrofonlar, viktorina, doska, yozuv, yakun."""
from __future__ import annotations

import asyncio
from datetime import timedelta

from sqlalchemy import select

from farzandim.config import Config
from farzandim.models import LiveChat, LiveLesson, XpEntry
from farzandim.security import sign
from farzandim.timeutil import utcnow
from farzandim.web.room import ice_servers, read_room_token, room_token

from .conftest import api
from .test_api import PARENT, TEACHER, _new_family


async def recv(ws, kind, timeout=3.0):
    """Berilgan turdagi xabar kelguncha kutadi (boshqalarini o'tkazib yuboradi)."""
    async def go():
        while True:
            m = await ws.receive_json()
            if m.get("t") == kind:
                return m
    return await asyncio.wait_for(go(), timeout)


async def nothing(ws, kind, timeout=0.4) -> bool:
    try:
        await recv(ws, kind, timeout)
    except asyncio.TimeoutError:
        return True
    return False


def local(minutes: int) -> str:
    return (utcnow() + timedelta(hours=5, minutes=minutes)).strftime("%Y-%m-%dT%H:%M")  # Toshkent vaqti (+5)


def test_tokens_and_turn():
    tok = room_token("k1", 5, 9)
    assert read_room_token("k1", tok) == (5, 9)
    assert read_room_token("k2", tok) is None  # boshqa kalit
    assert read_room_token("k1", "6" + tok[1:]) is None  # soxtalashtirilgan (boshqa dars)
    assert read_room_token("k1", sign("k1", "room", "5.9", ttl=-10)) is None  # muddati o'tgan
    cfg = Config(turn_secret="s3cret", public_base_url="https://farzandim.uz")
    turn = ice_servers(cfg, 7)[-1]
    assert turn["urls"][0] == "turn:farzandim.uz:3478?transport=udp" and turn["username"].endswith(":7") and turn["credential"]
    assert len(ice_servers(Config(), 7)) == 1  # TURN sozlanmagan — faqat STUN


async def test_room_lesson_flow(seeded, make_client):
    ctx = seeded
    teacher = await make_client(*TEACHER)
    item = (await api(teacher, "POST", "admin/live", json={
        "title": "Mantiq: jonli dars", "grade": 4, "starts_at": local(3), "is_free": True, "room": True}))["item"]
    lid = item["id"]
    assert item["room"] and item["state"] == "soon"
    link = (await api(teacher, "POST", "admin/live", json={
        "title": "Zoom dars", "grade": 4, "starts_at": local(3), "room": False, "url": "https://zoom.us/j/1"}))["item"]
    await api(teacher, "POST", "admin/live", status=400, json={"title": "Havolasiz", "starts_at": local(3), "room": False})

    # --- kirish havolalari: o'qituvchi, Aziza (4-sinf), yangi oiladan 4-sinf bola; Bobur (2-sinf) — yo'q
    t_url = (await api(teacher, "POST", f"live/{lid}/room"))["url"]
    parent = await make_client(*PARENT)
    me = await api(parent, "GET", "me")
    kids = {k["grade"]: k for k in me["children"]}
    await api(parent, "POST", "parent/switch", json={"child_id": kids[2]["id"]})
    await api(parent, "POST", f"live/{lid}/room", status=403)
    await api(parent, "POST", "parent/switch", json={"child_id": kids[4]["id"]})
    a_url = (await api(parent, "POST", f"live/{lid}/room"))["url"]
    await api(parent, "POST", f"live/{link['id']}/room", status=400)  # tashqi havolali dars
    other, _ = await _new_family(make_client, grade=4, name="Jasur Olimov")
    j_url = (await api(other, "POST", f"live/{lid}/room"))["url"]
    tok = lambda url: url.split("?t=")[1]  # noqa: E731
    assert (await teacher.get("/room/")).status == 200
    assert (await teacher.get("/room/info?t=bad")).status == 403
    info = await (await teacher.get(f"/room/info?t={tok(a_url)}")).json()
    assert info["me"]["role"] == "student" and info["ice"][0]["urls"] and info["live"]["title"] == "Mantiq: jonli dars"
    bad = await teacher.get(f"/room/ws?t={tok(t_url)}", headers={"Origin": "https://evil.example"})
    assert bad.status == 403

    # --- signal serveri
    wt = await teacher.ws_connect(f"/room/ws?t={tok(t_url)}")
    w1 = await recv(wt, "welcome")
    assert w1["peers"] == [] and w1["role"] == "teacher"
    assert (await recv(wt, "lesson"))["live"]["started_at"]  # o'qituvchi kirdi — dars boshlandi
    wa = await teacher.ws_connect(f"/room/ws?t={tok(a_url)}")  # bitta ilova (xonalar xotirada)
    w2 = await recv(wa, "welcome")
    assert [p["role"] for p in w2["peers"]] == ["teacher"] and w2["live"]["status"] == "live"
    assert (await recv(wt, "join"))["peer"]["name"] == "Aziza Karimova"  # o'qituvchi to'liq ismni ko'radi
    wj = await teacher.ws_connect(f"/room/ws?t={tok(j_url)}")
    w3 = await recv(wj, "welcome")
    assert next(p for p in w3["peers"] if p["role"] == "student")["name"] == "Aziza K."
    assert (await recv(wa, "join"))["peer"]["name"] == "Jasur O."  # sinfdoshlar — qisqa ism
    await recv(wt, "join")
    await wj.send_json({"t": "signal", "to": w1["pid"], "data": {"sdp": {"type": "offer", "sdp": "v=0"}}})
    sig = await recv(wt, "signal")
    assert sig["from"] == w3["pid"] and sig["data"]["sdp"]["type"] == "offer"

    # --- chat: jurnalga yoziladi, o'qituvchi yopa oladi
    await wa.send_json({"t": "chat", "text": "Salom! <b>savol</b> bor"})
    msg = await recv(wj, "chat")
    assert msg["name"] == "Aziza K." and "<b>" in msg["text"]  # matn sifatida, ekranda escape qilinadi
    await wt.send_json({"t": "chat-lock", "on": True})
    assert (await recv(wa, "flags"))["chat_lock"] is True
    await asyncio.sleep(0.8)
    await wa.send_json({"t": "chat", "text": "yana"})
    assert "yopdi" in (await recv(wa, "notice"))["text"]
    async with ctx.sessionmaker() as s:
        rows = list(await s.scalars(select(LiveChat).where(LiveChat.live_id == lid)))
        assert [r.name for r in rows] == ["Aziza Karimova"]
    log = await api(teacher, "GET", f"admin/live/{lid}/chat")
    assert log["items"][0]["text"].startswith("Salom!")

    # --- mikrofonlar yopiq: o'quvchi o'zi yoqa olmaydi, o'qituvchi so'z beradi
    await wt.send_json({"t": "mic-lock", "on": True})
    await recv(wa, "flags")
    await wa.send_json({"t": "state", "state": {"mic": True, "hand": True, "screen": True, "evil": "x"}})
    st = await recv(wt, "state")
    assert st["state"]["mic"] is False and st["state"]["hand"] is True and st["state"]["screen"] is False and "evil" not in st["state"]
    await wt.send_json({"t": "speak", "pid": w2["pid"], "on": True})
    assert (await recv(wa, "speak"))["on"] is True
    assert (await recv(wt, "state"))["can_speak"] is True  # o'qituvchi ro'yxatida «so'z berilgan»
    await wa.send_json({"t": "state", "state": {"mic": True}})
    assert (await recv(wt, "state"))["state"]["mic"] is True
    await wa.send_json({"t": "mute", "pid": "all"})  # o'quvchi boshqara olmaydi
    assert await nothing(wj, "mute")

    # --- doska: o'quvchi faqat ruxsat berilganda chizadi
    op = {"k": "seg", "c": "#000", "w": 3, "p": [[0.1, 0.1], [0.2, 0.2]]}
    await wa.send_json({"t": "wb", "op": op})
    assert await nothing(wt, "wb")
    await wt.send_json({"t": "wb-all", "on": True})
    await wa.send_json({"t": "wb", "op": op})
    assert (await recv(wt, "wb"))["op"]["p"] == op["p"]

    # --- tezkor savol: o'quvchilarga to'g'ri javob yuborilmaydi; hamma javob bergach natija, XP
    bank = await (await teacher.get(f"/room/bank?t={tok(t_url)}")).json()
    assert bank["items"] and all(len(x["options"]) >= 2 for x in bank["items"])
    assert (await parent.get(f"/room/bank?t={tok(a_url)}")).status == 403
    await wt.send_json({"t": "quiz", "q": {"text": "7 × 8 = ?", "options": ["54", "56", "64"], "correct": 1, "seconds": 20}})
    qa = await recv(wa, "quiz")
    assert "correct" not in qa["q"] and qa["q"]["options"] == ["54", "56", "64"]
    assert (await recv(wt, "quiz"))["q"]["correct"] == 1
    await recv(wj, "quiz")
    await wa.send_json({"t": "quiz-answer", "id": qa["q"]["id"], "i": 1})
    assert (await recv(wa, "quiz-ok"))["i"] == 1
    await wa.send_json({"t": "quiz-answer", "id": qa["q"]["id"], "i": 0})  # ikkinchi marta — hisobga olinmaydi
    assert (await recv(wt, "quiz-progress"))["answered"] == 1
    await wj.send_json({"t": "quiz-answer", "id": qa["q"]["id"], "i": 2})
    ra, rj = await recv(wa, "quiz-result"), await recv(wj, "quiz-result")
    assert ra["counts"] == [0, 1, 1] and ra["correct"] == 1 and ra["mine"] == 1 and ra["xp"] == 15
    assert rj["mine"] == 2 and rj["xp"] == 0 and ra["top"][0] == {"name": "Aziza K.", "points": 15, "right": 1}
    async with ctx.sessionmaker() as s:
        xp = list(await s.scalars(select(XpEntry).where(XpEntry.reason == "live")))
        assert [(x.user_id, x.amount) for x in xp] == [(kids[4]["id"], 15)]

    # --- o'qituvchi chiqaradi
    await wt.send_json({"t": "kick", "pid": w3["pid"]})
    await recv(wj, "kicked")
    assert (await recv(wa, "leave"))["pid"] == w3["pid"]

    # --- yozuv: o'qituvchi bo'laklarni yuklaydi, o'quvchilar keyin ko'radi
    rid = "ab12cd34ef56ab12cd34"
    for seq, chunk in enumerate([b"A" * 1000, b"B" * 500], 1):
        r = await teacher.post(f"/room/rec?t={tok(t_url)}&rid={rid}&seq={seq}", data=chunk, headers={"Content-Type": "video/webm"})
        assert r.status == 200
    r = await teacher.post(f"/room/rec?t={tok(t_url)}&rid={rid}&seq=2", data=b"B" * 500)
    assert (await r.json()).get("dup")  # takror — qabul qilinmaydi
    r = await parent.post(f"/room/rec?t={tok(a_url)}&rid={rid}&seq=3", data=b"x")
    assert r.status == 403  # o'quvchi yozuv yuklamaydi

    # --- dars yakuni
    await wt.send_json({"t": "end"})
    assert "by" in await recv(wa, "ended")
    r = await teacher.post(f"/room/rec/done?t={tok(t_url)}&rid={rid}&dur=2400")
    assert r.status == 200
    async with ctx.sessionmaker() as s:
        x = await s.get(LiveLesson, lid)
        assert x.ended_at is not None and x.recording_media_id
    items = (await api(parent, "GET", "live"))["items"]
    me_item = next(i for i in items if i["id"] == lid)
    assert me_item["state"] == "ended" and me_item["recording"]["kind"] == "video"
    video = await parent.get(me_item["recording"]["url"])
    assert video.status == 200 and len(await video.read()) == 1500
    await api(parent, "POST", f"live/{lid}/room", status=400)  # yakunlangan darsga kirib bo'lmaydi
    for w in (wt, wa, wj):
        await w.close()


async def test_room_waiting_lobby_and_access_time(seeded, make_client):
    teacher = await make_client(*TEACHER)
    lid = (await api(teacher, "POST", "admin/live", json={"title": "Ertangi dars", "grade": 4,
                                                          "starts_at": local(24 * 60), "is_free": True}))["item"]["id"]
    parent = await make_client(*PARENT)
    me = await api(parent, "GET", "me")
    await api(parent, "POST", "parent/switch", json={"child_id": next(k for k in me["children"] if k["grade"] == 4)["id"]})
    r = await api(parent, "POST", f"live/{lid}/room", status=400)
    assert "daqiqa oldin" in r["error"]  # o'quvchi 15 daqiqa oldin kira oladi
    await api(teacher, "POST", f"live/{lid}/room", status=400)  # o'qituvchi — 60 daqiqa oldin

    lid = (await api(teacher, "POST", "admin/live", json={"title": "Kutish zali", "grade": 4,
                                                          "starts_at": local(10), "is_free": True}))["item"]["id"]
    tok = lambda url: url.split("?t=")[1]  # noqa: E731
    wt = await teacher.ws_connect(f"/room/ws?t={tok((await api(teacher, 'POST', f'live/{lid}/room'))['url'])}")
    await recv(wt, "welcome")
    assert await nothing(wt, "lesson")  # boshlanishiga 10 daqiqa bor — dars o'zi boshlanmaydi
    await wt.send_json({"t": "lobby", "on": True})
    await recv(wt, "flags")
    ws_ = await teacher.ws_connect(f"/room/ws?t={tok((await api(parent, 'POST', f'live/{lid}/room'))['url'])}")
    await recv(ws_, "lobby")
    knock = await recv(wt, "knock")
    await ws_.send_json({"t": "chat", "text": "salom"})  # kutish zalida — hech narsa yubora olmaydi
    assert await nothing(wt, "chat")
    await wt.send_json({"t": "admit", "pid": knock["pid"]})
    w = await recv(ws_, "welcome")
    assert w["peers"][0]["role"] == "teacher"
    await wt.send_json({"t": "start"})
    assert (await recv(ws_, "lesson"))["live"]["started_at"]
    items = (await api(parent, "GET", "live"))["items"]
    assert next(i for i in items if i["id"] == lid)["state"] == "live"
    rows = (await api(teacher, "GET", "live"))["items"]
    assert next(i for i in rows if i["id"] == lid)["in_room"] == 1
    for x in (wt, ws_):
        await x.close()
