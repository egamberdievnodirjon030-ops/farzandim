"""Ishga tushirish: python -m lisanbot"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiohttp import web
from sqlalchemy import select

from .bot.handlers import build_router
from .bot.middlewares import DbMiddleware
from .config import Config
from .db import create_all, make_engine, make_sessionmaker
from .models import Course
from .scheduler import Scheduler
from .services.core import Ctx
from .web import build_app

log = logging.getLogger("lisanbot")

DEFAULT_COURSES = [
    ("truck", "Truck Drivers", 1200), ("speaking", "Sprint Speaking", 1200), ("general", "General English", 1200),
    ("nursing", "English for Nursing", 1600), ("citizenship", "English for US citizenship", 1800),
]


async def seed(ctx: Ctx) -> None:
    async with ctx.sessionmaker() as s:
        existing = set(await s.scalars(select(Course.code)))
        for code, name, cents in DEFAULT_COURSES:
            if code not in existing:
                s.add(Course(code=code, name=name, price_cents=cents))
        await s.commit()


def build_dispatcher(ctx: Ctx, storage=None) -> Dispatcher:
    dp = Dispatcher(storage=storage or MemoryStorage())
    mw = DbMiddleware(ctx)
    dp.message.outer_middleware(mw)
    dp.callback_query.outer_middleware(mw)
    dp.include_router(build_router())
    return dp


async def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = Config.from_env()
    engine = make_engine(config.database_url)
    await create_all(engine)
    ctx = Ctx(config=config, sessionmaker=make_sessionmaker(engine))
    await seed(ctx)

    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode="HTML", link_preview_is_disabled=True))
    try:
        await _serve(ctx, bot, config)
    finally:
        await bot.session.close()
        await engine.dispose()


async def _serve(ctx: Ctx, bot: Bot, config: Config) -> None:
    me = await bot.get_me()
    ctx.bot, ctx.bot_username = bot, me.username
    await bot.set_my_commands([BotCommand(command="menu", description="Menyu"),
                               BotCommand(command="app", description="Ilovani ochish"),
                               BotCommand(command="cancel", description="Bekor qilish"),
                               BotCommand(command="help", description="Yordam")])
    if config.webapp_url:
        from .bot import keyboards

        keyboards.WEBAPP_URL = config.webapp_url
        # Chat pastidagi «Ilova» tugmasi — Mini App shu yerdan ham ochiladi
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Ilova", web_app=WebAppInfo(url=config.webapp_url)))
    else:
        log.warning("PUBLIC_BASE_URL https emas — Mini App tugmasi o'chiq")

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
                              drop_pending_updates=False)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner, config.web_host, config.web_port).start()
    except OSError as e:
        raise StartupError(f"{config.web_port}-port band ({e.strerror}). .env ga WEB_PORT=8081 deb yozing "
                           "yoki botning boshqa nusxasi ochiq bo'lsa, uni yoping.") from e
    log.info("web server %s:%s, bot @%s", config.web_host, config.web_port, me.username)
    local = f"http://{'localhost' if config.web_host in ('127.0.0.1', '0.0.0.0') else config.web_host}:{config.web_port}"
    panel = (config.public_base_url.rstrip("/") if config.public_base_url else local) + "/panel/"
    banner(f"✅ Bot ishlayapti: https://t.me/{me.username}",
           f"   Kompyuter paneli: {panel}",
           "   Telefon ilovasi (Mini App): " + (config.webapp_url or "o'chiq — https manzil kerak (PUBLIC_BASE_URL)"),
           f"   Egasi (OWNER_TG_IDS): {', '.join(map(str, config.owner_tg_ids)) or 'YOQ — .env ga yozing!'}",
           "   To'xtatish: Ctrl+C yoki oynani yoping")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows
            pass

    sched_task = asyncio.create_task(scheduler.run())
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
        await runner.cleanup()


class StartupError(RuntimeError):
    """Foydalanuvchiga tushunarli xabar bilan to'xtash (traceback siz)."""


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
