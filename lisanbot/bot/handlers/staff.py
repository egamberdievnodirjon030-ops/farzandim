"""Xodimlar: vazifalar, lidlar, sinov, to'lovga o'tkazish, jadval, ko'chirish, tekshiruv, qidiruv."""
from __future__ import annotations

from lisanbot.textutil import esc

from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.pricing import money
from ...domain.timeutil import STATE_TZ, fmt_local, local, local_to_utc, month_key, tz_for_state, utcnow
from ...i18n import LANGS, t
from ...models import (
    Course, Enrollment, Freeze, Lesson, Payment, RescheduleRequest, Role, StudentStatus, Task, Ticket, User,
)
from ...services import billing, lessons, payments, people, reports, student_ops
from ...services.core import Ctx, audit, notify, put_setting
from ...services.tasks import ack_task, complete_task, create_task, open_tasks_for
from ..keyboards import STAFF_BUTTONS, AdmCb, PayCb, TaskCb, ikb
from ..middlewares import HasRole

router = Router(name="staff")
STAFF = HasRole(*Role.STAFF, Role.TEACHER)
OFFICE = HasRole(Role.OWNER, Role.FINANCE, Role.SALES, Role.ADMIN, Role.DEVELOPER)
ADMINS = HasRole(Role.ADMIN, Role.OWNER)
SALESY = HasRole(Role.SALES, Role.OWNER, Role.FINANCE, Role.ADMIN)
B = STAFF_BUTTONS


class S(StatesGroup):
    task_comment = State()
    task_title = State()
    lead_name = State()
    lead_state = State()
    lead_prof = State()
    lead_goal = State()
    lead_phone = State()
    lead_tg = State()
    trial_time = State()
    schedule = State()
    move_time = State()
    reject_reason = State()
    audit_note = State()


def parse_local_dt(text: str, tz: str, now: datetime) -> datetime:
    """'30.11 19:00' yoki '30.11.2026 19:00' (berilgan zonada) -> UTC. Oxiriga 'T' — Toshkent vaqti."""
    text = text.strip()
    if text.upper().endswith(" T"):
        tz, text = "Asia/Tashkent", text[:-2].strip()
    d, hm = text.split()
    parts = d.split(".")
    year = int(parts[2]) if len(parts) > 2 and parts[2] else local(now, tz).year
    h, m = hm.split(":")
    from datetime import date, time

    return local_to_utc(date(year, int(parts[1]), int(parts[0])), time(int(h), int(m)), tz)


# ================================================================ vazifalar
@router.message(StateFilter(None), F.text == B["tasks"], OFFICE)
async def tasks_list(message: Message, session: AsyncSession, ctx: Ctx, user: User) -> None:
    rows = await open_tasks_for(session, user, 20)
    if not rows:
        return await message.answer("✅ Ochiq vazifa yo'q")
    now = utcnow()
    lines = ["📋 <b>Ochiq vazifalar</b>"]
    for x in rows:
        over = " ⏰" if x.due_at and x.due_at < now else ""
        due = f" · {fmt_local(x.due_at, ctx.tz, False)[-5:]}" if x.due_at else ""
        icon = {"red": "🔴", "yellow": "🟡"}.get(x.severity, "▫️")
        lines.append(f"{icon} #{x.id} [{x.group}] {esc(x.title[:70])}{due}{over}")
    kb = [[(f"✅ {x.id}", TaskCb(action="done", id=x.id).pack()) for x in rows[i:i + 4]] for i in range(0, len(rows), 4)]
    await message.answer("\n".join(lines), reply_markup=ikb(kb))


@router.callback_query(TaskCb.filter(), STAFF)
async def task_cb(cb: CallbackQuery, callback_data: TaskCb, session: AsyncSession, ctx: Ctx, user: User,
                  state: FSMContext) -> None:
    task = await session.get(Task, callback_data.id)
    if task is None:
        return await cb.answer("Topilmadi")
    if task.status != "open":
        return await cb.answer("Allaqachon yopilgan")
    if not (task.assignee_id == user.id or task.assignee_role == user.role
            or user.role in (Role.OWNER, Role.FINANCE, Role.DEVELOPER)):
        return await cb.answer("Bu vazifa sizga biriktirilmagan", show_alert=True)
    if callback_data.action == "ack":
        await ack_task(session, task, user)
        return await cb.answer("👀 Qabul qilindi")
    await state.set_state(S.task_comment)
    await state.update_data(task_id=task.id)
    await cb.answer()
    await cb.message.answer(f"#{task.id}: qisqa izoh yozing (nima qilindi) yoki /skip")


@router.message(S.task_comment, F.text)
async def task_comment(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    task = await session.get(Task, data.get("task_id"))
    if task is None:
        return
    comment = None if message.text.strip() == "/skip" else message.text[:1000]
    if await complete_task(session, task, user, comment):
        await lessons.on_task_done(session, ctx, task)
        late = task.due_at and task.done_at > task.due_at
        await message.answer(f"✅ #{task.id} bajarildi{' (muddatdan kech)' if late else ''}")


ROLE_CHOICES = [(Role.ADMIN, "Administrator"), (Role.SALES, "Sotuv"), (Role.FINANCE, "Umida (moliya)"),
                (Role.TEACHER, "O'qituvchilar")]


@router.message(StateFilter(None), F.text == B["addtask"], HasRole(*Role.TASK_CREATORS))
async def addtask_start(message: Message, state: FSMContext) -> None:
    await state.set_state(S.task_title)
    await message.answer("Vazifa matnini yozing:")


@router.message(S.task_title, F.text)
async def addtask_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text[:300])
    await message.answer("Kimga?", reply_markup=ikb([[(label, AdmCb(action="trole", id=i).pack())]
                                                      for i, (_, label) in enumerate(ROLE_CHOICES)]))


@router.callback_query(AdmCb.filter(F.action == "trole"), HasRole(*Role.TASK_CREATORS))
async def addtask_role(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, ctx: Ctx, user: User,
                       state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    if "title" not in data:
        return await cb.answer()
    role = ROLE_CHOICES[callback_data.id][0]
    task = await create_task(session, ctx, title=data["title"], group="X", kind="manual", assignee_role=role,
                             created_by=user, source="manual", sla_minutes=180)
    await cb.answer("✅")
    await cb.message.answer(f"✅ Vazifa #{task.id} qo'shildi (3 soat muddat)")


# ================================================================ lid (sotuv)
@router.message(StateFilter(None), F.text == B["newlead"], SALESY)
async def lead_start(message: Message, state: FSMContext) -> None:
    await state.set_state(S.lead_name)
    await message.answer("🧲 Yangi lid. FIO:")


@router.message(S.lead_name, F.text)
async def lead_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip()[:200])
    await state.set_state(S.lead_state)
    await message.answer("Yashash shtati (2 harf, masalan NY, TX, CA):")


@router.message(S.lead_state, F.text)
async def lead_state(message: Message, state: FSMContext) -> None:
    st = message.text.strip().upper()[:2]
    if st not in STATE_TZ:
        return await message.answer("Noma'lum shtat. 2 harfli kod kiriting (NY, NJ, PA, IL, TX, FL, CA, WA ...)")
    await state.update_data(state=st)
    await state.set_state(S.lead_prof)
    await message.answer("Kasbi (masalan: truck driver, nurse, -):")


@router.message(S.lead_prof, F.text)
async def lead_prof(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.update_data(prof=message.text.strip()[:120])
    courses = list(await session.scalars(select(Course).where(Course.active.is_(True)).order_by(Course.id)))
    await message.answer("Kurs:", reply_markup=ikb([[(f"{c.name} ({money(c.price_cents)})",
                                                      AdmCb(action="lcourse", id=c.id).pack())] for c in courses]))


@router.callback_query(AdmCb.filter(F.action == "lcourse"), SALESY)
async def lead_course(cb: CallbackQuery, callback_data: AdmCb, state: FSMContext) -> None:
    await state.update_data(course_id=callback_data.id)
    await state.set_state(S.lead_goal)
    await cb.answer()
    await cb.message.answer("Maqsadi (masalan: CDL imtihoni, fuqarolik intervyusi):")


@router.message(S.lead_goal, F.text)
async def lead_goal(message: Message, state: FSMContext) -> None:
    await state.update_data(goal=message.text.strip()[:200])
    await state.set_state(S.lead_phone)
    await message.answer("Telefon (faqat administrator/menejerlar ko'radi):")


@router.message(S.lead_phone, F.text)
async def lead_phone(message: Message, state: FSMContext) -> None:
    await state.update_data(phone=message.text.strip()[:40])
    await state.set_state(S.lead_tg)
    await message.answer("Telegram username (@siz) yoki -:")


@router.message(S.lead_tg, F.text)
async def lead_tg(message: Message, state: FSMContext) -> None:
    await state.update_data(tg=message.text.strip().lstrip("@")[:64])
    await message.answer("O'quvchi tili:", reply_markup=ikb([[(name, AdmCb(action="llang", id=i).pack())]
                                                             for i, name in enumerate(LANGS.values())]))


@router.callback_query(AdmCb.filter(F.action == "llang"), SALESY)
async def lead_lang(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, ctx: Ctx, user: User,
                    state: FSMContext) -> None:
    d = await state.get_data()
    await state.clear()
    if "name" not in d:
        return await cb.answer()
    lang = list(LANGS)[callback_data.id]
    student, inv = await people.create_person(
        session, Role.STUDENT, d["name"], user, state=d["state"], tz=tz_for_state(d["state"]),
        profession=None if d["prof"] == "-" else d["prof"], course_id=d["course_id"], goal=d["goal"],
        phone=d["phone"], tg_username=None if d["tg"] in ("-", "") else d["tg"], lang=lang,
        sales_id=user.id if user.role == Role.SALES else None,
        claimed_at=utcnow() if user.role == Role.SALES else None)
    await cb.answer("✅")
    await cb.message.answer(
        f"✅ Lid #{student.id} yaratildi ({student.tz}).\n\nO'quvchiga botga kirish havolasini yuboring "
        f"(yoki u botga o'zi kirib kontakt yuborsa — telefon raqami bo'yicha topiladi):\n"
        f"{people.invite_link(ctx, inv)}\n\nKeyingi qadam — sinov darsi (ilovada video): /trial {student.id}")


LEAD_UZ = {StudentStatus.LEAD: "🧲 lid", StudentStatus.TRIAL: "📅 sinov belgilangan",
           StudentStatus.TRIAL_DONE: "🎯 sinov o'tdi — qaror kutilmoqda", StudentStatus.AGREED: "✅ rozi bo'ldi"}


@router.message(StateFilter(None), F.text == B["leads"], SALESY)
async def leads(message: Message, session: AsyncSession, user: User) -> None:
    from ..keyboards import TrialCb

    q = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_(StudentStatus.PIPELINE))
    if user.role == Role.SALES:
        q = q.where((User.sales_id == user.id) | (User.sales_id.is_(None)))
    rows = list(await session.scalars(q.order_by(User.id.desc()).limit(30)))
    if not rows:
        return await message.answer("Lid yo'q. Yangi: «➕ Yangi lid»")
    kb = []
    for u in rows:
        if u.status == StudentStatus.TRIAL_DONE:
            kb.append([(f"✅ {u.full_name} — rozi", TrialCb(student=u.id, v="yes").pack()),
                       ("❌ rozi emas", TrialCb(student=u.id, v="no").pack())])
        elif not u.tg_id:
            kb.append([(f"🔗 {u.full_name} — botga havola", TrialCb(student=u.id, v="link").pack())])
    await message.answer("🧲 <b>Lidlar</b>\n" + "\n".join(
        f"#{u.id} {esc(u.full_name)} — {LEAD_UZ.get(u.status, u.status)}"
        f"{'' if u.tg_id else ' (botga kirmagan)'}" for u in rows) +
        "\n\n/trial ID — sinov · /pay ID — to'lovga · /lost ID sabab\n"
        "ℹ️ Sinov darsi ilovada video orqali; to'liq bo'limlar sinovdan keyin, rozi bo'lgach ochiladi.",
        reply_markup=ikb(kb) if kb else None)


@router.message(Command("lost"), SALESY)
async def lost(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split(maxsplit=1)
    student = await session.get(User, int(parts[0])) if parts and parts[0].isdigit() else None
    if student is None or student.role != Role.STUDENT:
        return await message.answer("/lost <id> <sabab>")
    from ...services.core import cancel_outbox, set_student_status

    await set_student_status(session, student, StudentStatus.LOST)
    student.lost_reason = parts[1][:200] if len(parts) > 1 else None
    await cancel_outbox(session, f"sales:{student.id}:")
    await message.answer(f"#{student.id} — lost")


# ================================================================ sinov darsi
@router.message(Command("trial"), SALESY)
async def trial_start(message: Message, command: CommandObject, session: AsyncSession, state: FSMContext) -> None:
    arg = (command.args or "").strip()
    student = await session.get(User, int(arg)) if arg.isdigit() else None
    if student is None or student.role != Role.STUDENT:
        return await message.answer("/trial <o'quvchi_id>")
    ts = await people.teachers(session)
    if not ts:
        return await message.answer("O'qituvchi yo'q. Avval /invite bilan qo'shing.")
    await state.update_data(student_id=student.id)
    await message.answer(f"{esc(student.full_name)} uchun o'qituvchi:",
                         reply_markup=ikb([[(f"{x.full_name} ({x.shift or '-'})", AdmCb(action="tteach", id=x.id).pack())]
                                           for x in ts]))


@router.callback_query(AdmCb.filter(F.action == "tteach"), SALESY)
async def trial_teacher(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    student = await session.get(User, data.get("student_id", 0))
    if student is None:
        return await cb.answer()
    await state.update_data(teacher_id=callback_data.id)
    await state.set_state(S.trial_time)
    await cb.answer()
    await cb.message.answer(f"Sinov vaqti — <b>o'quvchi vaqtida ({student.tz})</b>: «30.11 19:00»\n"
                            f"(Toshkent vaqtida kiritish uchun oxiriga T: «30.11 05:00 T»)")


@router.message(S.trial_time, F.text)
async def trial_time(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    student = await session.get(User, data["student_id"])
    teacher = await session.get(User, data["teacher_id"])
    try:
        when = parse_local_dt(message.text, student.tz, utcnow())
    except (ValueError, IndexError):
        return await message.answer("Format: 30.11 19:00")
    if when <= utcnow():
        return await message.answer("Vaqt o'tib ketgan")
    res = await lessons.book_trial(session, ctx, student, teacher, when, user)
    if isinstance(res, list):
        return await message.answer("❌ To'qnashuv: " + ", ".join(fmt_local(x.starts_at, ctx.tz) for x in res) +
                                    "\nBoshqa vaqt kiriting:")
    await state.clear()
    await message.answer(f"✅ Sinov: {fmt_local(when, student.tz)} = {fmt_local(when, ctx.tz)}, "
                         f"o'qituvchi: {esc(teacher.full_name)}\n" + trial_link_hint(teacher, student))


def trial_link_hint(teacher: User, student: User | None = None) -> str:
    if student is not None and student.tg_id:
        return "O'quvchi botda — sinov darsi ilovada video orqali, bot unga eslatadi."
    return ("O'quvchi hali botda emas — botga kirish havolasini yuboring (Lidlar → «Botga havola»). "
            "Sinov darsi ilovada video orqali bo'ladi.")


# ================================================================ to'lovga o'tkazish
@router.message(Command("pay"), SALESY)
async def pay_start(message: Message, command: CommandObject, session: AsyncSession, state: FSMContext) -> None:
    arg = (command.args or "").strip()
    student = await session.get(User, int(arg)) if arg.isdigit() else None
    if student is None or student.role != Role.STUDENT:
        return await message.answer("/pay <o'quvchi_id>")
    await state.update_data(student_id=student.id)
    await message.answer(f"{esc(student.full_name)}: haftasiga necha kun?",
                         reply_markup=ikb([[(f"{n} kun", AdmCb(action="pdays", id=n).pack()) for n in (2, 3, 4, 5)]]))


@router.callback_query(AdmCb.filter(F.action == "pdays"), SALESY)
async def pay_days(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, ctx: Ctx, user: User,
                   state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    student = await session.get(User, data.get("student_id", 0))
    if student is None:
        return await cb.answer()
    course = await session.get(Course, student.course_id) if student.course_id else None
    if course is None:
        return await cb.answer("Lidda kurs ko'rsatilmagan", show_alert=True)
    trial = await session.scalar(select(Lesson).where(Lesson.student_id == student.id, Lesson.kind == "trial")
                                 .order_by(Lesson.id.desc()))
    teacher = await session.get(User, trial.teacher_id) if trial else None
    link = None
    if student.status in StudentStatus.PIPELINE and student.status != StudentStatus.AGREED:
        link = await people.trial_outcome(session, ctx, student, True, user)  # to'lovga o'tdi = rozi
    enr = await payments.create_enrollment(session, ctx, student, course, callback_data.id, teacher, user)
    lines = [f"✅ {esc(student.full_name)}: {course.name}, haftasiga {callback_data.id} kun, "
             f"o'qituvchi: {esc(teacher.full_name) if teacher else '— (administrator biriktiradi)'}"]
    for m in (1, 2, 3):
        q = await payments.quote_for(session, student, enr, m)
        lines.append(f"• {m} oy: {q.lessons} dars — {money(q.total_cents)} ({q.discount.pct}% {q.discount.kind})")
    deadline = None
    if student.trial_finished_at:
        from ...domain.pricing import first_payment_deadline
        from ...services.core import get_policy

        deadline = first_payment_deadline(student.trial_finished_at, await get_policy(session))
    if deadline and deadline > utcnow():
        lines.append(f"⏳ Birinchi to'lov chegirmasi {fmt_local(deadline, ctx.tz)} gacha.")
    await notify(session, student, "💳 " + t("pay_months", student.lang) + "\n«💳 " +
                 t("m_payment", student.lang).split(" ", 1)[-1] + "» →")
    await cb.answer("✅")
    if not student.tg_id:
        link = link or await people.student_invite(session, ctx, student, user)
        lines.append(f"\n🔗 O'quvchi hali botda emas — shu havolani yuboring, kirgach to'lov tugmasi chiqadi:\n{link}")
    else:
        lines.append("\nO'quvchiga botda to'lov tugmasi yuborildi.")
    await cb.message.answer("\n".join(lines) + "\nBo'lib to'lash kerak bo'lsa: /installment_request " + str(student.id))


@router.message(Command("installment_request"), SALESY)
async def installment_request(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx,
                              user: User) -> None:
    arg = (command.args or "").strip()
    student = await session.get(User, int(arg.split()[0])) if arg and arg.split()[0].isdigit() else None
    if student is None:
        return await message.answer("/installment_request <o'quvchi_id> [izoh]")
    await create_task(session, ctx, title=f"Bo'lib to'lash so'rovi: {student.full_name}",
                      body=f"So'radi: {user.full_name}. {arg}\nRuxsat: /installment {student.id} <oy> <1-qism $> [usul]",
                      group="B", kind="installment_request", assignee_role=Role.OWNER, student_id=student.id,
                      created_by=user)
    await message.answer("✅ Axmadali ga yuborildi")


# ================================================================ to'lovlarni tasdiqlash
@router.message(StateFilter(None), F.text == B["payments"], OFFICE)
async def payments_list(message: Message, session: AsyncSession, user: User) -> None:
    q = select(Payment).where(Payment.status == "awaiting")
    if user.role == Role.SALES:
        q = q.where(Payment.is_first.is_(True))
    rows = list(await session.scalars(q.order_by(Payment.id).limit(20)))
    lines = ["💳 <b>Tasdiq kutayotgan to'lovlar</b>"] + [
        f"#{p.id} {esc(p.student.full_name)} — {p.method} {money(p.amount_cents)}"
        + (f" ({p.amount_uzs:,} so'm)" if p.amount_uzs else "") for p in rows] if rows else ["Tasdiq kutayotgan to'lov yo'q"]
    kb = [[(f"✅ {p.id}", PayCb(action="confirm", id=p.id).pack()), (f"❌ {p.id}", PayCb(action="reject", id=p.id).pack())]
          for p in rows]
    if user.role == Role.OWNER:
        un = list(await session.scalars(select(Payment).where(Payment.status == "confirmed",
                                                              Payment.audited_at.is_(None)).order_by(Payment.id).limit(20)))
        if un:
            lines.append("\n🔎 <b>Tekshirilmagan (tasdiqlangan) to'lovlar:</b>")
            lines += [f"#{p.id} {esc(p.student.full_name)} — {p.method} {money(p.amount_cents)}" for p in un]
            kb += [[(f"✅ tekshirildi {p.id}", PayCb(action="audit_ok", id=p.id).pack())] for p in un[:10]]
    await message.answer("\n".join(lines), reply_markup=ikb(kb) if kb else None)
    for p in rows[:5]:
        if p.proof_file_id:
            try:
                await message.answer_photo(p.proof_file_id, caption=f"#{p.id}")
            except Exception:  # noqa: BLE001
                pass


async def _can_confirm(session: AsyncSession, user: User, p: Payment) -> bool:
    if user.role in (Role.OWNER, Role.FINANCE, Role.ADMIN):
        return True
    if user.role == Role.SALES:
        return p.is_first
    return False


@router.callback_query(PayCb.filter(F.action.in_({"confirm", "reject"})), OFFICE)
async def pay_decide(cb: CallbackQuery, callback_data: PayCb, session: AsyncSession, ctx: Ctx, user: User,
                     state: FSMContext) -> None:
    p = await session.get(Payment, callback_data.id)
    if p is None or not await _can_confirm(session, user, p):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    if p.status not in ("awaiting", "created"):
        return await cb.answer(f"Holat: {p.status}", show_alert=True)
    if callback_data.action == "confirm":
        await payments.confirm_payment(session, ctx, p, user)
        await cb.answer("✅ Tasdiqlandi")
        return await cb.message.edit_reply_markup(reply_markup=None)
    await state.set_state(S.reject_reason)
    await state.update_data(payment_id=p.id)
    await cb.answer()
    await cb.message.answer(f"#{p.id} rad etish sababi:")


@router.message(S.reject_reason, F.text)
async def pay_reject_reason(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    p = await session.get(Payment, data.get("payment_id"))
    if p:
        await payments.reject_payment(session, ctx, p, user, message.text[:300])
        await message.answer(f"❌ #{p.id} rad etildi")


@router.callback_query(PayCb.filter(F.action.in_({"audit_ok", "audit_bad"})), HasRole(Role.OWNER))
async def pay_audit(cb: CallbackQuery, callback_data: PayCb, session: AsyncSession, ctx: Ctx, user: User,
                    state: FSMContext) -> None:
    p = await session.get(Payment, callback_data.id)
    if p is None:
        return await cb.answer()
    if callback_data.action == "audit_ok":
        await payments.audit_payment(session, ctx, p, user, True)
        await cb.answer("✅")
        return await cb.message.edit_reply_markup(reply_markup=None)
    await state.set_state(S.audit_note)
    await state.update_data(payment_id=p.id)
    await cb.answer()
    await cb.message.answer(f"#{p.id}: muammoni yozing (Umida ga qizil vazifa boradi):")


@router.message(S.audit_note, F.text)
async def pay_audit_note(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    p = await session.get(Payment, data.get("payment_id"))
    if p:
        await payments.audit_payment(session, ctx, p, user, False, message.text[:300])
        await message.answer("⚠️ Umida ga yuborildi")


# ================================================================ jadval va ko'chirish (administrator)
@router.message(Command("schedule"), ADMINS)
async def schedule_start(message: Message, command: CommandObject, session: AsyncSession, state: FSMContext) -> None:
    arg = (command.args or "").strip()
    enr = await session.get(Enrollment, int(arg)) if arg.isdigit() else None
    if enr is None:
        return await message.answer("/schedule <enrollment_id> (vazifadan oling)")
    if enr.teacher_id is None:
        ts = await people.teachers(session)
        await state.update_data(enr_id=enr.id)
        return await message.answer("Avval o'qituvchini tanlang:", reply_markup=ikb(
            [[(x.full_name, AdmCb(action="steach", id=x.id).pack())] for x in ts]))
    await state.set_state(S.schedule)
    await state.update_data(enr_id=enr.id)
    await message.answer(schedule_prompt(enr))


def schedule_prompt(enr: Enrollment) -> str:
    example = ", ".join(["Du 19:00", "Ch 19:00", "Ju 19:00", "Se 19:00", "Pa 19:00", "Sh 10:00"][:enr.days_per_week])
    return (f"📅 <b>{esc(enr.student.full_name)}</b> — haftasiga {enr.days_per_week} kun"
            f"{f', o‘qituvchi: {esc(enr.teacher.full_name)}' if enr.teacher else ''}.\n"
            f"Kun va soatlarni <b>o'quvchi vaqtida ({enr.tz})</b> yozing, masalan:\n<code>{example}</code>\n"
            f"Kunlar: Du Se Ch Pa Ju Sh Ya · Hozirgi: {esc(enr.schedule or '-')} · Bekor: /cancel")


@router.callback_query(AdmCb.filter(F.action == "steach"), ADMINS)
async def schedule_teacher(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    enr = await session.get(Enrollment, data.get("enr_id", 0))
    teacher = await session.get(User, callback_data.id)
    if enr is None or teacher is None:
        return await cb.answer()
    from ...services.people import teacher_rate_for

    enr.teacher_rate_cents = await teacher_rate_for(session, teacher)
    enr.teacher_id = teacher.id
    await state.set_state(S.schedule)
    await cb.answer()
    await cb.message.answer(f"Jadval ({enr.tz}): «Du 19:00, Ch 19:00, Ju 19:00»")


@router.message(S.schedule, F.text)
async def schedule_set(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    enr = await session.get(Enrollment, data["enr_id"])
    try:
        clash = await lessons.set_schedule(session, ctx, enr, message.text, user)
    except ValueError as e:
        return await message.answer(f"❌ {esc(str(e))}\nQayta kiriting yoki /cancel")
    if clash:
        return await message.answer("❌ To'qnashuv: " + "; ".join(
            f"{fmt_local(x.starts_at, ctx.tz)} {esc(x.student.full_name)}" for x in clash[:5]) + "\nBoshqa vaqt:")
    await state.clear()
    bal = await billing.balance(session, enr.id)
    await message.answer(f"✅ Jadval: {enr.schedule} ({enr.tz}). Qolgan darslar: {bal}. "
                         f"Keyingi to'lov: {fmt_local(enr.next_due_at, ctx.tz) if enr.next_due_at else '-'}")


@router.message(Command("move"), ADMINS)
async def move_start(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, state: FSMContext) -> None:
    arg = (command.args or "").strip()
    req = await session.get(RescheduleRequest, int(arg)) if arg.isdigit() else None
    if req is None or req.status != "open":
        return await message.answer("/move <so'rov_id> (ochiq so'rov)")
    await state.set_state(S.move_time)
    await state.update_data(req_id=req.id)
    les = req.lesson
    await message.answer(f"Dars: {fmt_local(les.starts_at, les.student.tz)} / {fmt_local(les.starts_at, ctx.tz)}\n"
                         f"Istak: {esc(req.wish or '-')}\n"
                         f"Yangi vaqt <b>o'quvchi vaqtida ({les.student.tz})</b>: «02.12 19:00» (Toshkent uchun oxiriga T)")


@router.message(S.move_time, F.text)
async def move_time(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    req = await session.get(RescheduleRequest, data["req_id"])
    try:
        when = parse_local_dt(message.text, req.lesson.student.tz, utcnow())
        res = await lessons.move_lesson(session, ctx, req, when, user)
    except (ValueError, IndexError) as e:
        return await message.answer(f"❌ {esc(str(e)) or 'Format: 02.12 19:00'}")
    if isinstance(res, list):
        return await message.answer("❌ To'qnashuv: " + "; ".join(fmt_local(x.starts_at, ctx.tz) for x in res) +
                                    "\nBoshqa vaqt:")
    await state.clear()
    await message.answer(f"✅ Ko'chirildi: {fmt_local(res.starts_at, req.lesson.student.tz)} = "
                         f"{fmt_local(res.starts_at, ctx.tz)}")


@router.message(Command("reject_move"), ADMINS)
async def reject_move(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    arg = (command.args or "").strip()
    req = await session.get(RescheduleRequest, int(arg)) if arg.isdigit() else None
    if req is None or req.status != "open":
        return await message.answer("/reject_move <so'rov_id>")
    req.status = "rejected"
    req.decided_by_id = user.id
    from ...services.tasks import close_by_ref

    await close_by_ref(session, f"resched:{req.id}", user, "rad etildi")
    requester = await session.get(User, req.requested_by_id)
    await notify(session, requester, f"❌ Ko'chirish so'rovi rad etildi ({fmt_local(req.lesson.starts_at, requester.tz)}).")
    await message.answer("✅ Rad etildi")


# ================================================================ dars paneli, tekshiruv
@router.message(Command("lesson"), ADMINS)
async def lesson_panel(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx) -> None:
    arg = (command.args or "").strip()
    les = await session.get(Lesson, int(arg)) if arg.isdigit() else None
    if les is None:
        return await message.answer("/lesson <id>")
    await message.answer(
        f"Dars #{les.id}: {esc(les.student.full_name)} ↔ {esc(les.teacher.full_name)}\n"
        f"{fmt_local(les.starts_at, ctx.tz)} · {les.kind} · {les.status} · yozuv: {les.recording}",
        reply_markup=ikb([
            [("▶️ Boshlandi deb belgilash", AdmCb(action="ls_start", id=les.id).pack()),
             ("⏹ Tugadi", AdmCb(action="ls_finish", id=les.id).pack())],
            [("🚫 O'quvchi kelmadi", AdmCb(action="ls_sns", id=les.id).pack()),
             ("🙋 O'qituvchi kelmadi", AdmCb(action="tns_yes", id=les.id).pack())],
            [("❌ Bekor (hisobsiz)", AdmCb(action="ls_cancel", id=les.id).pack()),
             ("🎥 Yozuv tasdiqlandi", AdmCb(action="verify", id=les.id).pack())],
        ]))


@router.callback_query(AdmCb.filter(F.action.in_({"ls_start", "ls_finish", "ls_sns", "ls_cancel", "tns_yes",
                                                  "tns_no", "verify"})), ADMINS)
async def lesson_admin(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    les = await session.get(Lesson, callback_data.id)
    if les is None:
        return await cb.answer()
    a = callback_data.action
    now = utcnow()
    if a == "ls_start":
        res = await lessons.start_lesson(session, ctx, les, now)
    elif a == "ls_finish":
        res = await lessons.finish_lesson(session, ctx, les, now)
    elif a == "ls_sns":
        res = await lessons.report_student_no_show(session, ctx, les, max(now, les.starts_at + timedelta(minutes=60)))
    elif a == "ls_cancel":
        les.status, les.note, res = "cancelled", f"administrator bekor qildi ({user.full_name})", "ok"
        from ...services.tasks import close_by_ref

        await close_by_ref(session, lessons.lesson_ref(les), user, "bekor qilindi")
    elif a == "tns_yes":
        res = await lessons.confirm_teacher_no_show(session, ctx, les, user, now)
    elif a == "tns_no":
        from ...services.tasks import close_by_ref

        await close_by_ref(session, lessons.lesson_ref(les), user, "dars bo'lyapti", kinds=("teacher_absent",))
        res = "ok"
    else:
        await lessons.recording_confirmed(session, ctx, les, None, user)
        res = "ok"
    await audit(session, user, f"lesson.admin.{a}", "lesson", les.id)
    await cb.answer("✅" if res == "ok" else res, show_alert=res != "ok")


@router.message(Command("verify"), ADMINS)
async def verify(message: Message, session: AsyncSession, ctx: Ctx) -> None:
    rows = await lessons.unverified_lessons(session)
    if not rows:
        return await message.answer("✅ Tekshirilmagan dars yo'q")
    lines = ["🎥 <b>Yozuvsiz darslar</b> (tasdiqlansa o'qituvchi coini tasdiqlanadi)"]
    lines += [f"#{x.id} {fmt_local(x.starts_at, ctx.tz, False)} {esc(x.teacher.full_name)} ↔ "
              f"{esc(x.student.full_name)} ({x.status})" for x in rows]
    kb = [[(f"✅ {x.id}", AdmCb(action="verify", id=x.id).pack()) for x in rows[i:i + 4]] for i in range(0, min(len(rows), 20), 4)]
    kb.append([("✅ Hammasini tasdiqlash", AdmCb(action="verify_all").pack())])
    await message.answer("\n".join(lines), reply_markup=ikb(kb))


@router.callback_query(AdmCb.filter(F.action == "verify_all"), ADMINS)
async def verify_all(cb: CallbackQuery, session: AsyncSession, ctx: Ctx, user: User) -> None:
    rows = await lessons.unverified_lessons(session, 500)
    for les in rows:
        await lessons.recording_confirmed(session, ctx, les, None, user)
    await audit(session, user, "lesson.verify_all", "lesson", None, {"n": len(rows)})
    await cb.answer(f"✅ {len(rows)} ta")
    await cb.message.edit_reply_markup(reply_markup=None)


# ================================================================ freeze qarori
@router.callback_query(AdmCb.filter(F.action.in_({"fz_ok", "fz_no"})), HasRole(Role.ADMIN, Role.FINANCE, Role.OWNER))
async def freeze_decide(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    fz = await session.get(Freeze, callback_data.id)
    if fz is None or fz.status != "requested":
        return await cb.answer("Allaqachon hal qilingan")
    await student_ops.decide_freeze(session, ctx, fz, user, callback_data.action == "fz_ok")
    await cb.answer("✅")
    await cb.message.edit_reply_markup(reply_markup=None)


# ================================================================ qidiruv, qarzdorlar, xavf, ticket
@router.message(Command("s"), OFFICE)
async def search(message: Message, command: CommandObject, session: AsyncSession, user: User,
                 real_user: User | None = None) -> None:
    from .roles import send_student_card

    q = (command.args or "").strip()
    if not q:
        return await message.answer("/s <ism | telefon | id> — o'quvchi kartasi (o'qituvchi biriktirish, jadval)")
    rows = await people.search_students(session, q, sales_id=user.id if user.role == Role.SALES else None)
    if not rows:
        return await message.answer("Topilmadi")
    for st in rows[:5]:
        await send_student_card(message, session, st, user, real_user)


@router.message(StateFilter(None), F.text == B["students"], OFFICE)
async def students_btn(message: Message, session: AsyncSession, user: User) -> None:
    from ..keyboards import AsgCb

    stmt = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True), User.status.notin_((StudentStatus.LOST, StudentStatus.ENDED)))
    if user.role == Role.SALES:
        stmt = stmt.where(User.sales_id == user.id)
    rows = list(await session.scalars(stmt.order_by(User.full_name).limit(300)))
    teacher_of = {e.student_id: e.teacher for e in await session.scalars(
        select(Enrollment).where(Enrollment.status != "ended", Enrollment.student_id.in_([u.id for u in rows] or [0])))}
    order = {"high": 0, "medium": 1, "low": 2}
    rows = sorted(rows, key=lambda u: (u.id in teacher_of and teacher_of[u.id] is not None,
                                       order.get(u.risk_level, 3), u.full_name))[:40]
    if not rows:
        return await message.answer("O'quvchi yo'q. Yangi o'quvchi: «➕ Yangi lid»")
    icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}
    lines = [f"{icon.get(u.risk_level, '⚪️')} #{u.id} {esc(u.full_name)} — {u.status} · "
             + (f"👩‍🏫 {esc(teacher_of[u.id].full_name)}" if teacher_of.get(u.id) else "⚠️ o'qituvchisiz")
             for u in rows]
    free = [u for u in rows if not teacher_of.get(u.id)]
    kb = None
    if free and people.can_assign(user, False):
        kb = ikb([[(f"👩‍🏫 {u.full_name} → biriktirish", AsgCb(action="pick", student=u.id).pack())]
                  for u in free[:10]])
    await message.answer("👥 <b>O'quvchilar</b>\n" + "\n".join(lines) +
                         "\n\nKarta (o'qituvchi, jadval, to'lov): /s &lt;id&gt;"
                         + ("\n⬇️ O'qituvchisi yo'qlarni shu yerning o'zida biriktiring:" if kb else ""),
                         reply_markup=kb)


@router.message(Command("debtors"), OFFICE)
async def debtors(message: Message, session: AsyncSession, ctx: Ctx) -> None:
    now = utcnow()
    rows = []
    for enr in await session.scalars(select(Enrollment).where(Enrollment.status.in_(("active", "suspended")))):
        od = billing.overdue_days(enr, now)
        if od >= 0 or enr.status == "suspended":
            rows.append(f"#{enr.student_id} {esc(enr.student.full_name)} — {enr.status}, "
                        f"muddat: {fmt_local(enr.next_due_at, ctx.tz, False) if enr.next_due_at else '-'} ({od} kun)")
    await message.answer("💸 <b>Qarzdorlar</b>\n" + "\n".join(rows) if rows else "✅ Qarzdor yo'q")


@router.message(Command("risk"), OFFICE)
async def risk(message: Message, session: AsyncSession) -> None:
    rows = list(await session.scalars(select(User).where(User.role == Role.STUDENT, User.is_active.is_(True), User.risk_level == "high",
                                                         User.status.in_(StudentStatus.RETAINED + (StudentStatus.SUSPENDED,)))))
    await message.answer("🔴 <b>Xavfi yuqori</b>\n" + "\n".join(
        f"#{u.id} {esc(u.full_name)}: {esc('; '.join(u.risk_reasons or []))}" for u in rows)
        if rows else "✅ Xavfi yuqori o'quvchi yo'q")


@router.message(Command("close"), OFFICE)
async def close_ticket(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    arg = (command.args or "").strip()
    ticket = await session.get(Ticket, int(arg)) if arg.isdigit() else None
    if ticket is None:
        return await message.answer("/close <murojaat_id>")
    await student_ops.close_ticket(session, ticket, user)
    await message.answer(f"✅ Murojaat №{ticket.id} yopildi")


# ================================================================ sozlash buyruqlari (administrator)
@router.message(Command("fx"), HasRole(Role.ADMIN, Role.FINANCE, Role.OWNER))
async def fx(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    arg = (command.args or "").replace(",", ".").replace(" ", "")
    try:
        rate = float(arg)
    except ValueError:
        v = await payments.fx_rate(session)
        return await message.answer(f"Joriy kurs: {v or '-'} so'm/$. O'rnatish: /fx 12850")
    await put_setting(session, "fx_usd_uzs", {"rate": rate, "date": f"{utcnow():%d.%m.%Y}", "source": "manual"}, user)
    await audit(session, user, "fx.set", "settings", None, {"rate": rate})
    await message.answer(f"✅ 1$ = {rate:g} so'm")


@router.message(Command("tz"), ADMINS)
async def set_tz(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split()
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    if len(parts) != 2 or not parts[0].isdigit():
        return await message.answer("/tz <user_id> <IANA zona>, masalan /tz 12 America/Chicago")
    try:
        ZoneInfo(parts[1])
    except (ZoneInfoNotFoundError, ValueError):
        return await message.answer("Noto'g'ri zona")
    u = await session.get(User, int(parts[0]))
    if u is None:
        return await message.answer("Topilmadi")
    u.tz = parts[1]
    for enr in await session.scalars(select(Enrollment).where(Enrollment.student_id == u.id, Enrollment.status != "ended")):
        enr.tz = parts[1]
    await audit(session, user, "user.tz", "user", u.id, {"tz": parts[1]})
    await message.answer(f"✅ {esc(u.full_name)}: {parts[1]}. Jadvalni qayta saqlang: /schedule")


@router.message(Command("zoom"), ADMINS)
async def set_zoom(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split()
    if len(parts) < 2 or not parts[0].isdigit():
        return await message.answer("/zoom <teacher_id> <havola> [meeting_id]")
    tch = await session.get(User, int(parts[0]))
    if tch is None or tch.role != Role.TEACHER:
        return await message.answer("O'qituvchi topilmadi")
    tch.zoom_link = parts[1][:300]
    import re

    mid = parts[2] if len(parts) > 2 else (re.search(r"/j/(\d+)", parts[1]) or [None, None])[1]
    tch.zoom_meeting_id = str(mid).replace(" ", "") if mid else None
    await message.answer(f"✅ {esc(tch.full_name)}: Zoom saqlandi (meeting id: {tch.zoom_meeting_id or '-'})")


@router.message(Command("export"), HasRole(Role.OWNER))  # bazani yuklab olish — faqat Axmadali
async def export(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    period = (command.args or "").strip() or month_key(utcnow(), ctx.tz)
    data = await reports.export_xlsx(session, ctx, period, finance=user.role in Role.FINANCE_VIEWERS)
    await message.answer_document(BufferedInputFile(data, filename=f"lisan_{period}.xlsx"),
                                  caption=f"📤 {period} (Google Sheets ga import qilish mumkin)")


# ================================================================ kassa (hamma xodimlar)
@router.message(StateFilter(None), F.text == B["coins"], STAFF)
async def my_coins(message: Message, session: AsyncSession, ctx: Ctx, user: User) -> None:
    await message.answer(await reports.coins_text(session, ctx, user))


@router.message(Command("coins"), STAFF)
async def coins_cmd(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    await message.answer(await reports.coins_text(session, ctx, user, (command.args or "").strip() or None))

