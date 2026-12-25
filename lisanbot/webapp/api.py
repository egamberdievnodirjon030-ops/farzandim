"""Mini App API. Har so'rov ``Authorization: tma <initData>`` bilan keladi va imzosi tekshiriladi.

Biznes logikasi bu yerda yozilmaydi — bot ishlatadigan servislar chaqiriladi, shuning uchun
bot va Mini App bir xil qoidalar bo'yicha ishlaydi.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Awaitable, Callable

from aiohttp import web
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import pricing
from ..domain.timeutil import STATE_TZ, local, month_key, tz_for_state, utcnow
from ..models import (
    Course, Enrollment, Feedback, Lesson, Outbox, Payment, Payout, Role, StudentStatus, Task, Ticket, User,
)
from ..services import (
    billing, booking, exec_finance, lessons, payments, people, perms, protect, reports, ringcentral, selfsched, student_ops,
)
from ..services.core import REAL_ACTOR, Ctx, audit, get_policy, notify
from ..services.tasks import ack_task, complete_task, create_task, open_tasks_for
from . import panel_auth
from .auth import InitDataError, validate

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"
OFFICE = (Role.OWNER, Role.FINANCE, Role.SALES, Role.ADMIN, Role.DEVELOPER)


class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str = "error"):
        super().__init__(message)
        self.status, self.message, self.code = status, message, code


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


Handler = Callable[[AsyncSession, Ctx, User, web.Request, dict], Awaitable[Any]]


def endpoint(ctx: Ctx, fn: Handler, roles: str | tuple[str, ...] | None = None,
             real_roles: tuple[str, ...] | None = None):
    """Ikki xil kirish: Telegram ichida — initData imzosi; kompyuter panelida — sessiya cookie.

    Rahbar boshqa odam sifatida ishlayotgan bo'lsa, handler o'sha odamni oladi (``roles`` ham shunga qarab);
    ``real_roles`` — haqiqiy akkauntga qarab tekshiriladi (masalan, rol almashtirishning o'zi).
    ``roles`` — rol nomlari va/yoki ruxsat kalitlari (services/perms.py): istalgan biri yetarli.
    """
    async def handler(request: web.Request) -> web.Response:
        auth = request.headers.get("Authorization", "")
        tg_user = None
        if auth.startswith("tma "):
            try:
                tg_user = validate(auth[4:], ctx.config.bot_token)
            except InitDataError as e:
                return web.json_response({"error": str(e), "code": "auth"}, status=401)
        elif request.headers.get(panel_auth.PANEL_HEADER) != "1" or not request.cookies.get(panel_auth.COOKIE):
            return web.json_response({"error": "Kirish talab qilinadi", "code": "auth"}, status=401)
        body: dict = {}
        if request.method == "POST" and request.can_read_body and \
                request.content_type in ("application/json", "text/plain", ""):
            try:
                body = await request.json()
            except Exception:  # noqa: BLE001
                return web.json_response({"error": "JSON noto'g'ri"}, status=400)
        async with ctx.sessionmaker() as session:
            if tg_user is not None:
                name = " ".join(x for x in (tg_user.get("first_name"), tg_user.get("last_name")) if x)
                user = await people.resolve(session, ctx, tg_user["id"], name, tg_user.get("username"))
                if user is None or not user.is_active:
                    owned = await people.has_owner(session)
                    if not owned:  # konsolga ham yo'l-yo'riq chiqadi
                        await people.unregistered_text(session, ctx, tg_user["id"], tg_user.get("username"))
                    await session.commit()
                    return web.json_response({"error": "Ro'yxatdan o'tmagansiz", "code": "unregistered",
                                              "tg_id": tg_user["id"], "setup": not owned}, status=403)
                await session.commit()  # yangi ochilgan egasi profili handler xatosida ham saqlansin
            else:
                user = await panel_auth.user_from_cookie(session, request.cookies.get(panel_auth.COOKIE))
                if user is None:
                    await session.commit()
                    return web.json_response({"error": "Sessiya tugagan", "code": "auth"}, status=401)
            real = user
            target = await people.acting_target(session, real)
            user = target or real
            token = REAL_ACTOR.set(real if target else None)
            if real.role not in real_roles if real_roles else bool(roles) and not perms.allowed(user, roles):
                REAL_ACTOR.reset(token)
                return web.json_response({"error": "Ruxsat yo'q", "code": "forbidden"}, status=403)
            # materiallar himoyasi: o'qituvchi/o'quvchi — fayl havolalari «faqat ko'rish» bo'ladi
            gtoken = protect.GUARD.set(user.id if await protect.enabled_for(session, real) else None)
            ntoken = protect.NO_DOWNLOAD.set(await protect.downloads_closed(session, real))
            try:
                result = await fn(session, ctx, user, request, body)
                await session.commit()
            except ApiError as e:
                await session.rollback()
                return web.json_response({"error": e.message, "code": e.code}, status=e.status)
            except ValueError as e:
                await session.rollback()
                return web.json_response({"error": str(e), "code": "invalid"}, status=400)
            except Exception:  # noqa: BLE001
                await session.rollback()
                log.exception("webapp api error")
                return web.json_response({"error": "Server xatosi", "code": "server"}, status=500)
            finally:
                protect.GUARD.reset(gtoken)
                protect.NO_DOWNLOAD.reset(ntoken)
                REAL_ACTOR.reset(token)
        if isinstance(result, web.StreamResponse):  # fayl yuklab olish
            return result
        return web.json_response(result if result is not None else {"ok": True})
    return handler


def view_fetch_ok(request: web.Request) -> bool:
    """«Faqat ko'rish» havolasi: fayl ilova ichida (video/rasm/PDF o'quvchi) yuklanadi, yangi oynada ochib
    saqlab olish yoki boshqa saytga qo'yish rad etiladi (brauzer Sec-Fetch-* sarlavhalarini yuborsa)."""
    dest = request.headers.get("Sec-Fetch-Dest", "")
    site = request.headers.get("Sec-Fetch-Site", "")
    if dest in ("document", "iframe", "frame", "embed", "object") or request.query.get("dl"):
        return False
    return site not in ("cross-site",)


def _audio(request: web.Request, data: bytes, ctype: str) -> web.Response:
    """Xotiradagi yozuv: butun fayl yoki pleyer so'ragan bo'lagi (Range → 206)."""
    head = {"Cache-Control": "private, max-age=3600", "X-Robots-Tag": "noindex", "Accept-Ranges": "bytes"}
    n = len(data)
    try:
        rng = request.http_range
    except ValueError:
        return web.Response(status=416, headers={**head, "Content-Range": f"bytes */{n}"})
    if rng.start is None and rng.stop is None:
        return web.Response(body=data, content_type=ctype, headers=head)
    a, b, _ = rng.indices(n)
    if a >= b:
        return web.Response(status=416, headers={**head, "Content-Range": f"bytes */{n}"})
    return web.Response(status=206, body=data[a:b], content_type=ctype, headers={**head, "Content-Range": f"bytes {a}-{b - 1}/{n}"})


def _int(v: Any, name: str) -> int:
    try:
        return int(v)
    except (TypeError, ValueError) as e:
        raise ApiError(400, f"{name} noto'g'ri") from e


def _text(v: Any, name: str, limit: int = 1000, required: bool = True) -> str:
    s = (v or "").strip() if isinstance(v, str) else ""
    if required and not s:
        raise ApiError(400, f"{name} bo'sh")
    return s[:limit]


# ================================================================ serializerlar
def lesson_json(les: Lesson, viewer: User, now: datetime, join_before: int = 15) -> dict:
    mins_to = (les.starts_at - now).total_seconds() / 60
    show_link = les.status in ("scheduled", "in_progress") and mins_to <= 120
    # ilova ichidagi video xona: boshlanishidan join_before daqiqa oldin — tugaganidan 30 daqiqa keyingacha
    room_open = les.status in ("scheduled", "in_progress") and mins_to <= join_before and \
        now <= les.starts_at + timedelta(minutes=les.duration_min + 30)
    return {
        "id": les.id, "starts_at": iso(les.starts_at), "duration": les.duration_min, "kind": les.kind,
        "status": les.status, "late_min": les.late_min, "charged": les.charged,
        "teacher": les.teacher.full_name, "teacher_id": None if viewer.role == Role.STUDENT else les.teacher_id, "student": les.student.full_name, "student_id": les.student_id,
        "level": les.student.level, "goal": les.student.goal,
        "join_url": les.teacher.zoom_link if show_link else None,
        "room_open": room_open or (les.status == "in_progress"),
        "has_rec": bool(les.recording_url and les.recording_url.startswith("rec:")),
        "rec_shared": les.rec_shared_at is not None, "note": les.note,
        # sinov tugadi, o'quvchining qarori hali belgilanmagan
        "outcome_needed": les.kind == "trial" and les.status == "done" and les.student.status == StudentStatus.TRIAL_DONE,
    }


def task_json(t: Task, now: datetime) -> dict:
    return {"id": t.id, "title": t.title, "body": t.body, "group": t.group, "kind": t.kind, "severity": t.severity,
            "ref": t.ref, "student_id": t.student_id, "role": t.assignee_role,
            "due_at": iso(t.due_at), "overdue": bool(t.due_at and t.due_at < now), "ack": t.ack_at is not None,
            "created_at": iso(t.created_at)}


# ================================================================ umumiy
async def me(session, ctx, user, request, body):
    policy = await get_policy(session)
    real = REAL_ACTOR.get() or user
    extra = {}
    if user.role == Role.STUDENT:
        from ..i18n import t as tr

        extra = {"full": people.full_access(user), "consent": user.consent_at is not None,
                 "consent_text": tr("consent", user.lang, resched_h=policy.student_reschedule_min_hours,
                                    resched_n=policy.student_reschedules_per_package,
                                    noshow_rule=tr(f"noshow_{policy.student_no_show_policy}", user.lang))}
    else:  # xodim: majburiy profil qancha to'ldirilgan (to'liq bo'lmasa — ekran tepasida eslatma)
        from ..services import profile as prof

        sm = prof.summary(user)
        extra = {"profile": {"filled": sm["filled"], "total": sm["total"], "complete": sm["complete"],
                             "required": policy.teacher_profile_required and user.role == Role.TEACHER},
                 # ruxsatlar: menyu va tugmalar shunga qarab chiqadi; extra — rahbar qo'shib bergani
                 "perms": perms.effective(user), "extra": [k for k in perms.extras(user) if perms.can(user, k)]}
    return {
        **extra,
        # rahbar boshqa odam sifatida ishlayotgan bo'lsa — kim ekani va qaytish uchun
        "acting": {"id": user.id, "name": user.full_name, "role": user.role,
                   "real_name": real.full_name} if real.id != user.id else None,
        "can_switch": people.can_act_as(real),
        "act_roles": list(people.act_roles_for(real)),
        "user": {"id": user.id, "name": user.full_name, "role": user.role, "lang": user.lang, "tz": user.tz,
                 "level": user.level, "status": user.status},
        "bot_username": ctx.bot_username,
        # bot shu kompyuterda tunnel bilan ishlasa — panelni internetsiz (localhost) ochish uchun
        "local_panel": ctx.extra.get("local_panel") if real.role != Role.STUDENT else None,
        "features": {"stripe": ctx.config.stripe_enabled},
        # CRM bo'limi (o'zimizning voronka): sotuvchida menyuda «Voronka» birinchi turadi
        "crm": {"on": True} if real.role != Role.STUDENT else None,
        # IP telefoniya oynasi (RingCentral): raqam bosilsa shu yerdan qo'ng'iroq ketadi
        "phone": ringcentral.widget_for(ctx, user),
        # materiallar himoyasi: ekranda ism-ID belgisi, nusxalash/yuklab olish/chop etish yo'q
        "protect": {"on": True, "mark": protect.mark(user)} if protect.GUARD.get() else None,
        "policy": {"resched_hours": policy.student_reschedule_min_hours,
                   "resched_per_package": policy.student_reschedules_per_package,
                   "freeze_max_days": policy.freeze_max_days, "no_show_wait": policy.no_show_wait_min,
                   "teacher_absent_after": policy.teacher_no_show_after_min,
                   "video": policy.video_platform, "join_before": policy.video_join_before_min,
                   "self_schedule": policy.student_self_schedule},
    }


async def panel_local(session, ctx, user, request, body):
    """«Shu kompyuterda ochish»: tunnel manzilidagi paneldan localhost ga o'tish (qayta QR siz).

    Mahalliy manzil internetga (DNS ga) bog'liq emas — kompyuter interneti almashsa ham panel uzilmaydi."""
    from . import panel_auth

    local = ctx.extra.get("local_panel")
    if not local:
        raise ApiError(404, "Bot serverda ishlayapti — mahalliy manzil yo'q")
    real = REAL_ACTOR.get() or user
    row, secret = await panel_auth.new_code(session, user=real, approved=True, ttl_min=2, request=request)
    return {"url": f"{local}/app/auth/link?c={row.code}&s={secret}"}


async def set_lang(session, ctx, user, request, body):
    lang = body.get("lang")
    if lang not in ("uz", "ru", "en"):
        raise ApiError(400, "Til noto'g'ri")
    user.lang = lang
    return {"ok": True}


async def coins_view(session, ctx, user, request, body):
    return await reports.coins_summary(session, ctx, user, request.query.get("period") or None)


async def tasks_list(session, ctx, user, request, body):
    now = utcnow()
    return {"tasks": [task_json(t, now) for t in await open_tasks_for(session, user, 300)]}


async def _own_task(session, user, task_id: int) -> Task:
    task = await session.get(Task, task_id)
    if task is None or task.status != "open":
        raise ApiError(404, "Vazifa topilmadi yoki yopilgan")
    if not (task.assignee_id == user.id or task.assignee_role == user.role
            or task.kind in perms.task_kinds(user) or perms.can(user, "tasks.all")):
        raise ApiError(403, "Bu vazifa sizga biriktirilmagan")
    return task


async def task_done(session, ctx, user, request, body):
    task = await _own_task(session, user, _int(request.match_info["id"], "id"))
    await complete_task(session, task, user, _text(body.get("comment"), "izoh", required=False) or None)
    await lessons.on_task_done(session, ctx, task)
    return {"ok": True, "late": bool(task.due_at and task.done_at > task.due_at)}


async def task_ack(session, ctx, user, request, body):
    task = await _own_task(session, user, _int(request.match_info["id"], "id"))
    await ack_task(session, task, user)
    return {"ok": True}


async def task_create(session, ctx, user, request, body):
    if not perms.can(user, "tasks.create"):
        raise ApiError(403, "Vazifa qo'shish huquqi yo'q")
    role = body.get("role")
    if role not in (Role.ADMIN, Role.SALES, Role.FINANCE, Role.TEACHER):
        raise ApiError(400, "Mas'ul noto'g'ri")
    t = await create_task(session, ctx, title=_text(body.get("title"), "Vazifa", 300), group="X", kind="manual",
                          assignee_role=role, created_by=user, source="manual", sla_minutes=180)
    return {"id": t.id}


# ================================================================ o'quvchi
async def _enrollment(session, user) -> Enrollment | None:
    return await payments.current_enrollment(session, user.id)


async def _feedback_lesson(session, user) -> int | None:
    rows = await session.scalars(select(Outbox.dedup_key).where(Outbox.dedup_key.like("fb:%"),
                                                                Outbox.chat_id == user.tg_id))
    ids = [int(k.split(":")[1]) for k in rows if k and k.split(":")[1].isdigit()]
    for lid in sorted(ids, reverse=True)[:3]:
        if not await session.scalar(select(Feedback.id).where(Feedback.lesson_id == lid)):
            return lid
    return None


async def student_home(session, ctx, user, request, body):
    now = utcnow()
    enr = await _enrollment(session, user)
    upcoming = list(await session.scalars(
        select(Lesson).where(Lesson.student_id == user.id, or_(
            Lesson.status == "in_progress",  # davom etayotgan uzun dars ham yo'qolib qolmasin
            and_(Lesson.status == "scheduled", Lesson.starts_at > now - timedelta(minutes=90))))
        .order_by(Lesson.starts_at).limit(12)))
    recent = list(await session.scalars(
        select(Lesson).where(Lesson.student_id == user.id, Lesson.starts_at <= now,
                             Lesson.status.in_(("done", "no_show_student", "no_show_teacher", "cancelled")))
        .order_by(Lesson.starts_at.desc()).limit(8)))
    done = await lessons.lessons_done_count(session, user.id)
    bal = await billing.balance(session, enr.id) if enr else 0
    paid = await billing.paid_lessons(session, enr.id) if enr else 0
    awaiting = await session.scalar(select(func.count(Payment.id)).where(Payment.student_id == user.id,
                                                                         Payment.status == "awaiting"))
    ticket = await session.scalar(select(Ticket).where(Ticket.student_id == user.id,
                                                       Ticket.status.in_(("open", "answered")))
                                  .order_by(Ticket.id.desc()))
    policy = await get_policy(session)
    return {
        "student": {"name": user.full_name, "level": user.level, "status": user.status, "goal": user.goal,
                    "course": user.course.name if user.course else None, "tz": user.tz},
        "enrollment": {"id": enr.id, "days": enr.days_per_week, "schedule": enr.schedule, "status": enr.status,
                       "has_teacher": bool(enr.teacher_id),
                       "course": enr.course.name, "next_due": iso(enr.next_due_at),
                       "overdue_days": billing.overdue_days(enr, now)} if enr else None,
        "balance": max(bal, 0), "debt_lessons": max(-bal, 0), "paid_lessons": paid,
        "package_lessons": enr.days_per_week * policy.weeks_per_package if enr else 0,
        "done": done, "before_after_in": max(0, 12 - done),
        "upcoming": [lesson_json(x, user, now, policy.video_join_before_min) for x in upcoming],
        "recent": [lesson_json(x, user, now) for x in recent],
        "awaiting_payment": bool(awaiting), "ticket": {"id": ticket.id, "status": ticket.status} if ticket else None,
        "feedback_lesson_id": await _feedback_lesson(session, user),
        "now": iso(now),
        # yangi o'quvchi (sinovgacha): botdagi anketa va band qilingan sinov — ilovadagi birinchi sahifa shundan
        "anketa": await booking.student_card(session, user) if user.status in StudentStatus.PIPELINE else None,
    }


async def student_trial_slots(session, ctx, user, request, body):
    """Ilovada sinov vaqtini tanlash/o'zgartirish: bo'sh vaqtlar (o'quvchi shahri vaqtida)."""
    f = await booking.form_of_student(session, user.id)
    if f is None or not f.course or not f.tz or user.status not in (StudentStatus.LEAD, StudentStatus.TRIAL):
        raise ApiError(404, "Anketa topilmadi — menejer vaqtni belgilaydi", "no_form")
    now = utcnow()
    slots = booking.pick_display(await booking.free_slots(session, f, now, exclude_lesson=f.lesson_id), f.tz)
    today = local(now, f.tz).date()
    lang = f.lang or user.lang
    return {"tz": f.tz, "zone": booking.zone_short(f.tz),
            "slots": [{"start": iso(x.start), "label": booking.slot_label(local(x.start, f.tz), lang, today),
                       "day": booking.day_text(local(x.start, f.tz), lang)} for x in slots]}


async def student_trial_book(session, ctx, user, request, body):
    from datetime import datetime as _dt

    from ..i18n import t as tr

    if REAL_ACTOR.get() is not None:
        raise ApiError(403, "Rahbar rejimida o'quvchi nomidan vaqt tanlanmaydi")
    f = await booking.form_of_student(session, user.id)
    if f is None or not f.course or not f.tz or user.status not in (StudentStatus.LEAD, StudentStatus.TRIAL):
        raise ApiError(404, "Anketa topilmadi", "no_form")
    try:
        start = _dt.fromisoformat(str(body.get("start", ""))).replace(tzinfo=None)
    except ValueError:
        raise ApiError(400, "Vaqt noto'g'ri") from None
    old = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    if old is not None and old.status == "scheduled" and old.starts_at <= utcnow() + timedelta(minutes=30):
        raise ApiError(400, "Darsga 30 daqiqadan kam qoldi — vaqtni o'zgartirib bo'lmaydi")
    les = await booking.book(session, ctx, f, start, ask_situation=False)
    lang = f.lang or user.lang
    if les is None:
        raise ApiError(409, tr("bk_taken", lang).split(".")[0], "taken")
    return {"ok": True, "lesson_id": les.id, "anketa": await booking.student_card(session, user)}


async def student_trial_other(session, ctx, user, request, body):
    """«Boshqa vaqt kerak»: band qilingan vaqt bo'shatiladi, menejerga vazifa (qulay vaqtni kelishadi)."""
    if REAL_ACTOR.get() is not None:
        raise ApiError(403, "Rahbar rejimida o'quvchi nomidan so'rov yuborilmaydi")
    f = await booking.form_of_student(session, user.id)
    if f is None or user.status not in (StudentStatus.LEAD, StudentStatus.TRIAL):
        raise ApiError(404, "Anketa topilmadi", "no_form")
    old = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    if old is not None and old.status == "scheduled":
        if old.starts_at <= utcnow() + timedelta(minutes=30):
            raise ApiError(400, "Darsga 30 daqiqadan kam qoldi — vaqtni o'zgartirib bo'lmaydi")
        await booking.release(session, f)
    await booking.to_manager(session, ctx, f, "other_time")
    return {"ok": True, "anketa": await booking.student_card(session, user)}


async def student_consent(session, ctx, user, request, body):
    """Qoidalarga rozilik (oldin botda «Roziman» edi) — endi ilovada. Faqat o'quvchining o'zi beradi."""
    if REAL_ACTOR.get() is not None:
        raise ApiError(403, "Rahbar rejimida o'quvchi nomidan rozilik berilmaydi")
    if user.consent_at is None:
        user.consent_at = utcnow()
        await audit(session, user, "student.consent", "user", user.id)
    return {"ok": True}


async def student_plans(session, ctx, user, request, body):
    enr = await _enrollment(session, user)
    if enr is None:
        raise ApiError(404, "Faol kurs yo'q", "no_enrollment")
    policy = await get_policy(session)
    plans = []
    for m in (1, 2, 3):
        q = await payments.quote_for(session, user, enr, m)
        plans.append({"months": m, "lessons": q.lessons, "list": q.list_cents, "total": q.total_cents,
                      "pct": q.discount.pct, "kind": q.discount.kind, "per_lesson": q.total_cents // max(q.lessons, 1)})
    deadline = pricing.first_payment_deadline(user.trial_finished_at, policy)
    first = not await billing.has_confirmed_payment(session, user.id)
    rest = await session.scalar(select(Payment).where(Payment.student_id == user.id, Payment.installment_no == 2,
                                                      Payment.status.in_(("created", "pending"))))
    return {
        "course": enr.course.name, "days": enr.days_per_week, "plans": plans,
        "first_deadline": iso(deadline) if first and deadline and deadline > utcnow() else None,
        "methods": (["stripe"] if ctx.config.stripe_enabled else []) + ["zelle", "uzs"],
        "uzs_rate": await payments.fx_rate(session),
        "installment": {"id": rest.id, "amount": rest.amount_cents, "due": iso(rest.installment_due)} if rest else None,
    }


async def student_pay(session, ctx, user, request, body):
    enr = await _enrollment(session, user)
    if enr is None:
        raise ApiError(404, "Faol kurs yo'q", "no_enrollment")
    method = body.get("method")
    if method not in ("stripe", "zelle", "uzs") or (method == "stripe" and not ctx.config.stripe_enabled):
        raise ApiError(400, "To'lov usuli noto'g'ri")
    if body.get("installment_id"):
        p = await session.get(Payment, _int(body["installment_id"], "installment_id"))
        if p is None or p.student_id != user.id or p.status not in ("created", "pending"):
            raise ApiError(404, "To'lov topilmadi")
        await payments.set_method(session, ctx, p, method, user, enr)
        p.status = "created"
    else:
        months = _int(body.get("months"), "months")
        if months not in (1, 2, 3):
            raise ApiError(400, "Oy soni 1–3")
        p = await payments.create_payment(session, ctx, user, enr, months, method, user)
    policy = await get_policy(session)
    if method in ("zelle", "uzs"):
        await notify(session, user, "🧾 " + {"uz": "Chekni (skrinshot) shu chatga rasm qilib yuboring.",
                                             "ru": "Отправьте чек (скриншот) в этот чат как фото.",
                                             "en": "Send the receipt screenshot to this chat as a photo."}.get(user.lang, ""),
                     dedup=f"proofhint:{p.id}")
    return {"payment_id": p.id, "method": method, "url": p.stripe_url, "amount": p.amount_cents,
            "amount_uzs": p.amount_uzs, "lessons": p.lessons, "pct": p.discount_pct, "kind": p.discount_kind,
            "expires_at": iso(p.expires_at),
            "details": policy.zelle_details if method == "zelle" else (policy.uzs_details if method == "uzs" else None)}


async def student_payments(session, ctx, user, request, body):
    rows = await session.scalars(select(Payment).where(Payment.student_id == user.id,
                                                       Payment.status.in_(("confirmed", "awaiting", "rejected")))
                                 .order_by(Payment.id.desc()).limit(24))
    return {"payments": [{"id": p.id, "amount": p.amount_cents, "lessons": p.lessons, "method": p.method,
                          "status": p.status, "pct": p.discount_pct, "at": iso(p.confirmed_at or p.created_at)}
                         for p in rows]}


async def _student_lesson(session, user, lesson_id: int) -> Lesson:
    les = await session.get(Lesson, lesson_id)
    if les is None or les.student_id != user.id:
        raise ApiError(404, "Dars topilmadi")
    return les


async def student_reschedule(session, ctx, user, request, body):
    les = await _student_lesson(session, user, _int(body.get("lesson_id"), "lesson_id"))
    chk = await lessons.student_reschedule_check(session, les)
    if not chk.ok:
        return {"ok": False, "reason": chk.reason, "burns": chk.burns}
    await lessons.request_reschedule(session, ctx, les, user, "student", _text(body.get("wish"), "Istak", 300))
    return {"ok": True}


# ---- o'quvchi darslarini o'zi belgilaydi (haftalik jadval, ko'chirish) ----------------------------
async def _self_enr(session, user) -> Enrollment:
    if not await selfsched.enabled(session):
        raise ApiError(403, "Jadvalni administrator tuzadi", "off")
    enr = await _enrollment(session, user)
    if enr is None or enr.status not in ("active", "pending_schedule"):
        raise ApiError(404, "Faol kurs yo'q", "no_enrollment")
    if not enr.teacher_id:
        raise ApiError(400, "O'qituvchi hali biriktirilmagan — administrator biriktiradi", "no_teacher")
    return enr


async def student_week_options(session, ctx, user, request, body):
    from ..domain import rules

    enr = await _self_enr(session, user)
    opts = await selfsched.week_options(session, enr)
    by: dict[int, list[str]] = {}
    for o in opts:
        by.setdefault(o.wd, []).append(f"{o.at:%H:%M}")
    cur = rules.parse_schedule(enr.schedule) if enr.schedule else []
    teacher = await session.get(User, enr.teacher_id)
    return {"days": enr.days_per_week, "tz": enr.tz, "teacher": teacher.full_name if teacher else None,
            "minutes": (await get_policy(session)).lesson_minutes, "pending": enr.status == "pending_schedule",
            "current": [{"wd": x.weekday, "time": f"{x.at:%H:%M}"} for x in cur],
            "options": [{"wd": wd, "times": by[wd]} for wd in sorted(by)]}


async def student_week_choose(session, ctx, user, request, body):
    from datetime import time as _time

    if REAL_ACTOR.get() is not None:
        raise ApiError(403, "Rahbar rejimida o'quvchi nomidan jadval tanlanmaydi")
    enr = await _self_enr(session, user)
    picks = []
    for x in body.get("slots") or []:
        try:
            wd, hh, mm = int(x["wd"]), *map(int, str(x["time"]).split(":"))
            picks.append((wd, _time(hh, mm)))
        except (KeyError, TypeError, ValueError):
            raise ApiError(400, "Vaqt noto'g'ri") from None
        if not 0 <= wd <= 6:
            raise ApiError(400, "Kun noto'g'ri")
    res = await selfsched.choose_week(session, ctx, enr, user, picks)
    if res != "ok":
        raise ApiError(409, "Bu vaqt band bo'ldi — boshqasini tanlang", "taken")
    return {"ok": True, "schedule": enr.schedule}


async def student_move_options(session, ctx, user, request, body):
    if not await selfsched.enabled(session):
        raise ApiError(403, "Ko'chirish so'rov orqali", "off")
    les = await _student_lesson(session, user, _int(request.match_info["id"], "id"))
    if les.status != "scheduled" or les.kind == "trial":
        raise ApiError(400, "Bu darsni ko'chirib bo'lmaydi")
    chk = await lessons.student_reschedule_check(session, les)
    if not chk.ok:
        return {"ok": False, "reason": chk.reason, "burns": chk.burns}
    tz = user.tz or ctx.tz
    slots = await selfsched.move_options(session, les)
    return {"ok": True, "tz": tz, "minutes": les.duration_min,
            "slots": [{"start": iso(x), "day": local(x, tz).date().isoformat(), "time": f"{local(x, tz):%H:%M}"}
                      for x in slots]}


async def student_move(session, ctx, user, request, body):
    from datetime import datetime as _dt

    if REAL_ACTOR.get() is not None:
        raise ApiError(403, "Rahbar rejimida o'quvchi nomidan dars ko'chirilmaydi")
    if not await selfsched.enabled(session):
        raise ApiError(403, "Ko'chirish so'rov orqali", "off")
    les = await _student_lesson(session, user, _int(request.match_info["id"], "id"))
    try:
        start = _dt.fromisoformat(str(body.get("start", ""))).replace(tzinfo=None)
    except ValueError:
        raise ApiError(400, "Vaqt noto'g'ri") from None
    res = await selfsched.move(session, ctx, les, user, start)
    if isinstance(res, str):
        if res == "taken":
            raise ApiError(409, "Bu vaqt band bo'ldi — boshqasini tanlang", "taken")
        return {"ok": False, "reason": res}
    return {"ok": True, "lesson_id": res.id, "starts_at": iso(res.starts_at)}


async def student_skip(session, ctx, user, request, body):
    les = await _student_lesson(session, user, _int(body.get("lesson_id"), "lesson_id"))
    return {"result": await lessons.student_skip(session, ctx, les)}


async def student_absent(session, ctx, user, request, body):
    les = await _student_lesson(session, user, _int(body.get("lesson_id"), "lesson_id"))
    return {"result": await lessons.report_teacher_absent(session, ctx, les)}


async def student_freeze(session, ctx, user, request, body):
    enr = await _enrollment(session, user)
    if enr is None or enr.status != "active":
        raise ApiError(400, "Faol kurs yo'q", "no_enrollment")
    fz, why = await student_ops.request_freeze(session, ctx, user, enr, _int(body.get("days"), "days"),
                                               _text(body.get("reason"), "Sabab", 300))
    return {"ok": fz is not None, "reason": why}


async def student_help(session, ctx, user, request, body):
    ticket = await student_ops.open_or_append_ticket(session, ctx, user, _text(body.get("text"), "Xabar", 2000))
    return {"ticket_id": ticket.id}


async def student_message_teacher(session, ctx, user, request, body):
    ok, masked = await student_ops.relay_to_teacher(session, ctx, user, _text(body.get("text"), "Xabar", 2000))
    if not ok:
        raise ApiError(400, "O'qituvchi biriktirilmagan")
    return {"ok": True, "masked": masked}


async def student_feedback(session, ctx, user, request, body):
    les = await _student_lesson(session, user, _int(body.get("lesson_id"), "lesson_id"))
    score = _int(body.get("score"), "score")
    if not 1 <= score <= 5:
        raise ApiError(400, "Baho 1–5")
    fb = await student_ops.save_feedback(session, ctx, user, les, score)
    if fb and body.get("comment"):
        fb.comment = _text(body.get("comment"), "izoh", 1000)
        await student_ops.inspect_text(session, ctx, user, fb.comment, "feedback")
    return {"ok": fb is not None}


# ================================================================ o'qituvchi
async def teacher_lessons(session, ctx, user, request, body):
    """Darslar. Parametrsiz — oxirgi 6 soat + 7 kun (ro'yxat). ``from=YYYY-MM-DD&days=N`` — kalendar (kun/hafta)
    foydalanuvchi zonasidagi kunlar bo'yicha; ``teacher_id`` — rahbariyat bitta o'qituvchini ko'radi."""
    from datetime import date as _date
    from datetime import time as _time

    from ..domain.timeutil import local_to_utc

    now = utcnow()
    tz = user.tz or "Asia/Tashkent"
    raw_from = request.query.get("from", "")
    out: dict = {}
    if raw_from:
        try:
            d0 = _date.fromisoformat(raw_from[:10])
        except ValueError:
            raise ApiError(400, "Sana noto'g'ri (YYYY-MM-DD)") from None
        days = max(1, min(_int(request.query.get("days") or 7, "days"), 14))
        lo, hi = local_to_utc(d0, _time(0), tz), local_to_utc(d0 + timedelta(days=days), _time(0), tz)
        q = select(Lesson).where(Lesson.starts_at >= lo, Lesson.starts_at < hi)
        out["range"] = {"from": d0.isoformat(), "days": days}
    else:
        q = select(Lesson).where(Lesson.starts_at >= now - timedelta(hours=6), Lesson.starts_at <= now + timedelta(days=7))
    if not perms.can(user, "lessons.all"):
        q = q.where(Lesson.teacher_id == user.id)
    else:
        tid = request.query.get("teacher_id")
        if tid:
            q = q.where(Lesson.teacher_id == _int(tid, "teacher_id"))
        out["teachers"] = [{"id": t.id, "name": t.full_name} for t in await session.scalars(
            select(User).where(User.role == Role.TEACHER, User.is_active.is_(True)).order_by(User.full_name))]
    rows = list(await session.scalars(q.order_by(Lesson.starts_at).limit(800 if raw_from else 120)))
    policy = await get_policy(session)
    return {"lessons": [lesson_json(x, user, now, policy.video_join_before_min) for x in rows], "now": iso(now),
            "no_show_wait": policy.no_show_wait_min, "late_grace": policy.late_grace_min, **out}


async def _teacher_lesson(session, user, lesson_id: int) -> Lesson:
    les = await session.get(Lesson, lesson_id)
    if les is None or (les.teacher_id != user.id and not perms.can(user, "lessons.manage")):
        raise ApiError(404, "Dars topilmadi")
    return les


async def teacher_action(session, ctx, user, request, body):
    les = await _teacher_lesson(session, user, _int(request.match_info["id"], "id"))
    action = request.match_info["action"]
    fn = {"start": lessons.start_lesson, "finish": lessons.finish_lesson,
          "noshow": lessons.report_student_no_show}.get(action)
    if fn is None:
        raise ApiError(404, "Amal noma'lum")
    res = await fn(session, ctx, les)
    return {"result": res, "lesson": lesson_json(les, user, utcnow())}


async def teacher_reschedule(session, ctx, user, request, body):
    les = await _teacher_lesson(session, user, _int(request.match_info["id"], "id"))
    if les.status != "scheduled":
        raise ApiError(400, "Dars holati mos emas")
    req = await lessons.request_reschedule(session, ctx, les, user, "teacher", _text(body.get("wish"), "Sabab", 300))
    return {"id": req.id, "fine": req.fine_cents}


async def teacher_students(session, ctx, user, request, body):
    rows = await session.scalars(select(Enrollment).where(Enrollment.teacher_id == user.id,
                                                          Enrollment.status.in_(("active", "frozen", "pending_schedule"))))
    out = []
    # Sinov bosqichidagi o'quvchilar faqat o'qituvchida (ular hali botda emas)
    seen = set()
    for les in await session.scalars(select(Lesson).where(Lesson.teacher_id == user.id, Lesson.kind == "trial")
                                     .order_by(Lesson.starts_at.desc())):
        st = les.student
        if st.id in seen or st.status not in (StudentStatus.TRIAL, StudentStatus.TRIAL_DONE, StudentStatus.AGREED):
            continue
        seen.add(st.id)
        out.append({"student_id": st.id, "name": st.full_name, "level": st.level, "goal": st.goal,
                    "schedule": None, "status": st.status, "course": st.course.name if st.course else None,
                    "done": 0, "feedback": None, "trial": True, "trial_at": iso(les.starts_at),
                    "outcome_needed": st.status == StudentStatus.TRIAL_DONE})
    for e in rows:
        last_fb = await session.scalar(select(Feedback.score).where(Feedback.student_id == e.student_id)
                                       .order_by(Feedback.id.desc()).limit(1))
        out.append({"student_id": e.student_id, "name": e.student.full_name, "level": e.student.level,
                    "goal": e.student.goal, "schedule": e.schedule, "status": e.status, "course": e.course.name,
                    "done": await lessons.lessons_done_count(session, e.student_id), "feedback": last_fb})
    return {"students": out}


async def teacher_message(session, ctx, user, request, body):
    student = await session.get(User, _int(body.get("student_id"), "student_id"))
    if student is None or student.role != Role.STUDENT:
        raise ApiError(404, "O'quvchi topilmadi")
    mine = await session.scalar(select(Lesson.id).where(Lesson.teacher_id == user.id,
                                                        Lesson.student_id == student.id).limit(1))
    if not mine:
        raise ApiError(403, "Bu sizning o'quvchingiz emas")
    ok, masked = await student_ops.relay_teacher_to_student(session, ctx, user, student,
                                                            _text(body.get("text"), "Xabar", 2000))
    return {"ok": ok, "masked": masked}


# ================================================================ administrator
async def dashboard_view(session, ctx, user, request, body):
    from ..services import dashboard

    return await dashboard.build(session, ctx, user)


async def admin_overview(session, ctx, user, request, body):
    now = utcnow()
    tasks = await open_tasks_for(session, user, 200)
    unverified = await lessons.unverified_lessons(session, 500)
    debtors = len(await exec_finance.debts(session, now))
    high = await session.scalar(select(func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.risk_level == "high",
        User.status.in_(StudentStatus.RETAINED + (StudentStatus.SUSPENDED,))))
    tickets = await session.scalar(select(func.count(Ticket.id)).where(Ticket.status == "open"))
    today = dict((await session.execute(select(Lesson.status, func.count(Lesson.id)).where(
        Lesson.starts_at >= now - timedelta(hours=12), Lesson.starts_at <= now + timedelta(hours=12))
        .group_by(Lesson.status))).all())
    return {"tasks": len(tasks), "overdue": sum(1 for t in tasks if t.due_at and t.due_at < now),
            "red": sum(1 for t in tasks if t.severity == "red"), "unverified": len(unverified), "debtors": debtors,
            "high_risk": high or 0, "tickets": tickets or 0, "lessons": today}


async def admin_verify_list(session, ctx, user, request, body):
    now = utcnow()
    return {"lessons": [lesson_json(x, user, now) for x in await lessons.unverified_lessons(session, 100)]}


async def admin_verify(session, ctx, user, request, body):
    rows = await lessons.unverified_lessons(session, 1000)
    ids = set(body.get("ids") or [])
    picked = rows if body.get("all") else [x for x in rows if x.id in ids]
    for les in picked:
        await lessons.recording_confirmed(session, ctx, les, None, user)
    await audit(session, user, "lesson.verify.webapp", "lesson", None, {"n": len(picked)})
    return {"verified": len(picked)}


async def students_list(session, ctx, user, request, body):
    now = utcnow()
    q = request.query.get("q", "").strip()
    deleted = request.query.get("deleted") == "1"  # o'chirilganlar — qayta yoqish uchun
    gone = request.query.get("gone") == "1"  # o'qishni tugatgan va yo'qotilganlar
    own = perms.own_leads(user)  # sotuv menejeri — faqat o'ziniki
    if q:
        rows = await people.search_students(session, q, 40, sales_id=user.id if own else None)
    elif deleted:
        stmt = select(User).where(User.role == Role.STUDENT, User.is_active.is_(False))
        if own:
            stmt = stmt.where(User.sales_id == user.id)
        rows = list(await session.scalars(stmt.order_by(User.id.desc()).limit(200)))
    else:
        left = (StudentStatus.LOST, StudentStatus.ENDED)
        stmt = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True),
                                  User.status.in_(left) if gone else User.status.notin_(left))
        if own:
            stmt = stmt.where(User.sales_id == user.id)
        rows = list(await session.scalars(stmt.order_by(User.full_name).limit(1000)))
    order = {"high": 0, "medium": 1, "low": 2}
    rows = sorted(rows, key=lambda u: (order.get(u.risk_level, 3), u.full_name))
    # bitta so'rovda: joriy yozilish (oxirgisi), qolgan darslar va menejer ismlari — ro'yxat uzun bo'lsa ham tez ochilsin
    enrs = {e.student_id: e for e in await session.scalars(select(Enrollment).where(
        Enrollment.student_id.in_([u.id for u in rows] or [0]), Enrollment.status != "ended").order_by(Enrollment.id))}
    balances = await billing.balances(session, [e.id for e in enrs.values()])
    sales = dict((await session.execute(select(User.id, User.full_name).where(
        User.id.in_({u.sales_id for u in rows if u.sales_id} or {0})))).all())
    out = []
    for u in rows:
        enr = enrs.get(u.id)
        item = {"id": u.id, "name": u.full_name, "status": u.status, "risk": u.risk_level, "active": u.is_active,
                "teacher": enr.teacher.full_name if enr and enr.teacher else None,
                "reasons": u.risk_reasons or [], "level": u.level, "course": u.course.name if u.course else None,
                "balance": balances.get(enr.id, 0) if enr else None, "source": u.source, "sales": sales.get(u.sales_id),
                "created_at": iso(u.created_at),
                "next_due": iso(enr.next_due_at) if enr else None,
                "overdue": bool(enr and billing.overdue_days(enr, now) >= 0)}
        if perms.can(user, "students.contacts"):
            item["phone"], item["tg"] = u.phone, u.tg_username
        out.append(item)
    mine = [User.sales_id == user.id] if own else []
    deleted_n = await session.scalar(select(func.count(User.id)).where(User.role == Role.STUDENT, User.is_active.is_(False), *mine))
    gone_n = await session.scalar(select(func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_((StudentStatus.LOST, StudentStatus.ENDED)), *mine))
    return {"students": out, "deleted": deleted_n or 0, "gone": gone_n or 0,
            "can_add": perms.can(user, "students.add")}


# ================================================================ sotuv
async def teacher_choices(session) -> dict:
    """O'qituvchi tanlash ro'yxati. Bo'sh bo'lsa — ilova sababini aytadi (o'chirilganlar soni bilan)."""
    from ..services import profile as prof

    req = await prof.required(session)
    return {"teachers": [{"id": x.id, "name": x.full_name, "shift": x.shift,
                          "ready": not req or prof.summary(x)["complete"]} for x in await people.teachers(session)],
            "teachers_off": int(await session.scalar(select(func.count(User.id)).where(
                User.role == Role.TEACHER, User.is_active.is_(False))) or 0)}


async def meta(session, ctx, user, request, body):
    courses = await session.scalars(select(Course).where(Course.active.is_(True)).order_by(Course.id))
    return {"courses": [{"id": c.id, "name": c.name, "price": c.price_cents} for c in courses],
            "states": sorted(STATE_TZ),
            **await teacher_choices(session)}


async def _lead_rows(session, users: list[User]) -> list[dict]:
    """Platforma lidlari (sotuv bosqichidagi o'quvchilar) — Voronka kartasidagi «Platforma» bo'limi uchun."""
    from ..models import ContactAttempt, LeadRow, PhoneCall
    from ..services.ops import steps_done

    policy = await get_policy(session)
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.role == Role.SALES))}
    ids = [u.id for u in users] or [0]
    calls_n = dict((await session.execute(select(PhoneCall.student_id, func.count(PhoneCall.id))
                                          .where(PhoneCall.student_id.in_(ids)).group_by(PhoneCall.student_id))).all())
    camp: dict[int, str] = {}
    for sid, c in await session.execute(select(LeadRow.student_id, LeadRow.campaign).where(
            LeadRow.student_id.in_(ids), LeadRow.campaign.is_not(None)).order_by(LeadRow.id)):
        camp[sid] = c
    out = []
    for u in users:
        trial = await session.scalar(select(Lesson).where(Lesson.student_id == u.id, Lesson.kind == "trial")
                                     .order_by(Lesson.id.desc()))
        deadline = pricing.first_payment_deadline(u.trial_finished_at, policy)
        out.append({"id": u.id, "name": u.full_name, "status": u.status, "course": u.course.name if u.course else None,
                    "state": u.state, "in_bot": bool(u.tg_id), "consent": u.consent_at is not None,
                    "trial_at": iso(trial.starts_at) if trial else None,
                    "trial_teacher": trial.teacher.full_name if trial else None,
                    "discount_deadline": iso(deadline), "created_at": iso(u.created_at),
                    "phone": u.phone, "can_invite": not u.tg_id, "level": u.level, "source": u.source,
                    "sales_id": u.sales_id, "sales": names.get(u.sales_id), "claimed": u.claimed_at is not None,
                    "contacted_at": iso(u.contacted_at), "reached_at": iso(u.reached_at), "followup_at": iso(u.followup_at),
                    "attempts": int(await session.scalar(select(func.count(ContactAttempt.id)).where(
                        ContactAttempt.student_id == u.id)) or 0),
                    "referred": bool(u.referred_by_id), "trial_id": trial.id if trial else None,
                    "steps_done": await steps_done(session, trial.id) if trial else 0,
                    "trial_room": bool(trial and _room_window(trial, utcnow())),
                    "trial_zoom": trial.teacher.zoom_link if trial else None,
                    "calls": int(calls_n.get(u.id) or 0), "campaign": camp.get(u.id),
                    "pipeline": u.status in StudentStatus.PIPELINE, "active": u.is_active})
    return out


async def sales_leads(session, ctx, user, request, body):
    q = select(User).where(User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_(StudentStatus.PIPELINE))
    if perms.own_leads(user):  # o'z lidlari + hali hech kim olmagan yangi lidlar (boshqa menejerniki ko'rinmaydi)
        q = q.where((User.sales_id == user.id) | (User.sales_id.is_(None)))
    users = list(await session.scalars(q.order_by(User.id.desc()).limit(100)))
    return {"leads": await _lead_rows(session, users)}


async def sales_lead_one(session, ctx, user, request, body):
    st = await _lead(session, user, _int(request.match_info["id"], "id"))
    return (await _lead_rows(session, [st]))[0]


async def sales_create_lead(session, ctx, user, request, body):
    state = _text(body.get("state"), "Shtat", 2).upper()
    if state not in STATE_TZ:
        raise ApiError(400, "Shtat noto'g'ri")
    course = await session.get(Course, _int(body.get("course_id"), "course_id"))
    if course is None:
        raise ApiError(400, "Kurs noto'g'ri")
    lang = body.get("lang") if body.get("lang") in ("uz", "ru", "en") else "uz"
    tg = _text(body.get("tg"), "Telegram", 64, required=False).lstrip("@") or None
    student, inv = await people.create_person(
        session, Role.STUDENT, _text(body.get("name"), "FIO", 200), user, state=state,
        tz=tz_for_state(state),
        profession=_text(body.get("profession"), "Kasb", 120, required=False) or None, course_id=course.id,
        goal=_text(body.get("goal"), "Maqsad", 200, required=False) or None,
        phone=_text(body.get("phone"), "Telefon", 40, required=False) or None, tg_username=tg, lang=lang,
        sales_id=user.id if user.role == Role.SALES else None, claimed_at=utcnow() if user.role == Role.SALES else None,
        level=body.get("level") if body.get("level") in ("A1", "A2", "B1", "B2", "C1", "C2") else None,
        source=_text(body.get("source"), "Manba", 40, required=False) or None,
        referred_by_id=await _referrer(session, body.get("referred_by_id")))
    return {"id": student.id, "invite": people.invite_link(ctx, inv), "tz": student.tz, "note": people.JOIN_RULE}


def _room_window(les: Lesson, now: datetime) -> bool:
    """Sotuv menejeri sinov xonasiga kira oladimi (1 soat oldin — tugagach 1 soatgacha)."""
    from .room import SALES_TALK_MIN

    if les.status in ("scheduled", "in_progress"):
        return les.starts_at - timedelta(minutes=60) <= now <= les.starts_at + timedelta(minutes=les.duration_min + 60)
    return les.status == "done" and bool(les.ended_at) and now <= les.ended_at + timedelta(minutes=SALES_TALK_MIN)


async def _referrer(session, raw) -> int | None:
    """Tavsiya qilgan o'quvchi (referral) — mavjud o'quvchi bo'lishi kerak."""
    if not raw:
        return None
    ref = await session.get(User, _int(raw, "referred_by_id"))
    if ref is None or ref.role != Role.STUDENT:
        raise ApiError(400, "Tavsiya qilgan o'quvchi topilmadi")
    return ref.id


def _parse_local(value: Any, tz: str) -> datetime:
    """'2026-12-01T19:00' (datetime-local) -> UTC naive, berilgan zonada."""
    from datetime import date as _date
    from datetime import time as _time

    from ..domain.timeutil import local_to_utc

    try:
        d, hm = str(value).split("T")
        y, mo, dd = map(int, d.split("-"))
        h, mi = map(int, hm[:5].split(":"))
        return local_to_utc(_date(y, mo, dd), _time(h, mi), tz)
    except (ValueError, TypeError) as e:
        raise ApiError(400, "Sana/vaqt noto'g'ri") from e


def _clash_json(clash: list[Lesson], ctx: Ctx) -> dict:
    from ..domain.timeutil import fmt_local

    return {"ok": False, "clash": [f"{fmt_local(x.starts_at, ctx.tz)} — {x.student.full_name} / {x.teacher.full_name}"
                                   for x in clash[:6]]}


async def _lead(session, user, lead_id: int) -> User:
    st = await session.get(User, lead_id)
    if st is None or st.role != Role.STUDENT:
        raise ApiError(404, "O'quvchi topilmadi")
    if perms.own_leads(user) and st.sales_id not in (None, user.id):
        raise ApiError(403, "Bu lid boshqa menejerga tegishli")
    return st


async def sales_book_trial(session, ctx, user, request, body):
    st = await _lead(session, user, _int(request.match_info["id"], "id"))
    teacher = await session.get(User, _int(body.get("teacher_id"), "teacher_id"))
    if teacher is None or teacher.role != Role.TEACHER:
        raise ApiError(400, "O'qituvchi noto'g'ri")
    state = (body.get("state") or "").strip().upper()[:2]
    if state in STATE_TZ:  # Voronkadan kelgan lidda shtat bo'lmasligi mumkin — sinov belgilashda so'raladi
        st.state, st.tz = state, tz_for_state(state)
    when = _parse_local(body.get("at"), st.tz)
    if when <= utcnow():
        raise ApiError(400, "Vaqt o'tib ketgan")
    res = await lessons.book_trial(session, ctx, st, teacher, when, user)
    if isinstance(res, list):
        return _clash_json(res, ctx)
    return {"ok": True, "lesson_id": res.id, "at": iso(res.starts_at), "zoom": teacher.zoom_link,
            "teacher": teacher.full_name}


async def trial_outcome(session, ctx, user, request, body):
    """Sinovdan keyingi qaror: o'qituvchi (o'z sinovi), sotuv, administrator, moliya, rahbar."""
    st = await session.get(User, _int(request.match_info["id"], "id"))
    if st is None or st.role != Role.STUDENT:
        raise ApiError(404, "O'quvchi topilmadi")
    if not perms.can(user, "students.status"):  # o'qituvchi — faqat o'z sinovi
        own = await session.scalar(select(Lesson.id).where(Lesson.student_id == st.id, Lesson.kind == "trial",
                                                           Lesson.teacher_id == user.id).limit(1))
        if not own:
            raise ApiError(403, "Bu o'quvchining sinov darsi sizda emas")
    elif perms.own_leads(user) and st.sales_id not in (None, user.id):
        raise ApiError(403, "Bu lid boshqa menejerga tegishli")
    if st.status not in StudentStatus.PIPELINE + (StudentStatus.LOST,):
        raise ApiError(400, "O'quvchi allaqachon o'qiyapti")
    agreed = bool(body.get("agreed"))
    link = await people.trial_outcome(session, ctx, st, agreed, user, note=body.get("note"))
    return {"ok": True, "status": st.status, "invite": link if perms.can(user, "students.status") else None}


async def sales_enroll(session, ctx, user, request, body):
    """To'lovga o'tkazish (/pay): haftasiga necha kun — o'quvchiga botda to'lov taklifi boradi."""
    st = await _lead(session, user, _int(request.match_info["id"], "id"))
    days = _int(body.get("days"), "days")
    if days not in (1, 2, 3, 4, 5, 6):
        raise ApiError(400, "Kunlar soni noto'g'ri")
    course = await session.get(Course, st.course_id) if st.course_id else None
    if course is None:
        raise ApiError(400, "Lidda kurs ko'rsatilmagan")
    trial = await session.scalar(select(Lesson).where(Lesson.student_id == st.id, Lesson.kind == "trial")
                                 .order_by(Lesson.id.desc()))
    teacher = await session.get(User, trial.teacher_id) if trial else None
    link = None
    if st.status in (StudentStatus.LEAD, StudentStatus.TRIAL, StudentStatus.TRIAL_DONE):
        link = await people.trial_outcome(session, ctx, st, True, user)  # to'lovga o'tkazildi = rozi
    if not st.tg_id and link is None:
        link = await people.student_invite(session, ctx, st, user)
    enr = await payments.create_enrollment(session, ctx, st, course, days, teacher, user)
    quotes = []
    for m in (1, 2, 3):
        q = await payments.quote_for(session, st, enr, m)
        quotes.append({"months": m, "lessons": q.lessons, "total": q.total_cents, "pct": q.discount.pct,
                       "kind": q.discount.kind})
    from ..i18n import t as tr

    await notify(session, st, "💳 " + tr("pay_months", st.lang), dedup=f"payoffer:{enr.id}:{days}")
    return {"enrollment_id": enr.id, "teacher": teacher.full_name if teacher else None, "quotes": quotes,
            "invite": link}


async def sales_invite(session, ctx, user, request, body):
    st = await _lead(session, user, _int(request.match_info["id"], "id"))
    if st.tg_id:
        raise ApiError(400, "O'quvchi allaqachon botda")
    return {"invite": await people.student_invite(session, ctx, st, user)}


# ================================================================ video dars (ilova ichida)
async def lesson_room(session, ctx, user, request, body):
    """«Darsga kirish»: video xona havolasi (imzolangan token — Telegram ichida ham, brauzerda ham ochiladi)."""
    from .room import access, room_token

    les = await session.get(Lesson, _int(request.match_info["id"], "id"))
    if les is None:
        raise ApiError(404, "Dars topilmadi")
    try:
        role = access(user, les, await get_policy(session), utcnow())
    except PermissionError as e:
        raise ApiError(403, str(e)) from None
    if role == "student" and les.kind == "trial" and user.consent_at is None and REAL_ACTOR.get() is None:
        raise ApiError(409, "Sinov darsidan oldin qoidalar bilan tanishib, rozilik bering (dars yozib olinadi)", "consent")
    url = f"/room/?t={room_token(ctx.config.bot_token, les.id, user.id)}"
    base = (ctx.config.public_base_url or f"{request.scheme}://{request.host}").rstrip("/")
    return {"url": url, "abs_url": base + url, "role": role}


async def lesson_recordings(session, ctx, user, request, body):
    from ..models import Recording
    from .room import rec_link

    les = await session.get(Lesson, _int(request.match_info["id"], "id"))
    if les is None or (user.role == Role.TEACHER and les.teacher_id != user.id and not perms.can(user, "lessons.recordings")):
        raise ApiError(404, "Dars topilmadi")
    if user.role == Role.STUDENT and (les.student_id != user.id or not les.rec_shared_at):
        raise ApiError(403, "Yozuv hali ochilmagan — «Yozuvni so'rash» tugmasini bosing")
    rows = await session.scalars(select(Recording).where(Recording.lesson_id == les.id, Recording.done.is_(True),
                                                         Recording.storage != "gone")
                                 if user.role == Role.STUDENT else
                                 select(Recording).where(Recording.lesson_id == les.id).order_by(Recording.id))
    keep = (await get_policy(session)).video_keep_days
    return {"keep_days": keep,
            "recordings": [{"id": r.id, "size": r.size, "duration": r.duration_s, "done": r.done,
                            "created_at": iso(r.created_at), "storage": r.storage,
                            "removed_at": iso(r.removed_at) if r.removed_at else None,
                            "url": None if r.storage == "gone" else rec_link(ctx.config.bot_token, r.id)}
                           for r in rows]}


# ================================================================ dars materiallari
async def materials_list(session, ctx, user, request, body):
    from ..services import materials
    from .exercise_api import exercise_counts, mat_json

    counts = await exercise_counts(session, user)
    out = [dict(mat_json(ctx, user, m), **counts.get(m.id, {"exercises": 0, "ex_todo": 0}))
           for m in await materials.visible_for(session, user)]
    students = []
    if user.role == Role.TEACHER and not perms.can(user, "students.view"):
        students = [{"id": u.id, "name": u.full_name} for u in await materials.teacher_students(session, user.id)]
    elif perms.can(user, "materials.add"):
        students = [{"id": u.id, "name": u.full_name} for u in await session.scalars(
            select(User).where(User.role == Role.STUDENT, User.is_active.is_(True),
                               User.status.in_(StudentStatus.RETAINED + (StudentStatus.SUSPENDED, StudentStatus.AGREED)))
            .order_by(User.full_name).limit(300))]
    return {"materials": out, "students": students, "can_upload": perms.can(user, "materials.add"),
            "max_mb": ctx.config.upload_max_mb, "chunk_mb": materials.CHUNK_MAX // 1048576}


def _part_path(ctx, user, uid: str):
    import re as _re
    from pathlib import Path

    if not _re.fullmatch(r"[a-f0-9]{12,32}", uid or ""):
        raise ApiError(400, "Yuklash identifikatori noto'g'ri")
    return Path(ctx.config.materials_dir) / "tmp" / f"{user.id}-{uid}.part"


async def material_chunk(session, ctx, user, request, body, limit_mb: int | None = None, guard_disk: bool = False):
    """Katta fayl bo'laklab yuklanadi (har biri 16 MB gacha): tunnel/proksi cheklovi va uzilishlarga chidamli."""
    from aiohttp import ClientPayloadError

    from ..services import materials

    part = _part_path(ctx, user, request.query.get("uid", ""))
    seq = _int(request.query.get("seq"), "seq")
    part.parent.mkdir(parents=True, exist_ok=True)
    done, have = materials.part_state(part)
    if seq <= done:
        return {"ok": True, "dup": True, "size": have}
    if seq != done + 1:
        raise ApiError(409, f"Bo'laklar tartibi buzildi (kutilgan {done + 1})")
    limit_mb = limit_mb or max(1, int(ctx.config.upload_max_mb or 500))
    total = request.query.get("total", "")
    total = int(total) if total.isdigit() else 0
    if max(total, have) > limit_mb * 1048576:
        raise ApiError(413, f"Fayl {limit_mb} MB dan katta")
    if guard_disk:
        why = materials.low_space(ctx, max(total - have, request.content_length or 0) if total else have)
        if why:
            raise ApiError(413, why, "disk")
    data = bytearray()
    try:
        async for chunk in request.content.iter_chunked(256 * 1024):
            data += chunk
            if len(data) > materials.CHUNK_MAX or have + len(data) > limit_mb * 1048576:
                raise ApiError(413, f"Fayl {limit_mb} MB dan katta")
    except (ClientPayloadError, ConnectionError) as e:
        raise ApiError(503, "Internet uzildi — bo'lak to'liq kelmadi") from e
    if request.content_length is not None and len(data) != request.content_length:
        raise ApiError(503, "Internet uzildi — bo'lak to'liq kelmadi")
    if materials.part_state(part)[0] != done:  # shu bo'lakning qayta yuborilgan nusxasi oldinroq yozilib bo'ldi
        return {"ok": True, "dup": True, "size": materials.part_state(part)[1]}
    return {"ok": True, "size": materials.append_part(part, seq, bytes(data))}


async def material_upload(session, ctx, user, request, body):
    """multipart: student_id (0 = hamma o'quvchilarim), title, file  — yoki JSON: student_id, title, url/text,
    yoki JSON upload={uid,name,mime} — bo'laklab yuklangan katta fayl."""
    from pathlib import Path

    from ..services import materials

    fields: dict[str, str] = {}
    saved: tuple[str, str, str, int] | None = None  # (nisbiy yo'l, asl nom, mime, hajm)
    root = Path(ctx.config.materials_dir)
    limit = materials.max_bytes(ctx)
    try:
        up = body.get("upload") if isinstance(body.get("upload"), dict) else None
        if up:
            part = _part_path(ctx, user, str(up.get("uid", "")))
            if not part.exists() or part.stat().st_size == 0:
                raise ApiError(400, "Fayl yuklanmagan — qaytadan urinib ko'ring")
            name = str(up.get("name") or "fayl")[:200]
            rel = materials.new_disk_name(name)
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            part.replace(root / rel)
            part.with_suffix(".seq").unlink(missing_ok=True)
            saved = (rel, name, str(up.get("mime") or "")[:100], (root / rel).stat().st_size)
        if not up and request.content_type.startswith("multipart/"):
            reader = await request.multipart()
            async for part in reader:
                if part.name == "file" and part.filename:
                    rel = materials.new_disk_name(part.filename)
                    dest = root / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    size = 0
                    with dest.open("wb") as fh:
                        while chunk := await part.read_chunk(256 * 1024):
                            size += len(chunk)
                            if size > limit:
                                fh.close()
                                (root / rel).unlink(missing_ok=True)
                                raise ApiError(413, f"Fayl {ctx.config.upload_max_mb} MB dan katta")
                            fh.write(chunk)
                    saved = (rel, part.filename, part.headers.get("Content-Type", ""), size)
                elif part.name:
                    fields[part.name] = (await part.text())[:4000]
        if not request.content_type.startswith("multipart/"):
            fields = {k: str(v) for k, v in body.items() if v is not None and k != "upload"}
        sid = int(fields.get("student_id") or 0)
        student = await session.get(User, sid) if sid else None
        if sid and student is None:
            raise ApiError(404, "O'quvchi topilmadi")
        title = fields.get("title", "").strip()
        if saved:
            rel, name, mime, size = saved
            kind = "photo" if mime.startswith("image/") and size < 10 * 1024 * 1024 else (
                "video" if mime.startswith("video/") else "audio" if mime.startswith("audio/") else "document")
            m = await materials.create(session, ctx, user, student, title=title or materials.title_from(name, "Material"),
                                       kind=kind, file_path=rel, file_name=name, mime=mime, size=size)
        elif fields.get("url"):
            m = await materials.create(session, ctx, user, student, title=title or "Havola", kind="link",
                                       url=fields["url"].strip())
        elif fields.get("text", "").strip():
            m = await materials.create(session, ctx, user, student, title=title or fields["text"][:60], kind="text",
                                       text=fields["text"].strip())
        else:
            raise ApiError(400, "Fayl, havola yoki matn kerak")
    except (ApiError, ValueError):
        if saved:
            (root / saved[0]).unlink(missing_ok=True)
        raise
    ok, total = await materials.deliver(session, ctx, m)
    return {"ok": True, "id": m.id, "delivered": ok, "total": total}


async def _material(session, user, request):
    from ..models import Material
    from ..services import materials

    m = await session.get(Material, _int(request.match_info["id"], "id"))
    if m is None or not await materials.can_see(session, user, m):
        raise ApiError(404, "Material topilmadi")
    if m.author_id != user.id and await protect.teacher_locked(session, REAL_ACTOR.get() or user, user):
        raise ApiError(403, protect.LOCKED_TEXT, "locked")
    return m


async def material_file(session, ctx, user, request, body):
    from urllib.parse import quote

    from ..services import materials

    m = await _material(session, user, request)
    if protect.view_only(m):
        raise ApiError(403, "Material himoyalangan — faqat ilovada ko'rish mumkin")
    path = materials.disk_path(ctx, m)
    if path is not None:
        resp = web.FileResponse(path)
        resp.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(m.file_name or path.name)}"
        return resp
    got = await materials.file_bytes(ctx, m)
    if got is None:
        raise ApiError(404, "Fayl yo'q — botdagi «Botda ochish» orqali oling")
    data, name = got
    return web.Response(body=data, content_type=m.mime or "application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}", "Cache-Control": "private, no-store"})


async def material_send(session, ctx, user, request, body):
    """Telegram ichida: faylni so'ragan odamning bot chatiga yuboradi (rahbar boshqa rolda bo'lsa — o'ziga)."""
    from ..services import materials

    m = await _material(session, user, request)
    me = REAL_ACTOR.get() or user
    if not me.tg_id:
        raise ApiError(400, "Siz botga ulanmagansiz")
    from ..textutil import esc

    guard = protect.view_only(m)  # himoyada: Telegram'da saqlab/uzatib bo'lmaydigan xabar
    ok = await materials.send_to(session, ctx, m, me.tg_id, f"{materials.ICON.get(m.kind, '📄')} <b>{esc(m.title)}</b>",
                                 protected=guard)
    if not ok:
        raise ApiError(400, "Yuborib bo'lmadi")
    if guard and protect.GUARD.get():
        await protect.log(session, user, material=m)
    return {"ok": True, "protected": guard}


async def protect_event(session, ctx, user, request, body):
    """Ilovadan: skrinshot tugmasi bosildi / chop etishga urinish (faqat himoyalangan rolda yoziladi)."""
    if not protect.GUARD.get():
        return {"ok": True, "logged": False}
    event = body.get("event")
    if event not in ("shot", "print"):
        raise ApiError(400, "Hodisa noto'g'ri")
    m = None
    if body.get("material_id"):
        from ..models import Material

        m = await session.get(Material, _int(body["material_id"], "material_id"))
    lid = _int(body["lms_lesson_id"], "lms_lesson_id") if body.get("lms_lesson_id") else None
    row = await protect.log(session, user, event=event, material=m, lms_lesson_id=lid,
                            title=_text(body.get("title"), "title", 200, required=False))
    return {"ok": True, "logged": row is not None}


async def protect_journal(session, ctx, user, request, body):
    """Rahbar: materiallar ko'rilishi jurnali (darsdan tashqari ko'rishlar, skrinshotga urinishlar)."""
    q = request.query
    uid = _int(q["user"], "user") if q.get("user") else None
    return await protect.journal(session, days=_int(q.get("days") or 7, "days"), user_id=uid,
                                 only=q.get("only") or "")


async def material_delete(session, ctx, user, request, body):
    from ..services import materials

    m = await _material(session, user, request)
    await materials.remove(session, ctx, m, user)
    return {"ok": True}


# ================================================================ rahbar: rollar bo'yicha kirish
async def act_roles(session, ctx, user, request, body):
    counts = await people.role_counts(session)
    allowed = people.act_roles_for(REAL_ACTOR.get() or user)
    return {"roles": [{"role": r, "name": people.ROLE_UZ[r], "count": counts[r]} for r in people.SWITCH_ROLES
                      if r in allowed]}


async def act_people(session, ctx, user, request, body):
    role = request.query.get("role", "")
    if role not in people.act_roles_for(REAL_ACTOR.get() or user):
        raise ApiError(400, "Rol noto'g'ri")
    rows = await people.people_in_role(session, role, request.query.get("q", ""), limit=60)
    return {"people": [{"id": u.id, "name": u.full_name, "role": u.role, "in_bot": bool(u.tg_id),
                        "status": u.status, "extra": u.shift if u.role != Role.STUDENT else
                        (u.course.name if u.course else None)} for u in rows]}


async def act_set(session, ctx, user, request, body):
    real = REAL_ACTOR.get() or user
    target = None
    if body.get("id"):
        target = await session.get(User, _int(body["id"], "id"))
        if target is None:
            raise ApiError(404, "Topilmadi")
    await people.set_acting(session, real, target)
    return {"ok": True}


# ================================================================ o'quvchi kartasi: o'qituvchi biriktirish
async def _student(session, user, sid: int) -> User:
    st = await session.get(User, sid)
    if st is None or st.role != Role.STUDENT or (perms.own_leads(user) and st.sales_id != user.id):
        raise ApiError(404, "O'quvchi topilmadi")
    return st


async def _crm_lead_id(session, student_id: int) -> int | None:
    from ..models import CrmLead

    return await session.scalar(select(CrmLead.id).where(CrmLead.user_id == student_id, CrmLead.deleted.is_(False))
                                .order_by(CrmLead.id.desc()).limit(1))


async def student_detail(session, ctx, user, request, body):
    st = await _student(session, user, _int(request.match_info["id"], "id"))
    enr = await payments.current_enrollment(session, st.id)
    loads = await people.teacher_loads(session)
    real = REAL_ACTOR.get() or user
    out = {"id": st.id, "name": st.full_name, "status": st.status, "course": st.course.name if st.course else None,
           "has_course": bool(st.course_id), "level": st.level, "tz": st.tz, "in_bot": bool(st.tg_id),
           "enrollment": None, "crm_lead_id": await _crm_lead_id(session, st.id),
           **await teacher_choices(session),
           "can_assign": people.can_assign(user, bool(enr and enr.teacher_id)),
           "can_schedule": perms.can(user, "lessons.schedule"),
           "can_act": Role.STUDENT in people.act_roles_for(real) and real.id == user.id}
    for x in out["teachers"]:
        x["load"] = loads.get(x["id"], 0)
    if perms.can(user, "students.contacts"):
        out["phone"], out["tg"] = st.phone, st.tg_username
    if enr:
        out["enrollment"] = {"id": enr.id, "status": enr.status, "days": enr.days_per_week, "schedule": enr.schedule,
                             "teacher_id": enr.teacher_id, "teacher": enr.teacher.full_name if enr.teacher else None,
                             "balance": await billing.balance(session, enr.id), "next_due": iso(enr.next_due_at)}
    return out


async def student_assign(session, ctx, user, request, body):
    st = await _student(session, user, _int(request.match_info["id"], "id"))
    teacher = await session.get(User, _int(body.get("teacher_id"), "teacher_id"))
    if teacher is None:
        raise ApiError(404, "O'qituvchi topilmadi")
    days = _int(body["days"], "days") if body.get("days") else None
    try:
        enr, moved = await people.assign_teacher(session, ctx, st, teacher, user, days=days)
    except people.NeedDays:
        raise ApiError(400, "Haftasiga necha kun dars bo'lishini tanlang", "need_days") from None
    return {"ok": True, "enrollment_id": enr.id, "teacher": teacher.full_name, "moved": moved,
            "needs_schedule": not enr.schedule}


async def admin_enrollment(session, ctx, user, request, body):
    enr = await session.get(Enrollment, _int(request.match_info["id"], "id"))
    if enr is None:
        raise ApiError(404, "Yozilish topilmadi")
    return {"id": enr.id, "student": enr.student.full_name, "days": enr.days_per_week, "tz": enr.tz,
            "schedule": enr.schedule, "teacher_id": enr.teacher_id, "course": enr.course.name,
            **await teacher_choices(session)}


async def admin_set_schedule(session, ctx, user, request, body):
    enr = await session.get(Enrollment, _int(request.match_info["id"], "id"))
    if enr is None:
        raise ApiError(404, "Yozilish topilmadi")
    teacher = None
    if body.get("teacher_id"):
        teacher = await session.get(User, _int(body["teacher_id"], "teacher_id"))
        if teacher is None or teacher.role != Role.TEACHER:
            raise ApiError(400, "O'qituvchi noto'g'ri")
        if enr.teacher_id != teacher.id:
            enr.teacher_rate_cents = await people.teacher_rate_for(session, teacher)
    clash = await lessons.set_schedule(session, ctx, enr, _text(body.get("schedule"), "Jadval", 200), user, teacher=teacher)
    if clash:
        return _clash_json(clash, ctx)
    return {"ok": True, "schedule": enr.schedule, "next_due": iso(enr.next_due_at),
            "balance": await billing.balance(session, enr.id)}


async def _reschedule(session, req_id: int):
    from ..models import RescheduleRequest

    req = await session.get(RescheduleRequest, req_id)
    if req is None:
        raise ApiError(404, "So'rov topilmadi")
    return req


async def admin_reschedule_info(session, ctx, user, request, body):
    req = await _reschedule(session, _int(request.match_info["id"], "id"))
    les = req.lesson
    requester = await session.get(User, req.requested_by_id)
    return {"id": req.id, "status": req.status, "side": req.side, "wish": req.wish, "fine": req.fine_cents,
            "student": les.student.full_name, "teacher": les.teacher.full_name, "student_tz": les.student.tz,
            "starts_at": iso(les.starts_at), "requested_by": requester.full_name if requester else None}


async def admin_reschedule_move(session, ctx, user, request, body):
    req = await _reschedule(session, _int(request.match_info["id"], "id"))
    if req.status != "open":
        raise ApiError(400, "So'rov allaqachon hal qilingan")
    tz = ctx.tz if body.get("zone") == "tashkent" else req.lesson.student.tz
    res = await lessons.move_lesson(session, ctx, req, _parse_local(body.get("at"), tz), user)
    if isinstance(res, list):
        return _clash_json(res, ctx)
    return {"ok": True, "lesson_id": res.id, "at": iso(res.starts_at)}


async def admin_reschedule_reject(session, ctx, user, request, body):
    from ..services.tasks import close_by_ref

    req = await _reschedule(session, _int(request.match_info["id"], "id"))
    if req.status != "open":
        raise ApiError(400, "So'rov allaqachon hal qilingan")
    req.status, req.decided_by_id = "rejected", user.id
    await close_by_ref(session, f"resched:{req.id}", user, "rad etildi")
    requester = await session.get(User, req.requested_by_id)
    from ..domain.timeutil import fmt_local

    await notify(session, requester, f"❌ Ko'chirish so'rovi rad etildi ({fmt_local(req.lesson.starts_at, requester.tz)}).")
    return {"ok": True}


async def ticket_answer(session, ctx, user, request, body):
    ticket = await session.get(Ticket, _int(request.match_info["id"], "id"))
    if ticket is None or ticket.status == "closed":
        raise ApiError(404, "Murojaat topilmadi yoki yopilgan")
    ok = await student_ops.answer_ticket(session, ctx, ticket, user, _text(body.get("text"), "Javob", 2000))
    if not ok:
        raise ApiError(400, "O'quvchiga yetkazib bo'lmadi (botga kirmagan)")
    return {"ok": True}


# ================================================================ moliya
async def finance_view(session, ctx, user, request, body):
    """Moliya sahifasi: rahbar bosh sahifasidagi «Moliya» (foyda-zarar, prognoz, qarz …) + cho'ntaklar va kunlik tushum."""
    from ..domain.timeutil import local
    from ..services import exec_dash as X
    from .growth_api import _call

    m = await _call(_month, X, request.query.get("period"), ctx.tz)
    f = await X.facts(session, ctx, m)
    # kunlik tushum (to'lov usuli bo'yicha) — oyning hamma kuni
    days: dict[str, dict[str, int]] = {(m.first + timedelta(days=i)).isoformat(): {} for i in range(m.total)}
    for p in f.pays:
        v = days[local(p.confirmed_at, ctx.tz).date().isoformat()]
        v[p.method] = v.get(p.method, 0) + p.amount_cents
    return {**await reports.finance_core(session, ctx, m.key), "month": m.json(), **await X.blocks(session, ctx, f, ("finance",)),
            "daily": [{"day": k, "v": v} for k, v in days.items()], "can_edit": perms.can(user, "exec.edit"),
            # joriy oy hali tugamagan: o'tgan oyning shu kunigacha bo'lgan qismi bilan solishtiriladi (1–7 dek ↔ 1–7 noy)
            "prev_gross": sum(p.amount_cents for p in f.prev), "prev_label": "O'tgan oyning shu kunlarigacha" if m.current else "O'tgan oy"}


async def _month(X, period: str | None, tz: str):
    m = X.window(period, tz)
    if not m.monthly:
        raise ValueError("Bu bo'lim oy bo'yicha hisoblanadi")
    return m


async def payroll_view(session, ctx, user, request, body):
    """Oyliklar: coin bo'yicha hisoblangan summa va yonida — KPI bo'yicha umumiy ish haqi («Xodimlar KPI» sahifasidagi son)."""
    from ..services import exec_dash as X
    from .growth_api import _call

    m = await _call(_month, X, request.query.get("period") or reports.prev_period(month_key(utcnow(), ctx.tz)), ctx.tz)
    rows = list(await session.scalars(select(Payout).where(Payout.period == m.key).order_by(Payout.id)))
    kpi = (await X.build(session, ctx, m.key, parts=("kpi",)))["kpi"]
    pay = {r["id"]: r["total"] for r in kpi["rows"]}
    return {"period": m.key, "can_manage": perms.can(user, "payroll.manage"), "cur": kpi["cur"],
            "rows": [{"id": p.id, "name": p.user.full_name, "role": p.user.role, "amount": p.amount_cents, "kpi": pay.pop(p.user_id, None),
                      "pending": (p.details or {}).get("pending", 0), "status": p.status} for p in rows],
            "only_kpi": [{"name": r["name"], "role": r["role"], "kpi": r["total"]} for r in kpi["rows"] if r["id"] in pay]}


async def payroll_action(session, ctx, user, request, body):
    if not perms.can(user, "payroll.manage"):
        raise ApiError(403, "Oylikni faqat Umida tasdiqlaydi")
    period, action = request.match_info["period"], request.match_info["action"]
    n = 0
    if action == "close":
        n = len(await reports.close_period(session, ctx, period, user))
    for po in await session.scalars(select(Payout).where(Payout.period == period)):
        if action == "approve" and po.status == "draft":
            po.status, po.approved_by_id, po.approved_at = "approved", user.id, utcnow()
            n += 1
        elif action == "paid" and po.status == "approved":
            po.status, po.paid_at = "paid", utcnow()
            await notify(session, po.user, f"💸 {period} oyligi to'landi: {pricing.money(po.amount_cents)}")
            n += 1
    await audit(session, user, f"payroll.{action}.webapp", "payout", None, {"period": period, "n": n})
    return {"changed": n}


async def payments_queue(session, ctx, user, request, body):
    q = select(Payment).where(Payment.status == "awaiting")
    if perms.first_payments(user):
        q = q.where(Payment.is_first.is_(True))
    awaiting = list(await session.scalars(q.order_by(Payment.id).limit(300)))
    unaudited = []
    if perms.can(user, "payments.audit"):
        unaudited = list(await session.scalars(select(Payment).where(Payment.status == "confirmed",
                                                                     Payment.audited_at.is_(None))
                                               .order_by(Payment.id.desc()).limit(300)))

    def pj(p: Payment) -> dict:
        return {"id": p.id, "student": p.student.full_name, "method": p.method, "amount": p.amount_cents,
                "amount_uzs": p.amount_uzs, "lessons": p.lessons, "pct": p.discount_pct, "kind": p.discount_kind,
                "first": p.is_first, "at": iso(p.confirmed_at or p.created_at), "has_proof": bool(p.proof_file_id)}
    return {"awaiting": [pj(p) for p in awaiting], "unaudited": [pj(p) for p in unaudited],
            "can_confirm": perms.can(user, "payments.confirm"), "can_audit": perms.can(user, "payments.audit")}


async def payment_action(session, ctx, user, request, body):
    p = await session.get(Payment, _int(request.match_info["id"], "id"))
    if p is None:
        raise ApiError(404, "To'lov topilmadi")
    action = request.match_info["action"]
    if action in ("confirm", "reject"):
        allowed = perms.can(user, "payments.confirm") and (p.is_first or not perms.first_payments(user))
        if not allowed:
            raise ApiError(403, "Ruxsat yo'q")
        if p.status not in ("awaiting", "created"):
            raise ApiError(400, f"Holat: {p.status}")
        if action == "confirm":
            await payments.confirm_payment(session, ctx, p, user)
        else:
            await payments.reject_payment(session, ctx, p, user, _text(body.get("reason"), "Sabab", 300))
    elif action in ("audit_ok", "audit_bad"):
        if not perms.can(user, "payments.audit"):
            raise ApiError(403, "Faqat Axmadali")
        await payments.audit_payment(session, ctx, p, user, action == "audit_ok",
                                     _text(body.get("note"), "Izoh", 300, required=action == "audit_bad") or None)
    else:
        raise ApiError(404, "Amal noma'lum")
    return {"ok": True, "status": p.status}


async def proof_photo(session, ctx, user, request, body):
    """Chek rasmini xodimga bot orqali yuborish (rasm Telegram serverida, Mini App unga to'g'ridan kira olmaydi)."""
    p = await session.get(Payment, _int(request.match_info["id"], "id"))
    if p is None or not p.proof_file_id or not user.tg_id:
        raise ApiError(404, "Chek yo'q")
    if ctx.bot:
        await ctx.bot.send_photo(user.tg_id, p.proof_file_id, caption=f"#to'lov{p.id} — {p.student.full_name}")
    return {"ok": True}


# ================================================================ marshrutlar
def setup(app: web.Application, ctx: Ctx) -> None:
    async def index(_: web.Request) -> web.Response:
        resp = web.FileResponse(STATIC_DIR / "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    async def redirect(_: web.Request) -> web.Response:
        raise web.HTTPFound("/app/")

    def secure(request: web.Request) -> bool:
        # Caddy va cloudflared X-Forwarded-Proto: https yuboradi; http://localhost da cookie Secure bo'lmaydi
        return request.secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https"

    starts: dict[str, list[float]] = {}

    async def auth_start(request: web.Request) -> web.Response:
        """Kompyuter paneli: yangi QR kod. Bir IP dan 10 daqiqada ko'pi bilan 30 ta (spamdan himoya)."""
        import time

        import segno

        ip = (request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()) or "?"
        now_ts = time.monotonic()
        hits = [x for x in starts.get(ip, []) if now_ts - x < 600]
        if len(hits) >= 30:
            return web.json_response({"error": "Juda ko'p urinish, birozdan keyin qayta oching"}, status=429)
        starts[ip] = hits + [now_ts]
        if len(starts) > 5000:
            starts.clear()
        async with ctx.sessionmaker() as session:
            row, secret = await panel_auth.new_code(session, request=request)
            await session.commit()
        link = f"https://t.me/{ctx.bot_username}?start=login_{row.code}"
        svg = segno.make(link, error="m").svg_inline(scale=5, dark="#0e1726", border=2)
        return web.json_response({"code": row.code, "secret": secret, "link": link, "qr": svg,
                                  "expires_at": iso(row.expires_at), "bot": ctx.bot_username})

    async def auth_poll(request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001
            return web.json_response({"status": "invalid"}, status=400)
        async with ctx.sessionmaker() as session:
            status, _, cookie = await panel_auth.exchange(session, str(data.get("code", "")), str(data.get("secret", "")),
                                                          request)
            await session.commit()
        resp = web.json_response({"status": status})
        if cookie:
            panel_auth.set_cookie(resp, cookie, secure(request))
        return resp

    async def auth_link(request: web.Request) -> web.Response:
        """/panel buyrug'idagi bir martalik havola."""
        async with ctx.sessionmaker() as session:
            status, _, cookie = await panel_auth.exchange(session, request.query.get("c", ""), request.query.get("s", ""),
                                                          request)
            await session.commit()
        if not cookie:
            return web.Response(content_type="text/html", text=(
                "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                "<body style='font:16px system-ui;padding:40px;text-align:center'><h2>Havola eskirgan</h2>"
                "<p>Botga <b>/panel</b> deb yozib, yangi havola oling yoki <a href='/panel/'>QR kod bilan kiring</a>.</p>"))
        resp = web.HTTPFound("/panel/")
        panel_auth.set_cookie(resp, cookie, secure(request))
        raise resp

    async def rc_callback(request: web.Request) -> web.Response:
        """Botdagi ilovadan RingCentral'ga kirish: brauzer shu yerga qaytadi, xodim tasdiqlaydi, ilova natijani o'zi oladi."""
        from html import escape

        def page(title: str, body: str, status: int = 200) -> web.Response:
            return web.Response(status=status, content_type="text/html", headers={
                "Cache-Control": "no-store", "Referrer-Policy": "same-origin", "X-Frame-Options": "DENY"}, text=(
                "<!doctype html><html lang=uz><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                f"<meta name=robots content=noindex><title>{title}</title><style>:root{{color-scheme:light dark}}"
                "body{font:17px/1.5 system-ui,sans-serif;margin:0;min-height:100vh;display:grid;place-items:center;padding:24px 16px;"
                "box-sizing:border-box;text-align:center}main{max-width:380px;width:100%}h1{font-size:1.25rem;margin:0 0 10px}"
                "p{margin:0 0 18px;opacity:.8}button,.b{display:block;box-sizing:border-box;width:100%;padding:16px;border:0;border-radius:12px;"
                "background:#2454d6;color:#fff;font:600 1.05rem system-ui,sans-serif;text-decoration:none;cursor:pointer}</style>"
                f"<main><h1>{title}</h1>{body}</main></html>"))

        old = page("Havola eskirgan", "<p>Telegram'dagi ilovaga qaytib, RingCentral'ga qaytadan kiring.</p>"
                                      "<a class=b href='tg://'>Telegram'ga qaytish</a>", 410)
        if request.method == "POST":
            origin = request.headers.get("Origin", "")
            if request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin" or (
                    origin and origin.split("://")[-1] != request.host):
                return old
            if not ringcentral.login_confirm(ctx, (await request.post()).get("state")):
                return old
            return page("Tayyor", "<p>Endi <b>darrov Telegram'dagi ilovaga qayting</b> — telefon o'zi ulanadi.</p>"
                                  "<a class=b href='tg://'>Telegram'ga qaytish</a>")
        got = ringcentral.login_back(ctx, request.query)
        if got is None:
            return old
        text = ("<p>RingCentral kirishga ruxsat bermadi. Davom etib, ilovada qayta urinib ko'ring.</p>" if got["error"] else
                f"<p>Lisan ilovasidagi telefon <b>{escape(got['name'])}</b> uchun ulanadi. Bu siz bo'lsangiz, tugmani bosing.</p>")
        return page("RingCentral'ga kirdingiz" if not got["error"] else "Kirib bo'lmadi",
                    f"{text}<form method=post action='{ringcentral.LOGIN_PATH}'><input type=hidden name=state value='{escape(got['state'])}'>"
                    "<button>Davom etish</button></form>")

    async def auth_logout(request: web.Request) -> web.Response:
        if request.headers.get(panel_auth.PANEL_HEADER) != "1":
            return web.json_response({"ok": False}, status=400)
        async with ctx.sessionmaker() as session:
            await panel_auth.revoke(session, request.cookies.get(panel_auth.COOKIE))
            await session.commit()
        resp = web.json_response({"ok": True})
        panel_auth.clear_cookie(resp)
        return resp

    async def panel_redirect(_: web.Request) -> web.Response:
        raise web.HTTPFound("/panel/")

    async def material_link(request: web.Request) -> web.StreamResponse:
        """Imzolangan havola (6 soat): katta fayl ham xotiraga olinmay, bo'lib-bo'lib (Range) beriladi."""
        from urllib.parse import quote

        from ..models import Material
        from ..services import materials
        from .room import verify

        mid = request.match_info["id"]
        got = verify(ctx.config.bot_token, "mat", request.query.get("k", ""))
        if not got or got[0].split(":")[0] != mid:
            return web.Response(status=403, text="Havola eskirgan — ilovadan qayta oching")
        view = got[0].endswith(":v")  # himoyalangan: faqat ilova ichida ko'rish
        if view and not view_fetch_ok(request):
            return web.Response(status=403, text="Material himoyalangan — faqat Lisan Academy ilovasida ko'rish mumkin")
        async with ctx.sessionmaker() as s:
            m = await s.get(Material, int(mid))
        if m is None or m.deleted_at:
            return web.Response(status=404, text="Material topilmadi")
        if view and materials.file_type(m) not in protect.VIEW_TYPES:
            return web.Response(status=403, text="Material himoyalangan — botda oching")
        name = quote(m.file_name or f"material-{m.id}")
        inline = view or ((m.mime or "").startswith(("video/", "audio/", "image/", "application/pdf"))
                          and not request.query.get("dl"))
        disp = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{name}"
        path = materials.disk_path(ctx, m)
        cache = "private, max-age=3600"  # havola soatiga bir marta yangilanadi — ko'rinishlar qayta yuklanmaydi
        # Vary: keshdagi nusxa yangi oynada (document) ochilganda qayta ishlatilmasin — server tekshiradi
        extra = {"X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex",
                 "Vary": "Sec-Fetch-Dest, Sec-Fetch-Site"} if view else {}
        if path is not None:
            resp = web.FileResponse(path, headers={"Cache-Control": cache, **extra})
            resp.headers["Content-Disposition"] = disp
            if m.mime or materials.serve_mime(m):
                resp.content_type = materials.serve_mime(m)
            return resp
        got_bytes = await materials.file_bytes(ctx, m)
        if got_bytes is None:
            return web.Response(status=404, text="Fayl serverda yo'q — botdan oling")
        return web.Response(body=got_bytes[0], content_type=m.mime or "application/octet-stream",
                            headers={"Content-Disposition": disp, "Cache-Control": cache, **extra})

    rec_cache: dict[str, tuple[float, bytes, str]] = {}

    async def call_recording(request: web.Request) -> web.Response:
        # Qo'ng'iroq yozuvi: imzoli (1 soatlik) havola — lid kartasidagi pleyer uchun; fayl RingCentral/Twilio'dan olinadi
        from time import monotonic

        from ..models import PhoneCall
        from ..services import ringcentral as rc
        from ..services import twilio_voice as tw
        from ..services import voiceagent
        from .room import verify

        cid = request.match_info["id"]
        got = verify(ctx.config.bot_token, "callrec", request.query.get("k", ""))
        if not got or got[0] != cid or not cid.isdigit():
            return web.Response(status=403, text="Havola eskirgan — lid kartasini qayta oching")
        # Pleyer yozuvni bo'laklab so'raydi (oldinga o'tkazish; iPhone busiz umuman ijro etmaydi) — har bo'lak uchun
        # telefoniyadan qayta yuklamaslik uchun oxirgi bir necha yozuv qisqa muddat xotirada turadi
        kept = rec_cache.get(cid)
        if kept and kept[0] > monotonic():
            return _audio(request, kept[1], kept[2])
        async with ctx.sessionmaker() as s:
            call = await s.get(PhoneCall, int(cid))
        url = call.recording_url if call else None

        def keep(data: bytes, ctype: str) -> web.Response:
            rec_cache.pop(cid, None)
            rec_cache[cid] = (monotonic() + 600, data, ctype)
            while len(rec_cache) > 1 and (len(rec_cache) > 6 or sum(len(x[1]) for x in rec_cache.values()) > 80 * 2 ** 20):
                rec_cache.pop(next(iter(rec_cache)))
            return _audio(request, data, ctype)

        if voiceagent.is_recording(ctx, url):
            got_rec = await voiceagent.fetch_recording(ctx, url or "")
            if got_rec is None:
                return web.Response(status=502, text="Yozuv ElevenLabs'dan olinmadi")
            return keep(*got_rec)
        if rc.is_recording(ctx, url):
            got_rec = await rc.fetch_recording(ctx, url or "")
            if got_rec is None:
                return web.Response(status=502, text="Yozuv RingCentral'dan olinmadi")
            return keep(*got_rec)
        if not url or not url.startswith(ctx.config.twilio_api_url + "/") or not ctx.config.twilio_enabled:
            return web.Response(status=404, text="Yozuv topilmadi")
        data = await tw.fetch_recording(ctx, url)
        if data is None:
            return web.Response(status=502, text="Yozuv Twilio'dan olinmadi")
        return keep(data, "audio/mpeg")

    r = app.router
    r.add_get("/app", redirect)
    r.add_get("/app/callrec/{id}", call_recording)
    r.add_get("/app/", index)
    r.add_get("/app/m/{id}", material_link)
    r.add_get(ringcentral.LOGIN_PATH, rc_callback)
    r.add_post(ringcentral.LOGIN_PATH, rc_callback)
    r.add_get("/panel", panel_redirect)
    r.add_get("/panel/", index)  # o'sha ilova — kompyuterda keng ekran va QR orqali kirish
    r.add_get("/", panel_redirect)
    r.add_static("/app/static/", STATIC_DIR, append_version=False)
    r.add_post("/app/auth/start", auth_start)
    r.add_post("/app/auth/poll", auth_poll)
    r.add_get("/app/auth/link", auth_link)
    r.add_post("/app/auth/logout", auth_logout)

    def add(method: str, path: str, fn: Handler, roles: str | tuple[str, ...] | None = None,
            real_roles: tuple[str, ...] | None = None) -> None:
        r.add_route(method, "/app/api/" + path, endpoint(ctx, fn, roles, real_roles))

    add("GET", "me", me)
    add("POST", "panel/local", panel_local, real_roles=Role.STAFF + (Role.TEACHER,))
    from .admin_api import register as register_admin

    register_admin(add)
    from .exercise_api import register as register_exercises

    register_exercises(add)
    from .sales_api import register as register_sales

    register_sales(add)
    from .ops_api import register as register_ops

    register_ops(add)
    from .mgmt_api import register as register_mgmt

    register_mgmt(add)
    from .exec_api import register as register_exec

    register_exec(add)
    from .growth_api import register as register_growth

    register_growth(add)
    from .crm_api import register as register_crm

    register_crm(add)  # CRM bo'limi: voronka, lid kartasi va chat, kontaktlar, vazifalar, hisobot, sozlamalar
    from .lms_api import register as register_lms
    from .lms_api import setup_public as lms_public

    register_lms(add)  # Ta'lim: kurslar (darslik), amaliyot, tekshiruv markazi, statistika, kutubxona
    lms_public(app, ctx)  # /lms/cert/{raqam} — sertifikatni tekshirish sahifasi
    from .profile_api import register as register_profile

    register_profile(add)  # xodim profili: majburiy ma'lumotlar, hujjatlar, ish smenasi
    from .catalog_api import register as register_catalog

    register_catalog(add)  # kurslar katalogi (o'quvchi ilovasi) va uning matnlari (sozlamalar)
    own = (Role.OWNER, Role.FINANCE)  # Umida — faqat administrator o'rnida (people.ACT_ALLOWED)
    add("GET", "as/roles", act_roles, real_roles=own)
    add("GET", "as/people", act_people, real_roles=own)
    add("POST", "as", act_set, real_roles=own)
    add("POST", "lessons/{id}/room", lesson_room)
    add("GET", "lessons/{id}/recordings", lesson_recordings, ("lessons.recordings", Role.TEACHER, Role.STUDENT))
    add("GET", "materials", materials_list, ("materials.view", Role.TEACHER, Role.STUDENT))
    add("POST", "materials/chunk", material_chunk, "materials.add")
    add("POST", "materials", material_upload, "materials.add")
    add("GET", "materials/{id}/file", material_file)
    add("POST", "materials/{id}/send", material_send)
    add("POST", "materials/{id}/delete", material_delete, ("materials.add", "materials.manage"))
    add("POST", "protect/event", protect_event)
    add("GET", "protect/journal", protect_journal, "protect.journal")
    add("GET", "students/{id}", student_detail, "students.view")
    add("POST", "students/{id}/teacher", student_assign, ("students.teacher", "students.teacher_change"))
    add("POST", "me/lang", set_lang)
    add("GET", "coins", coins_view, OFFICE + (Role.TEACHER,))
    add("GET", "tasks", tasks_list, "tasks.view")
    add("POST", "tasks", task_create, "tasks.create")
    add("POST", "tasks/{id}/done", task_done, "tasks.view")
    add("POST", "tasks/{id}/ack", task_ack, "tasks.view")

    st = (Role.STUDENT,)
    add("GET", "student/home", student_home, st)
    add("GET", "student/trial/slots", student_trial_slots, st)
    add("POST", "student/trial/book", student_trial_book, st)
    add("POST", "student/trial/other", student_trial_other, st)
    add("POST", "student/consent", student_consent, st)
    add("GET", "student/plans", student_plans, st)
    add("POST", "student/pay", student_pay, st)
    add("GET", "student/payments", student_payments, st)
    add("POST", "student/reschedule", student_reschedule, st)
    add("GET", "student/week", student_week_options, st)
    add("POST", "student/week", student_week_choose, st)
    add("GET", "student/lesson/{id}/slots", student_move_options, st)
    add("POST", "student/lesson/{id}/move", student_move, st)
    add("POST", "student/skip", student_skip, st)
    add("POST", "student/absent", student_absent, st)
    add("POST", "student/freeze", student_freeze, st)
    add("POST", "student/help", student_help, st)
    add("POST", "student/message", student_message_teacher, st)
    add("POST", "student/feedback", student_feedback, st)

    add("GET", "teacher/lessons", teacher_lessons, (Role.TEACHER, "lessons.all"))
    add("POST", "teacher/lessons/{id}/reschedule", teacher_reschedule, (Role.TEACHER,))
    add("POST", "teacher/lessons/{id}/{action}", teacher_action, (Role.TEACHER, "lessons.manage"))
    add("GET", "teacher/students", teacher_students, (Role.TEACHER,))
    add("POST", "teacher/message", teacher_message, (Role.TEACHER,))

    add("GET", "admin/overview", admin_overview, "dashboard.school")
    add("GET", "dashboard", dashboard_view, "dashboard.view")  # «Bosh sahifa»: KPI, trendlar, diqqat talab qiladi, bugun
    add("GET", "admin/verify", admin_verify_list, "lessons.verify")
    add("POST", "admin/verify", admin_verify, "lessons.verify")
    add("GET", "students", students_list, "students.view")
    add("POST", "tickets/{id}/answer", ticket_answer, "tickets.answer")

    # kurs, shtat va o'qituvchilar ro'yxati — formalar uchun (shu amallardan birortasi bor xodimga)
    add("GET", "meta", meta, ("students.view", "crm.view", "sales.trial", "sales.enroll", "students.add", "lessons.schedule"))
    sl = ("sales.trial", "sales.enroll", "sales.attempt")
    add("GET", "sales/leads", sales_leads, sl)
    add("GET", "sales/leads/{id}", sales_lead_one, sl)
    add("POST", "sales/leads", sales_create_lead, "sales.trial")
    add("POST", "sales/leads/{id}/trial", sales_book_trial, "sales.trial")
    add("POST", "sales/leads/{id}/enroll", sales_enroll, "sales.enroll")
    add("POST", "sales/leads/{id}/invite", sales_invite, ("sales.trial", "sales.enroll"))
    add("POST", "students/{id}/trial-outcome", trial_outcome, ("students.status", Role.TEACHER))

    ad = "lessons.schedule"
    add("GET", "admin/enrollments/{id}", admin_enrollment, ad)
    add("POST", "admin/enrollments/{id}/schedule", admin_set_schedule, ad)
    add("GET", "admin/reschedules/{id}", admin_reschedule_info, ad)
    add("POST", "admin/reschedules/{id}/move", admin_reschedule_move, ad)
    add("POST", "admin/reschedules/{id}/reject", admin_reschedule_reject, ad)

    add("GET", "finance", finance_view, "finance.view")
    add("GET", "payroll", payroll_view, "payroll.view")
    add("POST", "payroll/{period}/{action}", payroll_action, "payroll.view")
    add("GET", "payments", payments_queue, "payments.view")
    add("POST", "payments/{id}/proof", proof_photo, "payments.view")
    add("POST", "payments/{id}/{action}", payment_action, "payments.view")

