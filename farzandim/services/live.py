"""Jonli darslar: sinf bo'yicha jadval va yozuvi.

Ikki xil: ilova ichidagi video xona (``url`` bo'sh — ``web/room.py``) yoki tashqi havola (Zoom / Google Meet).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import LiveLesson, User
from ..timeutil import from_local, iso, utcnow
from . import grading as G
from .errors import AppError
from .lms import SUBJECTS, has_access

JOIN_EARLY_MIN = 15  # o'quvchi darsga shuncha daqiqa oldin kira oladi
HOST_EARLY_MIN = 60  # o'qituvchi xonani oldindan ochib tayyorlanishi mumkin
LATE_MIN = 60  # dars vaqti tugagach ham shuncha daqiqa (o'qituvchi yakunlamagan bo'lsa) davom etishi mumkin


async def upcoming(session: AsyncSession, grade: int | None = None, past_days: int = 14) -> list[LiveLesson]:
    q = select(LiveLesson).where(LiveLesson.starts_at >= utcnow() - timedelta(days=past_days))
    if grade:
        q = q.where((LiveLesson.grade == grade) | LiveLesson.grade.is_(None))
    return list(await session.scalars(q.order_by(LiveLesson.starts_at)))


def state(x: LiveLesson) -> str:
    now = utcnow()
    end = x.starts_at + timedelta(minutes=x.duration_min or 45)
    if x.ended_at is not None:
        return "ended"
    if x.started_at is not None and not x.url and now <= end + timedelta(minutes=LATE_MIN):
        return "live"  # o'qituvchi xonada darsni boshladi (vaqtidan oldin yoki cho'zilgan bo'lsa ham)
    if now > end:
        return "ended"
    if now >= x.starts_at - timedelta(minutes=JOIN_EARLY_MIN):
        return "live" if now >= x.starts_at else "soon"
    return "planned"


def is_room(x: LiveLesson) -> bool:
    return not x.url


def room_role(user: User, x: LiveLesson, now: datetime | None = None) -> str:
    """Video xonadagi rol: ``teacher`` (xodim — xonani boshqaradi) yoki ``student``. Mumkin bo'lmasa — AppError."""
    now = now or utcnow()
    if not is_room(x):
        raise AppError("Bu dars tashqi havola orqali o'tadi")
    if x.ended_at is not None:
        raise AppError("Dars yakunlangan")
    end = x.starts_at + timedelta(minutes=(x.duration_min or 45) + LATE_MIN)
    if user.is_staff:
        if now < x.starts_at - timedelta(minutes=HOST_EARLY_MIN):
            raise AppError(f"Xonani dars boshlanishidan {HOST_EARLY_MIN} daqiqa oldin ochish mumkin")
        if now > end and x.started_at is None:
            raise AppError("Dars vaqti o'tib ketgan")
        return "teacher"
    if user.role != "student":
        raise AppError("Darsga farzand nomidan kiriladi", 403)
    if x.grade and user.grade and x.grade != user.grade:
        raise AppError("Bu dars boshqa sinf uchun", 403)
    if not (x.is_free or has_access(user)):
        raise AppError("Bu dars obuna bilan ochiladi", 402)
    if now < x.starts_at - timedelta(minutes=JOIN_EARLY_MIN):
        raise AppError(f"Darsga boshlanishidan {JOIN_EARLY_MIN} daqiqa oldin kirish mumkin")
    if now > end:
        raise AppError("Dars vaqti o'tib ketgan")
    return "student"


def live_json(x: LiveLesson, viewer: User | None = None, staff: bool = False, recording: dict | None = None) -> dict:
    st = state(x)
    allowed = staff or x.is_free or (viewer is not None and has_access(viewer))
    return {"id": x.id, "title": x.title, "description": x.description or "", "grade": x.grade, "subject": x.subject,
            "teacher": x.teacher or "", "starts_at": iso(x.starts_at), "duration_min": x.duration_min,
            "state": st, "is_free": x.is_free, "allowed": allowed, "room": is_room(x),
            "started": x.started_at is not None,
            # tashqi havola faqat dars boshlanishiga 15 daqiqa qolganda (va obuna bo'lsa) beriladi
            "url": (x.url or "") if staff or (allowed and st in ("soon", "live")) else "",
            "recording_url": (x.recording_url or "") if (staff or allowed) else "",
            # ilova ichidagi xonada yozib olingan dars (imzolangan havola)
            "recording": recording if (staff or allowed) else None,
            "has_url": bool(x.url)}


async def live_items(session: AsyncSession, cfg, rows: list[LiveLesson], viewer: User, staff: bool = False) -> list[dict]:
    from . import media as MD

    out = []
    for x in rows:
        rec = MD.describe(cfg, await MD.get_media(session, x.recording_media_id)) if x.recording_media_id else None
        out.append(live_json(x, viewer, staff, rec))
    return out


def _parse_local(value: str, tz: str) -> datetime:
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", ""))
    except ValueError:
        raise AppError("Sana va vaqtni kiriting") from None
    return from_local(dt.replace(tzinfo=None), tz)


async def save(session: AsyncSession, tz: str, actor: User, fields: dict, x: LiveLesson | None = None) -> LiveLesson:
    if not actor.is_staff:
        raise AppError("Jonli darsni xodim qo'shadi", 403)
    f = fields or {}
    title = G.clean_str(f.get("title", x.title if x else ""), 200)
    if not title:
        raise AppError("Dars mavzusini kiriting")
    if x is None:
        if not f.get("starts_at"):
            raise AppError("Boshlanish vaqtini kiriting")
        x = LiveLesson(title=title, starts_at=_parse_local(f["starts_at"], tz), created_by=actor.id)
        session.add(x)
    x.title = title
    if f.get("starts_at"):
        x.starts_at = _parse_local(f["starts_at"], tz)
        if x.ended_at is not None and x.starts_at > x.ended_at:  # yangi sanaga ko'chirildi — xona qayta ochiladi
            x.started_at = x.ended_at = None
    if "description" in f:
        x.description = G.clean_str(f["description"], 3000) or None
    if "grade" in f:
        x.grade = G.clamp_int(f["grade"], 1, 11, None) if f["grade"] not in (None, "", 0, "0") else None
    if "subject" in f:
        x.subject = f["subject"] if f["subject"] in SUBJECTS else None
    if "teacher" in f:
        x.teacher = G.clean_str(f["teacher"], 120) or None
    if "duration_min" in f:
        x.duration_min = G.clamp_int(f["duration_min"], 10, 300, 45)
    if "url" in f:
        x.url = G.safe_url(f["url"], allow_other=False) or None
    if f.get("room") is True:
        x.url = None  # ilova ichidagi video xona
    elif f.get("room") is False and not x.url:
        raise AppError("Zoom / Google Meet havolasini kiriting (yoki «Farzandim video xonasi»ni tanlang)")
    if "recording_url" in f:
        x.recording_url = G.safe_url(f["recording_url"], allow_other=False) or None
    if "is_free" in f:
        x.is_free = bool(f["is_free"])
    await session.flush()
    return x
