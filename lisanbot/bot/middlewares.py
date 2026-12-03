from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message, TelegramObject

from ..domain.timeutil import utcnow
from ..models import Role, User
from ..services.core import REAL_ACTOR, Ctx, notify_developers
from ..services.people import acting_target, resolve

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
            real = await resolve(session, self.ctx, tg_user.id, tg_user.full_name, tg_user.username) \
                if tg_user and not tg_user.is_bot else None
            if real and not real.is_active:
                real = None
            # Rahbar boshqa odam sifatida ishlayotgan bo'lsa — handlerlar o'sha odamni ko'radi
            target = await acting_target(session, real) if real else None
            data["user"] = target or real
            data["real_user"] = real
            token = REAL_ACTOR.set(real if target else None)
            if real and (real.last_seen_at is None or utcnow() - real.last_seen_at > timedelta(minutes=10)):
                real.last_seen_at = utcnow()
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
            finally:
                REAL_ACTOR.reset(token)


class RealOwner(BaseFilter):
    """Haqiqiy rahbar (boshqa rol sifatida ishlayotgan bo'lsa ham)."""

    async def __call__(self, event: TelegramObject, real_user: User | None = None) -> bool:
        return real_user is not None and real_user.role == Role.OWNER


class CanAct(BaseFilter):
    """Boshqa odam sifatida kira oladigan haqiqiy akkaunt: Axmadali (hamma rol) yoki Umida (administrator)."""

    async def __call__(self, event: TelegramObject, real_user: User | None = None) -> bool:
        from ..services.people import can_act_as

        return can_act_as(real_user)


class HasRole(BaseFilter):
    def __init__(self, *roles: str):
        self.roles = roles

    async def __call__(self, event: TelegramObject, user: User | None = None) -> bool:
        return user is not None and user.role in self.roles
