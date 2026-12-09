"""Jonli darslar: sinf bo'yicha jadval (Zoom / Google Meet / Telegram efir havolasi) va yozuvi."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import LiveLesson, User
from ..timeutil import from_local, iso, utcnow
from . import grading as G
from .errors import AppError
from .lms import SUBJECTS, has_access

JOIN_EARLY_MIN = 15


async def upcoming(session: AsyncSession, grade: int | None = None, past_days: int = 14) -> list[LiveLesson]:
    q = select(LiveLesson).where(LiveLesson.starts_at >= utcnow() - timedelta(days=past_days))
    if grade:
        q = q.where((LiveLesson.grade == grade) | LiveLesson.grade.is_(None))
    return list(await session.scalars(q.order_by(LiveLesson.starts_at)))


def state(x: LiveLesson) -> str:
    now = utcnow()
    end = x.starts_at + timedelta(minutes=x.duration_min or 45)
    if now > end:
        return "ended"
    if now >= x.starts_at - timedelta(minutes=JOIN_EARLY_MIN):
        return "live" if now >= x.starts_at else "soon"
    return "planned"


def live_json(x: LiveLesson, viewer: User | None = None, staff: bool = False) -> dict:
    st = state(x)
    allowed = staff or x.is_free or (viewer is not None and has_access(viewer))
    return {"id": x.id, "title": x.title, "description": x.description or "", "grade": x.grade, "subject": x.subject,
            "teacher": x.teacher or "", "starts_at": iso(x.starts_at), "duration_min": x.duration_min,
            "state": st, "is_free": x.is_free, "allowed": allowed,
            # havola faqat dars boshlanishiga 15 daqiqa qolganda (va obuna bo'lsa) beriladi
            "url": (x.url or "") if staff or (allowed and st in ("soon", "live")) else "",
            "recording_url": (x.recording_url or "") if (staff or allowed) else "",
            "has_url": bool(x.url)}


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
    if "recording_url" in f:
        x.recording_url = G.safe_url(f["recording_url"], allow_other=False) or None
    if "is_free" in f:
        x.is_free = bool(f["is_free"])
    await session.flush()
    return x
