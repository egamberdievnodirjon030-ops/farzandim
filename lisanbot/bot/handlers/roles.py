"""Rahbar (super admin): istalgan rol / odam sifatida kirish. Hamma uchun: o'quvchini o'qituvchiga biriktirish.

Rol almashtirish bitta holat — bot ham, ilova ham, kompyuter paneli ham shu odam ko'rinishida ochiladi.
Jurnalda (audit) har bir amal ostida haqiqiy rahbar ID si ham yoziladi.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.timeutil import fmt_local
from ...models import Enrollment, Role, User
from ...services import billing, payments, people
from ...services.core import REAL_ACTOR, Ctx
from ...textutil import esc
from ..keyboards import EXIT_ACTING, ROLES_BUTTON, ActCb, AsgCb, TrialCb, ikb
from ..middlewares import CanAct, HasRole

router = Router(name="roles")
PAGE = 8
ROLE_ICON = {Role.ADMIN: "🛠", Role.SALES: "🧲", Role.FINANCE: "📊", Role.TEACHER: "👩‍🏫", Role.STUDENT: "🎓",
             Role.DEVELOPER: "💻", Role.MARKETING: "📣", Role.EXPERT: "📚"}
ASSIGNERS = HasRole(Role.OWNER, Role.FINANCE, Role.ADMIN)


# ================================================================ rol almashtirish
async def _roles_kb(session: AsyncSession, real: User):
    counts = await people.role_counts(session)
    rows = [[(f"{ROLE_ICON[r]} {people.ROLE_UZ[r]} · {counts[r]}", ActCb(action="role", role=r).pack())]
            for r in people.SWITCH_ROLES if r in people.act_roles_for(real)]
    return ikb(rows)


async def _enter(message: Message, session: AsyncSession, real: User, target: User | None) -> None:
    from .common import show_menu

    await people.set_acting(session, real, target)
    if target is None:
        REAL_ACTOR.set(None)
        await message.answer("↩️ Rahbar rejimiga qaytdingiz.")
        return await show_menu(message, real, session)
    REAL_ACTOR.set(real)  # shu xabardagi menyuda ham «qaytish» tugmasi chiqsin
    await message.answer(
        f"👁 Endi siz <b>{esc(target.full_name)}</b> ({people.ROLE_UZ.get(target.role, target.role)}) sifatida "
        f"ishlayapsiz. Bot, telefon ilovasi va kompyuter paneli uning ko'rinishida ochiladi va uning tugmalari "
        f"ishlaydi.\nQaytish: pastdagi «{EXIT_ACTING}» tugmasi yoki /as off")
    await show_menu(message, target, session)


@router.message(Command("as"), CanAct())
async def as_cmd(message: Message, command: CommandObject, session: AsyncSession, real_user: User,
                 state: FSMContext) -> None:
    await state.clear()
    arg = (command.args or "").strip().lower()
    if arg in ("off", "0", "exit", "chiqish"):
        return await _enter(message, session, real_user, None)
    if arg.isdigit():
        target = await session.get(User, int(arg))
        if target is None or target.role not in people.act_roles_for(real_user) or not target.is_active:
            return await message.answer("Bunday faol foydalanuvchi yo'q (ID ni xodimlar/o'quvchilar ro'yxatidan oling)")
        return await _enter(message, session, real_user, target)
    await message.answer("👁 <b>Qaysi rol sifatida kirasiz?</b>\nRolni, so'ng odamni tanlang. "
                         "Tezroq: /as &lt;ID&gt; · qaytish: /as off", reply_markup=await _roles_kb(session, real_user))


@router.message(F.text == ROLES_BUTTON, CanAct())
async def roles_button(message: Message, session: AsyncSession, real_user: User, state: FSMContext) -> None:
    await state.clear()
    await message.answer("👁 <b>Qaysi rol sifatida kirasiz?</b>\nRolni, so'ng odamni tanlang. "
                         "Tezroq: /as &lt;ID&gt; · qaytish: /as off", reply_markup=await _roles_kb(session, real_user))


@router.message(F.text == EXIT_ACTING, CanAct())
async def exit_button(message: Message, session: AsyncSession, real_user: User, state: FSMContext) -> None:
    await state.clear()
    await _enter(message, session, real_user, None)


@router.callback_query(ActCb.filter(), CanAct())
async def act_cb(cb: CallbackQuery, callback_data: ActCb, session: AsyncSession, real_user: User,
                 state: FSMContext) -> None:
    d = callback_data
    if d.action == "roles":
        await cb.answer()
        return await cb.message.edit_reply_markup(reply_markup=await _roles_kb(session, real_user))
    if d.action == "role":
        if d.role not in people.act_roles_for(real_user):
            return await cb.answer("Ruxsat yo'q", show_alert=True)
        rows = await people.people_in_role(session, d.role, limit=PAGE + 1, offset=d.page * PAGE)
        if not rows and d.page == 0:
            return await cb.answer(f"{people.ROLE_UZ.get(d.role, d.role)} rolida hali hech kim yo'q. "
                                   f"Avval /invite bilan qo'shing.", show_alert=True)
        kb = [[(f"{x.full_name} · #{x.id}" + ("" if x.tg_id else " (botga kirmagan)"),
                ActCb(action="pick", id=x.id).pack())] for x in rows[:PAGE]]
        nav = []
        if d.page:
            nav.append(("⬅️", ActCb(action="role", role=d.role, page=d.page - 1).pack()))
        nav.append(("↩️ Rollar", ActCb(action="roles").pack()))
        if len(rows) > PAGE:
            nav.append(("➡️", ActCb(action="role", role=d.role, page=d.page + 1).pack()))
        await cb.answer()
        return await cb.message.edit_reply_markup(reply_markup=ikb(kb + [nav]))
    if d.action == "pick":
        target = await session.get(User, d.id)
        if target is None or target.role not in people.act_roles_for(real_user) or not target.is_active:
            return await cb.answer("Topilmadi", show_alert=True)
        await state.clear()
        await cb.answer("👁 " + target.full_name)
        await cb.message.edit_reply_markup(reply_markup=None)
        return await _enter(cb.message, session, real_user, target)
    if d.action == "off":
        await cb.answer()
        return await _enter(cb.message, session, real_user, None)
    await cb.answer()


# ================================================================ o'quvchini o'qituvchiga biriktirish
async def student_text(session: AsyncSession, student: User, viewer: User) -> tuple[str, Enrollment | None]:
    enr = await payments.current_enrollment(session, student.id)
    lines = [people.student_card(student, viewer)]
    if enr:
        bal = await billing.balance(session, enr.id)
        lines.append(f"👩‍🏫 O'qituvchi: <b>{esc(enr.teacher.full_name) if enr.teacher else '⚠️ biriktirilmagan'}</b>")
        lines.append(f"Yozilish #{enr.id}: {enr.status}, haftasiga {enr.days_per_week} kun, "
                     f"jadval: {esc(enr.schedule or '— tuzilmagan')}")
        lines.append(f"Qolgan darslar: {bal} · Keyingi to'lov: "
                     f"{fmt_local(enr.next_due_at, viewer.tz) if enr.next_due_at else '-'}")
    else:
        lines.append("👩‍🏫 O'qituvchi: ⚠️ biriktirilmagan (paket hali yo'q)")
    return "\n".join(lines), enr


def student_kb(student: User, enr: Enrollment | None, viewer: User, real: User | None):
    rows = []
    if people.can_assign(viewer, bool(enr and enr.teacher_id)):
        label = "🔁 O'qituvchini almashtirish" if enr and enr.teacher_id else "👩‍🏫 O'qituvchiga biriktirish"
        rows.append([(label, AsgCb(action="pick", student=student.id).pack())])
    if enr and enr.teacher_id and viewer.role in (Role.ADMIN, Role.OWNER):
        rows.append([("📅 Jadval tuzish" if not enr.schedule else "📅 Jadvalni o'zgartirish",
                      AsgCb(action="sched", student=student.id).pack())])
    if Role.STUDENT in people.act_roles_for(real) and real.id == viewer.id:
        rows.append([("👁 Uning ko'zi bilan ko'rish", ActCb(action="pick", id=student.id).pack())])
    return ikb(rows) if rows else None


async def send_student_card(message: Message, session: AsyncSession, student: User, viewer: User,
                            real: User | None) -> None:
    text, enr = await student_text(session, student, viewer)
    await message.answer(text, reply_markup=student_kb(student, enr, viewer, real))


async def _teachers_kb(session: AsyncSession, student: User, current: int | None):
    loads = await people.teacher_loads(session)
    ts = await people.teachers(session)
    return ikb([[(("✅ " if x.id == current else "") + f"{x.full_name} · {loads.get(x.id, 0)} o'quvchi"
                  + (f" · {x.shift}" if x.shift else ""),
                  AsgCb(action="set", student=student.id, teacher=x.id).pack())] for x in ts]), bool(ts)


@router.callback_query(AsgCb.filter(), ASSIGNERS)
async def assign_cb(cb: CallbackQuery, callback_data: AsgCb, session: AsyncSession, ctx: Ctx, user: User,
                    real_user: User | None, state: FSMContext) -> None:
    d = callback_data
    student = await session.get(User, d.student)
    if student is None or student.role != Role.STUDENT:
        return await cb.answer("O'quvchi topilmadi", show_alert=True)
    if d.action == "pick":
        enr = await payments.current_enrollment(session, student.id)
        kb, any_teacher = await _teachers_kb(session, student, enr.teacher_id if enr else None)
        if not any_teacher:
            return await cb.answer("O'qituvchi yo'q. Avval /invite → O'qituvchi bilan qo'shing.", show_alert=True)
        await cb.answer()
        return await cb.message.answer(f"👩‍🏫 <b>{esc(student.full_name)}</b> uchun o'qituvchini tanlang "
                                       f"(yonida — hozirgi o'quvchilari soni):", reply_markup=kb)
    if d.action == "sched":
        from .staff import S, schedule_prompt

        enr = await payments.current_enrollment(session, student.id)
        if enr is None or not enr.teacher_id:
            return await cb.answer("Avval o'qituvchini biriktiring", show_alert=True)
        if user.role not in (Role.ADMIN, Role.OWNER):
            return await cb.answer("Jadvalni administrator tuzadi", show_alert=True)
        await state.set_state(S.schedule)
        await state.update_data(enr_id=enr.id)
        await cb.answer()
        return await cb.message.answer(schedule_prompt(enr))
    if d.action != "set":
        return await cb.answer()
    teacher = await session.get(User, d.teacher)
    if teacher is None:
        return await cb.answer("O'qituvchi topilmadi", show_alert=True)
    try:
        enr, moved = await people.assign_teacher(session, ctx, student, teacher, user, days=d.days or None)
    except people.NeedDays:
        await cb.answer()
        return await cb.message.answer(
            f"{esc(student.full_name)} da hali paket yo'q. Haftasiga necha kun dars bo'ladi?",
            reply_markup=ikb([[(f"{n} kun", AsgCb(action="set", student=student.id, teacher=teacher.id, days=n).pack())
                               for n in (2, 3, 4, 5)], [("1 kun", AsgCb(action="set", student=student.id,
                                                                         teacher=teacher.id, days=1).pack()),
                                                        ("6 kun", AsgCb(action="set", student=student.id,
                                                                        teacher=teacher.id, days=6).pack())]]))
    except ValueError as e:
        return await cb.answer(str(e), show_alert=True)
    await cb.answer("✅ Biriktirildi")
    await cb.message.edit_reply_markup(reply_markup=None)
    text = (f"✅ <b>{esc(student.full_name)}</b> → <b>{esc(teacher.full_name)}</b>"
            + (f"\nKelgusi {moved} ta dars yangi o'qituvchiga o'tdi." if moved else ""))
    if not enr.schedule:
        text += "\n\nKeyingi qadam — jadval: qaysi kunlari va soat nechada."
    await cb.message.answer(text, reply_markup=student_kb(student, enr, user, real_user))


# ================================================================ sinovdan keyingi qaror
TRIAL_DECIDERS = HasRole(Role.TEACHER, Role.SALES, Role.ADMIN, Role.OWNER, Role.FINANCE)


async def _decide(session: AsyncSession, ctx: Ctx, user: User, student: User, v: str) -> str:
    from sqlalchemy import select

    from ...models import Lesson, StudentStatus

    if user.role == Role.TEACHER:  # o'qituvchi faqat o'zi o'tkazgan sinov bo'yicha
        own = await session.scalar(select(Lesson.id).where(Lesson.student_id == student.id, Lesson.kind == "trial",
                                                           Lesson.teacher_id == user.id).limit(1))
        if not own:
            raise ValueError("Bu o'quvchining sinov darsi sizda emas")
    if v == "link":
        return "🔗 " + await people.student_invite(session, ctx, student, user)
    if student.status not in StudentStatus.PIPELINE + (StudentStatus.LOST,):
        return f"ℹ️ {esc(student.full_name)} allaqachon o'qiyapti ({student.status})"
    if v == "yes":
        link = await people.trial_outcome(session, ctx, student, True, user)
        if user.role == Role.TEACHER:
            return (f"✅ Rahmat! {esc(student.full_name)} — rozi. Sotuv menejeriga xabar berildi: "
                    f"u o'quvchini botga qo'shadi va to'lovga o'tkazadi.")
        return (f"✅ {esc(student.full_name)} — rozi.\n" +
                (f"Botga qo'shish havolasi (o'quvchiga yuboring):\n{link}\n" if link else "") +
                f"Keyingi qadam — to'lovga o'tkazish: /pay {student.id}")
    await people.trial_outcome(session, ctx, student, False, user)
    return f"❌ {esc(student.full_name)} — rozi emas. Sotuv menejeriga vazifa qo'yildi."


@router.callback_query(TrialCb.filter(), TRIAL_DECIDERS)
async def trial_decision(cb: CallbackQuery, callback_data: TrialCb, session: AsyncSession, ctx: Ctx,
                         user: User) -> None:
    student = await session.get(User, callback_data.student)
    if student is None or student.role != Role.STUDENT:
        return await cb.answer("O'quvchi topilmadi", show_alert=True)
    try:
        text = await _decide(session, ctx, user, student, callback_data.v)
    except ValueError as e:
        return await cb.answer(str(e), show_alert=True)
    await cb.answer("✅")
    if callback_data.v != "link":
        try:
            await cb.message.edit_reply_markup(reply_markup=None)
        except Exception:  # noqa: BLE001 — eski xabar
            pass
    await cb.message.answer(text)


@router.message(Command("agree"), TRIAL_DECIDERS)
async def agree_cmd(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    arg = (command.args or "").strip()
    student = await session.get(User, int(arg)) if arg.isdigit() else None
    if student is None or student.role != Role.STUDENT:
        return await message.answer("/agree &lt;o'quvchi_id&gt; — sinovdan keyin darslarga rozi bo'ldi "
                                    "(botga havola chiqadi)")
    try:
        await message.answer(await _decide(session, ctx, user, student, "yes"))
    except ValueError as e:
        await message.answer(f"❌ {esc(str(e))}")
