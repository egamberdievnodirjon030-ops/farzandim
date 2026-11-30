"""O'qituvchi interfeysi: bugungi darslar, Boshlandi/Tugadi, no-show, ko'chirish, o'quvchiga yozish."""
from __future__ import annotations

from lisanbot.textutil import esc

from datetime import timedelta

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.timeutil import fmt_local, utcnow
from ...models import Lesson, Role, User
from ...services import lessons, student_ops
from ...services.core import Ctx, get_policy
from ..keyboards import STAFF_BUTTONS, LessonCb, lesson_teacher_kb
from ..middlewares import HasRole

router = Router(name="teacher")

STATUS_ICON = {"scheduled": "🕒", "in_progress": "▶️", "done": "✅", "no_show_student": "🚫",
               "no_show_teacher": "🙋", "cancelled": "❌"}


class TSt(StatesGroup):
    resched_wish = State()
    relay = State()


async def _own_lesson(session: AsyncSession, user: User, lesson_id: int) -> Lesson | None:
    les = await session.get(Lesson, lesson_id)
    if les is None or (les.teacher_id != user.id and user.role not in (Role.ADMIN, Role.OWNER)):
        return None
    return les


@router.message(StateFilter(None), F.text == STAFF_BUTTONS["today"], HasRole(Role.TEACHER, Role.ADMIN, Role.OWNER))
async def today(message: Message, session: AsyncSession, user: User) -> None:
    now = utcnow()
    q = select(Lesson).where(Lesson.starts_at >= now - timedelta(hours=3), Lesson.starts_at <= now + timedelta(hours=24))
    if user.role == Role.TEACHER:
        q = q.where(Lesson.teacher_id == user.id)
    rows = list(await session.scalars(q.order_by(Lesson.starts_at)))
    if not rows:
        return await message.answer("Keyingi 24 soatda dars yo'q.")
    for les in rows[:25]:
        kb = lesson_teacher_kb(les.id, les.status)
        if user.role == Role.TEACHER and les.status in ("scheduled", "in_progress", "done"):
            kb.inline_keyboard.append([InlineKeyboardButton(text="✉️ O'quvchiga yozish",
                                                            callback_data=LessonCb(action="relay", id=les.id).pack())])
        extra = f" · {esc(les.teacher.full_name)}" if user.role != Role.TEACHER else ""
        await message.answer(
            f"{STATUS_ICON.get(les.status, '')} <b>{fmt_local(les.starts_at, user.tz)}</b> — "
            f"{esc(les.student.full_name)} ({les.kind}){extra}\n"
            f"Daraja: {esc(les.student.level or '-')} · Maqsad: {esc(les.student.goal or '-')}",
            reply_markup=kb if kb.inline_keyboard else None)


@router.callback_query(LessonCb.filter(F.action.in_({"start", "finish", "noshow"})),
                       HasRole(Role.TEACHER, Role.ADMIN, Role.OWNER))
async def lesson_action(cb: CallbackQuery, callback_data: LessonCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    les = await _own_lesson(session, user, callback_data.id)
    if les is None:
        return await cb.answer("Bu dars sizniki emas", show_alert=True)
    policy = await get_policy(session)
    if callback_data.action == "start":
        res = await lessons.start_lesson(session, ctx, les)
        msg = {"ok": f"▶️ Boshlandi{f' (kechikish {les.late_min} daq.)' if les.late_min > policy.late_grace_min else ''}",
               "too_early": "Hali erta (15 daqiqadan oldin boshlab bo'lmaydi)", "bad_status": "Holat mos emas"}[res]
    elif callback_data.action == "finish":
        res = await lessons.finish_lesson(session, ctx, les)
        msg = {"ok": "✅ Dars yozildi (yozuv tasdiqlangach coin tasdiqlanadi)", "bad_status": "Avval «Dars boshlandi»"}[res]
    else:
        res = await lessons.report_student_no_show(session, ctx, les)
        msg = {"ok": "🚫 Administratorga xabar berildi", "too_early": f"{policy.no_show_wait_min} daqiqa kuting",
               "bad_status": "Holat mos emas"}[res]
    await cb.answer(msg, show_alert=res != "ok")
    if res == "ok":
        await cb.message.edit_reply_markup(reply_markup=lesson_teacher_kb(les.id, les.status))


@router.callback_query(LessonCb.filter(F.action == "tresched"), HasRole(Role.TEACHER))
async def tresched(cb: CallbackQuery, callback_data: LessonCb, session: AsyncSession, user: User, state: FSMContext) -> None:
    les = await _own_lesson(session, user, callback_data.id)
    if les is None or les.status != "scheduled":
        return await cb.answer()
    await state.set_state(TSt.resched_wish)
    await state.update_data(lesson_id=les.id)
    policy = await get_policy(session)
    left = (les.starts_at - utcnow()).total_seconds() / 3600
    warn = (f"\n⚠️ Darsgacha {left:.0f} soat — {policy.teacher_reschedule_min_hours} soatdan kam, "
            f"${policy.teacher_late_cancel_fine_cents / 100:g} jarima bo'ladi.") if left < policy.teacher_reschedule_min_hours else ""
    await cb.answer()
    await cb.message.answer(f"Sabab va taklif qilinadigan vaqtni yozing:{warn}")


@router.message(TSt.resched_wish, F.text)
async def tresched_wish(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    les = await _own_lesson(session, user, data.get("lesson_id", 0))
    if les is None:
        return
    req = await lessons.request_reschedule(session, ctx, les, user, "teacher", message.text)
    await message.answer(f"✅ So'rov №{req.id} administratorga yuborildi.")


@router.callback_query(LessonCb.filter(F.action == "relay"), HasRole(Role.TEACHER))
async def relay_start(cb: CallbackQuery, callback_data: LessonCb, session: AsyncSession, user: User,
                      state: FSMContext) -> None:
    les = await _own_lesson(session, user, callback_data.id)
    if les is None:
        return await cb.answer()
    await state.set_state(TSt.relay)
    await state.update_data(student_id=les.student_id)
    await cb.answer()
    await cb.message.answer(f"✉️ {esc(les.student.full_name)} ga xabar (faqat matn). Bekor: /cancel")


@router.message(TSt.relay, F.text, ~F.text.startswith("/"))
async def relay_send(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    student = await session.get(User, data.get("student_id"))
    if student is None:
        return
    ok, masked = await student_ops.relay_teacher_to_student(session, ctx, user, student, message.text)
    await message.answer(("✅ Yuborildi" if ok else "❌ O'quvchi botga kirmagan") +
                         ("\n⚠️ Kontakt ma'lumoti yashirildi va administratorga xabar berildi." if masked else ""))


@router.message(Command("level"), HasRole(Role.TEACHER, Role.ADMIN, Role.OWNER))
async def set_level(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[0].isdigit():
        return await message.answer("Foydalanish: /level <o'quvchi_id> <daraja>, masalan /level 12 A2")
    student = await session.get(User, int(parts[0]))
    if student is None or student.role != Role.STUDENT:
        return await message.answer("O'quvchi topilmadi")
    if user.role == Role.TEACHER:
        mine = await session.scalar(select(Lesson.id).where(Lesson.teacher_id == user.id,
                                                            Lesson.student_id == student.id).limit(1))
        if not mine:
            return await message.answer("Bu sizning o'quvchingiz emas")
    student.level = parts[1][:32]
    await message.answer(f"✅ {esc(student.full_name)}: {esc(student.level)}")
