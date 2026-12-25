"""Ta'lim bo'limi API: kurs tuzish (modul → dars → bloklar, amaliyot topshiriqlari), o'quvchining o'qishi,
tekshiruv markazi, statistika, kutubxona, reyting, sertifikatlar.

Hammasi platformaning o'z akkauntlari bilan: alohida login yo'q. Rollar — ``services/lms.py`` boshida.
"""
from __future__ import annotations

import json
import mimetypes
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

from aiohttp import web
from sqlalchemy import select

from ..models import (
    Course,
    LmsAnswer,
    LmsBlock,
    LmsCourse,
    LmsExpert,
    LmsGroup,
    LmsLesson,
    LmsMember,
    LmsTask,
    Material,
    Role,
    StudentStatus,
    User,
)
from ..services import exode as X
from ..services import lms as L
from ..services import lms_grading as G
from ..services import lms_stats as LS
from ..services import materials as MS
from ..services import protect
from ..services.core import REAL_ACTOR, audit
from ..services.perms import can, own_reviews

# Yo'nalishlar sharti (rol yoki ruxsat kaliti — services/perms.py)
CT = ("courses.edit", Role.EXPERT)  # darslar va amaliyot: ekspert — faqat o'z kursi (``scoped``)
SEE = ("courses.view", Role.EXPERT)  # ekspert faqat o'ziga biriktirilgan kurslarni ko'radi
LEARN = ("courses.view", Role.STUDENT)
ANSWER_MAX = 50 * 1024 * 1024  # ovozli/yozma javob fayli


def _err(status: int, msg: str):
    from .api import ApiError

    return ApiError(status, msg)


def _id(request, key: str = "id") -> int:
    v = G.clamp_int(request.match_info.get(key), 1, None, None)
    if not v:
        raise _err(400, f"{key} noto'g'ri")
    return v


def wrap(fn):
    """Servis xatolari (LmsError) → API javobi."""
    async def inner(session, ctx, user, request, body):
        try:
            return await fn(session, ctx, user, request, body)
        except L.LmsError as e:
            raise _err(e.status, str(e)) from None
    inner.__name__ = fn.__name__
    return inner


iso = L.iso


async def _course_of(session, kind: str, oid: int) -> int | None:
    if kind == "course":
        return (await L.get_course(session, oid)).id
    if kind == "module":
        return (await L.get_module(session, oid)).course_id
    if kind == "lesson":
        return (await L.get_lesson(session, oid)).course_id
    if kind == "block":
        return (await L.get_lesson(session, (await L.get_block(session, oid)).lesson_id)).course_id
    t = await L.get_task(session, oid)
    return (await L.get_lesson(session, t.lesson_id)).course_id if t.lesson_id else None  # bazadagi topshiriq — kursi yo'q


def scoped(kind: str):
    """Kurs eksperti faqat o'ziga biriktirilgan kursning ichini o'zgartiradi (kind — URL'dagi id nimaning id'si)."""
    def deco(fn):
        async def inner(session, ctx, user, request, body):
            if not can(user, "courses.edit" if request.method == "POST" else "courses.view"):
                try:
                    cid = await _course_of(session, kind, _id(request))
                except L.LmsError as e:
                    raise _err(e.status, str(e)) from None
                if cid is None or not await L.can_edit_course(session, user, cid):
                    raise _err(403, "Bu kurs sizga biriktirilmagan")
            return await fn(session, ctx, user, request, body)
        inner.__name__ = fn.__name__
        return inner
    return deco


async def media(session, ctx, mid) -> dict | None:
    m = await session.get(Material, mid) if mid else None
    if m is None or m.deleted_at:
        return None
    return {"id": m.id, "title": m.title, "type": MS.file_type(m), "kind": m.kind, "name": m.file_name,
            "size": m.size, "ext": (m.file_name or "").rsplit(".", 1)[-1].upper()[:5] if "." in (m.file_name or "") else "",
            "url": MS.file_link(ctx, m) or m.url, "text": m.text if m.kind == "text" else None,
            "view_only": protect.view_only(m)}


def course_json(c: LmsCourse) -> dict:
    return {"id": c.id, "title": c.title, "short": c.short or "", "description": c.description or "",
            "level": c.level or "", "color": c.color, "status": c.status, "platform_course_id": c.platform_course_id,
            "auto_access": c.auto_access, "free_navigation": c.free_navigation, "protect_copy": c.protect_copy,
            "gamification": c.gamification, "stars_per_lesson": c.stars_per_lesson, "stars_per_point": c.stars_per_point,
            "certificate_enabled": c.certificate_enabled, "certificate_min_score": c.certificate_min_score,
            "chat_url": c.chat_url or ""}


def lesson_json(x: LmsLesson) -> dict:
    return {"id": x.id, "title": x.title, "status": x.status, "module_id": x.module_id, "course_id": x.course_id,
            "pinned": list(x.pinned or []),
            "practice": {"enabled": x.p_enabled, "mode": x.p_mode, "description": x.p_description or "",
                         "pass": x.p_pass, "attempts": x.p_attempts, "time_min": x.p_time_min,
                         "deadline_days": x.p_deadline_days, "display": x.p_display,
                         "shuffle_tasks": x.p_shuffle_tasks, "shuffle_options": x.p_shuffle_options}}


def tree_json(modules: list[dict]) -> list[dict]:
    return [{"id": m["module"].id, "title": m["module"].title, "status": m["module"].status, "done": m.get("done"),
             "lessons": [{"id": i["lesson"].id, "title": i["lesson"].title, "status": i["lesson"].status,
                          "blocks": i["blocks"], "tasks": i["tasks"], "practice": i["has_practice"],
                          "mode": i["lesson"].p_mode, "state": i.get("state"), "opened": i.get("opened")}
                         for i in m["lessons"]]} for m in modules]


async def _meta(session) -> dict:
    platform = [{"id": c.id, "name": c.name} for c in await session.scalars(select(Course).order_by(Course.id))]
    staff = [{"id": u.id, "name": u.full_name, "role": u.role} for u in await session.scalars(
        select(User).where(User.role.in_((Role.TEACHER, Role.ADMIN)), User.is_active.is_(True)).order_by(User.full_name))]
    return {"platform_courses": platform, "curators": staff,
            "block_types": [{"id": k, "label": v[0], "hint": v[1]} for k, v in L.BLOCK_TYPES.items()],
            "task_types": [{"id": k, "label": v["label"], "auto": v["auto"]} for k, v in G.TASK_TYPES.items()],
            "modes": L.MODES, "import_help": G.IMPORT_HELP, "colors": list(L.COLORS)}


# =================================================================================== bosh sahifa
@wrap
async def home(session, ctx, user, request, body):
    if user.role == Role.STUDENT:
        d = await L.dashboard(session, ctx.tz, user)
        return {"student": True, "stars": d["stars"], "streak": d["streak"], "week": d["week"], "waiting": d["waiting"],
                "certificates": d["certificates"], "feedback": d["feedback"],
                "continue": {"course": course_json(d["continue"]["course"]), "lesson_id": d["continue"]["current"].id,
                             "lesson": d["continue"]["current"].title, "percent": d["continue"]["percent"]}
                if d["continue"] else None,
                "courses": [dict(course_json(x["course"]), percent=x["percent"], total=x["total"], completed=x["completed"],
                                 stars=x["stars"], current_id=x["current"].id if x["current"] else None,
                                 current=x["current"].title if x["current"] else None) for x in d["courses"]]}
    if user.role == Role.EXPERT and not can(user, "courses.view"):  # kurs eksperti: faqat o'ziga biriktirilgan kurslar, statistika va tekshiruvsiz
        mine = await L.expert_course_ids(session, user.id)
        rows = [r for r in await L.list_courses(session, include_archived=True) if r["course"].id in mine]
        return {"student": False, "can_edit": False, "expert": True, "kpi": None, "waiting": 0,
                "courses": [dict(course_json(r["course"]), modules=r["modules"], lessons=r["lessons"],
                                 published_lessons=r["published_lessons"], learners=r["learners"], waiting=0) for r in rows]}
    manage, grade = can(user, "courses.manage"), can(user, "courses.review")
    scope = await _scope(session, user)
    rows = await L.list_courses(session, include_archived=manage)
    waiting = await L.review_queue(session, user, "waiting") if grade else []
    return {"student": False, "can_edit": manage, "can_import": can(user, "courses.import"),
            "courses": [dict(course_json(r["course"]), modules=r["modules"], lessons=r["lessons"],
                             published_lessons=r["published_lessons"], learners=r["learners"], waiting=r["waiting"])
                        for r in rows if manage or r["course"].status != "archived"],
            "waiting": len(waiting), "kpi": (await LS.overview(session, ctx.tz, 30, scope))["kpi"] if can(user, "courses.stats") else None}


# =================================================================================== kurslar
@wrap
async def course_create(session, ctx, user, request, body):
    if isinstance(body.get("import"), dict):
        c = await L.import_course(session, user, body["import"])
    else:
        c = await L.create_course(session, user, body.get("title", ""), body.get("fields") or {})
    return {"ok": True, "id": c.id}


@wrap
async def course_get(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    if not await L.can_view(session, user, c):
        raise _err(404, "Kurs topilmadi")
    if user.role == Role.STUDENT:
        o = await L.outline(session, user, c)
        m = await L.member_row(session, user.id, c.id)
        group = await session.get(LmsGroup, m.group_id) if m and m.group_id else None
        cert = next((a for a, cc in await L.certificates(session, user.id) if cc.id == c.id), None)
        return {"course": course_json(c), "tree": tree_json(o["modules"]), "percent": o["percent"],
                "total": o["total"], "completed": o["completed"], "current_id": o["current"].id if o["current"] else None,
                "stars": await L.stars(session, user.id, c.id),
                "chat_url": (group.chat_url if group and group.chat_url else c.chat_url) or "",
                "certificate": {"code": cert.code, "score": cert.score, "issued_at": iso(cert.issued_at)} if cert else None}
    groups = list(await session.scalars(select(LmsGroup).where(LmsGroup.course_id == c.id).order_by(LmsGroup.id)))
    members = {}
    for m in await session.scalars(select(LmsMember).where(LmsMember.course_id == c.id, LmsMember.group_id.is_not(None))):
        members[m.group_id] = members.get(m.group_id, 0) + 1
    users = {u.id: u.full_name for u in await session.scalars(select(User).where(
        User.id.in_({g.curator_id for g in groups if g.curator_id} or {-1})))}
    return {"course": course_json(c), "tree": tree_json(await L.tree(session, c.id)),
            "can_edit": await L.can_edit_course(session, user, c.id), "can_manage": can(user, "courses.manage"),
            "can_enroll": can(user, "courses.enroll"), "can_stats": can(user, "courses.stats"),
            "can_review": can(user, "courses.review"), "experts": await _experts_of(session, c.id),
            "groups": [{"id": g.id, "title": g.title, "curator_id": g.curator_id, "curator": users.get(g.curator_id),
                        "chat_url": g.chat_url or "", "access_days": g.access_days, "members": members.get(g.id, 0)}
                       for g in groups], "meta": await _meta(session)}


@wrap
async def course_save(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    await L.update_course(session, user, c, body)
    return {"ok": True, "course": course_json(c)}


@wrap
async def course_delete(session, ctx, user, request, body):
    await L.delete_course(session, user, await L.get_course(session, _id(request)))
    return {"ok": True}


@wrap
async def course_export(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    data = json.dumps(await L.export_course(session, c), ensure_ascii=False, indent=1, default=str)
    name = re.sub(r"[^\w-]+", "-", c.title)[:40] or "kurs"
    return web.Response(text=data, content_type="application/json", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}.json"})


@wrap
async def course_reorder(session, ctx, user, request, body):
    await L.reorder(session, user, await L.get_course(session, _id(request)), body.get("layout") or [])
    return {"ok": True}


@wrap
async def module_create(session, ctx, user, request, body):
    m = await L.create_module(session, user, await L.get_course(session, _id(request)), body.get("title", ""))
    return {"ok": True, "id": m.id}


@wrap
async def module_save(session, ctx, user, request, body):
    await L.update_module(session, user, await L.get_module(session, _id(request)), body)
    return {"ok": True}


@wrap
async def module_delete(session, ctx, user, request, body):
    await L.delete_module(session, user, await L.get_module(session, _id(request)))
    return {"ok": True}


@wrap
async def lesson_create(session, ctx, user, request, body):
    x = await L.create_lesson(session, user, await L.get_module(session, _id(request)), body.get("title", ""))
    return {"ok": True, "id": x.id}


# =================================================================================== dars muharriri
async def _block_view(session, ctx, b: LmsBlock, editor: bool) -> dict:
    d = dict(b.data or {})
    out = {"id": b.id, "type": b.type, "visible": b.visible, "data": d}
    if b.type in ("video", "audio", "image") and d.get("material_id"):
        out["media"] = await media(session, ctx, d["material_id"])
    elif b.type == "files":
        out["files"] = [x for x in [await media(session, ctx, i) for i in d.get("material_ids") or []] if x]
    elif b.type == "quiz" and not editor:
        out["data"] = {"task": G.public_task(L.quiz_task(b), __import__("random").Random(b.id), True)}
    return out


@wrap
async def lesson_edit(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    c = await L.get_course(session, x.course_id)
    tasks = await L.lesson_tasks(session, x.id)
    out_tasks = []
    for t in tasks:
        td = L.task_dict(t)
        td["media"] = await media(session, ctx, t.media_id) if t.media_id else None
        out_tasks.append(td)
    return {"lesson": lesson_json(x), "course": {"id": c.id, "title": c.title, "color": c.color},
            "blocks": [await _block_view(session, ctx, b, True) for b in await L.lesson_blocks(session, x.id)],
            "tasks": out_tasks, "pinned": [m for m in [await media(session, ctx, i) for i in x.pinned or []] if m],
            "variants": sorted({t.variant for t in tasks}) or [1], "can_edit": await L.can_edit_course(session, user, c.id),
            "meta": dict(await _meta(session), max_mb=MS.course_max_mb(ctx))}


@wrap
async def lesson_save(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    fields = dict(body)
    for k, v in (body.get("practice") or {}).items():
        fields["p_" + k] = v
    await L.update_lesson(session, user, x, fields)
    return {"ok": True, "lesson": lesson_json(x)}


@wrap
async def lesson_delete(session, ctx, user, request, body):
    await L.delete_lesson(session, user, await L.get_lesson(session, _id(request)))
    return {"ok": True}


@wrap
async def lesson_copy(session, ctx, user, request, body):
    x = await L.duplicate_lesson(session, user, await L.get_lesson(session, _id(request)))
    return {"ok": True, "id": x.id}


@wrap
async def block_create(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    b = await L.create_block(session, user, x, str(body.get("type") or ""),
                             after_id=G.clamp_int(body.get("after_id"), 1, None, None) if body.get("after_id") else None)
    return {"ok": True, "block": await _block_view(session, ctx, b, True)}


@wrap
async def block_save(session, ctx, user, request, body):
    b = await L.get_block(session, _id(request))
    data = body.get("data") if isinstance(body.get("data"), dict) else None
    if data is None and body.get("material_id") and b.type in ("video", "audio", "image", "files"):
        # fonda yuklangan fayl tayyor bo'ldi — blokning qolgan maydonlariga (sarlavha, tavsif) tegilmaydi
        m = await session.get(Material, G.clamp_int(body["material_id"], 1, None, 0))
        if m is None or not m.library or m.deleted_at:
            raise _err(404, "Fayl topilmadi")
        data = dict(b.data or {})
        if b.type == "files":
            data["material_ids"] = [i for i in data.get("material_ids") or [] if i != m.id] + [m.id]
        else:
            data["material_id"] = m.id
    await L.update_block(session, user, b, data, body.get("visible"))
    return {"ok": True, "block": await _block_view(session, ctx, b, True)}


@wrap
async def block_delete(session, ctx, user, request, body):
    await L.delete_block(session, user, await L.get_block(session, _id(request)))
    return {"ok": True}


@wrap
async def block_copy(session, ctx, user, request, body):
    b = await L.get_block(session, _id(request))
    x = await L.get_lesson(session, b.lesson_id)
    nb = await L.create_block(session, user, x, b.type, after_id=b.id, data=dict(b.data or {}),
                              have=L.block_materials(b.data))
    return {"ok": True, "block": await _block_view(session, ctx, nb, True)}


@wrap
async def blocks_order(session, ctx, user, request, body):
    await L.reorder_blocks(session, user, await L.get_lesson(session, _id(request)), body.get("ids") or [])
    return {"ok": True}


async def _task_out(session, ctx, t: LmsTask) -> dict:
    td = L.task_dict(t)
    td["media"] = await media(session, ctx, t.media_id) if t.media_id else None
    return td


@wrap
async def task_create(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    t = await L.create_task(session, user, x, str(body.get("type") or ""), variant=body.get("variant") or 1)
    return {"ok": True, "task": await _task_out(session, ctx, t)}


@wrap
async def task_save(session, ctx, user, request, body):
    t = await L.get_task(session, _id(request))
    await L.update_task(session, user, t, body)
    return {"ok": True, "task": await _task_out(session, ctx, t)}


@wrap
async def task_delete(session, ctx, user, request, body):
    await L.delete_task(session, user, await L.get_task(session, _id(request)))
    return {"ok": True}


@wrap
async def task_copy(session, ctx, user, request, body):
    t = await L.get_task(session, _id(request))
    x = await L.get_lesson(session, t.lesson_id) if t.lesson_id else None
    nt = await L.copy_task(session, user, t, x)
    return {"ok": True, "task": await _task_out(session, ctx, nt)}


@wrap
async def task_to_bank(session, ctx, user, request, body):
    t = await L.get_task(session, _id(request))
    await L.copy_task(session, user, t, None, in_bank=True)
    return {"ok": True}


@wrap
async def tasks_order(session, ctx, user, request, body):
    await L.reorder_tasks(session, user, await L.get_lesson(session, _id(request)), body.get("ids") or [])
    return {"ok": True}


@wrap
async def tasks_import(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    text = str(body.get("text") or "")[:100000]
    if body.get("preview"):
        parsed, errors = G.parse_tasks(text)
        return {"ok": not errors, "errors": errors,
                "tasks": [{"type": p["type"], "label": G.TASK_TYPES[p["type"]]["label"], "title": p["title"],
                           "points": p["points"]} for p in parsed]}
    created, errors = await L.import_tasks(session, user, x, text, G.clamp_int(body.get("variant"), 1, 20, 1))
    return {"ok": not errors, "errors": errors, "created": len(created)}


@wrap
async def tasks_from_bank(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    n = 0
    for tid in (body.get("ids") or [])[:100]:
        t = await session.get(LmsTask, G.clamp_int(tid, 1, None, 0) or 0)
        if t is not None and t.in_bank:
            await L.copy_task(session, user, t, x)
            n += 1
    return {"ok": True, "added": n}


@wrap
async def bank_list(session, ctx, user, request, body):
    rows = await L.bank(session, request.query.get("q", ""), request.query.get("type", ""))
    return {"tasks": [L.task_dict(t) for t in rows], "types": [{"id": k, "label": v["label"]} for k, v in G.TASK_TYPES.items()]}


@wrap
async def bank_delete(session, ctx, user, request, body):
    t = await L.get_task(session, _id(request))
    if not t.in_bank:
        raise _err(400, "Bu topshiriq bazada emas")
    await L.delete_task(session, user, t)
    return {"ok": True}


# =================================================================================== guruhlar va o'quvchilar
@wrap
async def group_save(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    g = None
    if body.get("id"):
        g = await session.get(LmsGroup, G.clamp_int(body["id"], 1, None, 0) or 0)
        if g is None or g.course_id != c.id:
            raise _err(404, "Guruh topilmadi")
    g = await L.save_group(session, user, c, body, g)
    return {"ok": True, "id": g.id}


@wrap
async def group_delete(session, ctx, user, request, body):
    g = await session.get(LmsGroup, _id(request))
    if g is None:
        raise _err(404, "Guruh topilmadi")
    await L.delete_group(session, user, g)
    return {"ok": True}


async def _scope(session, user) -> set[int] | None:
    return await L.teacher_student_ids(session, user.id) if own_reviews(user) else None


@wrap
async def course_students(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    gid = G.clamp_int(request.query.get("group"), 1, None, None) if request.query.get("group") else None
    rows = await LS.students(session, c, gid, request.query.get("q", ""), await _scope(session, user))
    return {"students": rows, "can_edit": can(user, "courses.enroll")}


@wrap
async def students_pick(session, ctx, user, request, body):
    q = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True))
    if request.query.get("q"):
        q = q.where(User.full_name.ilike(f"%{request.query['q'][:80]}%"))
    else:
        q = q.where(User.status.in_(L.STUDENT_OK + (StudentStatus.SUSPENDED,)))
    rows = list(await session.scalars(q.order_by(User.full_name).limit(300)))
    return {"students": [{"id": u.id, "name": u.full_name, "status": u.status, "course_id": u.course_id} for u in rows]}


@wrap
async def course_enroll(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    group = None
    if body.get("group_id"):
        group = await session.get(LmsGroup, G.clamp_int(body["group_id"], 1, None, 0) or 0)
        if group is None or group.course_id != c.id:
            raise _err(404, "Guruh topilmadi")
    missing: list[str] = []
    students: list[User] = []
    if body.get("text"):
        students, missing = await L.find_students(session, str(body["text"])[:20000])
    ids = [G.clamp_int(i, 1, None, 0) for i in (body.get("student_ids") or [])][:500]
    if ids:
        students += list(await session.scalars(select(User).where(User.id.in_(ids), User.role == Role.STUDENT)))
    if not students:
        raise _err(400, "O'quvchi tanlanmagan" + (": " + "; ".join(missing[:10]) if missing else ""))
    n = await L.enroll(session, user, c, students, group, _opt(body.get("access_days")))
    return {"ok": True, "added": n, "updated": len(students) - n, "missing": missing}


def _opt(v):
    return G.clamp_int(v, 1, 3650, None) if v not in (None, "", 0, "0") else None


@wrap
async def course_unenroll(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    await L.unenroll(session, user, c, G.clamp_int(body.get("user_id"), 1, None, 0) or 0)
    return {"ok": True}


# =================================================================================== statistika
@wrap
async def stats_overview(session, ctx, user, request, body):
    days = G.clamp_int(request.query.get("days"), 7, 180, 30)
    return await LS.overview(session, ctx.tz, days, await _scope(session, user))


@wrap
async def stats_course(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    out = await LS.course(session, c, await _scope(session, user))
    return dict(out, course=course_json(c), rating=await L.leaderboard(session, "week", c.id, 10))


@wrap
async def stats_lesson(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    return dict(await LS.practice(session, x, await _scope(session, user)), lesson={"id": x.id, "title": x.title})


# =================================================================================== tekshiruv markazi
@wrap
async def review_list(session, ctx, user, request, body):
    q = request.query
    cid = G.clamp_int(q.get("course"), 1, None, None) if q.get("course") else None
    rows = await L.review_queue(session, user, q.get("status", "waiting"), cid, q.get("mine") == "1", q.get("q", ""))
    courses = [{"id": c.id, "title": c.title} for c in await session.scalars(
        select(LmsCourse).where(LmsCourse.status != "archived").order_by(LmsCourse.position))]
    return {"items": rows, "courses": courses, "teacher": own_reviews(user)}


@wrap
async def review_get(session, ctx, user, request, body):
    a = await L.own_attempt(session, user, _id(request))
    if user.role == Role.STUDENT:
        raise _err(403, "Ruxsat yo'q")

    async def md(mid):
        return await media(session, ctx, mid)
    return await L.review_payload(session, user, a, md)


@wrap
async def answer_grade(session, ctx, user, request, body):
    ans = await session.get(LmsAnswer, _id(request))
    if ans is None:
        raise _err(404, "Javob topilmadi")
    a = await L.review_answer(session, user, ans, body.get("score"), body.get("comment") or "")
    return {"ok": True, "attempt": L.attempt_json(a)}


@wrap
async def answer_file(session, ctx, user, request, body):
    ans = await session.get(LmsAnswer, _id(request))
    if ans is None or not ans.file_path:
        raise _err(404, "Fayl yo'q")
    await L.own_attempt(session, user, ans.attempt_id)  # o'quvchining o'zi yoki uning o'qituvchisi/rahbariyat
    path = Path(ctx.config.materials_dir) / ans.file_path
    if not path.is_file():
        raise _err(404, "Fayl topilmadi")
    resp = web.FileResponse(path, headers={"Cache-Control": "private, no-store"})
    resp.headers["Content-Disposition"] = f"inline; filename*=UTF-8''{quote(ans.file_name or path.name)}"
    if ans.mime:
        resp.content_type = ans.mime
    return resp


# =================================================================================== o'quvchi: dars va amaliyot
@wrap
async def lesson_view(session, ctx, user, request, body):
    x, c = await L.require_lesson(session, user, _id(request))
    if await protect.teacher_locked(session, REAL_ACTOR.get() or user, user):
        raise _err(403, protect.LOCKED_TEXT)
    await L.open_lesson(session, ctx.tz, user, x, c)
    if protect.GUARD.get():  # himoyalangan rol: ko'rish jurnali (darsdan tashqari ochilgani belgilanadi)
        await protect.log(session, user, lms_lesson_id=x.id, title=f"{c.title} · {x.title}")
    blocks = await L.lesson_blocks(session, x.id, visible_only=True)
    states = await L.block_states(session, user.id, x.id)
    out_blocks = []
    for b in blocks:
        v = await _block_view(session, ctx, b, False)
        st = states.get(b.id, {})
        if b.type == "checklist":
            v["state"] = {"done": st.get("done") or []}
        elif b.type == "quiz" and st:
            v["state"] = dict(st, solution=G.solution(L.quiz_task(b)))
        elif b.type == "poll":
            v["results"] = await L.poll_results(session, b, user.id) if "vote" in st or can(user, "courses.review") else None
        out_blocks.append(v)
    prev_l, next_l = await L.neighbours(session, user, x)
    o = await L.outline(session, user, c)
    progress = (await L.progress_map(session, user.id, c.id)).get(x.id)
    ps = await L.practice_state(session, user, x)
    return {
        "lesson": {"id": x.id, "title": x.title, "status": x.status}, "course": course_json(c),
        "blocks": out_blocks, "pinned": [m for m in [await media(session, ctx, i) for i in x.pinned or []] if m],
        "prev": {"id": prev_l.id, "title": prev_l.title} if prev_l else None,
        "next": {"id": next_l.id, "title": next_l.title} if next_l else None,
        "next_locked": bool(next_l) and next((i["state"] for m in o["modules"] for i in m["lessons"]
                                              if i["lesson"].id == next_l.id), "") == "locked",
        "tree": tree_json(o["modules"]), "percent": o["percent"],
        "progress": {"read": bool(progress and progress.read_at), "completed": bool(progress and progress.completed_at),
                     "feedback": progress.feedback if progress else None},
        "practice": {"has": bool(x.p_enabled and ps["tasks_total"]), "mode": x.p_mode, "mode_label": L.MODES.get(x.p_mode),
                     "description": x.p_description or "", "tasks": ps["tasks_total"], "pass": x.p_pass,
                     "time_min": x.p_time_min, "attempts": x.p_attempts, "attempts_left": ps["attempts_left"],
                     "deadline": iso(ps["deadline"]), "can_start": ps["can_start"], "reason": ps["reason"],
                     "active_id": ps["active"].id if ps["active"] else None,
                     "best": L.attempt_json(ps["best"]) if ps["best"] else None,
                     "history": [L.attempt_json(a) for a in ps["history"][:10]]},
        "preview": user.role != Role.STUDENT,
    }


async def _student_lesson(session, user, lid):
    x, c = await L.require_lesson(session, user, lid)
    if user.role != Role.STUDENT:
        raise _err(403, "Bu amalni o'quvchi bajaradi (siz darsni ko'rib chiqyapsiz)")
    return x, c


@wrap
async def lesson_read(session, ctx, user, request, body):
    x, c = await _student_lesson(session, user, _id(request))
    return await L.mark_read(session, ctx.tz, user, x, c)


@wrap
async def lesson_feedback(session, ctx, user, request, body):
    x, c = await _student_lesson(session, user, _id(request))
    await L.lesson_feedback(session, ctx.tz, user, x, c, body.get("value"), body.get("comment") or "")
    return {"ok": True}


async def _visible_block(session, user, bid) -> LmsBlock:
    b = await L.get_block(session, bid)
    await L.require_lesson(session, user, b.lesson_id)
    if not b.visible:
        raise _err(404, "Blok topilmadi")
    return b


@wrap
async def block_checklist(session, ctx, user, request, body):
    b = await _visible_block(session, user, _id(request))
    return await L.toggle_checklist(session, user, b, body.get("index"), bool(body.get("checked")))


@wrap
async def block_quiz(session, ctx, user, request, body):
    b = await _visible_block(session, user, _id(request))
    if b.type != "quiz":
        raise _err(400, "Bu blok savol emas")
    return await L.check_quiz(session, ctx.tz, user, b, body.get("answer") or {})


@wrap
async def block_poll(session, ctx, user, request, body):
    b = await _visible_block(session, user, _id(request))
    if b.type != "poll":
        raise _err(400, "Bu blok so'rovnoma emas")
    return await L.poll_vote(session, user, b, body.get("option"))


@wrap
async def practice_start(session, ctx, user, request, body):
    x, c = await _student_lesson(session, user, _id(request))
    a = await L.start_attempt(session, ctx.tz, user, x, c)
    return {"ok": True, "id": a.id}


@wrap
async def attempt_get(session, ctx, user, request, body):
    a = await L.own_attempt(session, user, _id(request))

    async def md(mid):
        return await media(session, ctx, mid)
    return await L.attempt_payload(session, user, a, md)


@wrap
async def attempt_answer(session, ctx, user, request, body):
    await L.save_answer(session, user, _id(request), _id(request, "tid"), body.get("answer"))
    return {"ok": True}


@wrap
async def attempt_check(session, ctx, user, request, body):
    return await L.check_task(session, user, _id(request), _id(request, "tid"),
                              body.get("answer") if isinstance(body.get("answer"), dict) else None)


@wrap
async def attempt_submit(session, ctx, user, request, body):
    a = await L.get_attempt(session, _id(request))
    await L.submit(session, a, user)
    return {"ok": True, "attempt": L.attempt_json(a)}


@wrap
async def attempt_file(session, ctx, user, request, body):
    """Ovozli javob (brauzerda yozilgan) yoki yozma javobga fayl: multipart, maydon nomi — file."""
    aid, tid = _id(request), _id(request, "tid")
    await L._editable_answer(session, user, aid, tid)  # avval tekshiramiz — keyin diskka yozamiz
    if not request.content_type.startswith("multipart/"):
        raise _err(400, "Fayl kutilgan")
    root = Path(ctx.config.materials_dir)
    reader = await request.multipart()
    rel = name = mime = None
    async for part in reader:
        if part.name != "file" or not part.filename:
            continue
        rel = "lms/" + MS.new_disk_name(part.filename)
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        with dest.open("wb") as fh:
            while chunk := await part.read_chunk(256 * 1024):
                size += len(chunk)
                if size > ANSWER_MAX:
                    fh.close()
                    dest.unlink(missing_ok=True)
                    raise _err(413, "Fayl 50 MB dan katta")
                fh.write(chunk)
        name, mime = part.filename[:200], part.headers.get("Content-Type", "")[:100]
        break
    if rel is None:
        raise _err(400, "Fayl kelmadi")
    try:
        ans, old = await L.attach_file(session, user, aid, tid, rel, name, mime)
    except BaseException:
        (root / rel).unlink(missing_ok=True)
        raise
    if old and old != rel:
        (root / old).unlink(missing_ok=True)
    return {"ok": True, "answer_id": ans.id}


# =================================================================================== reyting, sertifikatlar
@wrap
async def rating(session, ctx, user, request, body):
    period = "all" if request.query.get("period") == "all" else "week"
    cid = G.clamp_int(request.query.get("course"), 1, None, None) if request.query.get("course") else None
    rows = await L.leaderboard(session, period, cid, 50)
    me = next((r for r in rows if r["user_id"] == user.id), None)
    if user.role == Role.STUDENT:  # boshqa o'quvchilarning to'liq ismi emas — ism va familiya bosh harfi
        for r in rows:
            if r["user_id"] != user.id:
                parts = r["name"].split()
                r["name"] = parts[0] + (f" {parts[1][0]}." if len(parts) > 1 and parts[1] else "") if parts else "—"
    return {"rows": rows, "me": me, "my_stars": await L.stars(session, user.id),
            "streak": await L.streak(session, ctx.tz, user.id) if user.role == Role.STUDENT else None}


@wrap
async def my_certificates(session, ctx, user, request, body):
    base = (ctx.config.public_base_url or "").rstrip("/")
    return {"items": [{"code": a.code, "course": c.title, "color": c.color, "score": a.score, "issued_at": iso(a.issued_at),
                       "url": f"{base}/lms/cert/{a.code}" if base else f"/lms/cert/{a.code}"}
                      for a, c in await L.certificates(session, user.id)]}


async def cert_page(ctx, request: web.Request) -> web.Response:
    """Ochiq tekshirish sahifasi: sertifikat raqami bo'yicha haqiqiyligini ko'rsatadi (kirishsiz)."""
    async with ctx.sessionmaker() as s:
        info = await L.certificate_by_code(s, request.match_info["code"])
    if info is None:
        body = "<h1>Sertifikat topilmadi</h1><p>Raqamni tekshiring.</p>"
        status = 404
    else:
        from ..domain.timeutil import fmt_local

        body = (f'<div class="badge">✔ Haqiqiy sertifikat</div><h1>{escape(info["student"])}</h1>'
                f'<p>«{escape(info["course"])}» kursini muvaffaqiyatli tugatgan.</p>'
                f'<p class="m">Natija: <b>{info["score"]:g}%</b> · Berilgan sana: {escape(fmt_local(info["issued_at"], ctx.tz, False))}'
                f' · Raqam: <b>{escape(info["code"])}</b></p>')
        status = 200
    html = ("<!doctype html><html lang='uz'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Lisan Academy — sertifikat</title><style>body{font-family:system-ui,sans-serif;background:#f4f6fb;margin:0;"
            "display:grid;place-items:center;min-height:100vh;color:#0f172a}main{background:#fff;border-radius:20px;padding:40px 32px;"
            "max-width:560px;margin:16px;box-shadow:0 10px 40px rgba(15,23,42,.08);text-align:center}h1{margin:.4em 0}"
            ".badge{display:inline-block;background:#dcfce7;color:#166534;border-radius:999px;padding:6px 14px;font-weight:600}"
            ".m{color:#475569}.brand{margin-top:24px;color:#2563eb;font-weight:700}</style></head><body><main>"
            f"{body}<div class='brand'>Lisan Academy</div></main></body></html>")
    return web.Response(text=html, content_type="text/html", status=status)


# =================================================================================== kutubxona
def lib_json(ctx, m: Material) -> dict:
    return dict(MS.describe(m), file_url=MS.file_link(ctx, m), folder=m.folder or "", public=bool(m.public))


@wrap
async def library_list(session, ctx, user, request, body):
    student = user.role == Role.STUDENT
    if await protect.teacher_locked(session, REAL_ACTOR.get() or user, user):
        return {"items": [], "folders": [], "locked": protect.LOCKED_TEXT, "can_upload": False, "can_add": False,
                "max_mb": MS.course_max_mb(ctx), "chunk_mb": MS.CHUNK_MAX // 1048576}
    rows = await L.library(session, request.query.get("folder") or None, request.query.get("q", ""), public_only=student)
    return {"items": [lib_json(ctx, m) for m in rows], "folders": await L.library_folders(session, public_only=student),
            "can_upload": can(user, "library.manage"), "can_add": can(user, "library.add"), "max_mb": MS.course_max_mb(ctx), "chunk_mb": MS.CHUNK_MAX // 1048576}


async def library_chunk(session, ctx, user, request, body):
    """Kurs fayli (video dars) bo'laklab: chegarasi kattaroq, diskdagi zaxira tekshiriladi."""
    from .api import material_chunk

    return await material_chunk(session, ctx, user, request, body, limit_mb=MS.course_max_mb(ctx), guard_disk=True)


@wrap
async def library_add(session, ctx, user, request, body):
    """JSON: upload={uid,name,mime,size} (bo'laklab yuklangan fayl) yoki url, yoki text; + title, folder, public."""
    from .api import _part_path

    root = Path(ctx.config.materials_dir)
    title = G.clean_str(body.get("title"), 200)
    folder = G.clean_str(body.get("folder"), 120) or None
    up = body.get("upload") if isinstance(body.get("upload"), dict) else None
    # «ochiq» (hamma o'quvchiga ko'rinadi) — faqat rahbariyat; ekspert fayli kurs darsi orqali ko'rinadi
    m = Material(author_id=user.id, library=True, folder=folder, public=bool(body.get("public")) and can(user, "library.manage"))
    if up:
        part = _part_path(ctx, user, str(up.get("uid", "")))
        if not part.exists() or part.stat().st_size == 0:
            raise _err(400, "Fayl yuklanmagan — qaytadan urinib ko'ring")
        want = G.clamp_int(up.get("size"), 0, None, 0)
        if want and want != part.stat().st_size:
            raise _err(400, "Fayl to'liq yuklanmadi — qaytadan yuklang")
        name = G.clean_str(up.get("name"), 200) or "fayl"
        mime = G.clean_str(up.get("mime"), 100) or mimetypes.guess_type(name)[0] or ""  # ayrim telefonlar turini aytmaydi
        rel = MS.new_disk_name(name)
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        part.replace(root / rel)
        part.with_suffix(".seq").unlink(missing_ok=True)
        size = (root / rel).stat().st_size
        m.kind = ("photo" if mime.startswith("image/") else "video" if mime.startswith("video/")
                  else "audio" if mime.startswith("audio/") else "document")
        m.title, m.file_path, m.file_name, m.mime, m.size = title or MS.title_from(name, "Fayl"), rel, name, mime or None, size
    elif body.get("url"):
        url = G.safe_url(body["url"], allow_other=False)
        if not url:
            raise _err(400, "Havola http:// yoki https:// bilan boshlansin")
        m.kind, m.url, m.title = "link", url, title or "Havola"
    elif G.clean_str(body.get("text")):
        m.kind, m.text, m.title = "text", G.clean_str(body["text"], 20000), title or G.clean_str(body["text"], 60)
    else:
        raise _err(400, "Fayl, havola yoki matn kerak")
    session.add(m)
    await session.flush()
    await audit(session, user, "lms.library.add", "material", m.id)
    return {"ok": True, "item": lib_json(ctx, m)}


async def _lib_item(session, request) -> Material:
    m = await session.get(Material, _id(request))
    if m is None or not m.library or m.deleted_at:
        raise _err(404, "Fayl topilmadi")
    return m


@wrap
async def library_save(session, ctx, user, request, body):
    m = await _lib_item(session, request)
    if "title" in body:
        m.title = G.clean_str(body["title"], 200) or m.title
    if "folder" in body:
        m.folder = G.clean_str(body["folder"], 120) or None
    if "public" in body:
        m.public = bool(body["public"])
    return {"ok": True, "item": lib_json(ctx, m)}


@wrap
async def library_delete(session, ctx, user, request, body):
    m = await _lib_item(session, request)
    await MS.remove(session, ctx, m, user)
    return {"ok": True}


# =================================================================================== kurs ekspertlari
async def _experts_of(session, cid: int) -> list[dict]:
    rows = await session.execute(select(User.id, User.full_name).join(LmsExpert, LmsExpert.user_id == User.id)
                                 .where(LmsExpert.course_id == cid).order_by(User.full_name))
    return [{"id": i, "name": n} for i, n in rows]


async def _expert_user(session, uid) -> User:
    u = await session.get(User, G.clamp_int(uid, 1, None, 0))
    if u is None or u.role != Role.EXPERT:
        raise _err(404, "Kurs eksperti topilmadi")
    return u


async def experts_get(session, ctx, user, request, body):
    """Xodim kartasi: ekspertga qaysi kurslar biriktirilgan (hamma kurslar ro'yxati belgilari bilan)."""
    u = await _expert_user(session, request.query.get("user_id"))
    mine = await L.expert_course_ids(session, u.id)
    rows = await L.list_courses(session, include_archived=True)
    return {"user_id": u.id, "name": u.full_name, "courses": [{"id": r["course"].id, "title": r["course"].title, "status": r["course"].status,
                                          "on": r["course"].id in mine} for r in rows]}


@wrap
async def experts_set(session, ctx, user, request, body):
    u = await _expert_user(session, body.get("user_id"))
    ids = body.get("course_ids") or []
    if not isinstance(ids, list):
        raise _err(400, "course_ids — ro'yxat")
    return {"ok": True, "course_ids": await L.set_expert_courses(session, user, u, ids)}


# =================================================================================== Exode'dan ko'chirish
EXODE_MAX = 300 * 1024 * 1024  # eksport JSON fayli (fayllarning o'zi emas — havolalari)


def _exode_payload(ctx, user, body):
    """JSON: upload={uid} (bo'laklab yuklangan eksport fayli) yoki payload={...}. → (payload, part fayl yo'li)."""
    from .api import _part_path

    if isinstance(body.get("payload"), (dict, list)):
        return body["payload"], None
    up = body.get("upload") if isinstance(body.get("upload"), dict) else None
    if not up:
        raise _err(400, "Exode eksport faylini tanlang")
    part = _part_path(ctx, user, str(up.get("uid", "")))
    if not part.exists() or part.stat().st_size == 0:
        raise _err(400, "Fayl yuklanmagan — qaytadan urinib ko'ring")
    if part.stat().st_size > EXODE_MAX:
        raise _err(413, "Eksport fayli juda katta")
    try:
        return json.loads(part.read_bytes().decode("utf-8-sig")), part
    except (ValueError, UnicodeDecodeError):
        raise _err(400, "Fayl JSON emas — Exode eksport faylini tanlang") from None


@wrap
async def exode_preview(session, ctx, user, request, body):
    payload, _ = _exode_payload(ctx, user, body)
    items = X.summary(X.courses_from_payload(payload))
    sources = [i["source"] for i in items if i["source"]]
    have = set(await session.scalars(select(LmsCourse.source).where(LmsCourse.source.in_(sources)))) if sources else set()
    for i in items:
        i["exists"] = i["source"] in have
    return {"courses": items, "running": X.is_running(ctx)}


@wrap
async def exode_import(session, ctx, user, request, body):
    payload, part = _exode_payload(ctx, user, body)
    if not X.courses_from_payload(payload):
        raise _err(400, "Faylda kurs topilmadi")
    only = {str(x) for x in body["only"]} if isinstance(body.get("only"), list) else None
    if only is not None and not only:
        raise _err(400, "Kamida bitta kursni tanlang")
    X.start_job(ctx, user.id, payload, replace=bool(body.get("replace")), publish=bool(body.get("publish")),
                media=body.get("media", True) is not False, only=only)
    if part is not None:
        part.unlink(missing_ok=True)
        part.with_suffix(".seq").unlink(missing_ok=True)
    await audit(session, user, "lms.exode.start", "lms_course", None, {"only": sorted(only) if only else None})
    return {"ok": True}


@wrap
async def exode_status(session, ctx, user, request, body):
    state = await X.load_state(session)
    running = X.is_running(ctx)
    if state.get("status") == "running" and not running:
        state["status"] = "interrupted"
    return {"state": state or None, "running": running}


# =================================================================================== yo'nalishlar
def register(add) -> None:
    add("GET", "lms/home", home, (*SEE, Role.STUDENT))
    add("POST", "lms/courses", course_create, "courses.manage")
    add("GET", "lms/courses/{id}", course_get, (*SEE, Role.STUDENT))
    add("POST", "lms/courses/{id}", course_save, "courses.manage")
    add("POST", "lms/courses/{id}/delete", course_delete, "courses.manage")
    add("GET", "lms/courses/{id}/export", course_export, "courses.manage")
    add("POST", "lms/courses/{id}/reorder", scoped("course")(course_reorder), CT)
    add("POST", "lms/courses/{id}/modules", scoped("course")(module_create), CT)
    add("POST", "lms/courses/{id}/groups", group_save, "courses.enroll")
    add("GET", "lms/courses/{id}/students", course_students, ("courses.stats", "courses.enroll"))
    add("POST", "lms/courses/{id}/enroll", course_enroll, "courses.enroll")
    add("POST", "lms/courses/{id}/unenroll", course_unenroll, "courses.enroll")
    add("GET", "lms/courses/{id}/stats", stats_course, "courses.stats")
    add("POST", "lms/groups/{id}/delete", group_delete, "courses.enroll")
    add("POST", "lms/modules/{id}", scoped("module")(module_save), CT)
    add("POST", "lms/modules/{id}/delete", scoped("module")(module_delete), CT)
    add("POST", "lms/modules/{id}/lessons", scoped("module")(lesson_create), CT)
    add("GET", "lms/lessons/{id}/edit", scoped("lesson")(lesson_edit), SEE)
    add("GET", "lms/lessons/{id}", lesson_view, (*SEE, Role.STUDENT))
    add("POST", "lms/lessons/{id}", scoped("lesson")(lesson_save), CT)
    add("POST", "lms/lessons/{id}/delete", scoped("lesson")(lesson_delete), CT)
    add("POST", "lms/lessons/{id}/copy", scoped("lesson")(lesson_copy), CT)
    add("POST", "lms/lessons/{id}/blocks", scoped("lesson")(block_create), CT)
    add("POST", "lms/lessons/{id}/blocks/order", scoped("lesson")(blocks_order), CT)
    add("POST", "lms/lessons/{id}/tasks", scoped("lesson")(task_create), CT)
    add("POST", "lms/lessons/{id}/tasks/order", scoped("lesson")(tasks_order), CT)
    add("POST", "lms/lessons/{id}/tasks/import", scoped("lesson")(tasks_import), CT)
    add("POST", "lms/lessons/{id}/tasks/from-bank", scoped("lesson")(tasks_from_bank), CT)
    add("GET", "lms/lessons/{id}/stats", stats_lesson, "courses.stats")
    add("POST", "lms/lessons/{id}/read", lesson_read, LEARN)
    add("POST", "lms/lessons/{id}/feedback", lesson_feedback, LEARN)
    add("POST", "lms/lessons/{id}/start", practice_start, LEARN)
    add("POST", "lms/blocks/{id}", scoped("block")(block_save), CT)
    add("POST", "lms/blocks/{id}/delete", scoped("block")(block_delete), CT)
    add("POST", "lms/blocks/{id}/copy", scoped("block")(block_copy), CT)
    add("POST", "lms/blocks/{id}/checklist", block_checklist, (*SEE, Role.STUDENT))
    add("POST", "lms/blocks/{id}/quiz", block_quiz, (*SEE, Role.STUDENT))
    add("POST", "lms/blocks/{id}/poll", block_poll, (*SEE, Role.STUDENT))
    add("POST", "lms/tasks/{id}", scoped("task")(task_save), CT)
    add("POST", "lms/tasks/{id}/delete", scoped("task")(task_delete), CT)
    add("POST", "lms/tasks/{id}/copy", scoped("task")(task_copy), CT)
    add("POST", "lms/tasks/{id}/bank", scoped("task")(task_to_bank), CT)
    add("GET", "lms/bank", bank_list, CT)
    add("POST", "lms/bank/{id}/delete", bank_delete, "courses.manage")
    add("GET", "lms/students-pick", students_pick, "courses.enroll")
    add("GET", "lms/stats", stats_overview, "courses.stats")
    add("GET", "lms/review", review_list, "courses.review")
    add("GET", "lms/attempts/{id}/review", review_get, "courses.review")
    add("POST", "lms/answers/{id}/grade", answer_grade, "courses.review")
    add("GET", "lms/answers/{id}/file", answer_file, ("courses.review", Role.STUDENT))
    add("GET", "lms/attempts/{id}", attempt_get, ("courses.review", Role.STUDENT))
    add("POST", "lms/attempts/{id}/answer/{tid}", attempt_answer, (Role.STUDENT,))
    add("POST", "lms/attempts/{id}/check/{tid}", attempt_check, (Role.STUDENT,))
    add("POST", "lms/attempts/{id}/file/{tid}", attempt_file, (Role.STUDENT,))
    add("POST", "lms/attempts/{id}/submit", attempt_submit, (Role.STUDENT,))
    add("GET", "lms/rating", rating, ("courses.stats", Role.STUDENT))
    add("GET", "lms/certificates", my_certificates, (Role.STUDENT,))
    add("GET", "lms/library", library_list, ("library.view", Role.STUDENT))
    add("POST", "lms/library", library_add, "library.add")
    add("POST", "lms/library/chunk", library_chunk, "library.add")
    add("POST", "lms/library/{id}", library_save, "library.manage")
    add("POST", "lms/library/{id}/delete", library_delete, "library.manage")
    add("POST", "lms/exode/preview", exode_preview, "courses.import")
    add("POST", "lms/exode/import", exode_import, "courses.import")
    add("GET", "lms/exode/status", exode_status, "courses.import")
    add("GET", "lms/experts", experts_get, "courses.experts")
    add("POST", "lms/experts", experts_set, "courses.experts")


def setup_public(app: web.Application, ctx) -> None:
    async def page(request: web.Request) -> web.Response:
        return await cert_page(ctx, request)

    app.router.add_get("/lms/cert/{code}", page)
