"""Ishga tushirish: python -m lisanbot"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiohttp import web
from sqlalchemy import select

from .bot.handlers import build_router
from .bot.middlewares import DbMiddleware
from .bot.telegram import make_bot
from .config import Config
from .db import create_all, make_engine, make_sessionmaker
from .models import Course
from .scheduler import Scheduler
from .services.core import Ctx
from .web import build_app

log = logging.getLogger("lisanbot")

DEFAULT_COURSES = [
    ("truck", "English for Truck Drivers", 1200), ("speaking", "Sprint Speaking", 1200), ("general", "General English", 1200),
    ("nursing", "English for Nursing", 1600), ("citizenship", "English for U.S Citizenship", 1800),
]
# Eski standart nomlar (rahbar o'zgartirmagan bo'lsa) — yangisiga; bot va ilovada bir xil nom chiqadi
OLD_COURSE_NAMES = {"truck": "Truck Drivers", "citizenship": "English for US citizenship"}


async def seed(ctx: Ctx) -> None:
    async with ctx.sessionmaker() as s:
        existing = {c.code: c for c in await s.scalars(select(Course))}
        for code, name, cents in DEFAULT_COURSES:
            if code not in existing:
                s.add(Course(code=code, name=name, price_cents=cents))
            elif existing[code].name == OLD_COURSE_NAMES.get(code):
                existing[code].name = name
        await s.commit()
        from .services.mgmt import load_overrides

        await load_overrides(s)  # Umida/Axmadali tahrirlagan xabar matnlari
        from .services.crm import ensure_layout

        if await ensure_layout(s):  # CRM: standart voronkalar va karta maydonlari (birinchi ishga tushishda)
            await s.commit()


def build_dispatcher(ctx: Ctx, storage=None) -> Dispatcher:
    dp = Dispatcher(storage=storage or MemoryStorage())
    mw = DbMiddleware(ctx)
    dp.message.outer_middleware(mw)
    dp.callback_query.outer_middleware(mw)
    from .bot.handlers.business import build_business_router

    dp.include_router(build_business_router(ctx))  # Telegram biznes akkaunt chatlari → CRM
    dp.include_router(build_router())
    return dp


async def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = Config.from_env()
    engine = make_engine(config.database_url)
    await create_all(engine)
    ctx = Ctx(config=config, sessionmaker=make_sessionmaker(engine))
    await seed(ctx)

    bot = make_bot(config.bot_token)
    try:
        await _serve(ctx, bot, config)
    finally:
        await bot.session.close()
        await engine.dispose()


async def _serve(ctx: Ctx, bot: Bot, config: Config) -> None:
    me = await bot.get_me()
    ctx.bot, ctx.bot_username = bot, me.username
    # Bot minimal: start va kontakt; qolgani ilovada (Mini App) va kompyuter panelida
    await bot.set_my_commands([BotCommand(command="start", description="Boshlash"),
                               BotCommand(command="app", description="Ilovani ochish"),
                               BotCommand(command="panel", description="Kompyuterda ochish")])
    # FSM holati qisqa muddatli (bir nechta savol-javob); restartda faqat yarim qolgan dialog yo'qoladi.
    # Bir nechta nusxada ishlatilsa — aiogram RedisStorage ga almashtiring.
    dp = build_dispatcher(ctx, MemoryStorage())
    scheduler = Scheduler(ctx)

    app = build_app(ctx)
    if config.telegram_webhook:
        if not config.public_base_url:
            raise RuntimeError("TELEGRAM_WEBHOOK=1 uchun PUBLIC_BASE_URL kerak")
        secret = hashlib.sha256(config.bot_token.encode()).hexdigest()[:48]
        SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=secret).register(app, path="/webhooks/telegram")
        await bot.set_webhook(f"{config.public_base_url}/webhooks/telegram", secret_token=secret,
                              drop_pending_updates=False, allowed_updates=dp.resolve_used_update_types())
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner, config.web_host, config.web_port).start()
    except OSError as e:
        raise StartupError(f"{config.web_port}-port band ({e.strerror}). .env ga WEB_PORT=8081 deb yozing "
                           "yoki botning boshqa nusxasi ochiq bo'lsa, uni yoping.") from e
    log.info("web server %s:%s, bot @%s", config.web_host, config.web_port, me.username)

    # Telefon ilovasi uchun https: server (Caddy) bo'lmasa — Cloudflare tunnel o'zi ochiladi
    tunnel = await start_tunnel(ctx, bot) if config.tunnel_wanted else None
    await apply_public_url(ctx, bot)
    config = ctx.config
    local = f"http://{'localhost' if config.web_host in ('127.0.0.1', '0.0.0.0') else config.web_host}:{config.web_port}"
    mini = config.webapp_url or "o'chiq — https manzil yo'q (TUNNEL=auto yoki PUBLIC_BASE_URL)"
    if tunnel and not config.cloudflare_tunnel_token:
        mini += "\n     (manzil har ishga tushganda o'zgaradi — «Ilova» tugmasi o'zi yangilanadi)"
    banner(f"✅ Bot ishlayapti: https://t.me/{me.username}",
           f"   Kompyuter paneli (shu kompyuterda — internet almashsa ham uzilmaydi): {local}/panel/",
           *([f"   Boshqa kompyuterdan: {config.public_base_url}/panel/"] if config.public_base_url else []),
           f"   Telefon ilovasi (Mini App): {mini}",
           f"   Egasi (super admin): {owners_line(config)}",
           "   To'xtatish: Ctrl+C yoki oynani yoping")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows
            pass

    sched_task = asyncio.create_task(scheduler.run())
    from .services import exode_bundle

    exode_bundle.start(ctx)  # kod bilan kelgan Exode kurslari — bir marta, fonda ko'chiriladi
    try:
        if config.telegram_webhook:
            await stop.wait()
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            poll = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
            await stop.wait()
            await dp.stop_polling()
            poll.cancel()
    finally:
        scheduler.stop()
        sched_task.cancel()
        if tunnel:
            await tunnel.stop()
        await runner.cleanup()


async def apply_public_url(ctx: Ctx, bot: Bot) -> None:
    """«Ilova» (Mini App) tugmasini joriy https manzilga sozlash. Tunnel manzili o'zgarsa ham chaqiriladi."""
    from .bot import keyboards

    url = ctx.config.webapp_url
    keyboards.WEBAPP_URL = url
    if url:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Ilova", web_app=WebAppInfo(url=url)))
    else:
        log.warning("https manzil yo'q — Mini App tugmasi o'chiq")


async def start_tunnel(ctx: Ctx, bot: Bot):
    """Telefon ilovasi uchun https tunnel. Fonda ishlaydi; ulanmasa ham bot ishlayveradi va tunnel urinishda davom etadi."""
    from dataclasses import replace

    from . import tunnel as tn

    cfg = ctx.config
    try:
        providers = await tn.build_providers(cfg.tunnel, cfg.tunnel_protocol, cfg.cloudflare_tunnel_token)
    except tn.TunnelError as e:
        banner(f"⚠️  {e}", "   Bot ishlayveradi, faqat telefon ilovasi (Mini App) o'chiq bo'ladi.")
        return None

    async def on_new_url(url: str) -> None:
        ctx.config = replace(ctx.config, public_base_url=url)
        dns = t.dns
        if not await tn.wait_reachable(url, timeout=30, dns=dns):
            log.warning("Tunnel manzili hali javob bermayapti: %s", url)
        await apply_public_url(ctx, bot)
        # DNS bloklangani haqidagi ogohlantirish — Tunnel._supervise da (internet almashganda ham tekshiriladi)
        if ctx.extra.get("tunnel_announced"):
            print(f"📱 Telefon ilovasi yangi manzilda: {ctx.config.webapp_url} («Ilova» tugmasi yangilandi)", flush=True)
        ctx.extra["tunnel_announced"] = True

    if not cfg.cloudflare_tunnel_token:  # bot shu kompyuterda: panel internetsiz ham localhost da ochiladi
        ctx.extra["local_panel"] = f"http://localhost:{cfg.web_port}"
    t = tn.Tunnel(cfg.web_port, providers, on_url=on_new_url)
    print("🔐 Telefon ilovasi uchun https tunnel ochilmoqda: " + " → ".join(p.name for p in providers), flush=True)
    url = await t.start()
    if not url and not cfg.cloudflare_tunnel_token:
        banner("⚠️  Tunnel hozircha ulanmadi — bot ishlayveradi, tunnel fonda urinishda davom etadi.",
               "   Ulangan zahoti «Ilova» tugmasi o'zi yoqiladi. Telefon internetiga (hotspot) ulanish odatda yordam beradi.")
    elif cfg.cloudflare_tunnel_token and not (cfg.public_base_url or "").startswith("https://"):
        log.warning("CLOUDFLARE_TUNNEL_TOKEN bilan PUBLIC_BASE_URL=https://... ham yozilishi kerak")
    return t


class StartupError(RuntimeError):
    """Foydalanuvchiga tushunarli xabar bilan to'xtash (traceback siz)."""


def owners_line(config: Config) -> str:
    owners = [str(x) for x in config.owner_tg_ids] + ["@" + x for x in config.owner_usernames]
    if not owners:
        return "YO'Q — .env ga OWNER_TG_IDS=<Telegram ID> yozing (ID ni bot /start da o'zi ko'rsatadi)"
    return ", ".join(owners) + (f"  (.env: {', '.join(config.owner_keys)})" if config.owner_keys else "")


def banner(*lines: str) -> None:
    print("\n" + "\n".join(lines) + "\n", flush=True)


def main() -> None:
    # Windows konsolida o'zbekcha belgilar va emoji xato bermasin
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        banner("Bot to'xtatildi.")
    except TelegramUnauthorizedError:
        banner("❌ Telegram tokenni qabul qilmadi. .env dagi BOT_TOKEN ni @BotFather dan qayta nusxalang.")
        sys.exit(1)
    except TelegramNetworkError as e:
        banner(f"❌ Telegram'ga ulanib bo'lmadi: {e}", "   Internetni tekshiring (VPN/proksi kerak bo'lishi mumkin).")
        sys.exit(1)
    except RuntimeError as e:  # sozlama xatolari (.env)
        banner(f"❌ {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
