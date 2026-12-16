"""Botda sinov darsiga o'zi yozilish: til → raqam → kurs → daraja → shtat → vaqt → «qaysi vaziyatda kerak».

Holat bazada (``TrialForm``) — bot qayta ishga tushsa ham anketa davom etadi. Tugmalar: ``bk:<amal>:<anketa>[:<qiymat>]``,
o'qituvchi kartasi: ``bkt:ok|no:<anketa>``.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.types import (
    CallbackQuery,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.timeutil import STATE_TZ, local, utcnow
from ...i18n import t
from ...models import BotVisit, Lesson, Role, TrialForm, User
from ...services import adbot, people, phones
from ...services import booking as B
from ...services.core import REAL_ACTOR, Ctx
from ...textutil import esc
from ..keyboards import app_kb, ikb

router = Router(name="booking")


# ================================================================ klaviaturalar
def lang_kb(fid: int):
    return ikb([[(t("bk_lang_uz_btn", "uz"), f"bk:l:{fid}:uz"), (t("bk_lang_ru_btn", "uz"), f"bk:l:{fid}:ru")]])


def contact_kb(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=t("bk_contact_btn", lang), request_contact=True)]],
                               resize_keyboard=True, one_time_keyboard=True)


def course_kb(fid: int, choices: list[tuple[str, str]], chosen: str | None = None):
    """Kurslar ro'yxati (nomlari ilovadagidek); tanlangandan keyin ham turadi — tanlangani ✅ bilan
    (sinov band qilinguncha almashtirsa bo'ladi)."""
    return ikb([[(("✅ " if c == chosen else "") + name, f"bk:c:{fid}:{c}")] for c, name in choices])


def level_kb(fid: int, lang: str):
    return ikb([[(t(f"bk_level_{v}_btn", lang), f"bk:v:{fid}:{v}")] for v in B.LEVELS])


def state_kb(fid: int, lang: str):
    rows = [[(B.STATE_LABEL[c], f"bk:s:{fid}:{c}") for c in row] for row in B.STATE_ROWS]
    return ikb(rows + [[(t("bk_state_other_btn", lang), f"bk:s:{fid}:other")]])


def slots_kb(fid: int, slots: list[B.Slot], tz: str, lang: str):
    today = local(utcnow(), tz).date()
    btns = [(B.slot_label(local(s.start, tz), lang, today), f"bk:t:{fid}:{int(s.start.replace(tzinfo=UTC).timestamp() // 60)}")
            for s in slots]
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    return ikb(rows + [[(t("bk_other_time_btn", lang), f"bk:o:{fid}")]])


def change_kb(fid: int, lang: str):
    return ikb([[(t("bk_change_btn", lang), f"bk:r:{fid}")]])


def again_kb(f: TrialForm, lang: str):
    """Menejerga topshirilgan bo'lsa ham o'quvchi vaqtlarni o'zi qayta ko'ra oladi (kurs va shtat ma'lum bo'lsa)."""
    return ikb([[(t("bk_again_btn", lang), f"bk:a:{f.id}")]]) if f.course and f.tz else None


def skip_kb(fid: int, lang: str):
    return ikb([[(t("bk_skip_btn", lang), f"bk:k:{fid}")]])


# ================================================================ qadamlar
async def begin(message: Message, session: AsyncSession, ctx: Ctx, *, user: User | None = None,
                visit_id: int | None = None) -> None:
    """Birinchi /start: salom ikki tilda va til tanlash."""
    f = await B.new_form(session, message.from_user.id, user=user, visit_id=visit_id)
    await message.answer(t("bk_hello", "uz"), reply_markup=lang_kb(f.id))


async def ask_step(message: Message, session: AsyncSession, ctx: Ctx, f: TrialForm, *, nudge: bool = False) -> None:
    """Joriy qadam savolini (qayta) ko'rsatish."""
    lang = f.lang or "uz"
    if nudge and f.step in ("lang", "course", "level", "state", "slots"):
        await message.answer(t("bk_use_buttons", lang))
    if f.step == "lang":
        await message.answer(t("bk_hello", lang), reply_markup=lang_kb(f.id))
    elif f.step == "contact":
        await message.answer(t("bk_contact", lang), reply_markup=contact_kb(lang))
    elif f.step == "course":
        await message.answer(t("bk_course", lang), reply_markup=course_kb(f.id, await B.course_choices(session)))
    elif f.step == "level":
        await message.answer(t("bk_level", lang), reply_markup=level_kb(f.id, lang))
    elif f.step == "state":
        await message.answer(t("bk_state", lang), reply_markup=state_kb(f.id, lang))
    elif f.step == "state_text":
        await message.answer(t("bk_state_ask", lang))
    elif f.step == "slots":
        await show_slots(message, session, ctx, f)
    elif f.step == "situation":
        await message.answer(t("bk_situation", lang), reply_markup=skip_kb(f.id, lang))
    elif f.step == "manager":
        kb = again_kb(f, lang)
        await message.answer(t("bk_wait_self" if kb else "bk_wait_manager", lang), reply_markup=kb)
    else:
        await booked_info(message, session, f)


async def show_slots(message: Message, session: AsyncSession, ctx: Ctx, f: TrialForm, head: str | None = None) -> None:
    lang = f.lang or "uz"
    slots = await B.free_slots(session, f)
    if not slots:
        await B.to_manager(session, ctx, f, "no_slot")
        await message.answer(t("bk_no_slot", lang), reply_markup=again_kb(f, lang))
        return await _app_button(message, lang)
    B.touch(f, "slots")
    pick = B.pick_display(slots, f.tz)
    await message.answer(head or t("bk_slots", lang), reply_markup=slots_kb(f.id, pick, f.tz, lang))


async def booked_info(message: Message, session: AsyncSession, f: TrialForm) -> bool:
    lang = f.lang or "uz"
    les = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    if les is None or les.status != "scheduled":
        return False
    ls = local(les.starts_at, f.tz or "America/New_York")
    await message.answer(t("bk_booked_already", lang, day=B.day_text(ls, lang), time=B.hm(ls, lang)),
                         reply_markup=change_kb(f.id, lang))
    await _app_button(message, lang)
    return True


async def _app_button(message: Message, lang: str) -> None:
    kb = app_kb(lang)
    if kb is not None:
        await message.answer("👇", reply_markup=kb)


async def resume(message: Message, session: AsyncSession, ctx: Ctx, user: User) -> bool:
    """Bazada bor lid /start bosdi: anketani davom ettiramiz yoki (sinovi yo'q bo'lsa) qaytadan til tanlashdan."""
    f = await B.form_of(session, message.from_user.id)
    if f is not None and f.step in B.OPEN_STEPS:
        await ask_step(message, session, ctx, f)
        return True
    if f is not None and f.lesson_id and await booked_info(message, session, f):
        return True
    if f is not None and f.step == "manager" and await B.wants_booking(session, user):
        kb = again_kb(f, f.lang or user.lang)
        await message.answer(t("bk_wait_self" if kb else "bk_wait_manager", f.lang or user.lang), reply_markup=kb)
        await _app_button(message, f.lang or user.lang)
        return True
    if await B.wants_booking(session, user):
        await begin(message, session, ctx, user=user)
        return True
    return False


async def _mark(cb: CallbackQuery, choice: str) -> None:
    """Bosilgan tugmalar yo'qoladi, tanlov xabar ostida qoladi."""
    try:
        await cb.message.edit_text(f"{cb.message.html_text}\n\n✅ <b>{esc(choice)}</b>", reply_markup=None)
    except (TelegramBadRequest, AttributeError, TypeError):
        try:
            await cb.message.edit_reply_markup(reply_markup=None)
        except (TelegramBadRequest, AttributeError, TypeError):
            pass


async def _after_contact(message: Message, session: AsyncSession, ctx: Ctx, f: TrialForm, phone: str) -> None:
    from .common import show_menu

    tg = message.from_user
    lang = f.lang or "uz"
    v = await session.get(BotVisit, f.visit_id) if f.visit_id else None
    if v is not None:  # reklamadan: tashrif statistikasi saqlanadi, sotuvga xabarni bot oqimi o'zi beradi
        st, how = await adbot.contact(session, ctx, v, phone=phone, name=tg.full_name, username=tg.username, lang=lang)
        if how == "new":
            v.notified_at = utcnow()
    else:
        st, how = await people.join_by_contact(session, ctx, tg.id, phone, tg.full_name, tg.username, lang, quiet=True)
    if st is None:  # xodim raqami yoki o'chirilgan xodim — faqat shaxsiy havola orqali
        from .adbot import no_join_key

        B.touch(f, "done")
        return await message.answer(t(no_join_key(how), lang), reply_markup=ReplyKeyboardRemove())
    f.user_id = st.id
    if st.role == Role.STUDENT:
        st.lang = lang
    if not await B.wants_booking(session, st):  # bazada bor o'quvchi (faol yoki sinovi bor)
        B.touch(f, "done")
        await message.answer("✅", reply_markup=ReplyKeyboardRemove())
        return await show_menu(message, st, session)
    B.touch(f, "course")
    await message.answer("✅", reply_markup=ReplyKeyboardRemove())
    await ask_step(message, session, ctx, f)


# ================================================================ kontakt va matn
@router.message(F.contact)
async def on_contact(message: Message, session: AsyncSession, ctx: Ctx) -> None:
    f = await B.form_of(session, message.from_user.id)
    if f is None or f.step != "contact":
        raise SkipHandler
    c = message.contact
    if c.user_id and c.user_id != message.from_user.id:
        return await message.answer(t("contact_not_own", f.lang), reply_markup=contact_kb(f.lang))
    raw = c.phone_number if c.phone_number.startswith("+") else "+" + c.phone_number
    await _after_contact(message, session, ctx, f, phones.clean(raw) or raw)


@router.message(StateFilter(None), F.chat.type == "private", F.text, ~F.text.startswith("/"))
async def on_text(message: Message, session: AsyncSession, ctx: Ctx, user: User | None = None) -> None:
    if user is not None and user.role != Role.STUDENT:
        raise SkipHandler
    f = await B.form_of(session, message.from_user.id)
    if f is None or f.step not in B.OPEN_STEPS + ("situation",):
        raise SkipHandler
    text = message.text.strip()
    lang = f.lang or "uz"
    if f.step == "contact":  # raqamni qo'lda yozdi
        phone = phones.clean(text)
        if not phone or len(phones.digits(phone)) < 9:
            return await message.answer(t("bk_contact", lang), reply_markup=contact_kb(lang))
        return await _after_contact(message, session, ctx, f, phone)
    if f.step == "state_text":
        code = adbot.us_state(text)
        if code is None:
            await B.to_manager(session, ctx, f, "other_state", note=text[:60])
            await message.answer(t("bk_state_unknown", lang))
            return await _app_button(message, lang)
        f.state, f.tz = code, STATE_TZ[code]
        return await show_slots(message, session, ctx, f)
    if f.step == "situation":
        f.situation = text[:500]
        B.touch(f, "done")
        st = await session.get(User, f.user_id) if f.user_id else None
        if st is not None:
            st.goal = f.situation[:200]
            await B.situation_to_teacher(session, f, st)
        await message.answer(t("bk_thanks", lang))
        return await _app_button(message, lang)
    await ask_step(message, session, ctx, f, nudge=True)  # tugma o'rniga matn yozdi


# ================================================================ tugmalar
@router.callback_query(F.data.startswith("bk:"))
async def on_button(cb: CallbackQuery, session: AsyncSession, ctx: Ctx, user: User | None = None) -> None:
    parts = cb.data.split(":")
    if len(parts) < 3 or not parts[2].isdigit():
        return await cb.answer()
    act, val = parts[1], parts[3] if len(parts) > 3 else ""
    f = await session.get(TrialForm, int(parts[2]))
    if f is None or f.tg_id != cb.from_user.id or REAL_ACTOR.get() is not None:
        return await cb.answer()
    msg = cb.message
    lang = f.lang or "uz"
    if act == "l" and val in ("uz", "ru") and f.step == "lang":
        f.lang = val
        st = await session.get(User, f.user_id) if f.user_id else None
        if st is not None:
            st.lang = val
        await cb.answer()
        await _mark(cb, t(f"bk_lang_{val}_btn", val))
        B.touch(f, "course" if st is not None and st.phone else "contact")
        return await ask_step(msg, session, ctx, f)
    if act == "c" and val in B.COURSES:
        choices = await B.course_choices(session)
        if f.lesson_id or f.step in ("lang", "contact", "situation", "done") or val not in dict(choices):
            return await cb.answer()  # sinov band — kurs endi o'zgarmaydi
        changed = f.course != val
        f.course = val
        await cb.answer("✅")
        try:  # ro'yxat o'chmaydi — faqat tanlangani belgilanadi
            await msg.edit_reply_markup(reply_markup=course_kb(f.id, choices, val))
        except (TelegramBadRequest, AttributeError, TypeError):
            pass
        if f.step == "course":
            B.touch(f, "level")
            return await ask_step(msg, session, ctx, f)
        if changed and f.step in ("slots", "manager") and f.tz:  # boshqa kurs — boshqa o'qituvchilar, vaqtlar yangilanadi
            return await show_slots(msg, session, ctx, f)
        return None
    if act == "v" and val in B.LEVELS and f.step == "level":
        f.level = val
        await cb.answer()
        await _mark(cb, t(f"bk_level_{val}_btn", lang))
        B.touch(f, "state")
        return await ask_step(msg, session, ctx, f)
    if act == "s" and f.step == "state":
        await cb.answer()
        if val == "other":
            await _mark(cb, t("bk_state_other_btn", lang))
            B.touch(f, "state_text")
            return await ask_step(msg, session, ctx, f)
        if val not in B.STATE_LABEL:
            return None
        f.state, f.tz = val, STATE_TZ[val]
        await _mark(cb, B.STATE_LABEL[val])
        return await show_slots(msg, session, ctx, f)
    if act == "t" and val.isdigit() and f.step == "slots":
        start = datetime.fromtimestamp(int(val) * 60, UTC).replace(tzinfo=None)  # bazada UTC naive
        les = await B.book(session, ctx, f, start)
        if les is None:
            await cb.answer()
            await _mark(cb, "—")
            return await show_slots(msg, session, ctx, f, head=t("bk_taken", lang))
        await cb.answer("✅")
        ls = local(les.starts_at, f.tz)
        await _mark(cb, B.slot_label(ls, lang, local(utcnow(), f.tz).date()))
        return await _confirmed(msg, session, f, les)
    if act == "o" and f.step == "slots":
        await cb.answer()
        await _mark(cb, t("bk_other_time_btn", lang))
        await B.to_manager(session, ctx, f, "other_time")
        await msg.answer(t("bk_other_time", lang), reply_markup=again_kb(f, lang))
        return await _app_button(msg, lang)
    if act == "a" and f.step == "manager" and f.course and f.tz:  # menejerni kutmay, vaqtni o'zi tanlaydi
        st = await session.get(User, f.user_id) if f.user_id else None
        if st is None or not await B.wants_booking(session, st):
            return await cb.answer()
        await cb.answer()
        await _mark(cb, t("bk_again_btn", lang))
        return await show_slots(msg, session, ctx, f)
    if act == "k" and f.step == "situation":
        await cb.answer()
        await _mark(cb, t("bk_skip_btn", lang))
        B.touch(f, "done")
        await msg.answer(t("bk_thanks", lang))
        return await _app_button(msg, lang)
    if act == "y" and f.lesson_id:
        f.confirmed_at = f.confirmed_at or utcnow()
        await cb.answer("✅")
        await _mark(cb, t("bk_yes_btn", lang))
        return await msg.answer(t("bk_yes_ok", lang))
    if act == "r" and f.lesson_id:
        les = await session.get(Lesson, f.lesson_id)
        if les is None or les.status != "scheduled" or les.starts_at <= utcnow() + timedelta(minutes=30):
            return await cb.answer("—", show_alert=False)
        await cb.answer()
        await _mark(cb, t("bk_change_btn", lang))
        await B.release(session, f)
        return await show_slots(msg, session, ctx, f)
    await cb.answer()  # eski xabardagi tugma


async def _confirmed(message: Message, session: AsyncSession, f: TrialForm, les: Lesson) -> None:
    from ...services.core import get_policy

    lang = f.lang or "uz"
    st = await session.get(User, les.student_id)
    tch = await session.get(User, les.teacher_id)
    use_app = (await get_policy(session)).video_platform != "zoom"
    ls = local(les.starts_at, f.tz)
    first = (st.full_name or "").split()[0] if st.full_name else ""
    await message.answer(t("bk_confirm", lang, name=esc(first), day=B.day_text(ls, lang), time=B.hm(ls, lang),
                           teacher=esc(tch.full_name), minutes=les.duration_min,
                           via=t("bk_via_app" if use_app else "bk_via_zoom", lang),
                           note=t("bk_note_app" if use_app else "bk_note_zoom", lang)),
                         reply_markup=change_kb(f.id, lang))
    if f.step == "situation":
        await message.answer(t("bk_situation", lang), reply_markup=skip_kb(f.id, lang))
    else:
        await _app_button(message, lang)


# ================================================================ o'qituvchi kartasi
@router.callback_query(F.data.startswith("bkt:"))
async def on_teacher(cb: CallbackQuery, session: AsyncSession, ctx: Ctx, user: User | None = None) -> None:
    parts = cb.data.split(":")
    f = await session.get(TrialForm, int(parts[2])) if len(parts) == 3 and parts[2].isdigit() else None
    if f is None or user is None or user.role != Role.TEACHER or user.id != f.teacher_id:
        return await cb.answer()
    msg = await B.teacher_answer(session, ctx, f, user, parts[1] == "ok")
    await cb.answer(msg, show_alert=parts[1] != "ok")
    await _mark(cb, msg)
