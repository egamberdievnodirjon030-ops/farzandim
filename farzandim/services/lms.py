"""Ta'lim: fanlar (kurslar) → modullar → darslar → bloklar (video, matn, rasm…) + o'yin topshiriqlari.

Lisan Academy ``services/lms.py`` asosida, bolalar platformasi uchun:
- kurs sinfga (2–6) va fanga bog'langan; bola hamma e'lon qilingan kurslarni ko'radi, bosh sahifada — o'z sinfi;
- darslar ketma-ket ochiladi (xarita), har kursning birinchi ``free_lessons`` darsi bepul, qolgani — obuna bilan;
- dars tugashi: o'yin bo'lsa — o'tish foizi, o'yin bo'lmasa — «Videoni ko'rdim».

Rollar: administrator va o'qituvchi kurs tuzadi (``STAFF``); bola o'qiydi; ota-ona natijalarni ko'radi.
"""
from __future__ import annotations

import re
import secrets

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import (
    Activity,
    Answer,
    Attempt,
    Block,
    Certificate,
    Course,
    Lesson,
    Module,
    Progress,
    Role,
    Task,
    User,
    XpEntry,
)
from ..timeutil import local_day, utcnow
from . import grading as G
from .errors import AppError

SUBJECTS = {
    "math": {"title": "Matematika", "emoji": "🔢", "color": "#6c4cf1"},
    "logic": {"title": "Mantiqiy fikrlash", "emoji": "🧩", "color": "#ff8a3d"},
    "english": {"title": "Ingliz tili", "emoji": "🔤", "color": "#1fb5a8"},
    "ona_tili": {"title": "Ona tili", "emoji": "📖", "color": "#ef5da8"},
    "science": {"title": "Tabiiy fanlar", "emoji": "🔬", "color": "#22a35a"},
    "exam": {"title": "Imtihon simulyatori", "emoji": "🏆", "color": "#f2a900"},
}
COLORS = ("#6c4cf1", "#ff8a3d", "#1fb5a8", "#ef5da8", "#22a35a", "#f2a900", "#3d8bfd", "#e5484d")

BLOCK_TYPES = {
    "video": ("Video dars", "Yuklangan video fayl yoki YouTube havolasi"),
    "text": ("Matn", "Qoida, tushuntirish, misollar"),
    "image": ("Rasm", "Sxema, jadval yoki chizma"),
    "audio": ("Audio", "Tinglash, talaffuz"),
    "files": ("Ish varag'i", "PDF yoki boshqa fayl (chop etish uchun)"),
    "message": ("Ustoz maslahati", "Qisqa maslahat yoki eslatma"),
    "divider": ("Bo'lim", "Darsni qismlarga ajratish"),
}
MODES = {"game": "O'yin", "exam": "Imtihon"}


def _s(v, limit: int = 500) -> str:
    return G.clean_str(v, limit)


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on", "ha")
    return bool(v)


def _opt_int(v, lo: int, hi: int):
    if v in (None, "", 0, "0", False):
        return None
    return G.clamp_int(v, lo, hi, None)


def is_editor(user: User) -> bool:
    return user.role in Role.STAFF


def need_editor(user: User) -> None:
    if not is_editor(user):
        raise AppError("Kursni faqat administrator yoki o'qituvchi o'zgartiradi", 403)


def has_access(user: User) -> bool:
    """To'liq kirish: xodim — doim; bola — obuna (yoki sinov) muddati tugamagan bo'lsa."""
    if user.role in Role.STAFF:
        return True
    return bool(user.access_until and user.access_until > utcnow())


async def _get(session: AsyncSession, model, oid, what: str):
    obj = await session.get(model, G.clamp_int(oid, 1, None, 0) or 0)
    if obj is None:
        raise AppError(f"{what} topilmadi", 404)
    return obj


async def get_course(session, cid) -> Course:
    return await _get(session, Course, cid, "Kurs")


async def get_module(session, mid) -> Module:
    return await _get(session, Module, mid, "Modul")


async def get_lesson(session, lid) -> Lesson:
    return await _get(session, Lesson, lid, "Dars")


async def get_block(session, bid) -> Block:
    return await _get(session, Block, bid, "Blok")


async def get_task(session, tid) -> Task:
    return await _get(session, Task, tid, "Topshiriq")


def task_dict(t: Task) -> dict:
    return {"id": t.id, "type": t.type, "title": t.title or "", "data": t.data or {}, "points": float(t.points or 1),
            "explanation": t.explanation or "", "media_id": t.media_id, "tags": t.tags or "",
            "label": G.TASK_TYPES.get(t.type, {}).get("label", t.type), "position": t.position,
            "level": t.level, "hint": t.hint or ""}


# =================================================================================== kurslar
COURSE_FIELDS = {
    "title": ("str", 200), "short": ("str", 500), "description": ("html", 0), "subject": ("subject", 0),
    "grade": ("grade", 0), "color": ("color", 0), "status": (("draft", "published", "archived"), 0),
    "free_navigation": ("bool", 0), "free_lessons": ("int", 100), "certificate_enabled": ("bool", 0),
}


async def list_courses(session: AsyncSession, include_archived: bool = True) -> list[dict]:
    q = select(Course)
    if not include_archived:
        q = q.where(Course.status != "archived")
    courses = list(await session.scalars(q.order_by(Course.grade, Course.position, Course.id)))
    if not courses:
        return []
    ids = [c.id for c in courses]

    async def counts(stmt) -> dict[int, int]:
        return {k: v for k, v in (await session.execute(stmt)).all()}

    lessons = await counts(select(Lesson.course_id, func.count()).where(Lesson.course_id.in_(ids)).group_by(Lesson.course_id))
    tasks = await counts(select(Lesson.course_id, func.count()).join(Task, Task.lesson_id == Lesson.id)
                         .where(Lesson.course_id.in_(ids)).group_by(Lesson.course_id))
    learners = await counts(select(Progress.course_id, func.count(func.distinct(Progress.user_id)))
                            .where(Progress.course_id.in_(ids)).group_by(Progress.course_id))
    return [{"course": c, "lessons": lessons.get(c.id, 0), "tasks": tasks.get(c.id, 0),
             "learners": learners.get(c.id, 0)} for c in courses]


async def create_course(session: AsyncSession, actor: User, title: str, fields: dict | None = None) -> Course:
    need_editor(actor)
    title = _s(title, 200)
    if not title:
        raise AppError("Kurs nomini kiriting")
    pos = (await session.scalar(select(func.max(Course.position)))) or 0
    c = Course(title=title, position=pos + 1)
    session.add(c)
    await session.flush()
    fields = dict(fields or {})
    subject = fields.get("subject") if fields.get("subject") in SUBJECTS else "math"
    fields.setdefault("color", SUBJECTS[subject]["color"])
    await update_course(session, actor, c, fields)
    await create_module(session, actor, c, "1-bo'lim")
    return c


async def update_course(session: AsyncSession, actor: User, c: Course, fields: dict) -> Course:
    need_editor(actor)
    for key, value in (fields or {}).items():
        if key not in COURSE_FIELDS:
            continue
        kind, limit = COURSE_FIELDS[key]
        if kind == "str":
            value = _s(value, limit) or None
            if key == "title" and not value:
                raise AppError("Kurs nomi bo'sh bo'lmasin")
        elif kind == "html":
            value = G.clean_html(value) or None
        elif kind == "bool":
            value = _bool(value)
        elif kind == "int":
            value = G.clamp_int(value, 0, limit, 0)
        elif kind == "color":
            value = value if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else c.color
        elif kind == "subject":
            if value not in SUBJECTS:
                raise AppError("Fan noto'g'ri")
        elif kind == "grade":
            value = G.clamp_int(value, 1, 11, None) if value not in (None, "", 0, "0") else None
        elif isinstance(kind, tuple):
            if value not in kind:
                raise AppError(f"{key}: noto'g'ri qiymat")
        setattr(c, key, value)
    c.updated_at = utcnow()
    return c


async def delete_course(session: AsyncSession, actor: User, c: Course) -> None:
    need_editor(actor)
    for lid in list(await session.scalars(select(Lesson.id).where(Lesson.course_id == c.id))):
        await _delete_lesson_rows(session, lid)
    await session.execute(delete(Module).where(Module.course_id == c.id))
    await session.execute(delete(XpEntry).where(XpEntry.course_id == c.id))
    await session.execute(delete(Certificate).where(Certificate.course_id == c.id))
    await session.execute(delete(Course).where(Course.id == c.id))


# =================================================================================== modullar va darslar
async def create_module(session: AsyncSession, actor: User, c: Course, title: str) -> Module:
    need_editor(actor)
    pos = (await session.scalar(select(func.max(Module.position)).where(Module.course_id == c.id))) or 0
    m = Module(course_id=c.id, title=_s(title, 200) or f"{pos + 1}-bo'lim", position=pos + 1)
    session.add(m)
    await session.flush()
    return m


async def update_module(session: AsyncSession, actor: User, m: Module, fields: dict) -> Module:
    need_editor(actor)
    if "title" in fields:
        m.title = _s(fields["title"], 200) or m.title
    if fields.get("status") in ("draft", "published"):
        m.status = fields["status"]
    return m


async def delete_module(session: AsyncSession, actor: User, m: Module) -> None:
    need_editor(actor)
    for lid in list(await session.scalars(select(Lesson.id).where(Lesson.module_id == m.id))):
        await _delete_lesson_rows(session, lid)
    await session.execute(delete(Module).where(Module.id == m.id))


async def create_lesson(session: AsyncSession, actor: User, m: Module, title: str) -> Lesson:
    need_editor(actor)
    pos = (await session.scalar(select(func.max(Lesson.position)).where(Lesson.module_id == m.id))) or 0
    x = Lesson(course_id=m.course_id, module_id=m.id, title=_s(title, 200) or "Yangi dars", position=pos + 1)
    session.add(x)
    await session.flush()
    return x


PRACTICE_FIELDS = ("p_enabled", "p_mode", "p_description", "p_pass", "p_hearts", "p_time_min", "p_attempts",
                   "p_shuffle_tasks", "p_shuffle_options")


async def update_lesson(session: AsyncSession, actor: User, x: Lesson, fields: dict) -> Lesson:
    need_editor(actor)
    f = fields or {}
    if "title" in f:
        x.title = _s(f["title"], 200) or x.title
    if f.get("status") in ("draft", "published"):
        x.status = f["status"]
    if "p_enabled" in f:
        x.p_enabled = _bool(f["p_enabled"])
    if f.get("p_mode") in MODES:
        x.p_mode = f["p_mode"]
    if "p_description" in f:
        x.p_description = _s(f["p_description"], 3000) or None
    if "p_pass" in f:
        x.p_pass = G.clamp_int(f["p_pass"], 0, 100, 60)
    if "p_hearts" in f:
        x.p_hearts = G.clamp_int(f["p_hearts"], 0, 10, 3)
    if "p_time_min" in f:
        x.p_time_min = _opt_int(f["p_time_min"], 1, 300)
    if "p_attempts" in f:
        x.p_attempts = _opt_int(f["p_attempts"], 1, 100)
    for k in ("p_shuffle_tasks", "p_shuffle_options"):
        if k in f:
            setattr(x, k, _bool(f[k]))
    x.updated_at = utcnow()
    return x


async def _delete_lesson_rows(session: AsyncSession, lid: int) -> None:
    aids = list(await session.scalars(select(Attempt.id).where(Attempt.lesson_id == lid)))
    if aids:
        await session.execute(delete(Answer).where(Answer.attempt_id.in_(aids)))
    await session.execute(delete(Attempt).where(Attempt.lesson_id == lid))
    await session.execute(delete(Progress).where(Progress.lesson_id == lid))
    await session.execute(delete(Task).where(Task.lesson_id == lid))
    await session.execute(delete(Block).where(Block.lesson_id == lid))
    await session.execute(delete(Lesson).where(Lesson.id == lid))


async def delete_lesson(session: AsyncSession, actor: User, x: Lesson) -> None:
    need_editor(actor)
    await _delete_lesson_rows(session, x.id)


async def duplicate_lesson(session: AsyncSession, actor: User, src: Lesson) -> Lesson:
    need_editor(actor)
    m = await get_module(session, src.module_id)
    x = await create_lesson(session, actor, m, f"{src.title} (nusxa)")
    for k in PRACTICE_FIELDS:
        setattr(x, k, getattr(src, k))
    for b in await lesson_blocks(session, src.id):
        session.add(Block(lesson_id=x.id, type=b.type, position=b.position, data=dict(b.data or {}), visible=b.visible))
    for t in await lesson_tasks(session, src.id):
        session.add(Task(lesson_id=x.id, type=t.type, position=t.position, title=t.title, data=dict(t.data or {}),
                         points=t.points, explanation=t.explanation, media_id=t.media_id, tags=t.tags,
                         level=t.level, hint=t.hint))
    await session.flush()
    return x


async def reorder(session: AsyncSession, actor: User, c: Course, layout: list) -> None:
    """layout: [{"id": modul_id, "lessons": [dars_id, ...]}, ...] — modullar va darslar tartibi (ko'chirish ham)."""
    need_editor(actor)
    mods = {m.id: m for m in await session.scalars(select(Module).where(Module.course_id == c.id))}
    lessons = {x.id: x for x in await session.scalars(select(Lesson).where(Lesson.course_id == c.id))}
    for mpos, item in enumerate(layout or [], start=1):
        if not isinstance(item, dict):
            continue
        m = mods.get(G.clamp_int(item.get("id"), 1, None, 0))
        if m is None:
            continue
        m.position = mpos
        for lpos, lid in enumerate(item.get("lessons") or [], start=1):
            x = lessons.get(G.clamp_int(lid, 1, None, 0))
            if x is not None:
                x.module_id, x.position = m.id, lpos


async def tree(session: AsyncSession, cid: int, published_only: bool = False) -> list[dict]:
    mq = select(Module).where(Module.course_id == cid)
    lq = select(Lesson).where(Lesson.course_id == cid)
    if published_only:
        mq = mq.where(Module.status == "published")
        lq = lq.where(Lesson.status == "published")
    modules = list(await session.scalars(mq.order_by(Module.position, Module.id)))
    lessons = list(await session.scalars(lq.order_by(Lesson.position, Lesson.id)))
    tasks = {k: v for k, v in (await session.execute(
        select(Task.lesson_id, func.count()).join(Lesson, Lesson.id == Task.lesson_id)
        .where(Lesson.course_id == cid).group_by(Task.lesson_id))).all()}
    videos = set(await session.scalars(select(Block.lesson_id).join(Lesson, Lesson.id == Block.lesson_id)
                                       .where(Lesson.course_id == cid, Block.type == "video")))
    by_mod: dict[int, list] = {}
    for x in lessons:
        by_mod.setdefault(x.module_id, []).append({
            "lesson": x, "tasks": tasks.get(x.id, 0), "video": x.id in videos,
            "has_practice": bool(x.p_enabled) and tasks.get(x.id, 0) > 0})
    return [{"module": m, "lessons": by_mod.get(m.id, [])} for m in modules]


async def ordered_lessons(session: AsyncSession, cid: int, published_only: bool = True) -> list[Lesson]:
    out = []
    for m in await tree(session, cid, published_only):
        out += [x["lesson"] for x in m["lessons"]]
    return out


# =================================================================================== bloklar
def normalize_block(btype: str, data: dict | None) -> dict:
    d = dict(data or {})

    def media_id():
        return G.clamp_int(d.get("media_id"), 1, None, None) if d.get("media_id") else None

    if btype == "text":
        return {"title": _s(d.get("title"), 300), "html": G.clean_html(d.get("html"))}
    if btype in ("image", "video", "audio"):
        return {"title": _s(d.get("title"), 300), "url": G.safe_url(d.get("url"), allow_other=False),
                "media_id": media_id(), "caption": _s(d.get("caption"), 2000)}
    if btype == "files":
        ids = [G.clamp_int(x, 1, None, None) for x in (d.get("media_ids") or [])]
        return {"title": _s(d.get("title"), 300), "media_ids": [i for i in dict.fromkeys(ids) if i][:20]}
    if btype == "message":
        tone = d.get("tone") if d.get("tone") in ("tip", "info", "warning") else "tip"
        return {"author": _s(d.get("author"), 100), "html": G.clean_html(d.get("html")), "tone": tone}
    if btype == "divider":
        return {"title": _s(d.get("title"), 200)}
    raise AppError("Noma'lum blok turi")


async def create_block(session: AsyncSession, actor: User, x: Lesson, btype: str, after_id: int | None = None,
                       data: dict | None = None) -> Block:
    need_editor(actor)
    if btype not in BLOCK_TYPES:
        raise AppError("Noma'lum blok turi")
    payload = normalize_block(btype, data or {})
    blocks = await lesson_blocks(session, x.id)
    ref = next((b for b in blocks if b.id == after_id), None) if after_id else None
    pos = (ref.position + 1) if ref else (max((b.position for b in blocks), default=0) + 1)
    if ref:
        for b in blocks:
            if b.position >= pos:
                b.position += 1
    b = Block(lesson_id=x.id, type=btype, position=pos, data=payload, visible=True)
    session.add(b)
    x.updated_at = utcnow()
    await session.flush()
    return b


async def update_block(session: AsyncSession, actor: User, b: Block, data: dict | None = None, visible=None) -> Block:
    need_editor(actor)
    if data is not None:
        b.data = normalize_block(b.type, data)
    if visible is not None:
        b.visible = _bool(visible)
    b.updated_at = utcnow()
    return b


async def delete_block(session: AsyncSession, actor: User, b: Block) -> None:
    need_editor(actor)
    await session.execute(delete(Block).where(Block.id == b.id))


async def reorder_blocks(session: AsyncSession, actor: User, x: Lesson, ids: list) -> None:
    need_editor(actor)
    blocks = {b.id: b for b in await session.scalars(select(Block).where(Block.lesson_id == x.id))}
    for pos, bid in enumerate(ids or [], start=1):
        b = blocks.get(G.clamp_int(bid, 1, None, 0))
        if b is not None:
            b.position = pos


async def lesson_blocks(session: AsyncSession, lid: int, visible_only: bool = False) -> list[Block]:
    q = select(Block).where(Block.lesson_id == lid)
    if visible_only:
        q = q.where(Block.visible.is_(True))
    return list(await session.scalars(q.order_by(Block.position, Block.id)))


# =================================================================================== topshiriqlar
async def lesson_tasks(session: AsyncSession, lid: int) -> list[Task]:
    return list(await session.scalars(select(Task).where(Task.lesson_id == lid).order_by(Task.position, Task.id)))


async def create_task(session: AsyncSession, actor: User, x: Lesson, ttype: str, *, title: str | None = None,
                      data: dict | None = None, points=1, explanation: str = "", tags: str = "",
                      level=None, hint: str = "", media_id: int | None = None) -> Task:
    need_editor(actor)
    if ttype not in G.TASK_TYPES:
        raise AppError("Noma'lum topshiriq turi")
    dt, dd = G.default_task(ttype)
    pos = (await session.scalar(select(func.max(Task.position)).where(Task.lesson_id == x.id))) or 0
    t = Task(lesson_id=x.id, type=ttype, position=pos + 1, title=_s(title, 5000) if title is not None else dt,
             data=G.normalize_data(ttype, data) if data is not None else dd,
             points=float(min(100.0, max(0.5, float(points or 1)))), explanation=_s(explanation, 3000) or None,
             tags=_s(tags, 300) or None, level=G.level_of(level), hint=_s(hint, 1000) or None, media_id=media_id)
    session.add(t)
    x.updated_at = utcnow()
    await session.flush()
    return t


async def update_task(session: AsyncSession, actor: User, t: Task, fields: dict) -> Task:
    need_editor(actor)
    f = fields or {}
    if "title" in f:
        t.title = _s(f["title"], 5000)
    if "data" in f:
        t.data = G.normalize_data(t.type, f["data"] if isinstance(f["data"], dict) else {})
    if "points" in f:
        try:
            t.points = float(min(100.0, max(0.5, float(f["points"]))))
        except (TypeError, ValueError):
            raise AppError("Ball noto'g'ri") from None
    if "explanation" in f:
        t.explanation = _s(f["explanation"], 3000) or None
    if "tags" in f:
        t.tags = _s(f["tags"], 300) or None
    if "level" in f:
        t.level = G.level_of(f["level"])
    if "hint" in f:
        t.hint = _s(f["hint"], 1000) or None
    if "media_id" in f:
        t.media_id = G.clamp_int(f["media_id"], 1, None, None) if f["media_id"] else None
    t.updated_at = utcnow()
    return t


async def delete_task(session: AsyncSession, actor: User, t: Task) -> None:
    need_editor(actor)
    await session.execute(delete(Task).where(Task.id == t.id))


async def copy_task(session: AsyncSession, actor: User, t: Task) -> Task:
    need_editor(actor)
    x = await get_lesson(session, t.lesson_id)
    return await create_task(session, actor, x, t.type, title=t.title, data=t.data, points=t.points,
                             explanation=t.explanation or "", tags=t.tags or "", level=t.level, hint=t.hint or "",
                             media_id=t.media_id)


async def reorder_tasks(session: AsyncSession, actor: User, x: Lesson, ids: list) -> None:
    need_editor(actor)
    tasks = {t.id: t for t in await session.scalars(select(Task).where(Task.lesson_id == x.id))}
    for pos, tid in enumerate(ids or [], start=1):
        t = tasks.get(G.clamp_int(tid, 1, None, 0))
        if t is not None:
            t.position = pos


async def import_tasks(session: AsyncSession, actor: User, x: Lesson, text: str, dry_run: bool = False) -> dict:
    need_editor(actor)
    parsed, errors = G.parse_tasks(text)
    if dry_run or errors:
        return {"tasks": parsed, "errors": errors, "created": 0}
    for p in parsed:
        await create_task(session, actor, x, p["type"], title=p["title"], data=p["data"], points=p["points"],
                          explanation=p.get("explanation", ""), tags=p.get("tags", ""), level=p.get("level"),
                          hint=p.get("hint", ""))
    return {"tasks": parsed, "errors": [], "created": len(parsed)}


# =================================================================================== bolaning yo'li: xarita, progress
async def visible_courses(session: AsyncSession, user: User, grade: int | None = None) -> list[Course]:
    q = select(Course).where(Course.status == "published")
    if grade:
        q = q.where((Course.grade == grade) | Course.grade.is_(None))
    return list(await session.scalars(q.order_by(Course.position, Course.id)))


def can_view(user: User, c: Course) -> bool:
    return user.role in Role.STAFF or c.status == "published"


async def progress_map(session: AsyncSession, user_id: int, cid: int) -> dict[int, Progress]:
    return {p.lesson_id: p for p in await session.scalars(select(Progress).where(
        Progress.user_id == user_id, Progress.course_id == cid))}


async def outline(session: AsyncSession, user: User, c: Course) -> dict:
    """Kurs xaritasi: har bir dars holati — done / current / open / locked, ``premium`` — obuna kerak."""
    staff = user.role in Role.STAFF
    modules = await tree(session, c.id, published_only=not staff)
    prog = await progress_map(session, user.id, c.id)
    sequential = not c.free_navigation
    access = has_access(user)
    unlocked, current, total, completed, stars, index = True, None, 0, 0, 0, 0
    for m in modules:
        for item in m["lessons"]:
            x = item["lesson"]
            p = prog.get(x.id)
            item["index"] = index
            item["premium"] = not staff and not access and index >= (c.free_lessons or 0)
            index += 1
            total += 1
            item["stars"] = p.stars if p else 0
            item["best"] = round(p.best_percent) if p else 0
            stars += item["stars"]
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
        m["done"] = sum(1 for i in m["lessons"] if i["state"] == "done")
    return {"course": c, "modules": modules, "total": total, "completed": completed, "stars": stars,
            "max_stars": total * 3, "percent": round(100 * completed / total) if total else 0, "current": current}


def lesson_state(o: dict, lid: int) -> dict | None:
    return next((i for m in o["modules"] for i in m["lessons"] if i["lesson"].id == lid), None)


async def require_lesson(session: AsyncSession, user: User, lid) -> tuple[Lesson, Course]:
    x = await get_lesson(session, lid)
    c = await get_course(session, x.course_id)
    if not can_view(user, c):
        raise AppError("Bu kurs hali ochilmagan", 403)
    if user.role not in Role.STAFF:
        item = lesson_state(await outline(session, user, c), x.id)
        if item is None:
            raise AppError("Dars topilmadi", 404)
        if item["premium"]:
            raise AppError("Bu dars obuna bilan ochiladi. Ota-onangizdan obunani yoqishni so'rang", 402, "premium")
        if item["state"] == "locked":
            raise AppError("Bu dars hali yopiq: avvalgi darsni tugating", 403, "locked")
    return x, c


async def mark_activity(session: AsyncSession, tz: str, user_id: int) -> None:
    day = local_day(tz)
    if await session.scalar(select(Activity.id).where(Activity.user_id == user_id, Activity.day == day)) is None:
        session.add(Activity(user_id=user_id, day=day))
        await session.flush()


async def open_lesson(session: AsyncSession, tz: str, user: User, x: Lesson) -> Progress | None:
    if user.role != Role.STUDENT:
        return None
    p = await session.scalar(select(Progress).where(Progress.user_id == user.id, Progress.lesson_id == x.id))
    if p is None:
        p = Progress(user_id=user.id, lesson_id=x.id, course_id=x.course_id, opened_at=utcnow())
        session.add(p)
        await session.flush()
    await mark_activity(session, tz, user.id)
    return p


async def practice_required(session: AsyncSession, x: Lesson) -> bool:
    if not x.p_enabled:
        return False
    return bool(await session.scalar(select(func.count()).select_from(Task).where(Task.lesson_id == x.id)))


async def mark_read(session: AsyncSession, tz: str, user: User, x: Lesson, c: Course) -> dict:
    """«Videoni ko'rdim»: o'yinsiz dars shu bilan tugaydi; o'yinli darsda — o'yinga yo'l ochiladi."""
    p = await open_lesson(session, tz, user, x)
    if p is None:
        return {"completed": False, "needs_practice": False, "xp": 0}
    p.read_at = p.read_at or utcnow()
    done, xp = await try_complete(session, user, x, c)
    return {"completed": done, "needs_practice": (not done) and await practice_required(session, x), "xp": xp}


LESSON_XP = 20


async def try_complete(session: AsyncSession, user: User, x: Lesson, c: Course) -> tuple[bool, int]:
    """Dars tugadimi? Tugasa — progress belgilanadi, birinchi marta +20 XP. Qaytaradi (tugadi, berilgan XP)."""
    p = await session.scalar(select(Progress).where(Progress.user_id == user.id, Progress.lesson_id == x.id))
    if p is not None and p.completed_at:
        return True, 0
    if await practice_required(session, x):
        if p is None or (p.best_percent or 0) < (x.p_pass or 0) or not await session.scalar(
                select(func.count()).select_from(Attempt).where(Attempt.user_id == user.id, Attempt.lesson_id == x.id,
                                                                Attempt.status == "done")):
            return False, 0
    elif p is None or p.read_at is None:
        return False, 0
    now = utcnow()
    p.read_at = p.read_at or now
    p.completed_at = now
    xp = 0
    if await session.scalar(select(XpEntry.id).where(XpEntry.user_id == user.id, XpEntry.reason == "lesson",
                                                     XpEntry.ref_id == x.id)) is None:
        session.add(XpEntry(user_id=user.id, course_id=c.id, amount=LESSON_XP, reason="lesson", ref_id=x.id))
        xp = LESSON_XP
    await session.flush()
    await check_certificate(session, user, c)
    return True, xp


async def neighbours(session: AsyncSession, user: User, x: Lesson) -> tuple[Lesson | None, Lesson | None]:
    lessons = await ordered_lessons(session, x.course_id, published_only=user.role not in Role.STAFF)
    ids = [i.id for i in lessons]
    if x.id not in ids:
        return None, None
    i = ids.index(x.id)
    return (lessons[i - 1] if i > 0 else None), (lessons[i + 1] if i + 1 < len(lessons) else None)


# =================================================================================== sertifikatlar
async def course_score(session: AsyncSession, user_id: int, cid: int) -> float | None:
    # faqat mashqi bor darslar hisoblanadi (video/matnli darslar foizni pasaytirmasin)
    rows = list(await session.scalars(select(Progress.best_percent).where(
        Progress.user_id == user_id, Progress.course_id == cid, Progress.completed_at.is_not(None),
        Progress.lesson_id.in_(select(Task.lesson_id)))))
    return round(sum(rows) / len(rows), 1) if rows else None


async def check_certificate(session: AsyncSession, user: User, c: Course) -> Certificate | None:
    if not c.certificate_enabled or user.role != Role.STUDENT:
        return None
    if await session.scalar(select(Certificate.id).where(Certificate.user_id == user.id, Certificate.course_id == c.id)):
        return None
    lessons = await ordered_lessons(session, c.id)
    if not lessons:
        return None
    done = {p.lesson_id for p in (await progress_map(session, user.id, c.id)).values() if p.completed_at}
    if any(x.id not in done for x in lessons):
        return None
    while True:
        code = "FZ-" + "-".join(secrets.token_hex(2).upper() for _ in range(2))
        if not await session.scalar(select(Certificate.id).where(Certificate.code == code)):
            break
    cert = Certificate(code=code, user_id=user.id, course_id=c.id, score=await course_score(session, user.id, c.id) or 0)
    session.add(cert)
    await session.flush()
    return cert


async def certificates(session: AsyncSession, user_id: int) -> list[tuple[Certificate, Course]]:
    rows = (await session.execute(select(Certificate, Course).join(Course, Course.id == Certificate.course_id)
                                  .where(Certificate.user_id == user_id)
                                  .order_by(Certificate.issued_at.desc()))).all()
    return [(a, b) for a, b in rows]


async def certificate_by_code(session: AsyncSession, code: str) -> dict | None:
    code = re.sub(r"[^A-Z0-9-]", "", str(code or "").upper())[:20]
    row = (await session.execute(select(Certificate, Course, User).join(Course, Course.id == Certificate.course_id)
                                 .join(User, User.id == Certificate.user_id).where(Certificate.code == code))).first()
    if row is None:
        return None
    cert, c, u = row
    return {"code": cert.code, "course": c.title, "student": u.full_name, "score": cert.score,
            "issued_at": cert.issued_at, "color": c.color, "grade": c.grade}
