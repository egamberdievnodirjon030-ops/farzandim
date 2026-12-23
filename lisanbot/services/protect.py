"""Materiallar himoyasi: o'qituvchi va o'quvchi platforma materiallarini faqat ko'radi.

Brauzer operatsion tizimning skrinshoti, ekran yozuvi yoki Zoom/Meet ekran ulashishini 100% to'sa olmaydi.
Shuning uchun himoya qatlamlari:

* yuklab olish yo'q — fayl havolasi «faqat ko'rish» (``:v``) bilan imzolanadi, server ``dl`` va Word/Excel kabi
  brauzerda ochilmaydigan fayllarni bermaydi (ular botda himoyalangan xabar bo'lib keladi: saqlash/uzatish yo'q);
* ekranda ism + ID + vaqt belgisi (suv belgisi) — ekran ulashilsa ham, yozib olinsa ham, kim tarqatgani ko'rinadi;
* ko'rishlar va skrinshotga urinishlar jurnali — darsdan tashqari ochilganlari belgilanadi (rahbar ko'radi).

Kim himoyalanadi: yuklab olish faqat Rahbarda — qolgan hamma faqat ko'radi. Suv belgisi va jurnal: o'qituvchi
va o'quvchi. O'qituvchi kurs va kutubxona materiallarini faqat dars vaqtida ochadi
(``teacher_materials_lesson_only``). Rahbar o'qituvchi sifatida kirsa — himoyalanmaydi (haqiqiy rol hisoblanadi).
Siyosatdagi ``protect_materials`` bilan hammasi o'chiriladi.
"""
from __future__ import annotations

from contextvars import ContextVar
from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import ContentView, Lesson, Material, Role, User
from .core import get_policy
from .perms import can

GUARDED_ROLES = (Role.TEACHER, Role.STUDENT)
# Brauzer o'zi ko'rsata oladigan turlar — «faqat ko'rish» havolasi shularga beriladi
VIEW_TYPES = ("video", "audio", "image", "pdf")
EVENTS = ("view", "shot", "print")
LESSON_PAD = timedelta(minutes=20)  # dars oldidan/keyin tayyorgarlik vaqti ham «darsda» hisoblanadi
DEDUP = timedelta(minutes=10)  # bir xil ko'rishni qayta-qayta yozmaslik uchun

# So'rov davomida: himoyalangan foydalanuvchi id (yoki None). API kirish nuqtasida o'rnatiladi.
GUARD: ContextVar[int | None] = ContextVar("MATERIAL_GUARD", default=None)
# So'rov davomida: yuklab olish yopiqmi (Rahbardan boshqa hamma uchun). API kirish nuqtasida o'rnatiladi.
NO_DOWNLOAD: ContextVar[bool] = ContextVar("MATERIAL_NO_DOWNLOAD", default=False)
LOCKED_TEXT = "Materiallar faqat dars vaqtida ochiladi (darsdan 20 daqiqa oldin va dars davomida)"


async def enabled_for(session: AsyncSession, real: User) -> bool:
    """Shu odam (haqiqiy roli bo'yicha) uchun himoya yoqilganmi."""
    if real.role not in GUARDED_ROLES or can(real, "materials.download"):
        return False
    return bool((await get_policy(session)).protect_materials)


async def downloads_closed(session: AsyncSession, real: User) -> bool:
    """Yuklab olish faqat Rahbarda (va u alohida ruxsat bergan xodimda). Boshqa hamma — faqat ko'radi."""
    if can(real, "materials.download"):
        return False
    return bool((await get_policy(session)).protect_materials)


async def teacher_locked(session: AsyncSession, real: User, user: User) -> bool:
    """O'qituvchi platforma materiallarini (kurslar, kutubxona) faqat dars vaqtida ochadi."""
    if real.role != Role.TEACHER or can(real, "materials.anytime"):
        return False
    pol = await get_policy(session)
    if not (pol.protect_materials and pol.teacher_materials_lesson_only):
        return False
    return not await in_lesson(session, user.id)


def view_only(m: Material, uid: int | None = None) -> bool:
    """Joriy so'rovda shu material faqat ko'rish uchunmi (yuklab olish yo'q)."""
    if NO_DOWNLOAD.get():
        return True
    uid = GUARD.get() if uid is None else uid
    return uid is not None and m.author_id != uid


def mark(user: User) -> str:
    return f"Lisan Academy · {user.full_name} · ID {user.id}"


async def in_lesson(session: AsyncSession, user_id: int, at=None) -> bool:
    """Shu payt (± tayyorgarlik vaqti) odamning platformada darsi bormi (o'qituvchi yoki o'quvchi sifatida)."""
    at = at or utcnow()
    rows = await session.scalars(select(Lesson).where(
        or_(Lesson.teacher_id == user_id, Lesson.student_id == user_id),
        Lesson.status.not_in(("cancelled",)),
        Lesson.starts_at <= at + LESSON_PAD, Lesson.starts_at >= at - timedelta(hours=4) - LESSON_PAD))
    return any(x.starts_at - LESSON_PAD <= at <= x.starts_at + timedelta(minutes=x.duration_min or 60) + LESSON_PAD
               for x in rows)


async def log(session: AsyncSession, user: User, *, event: str = "view", material: Material | None = None,
              lms_lesson_id: int | None = None, title: str = "") -> ContentView | None:
    """Jurnalga yozadi (10 daqiqada bir xil yozuv takrorlanmaydi). Kimni yozish kerakligini chaqiruvchi hal qiladi."""
    if event not in EVENTS:
        raise ValueError("Hodisa noto'g'ri")
    since = utcnow() - DEDUP
    q = select(ContentView.id).where(ContentView.user_id == user.id, ContentView.event == event, ContentView.at >= since)
    if material is not None:
        q = q.where(ContentView.material_id == material.id)
    elif lms_lesson_id is not None:
        q = q.where(ContentView.lms_lesson_id == lms_lesson_id)
    else:
        q = q.where(ContentView.material_id.is_(None), ContentView.lms_lesson_id.is_(None))
    if await session.scalar(q.limit(1)):
        return None
    row = ContentView(user_id=user.id, material_id=material.id if material else None, lms_lesson_id=lms_lesson_id,
                      title=(title or (material.title if material else ""))[:200], event=event,
                      in_lesson=await in_lesson(session, user.id))
    session.add(row)
    return row


async def journal(session: AsyncSession, days: int = 7, user_id: int | None = None, only: str = "") -> dict:
    """Rahbar uchun: kim nimani qachon ochgani, darsdan tashqari ko'rishlar va skrinshotga urinishlar."""
    since = utcnow() - timedelta(days=max(1, min(int(days or 7), 90)))
    q = select(ContentView).where(ContentView.at >= since)
    if user_id:
        q = q.where(ContentView.user_id == user_id)
    if only == "outside":
        q = q.where(ContentView.in_lesson.is_(False), ContentView.event == "view")
    elif only == "shot":
        q = q.where(ContentView.event.in_(("shot", "print")))
    rows = list(await session.scalars(q.order_by(ContentView.at.desc()).limit(300)))
    agg = await session.execute(
        select(ContentView.user_id, ContentView.event, ContentView.in_lesson, func.count())
        .where(ContentView.at >= since).group_by(ContentView.user_id, ContentView.event, ContentView.in_lesson))
    people: dict[int, dict] = {}
    for uid, ev, inl, n in agg:
        p = people.setdefault(uid, {"views": 0, "outside": 0, "shots": 0})
        if ev == "view":
            p["views"] += n
            p["outside"] += 0 if inl else n
        else:
            p["shots"] += n
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(list(people))))} if people else {}
    summary = sorted(({"id": uid, "name": users[uid].full_name, "role": users[uid].role, **v}
                      for uid, v in people.items() if uid in users),
                     key=lambda x: (-x["shots"], -x["outside"], -x["views"]))
    return {"days": (utcnow() - since).days, "summary": summary, "items": [{
        "id": r.id, "at": r.at.isoformat(timespec="seconds") + "Z", "event": r.event, "in_lesson": r.in_lesson,
        "title": r.title, "material_id": r.material_id, "lms_lesson_id": r.lms_lesson_id,
        "user": {"id": r.user_id, "name": r.user.full_name, "role": r.user.role}} for r in rows]}
