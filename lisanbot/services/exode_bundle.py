"""Kod bilan birga keladigan Exode kurslari (``lisanbot/data/exode/*.json.gz``).

Server yangilanib bot ishga tushganda har bir fayl **bir marta** Ta'lim bo'limiga ko'chiriladi — fon ishida, rasm,
audio va PDF'lar Exode serveridan yuklab olinadi (holati panelda: Kurslar → «Exode'dan ko'chirish»). Natija
``Setting["exode_bundle"]`` ga yoziladi: kurs keyin o'chirilsa ham qaytadan qo'shilmaydi; shu kurs avval qo'lda
ko'chirilgan bo'lsa — ikkinchi nusxa yaratilmaydi.

Kurs e'lon qilingan holda tushadi, lekin faqat o'z yo'nalishi o'quvchilariga ko'rinadi (``BUNDLES``): yo'nalish
topilmasa — avtomatik ruxsat o'chiq, rahbar kursni kimga ochishni o'zi tanlaydi.
"""
from __future__ import annotations

import asyncio
import gzip
import json
import logging
import re
from pathlib import Path
from typing import Any

from sqlalchemy import select

from ..domain.timeutil import utcnow
from ..models import Course, LmsCourse, Role, Setting, User
from . import course_packs
from . import exode as X

log = logging.getLogger(__name__)
BUNDLE_DIR = Path(__file__).resolve().parent.parent / "data" / "exode"
STATE_KEY = "exode_bundle"

# fayl → platformadagi yo'nalish (Course.code): kursni faqat shu yo'nalish o'quvchilari ko'radi
BUNDLES: dict[str, dict] = {
    "english_for_us_citizenship.json.gz": {"platform_course": "citizenship"},
    "boshlangich_speaking.json.gz": {"platform_course": "general"},  # Boshlang'ich Speaking → General English
}

# Exode'dagi kontent xatolari tuzatmasi: savol matni → to'g'ri variant matni (Exode'da to'g'ri javob belgilanmagan)
FIXES: dict[str, str] = {
    "Who has the power to print money": "Only the U.S. government",  # ENGLISH FOR U.S CITIZENSHIP
    "Information question about destination": "Where are you going",  # Boshlang'ich Speaking, «Texting on the run»
}


def _norm(text: Any) -> str:
    return " ".join(re.sub(r"[^\w']+", " ", str(text or "")).lower().split())


_FIXES = {_norm(k): _norm(v) for k, v in FIXES.items()}


def _fix_task(task: Any) -> None:
    if not isinstance(task, dict):
        return
    right = _FIXES.get(_norm(task.get("title")))
    q = task.get("question") if isinstance(task.get("question"), dict) else {}
    variants = [v for v in q.get("variants") or [] if isinstance(v, dict)]
    if right and any(_norm(v.get("text")) == right for v in variants):  # variant topilmasa — tegmaymiz
        for v in variants:
            v["correct"] = _norm(v.get("text")) == right


def apply_fixes(payload: dict) -> dict:
    for pr in (payload.get("practices") or {}).values():
        for v in (pr or {}).get("variants") or []:
            for t in (v or {}).get("tasks") or []:
                _fix_task(t.get("task") if isinstance(t, dict) and isinstance(t.get("task"), dict) else t)
    for lesson in (payload.get("lessons") or {}).values():
        for b in (lesson or {}).get("blocks") or []:
            if isinstance(b, dict) and isinstance(b.get("content"), dict):
                _fix_task(b["content"].get("task"))
    return payload


def load(path: Path) -> dict:
    payload = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8-sig"))
    return apply_fixes(payload)


async def _state(ctx) -> dict:
    async with ctx.sessionmaker() as s:
        row = await s.get(Setting, STATE_KEY)
        return dict(row.value) if row and isinstance(row.value, dict) else {}


async def _mark(ctx, name: str, info: dict) -> None:
    async with ctx.sessionmaker() as s:
        row = await s.get(Setting, STATE_KEY)
        value = dict(row.value) if row and isinstance(row.value, dict) else {}
        value[name] = dict(info, at=utcnow().isoformat(timespec="seconds") + "Z")
        if row is None:
            s.add(Setting(key=STATE_KEY, value=value))
        else:
            row.value = value
            row.updated_at = utcnow()
        await s.commit()


async def run(ctx, folder: Path = BUNDLE_DIR, *, media: bool = True) -> list[str]:
    """Hali ko'chirilmagan fayllarni ko'chiradi. Qaytaradi: qo'shilgan kurslar nomi."""
    files = sorted(folder.glob("*.json.gz")) if folder.is_dir() else []
    done = await _state(ctx) if files else {}
    files = [f for f in files if f.name not in done]
    if not files:
        return []
    async with ctx.sessionmaker() as s:
        owner = await s.scalar(select(User).where(User.role == Role.OWNER, User.is_active.is_(True))
                               .order_by(User.id).limit(1))
    if owner is None:
        log.info("Exode kurslari: rahbar (owner) hali yo'q — keyingi ishga tushishda ko'chiriladi")
        return []
    added: list[str] = []
    for f in files:
        try:
            payload = load(f)
            sources = [f"exode:{X._g(c, 'id', 'courseId')}" for c in X.courses_from_payload(payload)]
        except Exception:
            log.exception("Exode kursi fayli o'qilmadi: %s", f.name)
            continue
        meta = BUNDLES.get(f.name, {})
        async with ctx.sessionmaker() as s:
            old = await s.scalar(select(LmsCourse.id).where(LmsCourse.source.in_(sources)).limit(1))
            pc = (await s.scalar(select(Course.id).where(Course.code == meta["platform_course"]))
                  if meta.get("platform_course") else None)
        if old is not None:  # avval qo'lda ko'chirilgan — ikkinchi nusxa kerak emas
            await _mark(ctx, f.name, {"course_ids": [old], "skipped": True})
            continue
        fields = {"platform_course_id": pc, "auto_access": True} if pc else {"auto_access": False}
        log.info("Exode kursi ko'chirilmoqda: %s", f.name)
        res = await X.run_job(ctx, owner.id, payload, publish=True, media=media, course_fields=fields)
        if not res.get("created"):
            log.warning("Exode kursi ko'chirilmadi (%s) — keyingi ishga tushishda qayta uriniladi: %s",
                        f.name, res.get("skipped"))
            continue
        await _mark(ctx, f.name, {"course_ids": [c["id"] for c in res["created"]], "counts": res["counts"],
                                  "warnings": len(res["warnings"])})
        added += [c["title"] for c in res["created"]]
        log.info("Exode kursi qo'shildi: %s — %s", ", ".join(c["title"] for c in res["created"]), res["counts"])
    return added


async def _safe_run(ctx) -> None:
    try:
        await run(ctx)
    except Exception:  # bot ishlashda davom etsin
        log.exception("Exode kurslarini ko'chirishda xato")
    await course_packs.safe_run(ctx)  # kurs paketlari Exode kurslaridan keyin: ular shu kurslarni to'ldiradi


def start(ctx) -> asyncio.Task | None:
    """Bot ishga tushganda: ko'chiriladigan fayl yoki kurs paketi bo'lsa — fon ishini boshlaydi."""
    bundles = BUNDLE_DIR.is_dir() and any(BUNDLE_DIR.glob("*.json.gz"))
    if not (bundles or course_packs.available()) or X.is_running(ctx):
        return None
    task = asyncio.create_task(_safe_run(ctx))
    ctx.extra["exode_task"] = task
    return task
