# ruff: noqa: F811 — client — pytest fixture
"""Kurs videosini to'g'ridan-to'g'ri yuklash: uzilishga chidamlilik, chegaralar, joy nazorati, ekspert huquqi."""
from __future__ import annotations

import asyncio
import os
import time
from dataclasses import replace
from pathlib import Path

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Lesson, Material, Recording, Role
from lisanbot.services import materials as MS
from lisanbot.services import storage

from .conftest import OWNER_TG, make_staff
from .test_room import client as room_client  # noqa: F401 — yozuvlar papkasi vaqtinchalik
from .test_webapp import call, client, init_for, setup_student  # noqa: F401 — fixture

TEACHER_TG, EXPERT_TG = 2004, 2010


def _auth(tg: int) -> dict:
    return {"Authorization": "tma " + init_for(tg)}


async def _send(client, tg: int, uid: str, *parts: bytes, total: int = 0, first: int = 1):
    """Bo'laklarni ketma-ket yuboradi; birinchi rad etilgan (yoki oxirgi) javob: (status, json)."""
    out = (0, {})
    for seq, data in enumerate(parts, first):
        r = await client.post(f"/app/api/lms/library/chunk?uid={uid}&seq={seq}&total={total}", data=data, headers=_auth(tg))
        out = (r.status, await r.json())
        if r.status != 200:
            break
    return out


async def _course(client, title: str) -> tuple[int, int]:
    _, d = await call(client, OWNER_TG, "lms/courses", {"title": title})
    _, c = await call(client, OWNER_TG, f"lms/courses/{d['id']}")
    _, les = await call(client, OWNER_TG, f"lms/modules/{c['tree'][0]['id']}/lessons", {"title": "1.1"})
    return d["id"], les["id"]


async def _cut(client, path: str, tg: int, said: int, sent: bytes) -> None:
    """Telefon tarmog'i bo'lak o'rtasida uzildi: Content-Length katta, lekin faqat bir qismi yetib keldi."""
    _, writer = await asyncio.open_connection(client.server.host, client.server.port)
    writer.write((f"POST {path} HTTP/1.1\r\nHost: x\r\nAuthorization: tma {init_for(tg)}\r\n"
                  f"Content-Type: application/octet-stream\r\nContent-Length: {said}\r\n\r\n").encode() + sent)
    await writer.drain()
    await asyncio.sleep(0.3)
    writer.close()
    await asyncio.sleep(0.3)


async def test_broken_chunk_does_not_corrupt_file(ctx, team, client, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    auth = _auth(OWNER_TG)
    uid, a, b = "abcdef987654", b"A" * 700_000, b"B" * 900_000
    assert (await client.post(f"/app/api/lms/library/chunk?uid={uid}&seq=1", data=a, headers=auth)).status == 200
    await _cut(client, f"/app/api/lms/library/chunk?uid={uid}&seq=2", OWNER_TG, len(b), b[:600_000])
    assert (await client.post(f"/app/api/lms/library/chunk?uid={uid}&seq=2", data=b, headers=auth)).status == 200
    r = await client.post("/app/api/lms/library", json={"upload": {"uid": uid, "name": "dars.mp4", "mime": "video/mp4"}}, headers=auth)
    item = (await r.json())["item"]
    assert item["size"] == len(a) + len(b)
    path = next(p for p in Path(ctx.config.materials_dir).rglob("*.mp4"))
    assert path.read_bytes() == a + b


async def test_broken_recording_chunk_does_not_corrupt_lesson_video(ctx, team, room_client, tmp_path):
    """Dars yozuvi ham xuddi shunday: uzilgan bo'lakning qoldig'i videoning o'rtasida qolib ketmaydi."""
    from lisanbot.webapp.room import room_token

    async with ctx.sessionmaker() as s:
        sid, _ = await setup_student(ctx, team, utcnow())
        les = await s.scalar(select(Lesson).where(Lesson.student_id == sid))
        lid = les.id
    tok = room_token(ctx.config.bot_token, lid, team["teacher"])
    url = f"/app/room/rec?t={tok}&rid=aa11bb22cc33dd55&seq="
    a, b = b"A" * 300_000, b"B" * 400_000
    r = await room_client.post(url + "1", data=a)
    assert r.status == 200, await r.text()
    await _cut(room_client, url + "2", TEACHER_TG, len(b), b[:250_000])
    assert (await room_client.post(url + "2", data=b)).status == 200
    async with ctx.sessionmaker() as s:
        rec = await s.scalar(select(Recording))
    assert rec.size == len(a) + len(b) and (tmp_path / "rec" / rec.path).read_bytes() == a + b


async def test_expert_uploads_video_straight_into_own_lesson(ctx, team, client, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    async with ctx.sessionmaker() as s:
        eid = (await make_staff(s, Role.EXPERT, "Kurs Eksperti", EXPERT_TG)).id
        await s.commit()
    (own, les), (_, foreign) = await _course(client, "Speaking"), await _course(client, "Grammar")
    assert (await call(client, OWNER_TG, "lms/experts", {"user_id": eid, "course_ids": [own]}))[0] == 200
    _, ed = await call(client, EXPERT_TG, f"lms/lessons/{les}/edit")
    assert ed["meta"]["max_mb"] == 2000  # oyna hajm chegarasini shundan biladi
    _, blk = await call(client, EXPERT_TG, f"lms/lessons/{les}/blocks", {"type": "video"})
    bid = blk["block"]["id"]

    uid, video = "abcdef111111", b"M" * 1_200_000
    assert (await _send(client, EXPERT_TG, uid, video[:800_000], video[800_000:], total=len(video)))[0] == 200
    # sarlavha yuklash tugamasidan saqlandi — tayyor bo'lgan video uni o'chirib yubormaydi
    assert (await call(client, EXPERT_TG, f"lms/blocks/{bid}", {"data": {"title": "Present Simple", "description": "Qoidalar"}}))[0] == 200
    _, up = await call(client, EXPERT_TG, "lms/library", {"upload": {"uid": uid, "name": "dars.MOV", "mime": "video/quicktime", "size": len(video)},
                                                          "title": "Present Simple", "folder": "Speaking", "public": True})
    mid = up["item"]["id"]
    status, r = await call(client, EXPERT_TG, f"lms/blocks/{bid}", {"material_id": mid})
    b = r["block"]
    assert status == 200 and b["data"]["title"] == "Present Simple" and b["data"]["description"] == "Qoidalar"
    assert b["media"]["id"] == mid and b["media"]["type"] == "video" and b["media"]["size"] == len(video)

    # o'ynatgich faylni bo'lib-bo'lib oladi; iPhone .mov brauzerga MP4 bo'lib beriladi
    r = await client.get(b["media"]["url"], headers={"Range": "bytes=0-9", "Sec-Fetch-Dest": "video", "Sec-Fetch-Site": "same-origin"})
    assert r.status == 206 and await r.read() == b"M" * 10 and r.content_type == "video/mp4"

    # fayllar bloki: yuklangani oxiriga qo'shiladi, takrorlanmaydi
    _, fb = await call(client, EXPERT_TG, f"lms/lessons/{les}/blocks", {"type": "files"})
    for _ in range(2):
        _, r = await call(client, EXPERT_TG, f"lms/blocks/{fb['block']['id']}", {"material_id": mid})
    assert [f["id"] for f in r["block"]["files"]] == [mid]

    # begona kurs, mavjud bo'lmagan yoki kutubxonada yo'q (o'quvchiga shaxsiy yuborilgan) fayl — bo'lmaydi
    _, other = await call(client, OWNER_TG, f"lms/lessons/{foreign}/blocks", {"type": "video"})
    assert (await call(client, EXPERT_TG, f"lms/blocks/{other['block']['id']}", {"material_id": mid}))[0] == 403
    assert (await call(client, EXPERT_TG, f"lms/blocks/{bid}", {"material_id": 999999}))[0] == 404
    async with ctx.sessionmaker() as s:
        private = Material(author_id=team["teacher"], title="Shaxsiy", kind="video", library=False)
        s.add(private)
        await s.commit()
        pid = private.id
        assert not (await s.get(Material, mid)).public  # ekspert fayli kurs darsi orqali ko'rinadi, hammaga ochiq emas
    assert (await call(client, EXPERT_TG, f"lms/blocks/{bid}", {"material_id": pid}))[0] == 404

    # o'qituvchi va o'quvchi kurs kutubxonasiga yuklay olmaydi
    await setup_student(ctx, team, utcnow())
    assert (await _send(client, TEACHER_TG, uid, b"x"))[0] == 403


async def test_upload_limits_disk_reserve_and_incomplete_file(ctx, team, client, tmp_path, monkeypatch):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"), upload_max_mb=1, course_upload_max_mb=3)
    mb = 1024 * 1024
    # kurs fayli chegarasi alohida (o'qituvchi materialinikidan katta); e'lon qilingan hajm birinchi bo'lakdayoq tekshiriladi
    assert (await _send(client, OWNER_TG, "abcdef222222", b"x" * mb, b"x" * mb, total=2 * mb))[0] == 200
    status, r = await _send(client, OWNER_TG, "abcdef222223", b"x" * 10, total=4 * mb)
    assert status == 413 and "3 MB" in r["error"]
    # to'liq kelmagan fayl darsga tushmaydi
    status, r = await call(client, OWNER_TG, "lms/library", {"upload": {"uid": "abcdef222222", "name": "a.mp4", "size": 3 * mb}})
    assert status == 400 and "to'liq" in r["error"]
    # telefon fayl turini aytmasa — nomidan aniqlanadi
    status, r = await call(client, OWNER_TG, "lms/library", {"upload": {"uid": "abcdef222222", "name": "a.mp4", "size": 2 * mb}})
    assert status == 200 and r["item"]["type"] == "video"
    # diskdagi zaxira: joy yetmasa rad etiladi (aks holda eski dars yozuvlari o'chirilardi)
    monkeypatch.setattr(MS, "GUARD_FROM", mb)
    monkeypatch.setattr(storage, "free_bytes", lambda p: ctx.config.disk_min_free_gb * storage.GB + 2 * mb)
    status, r = await _send(client, OWNER_TG, "abcdef222224", b"x", total=3 * mb)
    assert status == 413 and "joy yetmaydi" in r["error"] and r["code"] == "disk"
    assert (await _send(client, OWNER_TG, "abcdef222225", b"x", total=mb))[0] == 200


async def test_abandoned_uploads_are_removed(ctx, team, client, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"), recordings_dir=str(tmp_path / "rec"),
                         backup_dir=str(tmp_path / "bk"), disk_min_free_gb=0)
    for uid in ("abcdef333331", "abcdef333332"):
        assert (await _send(client, OWNER_TG, uid, b"x" * 100))[0] == 200
    tmp = Path(ctx.config.materials_dir) / "tmp"
    old = time.time() - 3 * 86400
    for p in tmp.glob("*abcdef333331*"):
        os.utime(p, (old, old))
    await storage.maintain(ctx)
    assert {p.name.split("-")[1] for p in tmp.iterdir()} == {"abcdef333332.part", "abcdef333332.seq"}


def test_course_limit_fits_database():
    """Fayl hajmi bazada 32 bitli son: sozlamada kattaroq yozilsa ham 2000 MB dan oshmaydi."""
    from types import SimpleNamespace

    def mb(v):
        return MS.course_max_mb(SimpleNamespace(config=SimpleNamespace(course_upload_max_mb=v)))

    assert mb(5000) == 2000 and mb(2000) * 1048576 < 2 ** 31 and mb(700) == 700
