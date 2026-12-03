"""Dars yozuvlari diskni to'ldirmasligi: Storage Box'ga ko'chirish, saqlash muddati, joy tugashidan himoya."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Lesson, Outbox, Recording, User
from lisanbot.services import ops, storage
from lisanbot.services.core import set_policy_value
from lisanbot.web import build_app
from lisanbot.webapp.room import room_token

from .test_materials import student_of_teacher
from .test_webapp import call

OWNER, ADMIN, STUDENT = 1001, 2003, 7951
GB = storage.GB


@pytest.fixture
async def client(ctx, tmp_path):
    box = tmp_path / "archive" / "box"
    box.mkdir(parents=True)
    (box / storage.ARCHIVE_MARKER).touch()
    ctx.config = replace(ctx.config, recordings_dir=str(tmp_path / "rec"), materials_dir=str(tmp_path / "m"),
                         archive_dir=str(box), recordings_local_days=7, disk_min_free_gb=10)
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def make_lesson(ctx, team) -> tuple[int, int]:
    sid = await student_of_teacher(ctx, team, STUDENT)
    async with ctx.sessionmaker() as s:
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", status="done",
                     starts_at=utcnow() - timedelta(days=60))
        s.add(les)
        await s.commit()
        return les.id, sid


async def add_rec(ctx, lid, uploader, age: timedelta, *, size=1000, done=True, where="local") -> int:
    """Yozuv qatori va fayli (where: local — serverda, archive — Storage Box'da)."""
    async with ctx.sessionmaker() as s:
        n = len(list(await s.scalars(select(Recording.id))))
        rid = f"{n + 1:04d}abcdabcdabcd"
        rec = Recording(lesson_id=lid, uploader_id=uploader, rid=rid, path=f"{lid}/{rid}.webm", mime="video/webm",
                        size=size, duration_s=3000, done=done, created_at=utcnow() - age, storage=where)
        s.add(rec)
        await s.commit()
        root = Path(ctx.config.recordings_dir) if where == "local" else Path(ctx.config.archive_dir) / "recordings"
        f = root / rec.path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"V" * size)
        if where == "local":
            f.with_suffix(".webm.seq").write_text("3")
        return rec.id


async def rec(ctx, rid) -> Recording:
    async with ctx.sessionmaker() as s:
        return await s.get(Recording, rid)


async def outbox_texts(ctx) -> list[str]:
    async with ctx.sessionmaker() as s:
        return [o.text for o in await s.scalars(select(Outbox))]


async def test_old_recordings_move_to_storage_box_and_still_play(client, ctx, team):
    lid, sid = await make_lesson(ctx, team)
    old = await add_rec(ctx, lid, team["teacher"], timedelta(days=10), size=1500)
    new = await add_rec(ctx, lid, team["teacher"], timedelta(days=1))
    bk = Path(ctx.config.backup_dir)
    bk.mkdir(parents=True, exist_ok=True)
    (bk / "lisan_20261201_0300.sql.gz").write_bytes(b"dump")

    stats = await storage.maintain(ctx)
    assert stats["archived"] == 1 and stats["backups"] == 1 and stats["expired"] == 0
    box = Path(ctx.config.archive_dir)
    r_old, r_new = await rec(ctx, old), await rec(ctx, new)
    assert r_old.storage == "archive" and r_new.storage == "local"
    assert (box / "recordings" / r_old.path).read_bytes() == b"V" * 1500
    local = Path(ctx.config.recordings_dir) / r_old.path
    assert not local.exists() and not local.with_suffix(".webm.seq").exists()  # serverda joy bo'shadi
    assert (box / "backups" / "lisan_20261201_0300.sql.gz").read_bytes() == b"dump"
    assert (await storage.maintain(ctx))["archived"] == 0  # takror ishlaganda hech narsa o'zgarmaydi

    # Storage Box'dagi yozuv ham panelda o'ynaydi
    status, d = await call(client, ADMIN, f"lessons/{lid}/recordings")
    by_id = {x["id"]: x for x in d["recordings"]}
    assert by_id[old]["storage"] == "archive"
    resp = await client.get(by_id[old]["url"])
    assert resp.status == 200 and len(await resp.read()) == 1500

    # ko'chgan yozuvga bo'lak qo'shib bo'lmaydi (o'qituvchi brauzeri kech yuborsa ham)
    tok = room_token(ctx.config.bot_token, lid, team["teacher"])
    r = await client.post(f"/app/room/rec?t={tok}&rid={r_old.rid}&seq=4", data=b"x")
    assert r.status == 409

    # panel «Tizim holati»
    status, d = await call(client, OWNER, "settings")
    st = d["health"]["storage"]
    assert st["archive"]["state"] == "ok" and st["keep_days"] == 90 and st["local_days"] == 7
    assert st["recordings"]["archive"]["count"] == 1 and st["recordings"]["local"]["count"] == 1


async def test_storage_box_disconnected_is_not_used(client, ctx, team):
    lid, _ = await make_lesson(ctx, team)
    archived = await add_rec(ctx, lid, team["teacher"], timedelta(days=20), where="archive")
    old = await add_rec(ctx, lid, team["teacher"], timedelta(days=10))
    box = Path(ctx.config.archive_dir)
    (box / storage.ARCHIVE_MARKER).unlink()  # ulanish uzildi: papka bo'sh (server diski)
    assert storage.archive_state(ctx.config) == "missing"

    stats = await storage.maintain(ctx)
    assert stats["archived"] == 0 and (await rec(ctx, old)).storage == "local"  # server diskiga «arxivlamaydi»
    assert any("Storage Box ulanmagan" in t for t in await outbox_texts(ctx))
    status, d = await call(client, ADMIN, f"lessons/{lid}/recordings")
    url = {x["id"]: x["url"] for x in d["recordings"]}[archived]
    assert (await client.get(url)).status == 404  # vaqtincha yo'q, lekin o'chirilmagan
    assert (await rec(ctx, archived)).storage == "archive"
    (box / storage.ARCHIVE_MARKER).touch()  # qayta ulandi
    assert (await client.get(url)).status == 200


async def test_expired_recordings_are_deleted_and_shown_as_removed(client, ctx, team):
    lid, sid = await make_lesson(ctx, team)
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "video_keep_days", 30, None)
        les = await s.get(Lesson, lid)
        les.rec_shared_at = utcnow()
        await s.commit()
    gone_local = await add_rec(ctx, lid, team["teacher"], timedelta(days=40))
    gone_box = await add_rec(ctx, lid, team["teacher"], timedelta(days=35), where="archive")
    kept = await add_rec(ctx, lid, team["teacher"], timedelta(days=29), where="archive")
    status, d = await call(client, ADMIN, f"lessons/{lid}/recordings")
    old_url = {x["id"]: x["url"] for x in d["recordings"]}[gone_box]

    stats = await storage.maintain(ctx)
    assert stats["expired"] == 2
    for rid in (gone_local, gone_box):
        r = await rec(ctx, rid)
        assert r.storage == "gone" and r.removed_at is not None
    box = Path(ctx.config.archive_dir) / "recordings"
    assert not (Path(ctx.config.recordings_dir) / (await rec(ctx, gone_local)).path).exists()
    assert not (box / (await rec(ctx, gone_box)).path).exists()
    assert (box / (await rec(ctx, kept)).path).exists()

    status, d = await call(client, ADMIN, f"lessons/{lid}/recordings")  # xodim: «o'chirilgan» deb ko'radi
    by_id = {x["id"]: x for x in d["recordings"]}
    assert by_id[gone_local]["url"] is None and by_id[gone_local]["removed_at"] and d["keep_days"] == 30
    assert (await client.get(old_url)).status == 410
    status, d = await call(client, STUDENT, f"lessons/{lid}/recordings")  # o'quvchi: faqat bori
    assert [x["id"] for x in d["recordings"]] == [kept]

    # muddat 0 — hech narsa o'chirilmaydi
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "video_keep_days", 0, None)
        await s.commit()
    assert (await storage.maintain(ctx, utcnow() + timedelta(days=365)))["expired"] == 0


async def test_request_recording_after_it_was_deleted(ctx, team):
    lid, sid = await make_lesson(ctx, team)
    async with ctx.sessionmaker() as s:
        s.add(Recording(lesson_id=lid, uploader_id=team["teacher"], rid="ffff0000ffff0000", path="x.webm", done=True,
                        storage="gone", removed_at=utcnow()))
        await s.commit()
        with pytest.raises(ValueError, match="o'chirilgan"):
            await ops.request_recording(s, ctx, await s.get(User, sid), await s.get(Lesson, lid))


def fake_disk(ctx, monkeypatch, start_free_gb: int):
    """Server diski: har o'chgan/ko'chgan yozuv fayli 2 GB joy bo'shatadi; Storage Box'da joy ko'p."""
    local = Path(ctx.config.recordings_dir)
    count = lambda: len(list(local.rglob("*.webm")))  # noqa: E731
    initial = count()

    def free(path):
        if ctx.config.archive_dir and str(path).startswith(str(Path(ctx.config.archive_dir))):
            return 1000 * GB
        return (start_free_gb + 2 * (initial - count())) * GB

    monkeypatch.setattr(storage, "free_bytes", free)


async def test_low_disk_deletes_oldest_but_never_last_day(client, ctx, team, monkeypatch):
    ctx.config = replace(ctx.config, archive_dir=None)  # Storage Box yo'q
    lid, _ = await make_lesson(ctx, team)
    ids = [await add_rec(ctx, lid, team["teacher"], timedelta(days=d)) for d in (5, 4, 3, 2)]
    fresh = await add_rec(ctx, lid, team["teacher"], timedelta(hours=3))
    fake_disk(ctx, monkeypatch, start_free_gb=8)  # chegara 10 GB, maqsad 15 GB

    stats = await storage.maintain(ctx)
    # 8 → 10 → 12 → 14 → 16 GB: to'rtta eng eski o'chdi, bugungisiga tegilmadi
    assert stats["dropped"] == 4 and stats["low_local"]
    assert [(await rec(ctx, i)).storage for i in ids] == ["gone"] * 4
    assert (await rec(ctx, fresh)).storage == "local"
    texts = await outbox_texts(ctx)
    assert any("Diskda joy kam" in t and "4 ta eng eski" in t for t in texts)


async def test_low_disk_moves_to_storage_box_first(client, ctx, team, monkeypatch):
    lid, _ = await make_lesson(ctx, team)
    old = await add_rec(ctx, lid, team["teacher"], timedelta(days=3))  # 7 kun bo'lmagan — odatda serverda turardi
    mid = await add_rec(ctx, lid, team["teacher"], timedelta(hours=10))
    uploading = await add_rec(ctx, lid, team["teacher"], timedelta(hours=1), done=False)
    fake_disk(ctx, monkeypatch, start_free_gb=9)

    stats = await storage.maintain(ctx)
    assert stats["moved"] == 2 and stats["dropped"] == 0
    assert (await rec(ctx, old)).storage == "archive" and (await rec(ctx, mid)).storage == "archive"
    assert (await rec(ctx, uploading)).storage == "local"  # hali yuklanayotgan yozuvga tegilmaydi
    assert any("Storage Box'ga ko'chirildi" in t for t in await outbox_texts(ctx))


async def test_enough_disk_does_nothing(client, ctx, team, monkeypatch):
    lid, _ = await make_lesson(ctx, team)
    r1 = await add_rec(ctx, lid, team["teacher"], timedelta(days=2))
    fake_disk(ctx, monkeypatch, start_free_gb=50)
    stats = await storage.maintain(ctx)
    assert stats == {**stats, "moved": 0, "dropped": 0, "low_local": False, "archived": 0}
    assert (await rec(ctx, r1)).storage == "local"
    assert not any("Diskda" in t for t in await outbox_texts(ctx))
