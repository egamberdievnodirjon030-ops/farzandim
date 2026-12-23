"""Xodim botga oddiy matn yozadi: «Rizoiddin bilan suhbatim» → o'sha qo'ng'iroqning AI tahlili; «bugungi natijam» → kun yakuni."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.timeutil import local
from ...models import CallReview, PhoneCall, Role, User
from ...services import callai
from ...services.core import Ctx
from ...services.perms import own_leads
from ..keyboards import CallCb, ikb

router = Router(name="calls")


async def _show(message: Message, session: AsyncSession, ctx: Ctx, user: User, call: PhoneCall) -> None:
    rv = await session.scalar(select(CallReview).where(CallReview.call_id == call.id))
    done = rv is not None and rv.status == "done"
    text = await callai.result_text(session, ctx, call, rv, user) if done else await callai.explain(session, ctx, call, rv)
    await message.answer(text, reply_markup=callai.result_kb(call.id))


async def _choices(session: AsyncSession, ctx: Ctx, calls: list[PhoneCall]):
    names = await callai.client_names(session, calls)
    return ikb([[(f"{names.get(c.id) or c.client_number or 'Mijoz'} · {local(c.started_at, ctx.tz):%d.%m %H:%M}"[:60],
                  CallCb(id=c.id).pack())] for c in calls])


@router.message(StateFilter(None), F.chat.type == "private", F.text, ~F.text.startswith("/"))
async def by_name(message: Message, session: AsyncSession, ctx: Ctx, user: User | None = None) -> None:
    if user is None or user.role == Role.STUDENT:
        raise SkipHandler
    got = await callai.ask(session, ctx, user, message.text)
    if got is None:
        raise SkipHandler
    if "day" in got:
        text = await callai.day_text(session, ctx, got["day"], user if own_leads(user) else None)
        return await message.answer(text or f"{got['day']:%d.%m.%Y} — qo'ng'iroq yozilmagan.")
    calls = got["calls"]
    if len(calls) == 1:
        return await _show(message, session, ctx, user, calls[0])
    if calls:
        return await message.answer("Qaysi suhbat?", reply_markup=await _choices(session, ctx, calls))
    recent = got.get("recent") or []
    if not recent:
        return await message.answer("Hali qo'ng'iroq suhbatlari yo'q.")
    await message.answer("Bunday mijoz bilan suhbat topilmadi. Oxirgi suhbatlar:" if got.get("named") else "Qaysi suhbat?",
                         reply_markup=await _choices(session, ctx, recent))


@router.callback_query(CallCb.filter())
async def pick(cb: CallbackQuery, callback_data: CallCb, session: AsyncSession, ctx: Ctx, user: User | None) -> None:
    call = await session.get(PhoneCall, callback_data.id)
    if user is None or call is None or not callai.visible(user, call):
        return await cb.answer("Bu suhbat sizga ochiq emas", show_alert=True)
    await cb.answer()
    await _show(cb.message, session, ctx, user, call)
