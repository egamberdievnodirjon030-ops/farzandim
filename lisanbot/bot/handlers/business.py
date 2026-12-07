"""Telegram biznes akkaunt (Whatcrm o'rniga): akkauntga yozilgan xabarlar CRM'ga — «Saralanmagan» bosqichiga.

Ulash: akkaunt egasi Telegram → Sozlamalar → Telegram Business → Chat-botlar → shu botni tanlaydi
(Telegram Premium kerak). Shundan keyin mijozlar yozgan har bir xabar lid kartasida ko'rinadi va javob
panelning o'zidan yuboriladi.
"""
from __future__ import annotations

import logging

from aiogram import Router
from aiogram.types import BusinessConnection, Message

from ...services import crm_inbox
from ...services.core import Ctx

log = logging.getLogger(__name__)


def build_business_router(ctx: Ctx) -> Router:
    r = Router(name="business")

    @r.business_connection()
    async def connection(conn: BusinessConnection) -> None:
        async with ctx.sessionmaker() as s:
            await crm_inbox.tg_connection(s, conn)
            await s.commit()

    @r.business_message()
    async def message(msg: Message) -> None:
        async with ctx.sessionmaker() as s:
            try:
                await crm_inbox.tg_business_message(s, ctx, msg)
                await s.commit()
            except Exception:  # bitta xabar xatosi botni to'xtatmasin
                await s.rollback()
                log.exception("business message")

    return r
