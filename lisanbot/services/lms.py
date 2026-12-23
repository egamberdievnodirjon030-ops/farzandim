"""Ta'lim bo'limi: darslik kurslari (modul → dars → bloklar), amaliyot (9 tur topshiriq), tekshiruv markazi,
progress, yulduzlar, ketma-ket kunlar, sertifikatlar va statistika.

Rollar: rahbariyat (owner/finance/admin/developer) kurs tuzadi va hamma ishlarni ko'radi; o'qituvchi — kurator:
kurslarni ko'radi, o'z o'quvchilari (guruhi yoki o'zi dars beradigan o'quvchilar) ishlarini tekshiradi; o'quvchi —
o'z yo'nalishi kurslarini va qo'lda qo'shilgan kurslarni o'qiydi.
"""
from __future__ import annotations

import random
import re
import secrets
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import local, utcnow
from ..models import (
    Enrollment,
    LmsActivity,
    LmsAnswer,
    LmsAttempt,
    LmsBlock,
    LmsBlockState,
    LmsCertificate,
    LmsCourse,
    LmsExpert,
    LmsGroup,
    LmsLesson,
    LmsMember,
    LmsModule,
    LmsProgress,
    LmsStar,
    LmsTask,
    Material,
    Role,
    StudentStatus,
    User,
)
from ..textutil import esc
from . import lms_grading as G
from .core import audit, notify

EDITORS = (Role.OWNER, Role.FINANCE, Role.ADMIN, Role.DEVELOPER)
REVIEWERS = EDITORS + (Role.TEACHER,)
CONTENT = EDITORS + (Role.EXPERT,)  # darslarni yaratish/tahrirlash (ekspert — faqat o'z kurslarida)
STUDENT_OK = (StudentStatus.ACTIVE, StudentStatus.FROZEN, StudentStatus.AGREED)
ACTIVE_ENR = ("active", "frozen", "pending_schedule", "suspended")
GRACE_SECONDS = 20
COLORS = ("#2563eb", "#7c3aed", "#0891b2", "#059669", "#d97706", "#dc2626", "#db2777", "#475569")

BLOCK_TYPES = {
    "text": ("Matn", "Sarlavha va formatlangan matn, ro'yxat, jadval"),
    "image": ("Rasm", "Rasm, sxema yoki jadval surati (izoh bilan)"),
    "video": ("Video", "Videoni yuklash yoki YouTube, Vimeo, Kinescope havolasi"),
    "audio": ("Audio", "Dialog, talaffuz, tinglab tushunish"),
    "files": ("Fayllar", "PDF, taqdimot, ish varag'i"),
    "message": ("O'qituvchi xabari", "Chat ko'rinishidagi maslahat yoki eslatma"),
    "quiz": ("Tezkor savol", "Dars ichida o'zini tekshirish (baholanmaydi)"),
    "checklist": ("Chek-list", "O'quvchi belgilab boradigan ro'yxat"),
    "poll": ("So'rovnoma", "Ovoz berish va natijalar"),
    "button": ("Tugma", "Tashqi havolaga tugma (masalan, Telegram guruh)"),
    "divider": ("Bo'lim ajratgich", "Darsni qismlarga bo'lish"),
    "embed": ("Embed", "Notion, Google Forms, Quizlet sahifasi"),
    "code": ("Kod / oddiy matn", "Formatlanmagan matn"),
}
MODES = {"learning": "O'rganish", "test": "Test", "exam": "Imtihon"}


class LmsError(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


def _s(v, limit: int = 500) -> str:
    return G.clean_str(v, limit)


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on", "ha")
    return bool(v)


def _opt_int(v, lo: int, hi: int):
    """Bo'sh yoki 0 — cheklov yo'q (None)."""
    if v in (None, "", 0, "0", False):
        return None
    return G.clamp_int(v, lo, hi, None)


def is_editor(user: User) -> bool:
    return user.role in EDITORS


def is_reviewer(user: User) -> bool:
    return user.role in REVIEWERS


def need_editor(user: User) -> None:
    if not is_editor(user):
        raise LmsError("Kursni faqat rahbariyat yoki administrator o'zgartiradi", 403)


def need_content(user: User) -> None:
    """Modul, dars, blok va amaliyot: rahbariyat yoki kurs eksperti (qaysi kurs — API qatlamida tekshiriladi)."""
    if user.role not in CONTENT:
        raise LmsError("Darslarni faqat rahbariyat, administrator yoki kurs eksperti o'zgartiradi", 403)


def staff_view(user: User) -> bool:
    """Kursni xodim ko'zi bilan ko'radi (qoralama darslar ham, ketma-ketlik qulfisiz)."""
    return user.role in REVIEWERS or user.role == Role.EXPERT


async def expert_course_ids(session: AsyncSession, user_id: int) -> set[int]:
    return set(await session.scalars(select(LmsExpert.course_id).where(LmsExpert.user_id == user_id)))


async def can_edit_course(session: AsyncSession, user: User, course_id: int) -> bool:
    if user.role in EDITORS:
        return True
    return user.role == Role.EXPERT and course_id in await expert_course_ids(session, user.id)


async def set_expert_courses(session: AsyncSession, actor: User, expert: User, course_ids: list) -> list[int]:
    """Ekspertga kurslarni biriktirish (ro'yxat to'liq almashtiriladi)."""
    need_editor(actor)
    if expert.role != Role.EXPERT:
        raise LmsError("Bu xodim kurs eksperti emas")
    want = {int(x) for x in course_ids if str(x).isdigit()}
    valid = set(await session.scalars(select(LmsCourse.id).where(LmsCourse.id.in_(want or {-1}))))
    have = {e.course_id: e for e in await session.scalars(select(LmsExpert).where(LmsExpert.user_id == expert.id))}
    for cid, row in have.items():
        if cid not in valid:
            await session.delete(row)
    for cid in valid - set(have):
        session.add(LmsExpert(course_id=cid, user_id=expert.id))
    await session.flush()
    await audit(session, actor, "lms.experts", "user", expert.id, {"courses": sorted(valid)})
    return sorted(valid)


def local_day(tz: str, when: datetime | None = None) -> date:
    return local(when or utcnow(), tz).date()


async def _get(session: AsyncSession, model, oid, what: str):
    obj = await session.get(model, G.clamp_int(oid, 1, None, 0) or 0)
    if obj is None:
        raise LmsError(f"{what} topilmadi", 404)
    return obj


async def get_course(session: AsyncSession, cid) -> LmsCourse:
    return await _get(session, LmsCourse, cid, "Kurs")


async def get_module(session: AsyncSession, mid) -> LmsModule:
    return await _get(session, LmsModule, mid, "Modul")


async def get_lesson(session: AsyncSession, lid) -> LmsLesson:
    return await _get(session, LmsLesson, lid, "Dars")


async def get_block(session: AsyncSession, bid) -> LmsBlock:
    return await _get(session, LmsBlock, bid, "Blok")


async def get_task(session: AsyncSession, tid) -> LmsTask:
    return await _get(session, LmsTask, tid, "Topshiriq")


async def get_attempt(session: AsyncSession, aid) -> LmsAttempt:
    return await _get(session, LmsAttempt, aid, "Urinish")


def task_dict(t: LmsTask) -> dict:
    return {"id": t.id, "type": t.type, "title": t.title or "", "data": t.data or {}, "points": float(t.points or 1),
            "explanation": t.explanation or "", "variant": t.variant, "media_id": t.media_id, "tags": t.tags or "",
            "label": G.TASK_TYPES.get(t.type, {}).get("label", t.type), "position": t.position}


# =================================================================================== kurslar
COURSE_FIELDS = {
    "title": ("str", 200), "short": ("str", 500), "description": ("html", 0), "level": ("str", 40),
    "color": ("color", 0), "status": (("draft", "published", "archived"), 0), "free_navigation": ("bool", 0),
    "protect_copy": ("bool", 0), "gamification": ("bool", 0), "stars_per_lesson": ("int", 1000),
    "stars_per_point": ("int", 100), "certificate_enabled": ("bool", 0), "certificate_min_score": ("int", 100),
    "chat_url": ("url", 0), "platform_course_id": ("fk", 0), "auto_access": ("bool", 0),
}


async def list_courses(session: AsyncSession, include_archived: bool = False) -> list[dict]:
    q = select(LmsCourse)
    if not include_archived:
        q = q.where(LmsCourse.status != "archived")
    courses = list(await session.scalars(q.order_by(LmsCourse.position, LmsCourse.id)))
    if not courses:
        return []
    ids = [c.id for c in courses]

    async def counts(stmt) -> dict[int, int]:
        return {k: v for k, v in (await session.execute(stmt)).all()}

    mods = await counts(select(LmsModule.course_id, func.count()).where(LmsModule.course_id.in_(ids))
                        .group_by(LmsModule.course_id))
    lessons = await counts(select(LmsLesson.course_id, func.count()).where(LmsLesson.course_id.in_(ids))
                           .group_by(LmsLesson.course_id))
    pub = await counts(select(LmsLesson.course_id, func.count()).join(LmsModule, LmsModule.id == LmsLesson.module_id)
                       .where(LmsLesson.course_id.in_(ids), LmsLesson.status == "published",
                              LmsModule.status == "published").group_by(LmsLesson.course_id))
    learners = await counts(select(LmsProgress.course_id, func.count(func.distinct(LmsProgress.user_id)))
                            .where(LmsProgress.course_id.in_(ids)).group_by(LmsProgress.course_id))
    waiting = await counts(select(LmsAttempt.course_id, func.count()).where(LmsAttempt.course_id.in_(ids),
                                                                           LmsAttempt.status == "review")
                           .group_by(LmsAttempt.course_id))
    return [{"course": c, "modules": mods.get(c.id, 0), "lessons": lessons.get(c.id, 0),
             "published_lessons": pub.get(c.id, 0), "learners": learners.get(c.id, 0),
             "waiting": waiting.get(c.id, 0)} for c in courses]


async def create_course(session: AsyncSession, actor: User, title: str, fields: dict | None = None) -> LmsCourse:
    need_editor(actor)
    title = _s(title, 200)
    if not title:
        raise LmsError("Kurs nomini kiriting")
    pos = (await session.scalar(select(func.max(LmsCourse.position)))) or 0
    n = await session.scalar(select(func.count()).select_from(LmsCourse)) or 0
    c = LmsCourse(title=title, position=pos + 1, author_id=actor.id, color=COLORS[n % len(COLORS)])
    session.add(c)
    await session.flush()
    if fields:
        await update_course(session, actor, c, fields)
    await create_module(session, actor, c, "1-modul")
    await audit(session, actor, "lms.course.create", "lms_course", c.id)
    return c


async def update_course(session: AsyncSession, actor: User, c: LmsCourse, fields: dict) -> LmsCourse:
    need_editor(actor)
    for key, val in (fields or {}).items():
        spec = COURSE_FIELDS.get(key)
        if spec is None:
            continue
        kind, limit = spec
        if kind == "str":
            setattr(c, key, _s(val, limit) or None)
        elif kind == "html":
            setattr(c, key, G.clean_html(val) or None)
        elif kind == "bool":
            setattr(c, key, _bool(val))
        elif kind == "int":
            setattr(c, key, G.clamp_int(val, 0, limit, 0))
        elif kind == "url":
            url = G.safe_url(val)
            if val and not url:
                raise LmsError("Havola https:// bilan boshlansin (masalan, https://t.me/guruh)")
            setattr(c, key, url or None)
        elif kind == "color":
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(val or "")):
                c.color = str(val)
        elif kind == "fk":
            c.platform_course_id = G.clamp_int(val, 1, None, None) if val not in (None, "", 0, "0") else None
        elif isinstance(kind, tuple) and val in kind:
            setattr(c, key, val)
    if not c.title:
        raise LmsError("Kurs nomi bo'sh bo'lmasin")
    c.updated_at = utcnow()
    return c


async def delete_course(session: AsyncSession, actor: User, c: LmsCourse) -> None:
    need_editor(actor)
    if c.status != "archived":
        raise LmsError("Avval kursni arxivga o'tkazing — keyin o'chirish mumkin")
    await audit(session, actor, "lms.course.delete", "lms_course", c.id, {"title": c.title})
    await _delete_course_rows(session, c.id)


async def _delete_course_rows(session: AsyncSession, cid: int) -> None:
    lesson_ids = select(LmsLesson.id).where(LmsLesson.course_id == cid)
    attempt_ids = select(LmsAttempt.id).where(LmsAttempt.course_id == cid)
    block_ids = select(LmsBlock.id).where(LmsBlock.lesson_id.in_(lesson_ids))
    for stmt in (delete(LmsAnswer).where(LmsAnswer.attempt_id.in_(attempt_ids)),
                 delete(LmsAttempt).where(LmsAttempt.course_id == cid),
                 delete(LmsBlockState).where(LmsBlockState.block_id.in_(block_ids)),
                 delete(LmsBlock).where(LmsBlock.lesson_id.in_(lesson_ids)),
                 delete(LmsTask).where(LmsTask.lesson_id.in_(lesson_ids)),
                 delete(LmsProgress).where(LmsProgress.course_id == cid),
                 delete(LmsStar).where(LmsStar.course_id == cid),
                 delete(LmsCertificate).where(LmsCertificate.course_id == cid),
                 delete(LmsMember).where(LmsMember.course_id == cid),
                 delete(LmsExpert).where(LmsExpert.course_id == cid),
                 delete(LmsGroup).where(LmsGroup.course_id == cid),
                 delete(LmsLesson).where(LmsLesson.course_id == cid),
                 delete(LmsModule).where(LmsModule.course_id == cid),
                 delete(LmsCourse).where(LmsCourse.id == cid)):
        await session.execute(stmt)


# =================================================================================== kontentga fayl biriktirish
def block_materials(data: dict | None) -> set[int]:
    """Blok ma'lumotidagi Material id'lari: video/audio/rasmda bitta, «Fayllar» blokida ro'yxat."""
    d = data or {}
    return {i for i in (d.get("material_id"), *(d.get("material_ids") or [])) if i}


async def library_ids(session: AsyncSession, ids: set[int]) -> set[int]:
    """Shu id'lardan Ta'lim kutubxonasida bor va o'chirilmaganlari."""
    if not ids:
        return set()
    return set(await session.scalars(select(Material.id).where(
        Material.id.in_(ids), Material.library.is_(True), Material.deleted_at.is_(None))))


async def need_library(session: AsyncSession, ids: set[int], have: set[int] | None = None) -> None:
    """Kontentga faqat kutubxona fayli qo'yiladi: o'qituvchi o'quvchiga shaxsiy yuborgan material id'si bilan uning
    nomi va havolasini olib bo'lmasin. ``have`` — kontentda avvaldan turgan fayllar, ular tekshirilmaydi."""
    new = ids - (have or set())
    if new - await library_ids(session, new):
        raise LmsError("Fayl topilmadi", 404)


# =================================================================================== modullar va darslar
async def create_module(session: AsyncSession, actor: User, c: LmsCourse, title: str) -> LmsModule:
    need_content(actor)
    pos = (await session.scalar(select(func.max(LmsModule.position)).where(LmsModule.course_id == c.id))) or 0
    m = LmsModule(course_id=c.id, title=_s(title, 200) or "Yangi modul", position=pos + 1)
    session.add(m)
    await session.flush()
    return m


async def update_module(session: AsyncSession, actor: User, m: LmsModule, fields: dict) -> LmsModule:
    need_content(actor)
    if "title" in fields:
        m.title = _s(fields["title"], 200) or "Modul"
    if fields.get("status") in ("draft", "published"):
        m.status = fields["status"]
    return m


async def delete_module(session: AsyncSession, actor: User, m: LmsModule) -> None:
    need_content(actor)
    for lid in list(await session.scalars(select(LmsLesson.id).where(LmsLesson.module_id == m.id))):
        await _delete_lesson_rows(session, lid)
    await session.execute(delete(LmsModule).where(LmsModule.id == m.id))


async def create_lesson(session: AsyncSession, actor: User, m: LmsModule, title: str) -> LmsLesson:
    need_content(actor)
    pos = (await session.scalar(select(func.max(LmsLesson.position)).where(LmsLesson.module_id == m.id))) or 0
    lesson = LmsLesson(course_id=m.course_id, module_id=m.id, title=_s(title, 200) or "Yangi dars", position=pos + 1)
    session.add(lesson)
    await session.flush()
    return lesson


PRACTICE_FIELDS = ("p_enabled", "p_mode", "p_description", "p_pass", "p_attempts", "p_time_min", "p_deadline_days",
                   "p_display", "p_shuffle_tasks", "p_shuffle_options")


async def update_lesson(session: AsyncSession, actor: User, lesson: LmsLesson, fields: dict) -> LmsLesson:
    need_content(actor)
    if "title" in fields:
        lesson.title = _s(fields["title"], 200) or "Dars"
    if fields.get("status") in ("draft", "published"):
        lesson.status = fields["status"]
    if "pinned" in fields:
        ids = [G.clamp_int(x, 1, None, None) for x in (fields["pinned"] or [])]
        pinned = [i for i in dict.fromkeys(ids) if i][:30]
        await need_library(session, set(pinned), set(lesson.pinned or []))
        lesson.pinned = pinned
    for key in PRACTICE_FIELDS:
        if key not in fields:
            continue
        val = fields[key]
        if key in ("p_enabled", "p_shuffle_tasks", "p_shuffle_options"):
            setattr(lesson, key, _bool(val))
        elif key == "p_mode" and val in MODES:
            lesson.p_mode = val
        elif key == "p_display" and val in ("list", "sequential"):
            lesson.p_display = val
        elif key == "p_description":
            lesson.p_description = _s(val, 10000) or None
        elif key == "p_pass":
            lesson.p_pass = _opt_int(val, 1, 100)
        elif key in ("p_attempts", "p_time_min", "p_deadline_days"):
            setattr(lesson, key, _opt_int(val, 1, 10000))
    lesson.updated_at = utcnow()
    return lesson


async def _delete_lesson_rows(session: AsyncSession, lid: int) -> None:
    attempt_ids = select(LmsAttempt.id).where(LmsAttempt.lesson_id == lid)
    block_ids = select(LmsBlock.id).where(LmsBlock.lesson_id == lid)
    for stmt in (delete(LmsAnswer).where(LmsAnswer.attempt_id.in_(attempt_ids)),
                 delete(LmsAttempt).where(LmsAttempt.lesson_id == lid),
                 delete(LmsBlockState).where(LmsBlockState.block_id.in_(block_ids)),
                 delete(LmsBlock).where(LmsBlock.lesson_id == lid),
                 delete(LmsTask).where(LmsTask.lesson_id == lid),
                 delete(LmsProgress).where(LmsProgress.lesson_id == lid),
                 delete(LmsLesson).where(LmsLesson.id == lid)):
        await session.execute(stmt)


async def delete_lesson(session: AsyncSession, actor: User, lesson: LmsLesson) -> None:
    need_content(actor)
    await audit(session, actor, "lms.lesson.delete", "lms_lesson", lesson.id, {"title": lesson.title})
    await _delete_lesson_rows(session, lesson.id)


async def duplicate_lesson(session: AsyncSession, actor: User, src: LmsLesson) -> LmsLesson:
    need_content(actor)
    m = await get_module(session, src.module_id)
    new = await create_lesson(session, actor, m, (src.title + " (nusxa)")[:200])
    new.pinned = list(src.pinned or [])
    for k in PRACTICE_FIELDS:
        setattr(new, k, getattr(src, k))
    for b in await session.scalars(select(LmsBlock).where(LmsBlock.lesson_id == src.id).order_by(LmsBlock.position)):
        session.add(LmsBlock(lesson_id=new.id, type=b.type, position=b.position, data=dict(b.data or {}),
                             visible=b.visible))
    for t in await session.scalars(select(LmsTask).where(LmsTask.lesson_id == src.id)):
        session.add(LmsTask(lesson_id=new.id, variant=t.variant, type=t.type, position=t.position, title=t.title,
                            data=dict(t.data or {}), points=t.points, explanation=t.explanation, media_id=t.media_id,
                            tags=t.tags))
    await session.flush()
    return new


async def reorder(session: AsyncSession, actor: User, c: LmsCourse, layout: list) -> None:
    """layout = [{"id": modul_id, "lessons": [dars_id, ...]}, ...] — sudrab tashlash natijasi."""
    need_content(actor)
    modules = {m.id: m for m in await session.scalars(select(LmsModule).where(LmsModule.course_id == c.id))}
    lessons = {x.id: x for x in await session.scalars(select(LmsLesson).where(LmsLesson.course_id == c.id))}
    for mpos, mod in enumerate(layout or [], start=1):
        if not isinstance(mod, dict):
            continue
        m = modules.get(G.clamp_int(mod.get("id"), 1, None, 0))
        if m is None:
            continue
        m.position = mpos
        for lpos, lid in enumerate(mod.get("lessons") or [], start=1):
            x = lessons.get(G.clamp_int(lid, 1, None, 0))
            if x is not None:
                x.position, x.module_id = lpos, m.id


async def tree(session: AsyncSession, cid: int, published_only: bool = False) -> list[dict]:
    mq = select(LmsModule).where(LmsModule.course_id == cid)
    lq = select(LmsLesson).where(LmsLesson.course_id == cid)
    if published_only:
        mq = mq.where(LmsModule.status == "published")
        lq = lq.where(LmsLesson.status == "published")
    modules = list(await session.scalars(mq.order_by(LmsModule.position, LmsModule.id)))
    lessons = list(await session.scalars(lq.order_by(LmsLesson.position, LmsLesson.id)))
    lids = [x.id for x in lessons] or [-1]
    blocks = {k: v for k, v in (await session.execute(
        select(LmsBlock.lesson_id, func.count()).where(LmsBlock.lesson_id.in_(lids)).group_by(LmsBlock.lesson_id))).all()}
    tasks = {k: v for k, v in (await session.execute(
        select(LmsTask.lesson_id, func.count()).where(LmsTask.lesson_id.in_(lids)).group_by(LmsTask.lesson_id))).all()}
    by_mod: dict[int, list] = {}
    for x in lessons:
        by_mod.setdefault(x.module_id, []).append({
            "lesson": x, "blocks": blocks.get(x.id, 0), "tasks": tasks.get(x.id, 0),
            "has_practice": bool(x.p_enabled) and tasks.get(x.id, 0) > 0})
    return [{"module": m, "lessons": by_mod.get(m.id, [])} for m in modules]


async def ordered_lessons(session: AsyncSession, cid: int, published_only: bool = True) -> list[LmsLesson]:
    out = []
    for m in await tree(session, cid, published_only):
        out += [x["lesson"] for x in m["lessons"]]
    return out


# =================================================================================== bloklar
def normalize_block(btype: str, data: dict | None) -> dict:
    d = dict(data or {})
    if btype == "text":
        return {"title": _s(d.get("title"), 300), "html": G.clean_html(d.get("html"))}
    if btype == "image":
        return {"title": _s(d.get("title"), 300), "url": G.safe_url(d.get("url"), allow_other=False),
                "material_id": G.clamp_int(d.get("material_id"), 1, None, None) if d.get("material_id") else None,
                "caption": _s(d.get("caption"), 1000)}
    if btype in ("video", "audio"):
        return {"title": _s(d.get("title"), 300), "url": G.safe_url(d.get("url"), allow_other=False),
                "material_id": G.clamp_int(d.get("material_id"), 1, None, None) if d.get("material_id") else None,
                "description": _s(d.get("description"), 5000)}
    if btype == "files":
        ids = [G.clamp_int(x, 1, None, None) for x in (d.get("material_ids") or [])]
        return {"title": _s(d.get("title"), 300), "material_ids": [i for i in dict.fromkeys(ids) if i][:30]}
    if btype == "message":
        tone = d.get("tone") if d.get("tone") in ("info", "tip", "warning") else "tip"
        return {"author": _s(d.get("author"), 100), "html": G.clean_html(d.get("html")), "tone": tone}
    if btype == "quiz":
        task = d.get("task") if isinstance(d.get("task"), dict) else {}
        ttype = task.get("type") if task.get("type") in G.QUIZ_TYPES else "single"
        return {"task": {"type": ttype, "title": _s(task.get("title"), 1000),
                         "data": G.normalize_data(ttype, task.get("data")),
                         "explanation": _s(task.get("explanation"), 2000)}}
    if btype == "checklist":
        return {"title": _s(d.get("title"), 300), "items": [_s(x, 500) for x in (d.get("items") or []) if _s(x)][:50]}
    if btype == "poll":
        return {"question": _s(d.get("question"), 500),
                "options": [_s(x, 300) for x in (d.get("options") or []) if _s(x)][:12]}
    if btype == "button":
        style = d.get("style") if d.get("style") in ("primary", "outline", "telegram") else "primary"
        return {"text": _s(d.get("text"), 120) or "Ochish", "url": G.safe_url(d.get("url")), "style": style,
                "note": _s(d.get("note"), 300)}
    if btype == "divider":
        return {"title": _s(d.get("title"), 200)}
    if btype == "embed":
        url = G.safe_url(d.get("url"), allow_other=False)
        return {"title": _s(d.get("title"), 300), "url": url if url.startswith("https://") else "",
                "height": G.clamp_int(d.get("height"), 200, 1600, 520)}
    if btype == "code":
        return {"language": _s(d.get("language"), 40), "code": str(d.get("code") or "")[:50000]}
    raise LmsError("Noma'lum blok turi")


DEFAULT_BLOCKS = {
    "message": {"tone": "tip"},
    "quiz": {"task": {"type": "single", "data": {"options": ["", ""]}}},
    "checklist": {"title": "Darsdan keyin", "items": ["Videoni ko'rdim", "Yangi so'zlarni ovoz chiqarib takrorladim"]},
    "poll": {"options": ["", ""]},
    "embed": {"height": 520},
}


async def create_block(session: AsyncSession, actor: User, lesson: LmsLesson, btype: str,
                       after_id: int | None = None, data: dict | None = None,
                       have: set[int] | None = None) -> LmsBlock:
    """``have`` — nusxa olinayotgan blokning fayllari (``need_library``)."""
    need_content(actor)
    if btype not in BLOCK_TYPES:
        raise LmsError("Noma'lum blok turi")
    payload = normalize_block(btype, data if data is not None else DEFAULT_BLOCKS.get(btype, {}))
    await need_library(session, block_materials(payload), have)
    blocks = list(await session.scalars(select(LmsBlock).where(LmsBlock.lesson_id == lesson.id)
                                        .order_by(LmsBlock.position, LmsBlock.id)))
    ref = next((b for b in blocks if b.id == after_id), None) if after_id else None
    pos = (ref.position + 1) if ref else (max((b.position for b in blocks), default=0) + 1)
    if ref:
        for b in blocks:
            if b.position >= pos:
                b.position += 1
    b = LmsBlock(lesson_id=lesson.id, type=btype, position=pos, data=payload, visible=True)
    session.add(b)
    lesson.updated_at = utcnow()
    await session.flush()
    return b


async def update_block(session: AsyncSession, actor: User, b: LmsBlock, data: dict | None = None,
                       visible=None) -> LmsBlock:
    need_content(actor)
    if data is not None:
        payload = normalize_block(b.type, data)
        await need_library(session, block_materials(payload), block_materials(b.data))
        b.data = payload
    if visible is not None:
        b.visible = _bool(visible)
    b.updated_at = utcnow()
    return b


async def delete_block(session: AsyncSession, actor: User, b: LmsBlock) -> None:
    need_content(actor)
    await session.execute(delete(LmsBlockState).where(LmsBlockState.block_id == b.id))
    await session.execute(delete(LmsBlock).where(LmsBlock.id == b.id))


async def reorder_blocks(session: AsyncSession, actor: User, lesson: LmsLesson, ids: list) -> None:
    need_content(actor)
    blocks = {b.id: b for b in await session.scalars(select(LmsBlock).where(LmsBlock.lesson_id == lesson.id))}
    for pos, bid in enumerate(ids or [], start=1):
        b = blocks.get(G.clamp_int(bid, 1, None, 0))
        if b is not None:
            b.position = pos


async def lesson_blocks(session: AsyncSession, lid: int, visible_only: bool = False) -> list[LmsBlock]:
    q = select(LmsBlock).where(LmsBlock.lesson_id == lid)
    if visible_only:
        q = q.where(LmsBlock.visible.is_(True))
    return list(await session.scalars(q.order_by(LmsBlock.position, LmsBlock.id)))


# =================================================================================== topshiriqlar
async def lesson_tasks(session: AsyncSession, lid: int, variant: int | None = None) -> list[LmsTask]:
    q = select(LmsTask).where(LmsTask.lesson_id == lid)
    if variant is not None:
        q = q.where(LmsTask.variant == variant)
    return list(await session.scalars(q.order_by(LmsTask.variant, LmsTask.position, LmsTask.id)))


async def create_task(session: AsyncSession, actor: User, lesson: LmsLesson | None, ttype: str, *, variant: int = 1,
                      title: str | None = None, data: dict | None = None, points=1, explanation: str = "",
                      in_bank: bool = False, tags: str = "", media_id: int | None = None) -> LmsTask:
    need_content(actor)
    if ttype not in G.TASK_TYPES:
        raise LmsError("Noma'lum topshiriq turi")
    if title is None or data is None:
        dt, dd = G.default_task(ttype)
        title = dt if title is None else title
        data = dd if data is None else data
    variant = G.clamp_int(variant, 1, 20, 1)
    lid = lesson.id if lesson else None
    pos = (await session.scalar(select(func.max(LmsTask.position)).where(
        LmsTask.lesson_id == lid if lid else LmsTask.in_bank.is_(True), LmsTask.variant == variant))) or 0
    try:
        pts = max(0.5, min(100.0, float(points or 1)))
    except (TypeError, ValueError):
        pts = 1.0
    t = LmsTask(lesson_id=lid, in_bank=in_bank, variant=variant, type=ttype, position=pos + 1,
                title=_s(title, 2000), data=G.normalize_data(ttype, data), points=pts,
                explanation=_s(explanation, 3000) or None, tags=_s(tags, 300) or None, media_id=media_id)
    session.add(t)
    await session.flush()
    return t


async def update_task(session: AsyncSession, actor: User, t: LmsTask, fields: dict) -> LmsTask:
    need_content(actor)
    if "title" in fields:
        t.title = _s(fields["title"], 2000)
    if "data" in fields:
        try:
            t.data = G.normalize_data(t.type, fields["data"] if isinstance(fields["data"], dict) else {})
        except ValueError as e:
            raise LmsError(str(e)) from None
    if "points" in fields:
        try:
            t.points = max(0.5, min(100.0, float(str(fields["points"]).replace(",", "."))))
        except (TypeError, ValueError):
            raise LmsError("Ball son bo'lishi kerak") from None
    if "explanation" in fields:
        t.explanation = _s(fields["explanation"], 3000) or None
    if "media_id" in fields:
        mid = G.clamp_int(fields["media_id"], 1, None, None) if fields["media_id"] else None
        await need_library(session, {mid} if mid else set(), {t.media_id} if t.media_id else None)
        t.media_id = mid
    if "variant" in fields:
        t.variant = G.clamp_int(fields["variant"], 1, 20, t.variant)
    if "tags" in fields:
        t.tags = _s(fields["tags"], 300) or None
    t.updated_at = utcnow()
    return t


async def delete_task(session: AsyncSession, actor: User, t: LmsTask) -> None:
    need_content(actor)
    await session.execute(delete(LmsTask).where(LmsTask.id == t.id))


async def copy_task(session: AsyncSession, actor: User, t: LmsTask, lesson: LmsLesson | None,
                    in_bank: bool = False) -> LmsTask:
    return await create_task(session, actor, lesson, t.type, variant=t.variant if lesson and lesson.id == t.lesson_id else 1,
                             title=t.title, data=dict(t.data or {}), points=t.points, explanation=t.explanation or "",
                             in_bank=in_bank, tags=t.tags or "", media_id=t.media_id)


async def reorder_tasks(session: AsyncSession, actor: User, lesson: LmsLesson, ids: list) -> None:
    need_content(actor)
    tasks = {t.id: t for t in await session.scalars(select(LmsTask).where(LmsTask.lesson_id == lesson.id))}
    for pos, tid in enumerate(ids or [], start=1):
        t = tasks.get(G.clamp_int(tid, 1, None, 0))
        if t is not None:
            t.position = pos


async def import_tasks(session: AsyncSession, actor: User, lesson: LmsLesson, text: str,
                       variant: int = 1) -> tuple[list[LmsTask], list[str]]:
    """Xato bo'lsa hech narsa qo'shilmaydi — o'qituvchi tuzatib qayta yuboradi."""
    need_content(actor)
    parsed, errors = G.parse_tasks(text)
    created = []
    if not errors:
        for p in parsed:
            created.append(await create_task(session, actor, lesson, p["type"], variant=variant, title=p["title"],
                                             data=p["data"], points=p.get("points", 1),
                                             explanation=p.get("explanation", "")))
    return created, errors


async def bank(session: AsyncSession, q: str = "", ttype: str = "") -> list[LmsTask]:
    stmt = select(LmsTask).where(LmsTask.in_bank.is_(True), LmsTask.lesson_id.is_(None))
    if q:
        like = f"%{q[:100]}%"
        stmt = stmt.where(or_(LmsTask.title.ilike(like), LmsTask.tags.ilike(like)))
    if ttype in G.TASK_TYPES:
        stmt = stmt.where(LmsTask.type == ttype)
    return list(await session.scalars(stmt.order_by(LmsTask.id.desc()).limit(300)))


# =================================================================================== guruhlar va a'zolar
async def save_group(session: AsyncSession, actor: User, c: LmsCourse, fields: dict,
                     g: LmsGroup | None = None) -> LmsGroup:
    need_editor(actor)
    title = _s(fields.get("title"), 120)
    if not title:
        raise LmsError("Guruh nomini kiriting")
    cur_id = G.clamp_int(fields.get("curator_id"), 1, None, None) if fields.get("curator_id") else None
    if cur_id:
        cur = await session.get(User, cur_id)
        if cur is None or cur.role not in REVIEWERS:
            raise LmsError("Kurator — o'qituvchi yoki administrator bo'lsin")
    url = G.safe_url(fields.get("chat_url"))
    if fields.get("chat_url") and not url:
        raise LmsError("Guruh havolasi https:// bilan boshlansin")
    if g is None:
        g = LmsGroup(course_id=c.id, title=title)
        session.add(g)
    g.title, g.curator_id, g.chat_url = title, cur_id, url or None
    g.access_days = _opt_int(fields.get("access_days"), 1, 3650)
    await session.flush()
    return g


async def delete_group(session: AsyncSession, actor: User, g: LmsGroup) -> None:
    need_editor(actor)
    for m in await session.scalars(select(LmsMember).where(LmsMember.group_id == g.id)):
        m.group_id = None
    await session.flush()
    await session.execute(delete(LmsGroup).where(LmsGroup.id == g.id))


async def enroll(session: AsyncSession, actor: User, c: LmsCourse, students: list[User],
                 group: LmsGroup | None = None, access_days: int | None = None) -> int:
    """Qo'lda kursga qo'shish (bir nechta o'quvchi birdaniga). Bor bo'lsa — guruh va muddat yangilanadi."""
    need_editor(actor)
    days = access_days or (group.access_days if group else None)
    until = utcnow() + timedelta(days=days) if days else None
    have = {m.user_id: m for m in await session.scalars(select(LmsMember).where(LmsMember.course_id == c.id))}
    n = 0
    for st in students:
        if st.role != Role.STUDENT:
            continue
        m = have.get(st.id)
        if m is None:
            m = LmsMember(course_id=c.id, user_id=st.id)
            session.add(m)
            n += 1
        m.source = "admin"
        m.group_id = group.id if group else m.group_id
        if days:
            m.access_until = until
    await session.flush()
    await audit(session, actor, "lms.enroll", "lms_course", c.id, {"students": [s.id for s in students]})
    return n


async def unenroll(session: AsyncSession, actor: User, c: LmsCourse, user_id: int) -> None:
    need_editor(actor)
    await session.execute(delete(LmsMember).where(LmsMember.course_id == c.id, LmsMember.user_id == user_id))


async def find_students(session: AsyncSession, text: str) -> tuple[list[User], list[str]]:
    """Ommaviy qo'shish: har qatorda telefon, @username yoki ism. Topilmaganlar ro'yxati ham qaytadi."""
    found: dict[int, User] = {}
    missing = []
    for raw in (text or "").replace(",", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        digits = re.sub(r"\D", "", line)
        q = select(User).where(User.role == Role.STUDENT)
        if len(digits) >= 7:
            q = q.where(User.phone.like(f"%{digits[-9:]}"))
        elif line.startswith("@"):
            q = q.where(func.lower(User.tg_username) == line[1:].lower())
        else:
            q = q.where(User.full_name.ilike(f"%{line[:80]}%"))
        rows = list(await session.scalars(q.limit(3)))
        if len(rows) == 1:
            found[rows[0].id] = rows[0]
        else:
            missing.append(line + (" (bir nechta mos keldi)" if rows else ""))
    return list(found.values()), missing


async def teacher_student_ids(session: AsyncSession, teacher_id: int) -> set[int]:
    """O'qituvchining o'quvchilari: o'zi kurator bo'lgan guruhlar + o'zi dars beradigan o'quvchilar."""
    ids = set(await session.scalars(select(LmsMember.user_id).join(LmsGroup, LmsGroup.id == LmsMember.group_id)
                                    .where(LmsGroup.curator_id == teacher_id)))
    ids |= set(await session.scalars(select(Enrollment.student_id).where(Enrollment.teacher_id == teacher_id,
                                                                         Enrollment.status.in_(ACTIVE_ENR))))
    return ids


# =================================================================================== kirish huquqi
async def member_row(session: AsyncSession, user_id: int, cid: int) -> LmsMember | None:
    return await session.scalar(select(LmsMember).where(LmsMember.course_id == cid, LmsMember.user_id == user_id))


def _auto_ok(user: User, c: LmsCourse) -> bool:
    return (bool(c.auto_access) and user.status in STUDENT_OK
            and (c.platform_course_id is None or user.course_id == c.platform_course_id))


async def can_view(session: AsyncSession, user: User, c: LmsCourse) -> bool:
    if user.role in REVIEWERS:
        return True
    if user.role == Role.EXPERT:
        return c.id in await expert_course_ids(session, user.id)
    if user.role != Role.STUDENT or not user.is_active or c.status != "published":
        return False
    m = await member_row(session, user.id, c.id)
    if m is not None and m.source == "admin":
        return m.access_until is None or m.access_until > utcnow()
    return _auto_ok(user, c)


async def student_courses(session: AsyncSession, user: User) -> list[LmsCourse]:
    rows = list(await session.scalars(select(LmsCourse).where(LmsCourse.status == "published")
                                      .order_by(LmsCourse.position, LmsCourse.id)))
    return [c for c in rows if await can_view(session, user, c)]


async def _ensure_member(session: AsyncSession, user: User, c: LmsCourse) -> None:
    if user.role == Role.STUDENT and await member_row(session, user.id, c.id) is None:
        session.add(LmsMember(course_id=c.id, user_id=user.id, source="auto"))
        await session.flush()


# =================================================================================== progress
async def progress_map(session: AsyncSession, user_id: int, cid: int) -> dict[int, LmsProgress]:
    return {p.lesson_id: p for p in await session.scalars(select(LmsProgress).where(
        LmsProgress.user_id == user_id, LmsProgress.course_id == cid))}


async def outline(session: AsyncSession, user: User, c: LmsCourse) -> dict:
    """Kurs mundarijasi: har bir dars holati — done / current / open / locked."""
    staff = staff_view(user)
    modules = await tree(session, c.id, published_only=not staff)
    prog = await progress_map(session, user.id, c.id)
    sequential = not c.free_navigation
    unlocked, current, total, completed = True, None, 0, 0
    for m in modules:
        for item in m["lessons"]:
            x = item["lesson"]
            p = prog.get(x.id)
            total += 1
            if p and p.completed_at:
                completed += 1
                item["state"] = "done"
            elif staff or not sequential or unlocked:
                item["state"] = "open"
                if current is None:
                    current = x
                    item["state"] = "current"
                if sequential and not staff:
                    unlocked = False
            else:
                item["state"] = "locked"
            item["opened"] = p is not None
        m["done"] = sum(1 for i in m["lessons"] if i["state"] == "done")
    return {"course": c, "modules": modules, "total": total, "completed": completed,
            "percent": round(100 * completed / total) if total else 0, "current": current}


async def require_lesson(session: AsyncSession, user: User, lid) -> tuple[LmsLesson, LmsCourse]:
    lesson = await get_lesson(session, lid)
    c = await get_course(session, lesson.course_id)
    if not await can_view(session, user, c):
        raise LmsError("Bu kursga kirish huquqingiz yo'q", 403)
    if not staff_view(user):
        o = await outline(session, user, c)
        state = next((i["state"] for m in o["modules"] for i in m["lessons"] if i["lesson"].id == lesson.id), "missing")
        if state == "missing":
            raise LmsError("Dars topilmadi", 404)
        if state == "locked":
            raise LmsError("Bu dars hali yopiq: avvalgi darslarni yakunlang", 403)
    return lesson, c


async def mark_activity(session: AsyncSession, tz: str, user_id: int) -> None:
    day = local_day(tz)
    if await session.scalar(select(LmsActivity.id).where(LmsActivity.user_id == user_id, LmsActivity.day == day)) is None:
        session.add(LmsActivity(user_id=user_id, day=day))
        await session.flush()


async def open_lesson(session: AsyncSession, tz: str, user: User, lesson: LmsLesson, c: LmsCourse) -> LmsProgress | None:
    if user.role != Role.STUDENT:
        return None
    await _ensure_member(session, user, c)
    p = await session.scalar(select(LmsProgress).where(LmsProgress.user_id == user.id, LmsProgress.lesson_id == lesson.id))
    if p is None:
        p = LmsProgress(user_id=user.id, lesson_id=lesson.id, course_id=lesson.course_id, opened_at=utcnow())
        session.add(p)
        await session.flush()
    await mark_activity(session, tz, user.id)
    return p


async def practice_required(session: AsyncSession, lesson: LmsLesson) -> bool:
    if not lesson.p_enabled:
        return False
    return bool(await session.scalar(select(func.count()).select_from(LmsTask).where(LmsTask.lesson_id == lesson.id)))


async def mark_read(session: AsyncSession, tz: str, user: User, lesson: LmsLesson, c: LmsCourse) -> dict:
    p = await open_lesson(session, tz, user, lesson, c)
    if p is None:
        return {"completed": False, "needs_practice": False}
    p.read_at = p.read_at or utcnow()
    done = await try_complete(session, user, lesson, c)
    return {"completed": done, "needs_practice": (not done) and await practice_required(session, lesson)}


async def best_attempt(session: AsyncSession, user_id: int, lid: int) -> LmsAttempt | None:
    rows = list(await session.scalars(select(LmsAttempt).where(
        LmsAttempt.user_id == user_id, LmsAttempt.lesson_id == lid, LmsAttempt.status.in_(("review", "done")))))
    rows.sort(key=lambda a: (a.status == "done", a.percent, a.id), reverse=True)
    return rows[0] if rows else None


async def try_complete(session: AsyncSession, user: User, lesson: LmsLesson, c: LmsCourse) -> bool:
    p = await session.scalar(select(LmsProgress).where(LmsProgress.user_id == user.id, LmsProgress.lesson_id == lesson.id))
    if p is not None and p.completed_at:
        return True
    if await practice_required(session, lesson):
        best = await best_attempt(session, user.id, lesson.id)
        if best is None:
            return False
        if lesson.p_pass and (best.status != "done" or best.percent < lesson.p_pass):
            return False
    elif p is None or p.read_at is None:
        return False
    now = utcnow()
    if p is None:
        p = LmsProgress(user_id=user.id, lesson_id=lesson.id, course_id=lesson.course_id, opened_at=now, read_at=now)
        session.add(p)
    p.read_at = p.read_at or now
    p.completed_at = now
    if c.gamification and c.stars_per_lesson:
        given = await session.scalar(select(LmsStar.id).where(LmsStar.user_id == user.id, LmsStar.reason == "lesson",
                                                              LmsStar.ref_id == lesson.id))
        if given is None:
            session.add(LmsStar(user_id=user.id, course_id=c.id, amount=c.stars_per_lesson, reason="lesson",
                                ref_id=lesson.id))
    await session.flush()
    await check_certificate(session, user, c)
    return True


async def neighbours(session: AsyncSession, user: User, lesson: LmsLesson) -> tuple[LmsLesson | None, LmsLesson | None]:
    lessons = await ordered_lessons(session, lesson.course_id, published_only=not staff_view(user))
    ids = [x.id for x in lessons]
    if lesson.id not in ids:
        return None, None
    i = ids.index(lesson.id)
    return (lessons[i - 1] if i > 0 else None), (lessons[i + 1] if i + 1 < len(lessons) else None)


# =================================================================================== yulduzlar, faollik, reyting
async def streak(session: AsyncSession, tz: str, user_id: int) -> int:
    days = set(await session.scalars(select(LmsActivity.day).where(LmsActivity.user_id == user_id)
                                     .order_by(LmsActivity.day.desc()).limit(400)))
    today = local_day(tz)
    cur = today if today in days else today - timedelta(days=1)
    n = 0
    while cur in days:
        n += 1
        cur -= timedelta(days=1)
    return n


async def stars(session: AsyncSession, user_id: int, cid: int | None = None) -> int:
    q = select(func.coalesce(func.sum(LmsStar.amount), 0)).where(LmsStar.user_id == user_id)
    if cid:
        q = q.where(LmsStar.course_id == cid)
    return int(await session.scalar(q) or 0)


async def leaderboard(session: AsyncSession, period: str = "week", cid: int | None = None, limit: int = 50) -> list[dict]:
    q = (select(LmsStar.user_id, func.sum(LmsStar.amount).label("s")).join(User, User.id == LmsStar.user_id)
         .where(User.is_active.is_(True), User.role == Role.STUDENT))
    if period == "week":
        q = q.where(LmsStar.created_at >= utcnow() - timedelta(days=7))
    if cid:
        q = q.where(LmsStar.course_id == cid)
    rows = (await session.execute(q.group_by(LmsStar.user_id).order_by(func.sum(LmsStar.amount).desc()).limit(limit))).all()
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_([r[0] for r in rows] or [-1])))}
    return [{"place": i, "user_id": uid, "name": users[uid].full_name if uid in users else "—", "stars": int(s or 0)}
            for i, (uid, s) in enumerate(rows, start=1)]


# =================================================================================== amaliyot
async def practice_state(session: AsyncSession, user: User, lesson: LmsLesson) -> dict:
    total = await session.scalar(select(func.count()).select_from(LmsTask).where(LmsTask.lesson_id == lesson.id,
                                                                                LmsTask.variant == 1)) or 0
    history = list(await session.scalars(select(LmsAttempt).where(LmsAttempt.user_id == user.id,
                                                                  LmsAttempt.lesson_id == lesson.id)
                                          .order_by(LmsAttempt.id.desc())))
    for a in history:
        await expire_if_needed(session, a)
    active = next((a for a in history if a.status == "in_progress"), None)
    finished = [a for a in history if a.status != "in_progress"]
    p = await session.scalar(select(LmsProgress).where(LmsProgress.user_id == user.id, LmsProgress.lesson_id == lesson.id))
    deadline = None
    if lesson.p_deadline_days:
        start = (p.practice_opened_at if p and p.practice_opened_at else None) or utcnow()
        deadline = start + timedelta(days=lesson.p_deadline_days)
    can_start, reason = True, ""
    if not lesson.p_enabled or not total:
        can_start, reason = False, "Bu darsda amaliyot yo'q"
    elif active:
        can_start = False
    elif lesson.p_attempts and len(finished) >= lesson.p_attempts:
        can_start, reason = False, "Urinishlar soni tugadi"
    elif deadline and deadline < utcnow():
        can_start, reason = False, "Amaliyot muddati tugagan"
    return {"tasks_total": total, "history": history, "active": active, "best": await best_attempt(session, user.id, lesson.id),
            "can_start": can_start, "reason": reason, "deadline": deadline,
            "attempts_left": (lesson.p_attempts - len(finished)) if lesson.p_attempts else None}


async def start_attempt(session: AsyncSession, tz: str, user: User, lesson: LmsLesson, c: LmsCourse) -> LmsAttempt:
    if user.role != Role.STUDENT:
        raise LmsError("Amaliyotni o'quvchi bajaradi (siz ko'rib chiqishingiz mumkin)", 403)
    st = await practice_state(session, user, lesson)
    if st["active"]:
        return st["active"]
    if not st["can_start"]:
        raise LmsError(st["reason"] or "Amaliyotni boshlab bo'lmaydi")
    variants = sorted(set(await session.scalars(select(LmsTask.variant).where(LmsTask.lesson_id == lesson.id)))) or [1]
    variant = random.choice(variants)
    tasks = await lesson_tasks(session, lesson.id, variant)
    ids = [t.id for t in tasks]
    if lesson.p_shuffle_tasks:
        random.shuffle(ids)
    now = utcnow()
    p = await open_lesson(session, tz, user, lesson, c)
    if p is not None and p.practice_opened_at is None:
        p.practice_opened_at = now
    a = LmsAttempt(lesson_id=lesson.id, course_id=lesson.course_id, user_id=user.id, variant=variant,
                   mode=lesson.p_mode, status="in_progress", task_ids=ids, started_at=now,
                   deadline_at=now + timedelta(minutes=lesson.p_time_min) if lesson.p_time_min else None,
                   max_score=sum(float(t.points) for t in tasks))
    session.add(a)
    await session.flush()
    return a


async def own_attempt(session: AsyncSession, user: User, aid) -> LmsAttempt:
    a = await get_attempt(session, aid)
    if a.user_id == user.id:
        return a
    if user.role in EDITORS or (user.role == Role.TEACHER and a.user_id in await teacher_student_ids(session, user.id)):
        return a
    raise LmsError("Urinish topilmadi", 404)


async def expire_if_needed(session: AsyncSession, a: LmsAttempt) -> bool:
    """Vaqt chegarasi tugagan urinish avtomatik topshiriladi."""
    if a.status != "in_progress" or not a.deadline_at:
        return False
    if utcnow() > a.deadline_at + timedelta(seconds=GRACE_SECONDS):
        await submit(session, a, forced=True)
        return True
    return False


async def _answers(session: AsyncSession, aid: int) -> dict[int, LmsAnswer]:
    return {x.task_id: x for x in await session.scalars(select(LmsAnswer).where(LmsAnswer.attempt_id == aid))}


async def _task_map(session: AsyncSession, a: LmsAttempt) -> dict[int, LmsTask]:
    return {t.id: t for t in await session.scalars(select(LmsTask).where(LmsTask.id.in_(list(a.task_ids or []) or [-1])))}


def result_view(task: LmsTask, ans: LmsAnswer, reveal: bool) -> dict:
    score = ans.manual_score if ans.manual_score is not None else (ans.auto_score or 0)
    view = {"correct": ans.is_correct, "score": score, "max": float(task.points),
            "pending": bool(ans.needs_review) and ans.manual_score is None}
    td = task_dict(task)
    if reveal and task.type not in G.MANUAL_TYPES:
        view["solution"] = G.solution(td)
        view["detail"] = G.grade(td, ans.answer, bool(ans.file_path))["detail"]
    elif reveal and task.explanation:
        view["solution"] = {"explanation": task.explanation}
    return view


async def attempt_payload(session: AsyncSession, user: User, a: LmsAttempt, media) -> dict:
    """media(material_id) -> dict | None — topshiriqqa biriktirilgan rasm/audio (API imzolangan havola beradi)."""
    await expire_if_needed(session, a)
    lesson = await get_lesson(session, a.lesson_id)
    answers = await _answers(session, a.id)
    tasks = await _task_map(session, a)
    finished = a.status != "in_progress"
    items = []
    for tid in a.task_ids or []:
        task = tasks.get(tid)
        if task is None:
            continue  # o'qituvchi topshiriqni o'chirgan
        td = task_dict(task)
        td["media"] = await media(task.media_id) if task.media_id else None
        pub = G.public_task(td, random.Random(f"{a.id}:{tid}"), bool(lesson.p_shuffle_options))
        ans = answers.get(tid)
        pub["answer"] = ans.answer if ans else None
        pub["has_file"] = bool(ans and ans.file_path)
        pub["answer_id"] = ans.id if ans else None
        pub["locked"] = bool(ans and ans.locked) or finished
        if a.mode == "learning" and ans is not None and (ans.locked or finished):
            pub["result"] = result_view(task, ans, reveal=True)
        elif finished and a.mode == "test" and ans is not None:
            pub["result"] = result_view(task, ans, reveal=False)
        if finished and a.mode == "learning" and "result" not in pub:
            pub["result"] = {"correct": False, "score": 0, "max": float(task.points), "solution": G.solution(td)}
        if finished and ans is not None and ans.comment:
            pub.setdefault("result", {})["comment"] = ans.comment
        items.append(pub)
    return {"attempt": attempt_json(a), "lesson": {"id": lesson.id, "title": lesson.title, "course_id": lesson.course_id},
            "practice": {"mode": lesson.p_mode, "display": lesson.p_display, "pass": lesson.p_pass,
                         "time_min": lesson.p_time_min, "description": lesson.p_description or ""},
            "tasks": items, "server_time": iso(utcnow())}


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def attempt_json(a: LmsAttempt) -> dict:
    return {"id": a.id, "status": a.status, "mode": a.mode, "variant": a.variant, "started_at": iso(a.started_at),
            "deadline_at": iso(a.deadline_at), "submitted_at": iso(a.submitted_at), "checked_at": iso(a.checked_at),
            "score": round(a.score or 0, 2), "max_score": round(a.max_score or 0, 2), "percent": a.percent,
            "passed": a.passed, "lesson_id": a.lesson_id, "course_id": a.course_id}


async def _editable_answer(session: AsyncSession, user: User, aid, tid) -> tuple[LmsAttempt, LmsTask, LmsAnswer | None]:
    a = await get_attempt(session, aid)
    if a.user_id != user.id:
        raise LmsError("Faqat o'z javobingizni saqlay olasiz", 403)
    if await expire_if_needed(session, a) or a.status != "in_progress":
        raise LmsError("Urinish yakunlangan")
    tid = G.clamp_int(tid, 1, None, 0)
    if tid not in (a.task_ids or []):
        raise LmsError("Topshiriq bu urinishda yo'q", 404)
    task = await get_task(session, tid)
    ans = await session.scalar(select(LmsAnswer).where(LmsAnswer.attempt_id == a.id, LmsAnswer.task_id == tid))
    if ans is not None and ans.locked:
        raise LmsError("Bu javob tekshirilgan, uni o'zgartirib bo'lmaydi")
    return a, task, ans


async def save_answer(session: AsyncSession, user: User, aid, tid, answer) -> LmsAnswer:
    a, task, ans = await _editable_answer(session, user, aid, tid)
    if not isinstance(answer, dict):
        raise LmsError("Javob formati noto'g'ri")
    import json

    if len(json.dumps(answer, ensure_ascii=False)) > 60000:
        raise LmsError("Javob juda uzun")
    if ans is None:
        ans = LmsAnswer(attempt_id=a.id, task_id=task.id)
        session.add(ans)
    ans.answer, ans.updated_at = answer, utcnow()
    await session.flush()
    return ans


async def attach_file(session: AsyncSession, user: User, aid, tid, rel: str, name: str, mime: str) -> tuple[LmsAnswer, str | None]:
    """Ovozli/yozma javob fayli. Eski fayl yo'li qaytadi — API diskdan o'chiradi."""
    a, task, ans = await _editable_answer(session, user, aid, tid)
    if task.type not in ("speaking", "essay"):
        raise LmsError("Bu topshiriqqa fayl biriktirilmaydi")
    if task.type == "essay" and not (task.data or {}).get("allow_file"):
        raise LmsError("Bu topshiriqqa fayl biriktirilmaydi")
    old = None
    if ans is None:
        ans = LmsAnswer(attempt_id=a.id, task_id=task.id, answer={})
        session.add(ans)
    else:
        old = ans.file_path
    ans.file_path, ans.file_name, ans.mime, ans.updated_at = rel, name[:200], (mime or "")[:100], utcnow()
    await session.flush()
    return ans, old


async def check_task(session: AsyncSession, user: User, aid, tid, answer: dict | None) -> dict:
    """O'rganish rejimi: bitta topshiriqni darhol tekshirish (javob qulflanadi, to'g'ri javob ko'rsatiladi)."""
    a = await get_attempt(session, aid)
    if a.mode != "learning":
        raise LmsError("Darhol tekshirish faqat o'rganish rejimida")
    if answer is not None:
        ans = await save_answer(session, user, aid, tid, answer)
    else:
        a, _task, ans = await _editable_answer(session, user, aid, tid)
        if ans is None:
            raise LmsError("Avval javob bering")
    task = await get_task(session, ans.task_id)
    if task.type in G.MANUAL_TYPES:
        raise LmsError("Bu topshiriqni o'qituvchi tekshiradi")
    td = task_dict(task)
    if not G.is_answered(td, ans.answer, bool(ans.file_path)):
        raise LmsError("Avval javob bering")
    g = G.grade(td, ans.answer, bool(ans.file_path))
    ans.locked, ans.auto_score, ans.is_correct, ans.needs_review = True, g["score"], g["correct"], g["needs_review"]
    await session.flush()
    return result_view(task, ans, reveal=True)


async def submit(session: AsyncSession, a: LmsAttempt, user: User | None = None, forced: bool = False) -> LmsAttempt:
    if user is not None and a.user_id != user.id:
        raise LmsError("Bu urinish sizga tegishli emas", 403)
    if a.status != "in_progress":
        return a
    answers = await _answers(session, a.id)
    tasks = await _task_map(session, a)
    now = utcnow()
    for tid in a.task_ids or []:
        task = tasks.get(tid)
        if task is None:
            continue
        ans = answers.get(tid)
        if ans is None:
            ans = LmsAnswer(attempt_id=a.id, task_id=tid, answer={})
            session.add(ans)
        if not ans.locked or ans.auto_score is None:
            g = G.grade(task_dict(task), ans.answer, bool(ans.file_path))
            ans.auto_score, ans.is_correct, ans.needs_review = g["score"], g["correct"], g["needs_review"]
        ans.locked, ans.updated_at = True, now
    a.submitted_at, a.status = now, "review"
    await session.flush()
    await recalculate(session, a)
    if a.status == "review":
        await _notify_reviewers(session, a)
    return a


async def recalculate(session: AsyncSession, a: LmsAttempt) -> LmsAttempt:
    lesson = await get_lesson(session, a.lesson_id)
    c = await get_course(session, a.course_id)
    tasks = await _task_map(session, a)
    answers = await _answers(session, a.id)
    score = max_score = 0.0
    pending = 0
    for tid in a.task_ids or []:
        task = tasks.get(tid)
        if task is None:
            continue
        max_score += float(task.points)
        ans = answers.get(tid)
        if ans is None:
            continue
        if ans.manual_score is not None:
            score += float(ans.manual_score)
        else:
            pending += int(bool(ans.needs_review))
            score += float(ans.auto_score or 0)
    a.score, a.max_score = round(score, 2), round(max_score, 2)
    a.percent = round(100 * score / max_score, 1) if max_score else 0.0
    a.status = "review" if pending else "done"
    a.passed = None if pending else (a.percent >= lesson.p_pass if lesson.p_pass else True)
    a.checked_at = utcnow() if a.status == "done" else None
    await session.flush()
    if a.status == "done" and c.gamification and c.stars_per_point:
        best = await session.scalar(select(func.max(LmsAttempt.score)).where(
            LmsAttempt.user_id == a.user_id, LmsAttempt.lesson_id == a.lesson_id, LmsAttempt.status == "done")) or 0
        target = round(float(best) * c.stars_per_point)
        given = int(await session.scalar(select(func.coalesce(func.sum(LmsStar.amount), 0)).where(
            LmsStar.user_id == a.user_id, LmsStar.reason == "practice", LmsStar.ref_id == a.lesson_id)) or 0)
        if target > given:
            session.add(LmsStar(user_id=a.user_id, course_id=c.id, amount=target - given, reason="practice",
                                ref_id=a.lesson_id))
            await session.flush()
    student = await session.get(User, a.user_id)
    if student is not None:
        await try_complete(session, student, lesson, c)
    return a


# =================================================================================== tekshiruv markazi
async def curators_for(session: AsyncSession, student_id: int, cid: int) -> list[User]:
    m = await member_row(session, student_id, cid)
    if m is not None and m.group_id:
        g = await session.get(LmsGroup, m.group_id)
        if g is not None and g.curator_id:
            cur = await session.get(User, g.curator_id)
            return [cur] if cur else []
    ids = set(await session.scalars(select(Enrollment.teacher_id).where(
        Enrollment.student_id == student_id, Enrollment.status.in_(ACTIVE_ENR), Enrollment.teacher_id.is_not(None))))
    return list(await session.scalars(select(User).where(User.id.in_(ids or {-1}), User.is_active.is_(True))))


async def _notify_reviewers(session: AsyncSession, a: LmsAttempt) -> None:
    from ..bot.keyboards import app_kb

    st = await session.get(User, a.user_id)
    lesson = await get_lesson(session, a.lesson_id)
    for cur in await curators_for(session, a.user_id, a.course_id):
        await notify(session, cur, f"📝 <b>{esc(st.full_name if st else '—')}</b> «{esc(lesson.title)}» amaliyotini "
                                   "topshirdi — tekshirib baholang.", markup=app_kb("uz", "lms_review"),
                     dedup=f"lmsrev:{a.id}")


async def review_queue(session: AsyncSession, viewer: User, status: str = "waiting", cid: int | None = None,
                       mine: bool = False, q: str = "") -> list[dict]:
    stmt = select(LmsAttempt).where(LmsAttempt.status != "in_progress")
    if status == "waiting":
        stmt = stmt.where(LmsAttempt.status == "review")
    elif status == "done":
        stmt = stmt.where(LmsAttempt.status == "done")
    if cid:
        stmt = stmt.where(LmsAttempt.course_id == cid)
    if viewer.role == Role.TEACHER or mine:
        stmt = stmt.where(LmsAttempt.user_id.in_(await teacher_student_ids(session, viewer.id) or {-1}))
    if q:
        stmt = stmt.where(LmsAttempt.user_id.in_(select(User.id).where(User.full_name.ilike(f"%{q[:80]}%"))))
    if status == "waiting":
        stmt = stmt.order_by(LmsAttempt.submitted_at.asc())  # eng uzoq kutayotgan — birinchi
    else:
        stmt = stmt.order_by(LmsAttempt.submitted_at.desc())
    rows = list(await session.scalars(stmt.limit(300)))
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_({a.user_id for a in rows} or {-1})))}
    lessons = {x.id: x for x in await session.scalars(select(LmsLesson).where(LmsLesson.id.in_({a.lesson_id for a in rows} or {-1})))}
    courses = {x.id: x for x in await session.scalars(select(LmsCourse).where(LmsCourse.id.in_({a.course_id for a in rows} or {-1})))}
    pend = {k: v for k, v in (await session.execute(
        select(LmsAnswer.attempt_id, func.count()).where(LmsAnswer.attempt_id.in_([a.id for a in rows] or [-1]),
                                                         LmsAnswer.needs_review.is_(True), LmsAnswer.manual_score.is_(None))
        .group_by(LmsAnswer.attempt_id))).all()}
    out = []
    for a in rows:
        u, x, c = users.get(a.user_id), lessons.get(a.lesson_id), courses.get(a.course_id)
        out.append(dict(attempt_json(a), student=u.full_name if u else "—", student_id=a.user_id,
                        lesson=x.title if x else "—", course=c.title if c else "—", color=c.color if c else None,
                        pending=pend.get(a.id, 0)))
    return out


async def review_payload(session: AsyncSession, viewer: User, a: LmsAttempt, media) -> dict:
    student = await session.get(User, a.user_id)
    lesson = await get_lesson(session, a.lesson_id)
    c = await get_course(session, a.course_id)
    answers = await _answers(session, a.id)
    tasks = await _task_map(session, a)
    items = []
    for tid in a.task_ids or []:
        t = tasks.get(tid)
        if t is None:
            continue
        ans = answers.get(tid)
        td = task_dict(t)
        items.append({
            "task": dict(td, media=await media(t.media_id) if t.media_id else None),
            "answer_id": ans.id if ans else None,
            "answer_text": G.describe_answer(td, ans.answer if ans else None),
            "solution_text": G.describe_solution(td),
            "has_file": bool(ans and ans.file_path), "file_mime": ans.mime if ans else None,
            "score": (ans.manual_score if ans and ans.manual_score is not None else (ans.auto_score if ans else 0)) or 0,
            "auto": t.type not in G.MANUAL_TYPES, "correct": ans.is_correct if ans else False,
            "pending": bool(ans and ans.needs_review and ans.manual_score is None),
            "comment": ans.comment if ans else None, "reviewed_at": iso(ans.reviewed_at) if ans else None,
        })
    return {"attempt": attempt_json(a), "student": {"id": a.user_id, "name": student.full_name if student else "—"},
            "lesson": {"id": lesson.id, "title": lesson.title}, "course": {"id": c.id, "title": c.title},
            "items": items, "can_grade": viewer.role in REVIEWERS}


async def review_answer(session: AsyncSession, reviewer: User, ans: LmsAnswer, score, comment: str = "") -> LmsAttempt:
    from ..bot.keyboards import app_kb

    a = await own_attempt(session, reviewer, ans.attempt_id)
    if reviewer.role not in REVIEWERS:
        raise LmsError("Ruxsat yo'q", 403)
    if a.status == "in_progress":
        raise LmsError("O'quvchi hali topshirmagan")
    task = await get_task(session, ans.task_id)
    try:
        val = float(str(score).replace(",", "."))
    except (TypeError, ValueError):
        raise LmsError("Ballni son bilan kiriting") from None
    val = max(0.0, min(float(task.points), val))
    was = a.status
    ans.manual_score, ans.comment = val, _s(comment, 3000) or None
    ans.reviewed_by_id, ans.reviewed_at, ans.updated_at = reviewer.id, utcnow(), utcnow()
    ans.is_correct = val >= float(task.points)
    await session.flush()
    await recalculate(session, a)
    await audit(session, reviewer, "lms.review", "lms_answer", ans.id, {"score": val})
    if was == "review" and a.status == "done":
        st = await session.get(User, a.user_id)
        lesson = await get_lesson(session, a.lesson_id)
        if st is not None:
            await notify(session, st, f"✅ «{esc(lesson.title)}» amaliyotingiz tekshirildi: <b>{a.percent:g}%</b>"
                                      f" ({a.score:g}/{a.max_score:g}).", markup=app_kb(st.lang, "learn"),
                         dedup=f"lmsdone:{a.id}")
    return a


# =================================================================================== dars ichidagi interaktiv bloklar
async def block_states(session: AsyncSession, user_id: int, lid: int) -> dict[int, dict]:
    rows = await session.scalars(select(LmsBlockState).join(LmsBlock, LmsBlock.id == LmsBlockState.block_id)
                                 .where(LmsBlockState.user_id == user_id, LmsBlock.lesson_id == lid))
    return {r.block_id: dict(r.state or {}) for r in rows}


async def _set_state(session: AsyncSession, user_id: int, block_id: int, state: dict) -> None:
    row = await session.scalar(select(LmsBlockState).where(LmsBlockState.user_id == user_id,
                                                           LmsBlockState.block_id == block_id))
    if row is None:
        session.add(LmsBlockState(user_id=user_id, block_id=block_id, state=state))
    else:
        row.state, row.updated_at = state, utcnow()
    await session.flush()


async def toggle_checklist(session: AsyncSession, user: User, b: LmsBlock, index, checked: bool) -> dict:
    items = (b.data or {}).get("items") or []
    i = G.clamp_int(index, 0, None, -1)
    if not 0 <= i < len(items):
        raise LmsError("Element topilmadi")
    state = (await block_states(session, user.id, b.lesson_id)).get(b.id, {})
    done = set(state.get("done") or [])
    (done.add if checked else done.discard)(i)
    state["done"] = sorted(done)
    await _set_state(session, user.id, b.id, state)
    return state


def quiz_task(b: LmsBlock) -> dict:
    task = dict((b.data or {}).get("task") or {})
    task.update(id=b.id, points=1, media=None)
    return task


async def check_quiz(session: AsyncSession, tz: str, user: User, b: LmsBlock, answer) -> dict:
    task = quiz_task(b)
    g = G.grade(task, answer if isinstance(answer, dict) else {})
    await _set_state(session, user.id, b.id, {"answer": answer, "correct": g["correct"], "detail": g["detail"]})
    if user.role == Role.STUDENT:
        await mark_activity(session, tz, user.id)
    return {"correct": g["correct"], "detail": g["detail"], "solution": G.solution(task)}


async def poll_results(session: AsyncSession, b: LmsBlock, user_id: int) -> dict:
    options = (b.data or {}).get("options") or []
    counts, mine = [0] * len(options), None
    for r in await session.scalars(select(LmsBlockState).where(LmsBlockState.block_id == b.id)):
        v = (r.state or {}).get("vote")
        if isinstance(v, int) and 0 <= v < len(counts):
            counts[v] += 1
            if r.user_id == user_id:
                mine = v
    total = sum(counts)
    return {"counts": counts, "total": total, "mine": mine,
            "percents": [round(100 * c / total) if total else 0 for c in counts]}


async def poll_vote(session: AsyncSession, user: User, b: LmsBlock, option) -> dict:
    options = (b.data or {}).get("options") or []
    i = G.clamp_int(option, 0, None, -1)
    if not 0 <= i < len(options):
        raise LmsError("Variant topilmadi")
    await _set_state(session, user.id, b.id, {"vote": i})
    return await poll_results(session, b, user.id)


async def lesson_feedback(session: AsyncSession, tz: str, user: User, lesson: LmsLesson, c: LmsCourse, value,
                          comment: str = "") -> None:
    p = await open_lesson(session, tz, user, lesson, c)
    if p is None:
        raise LmsError("Darsga o'quvchi baho beradi", 403)
    p.feedback = 1 if (G.clamp_int(value, -1, 1, 1) or 0) >= 0 else -1
    p.feedback_text = _s(comment, 1000) or None


# =================================================================================== sertifikatlar
async def course_score(session: AsyncSession, user_id: int, cid: int) -> float | None:
    rows = (await session.execute(select(func.max(LmsAttempt.percent)).where(
        LmsAttempt.user_id == user_id, LmsAttempt.course_id == cid, LmsAttempt.status == "done")
        .group_by(LmsAttempt.lesson_id))).scalars().all()
    return round(sum(rows) / len(rows), 1) if rows else None


async def check_certificate(session: AsyncSession, user: User, c: LmsCourse) -> LmsCertificate | None:
    from ..bot.keyboards import app_kb

    if not c.certificate_enabled or user.role != Role.STUDENT:
        return None
    if await session.scalar(select(LmsCertificate.id).where(LmsCertificate.user_id == user.id,
                                                            LmsCertificate.course_id == c.id)):
        return None
    lessons = await ordered_lessons(session, c.id)
    if not lessons:
        return None
    done = {p.lesson_id for p in (await progress_map(session, user.id, c.id)).values() if p.completed_at}
    if any(x.id not in done for x in lessons):
        return None
    score = await course_score(session, user.id, c.id)
    if c.certificate_min_score and (score or 0) < c.certificate_min_score:
        return None
    while True:
        code = "LA-" + "-".join(secrets.token_hex(2).upper() for _ in range(2))
        if not await session.scalar(select(LmsCertificate.id).where(LmsCertificate.code == code)):
            break
    cert = LmsCertificate(code=code, user_id=user.id, course_id=c.id, score=score or 0)
    session.add(cert)
    await session.flush()
    await notify(session, user, f"🎓 Tabriklaymiz! «{esc(c.title)}» kursini tugatdingiz. Sertifikat raqami: <b>{code}</b>",
                 markup=app_kb(user.lang, "learn"), dedup=f"lmscert:{cert.id}")
    return cert


async def certificates(session: AsyncSession, user_id: int) -> list[tuple[LmsCertificate, LmsCourse]]:
    rows = (await session.execute(select(LmsCertificate, LmsCourse).join(LmsCourse, LmsCourse.id == LmsCertificate.course_id)
                                  .where(LmsCertificate.user_id == user_id)
                                  .order_by(LmsCertificate.issued_at.desc()))).all()
    return [(a, b) for a, b in rows]


async def certificate_by_code(session: AsyncSession, code: str) -> dict | None:
    code = re.sub(r"[^A-Z0-9-]", "", str(code or "").upper())[:20]
    row = (await session.execute(select(LmsCertificate, LmsCourse, User).join(LmsCourse, LmsCourse.id == LmsCertificate.course_id)
                                 .join(User, User.id == LmsCertificate.user_id).where(LmsCertificate.code == code))).first()
    if row is None:
        return None
    cert, c, u = row
    return {"code": cert.code, "course": c.title, "student": u.full_name, "score": cert.score,
            "issued_at": cert.issued_at, "color": c.color}


# =================================================================================== o'quvchining bosh sahifasi
async def dashboard(session: AsyncSession, tz: str, user: User) -> dict:
    courses, cont = [], None
    for c in await student_courses(session, user):
        o = await outline(session, user, c)
        prog = await progress_map(session, user.id, c.id)
        last = max((p.opened_at for p in prog.values()), default=None)
        item = {"course": c, "percent": o["percent"], "total": o["total"], "completed": o["completed"],
                "current": o["current"], "stars": await stars(session, user.id, c.id), "last": last}
        courses.append(item)
        if o["current"] is not None and (cont is None or (last or datetime.min) > (cont["last"] or datetime.min)):
            cont = item
    fb = (await session.execute(
        select(LmsAnswer, LmsAttempt, LmsLesson).join(LmsAttempt, LmsAttempt.id == LmsAnswer.attempt_id)
        .join(LmsLesson, LmsLesson.id == LmsAttempt.lesson_id)
        .where(LmsAttempt.user_id == user.id, LmsAnswer.reviewed_at.is_not(None))
        .order_by(LmsAnswer.reviewed_at.desc()).limit(5))).all()
    feedback = [{"comment": ans.comment, "score": ans.manual_score, "reviewed_at": iso(ans.reviewed_at),
                 "lesson": les.title, "lesson_id": les.id, "attempt_id": att.id} for ans, att, les in fb]
    waiting = await session.scalar(select(func.count()).select_from(LmsAttempt).where(
        LmsAttempt.user_id == user.id, LmsAttempt.status == "review")) or 0
    today = local_day(tz)
    week = [today - timedelta(days=i) for i in range(6, -1, -1)]
    active = set(await session.scalars(select(LmsActivity.day).where(LmsActivity.user_id == user.id,
                                                                     LmsActivity.day.in_(week))))
    names = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
    return {"courses": courses, "continue": cont, "feedback": feedback, "waiting": waiting,
            "stars": await stars(session, user.id), "streak": await streak(session, tz, user.id),
            "week": [{"day": d.isoformat(), "label": names[d.weekday()], "active": d in active} for d in week],
            "certificates": len(await certificates(session, user.id))}


# =================================================================================== eksport / import (JSON)
async def export_course(session: AsyncSession, c: LmsCourse) -> dict:
    out = {"format": "lisan-lms-course", "version": 1,
           "course": {k: getattr(c, k) for k in COURSE_FIELDS if k not in ("platform_course_id",)}, "modules": []}
    for m in await tree(session, c.id):
        mod = {"title": m["module"].title, "status": m["module"].status, "lessons": []}
        for item in m["lessons"]:
            x = item["lesson"]
            mod["lessons"].append({
                "title": x.title, "status": x.status, "practice": {k: getattr(x, k) for k in PRACTICE_FIELDS},
                "blocks": [{"type": b.type, "data": b.data, "visible": b.visible} for b in await lesson_blocks(session, x.id)],
                "tasks": [{"type": t.type, "variant": t.variant, "title": t.title, "data": t.data, "points": t.points,
                           "explanation": t.explanation or ""} for t in await lesson_tasks(session, x.id)]})
        out["modules"].append(mod)
    return out


async def import_course(session: AsyncSession, actor: User, payload: dict) -> LmsCourse:
    need_editor(actor)
    if not isinstance(payload, dict) or payload.get("format") != "lisan-lms-course":
        raise LmsError("Fayl formati noto'g'ri (lisan-lms-course JSON kutilgan)")
    info = payload.get("course") if isinstance(payload.get("course"), dict) else {}
    c = await create_course(session, actor, info.get("title") or "Import qilingan kurs")
    await update_course(session, actor, c, {k: v for k, v in info.items() if k not in ("title", "status")})
    await session.execute(delete(LmsModule).where(LmsModule.course_id == c.id))
    for md in (payload.get("modules") or [])[:200]:
        if not isinstance(md, dict):
            continue
        m = await create_module(session, actor, c, md.get("title") or "Modul")
        m.status = md.get("status") if md.get("status") in ("draft", "published") else "published"
        for ld in (md.get("lessons") or [])[:300]:
            if not isinstance(ld, dict):
                continue
            x = await create_lesson(session, actor, m, ld.get("title") or "Dars")
            await update_lesson(session, actor, x, dict(ld.get("practice") or {}, status=ld.get("status", "draft")))
            for bd in (ld.get("blocks") or [])[:300]:
                if isinstance(bd, dict) and bd.get("type") in BLOCK_TYPES:
                    data = normalize_block(bd["type"], bd.get("data") or {})
                    # kutubxonada yo'q fayl (o'chirilgan yoki boshqa serverniki) butun importni to'xtatmasin
                    ok = await library_ids(session, block_materials(data))
                    if "material_id" in data and data["material_id"] not in ok:
                        data["material_id"] = None
                    if "material_ids" in data:
                        data["material_ids"] = [i for i in data["material_ids"] if i in ok]
                    b = await create_block(session, actor, x, bd["type"], data=data)
                    b.visible = bool(bd.get("visible", True))
            for td in (ld.get("tasks") or [])[:500]:
                if isinstance(td, dict) and td.get("type") in G.TASK_TYPES:
                    await create_task(session, actor, x, td["type"], variant=td.get("variant", 1),
                                      title=str(td.get("title") or ""), data=td.get("data") or {},
                                      points=td.get("points", 1), explanation=str(td.get("explanation") or ""))
    return c


# =================================================================================== kutubxona (Material.library)
async def library(session: AsyncSession, folder: str | None = None, q: str = "", public_only: bool = False) -> list[Material]:
    stmt = select(Material).where(Material.library.is_(True), Material.deleted_at.is_(None))
    if folder:
        stmt = stmt.where(Material.folder == folder)
    if q:
        stmt = stmt.where(Material.title.ilike(f"%{q[:100]}%"))
    if public_only:
        stmt = stmt.where(Material.public.is_(True))
    return list(await session.scalars(stmt.order_by(Material.folder, Material.id.desc()).limit(1000)))


async def library_folders(session: AsyncSession, public_only: bool = False) -> list[dict]:
    stmt = select(Material.folder, func.count()).where(Material.library.is_(True), Material.deleted_at.is_(None))
    if public_only:
        stmt = stmt.where(Material.public.is_(True))
    return [{"name": f or "", "count": n} for f, n in (await session.execute(stmt.group_by(Material.folder))).all()]
