"""O'qituvchi va administrator vazifalari API: bo'sh vaqt, o'rinbosar, sinov qadamlari, yozuvni ochish,
qaytarish xabarlari, o'quvchilarni jadvaldan ko'chirish."""
from __future__ import annotations

import base64
import binascii

from sqlalchemy import select

from ..domain.timeutil import utcnow
from ..models import Availability, Lesson, Role, User
from ..services import ops
from ..services.perms import can


def _err(status: int, msg: str, code: str = "error"):
    from .api import ApiError

    return ApiError(status, msg, code)


async def _call(fn, *a, **kw):
    try:
        return await fn(*a, **kw)
    except PermissionError as e:
        raise _err(403, str(e)) from None


async def _lesson(session, request) -> Lesson:
    from .api import _int

    les = await session.get(Lesson, _int(request.match_info["id"], "id"))
    if les is None:
        raise _err(404, "Dars topilmadi")
    return les


def _iso(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


# ================================================================ bo'sh vaqt
async def availability_get(session, ctx, user, request, body):
    # o'qituvchi — o'ziniki; tasdiqlash ruxsati berilgan bo'lsa «Ish jarayonlari»da kutayotganlar ro'yxati
    if user.role == Role.TEACHER and not (request.query.get("pending") and can(user, "lessons.availability")):
        return {"shift": user.shift, "weekdays": ops.WEEKDAYS, **await ops.availability_of(session, user.id)}
    # administrator: tasdiqlashni kutayotgan o'qituvchilar
    ids = sorted({a.teacher_id for a in await session.scalars(select(Availability).where(Availability.status == "pending"))})
    out = []
    for tid in ids:
        t = await session.get(User, tid)
        out.append({"id": t.id, "name": t.full_name, "shift": t.shift, **await ops.availability_of(session, t.id)})
    return {"pending": out, "weekdays": ops.WEEKDAYS}


async def availability_post(session, ctx, user, request, body):
    slots = body.get("slots")
    if not isinstance(slots, list):
        raise _err(400, "slots kerak")
    rows = await _call(ops.submit_availability, session, ctx, user, slots)
    return {"ok": True, "message": f"Yuborildi ({len(rows)} ta oraliq) — administrator tasdiqlaydi"}


async def availability_decide(session, ctx, user, request, body):
    from .api import _int

    t = await session.get(User, _int(request.match_info["id"], "id"))
    if t is None or t.role != Role.TEACHER:
        raise _err(404, "O'qituvchi topilmadi")
    n = await _call(ops.decide_availability, session, ctx, user, t, bool(body.get("approve")), body.get("note"))
    return {"ok": True, "message": f"{'Tasdiqlandi' if body.get('approve') else 'Rad etildi'} ({n})"}


# ================================================================ o'rinbosar
async def cant_come(session, ctx, user, request, body):
    les = await _lesson(session, request)
    task = await _call(ops.cant_come, session, ctx, user, les, str(body.get("reason") or ""))
    return {"ok": True, "message": "Administratorga xabar berildi — o'rinbosar topiladi" if task else "Allaqachon xabar berilgan"}


async def substitutes(session, ctx, user, request, body):
    les = await _lesson(session, request)
    return {"lesson": {"id": les.id, "teacher": les.teacher.full_name, "student": les.student.full_name,
                       "starts_at": _iso(les.starts_at), "status": les.status},
            "teachers": await ops.substitute_options(session, les)}


async def substitute(session, ctx, user, request, body):
    from .api import _int

    les = await _lesson(session, request)
    new = await session.get(User, _int(body.get("teacher_id"), "teacher_id"))
    if new is None:
        raise _err(404, "O'qituvchi topilmadi")
    res = await _call(ops.assign_substitute, session, ctx, user, les, new)
    if isinstance(res, list):
        from ..domain.timeutil import fmt_local

        return {"ok": False, "clash": [f"{fmt_local(x.starts_at, ctx.tz)} · {x.student.full_name} ↔ {x.teacher.full_name}"
                                       for x in res]}
    return {"ok": True, "message": f"O'rinbosar: {new.full_name}"}


# ================================================================ sinov qadamlari
async def steps(session, ctx, user, request, body):
    les = await _lesson(session, request)
    if user.role == Role.TEACHER and les.teacher_id != user.id:
        raise _err(404, "Dars topilmadi")
    return {"steps": await ops.trial_steps(session, les)}


async def step_mark(session, ctx, user, request, body):
    from .api import _int

    les = await _lesson(session, request)
    return {"steps": await _call(ops.mark_step, session, user, les, _int(body.get("n"), "n"), bool(body.get("done")))}


# ================================================================ dars yozuvi
async def rec_request(session, ctx, user, request, body):
    les = await _lesson(session, request)
    await _call(ops.request_recording, session, ctx, user, les)
    return {"ok": True, "message": "So'rov yuborildi — administrator 24 soat ichida ochadi"}


async def rec_share(session, ctx, user, request, body):
    les = await _lesson(session, request)
    open_ = body.get("open", True) is not False
    await _call(ops.share_recording, session, ctx, user, les, open_)
    return {"ok": True, "message": "Yozuv o'quvchiga ochildi" if open_ else "Yozuv yopildi"}


# ================================================================ qaytarish xabarlari
async def winback_get(session, ctx, user, request, body):
    return {"items": await ops.winback_list(session), "can_approve": can(user, "winback.approve")}


async def winback_post(session, ctx, user, request, body):
    from .api import _int

    w = await _call(ops.winback_save, session, user, _int(body.get("month"), "month"), str(body.get("text") or ""))
    return {"ok": True, "status": w.status}


async def winback_approve(session, ctx, user, request, body):
    from .api import _int

    await _call(ops.winback_approve, session, user, _int(request.match_info["month"], "month"))
    return {"ok": True}


# ================================================================ jadvaldan ko'chirish
async def import_check(session, ctx, user, request, body):
    if body.get("rows") is not None:
        rows = body["rows"]
    else:
        try:
            data = base64.b64decode(str(body.get("data") or ""), validate=False)
        except (binascii.Error, ValueError):
            raise _err(400, "Fayl o'qilmadi") from None
        if not data:
            raise _err(400, "Fayl bo'sh")
        if len(data) > 1400 * 1024:  # so'rov chegarasi 2 MB (base64)
            raise _err(400, "Fayl 1.4 MB dan katta — CSV qilib saqlang")
        try:
            rows = ops.parse_table(str(body.get("name") or "file.csv"), data)
        except ValueError:
            raise
        except Exception:  # noqa: BLE001 — buzilgan fayl
            raise _err(400, "Faylni o'qib bo'lmadi (Excel .xlsx yoki CSV kerak)") from None
    if not isinstance(rows, list) or len(rows) > 500:
        raise _err(400, "Ko'pi bilan 500 qator")
    checked = await ops.check_import(session, rows, bool(body.get("new_teachers")))
    ok = [r for r in checked if not r["errors"]]
    return {"rows": checked, "ok": len(ok), "bad": len(checked) - len(ok), "columns": ops.IMPORT_COLUMNS,
            "new_teachers": _uniq(r["teacher"] for r in ok if r["new_teacher"]),
            "missing_teachers": _uniq(r["teacher"] for r in checked
                                      if any(e.startswith("o'qituvchi topilmadi") for e in r["errors"]))}


def _uniq(names) -> list[str]:
    """Bir odamning turli yozilishi (Zarifa / zarifa, Dilsòz / Dilso'z) bitta."""
    out: dict[frozenset, str] = {}
    for n in names:
        out.setdefault(ops._name_key(n), n)
    return sorted(out.values())


async def import_run(session, ctx, user, request, body):
    rows = body.get("rows")
    if not isinstance(rows, list) or not rows or len(rows) > 500:
        raise _err(400, "Qatorlar yo'q")
    res = await _call(ops.run_import, session, ctx, user, rows, utcnow(), new_teachers=bool(body.get("new_teachers")))
    return {"created": [r for r in res if r.get("id") and not r.get("teacher_created")],
            "teachers": [r for r in res if r.get("teacher_created")], "skipped": [r for r in res if not r.get("id")]}


async def student_add(session, ctx, user, request, body):
    row = {k: body.get(k) for k in (*ops.IMPORT_COLUMNS, "course_id", "teacher_id")}
    source = str(body.get("source") or "").strip()[:40] or None
    try:
        return await _call(ops.add_student, session, ctx, user, row, source=source, force=body.get("force") is True)
    except ValueError as e:
        raise _err(400, str(e)) from None


async def student_form(session, ctx, user, request, body):
    """«O'quvchi qo'shish» formasi uchun ro'yxatlar."""
    from ..domain.timeutil import STATE_TZ
    from ..models import Course
    from ..services import people
    from ..services.core import get_policy
    from .admin_api import LEVELS

    return {"courses": [{"id": c.id, "name": c.name} for c in await session.scalars(
                select(Course).where(Course.active.is_(True)).order_by(Course.id))],
            "teachers": [{"id": x.id, "name": x.full_name} for x in await people.teachers(session)],
            "states": STATE_TZ, "levels": list(LEVELS), "sources": list((await get_policy(session)).lead_sources or [])}


def register(add) -> None:
    add("GET", "student-form", student_form, ("students.add", "students.import"))
    add("POST", "students/new", student_add, "students.add")
    add("GET", "availability", availability_get, (Role.TEACHER, "lessons.availability"))
    add("POST", "availability", availability_post, (Role.TEACHER,))
    add("POST", "availability/{id}/decide", availability_decide, "lessons.availability")
    add("POST", "lessons/{id}/cant-come", cant_come, (Role.TEACHER,))
    add("GET", "lessons/{id}/substitutes", substitutes, "lessons.substitute")
    add("POST", "lessons/{id}/substitute", substitute, "lessons.substitute")
    add("GET", "lessons/{id}/steps", steps, (Role.TEACHER, Role.SALES, "lessons.all", "lessons.substitute"))
    add("POST", "lessons/{id}/steps", step_mark, (Role.TEACHER,))
    add("POST", "lessons/{id}/rec-request", rec_request, (Role.STUDENT,))
    add("POST", "lessons/{id}/rec-share", rec_share, "lessons.rec_share")
    add("GET", "winback", winback_get, "winback.edit")
    add("POST", "winback", winback_post, "winback.edit")
    add("POST", "winback/{month}/approve", winback_approve, "winback.approve")
    add("POST", "import/check", import_check, "students.import")
    add("POST", "import/run", import_run, "students.import")
