"""Eski bazaga yangi ustunlar avtomatik qo'shiladi (ma'lumot saqlanadi)."""
from __future__ import annotations

from sqlalchemy import text

from lisanbot.db import create_all, make_engine


async def test_missing_columns_are_added_to_old_database(tmp_path):
    engine = make_engine(f"sqlite+aiosqlite:///{tmp_path}/old.db")
    await create_all(engine)
    async with engine.begin() as conn:  # eski versiyani taqlid qilamiz: ustunlarni olib tashlaymiz
        await conn.exec_driver_sql("INSERT INTO users (role, full_name, lang, tz, is_active, created_at, "
                                   "personal_discount_pct) VALUES ('student', 'Eski', 'uz', 'UTC', 1, '2026-01-01', 0)")
        await conn.exec_driver_sql("ALTER TABLE users DROP COLUMN source")
        await conn.exec_driver_sql("ALTER TABLE users DROP COLUMN max_lessons_day")
        await conn.exec_driver_sql("ALTER TABLE submissions DROP COLUMN attempts")
    await create_all(engine)
    async with engine.begin() as conn:
        cols = {r[1] for r in (await conn.execute(text("PRAGMA table_info(users)"))).all()}
        assert {"source", "max_lessons_day"} <= cols
        sub_cols = {r[1]: r for r in (await conn.execute(text("PRAGMA table_info(submissions)"))).all()}
        assert sub_cols["attempts"][4] == "1"  # NOT NULL ustun standart qiymat bilan
        assert (await conn.execute(text("SELECT full_name FROM users"))).scalar() == "Eski"
    await engine.dispose()
