from __future__ import annotations

import os

import pytest

from lisanbot.config import Config
from lisanbot.db import create_all, make_engine, make_sessionmaker
from lisanbot.main import seed
from lisanbot.models import Role
from lisanbot.services import people
from lisanbot.services.core import Ctx

OWNER_TG, DEV_TG = 1001, 1002


@pytest.fixture
async def ctx(tmp_path):
    # TEST_DATABASE_URL=postgresql+asyncpg://... bilan testlar haqiqiy PostgreSQL da ishlaydi
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path}/test.db"
    cfg = Config(bot_token="123456:TEST", database_url=url,
                 owner_tg_ids=[OWNER_TG], developer_tg_ids=[DEV_TG], backup_dir=str(tmp_path / "bk"))
    engine = make_engine(cfg.database_url)
    if url.startswith("postgresql"):
        from lisanbot.db import Base

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all(engine)
    c = Ctx(config=cfg, sessionmaker=make_sessionmaker(engine), bot_username="lisan_test_bot")
    await seed(c)
    # Ko'p testlar boshqa oqimlarni tekshiradi: profil to'liqligi va botda o'zi yozilish alohida testlarda yoqiladi
    # (test_profile.py, test_booking.py) — bu yerda eski tartib (o'qituvchi profilisiz, /start → raqam).
    from lisanbot.services.core import set_policy_value

    async with c.sessionmaker() as s:
        await set_policy_value(s, "teacher_profile_required", False, None)
        await set_policy_value(s, "bot_self_booking", False, None)
        await set_policy_value(s, "student_self_schedule", False, None)
        await s.commit()
    yield c
    await engine.dispose()


async def make_staff(session, role: str, name: str, tg_id: int, **kw):
    user, inv = await people.create_person(session, role, name, None, **kw)
    await people.redeem_invite(session, inv.token, tg_id, None)
    return user


@pytest.fixture
async def team(ctx):
    async with ctx.sessionmaker() as s:
        owner = await make_staff(s, Role.OWNER, "Axmadali", OWNER_TG)
        fin = await make_staff(s, Role.FINANCE, "Umida", 2001)
        sales = await make_staff(s, Role.SALES, "Durdona", 2002)
        admin = await make_staff(s, Role.ADMIN, "Nozima", 2003)
        teacher = await make_staff(s, Role.TEACHER, "Malika Teacher", 2004, shift="16:00-23:00",
                                   zoom_link="https://zoom.us/j/1112223333", zoom_meeting_id="1112223333")
        await s.commit()
        return {"owner": owner.id, "finance": fin.id, "sales": sales.id, "admin": admin.id, "teacher": teacher.id}
