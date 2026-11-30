from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message, TelegramObject

from ..domain.timeutil import utcnow
from ..models import User
from ..services.core import Ctx, notify_developers
from ..services.people import resolve

log = logging.getLogger(__name__)


class DbMiddleware(BaseMiddleware):
    """Har bir update uchun bitta tranzaksiya: muvaffaqiyatli bo'lsa commit, xato bo'lsa rollback."""

    def __init__(self, ctx: Ctx):
        self.ctx = ctx

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        tg_user = data.get("event_from_user")
        async with self.ctx.sessionmaker() as session:
            data["session"] = session
            data["ctx"] = self.ctx
            user = await resolve(session, self.ctx, tg_user.id, tg_user.full_name, tg_user.username) \
                if tg_user and not tg_user.is_bot else None
            if user and not user.is_active:
                user = None
            data["user"] = user
            if user and (user.last_seen_at is None or utcnow() - user.last_seen_at > timedelta(minutes=10)):
                user.last_seen_at = utcnow()
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception as e:
                await session.rollback()
                log.exception("handler error")
                try:
                    async with self.ctx.sessionmaker() as s2:
                        await notify_developers(s2, self.ctx, f"🐞 <b>Handler xatosi</b>\n<code>{type(e).__name__}: "
                                                              f"{str(e)[:300]}</code>",
                                                dedup=f"herr:{type(e).__name__}:{utcnow():%Y%m%d%H%M}")
                        await s2.commit()
                except Exception:  # noqa: BLE001
                    pass
                if isinstance(event, Message):
                    await event.answer("⚠️ Xatolik yuz berdi. Dasturchiga xabar berildi.")
                elif isinstance(event, CallbackQuery):
                    await event.answer("⚠️ Xatolik", show_alert=True)
                return None


class HasRole(BaseFilter):
    def __init__(self, *roles: str):
        self.roles = roles

    async def __call__(self, event: TelegramObject, user: User | None = None) -> bool:
        return user is not None and user.role in self.roles
