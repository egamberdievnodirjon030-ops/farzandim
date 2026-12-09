"""Umumiy fiksturalar: vaqtinchalik SQLite baza, namuna kontent, aiohttp test-mijoz."""
from __future__ import annotations

import pytest
from aiohttp.test_utils import TestClient, TestServer

from farzandim.config import Config
from farzandim.main import make_ctx
from farzandim.services.seed import seed_demo
from farzandim.web.app import build_app

H = {"X-Fz": "1"}


@pytest.fixture
def cfg(tmp_path) -> Config:
    return Config(secret_key="test-secret", database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
                  media_dir=str(tmp_path / "media"))


@pytest.fixture
async def ctx(cfg):
    c = await make_ctx(cfg)
    yield c
    await c.sessionmaker.kw["bind"].dispose()


@pytest.fixture
async def seeded(ctx):
    async with ctx.sessionmaker() as session:
        assert await seed_demo(session)
        await session.commit()
    return ctx


async def _client(ctx):
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    return client


@pytest.fixture
async def make_client(seeded):
    """Har chaqiruvda alohida cookie'li yangi mijoz (bir nechta foydalanuvchi uchun)."""
    made = []

    async def factory(phone: str | None = None, password: str | None = None):
        c = await _client(seeded)
        made.append(c)
        if phone:
            r = await c.post("/auth/login", json={"phone": phone, "password": password})
            assert r.status == 200, await r.text()
        return c

    yield factory
    for c in made:
        await c.close()


async def api(client, method: str, path: str, status: int = 200, **kw):
    r = await client.request(method, "/api/" + path, headers=H, **kw)
    data = await r.json()
    assert r.status == status, (path, r.status, data)
    return data
