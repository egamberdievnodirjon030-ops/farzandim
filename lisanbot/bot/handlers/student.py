"""O'quvchi interfeysi (15-bo'lim): jadval, to'lov, ko'chirish, feedback, natija, yozishma, yordam, freeze."""
from __future__ import annotations

from lisanbot.textutil import esc

from datetime import timedelta

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.pricing import money
from ...domain.timeutil import fmt_local, utcnow
from ...i18n import all_variants, t
from ...models import Feedback, Lesson, Payment, Role, StudentStatus, User
from ...services import billing, lessons, payments, student_ops
from ...services.core import Ctx, get_policy
from ..keyboards import FbCb, LessonCb, PayCb, ikb, lang_kb
from ..middlewares import HasRole

router = Router(name="student")
router.message.filter(HasRole(Role.STUDENT))
router.callback_query.filter(HasRole(Role.STUDENT))


class St(StatesGroup):
    relay = State()
    help = State()
    resched_wish = State()
    freeze_days = State()
    freeze_reason = State()
    fb_comment = State()


def is_btn(key: str):
    return F.text.in_(all_variants(key))


async def _upcoming(session: AsyncSession, user: User, limit: int = 10) -> list[Lesson]:
    return list(await session.scalars(
        select(Lesson).where(Lesson.student_id == user.id, Lesson.status == "scheduled", Lesson.starts_at > utcnow())
        .order_by(Lesson.starts_at).limit(limit)))


# ------------------------------------------------------------------ jadval
@router.message(StateFilter(None), is_btn("m_schedule"))
async def schedule(message: Message, session: AsyncSession, user: User) -> None:
    rows = await _upcoming(session, user)
    if not rows:
        return await message.answer(t("no_lessons", user.lang))
    now = utcnow()
    lines = [t("upcoming", user.lang)]
    for les in rows:
        tag = f" ({t('trial_label', user.lang)})" if les.kind == "trial" else ""
        link = ""
        if les.starts_at - now < timedelta(hours=2) and les.teacher.zoom_link:
            link = f' — <a href="{esc(les.teacher.zoom_link)}">{t("join", user.lang)}</a>'
        lines.append(f"• {fmt_local(les.starts_at, user.tz)}{tag}{link}")
    await message.answer("\n".join(lines), disable_web_page_preview=True)


# ------------------------------------------------------------------ to'lov
@router.message(StateFilter(None), is_btn("m_payment"))
async def payment_menu(message: Message, session: AsyncSession, ctx: Ctx, user: User) -> None:
    enr = await payments.current_enrollment(session, user.id)
    if enr is None:
        return await message.answer(t("no_enrollment", user.lang))
    rest = await session.scalar(select(Payment).where(Payment.student_id == user.id, Payment.installment_no == 2,
                                                      Payment.status.in_(("created", "pending"))))
    if rest:
        return await message.answer(f"💳 {money(rest.amount_cents)} (2/2)", reply_markup=_methods_kb(ctx, user, f"r{rest.id}"))
    bal = await billing.balance(session, enr.id)
    due = fmt_local(enr.next_due_at, user.tz) if enr.next_due_at else "—"
    kb = ikb([[(f"{m}", PayCb(action="m", v=str(m)).pack()) for m in (1, 2, 3)],
              [("🧾", PayCb(action="mine").pack())]])
    await message.answer(t("pay_info", user.lang, course=enr.course.name, days=enr.days_per_week, balance=max(bal, 0),
                           due=due) + "\n\n" + t("pay_months", user.lang), reply_markup=kb)


def _methods_kb(ctx: Ctx, user: User, months_or_rest: str):
    rows = []
    if ctx.config.stripe_enabled:
        rows.append([(t("pay_card", user.lang), PayCb(action="meth", v=f"stripe-{months_or_rest}").pack())])
    rows.append([(t("pay_zelle", user.lang), PayCb(action="meth", v=f"zelle-{months_or_rest}").pack())])
    rows.append([(t("pay_uzs", user.lang), PayCb(action="meth", v=f"uzs-{months_or_rest}").pack())])
    return ikb(rows)


@router.callback_query(PayCb.filter(F.action == "m"))
async def pay_months(cb: CallbackQuery, callback_data: PayCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    enr = await payments.current_enrollment(session, user.id)
    if enr is None:
        return await cb.answer(t("no_enrollment", user.lang), show_alert=True)
    months = int(callback_data.v)
    q = await payments.quote_for(session, user, enr, months)
    await cb.answer()
    await cb.message.answer(
        t("pay_quote", user.lang, months=months, lessons=q.lessons, list=money(q.list_cents), pct=q.discount.pct,
          kind=t(f"disc_{q.discount.kind}", user.lang), total=money(q.total_cents)),
        reply_markup=_methods_kb(ctx, user, str(months)))


@router.callback_query(PayCb.filter(F.action == "meth"))
async def pay_method(cb: CallbackQuery, callback_data: PayCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    method, target = callback_data.v.split("-", 1)
    enr = await payments.current_enrollment(session, user.id)
    if enr is None:
        return await cb.answer(t("no_enrollment", user.lang), show_alert=True)
    policy = await get_policy(session)
    try:
        if target.startswith("r"):
            p = await session.get(Payment, int(target[1:]))
            if p is None or p.student_id != user.id or p.status not in ("created", "pending"):
                return await cb.answer("—", show_alert=True)
            await payments.set_method(session, ctx, p, method, user, enr)
            p.status = "created"
        else:
            p = await payments.create_payment(session, ctx, user, enr, int(target), method, user)
    except ValueError as e:
        return await cb.answer(str(e)[:190], show_alert=True)
    await cb.answer()
    if method == "stripe":
        await cb.message.answer(t("pay_link", user.lang, until=fmt_local(p.expires_at, user.tz), url=p.stripe_url))
    else:
        details = policy.zelle_details if method == "zelle" else policy.uzs_details
        amount = money(p.amount_cents) if method == "zelle" else f"{p.amount_uzs:,} so'm ({money(p.amount_cents)})"
        await cb.message.answer(t("pay_manual", user.lang, details=esc(details), amount=amount))


@router.message(StateFilter(None), F.photo | F.document)
async def proof(message: Message, session: AsyncSession, ctx: Ctx, user: User) -> None:
    p = await session.scalar(select(Payment).where(Payment.student_id == user.id, Payment.status == "created",
                                                   Payment.method.in_(("zelle", "uzs")))
                             .order_by(Payment.id.desc()))
    if p is None:
        return await message.answer(t("text_only", user.lang))
    if p.expires_at and p.expires_at < utcnow():
        p.status = "expired"
        return await message.answer(t("pay_expired", user.lang))
    file_id = message.photo[-1].file_id if message.photo else message.document.file_id
    await payments.attach_proof(session, ctx, p, file_id)
    await message.answer(t("pay_proof_ok", user.lang))


@router.callback_query(PayCb.filter(F.action == "mine"))
async def pay_history(cb: CallbackQuery, session: AsyncSession, user: User) -> None:
    rows = list(await session.scalars(select(Payment).where(Payment.student_id == user.id, Payment.status == "confirmed")
                                      .order_by(Payment.id.desc()).limit(12)))
    await cb.answer()
    if not rows:
        return await cb.message.answer("—")
    await cb.message.answer("\n".join(f"№{p.id} · {fmt_local(p.confirmed_at, user.tz, False)} · {money(p.amount_cents)}"
                                      f" · {p.lessons}" for p in rows))


# ------------------------------------------------------------------ ko'chirish
@router.message(StateFilter(None), is_btn("m_reschedule"))
async def resched_menu(message: Message, session: AsyncSession, user: User) -> None:
    rows = await _upcoming(session, user, 6)
    if not rows:
        return await message.answer(t("no_lessons", user.lang))
    await message.answer(t("resched_pick", user.lang), reply_markup=ikb(
        [[(fmt_local(les.starts_at, user.tz, False), LessonCb(action="resched", id=les.id).pack())] for les in rows]))


@router.callback_query(LessonCb.filter(F.action == "resched"))
async def resched_pick(cb: CallbackQuery, callback_data: LessonCb, session: AsyncSession, user: User,
                       state: FSMContext) -> None:
    les = await session.get(Lesson, callback_data.id)
    if les is None or les.student_id != user.id:
        return await cb.answer()
    chk = await lessons.student_reschedule_check(session, les)
    await cb.answer()
    policy = await get_policy(session)
    if chk.reason == "too_late":
        return await cb.message.answer(t("resched_too_late", user.lang, hours=policy.student_reschedule_min_hours),
                                       reply_markup=ikb([[(t("skip_anyway", user.lang),
                                                           LessonCb(action="skip", id=les.id).pack())]]))
    if chk.reason == "limit":
        return await cb.message.answer(t("resched_limit", user.lang, n=policy.student_reschedules_per_package))
    if not chk.ok:
        return await cb.message.answer(t("no_lessons", user.lang))
    await state.set_state(St.resched_wish)
    await state.update_data(lesson_id=les.id)
    await cb.message.answer(t("resched_wish", user.lang))


@router.message(St.resched_wish, F.text)
async def resched_wish(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    les = await session.get(Lesson, data.get("lesson_id"))
    if les is None:
        return
    chk = await lessons.student_reschedule_check(session, les)
    if not chk.ok:
        return await message.answer(t("resched_limit", user.lang, n=(await get_policy(session)).student_reschedules_per_package))
    await lessons.request_reschedule(session, ctx, les, user, "student", message.text)
    await message.answer(t("resched_ok", user.lang))


@router.callback_query(LessonCb.filter(F.action == "skip"))
async def skip(cb: CallbackQuery, callback_data: LessonCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    les = await session.get(Lesson, callback_data.id)
    if les is None or les.student_id != user.id:
        return await cb.answer()
    res = await lessons.student_skip(session, ctx, les)
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    if res == "ok":
        await cb.message.answer(t("skip_done", user.lang))


@router.callback_query(LessonCb.filter(F.action == "absent"))
async def teacher_absent(cb: CallbackQuery, callback_data: LessonCb, session: AsyncSession, ctx: Ctx, user: User) -> None:
    les = await session.get(Lesson, callback_data.id)
    if les is None or les.student_id != user.id:
        return await cb.answer()
    res = await lessons.report_teacher_absent(session, ctx, les)
    if res == "too_early":
        return await cb.answer(t("too_early", user.lang, min=(await get_policy(session)).teacher_no_show_after_min),
                               show_alert=True)
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    if res == "ok":
        await cb.message.answer(t("teacher_absent_sent", user.lang))


# ------------------------------------------------------------------ feedback
@router.callback_query(FbCb.filter())
async def feedback(cb: CallbackQuery, callback_data: FbCb, session: AsyncSession, ctx: Ctx, user: User,
                   state: FSMContext) -> None:
    les = await session.get(Lesson, callback_data.lesson_id)
    if les is None or les.student_id != user.id or not 1 <= callback_data.score <= 5:
        return await cb.answer()
    fb = await student_ops.save_feedback(session, ctx, user, les, callback_data.score)
    await cb.answer("⭐️" * callback_data.score)
    await cb.message.edit_reply_markup(reply_markup=None)
    if fb and callback_data.score <= 4:
        await state.set_state(St.fb_comment)
        await state.update_data(fb_id=fb.id)
        return await cb.message.answer(t("fb_comment", user.lang))
    await cb.message.answer(t("fb_thanks", user.lang))


@router.message(St.fb_comment, F.text)
async def feedback_comment(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    fb = await session.get(Feedback, data.get("fb_id"))
    if fb and message.text != "/skip":
        fb.comment = message.text[:1000]
        await student_ops.inspect_text(session, ctx, user, message.text, "feedback")
    await message.answer(t("fb_thanks", user.lang))


# ------------------------------------------------------------------ natija
@router.message(StateFilter(None), is_btn("m_results"))
async def results(message: Message, session: AsyncSession, user: User) -> None:
    done = await lessons.lessons_done_count(session, user.id)
    enr = await payments.current_enrollment(session, user.id)
    bal = await billing.balance(session, enr.id) if enr else 0
    ba = t("before_after_soon", user.lang, n=12 - done) if done < 12 else t("before_after_ready", user.lang)
    await message.answer(t("results", user.lang, level=esc(user.level or "—"), done=done, balance=max(bal, 0),
                           before_after=ba))


# ------------------------------------------------------------------ o'qituvchiga yozish
@router.message(StateFilter(None), is_btn("m_teacher"))
async def relay_start(message: Message, user: User, state: FSMContext) -> None:
    await state.set_state(St.relay)
    await message.answer(t("relay_prompt", user.lang))


@router.message(St.relay, F.text, ~F.text.startswith("/"))
async def relay_send(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    await state.clear()
    ok, masked = await student_ops.relay_to_teacher(session, ctx, user, message.text)
    await message.answer(t("relay_sent", user.lang) if ok else t("no_enrollment", user.lang))
    if masked:
        await message.answer(t("relay_masked", user.lang))


@router.message(St.relay)
async def relay_non_text(message: Message, user: User) -> None:
    await message.answer(t("text_only", user.lang))


# ------------------------------------------------------------------ yordam
@router.message(StateFilter(None), is_btn("m_help"))
async def help_start(message: Message, user: User, state: FSMContext) -> None:
    await state.set_state(St.help)
    await message.answer(t("help_prompt", user.lang))


@router.message(St.help, F.text, ~F.text.startswith("/"))
async def help_send(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    await state.clear()
    from ..keyboards import app_kb

    # botga yozilgan matn — yordam murojaati (xodimlar ilovada javob beradi); boshqa amallar ilovada
    ticket = await student_ops.open_or_append_ticket(session, ctx, user, message.text)
    policy = await get_policy(session)
    await message.answer(t("help_opened", user.lang, id=ticket.id, sla=policy.sla_minutes.get("B", 15)),
                         reply_markup=app_kb(user.lang))


# ------------------------------------------------------------------ freeze
@router.message(StateFilter(None), is_btn("m_freeze"))
async def freeze_start(message: Message, session: AsyncSession, user: User, state: FSMContext) -> None:
    enr = await payments.current_enrollment(session, user.id)
    if enr is None or enr.status != "active":
        return await message.answer(t("no_enrollment", user.lang))
    await state.set_state(St.freeze_days)
    await message.answer(t("freeze_days", user.lang, max=(await get_policy(session)).freeze_max_days))


@router.message(St.freeze_days, F.text)
async def freeze_days(message: Message, user: User, state: FSMContext) -> None:
    if not message.text.strip().isdigit():
        return await message.answer(t("invalid_number", user.lang))
    await state.update_data(days=int(message.text.strip()))
    await state.set_state(St.freeze_reason)
    await message.answer(t("freeze_reason", user.lang))


@router.message(St.freeze_reason, F.text)
async def freeze_reason(message: Message, session: AsyncSession, ctx: Ctx, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    enr = await payments.current_enrollment(session, user.id)
    if enr is None:
        return await message.answer(t("no_enrollment", user.lang))
    fz, why = await student_ops.request_freeze(session, ctx, user, enr, data["days"], message.text)
    await message.answer(t("freeze_requested", user.lang) if fz else t("freeze_denied", user.lang, reason=why))


# ------------------------------------------------------------------ til
@router.message(StateFilter(None), is_btn("m_lang"))
async def lang(message: Message, user: User) -> None:
    await message.answer(t("choose_lang", user.lang), reply_markup=lang_kb())


# ------------------------------------------------------------------ erkin matn -> yordam
@router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def free_text(message: Message, session: AsyncSession, ctx: Ctx, user: User) -> None:
    if message.chat.type != "private":
        return
    from ...services.crm_inbox import bot_chat_reply
    from ..keyboards import app_kb

    if user.status in (*StudentStatus.PIPELINE, StudentStatus.LOST) and \
            await bot_chat_reply(session, ctx, user, message.text, message.message_id):
        return await message.answer(t("relay_sent", user.lang))  # menejer bilan suhbat — lid kartasiga
    # botga yozilgan matn — yordam murojaati (xodimlar ilovada javob beradi); boshqa amallar ilovada
    ticket = await student_ops.open_or_append_ticket(session, ctx, user, message.text)
    policy = await get_policy(session)
    await message.answer(t("help_opened", user.lang, id=ticket.id, sla=policy.sla_minutes.get("B", 15)),
                         reply_markup=app_kb(user.lang))


@router.message(Command("skip"))
async def skip_cmd(message: Message, state: FSMContext, user: User) -> None:
    await state.clear()
    await message.answer(t("fb_thanks", user.lang))
