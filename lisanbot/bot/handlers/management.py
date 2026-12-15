"""Moliya (Umida), egasi (Axmadali) va dasturchi (Nodir) buyruqlari."""
from __future__ import annotations

from lisanbot.textutil import esc

import json
from dataclasses import fields

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.policy import POLICY_DESCRIPTIONS, Policy
from ...domain.pricing import money
from ...domain.timeutil import month_key, parse_shifts, utcnow, work_date
from ...models import Course, Enrollment, JobRun, Outbox, Payout, Role, User
from ...services import coins, payments, people, reports
from ...services.core import Ctx, audit, get_policy, notify, put_setting, set_policy_value
from ..keyboards import STAFF_BUTTONS, AdmCb, ikb
from ..middlewares import HasRole

router = Router(name="management")
B = STAFF_BUTTONS
FIN = HasRole(Role.FINANCE, Role.OWNER)
OWNER = HasRole(Role.OWNER)
TOP = HasRole(Role.OWNER, Role.DEVELOPER)


class M(StatesGroup):
    inv_name = State()
    inv_shift = State()


def _period(arg: str | None, ctx: Ctx) -> str:
    arg = (arg or "").strip()
    return arg if len(arg) == 7 and arg[4] == "-" else month_key(utcnow(), ctx.tz)


# ================================================================ moliya
@router.message(StateFilter(None), F.text == B["finance"], FIN)
@router.message(Command("finance"), FIN)
async def finance(message: Message, session: AsyncSession, ctx: Ctx, command: CommandObject | None = None) -> None:
    period = _period(command.args if command else None, ctx)
    await message.answer(await reports.finance_dashboard(session, ctx, period))


@router.message(StateFilter(None), F.text == B["payroll"], FIN)
@router.message(Command("payroll"), FIN)
async def payroll(message: Message, session: AsyncSession, ctx: Ctx, user: User,
                  command: CommandObject | None = None) -> None:
    period = _period(command.args if command else None, ctx) if command and command.args else \
        reports.prev_period(month_key(utcnow(), ctx.tz))
    text = await reports.payroll_text(session, ctx, period)
    pid = int(period.replace("-", ""))
    kb = None
    if user.role == Role.FINANCE:
        kb = ikb([[("✅ Hammasini tasdiqlash", AdmCb(action="po_ok", id=pid).pack())],
                  [("💸 To'landi deb belgilash", AdmCb(action="po_paid", id=pid).pack())]])
    await message.answer(text + f"\n\nQayta hisoblash: /payroll_close {period}", reply_markup=kb)


@router.message(Command("payroll_close"), FIN)
async def payroll_close(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    period = _period(command.args, ctx)
    rows = await reports.close_period(session, ctx, period, user)
    await message.answer(f"✅ {period}: {len(rows)} ta qoralama.\n\n" + await reports.payroll_text(session, ctx, period))


@router.callback_query(AdmCb.filter(F.action.in_({"po_ok", "po_paid"})), HasRole(Role.FINANCE))
async def payroll_decide(cb: CallbackQuery, callback_data: AdmCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    s = str(callback_data.id)
    period = f"{s[:4]}-{s[4:]}"
    rows = list(await session.scalars(select(Payout).where(Payout.period == period)))
    n = 0
    for po in rows:
        if callback_data.action == "po_ok" and po.status == "draft":
            po.status, po.approved_by_id, po.approved_at = "approved", user.id, utcnow()
            n += 1
        elif callback_data.action == "po_paid" and po.status == "approved":
            po.status, po.paid_at = "paid", utcnow()
            await notify(session, po.user, f"💸 {period} oyligi to'landi: {money(po.amount_cents)}")
            n += 1
    await audit(session, user, f"payroll.{callback_data.action}", "payout", None, {"period": period, "n": n})
    await cb.answer(f"✅ {n} ta")
    await cb.message.answer(await reports.payroll_text(session, ctx, period))


@router.message(Command("assign"), HasRole(Role.OWNER, Role.FINANCE, Role.ADMIN))
async def assign_teacher(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    """O'qituvchi biriktirish/almashtirish. Oson yo'li: /s <o'quvchi> → «O'qituvchiga biriktirish» tugmasi."""
    parts = (command.args or "").split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return await message.answer("/assign &lt;o'quvchi_id&gt; &lt;o'qituvchi_id&gt;\n"
                                    "Osonroq: «👥 O'quvchilar» yoki /s &lt;ism&gt; → «👩‍🏫 O'qituvchiga biriktirish»")
    first = await session.get(User, int(parts[0]))
    if first is not None and first.role != Role.STUDENT:  # eski tartib: /assign <enrollment_id> <teacher_id>
        enr = await session.get(Enrollment, int(parts[0]))
        first = enr.student if enr else None
    teacher = await session.get(User, int(parts[1]))
    if first is None or teacher is None:
        return await message.answer("Topilmadi")
    try:
        enr, moved = await people.assign_teacher(session, ctx, first, teacher, user, days=3)
    except ValueError as e:
        return await message.answer(f"❌ {esc(str(e))}")
    await message.answer(f"✅ {esc(first.full_name)} → {esc(teacher.full_name)} "
                         f"(stavka ${enr.teacher_rate_cents / 100:g}{f', {moved} ta dars o‘tkazildi' if moved else ''})"
                         + ("" if enr.schedule else f"\nJadval: /schedule {enr.id}"))


@router.message(StateFilter(None), F.text == B["report"], HasRole(Role.OWNER, Role.FINANCE, Role.DEVELOPER))
async def report_now(message: Message, session: AsyncSession, ctx: Ctx) -> None:
    policy = await get_policy(session)
    wd = work_date(utcnow(), ctx.tz, int(policy.report_time.split(":")[0]))
    await message.answer(await reports.daily_report(session, ctx, wd))


@router.message(StateFilter(None), F.text == B["marketing"], HasRole(Role.MARKETING, Role.OWNER, Role.FINANCE))
@router.message(Command("marketing"), HasRole(Role.MARKETING, Role.OWNER, Role.FINANCE, Role.DEVELOPER))
async def marketing_now(message: Message, session: AsyncSession, ctx: Ctx) -> None:
    from ...services import leadfeed

    await message.answer(await leadfeed.digest(session, ctx))


# ================================================================ egasi: siyosat va narxlar
@router.message(StateFilter(None), F.text == B["settings"], TOP)
@router.message(Command("settings"), TOP)
async def settings(message: Message, session: AsyncSession) -> None:
    p = (await get_policy(session)).to_dict()
    lines = ["⚙️ <b>Siyosatlar</b> (o'zgartirish: /set kalit qiymat)"]
    for k, v in p.items():
        if isinstance(v, (list, dict)) and len(json.dumps(v)) > 120:
            v = json.dumps(v, ensure_ascii=False)[:117] + "…"
        desc = POLICY_DESCRIPTIONS.get(k)
        lines.append(f"<code>{k}</code> = {esc(str(v))}" + (f"  — {desc}" if desc else ""))
    text = "\n".join(lines)
    for i in range(0, len(text), 3800):
        await message.answer(text[i:i + 3800])


@router.message(Command("set"), OWNER)
async def set_value(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split(maxsplit=1)
    names = {f.name: f for f in fields(Policy)}
    if len(parts) != 2 or parts[0] not in names:
        return await message.answer("/set <kalit> <qiymat>. Kalitlar: /settings")
    key, raw = parts
    default = getattr(Policy(), key)
    try:
        value = json.loads(raw) if not isinstance(default, str) else raw
    except json.JSONDecodeError:
        return await message.answer("Qiymat JSON bo'lishi kerak (raqam, [ro'yxat], {lug'at})")
    if type(default) is not type(value) and not (isinstance(default, (int, float)) and isinstance(value, (int, float))):
        return await message.answer(f"Tur mos emas: {type(default).__name__} kutilgan")
    await set_policy_value(session, key, value, user)
    await message.answer(f"✅ {key} = {esc(str(value))}")


@router.message(Command("price"), OWNER)
async def price(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split()
    courses = list(await session.scalars(select(Course).order_by(Course.id)))
    if len(parts) != 2:
        return await message.answer("Kurslar:\n" + "\n".join(f"<code>{c.code}</code> {c.name}: {money(c.price_cents)}"
                                                           for c in courses) + "\n\n/price <kod> <$>")
    c = next((c for c in courses if c.code == parts[0]), None)
    if c is None:
        return await message.answer("Kurs topilmadi")
    old = c.price_cents
    c.price_cents = round(float(parts[1]) * 100)
    await audit(session, user, "course.price", "course", c.id, {"old": old, "new": c.price_cents})
    await message.answer(f"✅ {c.name}: {money(c.price_cents)} / dars")


@router.message(Command("discount"), OWNER)
async def discount(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    parts = (command.args or "").split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return await message.answer("/discount <o'quvchi_id> <foiz>")
    st = await session.get(User, int(parts[0]))
    if st is None or st.role != Role.STUDENT:
        return await message.answer("Topilmadi")
    st.personal_discount_pct = min(int(parts[1]), (await get_policy(session)).max_discount_pct)
    await audit(session, user, "student.discount", "user", st.id, {"pct": st.personal_discount_pct})
    await message.answer(f"✅ {esc(st.full_name)}: shaxsiy chegirma {st.personal_discount_pct}% "
                         f"(boshqa chegirmalar bilan qo'shilmaydi — eng kattasi olinadi)")


@router.message(Command("result"), HasRole(Role.OWNER, Role.FINANCE))
async def result_bonus(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    parts = (command.args or "").split()
    if len(parts) < 2 or not all(p.isdigit() for p in parts[:2]):
        return await message.answer("/result <teacher_id> <student_id> [izoh] — fuqarolik/sertifikat natijasi")
    tch = await session.get(User, int(parts[0]))
    policy = await get_policy(session)
    e = await coins.add_coin(session, ctx, tch, policy.result_bonus_cents, "result", f"result:{parts[1]}",
                             status="confirmed", note=" ".join(parts[2:]) or None)
    await message.answer("✅ Natija bonusi yozildi" if e else "Bu o'quvchi uchun bonus allaqachon yozilgan")


@router.message(Command("target"), OWNER)
async def sales_target(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    parts = (command.args or "").split()
    if len(parts) < 2 or not parts[0].isdigit():
        return await message.answer("/target <sales_id> <coin> [YYYY-MM] — masalan 20 o'quvchi = 100 coin")
    period = _period(parts[2] if len(parts) > 2 else None, ctx)
    await put_setting(session, f"sales_target:{parts[0]}:{period}", int(float(parts[1]) * 100), user)
    await message.answer(f"✅ Maqsad {period}: {parts[1]} coin")


@router.message(Command("installment"), OWNER)
async def installment(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    parts = (command.args or "").split()
    if len(parts) < 3 or not parts[0].isdigit():
        return await message.answer("/installment <o'quvchi_id> <oy> <1-qism $> [stripe|zelle|uzs] [14]")
    st = await session.get(User, int(parts[0]))
    enr = await payments.current_enrollment(session, st.id) if st else None
    if enr is None:
        return await message.answer("Avval /pay bilan yozilish yarating")
    method = parts[3] if len(parts) > 3 else "zelle"
    try:
        p1, p2 = await payments.create_installments(session, ctx, st, enr, int(parts[1]), round(float(parts[2]) * 100),
                                                    method, user, close_days=int(parts[4]) if len(parts) > 4 else None)
    except (ValueError, PermissionError) as e:
        return await message.answer(f"❌ {esc(str(e))}")
    link = f"\nStripe: {p1.stripe_url}" if p1.stripe_url else ""
    await notify(session, st, f"💳 1/2: {money(p1.amount_cents)} · 2/2: {money(p2.amount_cents)} "
                              f"({p2.installment_due:%d.%m} gacha){link}")
    await message.answer(f"✅ Bo'lib to'lash: #{p1.id} {money(p1.amount_cents)} ({p1.lessons} dars) + "
                         f"#{p2.id} {money(p2.amount_cents)} ({p2.lessons} dars), qoldiq {p2.installment_due:%d.%m} gacha")


# ================================================================ xodimlar
INVITE_ROLES = [(Role.TEACHER, "O'qituvchi"), (Role.ADMIN, "Administrator"), (Role.SALES, "Sotuv menejeri"),
                (Role.FINANCE, "Asosiy menejer (moliya)"), (Role.OWNER, "Egasi"), (Role.DEVELOPER, "Dasturchi"),
                (Role.MARKETING, "Targetolog"), (Role.EXPERT, "Kurs eksperti")]  # yangi rol oxirida: eski tugmalardagi tartib raqami o'zgarmaydi


@router.message(StateFilter(None), F.text == B["staff"], TOP)
@router.message(Command("staff"), TOP)
async def staff(message: Message, session: AsyncSession) -> None:
    rows = list(await session.scalars(select(User).where(User.role != Role.STUDENT).order_by(User.role, User.full_name)))
    lines = ["👤 <b>Xodimlar</b>"] + [
        f"#{u.id} {esc(u.full_name)} — {u.role}{' · ' + u.shift if u.shift else ''}"
        f"{'' if u.tg_id else ' (botga kirmagan)'}{'' if u.is_active else ' ⛔️'}" for u in rows]
    lines.append("\n/invite — qo'shish · /reinvite ID — yangi havola · /unlink ID — botdan uzish\n"
                 "/deactivate ID — o'chirish · /activate ID — qayta yoqish · /shift ID 16:00-23:00\n"
                 "💻 Hammasi kompyuter panelida ham: /panel → Xodimlar")
    await message.answer("\n".join(lines))


@router.message(Command("invite"), TOP)
async def invite(message: Message) -> None:
    await message.answer("Rol:", reply_markup=ikb([[(label, AdmCb(action="inv", id=i).pack())]
                                                   for i, (_, label) in enumerate(INVITE_ROLES)]))


@router.callback_query(AdmCb.filter(F.action == "inv"), TOP)
async def invite_role(cb: CallbackQuery, callback_data: AdmCb, state: FSMContext, user: User) -> None:
    role = INVITE_ROLES[callback_data.id][0]
    if role in (Role.OWNER, Role.DEVELOPER) and user.role != Role.OWNER:
        return await cb.answer("Faqat egasi", show_alert=True)
    await state.set_state(M.inv_name)
    await state.update_data(role=role)
    await cb.answer()
    await cb.message.answer("FIO:")


@router.message(M.inv_name, F.text)
async def invite_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await state.set_state(M.inv_shift)
    await message.answer("Smena (Toshkent vaqti), masalan «16:00-23:00» yoki «04:00-10:00», bir nechta: "
                         "«16:00-23:00,04:00-10:00». Yo'q bo'lsa «-».")


@router.message(M.inv_shift, F.text)
async def invite_shift(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    shift = None if message.text.strip() in ("-", "") else message.text.strip()
    try:
        parse_shifts(shift)
    except (ValueError, IndexError):
        return await message.answer("Format: 16:00-23:00")
    await state.clear()
    person, inv = await people.create_person(session, data["role"], data["name"], user, shift=shift, tz=ctx.tz)
    tip = "\nZoom: /zoom {id} <havola> <meeting_id>".format(id=person.id) if person.role == Role.TEACHER else ""
    await message.answer(f"✅ #{person.id} {esc(person.full_name)} ({person.role}).\n"
                         f"Shaxsiy havola (14 kun, bir marta):\n{people.invite_link(ctx, inv)}{tip}")


@router.message(Command("reinvite"), TOP)
async def reinvite(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User) -> None:
    arg = (command.args or "").strip()
    person = await session.get(User, int(arg)) if arg.isdigit() else None
    if person is None:
        return await message.answer("/reinvite <user_id>")
    if not people.student_can_join(person) and person.role == Role.STUDENT:
        return await message.answer(f"❌ {people.JOIN_RULE}. Avval: /agree {person.id}")
    person.tg_id = None  # eski akkaunt bog'lanishi bekor (telefon yo'qolsa)
    inv = await people.new_invite(session, person, user)
    await message.answer(f"🔗 {people.invite_link(ctx, inv)}")


@router.message(Command("deactivate"), OWNER)
async def deactivate(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    arg = (command.args or "").strip()
    person = await session.get(User, int(arg)) if arg.isdigit() else None
    if person is None or person.id == user.id:
        return await message.answer("/deactivate <user_id>")
    person.is_active = False
    await audit(session, user, "user.deactivate", "user", person.id)
    await message.answer(f"⛔️ {esc(person.full_name)} o'chirildi")


@router.message(Command("activate"), OWNER)
async def activate(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    arg = (command.args or "").strip()
    person = await session.get(User, int(arg)) if arg.isdigit() else None
    if person is None:
        return await message.answer("/activate &lt;user_id&gt; — o'chirilgan odamni qayta yoqish")
    person.is_active = True
    await audit(session, user, "user.activate", "user", person.id)
    await message.answer(f"✅ {esc(person.full_name)} qayta faol")


@router.message(Command("unlink"), HasRole(Role.OWNER, Role.DEVELOPER, Role.ADMIN))
async def unlink(message: Message, command: CommandObject, session: AsyncSession, user: User) -> None:
    """Botdan uzish: Telegram akkaunt bog'lanishi bekor, yangi havola berilmaguncha kira olmaydi."""
    arg = (command.args or "").strip()
    person = await session.get(User, int(arg)) if arg.isdigit() else None
    if person is None or person.role == Role.OWNER or person.id == user.id:
        return await message.answer("/unlink &lt;user_id&gt; — botdan uzish (qayta ulash: /reinvite)")
    if user.role == Role.ADMIN and person.role not in (Role.STUDENT, Role.TEACHER):
        return await message.answer("Administrator faqat o'quvchi va o'qituvchini uza oladi")
    person.tg_id = None
    await audit(session, user, "user.unlink", "user", person.id)
    await message.answer(f"🔌 {esc(person.full_name)} botdan uzildi. Qayta ulash: /reinvite {person.id}")


@router.message(Command("shift"), HasRole(Role.OWNER, Role.FINANCE, Role.DEVELOPER))
async def set_shift(message: Message, command: CommandObject, session: AsyncSession) -> None:
    parts = (command.args or "").split(maxsplit=1)
    person = await session.get(User, int(parts[0])) if parts and parts[0].isdigit() else None
    if person is None or len(parts) != 2:
        return await message.answer("/shift <user_id> 16:00-23:00[,04:00-10:00] | any")
    try:
        parse_shifts(parts[1])
    except (ValueError, IndexError):
        return await message.answer("Format: 16:00-23:00")
    person.shift = None if parts[1].strip().lower() == "any" else parts[1].strip()
    await message.answer(f"✅ {esc(person.full_name)}: {person.shift or '24/7'}")


# ================================================================ dasturchi
@router.message(Command("health"), TOP)
async def health(message: Message, session: AsyncSession, ctx: Ctx) -> None:
    backlog = await session.scalar(select(func.count(Outbox.id)).where(Outbox.sent_at.is_(None),
                                                                       Outbox.send_after <= utcnow()))
    failed = await session.scalar(select(func.count(Outbox.id)).where(Outbox.last_error.is_not(None)))
    jobs = list(await session.scalars(select(JobRun).order_by(JobRun.id.desc()).limit(6)))
    flags = {"Stripe": ctx.config.stripe_enabled, "Zoom": ctx.config.zoom_enabled, "AI": ctx.config.ai_enabled,
             "Heartbeat": bool(ctx.config.healthcheck_url), "Ish guruhi": bool(ctx.config.work_group_chat_id)}
    await message.answer(
        "🩺 <b>Holat</b>\nBaza: ✅\n"
        f"Navbatdagi xabarlar: {backlog} · xatoli: {failed}\n"
        + " · ".join(f"{k}: {'✅' if v else '—'}" for k, v in flags.items()) +
        "\nOxirgi kunlik ishlar:\n" + "\n".join(f"• {j.name} {j.key} ({j.ran_at:%d.%m %H:%M} UTC)" for j in jobs))

