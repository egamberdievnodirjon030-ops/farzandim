from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import Message

from ...i18n import LANGS, t
from ...models import User


def build_router() -> Router:
    from . import common, management, staff, student, teacher

    root = Router(name="root")
    for r in (common.router, management.router, staff.router, teacher.router, student.router):
        if r.parent_router is not None:  # testlarda qayta yig'ish uchun
            r._parent_router = None
        root.include_router(r)

    fallback = Router(name="fallback")

    @fallback.message(StateFilter(None), F.chat.type == "private")
    async def unknown(message: Message, user: User | None = None) -> None:
        if user is None:
            await message.answer("\n\n".join(t("not_registered", lg) for lg in LANGS))
        else:
            await message.answer(t("unknown", user.lang))

    root.include_router(fallback)
    return root
