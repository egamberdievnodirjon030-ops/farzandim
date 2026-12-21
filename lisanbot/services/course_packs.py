"""Kod bilan keladigan kurs paketlari: ``lisanbot/data/packs/<nom>/pack.json`` + ``media/`` (rasmlar).

Paketlar ``scripts/build_course_packs.py`` bilan yasaladi. Bot ishga tushganda (Exode kurslaridan keyin, o'sha fon
ishida) har bir paket **bir marta** qo'llanadi, natija ``Setting["course_packs"]`` ga yoziladi:

- ``kind: "fill"`` — mavjud kursning (``target.source``) **bo'sh** darslarini to'ldiradi. Kontenti bor (blok yoki
  mashqi bor) darsga tegilmaydi; topilmagan modul/dars yaratiladi; ``publish_modules`` dagi qoralama modullar e'lon
  qilinadi. Kurs hali yo'q bo'lsa — paket belgilanmaydi, keyingi ishga tushishda yana tekshiriladi.
- ``kind: "course"`` — yangi kurs (``source`` bo'yicha bir marta), e'lon qilingan, o'z yo'nalishiga
  (``platform_course``) avtomatik ochiq. Shu ``source`` li kurs bor bo'lsa — ikkinchi nusxa yaratilmaydi.

Rasmlar Ta'lim kutubxonasiga (``Material``, papka — paket nomi) bir marta ko'chiriladi (``source = pack:<nom>/<fayl>``).
O'quvchilarga yashirin audio bloklar — audio fayli hali yo'q joylar: muharrir faylni tanlab, ko'rinadigan qiladi.
"""
from __future__ import annotations

import json
import logging
import mimetypes
import re
import shutil
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import (
    Course,
    LmsBlock,
    LmsCourse,
    LmsLesson,
    LmsModule,
    LmsTask,
    Material,
    Role,
    Setting,
    User,
)
from . import lms as L
from . import materials as MS
from .core import audit

log = logging.getLogger(__name__)
PACK_DIR = Path(__file__).resolve().parent.parent / "data" / "packs"
STATE_KEY = "course_packs"


def available(folder: Path = PACK_DIR) -> list[Path]:
    return sorted(p for p in folder.iterdir() if (p / "pack.json").is_file()) if folder.is_dir() else []


def load(folder: Path) -> dict:
    pack = json.loads((folder / "pack.json").read_text("utf-8"))
    if pack.get("format") != "lisan-pack" or pack.get("kind") not in ("fill", "course"):
        raise ValueError(f"noma'lum paket: {folder.name}")
    return pack


def _norm(text: Any) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", str(text or "")).lower().split())


class Writer:
    """Paket darslarini yozadi; rasmlarni kutubxonaga bir marta ko'chiradi."""

    def __init__(self, ctx, actor: User, folder: Path, name: str) -> None:
        self.ctx, self.actor, self.folder, self.name = ctx, actor, folder, name
        self.root = Path(ctx.config.materials_dir)
        self.counts = {"lessons": 0, "blocks": 0, "tasks": 0, "media": 0, "kept": 0, "missing_audio": 0}
        self.missing: list[str] = []

    async def material(self, session: AsyncSession, rel: str) -> int | None:
        src = (self.folder / rel).resolve()
        if self.folder.resolve() not in src.parents or not src.is_file():
            log.warning("Kurs paketi %s: fayl topilmadi %s", self.name, rel)
            return None
        key = f"pack:{self.name}/{rel}"[:1000]
        old = await session.scalar(select(Material.id).where(Material.source == key, Material.deleted_at.is_(None),
                                                             Material.file_path.is_not(None)).limit(1))
        if old:
            return old
        disk = MS.new_disk_name(src.name)
        dest = self.root / disk
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        mime = mimetypes.guess_type(src.name)[0] or "application/octet-stream"
        kind = ("photo" if mime.startswith("image/") else "audio" if mime.startswith("audio/")
                else "video" if mime.startswith("video/") else "document")
        m = Material(author_id=self.actor.id, library=True, folder=self.name[:120], public=False, kind=kind,
                     title=MS.title_from(src.name, "Rasm"), file_path=disk, file_name=src.name[:200], mime=mime[:100],
                     size=src.stat().st_size, source=key)
        session.add(m)
        await session.flush()
        self.counts["media"] += 1
        return m.id

    async def lesson(self, session: AsyncSession, x: LmsLesson, ld: dict) -> None:
        await L.update_lesson(session, self.actor, x, dict(ld.get("practice") or {}, status="published"))
        for spec in ld.get("blocks") or []:
            data = dict(spec.get("data") or {})
            if spec.get("file"):
                mid = await self.material(session, spec["file"])
                if not mid:
                    continue
                data["material_id"] = mid
            b = await L.create_block(session, self.actor, x, spec["type"], data=data)
            b.visible = bool(spec.get("visible", True))
            self.counts["blocks"] += 1
            if spec.get("audio"):
                self.counts["missing_audio"] += 1
                self.missing.append(str(spec["audio"]))
        for td in ld.get("tasks") or []:
            await L.create_task(session, self.actor, x, td["type"], title=td.get("title") or "",
                                data=td.get("data") or {}, points=td.get("points") or 1,
                                explanation=td.get("explanation") or "")
            self.counts["tasks"] += 1
        self.counts["lessons"] += 1


async def _has_content(session: AsyncSession, lesson_id: int) -> bool:
    blocks = await session.scalar(select(func.count()).select_from(LmsBlock).where(LmsBlock.lesson_id == lesson_id))
    tasks = await session.scalar(select(func.count()).select_from(LmsTask).where(LmsTask.lesson_id == lesson_id))
    return bool(blocks or tasks)


async def apply_fill(session: AsyncSession, w: Writer, pack: dict) -> dict | None:
    """Mavjud kursning bo'sh darslarini to'ldiradi. Kurs yo'q bo'lsa — None (keyinroq qayta uriniladi)."""
    c = await session.scalar(select(LmsCourse).where(LmsCourse.source == pack["target"]["source"]).limit(1))
    if c is None:
        return None
    modules = list(await session.scalars(select(LmsModule).where(LmsModule.course_id == c.id)
                                         .order_by(LmsModule.position, LmsModule.id)))
    for md in pack["modules"]:
        m = next((x for x in modules if _norm(x.title) == _norm(md["title"])), None)
        if m is None:
            m = await L.create_module(session, w.actor, c, md["title"])
            modules.append(m)
        lessons = list(await session.scalars(select(LmsLesson).where(LmsLesson.module_id == m.id)
                                             .order_by(LmsLesson.position, LmsLesson.id)))
        titles = {_norm(ld["title"]) for ld in md["lessons"]}
        for ld in md["lessons"]:
            x = next((y for y in lessons if _norm(y.title) == _norm(ld["title"])), None)
            n = ld.get("n")
            if x is None and isinstance(n, int) and 0 < n <= len(lessons) \
                    and _norm(lessons[n - 1].title) not in titles:  # nomi biroz boshqacha — o'rni bo'yicha
                x = lessons[n - 1]
            if x is None:
                x = await L.create_lesson(session, w.actor, m, ld["title"])
                lessons.append(x)
            elif await _has_content(session, x.id):
                w.counts["kept"] += 1  # kimdir allaqachon to'ldirgan — tegmaymiz
                continue
            await w.lesson(session, x, ld)
    published = []
    wanted = {_norm(t) for t in pack.get("publish_modules") or []}
    for m in modules:
        if _norm(m.title) in wanted and m.status == "draft":
            m.status = "published"
            published.append(m.title)
    c.updated_at = utcnow()
    await audit(session, w.actor, "lms.pack.fill", "lms_course", c.id, {"pack": w.name, **w.counts})
    return {"course_id": c.id, "published_modules": published}


async def apply_course(session: AsyncSession, w: Writer, pack: dict) -> dict:
    old = await session.scalar(select(LmsCourse.id).where(LmsCourse.source == pack["source"]).limit(1))
    if old is not None:
        return {"course_id": old, "skipped": True}
    pc = (await session.scalar(select(Course.id).where(Course.code == pack["platform_course"]))
          if pack.get("platform_course") else None)
    fields = dict(pack.get("fields") or {}, status="published")
    fields.update({"platform_course_id": pc, "auto_access": True} if pc else {"auto_access": False})
    c = await L.create_course(session, w.actor, pack["title"], fields)
    c.source = pack["source"]
    for m in list(await session.scalars(select(LmsModule).where(LmsModule.course_id == c.id))):
        await session.delete(m)  # create_course qo'shgan bo'sh «1-modul»
    await session.flush()
    for md in pack["modules"]:
        m = await L.create_module(session, w.actor, c, md["title"])
        for ld in md["lessons"]:
            x = await L.create_lesson(session, w.actor, m, ld["title"])
            await w.lesson(session, x, ld)
    await audit(session, w.actor, "lms.pack.course", "lms_course", c.id, {"pack": w.name, **w.counts})
    return {"course_id": c.id}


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


async def run(ctx, folder: Path = PACK_DIR) -> list[str]:
    """Hali qo'llanmagan paketlarni qo'llaydi. Qaytaradi: qo'llangan paketlar nomi."""
    packs = available(folder)
    done = await _state(ctx) if packs else {}
    packs = [p for p in packs if p.name not in done]
    if not packs:
        return []
    async with ctx.sessionmaker() as s:
        owner = await s.scalar(select(User).where(User.role == Role.OWNER, User.is_active.is_(True))
                               .order_by(User.id).limit(1))
    if owner is None:
        log.info("Kurs paketlari: rahbar (owner) hali yo'q — keyingi ishga tushishda qo'shiladi")
        return []
    applied: list[str] = []
    for p in packs:
        try:
            pack = load(p)
            async with ctx.sessionmaker() as s:
                actor = await s.get(User, owner.id)
                w = Writer(ctx, actor, p, p.name)
                res = await (apply_fill(s, w, pack) if pack["kind"] == "fill" else apply_course(s, w, pack))
                if res is None:
                    log.info("Kurs paketi %s: kurs (%s) hali yo'q — keyinroq", p.name, pack["target"]["source"])
                    await s.rollback()
                    continue
                await s.commit()
        except Exception:  # bitta paket xatosi qolganlarini to'xtatmasin
            log.exception("Kurs paketi qo'llanmadi: %s", p.name)
            continue
        await _mark(ctx, p.name, dict(res, counts=w.counts, missing_audio=w.missing))
        applied.append(p.name)
        log.info("Kurs paketi qo'llandi: %s — %s%s", p.name, w.counts,
                 f"; audio fayli yo'q: {', '.join(w.missing)}" if w.missing else "")
    return applied


async def safe_run(ctx) -> None:
    try:
        await run(ctx)
    except Exception:  # bot ishlashda davom etsin
        log.exception("Kurs paketlarini qo'shishda xato")
