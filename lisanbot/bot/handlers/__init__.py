from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import Message

from sqlalchemy.ext.asyncio import AsyncSession

from ...i18n import t
from ...models import User
from ...services.core import Ctx
from ...services.people import unregistered_text


def build_router() -> Router:
    from . import (
        adbot,
        booking,
        calls,
        common,
        management,
        materials,
        roles,
        staff,
        student,
        teacher,
    )

    root = Router(name="root")
    # roles birinchi: «Rahbar rejimiga qaytish» har qanday rol menyusida va holatda ishlashi kerak
    # adbot common'dan oldin: reklamadan kelgan odamning kontakti anketa bosqichida ushlanadi
    # booking: sinovga o'zi yozilish anketasi (kontakt, matnli javoblar) — anketa ochiq bo'lsagina ushlaydi
    # calls oxirida: menyu tugmalari va ochiq so'rovlardan qolgan erkin matn — xodimning «... bilan suhbatim» so'rovi
    for r in (roles.router, booking.router, adbot.router, common.router, materials.router, management.router, staff.router, teacher.router,
              student.router, calls.router):
        if r.parent_router is not None:  # testlarda qayta yig'ish uchun
            r._parent_router = None
        root.include_router(r)

    fallback = Router(name="fallback")

    @fallback.message(StateFilter(None), F.chat.type == "private")
    async def unknown(message: Message, session: AsyncSession, ctx: Ctx, user: User | None = None) -> None:
        from .common import app_home, ask_contact, guess_lang, minimal
        from ...services.people import has_owner

        if user is None:
            from ...services import booking as bk_svc
            from .booking import begin

            if await has_owner(session) and await bk_svc.enabled(session):
                return await begin(message, session, ctx)  # til tanlash → anketa → sinov darsi
            if minimal() and await has_owner(session):
                return await ask_contact(message, guess_lang(message.from_user))
            await message.answer(await unregistered_text(session, ctx, message.from_user.id,
                                                         message.from_user.username))
        elif minimal():
            await app_home(message, user)  # botda boshqa amal yo'q — hammasi ilovada
        else:
            await message.answer(t("unknown", user.lang))

    root.include_router(fallback)
    return root
