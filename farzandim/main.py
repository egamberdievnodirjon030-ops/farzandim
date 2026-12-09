"""Ishga tushirish: baza, birinchi administrator, (ixtiyoriy) namuna kurslar, veb-server.

    python -m farzandim                      # serverni ishga tushirish
    python -m farzandim admin <tel> <parol>  # administrator yaratish / parolini tiklash
    python -m farzandim demo                 # namuna kurslar va demo akkauntlarni qo'shish
    python -m farzandim olimpiada            # olimpiada masalalari kurslarini (2–6-sinf) qo'shish
"""
from __future__ import annotations

import asyncio
import logging
import sys

from aiohttp import web

from .config import Config
from .db import create_all, make_engine, make_sessionmaker
from .security import hash_password, password_problem
from .services import accounts as A
from .web.app import Ctx, build_app

log = logging.getLogger("farzandim")


async def make_ctx(cfg: Config) -> Ctx:
    engine = make_engine(cfg.database_url)
    await create_all(engine)
    return Ctx(config=cfg, sessionmaker=make_sessionmaker(engine))


async def bootstrap(ctx: Ctx) -> None:
    cfg = ctx.config
    async with ctx.sessionmaker() as session:
        await A.ensure_admin(session, cfg.admin_phone, cfg.admin_password)
        await A.cleanup(session)
        await session.commit()
    if cfg.seed_demo:
        from .services.seed import seed_demo

        async with ctx.sessionmaker() as session:
            if await seed_demo(session, cfg=cfg):
                log.info("Namuna kurslar qo'shildi (SEED_DEMO=1)")
            elif added := await _olympiad(session, cfg):  # eski demo bazaga yangi kurslar
                log.info("Olimpiada masalalari qo'shildi: %s ta savol", added)
            await session.commit()
        log.warning("SEED_DEMO=1: demo akkauntlar (admin 900000001 / admin123 ...) ochiq parollar bilan ishlaydi. "
                    "Haqiqiy o'quvchilar uchun SEED_DEMO=0 qiling va demo akkauntlarni o'chiring.")
    async with ctx.sessionmaker() as session:
        if not await A.has_admin(session):
            log.warning("Administrator yo'q! .env ga ADMIN_PHONE va ADMIN_PASSWORD yozing yoki: "
                        "python -m farzandim admin 901234567 parol")


async def serve(cfg: Config) -> None:
    ctx = await make_ctx(cfg)
    await bootstrap(ctx)
    app = build_app(ctx)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, cfg.web_host, cfg.web_port)
    await site.start()
    host = "localhost" if cfg.web_host in ("0.0.0.0", "") else cfg.web_host
    print(f"\n  ✅ Farzandim ishlayapti: http://{host}:{cfg.web_port}/\n", flush=True)
    while True:
        await asyncio.sleep(3600)
        async with ctx.sessionmaker() as session:
            await A.cleanup(session)
            await session.commit()


async def cli_admin(cfg: Config, phone: str, password: str) -> None:
    ctx = await make_ctx(cfg)
    async with ctx.sessionmaker() as session:
        u = await A.by_phone(session, phone)
        if problem := password_problem(password):
            raise SystemExit(problem)
        if u is None:
            u = await A.create_staff(session, "admin", "Administrator", phone, password)
            print(f"Administrator yaratildi: {u.phone}")
        else:
            u.password_hash, u.role, u.is_active = hash_password(password), "admin", True
            print(f"Parol yangilandi: {u.phone}")
        await session.commit()


async def _olympiad(session, cfg: Config) -> int:
    from sqlalchemy import select

    from .models import Media
    from .services.olympiad import seed_olympiad

    video = await session.scalar(select(Media.id).where(Media.file_path == "demo/namuna-video.mp4"))
    return await seed_olympiad(session, cfg, video_id=video)


async def cli_olympiad(cfg: Config) -> None:
    ctx = await make_ctx(cfg)
    async with ctx.sessionmaker() as session:
        added = await _olympiad(session, cfg)
        await session.commit()
    print(f"Olimpiada masalalari qo'shildi: {added} ta savol (5 ta kurs)." if added
          else "Olimpiada masalalari allaqachon qo'shilgan.")


async def cli_demo(cfg: Config) -> None:
    from .services.seed import seed_demo

    ctx = await make_ctx(cfg)
    async with ctx.sessionmaker() as session:
        added = await seed_demo(session, force=True, cfg=cfg)
        await session.commit()
    print("Namuna kurslar qo'shildi." if added else "Namuna kurslar allaqachon bor.")
    print("Demo akkauntlar: administrator 900000001 / admin123 · o'qituvchi 900000003 / teacher123 · "
          "ota-ona 900000002 / demo123")


def run(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = Config.from_env()
    if argv[:1] == ["admin"]:
        if len(argv) != 3:
            raise SystemExit("Foydalanish: python -m farzandim admin <telefon> <parol>")
        asyncio.run(cli_admin(cfg, argv[1], argv[2]))
    elif argv[:1] == ["demo"]:
        asyncio.run(cli_demo(cfg))
    elif argv[:1] in (["olimpiada"], ["olympiad"]):
        asyncio.run(cli_olympiad(cfg))
    else:
        try:
            asyncio.run(serve(cfg))
        except KeyboardInterrupt:
            pass
