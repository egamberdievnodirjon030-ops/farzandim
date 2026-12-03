"""Kompyuterdagi bazani serverga ko'chirish (deploy/import_pc.sh → python -m lisanbot.transfer).

Server bazasi: TEST_DATABASE_URL=postgresql+asyncpg://... berilsa haqiqiy PostgreSQL, bo'lmasa SQLite.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from lisanbot import transfer
from lisanbot.config import Config
from lisanbot.db import Base, create_all, make_engine, make_sessionmaker
from lisanbot.domain.timeutil import utcnow
from lisanbot.main import seed
from lisanbot.models import Lesson, Material, Recording, Role, Setting, User
from lisanbot.services.core import Ctx, get_policy, set_policy_value

from .conftest import make_staff
from .test_materials import student_of_teacher


async def pc_bot(tmp_path: Path) -> tuple[Ctx, Path]:
    """Kompyuterda bir muddat ishlagan bot: xodimlar, o'quvchi, dars, yozuv, material, sozlama."""
    db = tmp_path / "pc" / "lisan.db"
    db.parent.mkdir()
    cfg = Config(bot_token="123456:TEST", database_url=f"sqlite+aiosqlite:///{db}", owner_tg_ids=[1001])
    engine = make_engine(cfg.database_url)
    await create_all(engine)
    ctx = Ctx(config=cfg, sessionmaker=make_sessionmaker(engine), bot_username="lisan_test_bot")
    await seed(ctx)
    async with ctx.sessionmaker() as s:
        owner = await make_staff(s, Role.OWNER, "Axmadali", 1001)
        teacher = await make_staff(s, Role.TEACHER, "Malika Teacher", 2004, shift="16:00-23:00")
        await make_staff(s, Role.SALES, "Durdona", 2002)
        await s.commit()
        team = {"owner": owner.id, "teacher": teacher.id}
    sid = await student_of_teacher(ctx, team, 7001, name="Aliyev Ali")
    async with ctx.sessionmaker() as s:
        les = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", status="done",
                     starts_at=utcnow() - timedelta(days=1), recording_url="rec:1")
        s.add(les)
        await s.flush()
        s.add(Recording(lesson_id=les.id, uploader_id=team["teacher"], rid="aa11bb22cc33dd44", path=f"{les.id}/a.webm",
                        size=1000, duration_s=3000, done=True))
        s.add(Material(author_id=team["teacher"], title="1-dars PDF", kind="document", file_path="202612/abcd.pdf",
                       file_name="dars.pdf", size=10))
        await set_policy_value(s, "video_keep_days", 45, None)
        await s.commit()
    return ctx, db


async def server_ctx(tmp_path: Path) -> Ctx:
    """Yangi o'rnatilgan server: bot bir marta ishga tushgan (boshlang'ich ma'lumotlar bor)."""
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path}/server.db"
    cfg = Config(bot_token="123456:TEST", database_url=url, owner_tg_ids=[1001])
    engine = make_engine(url)
    if url.startswith("postgresql"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all(engine)
    ctx = Ctx(config=cfg, sessionmaker=make_sessionmaker(engine), bot_username="lisan_test_bot")
    await seed(ctx)
    async with ctx.sessionmaker() as s:  # serverga ko'chirishdan oldin kimdir /start bosgan
        s.add(User(tg_id=5555, role=Role.STUDENT, full_name="Tasodifiy"))
        await s.commit()
    return ctx


def table_counts(path: Path) -> dict[str, int]:
    c = sqlite3.connect(str(path))
    try:
        return {t.name: c.execute(f'SELECT COUNT(*) FROM "{t.name}"').fetchone()[0] for t in Base.metadata.sorted_tables}
    finally:
        c.close()


async def test_everything_moves_to_server(tmp_path):
    pc, db = await pc_bot(tmp_path)
    # bot ishlab turibdi — oxirgi yozuvlar hali lisan.db-wal da (oyna to'satdan yopilgan holat)
    assert Path(f"{db}-wal").exists()
    server = await server_ctx(tmp_path)
    copied = await transfer.import_db(server.config, db)
    await pc.sessionmaker.kw["bind"].dispose()

    snap = tmp_path / "check.db"
    transfer.snapshot(db, snap)
    expected = table_counts(snap)
    assert {k: v for k, v in copied.items()} == expected
    assert copied["users"] == expected["users"] >= 4 and copied["recordings"] == 1
    async with server.sessionmaker() as s:
        names = set(await s.scalars(select(User.full_name)))
        assert {"Axmadali", "Malika Teacher", "Durdona", "Aliyev Ali"} <= names
        assert "Tasodifiy" not in names  # serverdagi eski ma'lumot o'rniga kompyuterdagisi
        assert (await get_policy(s)).video_keep_days == 45  # sozlamalar (JSON) ham
        assert (await s.scalar(select(Material.file_path))) == "202612/abcd.pdf"
        rec = await s.scalar(select(Recording))
        assert rec.storage == "local" and rec.done
        # yangi yozuvlar eski id lar bilan to'qnashmaydi (PostgreSQL sequence)
        top = await s.scalar(select(func.max(User.id)))
        u = User(tg_id=8888, role=Role.STUDENT, full_name="Yangi")
        s.add(u)
        await s.commit()
        assert u.id > top
    await server.sessionmaker.kw["bind"].dispose()


async def test_old_pc_version_and_long_text(tmp_path):
    """Kompyuterdagi bot eskiroq versiya: ba'zi ustunlar yo'q; SQLite uzun matnni ham saqlab qo'ygan."""
    pc, db = await pc_bot(tmp_path)
    await pc.sessionmaker.kw["bind"].dispose()
    c = sqlite3.connect(str(db))
    c.execute("ALTER TABLE recordings DROP COLUMN storage")
    c.execute("ALTER TABLE recordings DROP COLUMN removed_at")
    c.execute("UPDATE users SET full_name = ? WHERE tg_id = 2002", ("D" * 500,))
    c.commit()
    c.close()
    before = db.read_bytes()

    server = await server_ctx(tmp_path)
    copied = await transfer.import_db(server.config, db)
    assert copied["recordings"] == 1
    assert db.read_bytes() == before  # kompyuterdan kelgan fayl o'zgarmaydi
    limit = User.__table__.c.full_name.type.length
    async with server.sessionmaker() as s:
        assert (await s.scalar(select(Recording))).storage == "local"
        name = await s.scalar(select(User.full_name).where(User.tg_id == 2002))
        assert name == "D" * min(500, limit)
        assert await s.get(Setting, "policy")
    await server.sessionmaker.kw["bind"].dispose()


def test_cli_requires_consent(tmp_path, capsys):
    assert transfer.main([str(tmp_path / "lisan.db")]) == 2
    assert "--yes" in capsys.readouterr().out


@pytest.mark.parametrize("length,value,expected", [(5, "abcdefgh", "abcde"), (5, "abc", "abc"), (None, "x" * 99, "x" * 99)])
def test_fit_truncates_to_column_length(length, value, expected):
    from sqlalchemy import Column, MetaData, String, Table

    t = Table("t", MetaData(), Column("v", String(length)))
    assert transfer._fit(t, {"v": value})["v"] == expected
