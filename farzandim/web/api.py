"""API: bola (bosh sahifa, xarita, dars, o'yin, reyting, yutuqlar, jonli darslar) va ota-ona (farzandlar, hisobot,
obuna). Bola uchun so'rovlar ota-ona sessiyasida tanlangan farzand nomidan bajariladi."""
from __future__ import annotations

from sqlalchemy import select

from ..models import GRADES, Course, Media, Payment, Role, User
from ..security import pretty_phone
from ..services import accounts as A
from ..services import billing as B
from ..services import game as GA
from ..services import gamify as GM
from ..services import grading as G
from ..services import live as LV
from ..services import lms as L
from ..services import media as MD
from ..services import settings as SET
from ..services import stats as ST
from ..services.errors import AppError
from ..timeutil import iso, utcnow
from .app import ACCOUNT, WS

ST_ = (Role.STUDENT,)
VIEW = Role.STAFF + (Role.STUDENT,)
PARENT = (Role.PARENT,)
RECEIPT_MAX = 10 * 1024 * 1024


def _id(request, key: str = "id") -> int:
    v = G.clamp_int(request.match_info.get(key), 1, None, None)
    if not v:
        raise AppError(f"{key} noto'g'ri")
    return v


def user_json(u: User) -> dict:
    d = {"id": u.id, "role": u.role, "name": u.full_name, "avatar": u.avatar}
    if u.role == Role.STUDENT:
        d.update(grade=u.grade, target=u.target, target_label=A.TARGETS.get(u.target or "", ""),
                 access_until=iso(u.access_until), access=L.has_access(u), daily_goal=u.daily_goal)
    else:
        d["phone"] = pretty_phone(u.phone)
    return d


def course_card(c: Course) -> dict:
    s = L.SUBJECTS.get(c.subject, {})
    return {"id": c.id, "title": c.title, "subject": c.subject, "subject_title": s.get("title", ""),
            "emoji": s.get("emoji", "📘"), "grade": c.grade, "color": c.color, "short": c.short or "",
            "free_lessons": c.free_lessons}


async def media_of(session, ctx, mid) -> dict | None:
    return MD.describe(ctx.config, await MD.get_media(session, mid)) if mid else None


# =================================================================================== umumiy
async def me(session, ctx, user, request, body):
    account: User = request[ACCOUNT]
    out = {"account": user_json(account), "child": user_json(user) if user.id != account.id else None,
           "school": await SET.get(session, "school_name"),
           "support": {"phone": await SET.get(session, "support_phone"),
                       "telegram": await SET.get(session, "support_telegram")},
           "avatars": list(A.AVATARS), "targets": A.TARGETS, "grades": list(GRADES),
           "subjects": L.SUBJECTS, "server_time": iso(utcnow())}
    if account.role == Role.PARENT:
        out["children"] = [user_json(c) for c in await A.children(session, account)]
    if user.role == Role.STUDENT:
        out["summary"] = await GM.summary(session, ctx.tz, user)
    return out


async def change_password(session, ctx, user, request, body):
    await A.change_password(session, request[ACCOUNT], body.get("old", ""), body.get("new", ""))
    return {"ok": True}


# =================================================================================== bola
async def home(session, ctx, user, request, body):
    grade = user.grade
    courses = await L.visible_courses(session, user, grade)
    cards, cont = [], None
    for c in courses:
        o = await L.outline(session, user, c)
        card = course_card(c) | {"total": o["total"], "completed": o["completed"], "percent": o["percent"],
                                 "stars": o["stars"], "max_stars": o["max_stars"]}
        cards.append(card)
        if o["current"] is not None and cont is None:
            item = L.lesson_state(o, o["current"].id)
            cont = {"course": course_card(c), "lesson": {"id": o["current"].id, "title": o["current"].title,
                                                          "premium": bool(item and item["premium"])}}
    badges = await GM.badges(session, user.id)
    lives = [LV.live_json(x, user) for x in await LV.upcoming(session, grade, past_days=0)][:2]
    return {"summary": await GM.summary(session, ctx.tz, user), "week": await GM.week_xp_by_day(session, ctx.tz, user.id),
            "courses": cards, "continue": cont, "live": lives,
            "badges": {"earned": [b for b in badges if b["earned"]][-4:], "count": sum(b["earned"] for b in badges),
                       "total": len(badges)},
            "access": L.has_access(user), "access_until": iso(user.access_until)}


async def courses_all(session, ctx, user, request, body):
    grade = G.clamp_int(request.query.get("grade"), 1, 11, None)
    return {"courses": [course_card(c) for c in await L.visible_courses(session, user, grade)], "grade": grade}


def outline_json(o: dict) -> dict:
    return {"course": course_card(o["course"]) | {"description": o["course"].description or ""},
            "total": o["total"], "completed": o["completed"], "percent": o["percent"], "stars": o["stars"],
            "max_stars": o["max_stars"], "current_id": o["current"].id if o["current"] else None,
            "modules": [{"id": m["module"].id, "title": m["module"].title, "done": m["done"],
                         "lessons": [{"id": i["lesson"].id, "title": i["lesson"].title, "state": i["state"],
                                      "premium": i["premium"], "stars": i["stars"], "best": i["best"],
                                      "video": i["video"], "tasks": i["tasks"], "mode": i["lesson"].p_mode,
                                      "index": i["index"]} for i in m["lessons"]]} for m in o["modules"]]}


async def course_view(session, ctx, user, request, body):
    c = await L.get_course(session, _id(request))
    if not L.can_view(user, c):
        raise AppError("Kurs topilmadi", 404)
    return outline_json(await L.outline(session, user, c))


async def block_view(session, ctx, b) -> dict:
    v = {"id": b.id, "type": b.type, "data": dict(b.data or {}), "visible": b.visible}
    if b.type in ("image", "video", "audio") and (b.data or {}).get("media_id"):
        v["media"] = await media_of(session, ctx, b.data["media_id"])
    if b.type == "files":
        v["files"] = [m for m in [await media_of(session, ctx, i) for i in (b.data or {}).get("media_ids") or []] if m]
    return v


async def lesson_view(session, ctx, user, request, body):
    x, c = await L.require_lesson(session, user, _id(request))
    await L.open_lesson(session, ctx.tz, user, x)
    blocks = [await block_view(session, ctx, b) for b in await L.lesson_blocks(session, x.id, visible_only=True)]
    prev_l, next_l = await L.neighbours(session, user, x)
    o = await L.outline(session, user, c)
    nxt = L.lesson_state(o, next_l.id) if next_l else None
    p = (await L.progress_map(session, user.id, c.id)).get(x.id)
    ps = await GA.practice_state(session, user, x)
    return {
        "lesson": {"id": x.id, "title": x.title, "status": x.status}, "course": course_card(c),
        "blocks": blocks,
        "prev": {"id": prev_l.id, "title": prev_l.title} if prev_l else None,
        "next": {"id": next_l.id, "title": next_l.title, "locked": bool(nxt and nxt["state"] == "locked"),
                 "premium": bool(nxt and nxt["premium"])} if next_l else None,
        "progress": {"read": bool(p and p.read_at), "completed": bool(p and p.completed_at),
                     "stars": p.stars if p else 0, "best": round(p.best_percent) if p else 0},
        "practice": {"has": bool(x.p_enabled and ps["tasks_total"]), "mode": x.p_mode, "tasks": ps["tasks_total"],
                     "pass": x.p_pass, "hearts": x.p_hearts, "time_min": x.p_time_min,
                     "description": x.p_description or "", "attempts_left": ps["attempts_left"],
                     "can_start": ps["can_start"], "reason": ps["reason"],
                     "active_id": ps["active"].id if ps["active"] else None,
                     "best": GA.attempt_json(ps["best"]) if ps["best"] else None,
                     "played": sum(1 for a in ps["history"] if a.status == "done")},
        "preview": user.role != Role.STUDENT,
    }


async def lesson_read(session, ctx, user, request, body):
    x, c = await L.require_lesson(session, user, _id(request))
    if user.role != Role.STUDENT:
        raise AppError("Bu amalni o'quvchi bajaradi", 403)
    return await L.mark_read(session, ctx.tz, user, x, c)


async def lesson_start(session, ctx, user, request, body):
    x, c = await L.require_lesson(session, user, _id(request))
    a = await GA.start(session, ctx.tz, user, x, c, restart=bool(body.get("restart")))
    return {"ok": True, "id": a.id}


async def attempt_get(session, ctx, user, request, body):
    a = await GA.own_attempt(session, user, _id(request))
    return await GA.payload(session, ctx.config, user, a, ctx.tz)


async def attempt_hint(session, ctx, user, request, body):
    return await GA.hint(session, user, _id(request), _id(request, "tid"))


async def attempt_check(session, ctx, user, request, body):
    return await GA.check(session, ctx.config, ctx.tz, user, _id(request), _id(request, "tid"), body.get("answer"))


async def attempt_answer(session, ctx, user, request, body):
    await GA.save_answer(session, user, _id(request), _id(request, "tid"), body.get("answer"))
    return {"ok": True}


async def attempt_submit(session, ctx, user, request, body):
    return await GA.submit(session, ctx.tz, user, _id(request))


async def rating(session, ctx, user, request, body):
    period = "all" if request.query.get("period") == "all" else "week"
    grade = user.grade if request.query.get("scope") != "all" else None
    return await GM.leaderboard(session, ctx.tz, grade, period, 30, me=user)


async def profile(session, ctx, user, request, body):
    certs = [{"code": cert.code, "course": c.title, "score": cert.score, "issued_at": iso(cert.issued_at),
              "url": f"/cert/{cert.code}"} for cert, c in await L.certificates(session, user.id)]
    st = await GM.badge_stats(session, user.id)
    return {"user": user_json(user), "summary": await GM.summary(session, ctx.tz, user),
            "badges": await GM.badges(session, user.id), "certificates": certs, "stats": st,
            "week": await GM.week_xp_by_day(session, ctx.tz, user.id)}


async def profile_save(session, ctx, user, request, body):
    fields = {k: body[k] for k in ("avatar", "daily_goal") if k in body}
    await A.update_child(session, user, fields)
    return {"user": user_json(user)}


async def live_list(session, ctx, user, request, body):
    rows = await LV.upcoming(session, user.grade if user.role == Role.STUDENT else None)
    items = await LV.live_items(session, ctx.config, rows, user, staff=user.is_staff)
    if user.is_staff:  # hozir xonada nechta o'quvchi bor
        from .room import stats as room_stats

        live = {r["live_id"]: r for r in room_stats(request.app)}
        for it in items:
            it["in_room"] = live.get(it["id"], {}).get("students", 0) if it["id"] in live else None
    return {"items": items, "access": L.has_access(user)}


async def live_room(session, ctx, user, request, body):
    """Video xonaga kirish havolasi (imzolangan, 6 soat). O'quvchi — obuna, sinf va vaqt tekshiriladi."""
    from ..models import LiveLesson
    from .room import room_token

    x = await session.get(LiveLesson, _id(request))
    if x is None:
        raise AppError("Dars topilmadi", 404)
    role = LV.room_role(user, x)
    return {"url": "/room/?t=" + room_token(ctx.config.secret_key, x.id, user.id), "role": role}


# =================================================================================== ota-ona
async def parent_home(session, ctx, user, request, body):
    parent = request[ACCOUNT]
    kids = []
    for c in await A.children(session, parent):
        rep = await ST.child_report(session, ctx.tz, c)
        kids.append({"child": user_json(c), "summary": rep["summary"], "week": rep["week"], "week_xp": rep["week_xp"],
                     "courses": rep["courses"], "weak": rep["weak"][:3], "last_active": rep["last_active"]})
    pending = await session.scalar(select(Payment.id).where(Payment.parent_id == parent.id, Payment.status == "pending"))
    return {"parent": user_json(parent), "children": kids, "pending_payment": bool(pending)}


async def child_report(session, ctx, user, request, body):
    child = await A.own_child(session, request[ACCOUNT], _id(request))
    return {"child": user_json(child)} | await ST.child_report(session, ctx.tz, child)


async def child_add(session, ctx, user, request, body):
    child = await A.add_child(session, request[ACCOUNT], body.get("name", ""), body.get("grade"),
                              body.get("avatar", ""), body.get("target", ""))
    return {"child": user_json(child)}


async def child_save(session, ctx, user, request, body):
    child = await A.own_child(session, request[ACCOUNT], _id(request))
    await A.update_child(session, child, {k: body[k] for k in ("full_name", "grade", "avatar", "target", "daily_goal")
                                          if k in body})
    return {"child": user_json(child)}


async def child_delete(session, ctx, user, request, body):
    child = await A.own_child(session, request[ACCOUNT], _id(request))
    child.is_active = False
    ws = request[WS]
    if ws.child_id == child.id:
        ws.child_id = None
    return {"ok": True}


async def switch(session, ctx, user, request, body):
    """«Kim o'qiydi?»: farzandni tanlash (bola rejimi) yoki ota-ona paneliga qaytish (child_id = null)."""
    ws = request[WS]
    cid = body.get("child_id")
    if cid:
        child = await A.own_child(session, request[ACCOUNT], cid)
        ws.child_id = child.id
        await L.mark_activity(session, ctx.tz, child.id)
        return {"ok": True, "child": user_json(child)}
    ws.child_id = None
    return {"ok": True, "child": None}


async def billing(session, ctx, user, request, body):
    parent = request[ACCOUNT]
    kids = await A.children(session, parent)
    pays = list(await session.scalars(select(Payment).where(Payment.parent_id == parent.id)
                                      .order_by(Payment.id.desc()).limit(30)))
    by_id = {c.id: c for c in kids}
    return {"plans": await SET.get(session, "plans"), "card": await SET.get(session, "payment_card"),
            "holder": await SET.get(session, "payment_holder"), "note": await SET.get(session, "payment_note"),
            "support": {"phone": await SET.get(session, "support_phone"),
                        "telegram": await SET.get(session, "support_telegram")},
            "children": [user_json(c) for c in kids],
            "payments": [B.payment_json(p, by_id.get(p.child_id)) for p in pays]}


async def receipt_upload(session, ctx, user, request, body):
    """Chek rasmi (yoki PDF), 10 MB gacha: multipart, maydon nomi — file."""
    if not request.content_type.startswith("multipart/"):
        raise AppError("Fayl kutilgan")
    root = MD.root(ctx.config)
    reader = await request.multipart()
    async for part in reader:
        if part.name != "file" or not part.filename:
            continue
        name = part.filename[:200]
        mime = part.headers.get("Content-Type", "")
        if MD.kind_of(name, mime) not in ("image", "pdf"):
            raise AppError("Chek rasm (JPG, PNG) yoki PDF bo'lsin")
        rel = "receipts/" + MD.new_disk_name(name)
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        with dest.open("wb") as fh:
            while chunk := await part.read_chunk(256 * 1024):
                size += len(chunk)
                if size > RECEIPT_MAX:
                    fh.close()
                    dest.unlink(missing_ok=True)
                    raise AppError("Fayl 10 MB dan katta", 413)
                fh.write(chunk)
        m = await MD.register(session, request[ACCOUNT], rel, name, mime, size, title="To'lov cheki", private=True)
        return {"id": m.id, "media": MD.describe(ctx.config, m)}
    raise AppError("Fayl kelmadi")


async def payment_create(session, ctx, user, request, body):
    parent = request[ACCOUNT]
    child = await A.own_child(session, parent, body.get("child_id"))
    rid = G.clamp_int(body.get("receipt_id"), 1, None, None)
    m = await session.get(Media, rid) if rid else None
    if m is None or m.created_by != parent.id:
        raise AppError("Chek rasmini yuklang")
    pay = await B.create_payment(session, parent, child, str(body.get("plan") or ""), m.id, body.get("note") or "")
    return {"payment": B.payment_json(pay, child)}


# =================================================================================== yo'nalishlar
def register(add) -> None:
    add("GET", "me", me)
    add("POST", "account/password", change_password)
    add("GET", "home", home, ST_)
    add("GET", "courses", courses_all, VIEW)
    add("GET", "courses/{id}", course_view, VIEW)
    add("GET", "lessons/{id}", lesson_view, VIEW)
    add("POST", "lessons/{id}/read", lesson_read, VIEW)
    add("POST", "lessons/{id}/start", lesson_start, VIEW)
    add("GET", "attempts/{id}", attempt_get)
    add("POST", "attempts/{id}/check/{tid}", attempt_check, ST_)
    add("POST", "attempts/{id}/hint/{tid}", attempt_hint, ST_)
    add("POST", "attempts/{id}/answer/{tid}", attempt_answer, ST_)
    add("POST", "attempts/{id}/submit", attempt_submit, ST_)
    add("GET", "rating", rating, ST_)
    add("GET", "profile", profile, ST_)
    add("POST", "profile", profile_save, ST_)
    add("GET", "live", live_list)
    add("POST", "live/{id}/room", live_room, VIEW)
    add("GET", "parent/home", parent_home, account_roles=PARENT)
    add("GET", "parent/children/{id}", child_report, account_roles=PARENT)
    add("POST", "parent/children", child_add, account_roles=PARENT)
    add("POST", "parent/children/{id}", child_save, account_roles=PARENT)
    add("POST", "parent/children/{id}/delete", child_delete, account_roles=PARENT)
    add("POST", "parent/switch", switch, account_roles=PARENT)
    add("GET", "parent/billing", billing, account_roles=PARENT)
    add("POST", "parent/receipt", receipt_upload, account_roles=PARENT, raw_body=True)
    add("POST", "parent/payments", payment_create, account_roles=PARENT)

