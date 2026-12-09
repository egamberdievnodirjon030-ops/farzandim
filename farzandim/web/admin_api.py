"""Boshqaruv paneli API (administrator va o'qituvchi): kurs tuzish (modul → dars → bloklar, o'yin topshiriqlari,
matndan import), video/fayl yuklash (bo'laklab), o'quvchilar, to'lovlar, jonli darslar, xodimlar, sozlamalar, statistika.
"""
from __future__ import annotations

from sqlalchemy import func, or_, select

from ..models import Course, LiveLesson, Media, Payment, Role, User
from ..security import normalize_phone, pretty_phone
from ..services import accounts as A
from ..services import billing as B
from ..services import gamify as GM
from ..services import grading as G
from ..services import live as LV
from ..services import lms as L
from ..services import media as MD
from ..services import settings as SET
from ..services import stats as ST
from ..services.errors import AppError
from ..timeutil import iso
from .api import _id, block_view, course_card, media_of, user_json

STAFF = Role.STAFF
ADMIN = (Role.ADMIN,)


def course_json(c: Course) -> dict:
    return course_card(c) | {"description": c.description or "", "status": c.status,
                             "free_navigation": c.free_navigation, "certificate_enabled": c.certificate_enabled}


def lesson_json(x) -> dict:
    return {"id": x.id, "title": x.title, "status": x.status, "module_id": x.module_id, "course_id": x.course_id,
            "practice": {k[2:]: getattr(x, k) for k in L.PRACTICE_FIELDS}}


def meta() -> dict:
    return {"subjects": L.SUBJECTS, "block_types": [{"id": k, "label": v[0], "hint": v[1]} for k, v in L.BLOCK_TYPES.items()],
            "task_types": [{"id": k, "label": v["label"]} for k, v in G.TASK_TYPES.items()], "modes": L.MODES,
            "import_help": G.IMPORT_HELP, "colors": list(L.COLORS), "grades": [2, 3, 4, 5, 6]}


# =================================================================================== statistika
async def overview(session, ctx, user, request, body):
    data = await ST.overview(session, ctx.tz)
    if user.role != Role.ADMIN:
        data.pop("revenue_month", None)
    return data


# =================================================================================== kurslar
async def courses(session, ctx, user, request, body):
    return {"courses": [course_json(r["course"]) | {"lessons": r["lessons"], "tasks": r["tasks"],
                                                    "learners": r["learners"]} for r in await L.list_courses(session)],
            "meta": meta()}


async def course_create(session, ctx, user, request, body):
    c = await L.create_course(session, user, body.get("title", ""), {k: v for k, v in body.items() if k != "title"})
    return {"course": course_json(c)}


async def course_get(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    modules = await L.tree(session, c.id)
    return {"course": course_json(c), "meta": meta(),
            "modules": [{"id": m["module"].id, "title": m["module"].title, "status": m["module"].status,
                         "lessons": [{"id": i["lesson"].id, "title": i["lesson"].title, "status": i["lesson"].status,
                                      "tasks": i["tasks"], "video": i["video"], "mode": i["lesson"].p_mode}
                                     for i in m["lessons"]]} for m in modules]}


async def course_save(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    await L.update_course(session, user, c, body)
    return {"course": course_json(c)}


async def course_delete(session, ctx, user, request, body):
    await L.delete_course(session, user, await L.get_course(session, _id(request)))
    return {"ok": True}


async def course_reorder(session, ctx, user, request, body):
    await L.reorder(session, user, await L.get_course(session, _id(request)), body.get("layout") or [])
    return {"ok": True}


async def module_create(session, ctx, user, request, body):
    m = await L.create_module(session, user, await L.get_course(session, _id(request)), body.get("title", ""))
    return {"id": m.id}


async def module_save(session, ctx, user, request, body):
    await L.update_module(session, user, await L.get_module(session, _id(request)), body)
    return {"ok": True}


async def module_delete(session, ctx, user, request, body):
    await L.delete_module(session, user, await L.get_module(session, _id(request)))
    return {"ok": True}


async def lesson_create(session, ctx, user, request, body):
    x = await L.create_lesson(session, user, await L.get_module(session, _id(request)), body.get("title", ""))
    return {"id": x.id}


async def task_out(session, ctx, t) -> dict:
    d = L.task_dict(t)
    d["media"] = await media_of(session, ctx, t.media_id)
    return d


async def lesson_edit(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    c = await L.get_course(session, x.course_id)
    return {"lesson": lesson_json(x), "course": course_json(c), "meta": meta(),
            "blocks": [await block_view(session, ctx, b) for b in await L.lesson_blocks(session, x.id)],
            "tasks": [await task_out(session, ctx, t) for t in await L.lesson_tasks(session, x.id)]}


async def lesson_save(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    fields = {k: v for k, v in body.items() if k in ("title", "status")}
    for k, v in (body.get("practice") or {}).items():
        fields["p_" + k] = v
    await L.update_lesson(session, user, x, fields)
    return {"lesson": lesson_json(x)}


async def lesson_delete(session, ctx, user, request, body):
    await L.delete_lesson(session, user, await L.get_lesson(session, _id(request)))
    return {"ok": True}


async def lesson_copy(session, ctx, user, request, body):
    x = await L.duplicate_lesson(session, user, await L.get_lesson(session, _id(request)))
    return {"id": x.id}


async def block_create(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    b = await L.create_block(session, user, x, str(body.get("type") or ""),
                             G.clamp_int(body.get("after_id"), 1, None, None), body.get("data"))
    return {"block": await block_view(session, ctx, b)}


async def block_save(session, ctx, user, request, body):
    b = await L.get_block(session, _id(request))
    await L.update_block(session, user, b, body.get("data") if isinstance(body.get("data"), dict) else None,
                         body.get("visible"))
    return {"block": await block_view(session, ctx, b)}


async def block_delete(session, ctx, user, request, body):
    await L.delete_block(session, user, await L.get_block(session, _id(request)))
    return {"ok": True}


async def blocks_order(session, ctx, user, request, body):
    await L.reorder_blocks(session, user, await L.get_lesson(session, _id(request)), body.get("ids") or [])
    return {"ok": True}


async def task_create(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    t = await L.create_task(session, user, x, str(body.get("type") or ""))
    return {"task": await task_out(session, ctx, t)}


async def task_save(session, ctx, user, request, body):
    t = await L.get_task(session, _id(request))
    await L.update_task(session, user, t, body)
    return {"task": await task_out(session, ctx, t)}


async def task_delete(session, ctx, user, request, body):
    await L.delete_task(session, user, await L.get_task(session, _id(request)))
    return {"ok": True}


async def task_copy(session, ctx, user, request, body):
    t = await L.copy_task(session, user, await L.get_task(session, _id(request)))
    return {"task": await task_out(session, ctx, t)}


async def tasks_order(session, ctx, user, request, body):
    await L.reorder_tasks(session, user, await L.get_lesson(session, _id(request)), body.get("ids") or [])
    return {"ok": True}


async def tasks_import(session, ctx, user, request, body):
    x = await L.get_lesson(session, _id(request))
    r = await L.import_tasks(session, user, x, str(body.get("text") or ""), dry_run=bool(body.get("dry_run")))
    return {"created": r["created"], "errors": r["errors"],
            "preview": [{"type": t["type"], "label": G.TASK_TYPES[t["type"]]["label"], "title": t["title"],
                         "answer": G.describe_solution(t)} for t in r["tasks"]]}


# =================================================================================== fayllar (video, rasm, PDF)
async def media_chunk(session, ctx, user, request, body):
    """Katta fayl bo'laklab yuklanadi (har biri 16 MB gacha): sekin internet va uzilishlarga chidamli."""
    cfg = ctx.config
    part = MD.part_path(cfg, user.id, request.query.get("uid", ""))
    seq = G.clamp_int(request.query.get("seq"), 1, None, None)
    if not seq:
        raise AppError("seq noto'g'ri")
    part.parent.mkdir(parents=True, exist_ok=True)
    marker = part.with_suffix(".seq")
    done = int(marker.read_text() or 0) if marker.exists() else 0
    if seq <= done:
        return {"ok": True, "dup": True, "size": part.stat().st_size if part.exists() else 0}
    if seq != done + 1:
        raise AppError(f"Bo'laklar tartibi buzildi (kutilgan {done + 1})", 409)
    have = part.stat().st_size if part.exists() else 0
    limit, size = MD.max_bytes(cfg), 0
    with part.open("ab") as fh:
        async for chunk in request.content.iter_chunked(256 * 1024):
            size += len(chunk)
            if size > MD.CHUNK_MAX or have + size > limit:
                fh.truncate(have)
                raise AppError(f"Fayl {cfg.upload_max_mb} MB dan katta", 413)
            fh.write(chunk)
    marker.write_text(str(seq))
    return {"ok": True, "size": have + size}


async def media_finish(session, ctx, user, request, body):
    """Bo'laklab yuklangan fayl → Media. body: {"upload": {"uid","name","mime"}, "title"}"""
    up = body.get("upload") if isinstance(body.get("upload"), dict) else None
    if not up:
        raise AppError("Fayl yuklanmagan")
    part = MD.part_path(ctx.config, user.id, str(up.get("uid", "")))
    if not part.exists() or part.stat().st_size == 0:
        raise AppError("Fayl yuklanmagan — qaytadan urinib ko'ring")
    name = G.clean_str(up.get("name"), 200) or "fayl"
    rel = MD.new_disk_name(name)
    dest = MD.root(ctx.config) / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    part.replace(dest)
    part.with_suffix(".seq").unlink(missing_ok=True)
    m = await MD.register(session, user, rel, name, G.clean_str(up.get("mime"), 100), dest.stat().st_size,
                          title=G.clean_str(body.get("title"), 200) or name)
    return {"media": MD.describe(ctx.config, m)}


async def media_list(session, ctx, user, request, body):
    kind = request.query.get("kind", "")
    q = select(Media).where(Media.deleted_at.is_(None), Media.private.is_(False))
    if kind:
        q = q.where(Media.kind == kind)
    rows = await session.scalars(q.order_by(Media.id.desc()).limit(200))
    return {"items": [MD.describe(ctx.config, m) for m in rows]}


# =================================================================================== o'quvchilar
async def students(session, ctx, user, request, body):
    grade = G.clamp_int(request.query.get("grade"), 1, 11, None)
    text = (request.query.get("q") or "").strip()[:100]
    q = select(User).where(User.role == Role.STUDENT)
    if grade:
        q = q.where(User.grade == grade)
    if request.query.get("inactive") != "1":
        q = q.where(User.is_active.is_(True))
    if text:
        digits = "".join(ch for ch in text if ch.isdigit())
        conds = [User.full_name.ilike(f"%{text}%")] + ([User.phone.like(f"%{digits}%")] if digits else [])
        parents = select(User.id).where(User.role == Role.PARENT, or_(*conds))
        q = q.where(or_(User.full_name.ilike(f"%{text}%"), User.parent_id.in_(parents)))
    kids = list(await session.scalars(q.order_by(User.id.desc()).limit(300)))
    parents = {p.id: p for p in await session.scalars(select(User).where(User.id.in_([k.parent_id for k in kids] or [-1])))}
    out = []
    for k in kids:
        p = parents.get(k.parent_id)
        out.append(user_json(k) | {"active": k.is_active, "created_at": iso(k.created_at),
                                   "last_seen_at": iso(k.last_seen_at), "xp": await GM.total_xp(session, k.id),
                                   "streak": await GM.streak(session, ctx.tz, k.id),
                                   "parent": {"name": p.full_name, "phone": pretty_phone(p.phone)} if p else None})
    return {"students": out}


async def student_report(session, ctx, user, request, body):
    k = await session.get(User, _id(request))
    if k is None or k.role != Role.STUDENT:
        raise AppError("O'quvchi topilmadi", 404)
    return {"child": user_json(k) | {"active": k.is_active}} | await ST.child_report(session, ctx.tz, k)


async def student_grant(session, ctx, user, request, body):
    k = await session.get(User, _id(request))
    if k is None or k.role != Role.STUDENT:
        raise AppError("O'quvchi topilmadi", 404)
    await B.grant(session, user, k, body.get("days"))
    return {"student": user_json(k)}


async def student_active(session, ctx, user, request, body):
    k = await session.get(User, _id(request))
    if k is None or k.role != Role.STUDENT:
        raise AppError("O'quvchi topilmadi", 404)
    k.is_active = bool(body.get("active"))
    return {"ok": True}


# =================================================================================== to'lovlar
async def payments(session, ctx, user, request, body):
    status = request.query.get("status") or "pending"
    q = select(Payment)
    if status != "all":
        q = q.where(Payment.status == status)
    rows = list(await session.scalars(q.order_by(Payment.id.desc()).limit(200)))
    ids = {p.child_id for p in rows} | {p.parent_id for p in rows}
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(ids or {-1})))}
    out = []
    for p in rows:
        out.append(B.payment_json(p, users.get(p.child_id), users.get(p.parent_id),
                                  await media_of(session, ctx, p.receipt_id)))
    pending = await session.scalar(select(func.count()).select_from(Payment).where(Payment.status == "pending")) or 0
    return {"payments": out, "pending": pending}


async def payment_decide(session, ctx, user, request, body):
    p = await session.get(Payment, _id(request))
    if p is None:
        raise AppError("To'lov topilmadi", 404)
    await B.decide(session, user, p, request.match_info["action"] == "approve", body.get("note") or "")
    return {"ok": True, "status": p.status}


# =================================================================================== jonli darslar
async def live_save(session, ctx, user, request, body):
    x = None
    if request.match_info.get("id"):
        x = await session.get(LiveLesson, _id(request))
        if x is None:
            raise AppError("Jonli dars topilmadi", 404)
    x = await LV.save(session, ctx.tz, user, body, x)
    return {"item": (await LV.live_items(session, ctx.config, [x], user, staff=True))[0]}


async def live_chat(session, ctx, user, request, body):
    """Video dars chati jurnali (bolalar xavfsizligi: administrator va o'qituvchi ko'radi)."""
    from ..models import LiveChat

    rows = await session.scalars(select(LiveChat).where(LiveChat.live_id == _id(request))
                                 .order_by(LiveChat.id).limit(2000))
    return {"items": [{"name": c.name, "text": c.text, "at": iso(c.created_at)} for c in rows]}


async def live_delete(session, ctx, user, request, body):
    x = await session.get(LiveLesson, _id(request))
    if x is not None:
        await session.delete(x)
    return {"ok": True}


# =================================================================================== xodimlar va sozlamalar
async def staff_list(session, ctx, user, request, body):
    rows = await session.scalars(select(User).where(User.role.in_(Role.STAFF)).order_by(User.role, User.id))
    return {"staff": [user_json(u) | {"active": u.is_active, "last_seen_at": iso(u.last_seen_at)} for u in rows]}


async def staff_create(session, ctx, user, request, body):
    u = await A.create_staff(session, str(body.get("role") or ""), body.get("name", ""), body.get("phone", ""),
                             body.get("password", ""))
    return {"user": user_json(u)}


async def staff_update(session, ctx, user, request, body):
    u = await session.get(User, _id(request))
    if u is None or u.role not in Role.STAFF:
        raise AppError("Xodim topilmadi", 404)
    if "active" in body:
        if u.id == user.id:
            raise AppError("O'zingizni o'chira olmaysiz")
        u.is_active = bool(body["active"])
    if body.get("password"):
        from ..security import hash_password, password_problem

        if problem := password_problem(body["password"]):
            raise AppError(problem)
        u.password_hash = hash_password(body["password"])
    if body.get("phone"):
        p = normalize_phone(body["phone"])
        if not p:
            raise AppError("Telefon raqami noto'g'ri")
        other = await A.by_phone(session, p)
        if other is not None and other.id != u.id:
            raise AppError("Bu raqam band", 409)
        u.phone = p
    return {"user": user_json(u)}


async def parent_reset(session, ctx, user, request, body):
    """Ota-ona parolini unutsa: administrator yangi parol o'rnatadi (o'quvchi kartasidan)."""
    k = await session.get(User, _id(request))
    parent = await session.get(User, k.parent_id) if k is not None and k.parent_id else None
    if parent is None:
        raise AppError("Ota-ona topilmadi", 404)
    from ..security import hash_password, password_problem

    if problem := password_problem(body.get("password", "")):
        raise AppError(problem)
    parent.password_hash = hash_password(body["password"])
    return {"ok": True}


async def settings_get(session, ctx, user, request, body):
    return {"settings": await SET.all_settings(session), "labels": SET.LABELS}


async def settings_save(session, ctx, user, request, body):
    return {"settings": await SET.update(session, body.get("settings") or {})}


def register(add) -> None:
    add("GET", "admin/overview", overview, STAFF)
    add("GET", "admin/courses", courses, STAFF)
    add("POST", "admin/courses", course_create, STAFF)
    add("GET", "admin/courses/{id}", course_get, STAFF)
    add("POST", "admin/courses/{id}", course_save, STAFF)
    add("POST", "admin/courses/{id}/delete", course_delete, ADMIN)
    add("POST", "admin/courses/{id}/reorder", course_reorder, STAFF)
    add("POST", "admin/courses/{id}/modules", module_create, STAFF)
    add("POST", "admin/modules/{id}", module_save, STAFF)
    add("POST", "admin/modules/{id}/delete", module_delete, STAFF)
    add("POST", "admin/modules/{id}/lessons", lesson_create, STAFF)
    add("GET", "admin/lessons/{id}", lesson_edit, STAFF)
    add("POST", "admin/lessons/{id}", lesson_save, STAFF)
    add("POST", "admin/lessons/{id}/delete", lesson_delete, STAFF)
    add("POST", "admin/lessons/{id}/copy", lesson_copy, STAFF)
    add("POST", "admin/lessons/{id}/blocks", block_create, STAFF)
    add("POST", "admin/lessons/{id}/blocks/order", blocks_order, STAFF)
    add("POST", "admin/lessons/{id}/tasks", task_create, STAFF)
    add("POST", "admin/lessons/{id}/tasks/order", tasks_order, STAFF)
    add("POST", "admin/lessons/{id}/tasks/import", tasks_import, STAFF)
    add("POST", "admin/blocks/{id}", block_save, STAFF)
    add("POST", "admin/blocks/{id}/delete", block_delete, STAFF)
    add("POST", "admin/tasks/{id}", task_save, STAFF)
    add("POST", "admin/tasks/{id}/delete", task_delete, STAFF)
    add("POST", "admin/tasks/{id}/copy", task_copy, STAFF)
    add("POST", "admin/media/chunk", media_chunk, STAFF, raw_body=True)
    add("POST", "admin/media", media_finish, STAFF)
    add("GET", "admin/media", media_list, STAFF)
    add("GET", "admin/students", students, STAFF)
    add("GET", "admin/students/{id}", student_report, STAFF)
    add("POST", "admin/students/{id}/grant", student_grant, ADMIN)
    add("POST", "admin/students/{id}/active", student_active, ADMIN)
    add("POST", "admin/students/{id}/parent-password", parent_reset, ADMIN)
    add("GET", "admin/payments", payments, ADMIN)
    add("POST", "admin/payments/{id}/{action:approve|reject}", payment_decide, ADMIN)
    add("POST", "admin/live", live_save, STAFF)
    add("POST", "admin/live/{id}", live_save, STAFF)
    add("POST", "admin/live/{id}/delete", live_delete, STAFF)
    add("GET", "admin/live/{id}/chat", live_chat, STAFF)
    add("GET", "admin/staff", staff_list, ADMIN)
    add("POST", "admin/staff", staff_create, ADMIN)
    add("POST", "admin/staff/{id}", staff_update, ADMIN)
    add("GET", "admin/settings", settings_get, ADMIN)
    add("POST", "admin/settings", settings_save, ADMIN)
