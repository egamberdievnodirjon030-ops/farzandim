"""Reklama → bot: /start g_<token> yoki a_<kod> → «Raqamni yuborish» → anketa savollari → lid (sotuvga vazifa)."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...i18n import t
from ...models import AdLink, BotVisit, Role, User
from ...services import adbot, people, phones
from ...services.core import Ctx
from ...textutil import esc

router = Router(name="adbot")


class AdForm(StatesGroup):
    phone = State()
    question = State()


class AdQ(CallbackData, prefix="adq"):
    v: int  # tashrif
    q: int  # savol tartibi
    o: int  # tanlangan javob


def phone_kb(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=t("adbot_phone_btn", lang), request_contact=True)]],
                               resize_keyboard=True, one_time_keyboard=True)


def no_join_key(how: str) -> str:
    """Kontakt bilan kira olmadi: xodim raqami yoki o'chirilgan xodim akkaunti."""
    return "inactive_profile" if how == "inactive" else "staff_use_link"


def _lang(tg) -> str:
    from .common import guess_lang

    return guess_lang(tg)


async def ad_start(message: Message, payload: str, session: AsyncSession, ctx: Ctx, user: User | None,
                   state: FSMContext) -> bool:
    """True — bu yerda tugadi; False — oddiy /start davom etsin (masalan, o'quvchi allaqachon bor)."""
    tg = message.from_user
    if user is not None and user.role != Role.STUDENT:  # targetolog/rahbar havolani sinab ko'rmoqda
        kind, _, val = payload.partition("_")
        link = None
        if kind == "a":
            link = await session.scalar(select(AdLink).where(AdLink.code == val[:24]))
        elif kind == "g":
            v = await session.scalar(select(BotVisit).where(BotVisit.token == val[:16]))
            link = await session.get(AdLink, v.link_id) if v and v.link_id else None
        n = len(await adbot.get_form(session))
        await message.answer(
            (f"✅ Reklama havolasi ishlayapti: <b>{esc(link.title)}</b> ({esc(link.source)}).\n" if link else
             "⚠️ Bu havola topilmadi yoki o'chirilgan.\n")
            + f"Siz xodimsiz, shuning uchun anketa ochilmadi. Yangi odamda bu yerda «Raqamni yuborish» tugmasi va "
              f"{n} ta savol chiqadi; javoblari bilan lid sotuvga tushadi.")
        return True
    visit = await adbot.start(session, payload, tg.id)
    if visit is None:
        return False
    if user is not None:  # bazada bor o'quvchi yana reklamadan keldi
        from ...domain.timeutil import utcnow

        visit.state, visit.student_id, visit.contact_at = "dup", user.id, utcnow()
        await adbot.announce(session, ctx, visit, utcnow(), complete=True)
        return False
    from ...services import booking as bk_svc

    if await bk_svc.enabled(session):  # sinovga o'zi yozilish: til → raqam → kurs → daraja → shtat → vaqt
        from .booking import begin

        await begin(message, session, ctx, visit_id=visit.id)
        return True
    lang = _lang(tg)
    await state.set_state(AdForm.phone)
    await state.update_data(visit=visit.id, lang=lang)
    await message.answer(t("adbot_hello", lang, name=esc(tg.first_name or "")), reply_markup=phone_kb(lang))
    return True


async def resume_by_contact(message: Message, session: AsyncSession, ctx: Ctx, state: FSMContext, phone: str) -> bool:
    """Bot qayta ishga tushib holat yo'qolgan bo'lsa ham: oxirgi kun ichidagi reklama tashrifiga bog'laymiz."""
    from datetime import timedelta

    from ...domain.timeutil import utcnow

    v = await session.scalar(select(BotVisit).where(
        BotVisit.tg_id == message.from_user.id, BotVisit.state == "start",
        BotVisit.started_at >= utcnow() - timedelta(days=1)).order_by(BotVisit.id.desc()))
    if v is None:
        return False
    lang = _lang(message.from_user)
    await state.update_data(visit=v.id, lang=lang)
    await _got_phone(message, session, ctx, state, phone, v, lang)
    return True


@router.message(AdForm.phone, F.contact)
async def ad_contact(message: Message, session: AsyncSession, ctx: Ctx, state: FSMContext) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    c = message.contact
    if c.user_id and c.user_id != message.from_user.id:
        return await message.answer(t("contact_not_own", lang), reply_markup=phone_kb(lang))
    phone = phones.clean(c.phone_number if c.phone_number.startswith("+") else "+" + c.phone_number)
    v = await session.get(BotVisit, data.get("visit") or 0)
    await _got_phone(message, session, ctx, state, phone or c.phone_number, v, lang)


@router.message(AdForm.phone, F.text, ~F.text.startswith("/"))
async def ad_phone_text(message: Message, session: AsyncSession, ctx: Ctx, state: FSMContext) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    phone = phones.clean(message.text)
    if not phone or len(phones.digits(phone)) < 9:
        return await message.answer(t("adbot_phone_bad", lang), reply_markup=phone_kb(lang))
    v = await session.get(BotVisit, data.get("visit") or 0)
    await _got_phone(message, session, ctx, state, phone, v, lang)


async def _got_phone(message: Message, session: AsyncSession, ctx: Ctx, state: FSMContext, phone: str,
                     v: BotVisit | None, lang: str) -> None:
    from .common import show_menu

    tg = message.from_user
    if v is None:  # tashrif topilmadi — oddiy yo'l (kontakt → lid)
        await state.clear()
        joined, how = await people.join_by_contact(session, ctx, tg.id, phone, tg.full_name, tg.username, lang)
        if joined is None:
            return await message.answer(t(no_join_key(how), lang), reply_markup=ReplyKeyboardRemove())
        return await show_menu(message, joined, session)
    st, how = await adbot.contact(session, ctx, v, phone=phone, name=tg.full_name, username=tg.username, lang=lang)
    if st is None:
        await state.clear()
        return await message.answer(t(no_join_key(how), lang), reply_markup=ReplyKeyboardRemove())
    form = await adbot.get_form(session)
    if not form or not adbot.wants_form(st):
        await state.clear()
        if how == "dup":
            await adbot.announce(session, ctx, v, v.contact_at, complete=True)
            await message.answer(t("adbot_known", lang), reply_markup=ReplyKeyboardRemove())
        else:
            await adbot.finish(session, ctx, v)
            await message.answer(t("adbot_done", lang), reply_markup=ReplyKeyboardRemove())
        return await show_menu(message, st, session)
    await state.set_state(AdForm.question)
    await message.answer(t("adbot_got_phone", lang, n=len(form)), reply_markup=ReplyKeyboardRemove())
    await ask_question(message, session, state, v.id, form, 0)


async def ask_question(message: Message, session: AsyncSession, state: FSMContext, visit_id: int, form: list[dict],
                       i: int) -> None:
    q = form[i]
    opts = await adbot.question_options(session, q) if q["type"] != "text" else []
    await state.update_data(q=i, opts=opts)
    head = f"<b>{i + 1}/{len(form)}.</b> {esc(q['text'])}"
    if not opts:
        lang = (await state.get_data()).get("lang", "uz")
        return await message.answer(head + "\n<i>" + {"uz": "Javobni yozib yuboring", "ru": "Напишите ответ",
                                                      "en": "Type your answer"}.get(lang, "Javobni yozib yuboring")
                                    + "</i>")
    short = all(len(o) <= 16 for o in opts)
    btns = [InlineKeyboardButton(text=o, callback_data=AdQ(v=visit_id, q=i, o=k).pack()) for k, o in enumerate(opts)]
    rows = [btns[k:k + 2] for k in range(0, len(btns), 2)] if short else [[b] for b in btns]
    await message.answer(head, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(AdQ.filter())
async def ad_pick(cb: CallbackQuery, callback_data: AdQ, session: AsyncSession, ctx: Ctx, state: FSMContext) -> None:
    data = await state.get_data()
    opts = data.get("opts") or []
    if data.get("visit") != callback_data.v or data.get("q") != callback_data.q or callback_data.o >= len(opts):
        return await cb.answer()  # eski savolning tugmasi
    value = opts[callback_data.o]
    await cb.answer("✅")
    try:
        await cb.message.edit_text(f"{cb.message.html_text}\n✅ <b>{esc(value)}</b>", reply_markup=None)
    except (TelegramBadRequest, AttributeError, TypeError):
        pass
    await _record(cb.message, session, ctx, state, value, cb.from_user)


@router.message(AdForm.question, F.text, ~F.text.startswith("/"))
async def ad_text(message: Message, session: AsyncSession, ctx: Ctx, state: FSMContext) -> None:
    await _record(message, session, ctx, state, message.text.strip()[:300], message.from_user)


async def _record(message: Message, session: AsyncSession, ctx: Ctx, state: FSMContext, value: str, tg) -> None:
    from .common import show_menu

    data = await state.get_data()
    v = await session.get(BotVisit, data.get("visit") or 0)
    if v is None:
        return await state.clear()
    form = await adbot.get_form(session)
    i = int(data.get("q") or 0)
    if i < len(form):
        await adbot.answer(session, v, form[i], value)
    if i + 1 < len(form):
        return await ask_question(message, session, state, v.id, form, i + 1)
    await state.clear()
    await adbot.finish(session, ctx, v)
    lang = data.get("lang", "uz")
    await message.answer(t("adbot_done", lang))
    st = await session.get(User, v.student_id) if v.student_id else None
    if st is not None:
        await show_menu(message, st, session)


@router.callback_query(F.data.startswith("adr:"))
async def ad_resume(cb: CallbackQuery, session: AsyncSession, ctx: Ctx, state: FSMContext, user: User | None) -> None:
    """Eslatmadagi «Davom etish»: raqam so'rovini qayta ko'rsatadi."""
    from .common import show_menu

    await cb.answer()
    if user is not None:
        return await show_menu(cb.message, user, session)
    vid = int(cb.data.split(":", 1)[1]) if cb.data.split(":", 1)[1].isdigit() else 0
    v = await session.get(BotVisit, vid)
    if v is None or v.tg_id != cb.from_user.id:
        return None
    from ...services import booking as bk_svc

    f = await bk_svc.form_of(session, cb.from_user.id)
    if f is not None and f.visit_id == v.id and f.step in bk_svc.OPEN_STEPS:
        from .booking import ask_step

        return await ask_step(cb.message, session, ctx, f)
    lang = _lang(cb.from_user)
    await state.set_state(AdForm.phone)
    await state.update_data(visit=v.id, lang=lang)
    await cb.message.answer(t("adbot_hello", lang, name=esc(cb.from_user.first_name or "")), reply_markup=phone_kb(lang))
