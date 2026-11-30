"""Bot obyekti: HTML standart, va xabar formatlash xatosi hech qachon foydalanuvchiga "Xatolik" bo'lib chiqmaydi."""
from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot
from aiogram.client.default import Default, DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.client.session.middlewares.base import BaseRequestMiddleware, NextRequestMiddlewareType
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import TelegramMethod
from aiogram.methods.base import TelegramType

from ..textutil import html_to_plain, safe_html

log = logging.getLogger(__name__)
TEXT_FIELDS = ("text", "caption")


class HtmlGuard(BaseRequestMiddleware):
    """1) Yuborishdan oldin: Telegram tanimaydigan "<...>" larni escape qiladi.
    2) Telegram baribir formatni rad etsa: xabarni oddiy matn sifatida qayta yuboradi (log ga yozib)."""

    def __init__(self) -> None:
        self.failures: list[str] = []  # testlar shu ro'yxat bo'shligini tekshiradi

    @staticmethod
    def _html(bot: Bot, method: TelegramMethod[Any]) -> bool:
        pm = getattr(method, "parse_mode", None)
        if isinstance(pm, Default):
            pm = bot.default[pm.name]
        return isinstance(pm, str) and pm.upper() == "HTML"

    async def __call__(self, make_request: NextRequestMiddlewareType[TelegramType], bot: Bot,
                       method: TelegramMethod[TelegramType]) -> Any:
        fields = {f: getattr(method, f) for f in TEXT_FIELDS if isinstance(getattr(method, f, None), str)}
        if not fields or not self._html(bot, method):
            return await make_request(bot, method)
        fixed = {f: safe_html(v) for f, v in fields.items()}
        safe = method.model_copy(update=fixed) if fixed != fields else method
        try:
            return await make_request(bot, safe)
        except TelegramBadRequest as e:
            if "parse entities" not in str(e) and "can't parse" not in str(e):
                raise
            self.failures.append(f"{type(method).__name__}: {e.message} | {next(iter(fields.values()))[:200]!r}")
            log.warning("Telegram formatni rad etdi (%s) — oddiy matn bilan qayta yuborildi", e.message)
            plain = method.model_copy(update={**{f: html_to_plain(v) for f, v in fixed.items()}, "parse_mode": None})
            return await make_request(bot, plain)


def make_bot(token: str, session: BaseSession | None = None) -> Bot:
    kw = {"session": session} if session is not None else {}
    bot = Bot(token, default=DefaultBotProperties(parse_mode="HTML", link_preview_is_disabled=True), **kw)
    bot.session.middleware(HtmlGuard())
    return bot


def html_guard(bot: Bot) -> HtmlGuard | None:
    return next((m for m in bot.session.middleware._middlewares if isinstance(m, HtmlGuard)), None)
