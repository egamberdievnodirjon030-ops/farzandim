"""Mashqlar API: o'qituvchi yaratadi/baholaydi, o'quvchi topshiradi (matn, ovoz yozuvi, fayl/rasm)."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

from aiohttp import web
from sqlalchemy import select

from ..models import Exercise, Material, Role, StudentStatus, Submission, User
from ..services import exercises as exs
from ..services import materials, protect
from ..services.core import REAL_ACTOR
from ..services.perms import can

VIEW = ("exercises.view", "exercises.edit", Role.TEACHER, Role.STUDENT)


def _err(status: int, msg: str, code: str = "error"):
    from .api import ApiError

    return ApiError(status, msg, code)


def _iso(dt) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def _sub_json(sub: Submission | None, reveal: bool = False) -> dict | None:
    if sub is None:
        return None
    out = {"id": sub.id, "status": sub.status, "score": sub.score, "auto_score": sub.auto_score,
           "max_score": sub.max_score, "comment": sub.comment, "attempts": sub.attempts,
           "submitted_at": _iso(sub.submitted_at), "graded_at": _iso(sub.graded_at),
           "student": sub.student.full_name, "student_id": sub.student_id}
    if reveal:
        _, marks = exs.auto_score(sub.exercise, sub.answers)
        out.update(answers={k: ({"name": v.get("name"), "mime": v.get("mime"), "size": v.get("size"), "file": True}
                                if isinstance(v, dict) else v) for k, v in sub.answers.items()},
                   marks=marks, manual=sub.manual)
    return out


def _ex_json(ex: Exercise) -> dict:
    return {"id": ex.id, "title": ex.title, "instructions": ex.instructions, "status": ex.status,
            "max_score": ex.max_score, "due_at": _iso(ex.due_at), "created_at": _iso(ex.created_at),
            "author": ex.author.full_name, "author_id": ex.author_id,
            "student": ex.student.full_name if ex.student else None, "student_id": ex.student_id,
            "material": {"id": ex.material.id, "title": ex.material.title, "kind": ex.material.kind,
                         "type": materials.file_type(ex.material), "icon": materials.ICON.get(ex.material.kind, "📄"),
                         "url": ex.material.url} if ex.material and not ex.material.deleted_at else None,
            "count": len(ex.questions), "types": sorted({q["type"] for q in ex.questions})}


def mat_json(ctx, user, m: Material) -> dict:
    """Ilovada ko'rsatish uchun: tur, imzolangan havola, fayl serverda bormi (video ko'rinishi uchun)."""
    return dict(materials.describe(m), file_url=materials.file_link(ctx, m), local=materials.disk_path(ctx, m) is not None,
                can_delete=materials.can_delete(user, m))


async def _my_subs(session, user, ex_ids) -> dict[int, Submission]:
    if user.role != Role.STUDENT or not ex_ids:
        return {}
    return {s.exercise_id: s for s in await session.scalars(select(Submission).where(
        Submission.student_id == user.id, Submission.exercise_id.in_(list(ex_ids))))}


async def exercise_counts(session, user) -> dict[int, dict]:
    """Material → unga bog'langan mashqlar soni (o'quvchida — yana nechtasi bajarilmagan)."""
    rows = [ex for ex in await exs.visible_for(session, user, limit=500) if ex.material_id]
    subs = await _my_subs(session, user, {ex.id for ex in rows})
    out: dict[int, dict] = {}
    for ex in rows:
        c = out.setdefault(ex.material_id, {"exercises": 0, "ex_todo": 0})
        c["exercises"] += 1
        sub = subs.get(ex.id)
        if user.role == Role.STUDENT and ex.status == "published" and (sub is None or sub.status == "returned"):
            c["ex_todo"] += 1
    return out


async def material_detail(session, ctx, user, request, body):
    """Material ochilganda: ko'rish uchun havola, shu material bo'yicha mashqlar va boshqa materiallar."""
    from .api import _int

    m = await session.get(Material, _int(request.match_info["id"], "id"))
    if m is None or not await materials.can_see(session, user, m):
        raise _err(404, "Material topilmadi")
    if m.author_id != user.id and await protect.teacher_locked(session, REAL_ACTOR.get() or user, user):
        raise _err(403, protect.LOCKED_TEXT)
    if protect.GUARD.get() and protect.view_only(m):  # himoyalangan rol: ko'rish jurnali
        await protect.log(session, user, material=m)
    out = mat_json(ctx, user, m)
    linked = sorted(await exs.visible_for(session, user, material_id=m.id), key=lambda e: e.id)
    subs = await _my_subs(session, user, {ex.id for ex in linked})
    items = []
    for ex in linked:
        item = _ex_json(ex)
        if user.role == Role.STUDENT:
            item["mine"] = _sub_json(subs.get(ex.id))
        else:
            item["stats"] = await exs.stats(session, ex)
            item["can_edit"] = exs.can_edit(user, ex)
        items.append(item)
    others = [x for x in await materials.visible_for(session, user, limit=60) if x.id != m.id]
    others.sort(key=lambda x: (x.author_id != m.author_id, x.student_id != m.student_id))  # avval shu o'qituvchiniki
    counts = await exercise_counts(session, user)
    out.update(exercises=items, related=[dict(mat_json(ctx, user, x), **counts.get(x.id, {})) for x in others[:8]],
               can_add_exercise=can(user, "exercises.edit") and (m.author_id == user.id or user.role != Role.TEACHER))
    return out


async def _exercise(session, user, request) -> Exercise:
    from .api import _int

    ex = await session.get(Exercise, _int(request.match_info["id"], "id"))
    if ex is None or not await exs.can_see(session, user, ex):
        raise _err(404, "Mashq topilmadi")
    return ex


async def list_view(session, ctx, user, request, body):
    rows = await exs.visible_for(session, user)
    out = []
    for ex in rows:
        item = _ex_json(ex)
        if user.role == Role.STUDENT:
            sub = await session.scalar(select(Submission).where(Submission.exercise_id == ex.id,
                                                                Submission.student_id == user.id))
            item["mine"] = _sub_json(sub)
        else:
            item["stats"] = await exs.stats(session, ex)
            item["can_edit"] = exs.can_edit(user, ex)
        out.append(item)
    extra: dict = {}
    if can(user, "exercises.edit"):
        if user.role == Role.TEACHER and not can(user, "students.view"):
            studs = await materials.teacher_students(session, user.id)
        else:
            studs = list(await session.scalars(select(User).where(
                User.role == Role.STUDENT, User.is_active.is_(True),
                User.status.in_(StudentStatus.RETAINED + (StudentStatus.SUSPENDED, StudentStatus.AGREED)))
                .order_by(User.full_name).limit(300)))
        mats = await materials.visible_for(session, user, limit=100)
        extra = {"students": [{"id": u.id, "name": u.full_name} for u in studs],
                 "materials": [{"id": m.id, "title": m.title, "kind": m.kind} for m in mats],
                 "types": exs.TYPE_UZ, "can_create": True}
    return {"exercises": out, **extra}


async def detail(session, ctx, user, request, body):
    ex = await _exercise(session, user, request)
    out = _ex_json(ex)
    if ex.material and not ex.material.deleted_at:
        out["material"] = mat_json(ctx, user, ex.material)  # mashq ustida — video/rasm/PDF shu yerda ochiladi
    if user.role == Role.STUDENT:
        sub = await session.scalar(select(Submission).where(Submission.exercise_id == ex.id,
                                                            Submission.student_id == user.id))
        reveal = bool(sub and sub.status == "graded")
        out.update(questions=exs.public_questions(ex, reveal), mine=_sub_json(sub, reveal=bool(sub)))
    else:
        out.update(questions=ex.questions, stats=await exs.stats(session, ex), can_edit=exs.can_edit(user, ex))
    return out


async def save(session, ctx, user, request, body):
    ex = None
    if body.get("id"):
        ex = await session.get(Exercise, int(body["id"]))
        if ex is None or ex.deleted_at:
            raise _err(404, "Mashq topilmadi")
    try:
        ex = await exs.save(session, ctx, user, body, ex)
        sent = await exs.publish(session, ctx, user, ex) if body.get("publish") else 0
    except PermissionError as e:
        raise _err(403, str(e)) from None
    return {"ok": True, "id": ex.id, "status": ex.status, "notified": sent}


async def action(session, ctx, user, request, body):
    from ..domain.timeutil import utcnow
    from ..services.core import audit

    ex = await _exercise(session, user, request)
    if not exs.can_edit(user, ex):
        raise _err(403, "Faqat muallif")
    a = request.match_info["action"]
    if a == "publish":
        return {"ok": True, "notified": await exs.publish(session, ctx, user, ex)}
    if a == "close":
        ex.status = "closed"
    elif a == "reopen":
        ex.status = "published"
    elif a == "delete":
        ex.deleted_at = utcnow()
    else:
        raise _err(404, "Amal topilmadi")
    await audit(session, user, f"exercise.{a}", "exercise", ex.id)
    return {"ok": True}


async def submit(session, ctx, user, request, body):
    ex = await _exercise(session, user, request)
    root = Path(ctx.config.materials_dir)
    files: dict[str, dict] = {}
    answers: dict = {}
    written: list[Path] = []
    try:
        if request.content_type.startswith("multipart/"):
            reader = await request.multipart()
            async for part in reader:
                if part.name == "answers":
                    answers = json.loads(await part.text() or "{}")
                elif part.name and part.name.startswith("file_") and part.filename:
                    rel = "subs/" + materials.new_disk_name(part.filename)
                    dest = root / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    size = 0
                    with dest.open("wb") as fh:
                        while chunk := await part.read_chunk(256 * 1024):
                            size += len(chunk)
                            if size > materials.max_bytes(ctx):
                                raise _err(413, f"Fayl {ctx.config.upload_max_mb} MB dan katta")
                            fh.write(chunk)
                    written.append(dest)
                    files[part.name[5:]] = {"file": rel, "name": part.filename[:200],
                                            "mime": part.headers.get("Content-Type", "")[:100], "size": size}
        else:
            answers = body.get("answers") or {}
        if not isinstance(answers, dict):
            raise _err(400, "Javoblar noto'g'ri")
        sub = await exs.submit(session, ctx, user, ex, answers, files)
    except PermissionError as e:
        for p in written:
            p.unlink(missing_ok=True)
        raise _err(403, str(e)) from None
    except BaseException:
        for p in written:
            p.unlink(missing_ok=True)
        raise
    return {"ok": True, "status": sub.status, "score": sub.score, "auto_score": sub.auto_score,
            "max_score": sub.max_score}


async def submissions(session, ctx, user, request, body):
    ex = await _exercise(session, user, request)
    if user.role == Role.STUDENT:
        raise _err(403, "Ruxsat yo'q")
    rows = list(await session.scalars(select(Submission).where(Submission.exercise_id == ex.id)
                                      .order_by(Submission.status, Submission.submitted_at.desc())))
    pending = []
    done = {r.student_id for r in rows}
    for st in await exs.recipients(session, ex):
        if st.id not in done:
            pending.append({"id": st.id, "name": st.full_name})
    return {"exercise": _ex_json(ex), "submissions": [_sub_json(r) for r in rows], "not_submitted": pending}


async def _submission(session, user, request) -> Submission:
    from .api import _int

    sub = await session.get(Submission, _int(request.match_info["id"], "id"))
    if sub is None:
        raise _err(404, "Topilmadi")
    ex = sub.exercise
    own = user.role == Role.STUDENT and sub.student_id == user.id
    if not (own or ex.author_id == user.id or can(user, "exercises.view")):
        raise _err(404, "Topilmadi")
    return sub


async def submission_detail(session, ctx, user, request, body):
    sub = await _submission(session, user, request)
    ex = sub.exercise
    return {"submission": _sub_json(sub, reveal=True), "exercise": _ex_json(ex), "questions": ex.questions,
            "can_grade": exs.can_edit(user, ex)}


async def submission_file(session, ctx, user, request, body):
    sub = await _submission(session, user, request)
    meta = sub.answers.get(request.match_info["qid"])
    if not isinstance(meta, dict) or not meta.get("file"):
        raise _err(404, "Fayl yo'q")
    path = Path(ctx.config.materials_dir) / meta["file"]
    if not path.is_file():
        raise _err(404, "Fayl topilmadi")
    return web.Response(body=path.read_bytes(), content_type=meta.get("mime") or "application/octet-stream",
                        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(meta.get('name') or path.name)}",
                                 "Cache-Control": "private, no-store"})


async def grade(session, ctx, user, request, body):
    sub = await _submission(session, user, request)
    try:
        sub = await exs.grade(session, ctx, user, sub, body.get("points") or {}, body.get("comment"),
                              returned=bool(body.get("returned")))
    except PermissionError as e:
        raise _err(403, str(e)) from None
    return {"ok": True, "status": sub.status, "score": sub.score}


def register(add) -> None:
    add("GET", "exercises", list_view, VIEW)
    add("POST", "exercises", save, "exercises.edit")
    add("GET", "exercises/{id}", detail, VIEW)
    add("GET", "materials/{id}", material_detail, ("materials.view", "materials.add", *VIEW))
    add("POST", "exercises/{id}/submit", submit, (Role.STUDENT,))
    add("GET", "exercises/{id}/submissions", submissions, ("exercises.edit", "exercises.view"))
    add("POST", "exercises/{id}/{action}", action, ("exercises.edit", "materials.manage"))
    add("GET", "submissions/{id}", submission_detail, VIEW)
    add("GET", "submissions/{id}/file/{qid}", submission_file, VIEW)
    add("POST", "submissions/{id}/grade", grade, "exercises.edit")

