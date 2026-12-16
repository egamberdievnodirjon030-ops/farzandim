"""Dars materiallari botda: o'qituvchi fayl/havola yuboradi va kimga ekanini tanlaydi, o'quvchi menyudan oladi."""
from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...i18n import all_variants, t
from ...models import Material, Role, User
from ...services import materials
from ...services.core import Ctx
from ...textutil import esc
from ..keyboards import STAFF_BUTTONS, MatCb, ikb
from ..middlewares import HasRole

router = Router(name="materials")
TEACHER = HasRole(Role.TEACHER)
FILES = F.document | F.photo | F.audio | F.video | F.voice


class MSt(StatesGroup):
    wait = State()  # fayl yoki havola kutilmoqda
    to = State()  # kimga yuborish tanlanmoqda


def _size(n: int | None) -> str:
    if not n:
        return ""
    return f" · {n / 1024 / 1024:.1f} MB" if n >= 1024 * 1024 else f" · {max(1, n // 1024)} KB"


# ================================================================ o'qituvchi
@router.message(StateFilter(None), F.text == STAFF_BUTTONS["materials"], TEACHER)
async def teacher_materials(message: Message, session: AsyncSession, user: User, state: FSMContext) -> None:
    rows = await materials.visible_for(session, user, limit=10)
    students = await materials.teacher_students(session, user.id)
    lines = ["📚 <b>Dars materiallari</b>"]
    lines += [f"{materials.ICON.get(m.kind, '📄')} {esc(m.title)} → {esc(m.student.full_name) if m.student else 'hammaga'}"
              for m in rows] or ["Hali material yo'q."]
    if not students:
        lines.append("\n⚠️ Sizga hali o'quvchi biriktirilmagan — material yuborish uchun administrator biriktiradi.")
        return await message.answer("\n".join(lines))
    lines.append("\n⬇️ Endi faylni (PDF, Word, rasm, audio, video) yoki havolani shu yerga yuboring. "
                 "Izoh (caption) yozsangiz — material nomi bo'ladi. Bekor: /cancel")
    await state.set_state(MSt.wait)
    await message.answer("\n".join(lines), reply_markup=ikb(
        [[(f"🗑 {m.title[:40]}", MatCb(action="del", id=m.id).pack())] for m in rows[:6]]) if rows else None)


async def _ask_whom(message: Message, session: AsyncSession, user: User, state: FSMContext, data: dict) -> None:
    students = await materials.teacher_students(session, user.id)
    if not students:
        await state.clear()
        return await message.answer("⚠️ Sizga hali o'quvchi biriktirilmagan.")
    await state.set_state(MSt.to)
    await state.update_data(mat=data)
    kb = [[("👥 Hamma o'quvchilarimga", MatCb(action="to", id=0).pack())]]
    kb += [[(f"👤 {u.full_name}", MatCb(action="to", id=u.id).pack())] for u in students[:30]]
    await message.answer(f"«{esc(data['title'])}» — kimga yuboramiz?", reply_markup=ikb(kb))


@router.message(StateFilter(None, MSt.wait), FILES, TEACHER)
async def teacher_file(message: Message, session: AsyncSession, user: User, state: FSMContext) -> None:
    if message.photo:
        kind, f, name = "photo", message.photo[-1], None
    elif message.video:
        kind, f, name = "video", message.video, message.video.file_name
    elif message.audio:
        kind, f, name = "audio", message.audio, message.audio.file_name or message.audio.title
    elif message.voice:
        kind, f, name = "voice", message.voice, None
    else:
        kind, f, name = "document", message.document, message.document.file_name
    title = (message.caption or "").strip() or materials.title_from(name, {"photo": "Rasm", "voice": "Ovozli xabar",
                                                                            "video": "Video", "audio": "Audio"}
                                                                    .get(kind, "Material"))
    await _ask_whom(message, session, user, state, {
        "kind": kind, "file_id": f.file_id, "file_name": name, "mime": getattr(f, "mime_type", None),
        "size": getattr(f, "file_size", None), "title": title[:200]})


@router.message(MSt.wait, F.text, ~F.text.startswith("/"), TEACHER)
async def teacher_link(message: Message, session: AsyncSession, user: User, state: FSMContext) -> None:
    text = message.text.strip()
    url = re.search(r"https?://\S+", text)
    if url:
        title = text.replace(url.group(0), "").strip(" -—:\n") or url.group(0).split("/")[2]
        data = {"kind": "link", "url": url.group(0), "title": title[:200]}
    else:
        data = {"kind": "text", "text": text[:4000], "title": text.split("\n")[0][:60]}
    await _ask_whom(message, session, user, state, data)


@router.callback_query(MatCb.filter(F.action == "to"), MSt.to, TEACHER)
async def teacher_send(cb: CallbackQuery, callback_data: MatCb, session: AsyncSession, ctx: Ctx, user: User,
                       state: FSMContext) -> None:
    data = (await state.get_data()).get("mat")
    await state.clear()
    if not data:
        return await cb.answer("Qaytadan yuboring", show_alert=True)
    student = await session.get(User, callback_data.id) if callback_data.id else None
    try:
        m = await materials.create(session, ctx, user, student, title=data["title"], kind=data["kind"],
                                   tg_file_id=data.get("file_id"), file_name=data.get("file_name"),
                                   mime=data.get("mime"), size=data.get("size"), url=data.get("url"),
                                   text=data.get("text"))
    except ValueError as e:
        return await cb.answer(str(e), show_alert=True)
    ok, total = await materials.deliver(session, ctx, m)
    await cb.answer("✅")
    await cb.message.edit_reply_markup(reply_markup=None)
    who = esc(student.full_name) if student else "hamma o'quvchilaringiz"
    await cb.message.answer(f"✅ «{esc(m.title)}» → {who}. Botda yetkazildi: {ok}/{total}"
                            + ("" if ok == total else " (qolganlari botga kirgach ilovadagi «Materiallar» da ko'radi)")
                            + "\nYana yuborish: «📚 Materiallar»")


@router.callback_query(MatCb.filter(F.action == "del"), HasRole(Role.TEACHER, Role.ADMIN, Role.OWNER))
async def material_delete(cb: CallbackQuery, callback_data: MatCb, session: AsyncSession, ctx: Ctx,
                          user: User) -> None:
    m = await session.get(Material, callback_data.id)
    if m is None or m.deleted_at:
        return await cb.answer("Topilmadi")
    try:
        await materials.remove(session, ctx, m, user)
    except ValueError as e:
        return await cb.answer(str(e), show_alert=True)
    await cb.answer("🗑 O'chirildi")
    await cb.message.answer(f"🗑 «{esc(m.title)}» o'chirildi — o'quvchilar ro'yxatidan ham olib tashlandi.")


# ================================================================ o'quvchi
@router.message(StateFilter(None), F.text.in_(all_variants("m_materials")), HasRole(Role.STUDENT))
async def student_materials(message: Message, session: AsyncSession, user: User) -> None:
    rows = await materials.visible_for(session, user, limit=30)
    if not rows:
        return await message.answer(t("materials_none", user.lang))
    await message.answer(t("materials_list", user.lang), reply_markup=ikb(
        [[(f"{materials.ICON.get(m.kind, '📄')} {m.title[:48]}{_size(m.size)}", MatCb(action="get", id=m.id).pack())]
         for m in rows]))


@router.callback_query(MatCb.filter(F.action == "get"))
async def material_get(cb: CallbackQuery, callback_data: MatCb, session: AsyncSession, ctx: Ctx,
                       user: User | None) -> None:
    m = await session.get(Material, callback_data.id)
    if user is None or m is None or not await materials.can_see(session, user, m):
        return await cb.answer("Topilmadi", show_alert=True)
    await cb.answer()
    from ...services import protect
    from ...services.core import REAL_ACTOR

    real = REAL_ACTOR.get() or user
    if m.author_id != user.id and await protect.teacher_locked(session, real, user):
        return await cb.message.answer("🔒 " + protect.LOCKED_TEXT)
    guard = await protect.downloads_closed(session, real)  # Rahbardan boshqa hamma: saqlab/uzatib bo'lmaydi
    ok = await materials.send_to(session, ctx, m, cb.message.chat.id,
                                 f"{materials.ICON.get(m.kind, '📄')} <b>{esc(m.title)}</b> · {esc(m.author.full_name)}",
                                 protected=guard)
    if guard and await protect.enabled_for(session, real):
        await protect.log(session, user, material=m)
    if not ok:
        await cb.message.answer("❌ Faylni yuborib bo'lmadi — o'qituvchidan qayta yuklashni so'rang.")
