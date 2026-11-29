"""Tashqi integratsiyalar: Zoom webhook, CBU valyuta kursi, zaxira nusxa (backup), heartbeat."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import aiohttp
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import UTC, utcnow
from ..models import Course, Lesson, TrialReview, User
from . import ai
from .core import Ctx, get_policy, put_setting
from .lessons import lesson_ref, recording_confirmed
from .tasks import create_task

log = logging.getLogger(__name__)


# ================================================================ Zoom
def zoom_signature_ok(secret: str, timestamp: str | None, body: bytes, signature: str | None) -> bool:
    if not timestamp or not signature:
        return False
    try:
        if abs(datetime.now(UTC).timestamp() - int(timestamp)) > 300:
            return False
    except ValueError:
        return False
    msg = f"v0:{timestamp}:{body.decode()}".encode()
    expected = "v0=" + hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def zoom_url_validation(secret: str, plain_token: str) -> dict:
    return {"plainToken": plain_token,
            "encryptedToken": hmac.new(secret.encode(), plain_token.encode(), hashlib.sha256).hexdigest()}


def _parse_zoom_time(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC).replace(tzinfo=None)


async def _lesson_for_meeting(session: AsyncSession, meeting_id: str, at: datetime) -> Lesson | None:
    teacher = await session.scalar(select(User).where(User.zoom_meeting_id == str(meeting_id).replace(" ", "")))
    if teacher is None:
        return None
    rows = list(await session.scalars(select(Lesson).where(
        Lesson.teacher_id == teacher.id, Lesson.starts_at >= at - timedelta(minutes=75),
        Lesson.starts_at <= at + timedelta(minutes=40),
        Lesson.status.in_(("scheduled", "in_progress", "done", "no_show_student")))))
    return min(rows, key=lambda les: abs((les.starts_at - at).total_seconds()), default=None)


async def handle_zoom_event(session: AsyncSession, ctx: Ctx, event: dict) -> str:
    kind = event.get("event", "")
    payload = event.get("payload") or {}
    obj = payload.get("object") or {}
    meeting_id = str(obj.get("id", ""))
    if kind == "meeting.participant_joined":
        part = obj.get("participant") or {}
        at = _parse_zoom_time(part.get("join_time")) or utcnow()
        les = await _lesson_for_meeting(session, meeting_id, at)
        if les is None:
            return "no_lesson"
        is_host = part.get("id") and part.get("id") == obj.get("host_id")
        if is_host and les.teacher_joined_at is None:
            les.teacher_joined_at = at
            return "teacher_joined"
        return "participant"
    if kind in ("recording.completed", "recording.transcript_completed"):
        at = _parse_zoom_time(obj.get("start_time")) or utcnow()
        les = await _lesson_for_meeting(session, meeting_id, at)
        if les is None:
            return "no_lesson"
        files = obj.get("recording_files") or []
        if kind == "recording.completed":
            await recording_confirmed(session, ctx, les, obj.get("share_url"), None)
        transcript = next((f for f in files if f.get("file_type") == "TRANSCRIPT"), None)
        if les.kind == "trial" and transcript:
            token = payload.get("download_token") or event.get("download_token")
            await review_trial_from_url(session, ctx, les, transcript.get("download_url"), token)
        elif les.kind == "trial" and kind == "recording.completed":
            # Transkript keyinroq keladi; kelmasa (o'zbekcha dars) — scheduler qo'lda tekshiruv yaratadi
            pass
        return "recording"
    return "ignored"


async def review_trial_from_url(session: AsyncSession, ctx: Ctx, les: Lesson, url: str | None,
                                token: str | None) -> None:
    rv = await session.scalar(select(TrialReview).where(TrialReview.lesson_id == les.id))
    if rv is None:
        rv = TrialReview(lesson_id=les.id)
        session.add(rv)
    if not url:
        rv.status = "no_transcript"
        return
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as http:
            params = {"access_token": token} if token else None
            async with http.get(url, params=params) as r:
                r.raise_for_status()
                vtt = await r.text()
    except Exception:  # noqa: BLE001
        log.exception("zoom transcript download failed")
        rv.status = "failed"
        return
    await review_trial_text(session, ctx, les, rv, vtt)


async def review_trial_text(session: AsyncSession, ctx: Ctx, les: Lesson, rv: TrialReview, vtt: str) -> None:
    talk = ai.parse_vtt(vtt)
    rv.student_talk_pct = talk.share(les.teacher.full_name)
    policy = await get_policy(session)
    prices = {c.name: c.price_cents for c in await session.scalars(select(Course).where(Course.active.is_(True)))}
    res = await ai.review_trial(ctx, talk.text, prices, policy)
    if res is None:
        rv.status = "failed" if ctx.config.ai_enabled else "no_ai"
        text = (f"🎙 Sinov darsi: {les.student.full_name}. O'quvchi gapirish ulushi: {rv.student_talk_pct}%. "
                f"AI tahlili bajarilmadi — qo'lda tekshiring.")
    else:
        rv.status = "done"
        rv.result = res
        rv.summary = res.get("summary_uz")
        text = f"{les.student.full_name} — " + ai.format_review(res, rv.student_talk_pct)
        if res.get("contact_exchange", {}).get("detected"):
            await create_task(session, ctx, title=f"Sinov darsida kontakt almashinuvi: {les.teacher.full_name}",
                              body=res["contact_exchange"].get("evidence"), group="D", kind="contact", severity="red",
                              ref=lesson_ref(les), student_id=les.student_id, dedup_key=f"trialcontact:{les.id}")
    await create_task(session, ctx, title=f"Sinov AI tekshiruvi: {les.student.full_name}", body=text[:3500],
                      group="C", kind="trial_review", ref=lesson_ref(les), student_id=les.student_id,
                      dedup_key=f"trialreview:{les.id}")


async def pending_trial_reviews(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    """6 soatda transkript kelmagan sinov darslari — administratorga qo'lda tekshiruv."""
    now = now or utcnow()
    n = 0
    rows = await session.execute(select(TrialReview, Lesson).join(Lesson, Lesson.id == TrialReview.lesson_id)
                                 .where(TrialReview.status == "pending", Lesson.ended_at < now - timedelta(hours=6)))
    for rv, les in rows:
        rv.status = "no_transcript"
        await create_task(session, ctx, title=f"Sinov darsini qo'lda tekshirish: {les.student.full_name}",
                          body="Transkript yo'q (Zoom o'zbek tilini tanimaydi yoki yozuv yoqilmagan). Yozuvni ko'rib, "
                               "8 bosqich, kontakt, narx/chegirma bo'yicha xulosa yozing.",
                          group="C", kind="trial_review", ref=lesson_ref(les), student_id=les.student_id,
                          dedup_key=f"trialreview:{les.id}", now=now)
        n += 1
    return n


# ================================================================ valyuta kursi (O'zbekiston Markaziy banki)
CBU_URL = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/"


async def update_fx(session: AsyncSession) -> float | None:
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http:
            async with http.get(CBU_URL) as r:
                r.raise_for_status()
                data = json.loads(await r.text())
        rate = float(data[0]["Rate"])
        await put_setting(session, "fx_usd_uzs", {"rate": rate, "date": data[0].get("Date"), "source": "cbu"})
        return rate
    except Exception:  # noqa: BLE001
        log.exception("CBU kursini olish muvaffaqiyatsiz")
        return None


# ================================================================ backup
async def make_backup(ctx: Ctx) -> Path | None:
    """SQLite — fayl nusxasi; PostgreSQL — pg_dump. Fayl dasturchiga Telegram orqali yuboriladi."""
    url = ctx.config.database_url
    out_dir = Path(ctx.config.backup_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{utcnow():%Y%m%d_%H%M}"
    try:
        if url.startswith("sqlite"):
            src = url.split("///", 1)[1]
            if not os.path.exists(src):
                return None
            dst = out_dir / f"lisan_{stamp}.db"
            import sqlite3

            with sqlite3.connect(src) as a, sqlite3.connect(dst) as b:
                a.backup(b)
            return dst
        if url.startswith("postgresql") and shutil.which("pg_dump"):
            dst = out_dir / f"lisan_{stamp}.sql.gz"
            pg_url = url.replace("+asyncpg", "")
            with open(dst, "wb") as f:
                p1 = subprocess.Popen(["pg_dump", "--no-owner", pg_url], stdout=subprocess.PIPE)
                p2 = subprocess.Popen(["gzip", "-9"], stdin=p1.stdout, stdout=f)
                p1.stdout.close()
                p2.communicate(timeout=600)
                p1.wait(timeout=600)
            return dst if p1.returncode == 0 else None
    except Exception:  # noqa: BLE001
        log.exception("backup failed")
    return None


def prune_backups(ctx: Ctx, keep: int = 14) -> None:
    files = sorted(Path(ctx.config.backup_dir).glob("lisan_*"))
    for f in files[:-keep]:
        f.unlink(missing_ok=True)


async def heartbeat(ctx: Ctx) -> None:
    """healthchecks.io kabi tashqi xizmat: ping kelmay qolsa Nodirga SMS/email yuboradi.

    Bot to'xtasa o'zi xabar yubora olmaydi — shuning uchun tashqi "dead man's switch" kerak.
    """
    if not ctx.config.healthcheck_url:
        return
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as http:
            async with http.get(ctx.config.healthcheck_url):
                pass
    except Exception:  # noqa: BLE001
        log.warning("heartbeat failed")

