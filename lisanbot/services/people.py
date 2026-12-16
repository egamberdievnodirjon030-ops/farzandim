"""Odamlar: taklif havolalari, rollar, o'qituvchi stavkasi."""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import rules
from ..domain.timeutil import utcnow
from ..models import Course, Enrollment, Invite, Lesson, Role, StudentStatus, User
from ..textutil import esc
from .core import Ctx, audit, get_policy, get_setting, notify, put_setting

INVITE_TTL_DAYS = 14


async def create_person(session: AsyncSession, role: str, full_name: str, actor: User | None, invite: bool = True,
                        **fields) -> tuple[User, Invite | None]:
    user = User(role=role, full_name=full_name.strip()[:200], **fields)
    if role == Role.STUDENT:
        user.status = user.status or StudentStatus.LEAD
    if role == Role.TEACHER:
        user.hired_at = user.hired_at or utcnow()
    session.add(user)
    await session.flush()
    inv = await new_invite(session, user, actor) if invite else None
    await audit(session, actor, "user.create", "user", user.id, {"role": role})
    return user, inv


def student_can_join(student: User) -> bool:
    """Lid ham botga kira oladi (kontakt yoki havola orqali) — sinov darsi ilovada video orqali o'tadi.

    Ilovaning to'liq bo'limlari (jadval, to'lov, materiallar, mashqlar) esa sinovdan keyin, rozi bo'lgach ochiladi
    (``full_access``).
    """
    return student.is_active


def full_access(student: User) -> bool:
    return student.role != Role.STUDENT or student.status in StudentStatus.CAN_JOIN


def phone_digits(raw: str | None) -> str:
    return "".join(ch for ch in (raw or "") if ch.isdigit())


async def find_by_phone(session: AsyncSession, phone: str) -> User | None:
    """Kontakt raqami bo'yicha bazadagi odam (lid sotuvchi kiritgan raqam bilan). Oxirgi 9 raqam solishtiriladi."""
    digits = phone_digits(phone)
    if len(digits) < 7:
        return None
    tail = digits[-9:]
    rows = list(await session.scalars(select(User).where(User.phone.is_not(None), User.tg_id.is_(None),
                                                         User.is_active.is_(True)).order_by(User.id.desc())))
    exact = [u for u in rows if phone_digits(u.phone) == digits]
    loose = [u for u in rows if phone_digits(u.phone).endswith(tail) and len(phone_digits(u.phone)) >= 9]
    return (exact or loose or [None])[0]


async def tg_holder(session: AsyncSession, tg_id: int | None) -> User | None:
    """Shu Telegram akkaunt bog'langan profil — yangi lid ochishdan oldin (aks holda «users_tg_id_key» xatosi).

    O'chirilgan o'quvchi/lid akkauntni band qilib turmaydi — bog'lanish bo'shatiladi (yangi lid bo'lib kiradi).
    O'chirilgan xodim esa qaytariladi (``is_active=False``): unga lid ochilmaydi, qayta kirish — yangi shaxsiy havola."""
    if not tg_id:
        return None
    holder = await by_tg(session, tg_id)
    if holder is not None and not holder.is_active and holder.role == Role.STUDENT:
        holder.tg_id = None
        await audit(session, None, "user.release_inactive_tg", "user", holder.id)
        await session.flush()
        return None
    return holder


async def join_by_contact(session: AsyncSession, ctx: Ctx, tg_id: int, phone: str, name: str,
                          username: str | None, lang: str, quiet: bool = False) -> tuple[User | None, str]:
    """Botga kontakt orqali kirish. Qaytaradi (foydalanuvchi, holat): matched | new_lead | staff | inactive.

    ``quiet`` — botda sinovga o'zi yozilish oqimi: lid jim ochiladi (sotuvga xabar/vazifa — oqim tugaganda yoki
    o'quvchi to'xtab qolganda, services/booking.py)."""
    from .core import users_with_role
    from .tasks import create_task

    holder = await tg_holder(session, tg_id)
    if holder is not None and not holder.is_active:  # o'chirilgan xodim (masalan, almashtirilgan rahbar)
        return None, "inactive"
    if holder is not None:  # akkaunt bazada bor (masalan, raqamsiz lid) — ikkinchi profil ochilmaydi
        if not holder.phone:
            holder.phone = phone[:40]
        holder.tg_username = username or holder.tg_username
        return holder, "matched"
    found = await find_by_phone(session, phone)
    if found is not None and found.role != Role.STUDENT:
        return None, "staff"  # xodim — faqat shaxsiy havola orqali (xavfsizlik)
    if found is not None:
        found.tg_id, found.tg_username = tg_id, username or found.tg_username
        await audit(session, found, "user.join_contact", "user", found.id)
        return found, "matched"
    lead = User(role=Role.STUDENT, full_name=(name or "O'quvchi").strip()[:200], phone=phone[:40], tg_id=tg_id,
                tg_username=username, lang=lang if lang in ("uz", "ru", "en") else "uz", status=StudentStatus.LEAD,
                tz=ctx.tz)
    session.add(lead)
    await session.flush()
    await audit(session, lead, "user.self_register", "user", lead.id)
    if quiet:
        return lead, "new_lead"
    text = (f"🧲 <b>Yangi lid botdan</b>: {esc(lead.full_name)}"
            + (f" (@{esc(username)})" if username else "") + f"\n📞 {esc(lead.phone)}\n"
            f"Kursi va shtatini to'ldiring, so'ng sinov darsini belgilang (ilova → Lidlar).")
    for u in await users_with_role(session, Role.SALES):
        await notify(session, u, text, dedup=f"selflead:{lead.id}")
    await create_task(session, ctx, title=f"Yangi lid (botdan): {lead.full_name}", body=f"Telefon: {lead.phone}",
                      group="B", kind="new_lead", assignee_role=Role.SALES, student_id=lead.id,
                      ref=f"lead:{lead.id}:new", dedup_key=f"selflead:{lead.id}", notify_now=False)
    return lead, "new_lead"


JOIN_RULE = "Lid botga kontakt yoki havola orqali kiradi; sinov darsi ilovada video orqali o'tadi"


async def student_invite(session: AsyncSession, ctx: Ctx, student: User, actor: User) -> str:
    """O'quvchiga botga kirish havolasi (sinovdan keyin, rozi bo'lgach). Oldin bo'lsa — ValueError."""
    if not student_can_join(student):
        raise ValueError("O'quvchi o'chirilgan")
    inv = await new_invite(session, student, actor)
    return invite_link(ctx, inv)


async def trial_outcome(session: AsyncSession, ctx: Ctx, student: User, agreed: bool, actor: User,
                        note: str | None = None) -> str | None:
    """Sinovdan keyingi qaror. Rozi bo'lsa — holat «agreed», botga havola yaratiladi va sotuvchiga yuboriladi."""
    from .tasks import create_task

    if student.role != Role.STUDENT:
        raise ValueError("O'quvchi topilmadi")
    if not agreed:
        await audit(session, actor, "trial.declined", "user", student.id, {"note": note})
        await create_task(session, ctx, title=f"Sinovdan keyin rozi bo'lmadi: {student.full_name}",
                          body=(f"Belgiladi: {actor.full_name}. {note or ''}\nQayta gaplashing yoki «Yo'qotildi» deb "
                                f"yoping (/lost {student.id} sabab)."),
                          group="B", kind="trial_declined", assignee_role=Role.SALES,
                          assignee=await session.get(User, student.sales_id) if student.sales_id else None,
                          student_id=student.id, dedup_key=f"declined:{student.id}", created_by=actor)
        return None
    if student.status in (StudentStatus.LEAD, StudentStatus.TRIAL, StudentStatus.TRIAL_DONE, StudentStatus.LOST):
        from .core import set_student_status

        await set_student_status(session, student, StudentStatus.AGREED)
    await audit(session, actor, "trial.agreed", "user", student.id, {"note": note})
    if student.tg_id:  # allaqachon botda — ilovada to'liq bo'limlar ochiladi
        from ..bot.keyboards import app_kb
        from ..i18n import t

        await notify(session, student, t("agreed_welcome", student.lang), markup=app_kb(student.lang),
                     dedup=f"agreedw:{student.id}")
        sales = await session.get(User, student.sales_id) if student.sales_id else None
        if sales and sales.id != actor.id:
            await notify(session, sales, f"✅ <b>{esc(student.full_name)}</b> sinovdan keyin rozi bo'ldi "
                                         f"(belgiladi: {esc(actor.full_name)}). Keyingi qadam — to'lovga o'tkazish.",
                         dedup=f"agreed:{student.id}")
        return None
    link = await student_invite(session, ctx, student, actor)
    text = (f"✅ <b>{esc(student.full_name)}</b> sinovdan keyin darslarga rozi bo'ldi "
            f"(belgiladi: {esc(actor.full_name)}).\n\nEndi botga qo'shing — shu shaxsiy havolani o'quvchiga yuboring "
            f"(14 kun amal qiladi):\n{link}\n\nKeyingi qadam — to'lovga o'tkazish: /pay {student.id}")
    sales = await session.get(User, student.sales_id) if student.sales_id else None
    from .core import users_with_role

    for u in [sales] if sales else await users_with_role(session, Role.SALES):
        if u.id != actor.id:
            await notify(session, u, text, dedup=f"agreed:{student.id}")
    return link


async def new_invite(session: AsyncSession, user: User, actor: User | None) -> Invite:
    inv = Invite(token=secrets.token_urlsafe(12)[:16], user_id=user.id, created_by_id=actor.id if actor else None,
                 expires_at=utcnow() + timedelta(days=INVITE_TTL_DAYS))
    session.add(inv)
    await session.flush()
    return inv


def invite_link(ctx: Ctx, inv: Invite) -> str:
    return f"https://t.me/{ctx.bot_username}?start=i_{inv.token}"


@dataclass
class Redeem:
    user: User | None  # havola egasi — muvaffaqiyatli bog'langan bo'lsa
    reason: str  # ok | invalid | blocked | taken
    holder: User | None = None  # «taken»: bu Telegram akkaunt qaysi profilga ulangan
    invited: User | None = None  # havola kim uchun berilgan edi
    merged: User | None = None  # o'zi kontakt yuborib ochilgan va endi yopilgan takroriy lid
    creator_id: int | None = None  # havolani kim bergan


async def has_history(session: AsyncSession, st: User) -> bool:
    """O'quvchida to'lov, paket yoki dars izi bormi — bunday profil hech qachon avtomatik yopilmaydi."""
    from ..models import Payment

    for col in (Payment.student_id, Enrollment.student_id, Lesson.student_id):
        if await session.scalar(select(col).where(col == st.id).limit(1)) is not None:
            return True
    return False


async def _retire_duplicate_lead(session: AsyncSession, lead: User, into: User) -> None:
    """Xodim (yoki sotuvchi kiritgan o'quvchi) havoladan oldin kontakt yuborib qo'ygan bo'lsa, bot unga lid ochgan.

    Havola ochilganda o'sha lid yopiladi: Telegram akkaunt haqiqiy profilga o'tadi, lid ro'yxatlardan chiqadi."""
    from .tasks import close_by_ref

    lead.tg_id = None
    lead.is_active = False  # «O'chirilganlar» da turadi, boshqa hech qayerda ko'rinmaydi
    lead.lost_reason = f"Takroriy: {into.full_name} ({ROLE_UZ.get(into.role, into.role)}) profiliga birlashtirildi"[:200]
    if not into.phone and lead.phone:
        into.phone = lead.phone
    if into.role == Role.STUDENT and lead.lang and not into.tg_username:
        into.lang = lead.lang
    await close_by_ref(session, f"lead:{lead.id}:new", None, "takroriy lid — xodim/o'quvchi havolasi bilan birlashtirildi")
    await close_by_ref(session, f"lead:{lead.id}:call", None, "takroriy lid")
    from .core import cancel_outbox

    await cancel_outbox(session, f"sales:{lead.id}:")
    await audit(session, into, "invite.merge_lead", "user", lead.id, {"into": into.id, "role": into.role})
    await session.flush()


async def redeem(session: AsyncSession, token: str, tg_id: int, tg_username: str | None,
                 now: datetime | None = None) -> Redeem:
    now = now or utcnow()
    inv = await session.scalar(select(Invite).where(Invite.token == token))
    if inv is None or inv.used_at is not None or inv.expires_at < now:
        return Redeem(None, "invalid")
    user = await session.get(User, inv.user_id)
    if user is None or not student_can_join(user):
        return Redeem(None, "blocked", invited=user)  # profil o'chirilgan
    other = await session.scalar(select(User).where(User.tg_id == tg_id))
    merged = None
    if other and other.id != user.id:
        if not other.is_active:
            other.tg_id = None  # o'chirilgan profil Telegram akkauntni band qilib turmaydi
            await audit(session, user, "invite.release_inactive", "user", other.id)
            await session.flush()
        elif other.role == Role.STUDENT and not await has_history(session, other):  # lid, yo'qotilgan — farqi yo'q
            await _retire_duplicate_lead(session, other, user)
            merged = other
        else:
            return Redeem(None, "taken", holder=other, invited=user, creator_id=inv.created_by_id)
    user.tg_id = tg_id
    if tg_username:
        user.tg_username = tg_username
    inv.used_at = now
    await audit(session, user, "invite.redeem", "user", user.id)
    return Redeem(user, "ok", invited=user, merged=merged)


async def redeem_invite(session: AsyncSession, token: str, tg_id: int, tg_username: str | None,
                        now: datetime | None = None) -> User | None:
    return (await redeem(session, token, tg_id, tg_username, now)).user


async def report_taken_invite(session: AsyncSession, res: Redeem) -> None:
    """Havola ishlamadi — havolani bergan odamga (bo'lmasa rahbarga) nima qilish kerakligini aytadi."""
    from .core import users_with_role

    inv_u, h = res.invited, res.holder
    where = "O'quvchilar" if h.role == Role.STUDENT else "Xodimlar"
    text = (f"⚠️ <b>{esc(inv_u.full_name)}</b> ({ROLE_UZ.get(inv_u.role, inv_u.role)}) shaxsiy havolasini ochdi, lekin "
            f"uning Telegram akkaunti boshqa profilga ulangan: <b>{esc(h.full_name)}</b> "
            f"({ROLE_UZ.get(h.role, h.role)}, #{h.id}).\n"
            f"Tuzatish: ilova → {where} → {esc(h.full_name)} → "
            f"«Botdan uzish» (yoki o'chirish), so'ng havolani qayta yuboring.")
    creator = await session.get(User, res.creator_id) if res.creator_id else None
    for u in [creator] if creator and creator.is_active else await users_with_role(session, Role.OWNER):
        await notify(session, u, text, dedup=f"taken:{inv_u.id}:{h.id}")


STUDENT_OFF = "o'quvchi o'chirildi"


async def set_student_active(session: AsyncSession, actor: User, st: User, active: bool,
                             now: datetime | None = None) -> dict:
    """O'quvchini o'chirish — qaytariladigan: ro'yxatlardan chiqadi, kelgusi darslari bekor bo'ladi, ochiq vazifalari
    yopiladi, jadval va to'lov eslatmalari to'xtaydi. Qayta yoqilsa — bekor qilingan kelgusi darslar qaytadi."""
    from ..models import Outbox, Task

    now = now or utcnow()
    st.is_active = active
    lessons_q = select(Lesson).where(Lesson.student_id == st.id, Lesson.starts_at > now)
    n_lessons = n_tasks = 0
    old_tg = st.tg_id
    if not active:
        st.tg_id = None  # to'liq o'chirish: botdan ham uziladi, Telegram akkaunt bo'shaydi
        for les in await session.scalars(lessons_q.where(Lesson.status == "scheduled")):
            les.status, les.note = "cancelled", STUDENT_OFF
            n_lessons += 1
        for task in await session.scalars(select(Task).where(Task.student_id == st.id, Task.status == "open")):
            task.status, task.comment, task.done_at = "cancelled", STUDENT_OFF, now
            n_tasks += 1
        if old_tg:
            from sqlalchemy import delete

            await session.execute(delete(Outbox).where(Outbox.chat_id == old_tg, Outbox.sent_at.is_(None)))
    else:
        for les in await session.scalars(lessons_q.where(Lesson.status == "cancelled", Lesson.note == STUDENT_OFF)):
            les.status, les.note = "scheduled", None
            n_lessons += 1
    await audit(session, actor, "user.activate" if active else "user.deactivate", "user", st.id,
                {"lessons": n_lessons, "tasks": n_tasks})
    return {"lessons": n_lessons, "tasks": n_tasks, "unlinked": bool(old_tg and not active)}


def config_role(ctx: Ctx, tg_id: int, username: str | None) -> str | None:
    """.env bo'yicha bu Telegram akkaunt egasi/dasturchimi (ID yoki @username)."""
    cfg, uname = ctx.config, (username or "").lower()
    if tg_id in cfg.owner_tg_ids or (uname and uname in cfg.owner_usernames):
        return Role.OWNER
    if tg_id in cfg.developer_tg_ids or (uname and uname in cfg.developer_usernames):
        return Role.DEVELOPER
    return None


async def bootstrap(session: AsyncSession, ctx: Ctx, tg_id: int, name: str, username: str | None) -> User | None:
    """.env dagi egasi/dasturchi birinchi yozganda (istalgan xabar, tugma yoki ilova) avtomatik profil oladi."""
    role = config_role(ctx, tg_id, username)
    if role is None:
        return None
    user = User(tg_id=tg_id, role=role, full_name=name or "Admin", tg_username=username, tz=ctx.tz)
    session.add(user)
    await session.flush()
    await audit(session, user, "user.bootstrap", "user", user.id, {"role": role})
    via = "ID" if tg_id in ctx.config.owner_tg_ids + ctx.config.developer_tg_ids else "@username"
    print(f"✅ {'Egasi' if role == Role.OWNER else 'Dasturchi'} tanildi: {name} (Telegram ID {tg_id}, {via} orqali)"
          + ("" if via == "ID" else f" — ishonchliroq bo'lishi uchun .env ga ID ni yozing: OWNER_TG_IDS={tg_id}"),
          flush=True)
    return user


async def resolve(session: AsyncSession, ctx: Ctx, tg_id: int, name: str, username: str | None) -> User | None:
    """Telegram akkauntdan foydalanuvchi: bazada bo'lsa — o'sha; .env da egasi bo'lsa — yaratiladi yoki egasi qilinadi."""
    user = await by_tg(session, tg_id)
    if user is None:
        return await bootstrap(session, ctx, tg_id, name, username)
    # mavjud profilni egasi qilish faqat raqamli ID bo'yicha (username boshqa odamga o'tib qolishi mumkin)
    if tg_id in ctx.config.owner_tg_ids and (user.role != Role.OWNER or not user.is_active):
        old = user.role
        user.role, user.is_active = Role.OWNER, True
        await audit(session, user, "user.promote_owner", "user", user.id, {"from": old})
        print(f"✅ {user.full_name} (ID {tg_id}) .env bo'yicha egasi qilindi (avval: {old})", flush=True)
    return user


async def has_owner(session: AsyncSession) -> bool:
    return bool(await session.scalar(select(User.id).where(User.role == Role.OWNER, User.is_active.is_(True),
                                                           User.tg_id.is_not(None)).limit(1)))


def _mask(v: str) -> str:
    return v if len(v) <= 5 else v[:2] + "•" * (len(v) - 5) + v[-3:]


async def unregistered_text(session: AsyncSession, ctx: Ctx, tg_id: int, username: str | None) -> str:
    """Ro'yxatda yo'q odamga javob. Bot hali egasiz bo'lsa — sozlash uchun uning ID sini ko'rsatadi."""
    from ..i18n import LANGS, t

    base = "\n\n".join(t("not_registered", lg) for lg in LANGS)
    if await has_owner(session):
        return base
    cfg = ctx.config
    full = [str(x) for x in cfg.owner_tg_ids] + ["@" + x for x in cfg.owner_usernames]
    configured = [_mask(str(x)) for x in cfg.owner_tg_ids] + ["@" + _mask(x) for x in cfg.owner_usernames]
    # konsol (start.bat oynasi) — egasining o'z kompyuteri, to'liq ko'rsatamiz; chatda — yashirilgan
    print(f"⚠️  Ro'yxatda yo'q odam yozdi: Telegram ID {tg_id}" + (f" (@{username})" if username else "") +
          ". Agar bu egasi (super admin) bo'lsa, .env ga yozing: OWNER_TG_IDS=" + str(tg_id) +
          " va botni qayta ishga tushiring." + (f" Hozir .env da: {', '.join(full)}" if full
                                                else " Hozir .env da admin ID yo'q."), flush=True)
    return (f"⚙️ <b>Bot hali sozlanmagan — egasi (super admin) yo'q.</b>\n"
            f"Sizning Telegram ID: <code>{tg_id}</code>\n\n"
            f"Admin siz bo'lsangiz, bot papkasidagi <b>.env</b> faylida shunday yozing:\n"
            f"<code>OWNER_TG_IDS={tg_id}</code>\n"
            f"va botni qayta ishga tushiring (start.bat ni yopib, qayta oching).\n\n"
            f"Hozir .env da: {esc(', '.join(configured)) if configured else 'admin ID yozilmagan'}"
            + ("\n<i>Ehtimol, ID xato yozilgan yoki boshqa akkaunt.</i>" if configured else ""))


async def by_tg(session: AsyncSession, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.tg_id == tg_id))


async def teacher_rate_for(session: AsyncSession, teacher: User) -> int:
    policy = await get_policy(session)
    prior = int(await session.scalar(select(func.count(Enrollment.id)).where(Enrollment.teacher_id == teacher.id)) or 0)
    done = int(await session.scalar(select(func.count(Lesson.id)).where(
        Lesson.teacher_id == teacher.id, Lesson.status == "done", Lesson.kind != "trial")) or 0)
    return rules.teacher_rate_cents(is_first_student=prior == 0, teacher_lessons_done=done, policy=policy)


async def search_students(session: AsyncSession, q: str, limit: int = 10, sales_id: int | None = None) -> list[User]:
    stmt = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True))  # o'chirilganlar — faqat o'z ro'yxatida
    if q.strip().isdigit():
        stmt = stmt.where(User.id == int(q))
    else:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), User.phone.ilike(like), User.tg_username.ilike(like)))
    if sales_id:
        stmt = stmt.where(User.sales_id == sales_id)
    return list(await session.scalars(stmt.order_by(User.id.desc()).limit(limit)))


async def teachers(session: AsyncSession) -> list[User]:
    return list(await session.scalars(select(User).where(User.role == Role.TEACHER, User.is_active.is_(True))
                                      .order_by(User.full_name)))


def student_card(student: User, viewer: User) -> str:
    """Huquqlar (3-bo'lim): telefon/Telegram — faqat administrator, menejerlar, Axmadali."""

    lines = [f"👤 <b>{esc(student.full_name)}</b> (#{student.id})",
             f"Holat: {student.status} · Xavf: {student.risk_level or '-'}",
             f"Kurs: {student.course.name if student.course else '-'} · Daraja: {student.level or '-'}",
             f"Maqsad: {esc(student.goal or '-')}",
             f"Shtat/zona: {student.state or '-'} / {student.tz}"]
    if viewer.role in Role.CONTACT_VIEWERS:
        lines.append(f"Kasbi: {esc(student.profession or '-')}")
        lines.append(f"📞 {esc(student.phone or '-')} · ✈️ @{student.tg_username or '-'}")
        if student.personal_discount_pct:
            lines.append(f"Shaxsiy chegirma: {student.personal_discount_pct}%")
    if student.risk_reasons:
        lines.append("⚠️ " + "; ".join(student.risk_reasons))
    return "\n".join(lines)


# ================================================================ rahbar istalgan rol sifatida
ROLE_UZ = {Role.OWNER: "Rahbar", Role.FINANCE: "Moliya", Role.SALES: "Sotuv", Role.ADMIN: "Administrator",
           Role.TEACHER: "O'qituvchi", Role.STUDENT: "O'quvchi", Role.DEVELOPER: "Dasturchi",
           Role.MARKETING: "Targetolog", Role.EXPERT: "Kurs eksperti"}
SWITCH_ROLES = (Role.ADMIN, Role.SALES, Role.FINANCE, Role.TEACHER, Role.STUDENT, Role.DEVELOPER, Role.MARKETING,
                Role.EXPERT)


# Kim kim sifatida kira oladi: Axmadali — hamma rol; Umida — administrator ishlamasa, uning o'rniga (vaqtincha)
ACT_ALLOWED: dict[str, tuple[str, ...]] = {Role.OWNER: SWITCH_ROLES, Role.FINANCE: (Role.ADMIN,)}


def act_roles_for(real: User | None) -> tuple[str, ...]:
    if real is None or not real.is_active:
        return ()
    return ACT_ALLOWED.get(real.role, ())


def can_act_as(real: User | None) -> bool:
    return bool(act_roles_for(real))


def _act_key(real: User) -> str:
    return f"act_as:{real.id}"


async def acting_target(session: AsyncSession, real: User | None) -> User | None:
    """Rahbar hozir kim sifatida ishlayapti (bot va ilova uchun bitta holat). Yo'q bo'lsa None."""
    if not can_act_as(real):
        return None
    value = await get_setting(session, _act_key(real))
    target_id = value.get("id") if isinstance(value, dict) else None
    if not target_id:
        return None
    target = await session.get(User, target_id)
    if target is None or not target.is_active or target.id == real.id or target.role not in act_roles_for(real):
        return None
    return target


async def set_acting(session: AsyncSession, real: User, target: User | None) -> None:
    if not can_act_as(real):
        raise ValueError("Faqat rahbar boshqa rol sifatida kira oladi")
    if target is not None and (target.role not in act_roles_for(real) or not target.is_active):
        raise ValueError("Bu foydalanuvchi sifatida kirib bo'lmaydi" if real.role == Role.OWNER else
                         "Umida faqat administrator o'rnida ishlay oladi")
    await put_setting(session, _act_key(real), {"id": target.id} if target else None, real)
    who = "owner" if real.role == Role.OWNER else real.role
    await audit(session, real, f"{who}.act_as" if target else f"{who}.act_as_end", "user", target.id if target else None,
                {"role": target.role} if target else None)


def _not_gone():
    """«Kimning ko'zi bilan» ro'yxatida yo'qotilgan va o'qishni tugatgan o'quvchilar ko'rinmaydi."""
    return or_(User.role != Role.STUDENT, User.status.is_(None),
               User.status.notin_((StudentStatus.LOST, StudentStatus.ENDED)))


async def role_counts(session: AsyncSession) -> dict[str, int]:
    rows = await session.execute(select(User.role, func.count(User.id)).where(User.is_active.is_(True), _not_gone())
                                 .group_by(User.role))
    counts = {r: int(n) for r, n in rows}
    return {r: counts.get(r, 0) for r in SWITCH_ROLES}


async def people_in_role(session: AsyncSession, role: str, q: str = "", limit: int = 50,
                         offset: int = 0) -> list[User]:
    stmt = select(User).where(User.role == role, User.is_active.is_(True), _not_gone())
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(like), User.tg_username.ilike(like),
                              User.id == (int(q) if q.strip().isdigit() else -1)))
    return list(await session.scalars(stmt.order_by(User.full_name, User.id).offset(offset).limit(limit)))


# ================================================================ o'quvchini o'qituvchiga biriktirish
class NeedDays(ValueError):
    """O'quvchida hali yozilish (paket) yo'q — haftasiga necha kun ekanini so'rash kerak."""


async def teacher_loads(session: AsyncSession) -> dict[int, int]:
    rows = await session.execute(select(Enrollment.teacher_id, func.count(Enrollment.id)).where(
        Enrollment.teacher_id.is_not(None), Enrollment.status != "ended").group_by(Enrollment.teacher_id))
    return {int(t): int(n) for t, n in rows}


def can_assign(actor: User, has_teacher: bool) -> bool:
    """Birinchi biriktirish — administrator ham; almashtirish — rahbar yoki moliya (Umida) qarori."""
    if actor.role in (Role.OWNER, Role.FINANCE):
        return True
    return actor.role == Role.ADMIN and not has_teacher


async def assign_teacher(session: AsyncSession, ctx: Ctx, student: User, teacher: User, actor: User,
                         days: int | None = None, now: datetime | None = None) -> tuple[Enrollment, int]:
    """O'quvchini o'qituvchiga bog'laydi. Qaytaradi (yozilish, o'tkazilgan kelgusi darslar soni).

    Yozilish bo'lmasa — yaratiladi (kurs va haftasiga kunlar kerak). Bor bo'lsa — o'qituvchi almashadi va
    kelgusi rejadagi darslar yangi o'qituvchiga o'tadi (vaqti to'qnashsa — hech narsa o'zgarmaydi).
    """
    from . import lessons
    from .payments import create_enrollment, current_enrollment

    now = now or utcnow()
    if student.role != Role.STUDENT:
        raise ValueError("O'quvchi topilmadi")
    if teacher.role != Role.TEACHER or not teacher.is_active:
        raise ValueError("O'qituvchi topilmadi")
    from .profile import assign_error

    err = await assign_error(session, teacher)
    if err:
        raise ValueError(err)
    enr = await current_enrollment(session, student.id)
    if not can_assign(actor, bool(enr and enr.teacher_id)):
        raise ValueError("O'qituvchini almashtirish — rahbar yoki moliya menejeri qarori")
    if enr is None:
        course = await session.get(Course, student.course_id) if student.course_id else None
        if course is None:
            raise ValueError("O'quvchining kursi ko'rsatilmagan")
        if days is None:
            raise NeedDays("Haftasiga necha kun?")
        if not 1 <= days <= 6:
            raise ValueError("Haftasiga 1–6 kun bo'lishi kerak")
        enr = await create_enrollment(session, ctx, student, course, days, teacher, actor)
        await notify(session, teacher, f"🆕 Yangi o'quvchi: {esc(student.full_name)} — jadval tez orada tuziladi.",
                     dedup=f"assign:{enr.id}:{teacher.id}")
        return enr, 0
    if enr.teacher_id == teacher.id:
        return enr, 0
    future = list(await session.scalars(select(Lesson).where(
        Lesson.enrollment_id == enr.id, Lesson.status == "scheduled", Lesson.starts_at > now)))
    for les in future:
        clash = await lessons.conflicts(session, teacher.id, -1, [les.starts_at], les.duration_min,
                                        exclude_ids={x.id for x in future})
        if clash:
            raise ValueError(f"{teacher.full_name} shu vaqtlarda band — avval jadvalni o'zgartiring "
                             f"(«Jadval tuzish» da o'qituvchini va vaqtni birga tanlang)")
    old = await session.get(User, enr.teacher_id) if enr.teacher_id else None
    enr.teacher_rate_cents = await teacher_rate_for(session, teacher)
    enr.teacher_id = teacher.id
    for les in future:
        les.teacher_id = teacher.id
    await audit(session, actor, "enrollment.assign", "enrollment", enr.id,
                {"from": old.id if old else None, "to": teacher.id, "moved": len(future)})
    await notify(session, teacher, f"🆕 Yangi o'quvchi: {esc(student.full_name)} — {enr.schedule or 'jadval tez orada'}",
                 dedup=f"assign:{enr.id}:{teacher.id}")
    if old:
        await notify(session, old, f"ℹ️ {esc(student.full_name)} boshqa o'qituvchiga o'tkazildi.",
                     dedup=f"unassign:{enr.id}:{old.id}:{teacher.id}")
    return enr, len(future)
