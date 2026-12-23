from __future__ import annotations

from lisanbot.textutil import esc


from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.timeutil import utcnow
from ...i18n import LANGS, t
from ...models import Role, Ticket, User
from ...services import crm_inbox, people, student_ops
from ...services.core import REAL_ACTOR, Ctx, get_policy
from ..keyboards import LangCb, LoginCb, contact_kb, ikb, lang_kb, staff_menu, student_menu, webapp_kb

router = Router(name="common")

HELP = {
    Role.TEACHER: "📅 Bugungi darslar — dars tugmalari (Boshlandi / Tugadi / O'quvchi kelmadi)\n"
                  "💰 Kassam — coinlar\n/level &lt;o'quvchi_id&gt; &lt;daraja&gt; — darajani yozish\n"
                  "O'quvchiga yozish: darslar ro'yxatidagi ✉️ tugmasi. Javob — Reply.",
    Role.SALES: "➕ Yangi lid · 🧲 Lidlar · /trial &lt;id&gt; — sinov darsi\n/pay &lt;id&gt; — to'lovga o'tkazish\n"
                "/s &lt;ism|tel&gt; — qidirish · /installment_request &lt;id&gt; — bo'lib to'lash so'rovi",
    Role.ADMIN: "👩‍🏫 Yangi o'quvchini o'qituvchiga bog'lash: 👥 O'quvchilar → tugma · jadval: /s &lt;ism&gt;\n"
                "📋 Vazifalar · /verify — yozuvsiz darslar · /debtors — qarzdorlar · /risk\n"
                "/schedule &lt;enr_id&gt; · /move &lt;so'rov_id&gt; · /reject_move &lt;id&gt; · /lesson &lt;id&gt;\n"
                "/close &lt;ticket_id&gt; · /fx &lt;kurs&gt; · /tz &lt;id&gt; &lt;zona&gt; · /zoom &lt;teacher_id&gt; &lt;link&gt; &lt;meeting_id&gt;\n"
                "/s &lt;qidiruv&gt; · /export",
    Role.FINANCE: "📊 /finance [YYYY-MM] · 🧾 /payroll [YYYY-MM] · /payroll_close YYYY-MM\n"
                  "O'qituvchi biriktirish/almashtirish: 👥 O'quvchilar yoki /s &lt;ism&gt; → tugma · /export",
    Role.OWNER: "👁 «Rollar bo'yicha kirish» — istalgan xodim yoki o'quvchi ko'rinishida ishlash (/as)\n"
                "👩‍🏫 O'quvchini o'qituvchiga bog'lash: 👥 O'quvchilar yoki /s &lt;ism&gt; → «O'qituvchiga biriktirish»\n"
                "⚙️ /settings · /set &lt;kalit&gt; &lt;qiymat&gt; · /price &lt;kurs&gt; &lt;$&gt; · /discount &lt;id&gt; &lt;%&gt;\n"
                "/invite — xodim qo'shish · /staff · /result &lt;teacher_id&gt; &lt;student_id&gt; — $10 natija bonusi\n"
                "/target &lt;sales_id&gt; &lt;coin&gt; · /installment &lt;id&gt; &lt;oy&gt; &lt;1-qism $&gt; [stripe|zelle|uzs]\n"
                "/finance · /payroll · /export",
    Role.DEVELOPER: "/health · /settings · /staff · /invite",
    Role.MARKETING: "📈 Marketing — kecha va oxirgi 7 kun qisqacha (har kuni ertalab o'zi ham keladi)\n"
                    "To'liq statistika, reklama xarajati va lid jadvallari — ilovada",
    Role.EXPERT: "📚 Kurs eksperti: sizga biriktirilgan kurslarning darslari va mashqlari — ilovada («Kurslar»)",
}
PANEL_HINT = "\n\n💻 Kompyuterda ochish: /panel"
HELP = {role: text + PANEL_HINT for role, text in HELP.items()}


APP_HINT = {"uz": "Jadval, to'lov va natijalar — ilovada qulayroq:",
            "ru": "Расписание, оплата и прогресс — удобнее в приложении:",
            "en": "Schedule, payments and progress are easier in the app:"}


def minimal() -> bool:
    """https manzil bor — bot faqat /start va kontakt; qolgani ilovada. Yo'q bo'lsa — eski menyular."""
    from .. import keyboards

    return bool(keyboards.WEBAPP_URL)


def guess_lang(tg_user) -> str:
    code = (getattr(tg_user, "language_code", None) or "uz")[:2]
    return code if code in LANGS else "uz"


async def show_menu(message: Message, user: User, session: AsyncSession) -> None:
    real = REAL_ACTOR.get()
    if real is not None:
        await message.answer(f"👁 Rahbar rejimi: siz hozir <b>{esc(user.full_name)}</b> "
                             f"({people.ROLE_UZ.get(user.role, user.role)}) ko'rinishidasiz.")
    if minimal():
        return await app_home(message, user)
    if user.role == Role.STUDENT:
        await message.answer(t("welcome", user.lang, name=esc(user.full_name)),
                             reply_markup=student_menu(user.lang))
    else:
        await message.answer(f"👋 {esc(user.full_name)} ({people.ROLE_UZ.get(user.role, user.role)})\n\n"
                             f"{HELP.get(user.role, '')}", reply_markup=staff_menu(user.role))
    app_kb_ = webapp_kb(user.lang if user.role == Role.STUDENT else "uz")
    if app_kb_:
        await message.answer(APP_HINT.get(user.lang, APP_HINT["uz"]) if user.role == Role.STUDENT
                             else "Vazifalar, to'lovlar va hisobotlar — ilovada:", reply_markup=app_kb_)


async def app_home(message: Message, user: User) -> None:
    """Minimal bot: salom + «Ilovani ochish». Eski menyu tugmalari olib tashlanadi."""
    from aiogram.types import ReplyKeyboardRemove

    from ..keyboards import app_kb

    lang = user.lang if user.role == Role.STUDENT else "uz"
    if user.role == Role.STUDENT:
        key = "lead_welcome" if not people.full_access(user) else "app_welcome"
        text = t(key, lang, name=esc(user.full_name.split()[0] if user.full_name else ""))
    else:
        text = (f"👋 {esc(user.full_name)} ({people.ROLE_UZ.get(user.role, user.role)})\n"
                f"Hamma ish ilovada: pastdagi tugma yoki chap pastdagi «Ilova».\n💻 Kompyuterda: /panel")
    await message.answer(text, reply_markup=ReplyKeyboardRemove())
    await message.answer("👇", reply_markup=app_kb(lang))


async def ask_contact(message: Message, lang: str) -> None:
    await message.answer(t("ask_contact", lang), reply_markup=contact_kb(lang))


@router.message(Command("app"))
async def open_app(message: Message, user: User | None) -> None:
    kb = webapp_kb(user.lang if user else "uz")
    if kb is None:
        return await message.answer("Ilova hali sozlanmagan (PUBLIC_BASE_URL https bo'lishi kerak).")
    await message.answer("📱", reply_markup=kb)


async def ask_consent(message: Message, user: User, session: AsyncSession) -> None:
    p = await get_policy(session)
    rule = t(f"noshow_{p.student_no_show_policy}", user.lang)
    await message.answer(t("consent", user.lang, resched_h=p.student_reschedule_min_hours,
                           resched_n=p.student_reschedules_per_package, noshow_rule=rule),
                         reply_markup=ikb([[(t("btn_agree", user.lang), "consent")]]))


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, session: AsyncSession, ctx: Ctx, user: User | None,
                state: FSMContext, real_user: User | None = None) -> None:
    await state.clear()
    arg = (command.args or "").strip()
    tg = message.from_user
    lang = user.lang if user else guess_lang(tg)
    if arg.startswith("login_"):
        return await panel_login_request(message, arg[6:], session, ctx, real_user or user)
    if arg[:2] in ("g_", "a_"):  # Instagram/Facebook reklamasidan: raqam → anketa → lid
        from .adbot import ad_start

        if await ad_start(message, arg, session, ctx, user, state):
            return None
    if arg.startswith("i_"):
        res = await people.redeem(session, arg[2:], tg.id, tg.username)
        if res.user is None:
            if res.reason == "taken":  # bu akkaunt boshqa (haqiqiy) profilda — jim turmaymiz, nima qilishni aytamiz
                h = res.holder
                await message.answer(t("invite_taken", lang, name=esc(h.full_name), role=people.ROLE_UZ.get(h.role, h.role)))
                await people.report_taken_invite(session, res)
            elif res.reason == "blocked":
                await message.answer(t("invite_blocked", lang))
            if user:
                return await show_menu(message, user, session)
            if res.reason == "invalid":
                await message.answer("\n\n".join(t("invite_invalid", lg) for lg in LANGS))
                return await ask_contact(message, lang) if minimal() else None
            return None
        user = res.user  # avval kontakt yuborib lid bo'lib qolgan bo'lsa — o'sha lid yopildi, endi o'z rolida
        if minimal():
            return await (ask_contact(message, user.lang) if not user.phone else show_menu(message, user, session))
        if user.role == Role.STUDENT:
            return await message.answer(t("choose_lang", "uz") + " / " + t("choose_lang", "ru") + " / " +
                                        t("choose_lang", "en"), reply_markup=lang_kb())
        return await show_menu(message, user, session)
    if user is None:  # .env dagi egasi bo'lsa middleware allaqachon profil ochgan bo'lardi
        from ...services import booking as bk_svc

        if await people.has_owner(session) and await bk_svc.enabled(session):
            from .booking import begin

            return await begin(message, session, ctx)  # til → raqam → kurs → daraja → shtat → sinov vaqti
        if minimal() and await people.has_owner(session):
            return await ask_contact(message, lang)  # yangi o'quvchi: kontakt -> lid -> ilovada sinov darsi
        return await message.answer(await people.unregistered_text(session, ctx, tg.id, tg.username))
    if arg.startswith("paid_"):
        await message.answer("✅ " + {"uz": "Rahmat! To'lov tekshirilmoqda — tasdiqlangach chek yuboriladi.",
                                      "ru": "Спасибо! Оплата проверяется — чек придёт после подтверждения.",
                                      "en": "Thank you! Your payment is being verified — the receipt will follow."}
                             .get(user.lang, ""))
    if user.role == Role.STUDENT and REAL_ACTOR.get() is None and not arg.startswith("paid_"):
        from ...services import booking as bk_svc

        if await bk_svc.enabled(session):
            from .booking import resume

            if await resume(message, session, ctx, user):  # sinovi yo'q lid: anketani davom ettiradi
                return None
    if minimal():
        if user.role == Role.STUDENT and not user.phone and REAL_ACTOR.get() is None:
            return await ask_contact(message, user.lang)
        return await show_menu(message, user, session)  # rozilik (qoidalar) ilovada so'raladi
    if user.role == Role.STUDENT and user.consent_at is None and REAL_ACTOR.get() is None:
        return await ask_consent(message, user, session)
    await show_menu(message, user, session)


@router.message(F.contact)
async def got_contact(message: Message, session: AsyncSession, ctx: Ctx, user: User | None,
                      state: FSMContext) -> None:
    """Botdagi ikkinchi (va oxirgi) amal: kontakt. Lid raqami bo'yicha topiladi yoki yangi lid ochiladi."""
    from aiogram.types import ReplyKeyboardRemove

    tg, c = message.from_user, message.contact
    lang = user.lang if user else guess_lang(tg)
    if c.user_id != tg.id:  # birovning kontakti emas, o'zinikini tugma orqali
        return await message.answer(t("contact_not_own", lang), reply_markup=contact_kb(lang))
    phone = c.phone_number if c.phone_number.startswith("+") else "+" + c.phone_number
    if user is not None:
        if not user.phone:
            user.phone = phone[:40]
        return await show_menu(message, user, session)
    from .adbot import resume_by_contact

    if await resume_by_contact(message, session, ctx, state, phone):  # reklamadan kelgan, bot qayta yongan bo'lsa
        return None
    joined, how = await people.join_by_contact(session, ctx, tg.id, phone, tg.full_name, tg.username, lang)
    if joined is None:
        from .adbot import no_join_key

        return await message.answer(t(no_join_key(how), lang), reply_markup=ReplyKeyboardRemove())
    await show_menu(message, joined, session)


@router.callback_query(LangCb.filter())
async def set_lang(cb: CallbackQuery, callback_data: LangCb, session: AsyncSession, user: User | None) -> None:
    if user is None:
        return await cb.answer()
    user.lang = callback_data.code if callback_data.code in LANGS else "uz"
    await cb.answer("✅")
    if user.role == Role.STUDENT and user.consent_at is None and REAL_ACTOR.get() is None:
        return await ask_consent(cb.message, user, session)
    await show_menu(cb.message, user, session)


@router.callback_query(F.data == "consent")
async def consent(cb: CallbackQuery, session: AsyncSession, user: User | None) -> None:
    if user is None:
        return await cb.answer()
    if REAL_ACTOR.get() is not None:  # rozilikni faqat o'quvchining o'zi beradi
        return await cb.answer("Rahbar rejimida o'quvchi nomidan rozilik berilmaydi", show_alert=True)
    if user.consent_at is None:
        user.consent_at = utcnow()
    await cb.answer("✅")
    await cb.message.edit_reply_markup(reply_markup=None)
    await show_menu(cb.message, user, session)


@router.message(Command("menu"))
async def menu(message: Message, session: AsyncSession, user: User | None, state: FSMContext) -> None:
    await state.clear()
    if user:
        await show_menu(message, user, session)


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext, user: User | None) -> None:
    await state.clear()
    await message.answer(t("cancelled", user.lang if user else "uz"))


@router.message(Command("id"))
async def chat_id(message: Message) -> None:
    await message.answer(f"chat_id: <code>{message.chat.id}</code>\nuser_id: <code>{message.from_user.id}</code>")


@router.message(Command("help"))
async def help_cmd(message: Message, session: AsyncSession, user: User | None) -> None:
    if user:
        await show_menu(message, user, session)


# ------------------------------------------------------------------ Reply orqali yozishma
@router.message(StateFilter(None), F.reply_to_message, F.text, ~F.text.startswith("/"))
async def relay_reply(message: Message, session: AsyncSession, ctx: Ctx, user: User | None) -> None:
    if user is None:
        return
    rm = await student_ops.find_relay(session, message.chat.id, message.reply_to_message.message_id)
    if rm is None:
        if message.chat.type == "private" and user.role == Role.STUDENT:
            if await crm_inbox.bot_chat_reply(session, ctx, user, message.text, message.message_id,
                                              message.reply_to_message.message_id):
                return await message.answer(t("relay_sent", user.lang))  # menejer bilan suhbat — lid kartasiga
            await student_ops.open_or_append_ticket(session, ctx, user, message.text)
            await message.answer(t("relay_sent", user.lang))
        return
    if rm.kind == "ticket":
        ticket = await session.get(Ticket, rm.ticket_id)
        if user.role == Role.STUDENT:
            await student_ops.open_or_append_ticket(session, ctx, user, message.text)
            return await message.answer(t("relay_sent", user.lang))
        if user.is_staff:
            ok = await student_ops.answer_ticket(session, ctx, ticket, user, message.text)
            return await message.reply("✅ Javob yuborildi" if ok else "❌ O'quvchiga yetkazib bo'lmadi")
        return
    # o'quvchi <-> o'qituvchi
    if user.role == Role.TEACHER:
        student = await session.get(User, rm.sender_id)
        if student is None or student.role != Role.STUDENT:
            return
        ok, masked = await student_ops.relay_teacher_to_student(session, ctx, user, student, message.text)
        await message.reply(("✅ Yuborildi" if ok else "❌ Yetkazilmadi") + (" (kontakt yashirildi ⚠️)" if masked else ""))
    elif user.role == Role.STUDENT:
        ok, masked = await student_ops.relay_to_teacher(session, ctx, user, message.text)
        await message.answer(t("relay_sent", user.lang) if ok else t("no_enrollment", user.lang))
        if masked:
            await message.answer(t("relay_masked", user.lang))



# ------------------------------------------------------------------ kompyuter paneliga kirish
async def panel_login_request(message: Message, code: str, session: AsyncSession, ctx: Ctx,
                              user: User | None) -> None:
    from ...webapp import panel_auth

    if user is None:
        return await message.answer(await people.unregistered_text(session, ctx, message.from_user.id,
                                                                   message.from_user.username))
    row = await panel_auth.find_code(session, code)
    if row is None or row.used_at or row.expires_at < utcnow():
        return await message.answer("⌛️ Kod eskirgan. Kompyuterdagi sahifani yangilang va QR kodni qayta skanerlang.")
    where = f"\nBrauzer: {esc((row.user_agent or '')[:60])}" if row.user_agent else ""
    await message.answer(
        f"💻 <b>Kompyuterda panelga kirish so'ralmoqda</b>{where}\n\n"
        "Faqat o'zingiz ochgan sahifa bo'lsa tasdiqlang. Begona odam yuborgan QR kodni tasdiqlamang.",
        reply_markup=ikb([[("✅ Kirish", LoginCb(action="ok", id=row.id).pack()),
                           ("❌ Bekor", LoginCb(action="no", id=row.id).pack())]]))


@router.callback_query(LoginCb.filter())
async def panel_login_decide(cb: CallbackQuery, callback_data: LoginCb, session: AsyncSession,
                             user: User | None, real_user: User | None = None) -> None:
    user = real_user or user  # panelga doim haqiqiy akkaunt bilan kiriladi
    from ...models import LoginCode
    from ...webapp import panel_auth

    row = await session.get(LoginCode, callback_data.id)
    if user is None or row is None:
        return await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    if callback_data.action != "ok":
        row.expires_at = utcnow()
        return await cb.answer("Bekor qilindi")
    ok = await panel_auth.approve(session, row, user)
    await cb.answer("✅ Kompyuterda ochildi" if ok else "Kod eskirgan", show_alert=not ok)
    if ok:
        await cb.message.answer("✅ Panelga kirdingiz. Chiqish uchun panel chap pastidagi «Chiqish» tugmasini bosing.")


@router.message(Command("panel"))
async def panel_link(message: Message, session: AsyncSession, ctx: Ctx, user: User | None,
                     real_user: User | None = None) -> None:
    """Telegram Desktop dan: bir martalik havola — bosilsa brauzerda panel ochiladi (doim haqiqiy akkaunt)."""
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    user = real_user or user
    from ...webapp import panel_auth

    if user is None:
        return await message.answer(await people.unregistered_text(session, ctx, message.from_user.id,
                                                                   message.from_user.username))
    base = (ctx.config.public_base_url or f"http://127.0.0.1:{ctx.config.web_port}").rstrip("/")
    row, secret = await panel_auth.new_code(session, user=user, approved=True, ttl_min=panel_auth.LINK_TTL_MIN)
    url = f"{base}/app/auth/link?c={row.code}&s={secret}"
    note = (f"Havola {panel_auth.LINK_TTL_MIN} daqiqa amal qiladi va bir marta ishlaydi. Uni hech kimga yubormang.")
    local = ctx.extra.get("local_panel")  # bot shu kompyuterda (tunnel bilan)
    here = (f"\n\n🖥 <b>Bot ishlayotgan kompyuterda</b> — internet almashsa ham uzilmaydi, shu havolani brauzerga "
            f"nusxalang:\n<code>{esc(local)}/app/auth/link?c={row.code}&amp;s={secret}</code>") if local else ""
    if base.startswith("https://"):
        return await message.answer(
            f"💻 Kompyuter paneli: {esc(base)}/panel/\n{note}{here}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💻 Panelga kirish", url=url)]]))
    # Lokal (https siz) rejim: Telegram localhost havolasini tugmaga qo'ymaydi — matn sifatida beramiz
    await message.answer(f"💻 Bot shu kompyuterda ishlayapti. Quyidagi havolani <b>shu kompyuterdagi</b> brauzerga "
                         f"nusxalab oching:\n\n<code>{esc(url)}</code>\n\n{note}\n"
                         f"Yoki brauzerda {esc(base)}/panel/ ni ochib, QR kodni telefonda skanerlang.")
