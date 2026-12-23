"""Admin panel: botdagi boshqaruv buyruqlarining hammasi ilova/panelda ham.

Xodimlar (/invite /staff /reinvite /deactivate /shift /zoom /tz /target), o'quvchi amallari (/level /discount
/lost /result /installment /installment_request, botdan uzish), sozlamalar (/settings /set /price /fx /health),
/export, /report, darsni qo'lda boshqarish (/lesson), murojaatni yopish (/close), freeze qarori.
Qoidalar botdagi bilan bir xil — shu servislar chaqiriladi.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, fields
from datetime import timedelta
from typing import Any, Callable
from urllib.parse import quote

from aiohttp import web
from sqlalchemy import func, select

from ..domain.policy import POLICY_DESCRIPTIONS, Policy
from ..domain.pricing import money
from ..domain.timeutil import STATE_TZ, month_key, parse_shifts, utcnow, work_date
from ..models import Course, Enrollment, Freeze, JobRun, Lesson, Outbox, Role, StudentStatus, Ticket, User
from ..services import coins, crm_inbox, lessons, payments, people, perms, phones, reports, student_ops
from ..services.core import REAL_ACTOR, audit, get_policy, get_setting, notify, put_setting, set_policy_value
from ..services.tasks import close_by_ref, create_task

INVITE_ROLES = {Role.TEACHER: "O'qituvchi", Role.ADMIN: "Administrator", Role.SALES: "Sotuv menejeri",
                Role.MARKETING: "Targetolog", Role.EXPERT: "Kurs eksperti", Role.FINANCE: "Asosiy menejer (moliya)", Role.DEVELOPER: "Dasturchi", Role.OWNER: "Rahbar"}


def _err():
    from .api import ApiError

    return ApiError


def _period(raw: Any, tz: str) -> str:
    s = str(raw or "").strip()
    return s if re.fullmatch(r"\d{4}-\d{2}", s) else month_key(utcnow(), tz)


def _person_json(u: User, period: str, targets: dict[int, int]) -> dict:
    from ..services import profile as prof

    extra = {}
    if u.role != Role.STUDENT:
        sm = prof.summary(u)
        extra = {"profile": {"filled": sm["filled"], "total": sm["total"], "complete": sm["complete"]},
                 "hours": prof.hours_text((u.profile or {}).get("hours") or {}) or u.shift}
    return {**extra, "id": u.id, "name": u.full_name, "role": u.role, "role_name": people.ROLE_UZ.get(u.role, u.role),
            "shift": u.shift, "in_bot": bool(u.tg_id), "active": u.is_active, "tz": u.tz, "phone": u.phone,
            "username": u.tg_username, "zoom": u.zoom_link, "zoom_id": u.zoom_meeting_id,
            "last_seen": u.last_seen_at.isoformat(timespec="seconds") + "Z" if u.last_seen_at else None,
            "target": targets.get(u.id), "period": period}


# ================================================================ xodimlar
async def people_list(session, ctx, user, request, body):
    period = month_key(utcnow(), ctx.tz)
    q = select(User).where(User.role != Role.STUDENT)
    role = request.query.get("role", "")
    if role:
        q = q.where(User.role == role)
    rows = list(await session.scalars(q.order_by(User.is_active.desc(), User.role, User.full_name)))
    targets = {}
    for u in rows:
        if u.role == Role.SALES:
            v = await get_setting(session, f"sales_target:{u.id}:{period}")
            if v is not None:
                targets[u.id] = int(v)
    loads = await people.teacher_loads(session)
    out = []
    for u in rows:
        item = _person_json(u, period, targets)
        if u.role == Role.TEACHER:
            item["students"] = loads.get(u.id, 0)
        if user.role == Role.OWNER:  # ro'yxatda belgisi: nechta qo'shimcha ruxsat berilgan
            item["extra_perms"] = len(perms.extras(u))
        out.append(item)
    return {"people": out, "roles": [{"role": k, "name": v} for k, v in INVITE_ROLES.items()
                                     if _may_invite(user, k)],
            "can_invite": perms.can(user, "staff.invite"), "can_deactivate": perms.can(user, "staff.deactivate"),
            "can_shift": perms.can(user, "staff.shift"), "can_zoom": perms.can(user, "staff.zoom"),
            "can_target": perms.can(user, "staff.target"), "can_perms": user.role == Role.OWNER}


def _may_invite(user: User, role: str) -> bool:
    """Rahbar va dasturchini — faqat rahbar; ruxsat qo'shib berilgan xodim moliya menejerini ham qo'sha olmaydi."""
    if user.role == Role.OWNER:
        return True
    return role not in (Role.OWNER, Role.DEVELOPER) and not (role == Role.FINANCE and perms.granted(user, "staff.invite"))


async def people_invite(session, ctx, user, request, body):
    ApiError = _err()
    role = str(body.get("role", ""))
    if role not in INVITE_ROLES or role == Role.STUDENT:
        raise ApiError(400, "Rol noto'g'ri")
    if not _may_invite(user, role):
        raise ApiError(403, "Faqat rahbar")
    name = str(body.get("name", "")).strip()
    if len(name) < 2:
        raise ApiError(400, "FIO kiriting")
    shift = str(body.get("shift") or "").strip() or None
    if shift:
        try:
            parse_shifts(shift)
        except (ValueError, IndexError):
            raise ApiError(400, "Smena formati: 16:00-23:00 (bir nechta: 16:00-23:00,04:00-10:00)") from None
    extra = {}
    if role == Role.TEACHER and body.get("zoom"):
        extra["zoom_link"] = str(body["zoom"]).strip()[:300]
        mid = re.search(r"/j/(\d+)", extra["zoom_link"])
        extra["zoom_meeting_id"] = mid.group(1) if mid else None
    person, inv = await people.create_person(session, role, name, user, shift=shift, tz=ctx.tz,
                                             phone=str(body.get("phone") or "").strip()[:40] or None, **extra)
    return {"id": person.id, "invite": people.invite_link(ctx, inv), "name": person.full_name}


# ---------------------------------------------------------------- bitta odam bilan amallar
Action = Callable[..., Any]


async def _a_reinvite(session, ctx, user, p: User, body):
    if p.role == Role.STUDENT:
        _own_lead(user, p)
        if not people.student_can_join(p):
            raise ValueError(people.JOIN_RULE + " — avval «Rozi bo'ldi» ni belgilang")
    p.tg_id = None  # eski akkaunt (yo'qolgan telefon) bog'lanishi bekor
    inv = await people.new_invite(session, p, user)
    await audit(session, user, "user.reinvite", "user", p.id)
    return {"invite": people.invite_link(ctx, inv), "message": "Yangi havola tayyor — eski Telegram akkaunt uzildi"}


async def _a_unlink(session, ctx, user, p: User, body):
    if not p.tg_id:
        raise ValueError("Bu odam botga ulanmagan")
    p.tg_id = None
    await audit(session, user, "user.unlink", "user", p.id)
    return {"message": "Botdan uzildi. Qayta ulash uchun — «Yangi havola»"}


async def _a_deactivate(session, ctx, user, p: User, body):
    actor = REAL_ACTOR.get() or user
    if p.id == actor.id:
        raise ValueError("O'zingizni o'chirib bo'lmaydi")
    if p.role == Role.OWNER:
        # Rahbarni almashtirish: faqat boshqa rahbar, .env dan olib tashlangandan keyin, kamida bitta rahbar qoladi
        if actor.role != Role.OWNER:
            raise PermissionError("Rahbarni faqat boshqa rahbar o'chira oladi")
        if p.tg_id and p.tg_id in ctx.config.owner_tg_ids:
            raise ValueError(f"Avval serverdagi .env faylida OWNER_TG_IDS qatoridan {p.full_name} ning ID sini olib tashlang "
                             "va bash deploy/update.sh ni ishga tushiring — aks holda botga yozishi bilan yana Rahbar bo'ladi")
        others = await session.scalar(select(func.count(User.id)).where(
            User.role == Role.OWNER, User.is_active.is_(True), User.tg_id.is_not(None), User.id != p.id))
        if not others:
            raise ValueError("Bu yagona rahbar — avval yangi rahbarni qo'shing (OWNER_TG_IDS) va u botga /start yozsin")
        p.is_active = False
        await audit(session, actor, "user.deactivate_owner", "user", p.id)
        return {"message": f"⛔️ {p.full_name} rahbarlikdan olindi (panel va botga kira olmaydi)"}
    if p.role == Role.STUDENT:
        r = await people.set_student_active(session, user, p, False)
        extra = f" Kelgusi {r['lessons']} ta darsi bekor qilindi." if r["lessons"] else ""
        return {"message": f"⛔️ {p.full_name} o'chirildi — botdan uzildi, ro'yxatlardan chiqdi, faqat «O'chirilganlar» da "
                           f"turadi.{extra}"}
    p.is_active = False
    await audit(session, user, "user.deactivate", "user", p.id)
    warn = ""
    if p.role == Role.TEACHER:
        n = (await people.teacher_loads(session)).get(p.id, 0)
        warn = f" Diqqat: unda {n} ta o'quvchi bor — ularni boshqa o'qituvchiga biriktiring." if n else ""
    return {"message": f"⛔️ {p.full_name} o'chirildi (botga kira olmaydi).{warn}"}


async def _a_activate(session, ctx, user, p: User, body):
    if p.role == Role.STUDENT:
        r = await people.set_student_active(session, user, p, True)
        extra = f" {r['lessons']} ta kelgusi darsi qaytdi." if r["lessons"] else ""
        return {"message": f"✅ {p.full_name} qayta faol.{extra} Botga kirishi uchun «Yangi havola» bering."}
    p.is_active = True
    await audit(session, user, "user.activate", "user", p.id)
    return {"message": f"✅ {p.full_name} qayta faol"}


async def _a_shift(session, ctx, user, p: User, body):
    raw = str(body.get("value") or "").strip()
    if raw.lower() in ("", "any", "-"):
        p.shift = None
    else:
        parse_shifts(raw)
        p.shift = raw
    await audit(session, user, "user.shift", "user", p.id, {"shift": p.shift})
    return {"message": f"Smena: {p.shift or '24/7'}"}


async def _a_maxday(session, ctx, user, p: User, body):
    if p.role != Role.TEACHER:
        raise ValueError("Faqat o'qituvchi uchun")
    raw = str(body.get("value") or "").strip()
    v = int(raw) if raw else 0
    if not 0 <= v <= 20:
        raise ValueError("0–20 oralig'ida (0 — umumiy qoida)")
    p.max_lessons_day = v or None
    await audit(session, user, "user.max_lessons_day", "user", p.id, {"value": v})
    return {"message": f"Kunlik maksimum: {v or 'umumiy qoida'}"}


async def _a_zoom(session, ctx, user, p: User, body):
    if p.role != Role.TEACHER:
        raise ValueError("Zoom faqat o'qituvchi uchun")
    link = str(body.get("link") or "").strip()
    if link and not link.startswith("http"):
        raise ValueError("Havola https:// bilan boshlanishi kerak")
    p.zoom_link = link[:300] or None
    mid = str(body.get("meeting_id") or "").replace(" ", "") or (re.search(r"/j/(\d+)", link) or [None, None])[1]
    p.zoom_meeting_id = mid or None
    await audit(session, user, "user.zoom", "user", p.id)
    return {"message": f"Zoom saqlandi (meeting id: {p.zoom_meeting_id or '-'})"}


async def _a_tz(session, ctx, user, p: User, body):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    tz = str(body.get("value") or "").strip()
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Noto'g'ri vaqt zonasi (masalan America/Chicago)") from None
    p.tz = tz
    for enr in await session.scalars(select(Enrollment).where(Enrollment.student_id == p.id, Enrollment.status != "ended")):
        enr.tz = tz
    await audit(session, user, "user.tz", "user", p.id, {"tz": tz})
    return {"message": f"Zona: {tz}. Jadval bo'lsa — uni qayta saqlang"}


async def _a_target(session, ctx, user, p: User, body):
    if p.role != Role.SALES:
        raise ValueError("Maqsad faqat sotuv menejeri uchun")
    period = _period(body.get("period"), ctx.tz)
    amount = round(float(body.get("value") or 0) * 100)
    await put_setting(session, f"sales_target:{p.id}:{period}", amount, user)
    return {"message": f"Maqsad {period}: {amount / 100:g} coin"}


async def _a_level(session, ctx, user, p: User, body):
    _student(p)
    if user.role == Role.TEACHER and not perms.can(user, "students.view") and not await session.scalar(select(Lesson.id).where(
            Lesson.teacher_id == user.id, Lesson.student_id == p.id).limit(1)):
        raise PermissionError("Bu sizning o'quvchingiz emas")
    p.level = str(body.get("value") or "").strip()[:32] or None
    return {"message": f"Daraja: {p.level or '-'}"}


async def _a_discount(session, ctx, user, p: User, body):
    _student(p)
    p.personal_discount_pct = max(0, min(int(body.get("value") or 0), (await get_policy(session)).max_discount_pct))
    await audit(session, user, "student.discount", "user", p.id, {"pct": p.personal_discount_pct})
    return {"message": f"Shaxsiy chegirma {p.personal_discount_pct}% (boshqa chegirmalar bilan qo'shilmaydi)"}


async def _a_lost(session, ctx, user, p: User, body):

    from ..services.sales import close_lead

    _student(p)
    _own_lead(user, p)
    await close_lead(session, ctx, user, p, str(body.get("reason") or ""))  # sabab + aloqa urinishi majburiy
    return {"message": "Yo'qotilgan deb belgilandi"}


async def _a_restore(session, ctx, user, p: User, body):
    from ..services.core import set_student_status

    _student(p)
    if p.status != StudentStatus.LOST:
        raise ValueError("O'quvchi yo'qotilganlar ro'yxatida emas")
    await set_student_status(session, p, StudentStatus.LEAD)
    await audit(session, user, "student.restore", "user", p.id)
    return {"message": "Lidlar ro'yxatiga qaytarildi"}


async def _a_result(session, ctx, user, p: User, body):
    _student(p)
    enr = await payments.current_enrollment(session, p.id)
    tid = int(body.get("teacher_id") or (enr.teacher_id if enr else 0) or 0)
    tch = await session.get(User, tid) if tid else None
    if tch is None or tch.role != Role.TEACHER:
        raise ValueError("O'qituvchi topilmadi")
    policy = await get_policy(session)
    e = await coins.add_coin(session, ctx, tch, policy.result_bonus_cents, "result", f"result:{p.id}",
                             status="confirmed", note=str(body.get("note") or "")[:200] or None)
    if not e:
        raise ValueError("Bu o'quvchi uchun natija bonusi allaqachon yozilgan")
    return {"message": f"Natija bonusi: {tch.full_name} +{money(policy.result_bonus_cents)}"}


async def _a_installment(session, ctx, user, p: User, body):
    _student(p)
    enr = await payments.current_enrollment(session, p.id)
    if enr is None:
        raise ValueError("Avval «To'lovga o'tkazish» bilan yozilish yarating")
    method = str(body.get("method") or "zelle")
    p1, p2 = await payments.create_installments(
        session, ctx, p, enr, int(body.get("months") or 1), round(float(body.get("first_usd") or 0) * 100), method, user,
        close_days=int(body["close_days"]) if body.get("close_days") else None)
    link = f"\nStripe: {p1.stripe_url}" if p1.stripe_url else ""
    await notify(session, p, f"💳 1/2: {money(p1.amount_cents)} · 2/2: {money(p2.amount_cents)} "
                             f"({p2.installment_due:%d.%m} gacha){link}")
    return {"message": f"Bo'lib to'lash: {money(p1.amount_cents)} ({p1.lessons} dars) + {money(p2.amount_cents)} "
                       f"({p2.lessons} dars), qoldiq {p2.installment_due:%d.%m} gacha"}


async def _a_installment_request(session, ctx, user, p: User, body):
    _student(p)
    await create_task(session, ctx, title=f"Bo'lib to'lash so'rovi: {p.full_name}",
                      body=f"So'radi: {user.full_name}. {str(body.get('note') or '')[:300]}",
                      group="B", kind="installment_request", assignee_role=Role.OWNER, student_id=p.id, created_by=user)
    return {"message": "Rahbarga so'rov yuborildi"}


LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


async def _a_edit(session, ctx, user, p: User, body):
    if p.role == Role.STUDENT:
        _own_lead(user, p)
    changed = {}
    was = (p.full_name, p.phone, p.tg_username)
    phone = str(body.get("phone") or "").strip()
    if phone and phones.tail(phone) and phones.tail(phone) != phones.tail(p.phone):
        twin = await _phone_twin(session, p, phone)
        if twin is not None:
            raise ValueError(f"Bu telefon bazada bor: {twin.full_name} (#{twin.id})")
    for key, limit in (("full_name", 200), ("phone", 40), ("goal", 200), ("profession", 120), ("note", 1000)):
        if key == "note" and p.role != Role.STUDENT:
            continue
        if key in body and body[key] is not None:
            val = str(body[key]).strip()[:limit]
            if key == "full_name" and len(val) < 2:
                raise ValueError("FIO juda qisqa")
            setattr(p, key, val or None if key != "full_name" else val)
            changed[key] = val
    if p.role == Role.STUDENT:
        if body.get("level") in LEVELS:
            p.level = changed["level"] = body["level"]
        elif body.get("level") == "" and p.level:
            p.level = changed["level"] = None
        if "state" in body and body["state"] is not None:
            state = str(body["state"]).strip().upper()
            if state and state not in STATE_TZ:
                raise ValueError(f"Shtat noto'g'ri: {state}")
            if state != (p.state or ""):
                p.state = changed["state"] = state or None
        if "source" in body and body["source"] is not None:
            p.source = changed["source"] = str(body["source"]).strip()[:40] or None
        if body.get("referred_by_id"):
            ref = await session.get(User, int(body["referred_by_id"]))
            if ref is None or ref.role != Role.STUDENT or ref.id == p.id:
                raise ValueError("Tavsiya qilgan o'quvchi topilmadi")
            p.referred_by_id = changed["referred_by_id"] = ref.id
    if body.get("course_id") and p.role == Role.STUDENT:
        course = await session.get(Course, int(body["course_id"]))
        if course is None:
            raise ValueError("Kurs topilmadi")
        if perms.can(user, "students.course") and course.id != p.course_id:  # o'qiyotgan bo'lsa — joriy yozilishi ham (keyingi to'lov shu narxda)
            enr = await payments.current_enrollment(session, p.id)
            if enr is not None:
                enr.course_id = course.id
        p.course_id = course.id
        changed["course_id"] = course.id
    if body.get("lang") in ("uz", "ru", "en"):
        p.lang = changed["lang"] = body["lang"]
    if "username" in body and body["username"] is not None and not p.tg_id:  # botga ulangan bo'lsa — Telegram'dan o'zi olinadi
        p.tg_username = changed["username"] = str(body["username"]).strip().removeprefix("https://t.me/").lstrip("@")[:64] or None
    msg = "Saqlandi"
    if perms.can(user, "students.course" if p.role == Role.STUDENT else "staff.zoom") and body.get("tz") and str(body["tz"]).strip() != p.tz:
        msg = "Saqlandi. " + (await _a_tz(session, ctx, user, p, {"value": body["tz"]}))["message"]
    if was != (p.full_name, p.phone, p.tg_username):
        await crm_inbox.sync_person(session, p, *was)
    await audit(session, user, "user.edit", "user", p.id, changed)
    return {"message": msg}


async def _phone_twin(session, p: User, phone: str) -> User | None:
    """Shu raqam boshqa faol odamda (o'quvchi — o'quvchilar, xodim — xodimlar orasida)."""
    t = phones.tail(phone)
    same = User.role == Role.STUDENT if p.role == Role.STUDENT else User.role != Role.STUDENT
    for u in await session.scalars(select(User).where(User.id != p.id, User.is_active.is_(True), User.phone.is_not(None), same)):
        if phones.tail(u.phone) == t:
            return u
    return None


async def _a_agree(session, ctx, user, p: User, body):
    _student(p)
    _own_lead(user, p)
    link = await people.trial_outcome(session, ctx, p, bool(body.get("agreed", True)), user)
    return {"message": "Belgilandi", "invite": link}


def _student(p: User) -> None:
    if p.role != Role.STUDENT:
        raise ValueError("Bu amal faqat o'quvchi uchun")


def _own_lead(user: User, p: User) -> None:
    if perms.own_leads(user) and p.sales_id not in (None, user.id):
        raise PermissionError("Bu o'quvchi boshqa menejerga tegishli")


@dataclass(frozen=True)
class Act:
    """Odam ustidagi amal: qaysi ruxsat kerak — o'quvchi, o'qituvchi va boshqa xodim uchun alohida (None — bu amal yo'q)."""
    fn: Action
    student: str | None = None
    teacher: str | None = None
    staff: str | None = None
    control: bool = False  # hisobni boshqaradi (kirish, o'chirish) — perms.can_control cheklovi bilan


ACTIONS: dict[str, Act] = {
    "reinvite": Act(_a_reinvite, "students.invite", "teachers.invite", "staff.access", True),
    "unlink": Act(_a_unlink, "students.unlink", "teachers.unlink", "staff.access", True),
    "deactivate": Act(_a_deactivate, "students.deactivate", "staff.deactivate", "staff.deactivate", True),
    "activate": Act(_a_activate, "students.deactivate", "staff.deactivate", "staff.deactivate", True),
    "shift": Act(_a_shift, None, "staff.shift", "staff.shift"),
    "maxday": Act(_a_maxday, None, "staff.maxday"),
    "zoom": Act(_a_zoom, None, "staff.zoom", "staff.zoom"),
    "tz": Act(_a_tz, "students.course", "staff.zoom", "staff.zoom"),
    "target": Act(_a_target, None, "staff.target", "staff.target"),
    "level": Act(_a_level, "students.level"),
    "discount": Act(_a_discount, "students.discount"),
    "lost": Act(_a_lost, "students.status"),
    "restore": Act(_a_restore, "students.status"),
    "result": Act(_a_result, "students.result"),
    "installment": Act(_a_installment, "students.installment"),
    "installment_request": Act(_a_installment_request, "students.installment_request"),
    "edit": Act(_a_edit, "students.edit", "teachers.edit", "staff.edit", True),
    "agree": Act(_a_agree, "students.status"),
}


def allowed_actions(user: User, p: User) -> list[str]:
    out = []
    for name, act in ACTIONS.items():
        key = act.student if p.role == Role.STUDENT else act.teacher if p.role == Role.TEACHER else act.staff
        if key is None or not (perms.can_control(user, p, key) if act.control and p.role != Role.STUDENT else perms.can(user, key)):
            continue
        if p.role == Role.OWNER and (name == "unlink" or p.id == user.id):
            continue  # rahbar .env orqali qo'shiladi; boshqa rahbarni o'chirish/qaytarish — faqat rahbar
        if name == "installment_request" and perms.can(user, "students.installment"):
            continue  # o'zi ruxsat bera oladi — so'rov kerak emas
        out.append(name)
    return out


async def person_action(session, ctx, user, request, body):
    ApiError = _err()
    from .api import _int

    p = await session.get(User, _int(request.match_info["id"], "id"))
    name = request.match_info["action"]
    if p is None:
        raise ApiError(404, "Topilmadi")
    if name not in ACTIONS:
        raise ApiError(404, "Amal topilmadi")
    if name not in allowed_actions(user, p):
        raise ApiError(403, "Bu amalga ruxsat yo'q")
    try:
        result = await ACTIONS[name].fn(session, ctx, user, p, body)
    except PermissionError as e:
        raise ApiError(403, str(e)) from None
    except (ValueError, IndexError, TypeError) as e:
        raise ApiError(400, str(e) or "Qiymat noto'g'ri") from None
    return {"ok": True, **(result or {})}


def _sees(user: User, p: User) -> bool:
    """O'qituvchi avvalgidek; boshqalar — o'quvchi va xodimlar bo'limiga ruxsatiga qarab."""
    return user.role == Role.TEACHER or p.id == user.id or perms.can(user, "students.view" if p.role == Role.STUDENT else "staff.view")


async def person_detail(session, ctx, user, request, body):
    ApiError = _err()
    from .api import _int

    p = await session.get(User, _int(request.match_info["id"], "id"))
    if p is None:
        raise ApiError(404, "Topilmadi")
    if p.role == Role.STUDENT and perms.own_leads(user) and p.sales_id not in (None, user.id):
        raise ApiError(404, "Topilmadi")
    if not _sees(user, p):
        raise ApiError(403, "Ruxsat yo'q", "forbidden")
    period = month_key(utcnow(), ctx.tz)
    target = await get_setting(session, f"sales_target:{p.id}:{period}") if p.role == Role.SALES else None
    out = _person_json(p, period, {p.id: int(target)} if target is not None else {})
    out.update({"actions": allowed_actions(user, p), "status": p.status, "level": p.level,
                "state": p.state, "lang": p.lang, "discount": p.personal_discount_pct, "lost_reason": p.lost_reason, "goal": p.goal,
                "profession": p.profession, "course_id": p.course_id, "can_join": people.student_can_join(p),
                "source": p.source, "legacy_lessons": p.legacy_lessons or 0, "max_lessons_day": p.max_lessons_day,
                "note": p.note if p.role == Role.STUDENT else None})
    if "edit" in out["actions"]:  # tahrirlash formasi uchun ro'yxatlar
        courses = await session.scalars(select(Course).where((Course.active.is_(True)) | (Course.id == p.course_id)).order_by(Course.id))
        out["form"] = {"courses": [{"id": c.id, "name": c.name} for c in courses], "states": STATE_TZ, "levels": list(LEVELS),
                       "sources": list((await get_policy(session)).lead_sources or []), "full": perms.can(user, "students.course")}
    if p.role == Role.TEACHER:
        from ..services.ops import availability_of

        out["availability"] = await availability_of(session, p.id)
    if user.role == Role.OWNER and p.role in perms.GRANTABLE:
        out["extra_perms"] = len(perms.extras(p))
    if p.role == Role.STUDENT and not perms.can(user, "students.contacts"):
        out["phone"] = out["username"] = None
    return out


# ---------------------------------------------------------------- qo'shimcha ruxsatlar (faqat Rahbar)
async def perms_get(session, ctx, user, request, body):
    """Xodimga berish mumkin bo'lgan hamma ruxsatlar: rolida bori (base) va qo'shib berilgani (on)."""
    p = await _staff_person(session, request)
    return {"person": {"id": p.id, "name": p.full_name, "role": p.role, "role_name": people.ROLE_UZ.get(p.role, p.role),
                       "active": p.is_active}, **perms.view(p)}


async def perms_set(session, ctx, user, request, body):
    ApiError = _err()
    p = await _staff_person(session, request)
    keys = body.get("keys")
    if not isinstance(keys, list):
        raise ApiError(400, "keys — ro'yxat")
    res = await perms.set_extras(session, user, p, keys)
    return {"ok": True, **res}


async def _staff_person(session, request) -> User:
    ApiError = _err()
    from .api import _int

    p = await session.get(User, _int(request.match_info["id"], "id"))
    if p is None or p.role not in perms.GRANTABLE:
        raise ApiError(404, "Xodim topilmadi")
    return p


# ================================================================ sozlamalar
async def settings_view(session, ctx, user, request, body):
    policy = (await get_policy(session)).to_dict()
    defaults = Policy()
    items = []
    for f in fields(Policy):
        default = getattr(defaults, f.name)
        kind = "bool" if isinstance(default, bool) else "number" if isinstance(default, (int, float)) else \
            "text" if isinstance(default, str) else "json"
        items.append({"key": f.name, "value": policy.get(f.name), "type": kind, "default": default,
                      "desc": POLICY_DESCRIPTIONS.get(f.name), "changed": policy.get(f.name) != default})
    courses = [{"id": c.id, "code": c.code, "name": c.name, "price": c.price_cents, "active": c.active}
               for c in await session.scalars(select(Course).order_by(Course.id))]
    fx = await get_setting(session, "fx_usd_uzs") or {}
    out = {"policy": items, "courses": courses, "fx": fx, "can_edit": perms.can(user, "settings.policy"),
           "can_price": perms.can(user, "settings.price"), "can_courses": perms.can(user, "settings.courses"),
           "can_fx": perms.can(user, "settings.fx")}
    if perms.can(user, "settings.health"):
        out["health"] = await _health(session, ctx)
    return out


async def _health(session, ctx) -> dict:
    backlog = await session.scalar(select(func.count(Outbox.id)).where(Outbox.sent_at.is_(None),
                                                                       Outbox.send_after <= utcnow()))
    failed = await session.scalar(select(func.count(Outbox.id)).where(Outbox.last_error.is_not(None)))
    jobs = list(await session.scalars(select(JobRun).order_by(JobRun.id.desc()).limit(8)))
    flags = {"Stripe": ctx.config.stripe_enabled, "Zoom": ctx.config.zoom_enabled, "AI": ctx.config.ai_enabled,
             "Heartbeat": bool(ctx.config.healthcheck_url), "Ish guruhi": bool(ctx.config.work_group_chat_id),
             "Ogohlantirish guruhi": bool(ctx.config.alerts_chat_id), "Yordam guruhi": bool(ctx.config.support_chat_id)}
    from ..services import storage

    return {"backlog": backlog or 0, "failed": failed or 0, "flags": flags, "storage": await storage.status(session, ctx),
            "jobs": [{"name": j.name, "key": j.key, "at": j.ran_at.isoformat(timespec="seconds") + "Z"} for j in jobs]}


async def settings_policy(session, ctx, user, request, body):
    ApiError = _err()
    key = str(body.get("key", ""))
    names = {f.name for f in fields(Policy)}
    if key not in names:
        raise ApiError(400, "Kalit noto'g'ri")
    default = getattr(Policy(), key)
    value = body.get("value")
    if isinstance(default, str):
        value = "" if value is None else str(value)
    elif isinstance(value, str) and not isinstance(default, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            raise ApiError(400, "Qiymat noto'g'ri (raqam, [ro'yxat] yoki {lug'at})") from None
    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise ApiError(400, "Ha/yo'q bo'lishi kerak")
    elif type(default) is not type(value) and not (isinstance(default, (int, float)) and isinstance(value, (int, float))
                                                    and not isinstance(value, bool)):
        raise ApiError(400, f"Tur mos emas: {type(default).__name__} kutilgan")
    if isinstance(default, int) and isinstance(value, float) and value.is_integer():
        value = int(value)
    await set_policy_value(session, key, value, user)
    return {"ok": True, "key": key, "value": value}


async def settings_price(session, ctx, user, request, body):
    ApiError = _err()
    from .api import _int

    c = await session.get(Course, _int(body.get("course_id"), "course_id"))
    if c is None:
        raise ApiError(404, "Kurs topilmadi")
    try:
        cents = round(float(body.get("usd")) * 100)
    except (TypeError, ValueError):
        raise ApiError(400, "Narx noto'g'ri") from None
    if cents <= 0:
        raise ApiError(400, "Narx 0 dan katta bo'lsin")
    old, c.price_cents = c.price_cents, cents
    if "active" in body:
        c.active = bool(body["active"])
    await audit(session, user, "course.price", "course", c.id, {"old": old, "new": cents})
    return {"ok": True, "price": cents}


async def settings_fx(session, ctx, user, request, body):
    ApiError = _err()
    try:
        rate = float(str(body.get("rate")).replace(",", ".").replace(" ", ""))
    except ValueError:
        raise ApiError(400, "Kurs noto'g'ri") from None
    if rate <= 0:
        raise ApiError(400, "Kurs noto'g'ri")
    await put_setting(session, "fx_usd_uzs", {"rate": rate, "date": f"{utcnow():%d.%m.%Y}", "source": "manual"}, user)
    await audit(session, user, "fx.set", "settings", None, {"rate": rate})
    return {"ok": True, "rate": rate}


# ================================================================ eksport va hisobot
async def export_file(session, ctx, user, request, body):
    period = _period(request.query.get("period"), ctx.tz)
    data = await reports.export_xlsx(session, ctx, period, finance=perms.can(user, "finance.view"))
    return web.Response(body=data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(f'lisan_{period}.xlsx')}",
                                 "Cache-Control": "private, no-store"})


async def export_send(session, ctx, user, request, body):
    """Telegram ichida: Excel faylni bot chatiga yuboradi."""
    from aiogram.types import BufferedInputFile

    ApiError = _err()
    me = REAL_ACTOR.get() or user
    if not me.tg_id or ctx.bot is None:
        raise ApiError(400, "Bot chatiga yuborib bo'lmadi")
    period = _period(body.get("period"), ctx.tz)
    data = await reports.export_xlsx(session, ctx, period, finance=perms.can(user, "finance.view"))
    await ctx.bot.send_document(me.tg_id, BufferedInputFile(data, filename=f"lisan_{period}.xlsx"),
                                caption=f"📤 {period} (Google Sheets ga import qilish mumkin)")
    return {"ok": True}


async def report_view(session, ctx, user, request, body):
    policy = await get_policy(session)
    wd = work_date(utcnow(), ctx.tz, int(policy.report_time.split(":")[0]))
    return {"html": await reports.daily_report(session, ctx, wd), "date": str(wd)}


# ================================================================ dars (administrator qo'lda)
async def lesson_admin(session, ctx, user, request, body):
    ApiError = _err()
    from .api import _int

    les = await session.get(Lesson, _int(request.match_info["id"], "id"))
    if les is None:
        raise ApiError(404, "Dars topilmadi")
    a = request.match_info["action"]
    if not perms.can(user, "lessons.verify" if a == "verify" else "lessons.manage"):
        raise ApiError(403, "Ruxsat yo'q", "forbidden")
    now = utcnow()
    if a == "start":
        res = await lessons.start_lesson(session, ctx, les, now)
    elif a == "finish":
        res = await lessons.finish_lesson(session, ctx, les, now)
    elif a == "student_noshow":
        res = await lessons.report_student_no_show(session, ctx, les, max(now, les.starts_at + timedelta(minutes=60)))
    elif a == "cancel":
        if les.status not in ("scheduled", "in_progress"):
            raise ApiError(400, "Holat mos emas")
        les.status, les.note, res = "cancelled", f"administrator bekor qildi ({user.full_name})", "ok"
        await close_by_ref(session, lessons.lesson_ref(les), user, "bekor qilindi")
    elif a == "teacher_noshow":
        res = await lessons.confirm_teacher_no_show(session, ctx, les, user, now)
    elif a == "verify":
        await lessons.recording_confirmed(session, ctx, les, None, user)
        res = "ok"
    else:
        raise ApiError(404, "Amal topilmadi")
    if res != "ok":
        raise ApiError(400, {"too_early": "Hali erta", "bad_status": "Dars holati mos emas"}.get(res, str(res)))
    await audit(session, user, f"lesson.admin.{a}.webapp", "lesson", les.id)
    return {"ok": True, "status": les.status}


# ================================================================ murojaat va freeze
async def ticket_close(session, ctx, user, request, body):
    ApiError = _err()
    from .api import _int

    ticket = await session.get(Ticket, _int(request.match_info["id"], "id"))
    if ticket is None:
        raise ApiError(404, "Murojaat topilmadi")
    await student_ops.close_ticket(session, ticket, user)
    return {"ok": True}


async def freeze_decide(session, ctx, user, request, body):
    ApiError = _err()
    from .api import _int

    fz = await session.get(Freeze, _int(request.match_info["id"], "id"))
    if fz is None or fz.status != "requested":
        raise ApiError(400, "Allaqachon hal qilingan")
    await student_ops.decide_freeze(session, ctx, fz, user, request.match_info["decision"] == "ok")
    return {"ok": True}


def register(add) -> None:
    acts = tuple({k for a in ACTIONS.values() for k in (a.student, a.teacher, a.staff) if k})  # qaysi biri kerak — allowed_actions
    add("GET", "people", people_list, "staff.view")
    add("POST", "people", people_invite, "staff.invite")
    add("GET", "people/{id}", person_detail, (Role.TEACHER, "staff.view", "students.view"))
    add("GET", "people/{id}/perms", perms_get, (Role.OWNER,))
    add("POST", "people/{id}/perms", perms_set, (Role.OWNER,))
    add("POST", "people/{id}/{action}", person_action, (Role.TEACHER, "staff.view", *acts))
    add("GET", "settings", settings_view, "settings.view")
    add("POST", "settings/policy", settings_policy, "settings.policy")
    add("POST", "settings/price", settings_price, "settings.price")
    add("POST", "settings/fx", settings_fx, "settings.fx")
    # Bazani yuklab olish — faqat Axmadali (va u alohida ruxsat bergan xodim)
    add("GET", "export", export_file, "export")
    add("POST", "export/send", export_send, "export")
    add("GET", "report", report_view, "report.view")
    add("POST", "admin/lessons/{id}/{action}", lesson_admin, ("lessons.manage", "lessons.verify"))
    add("POST", "tickets/{id}/close", ticket_close, "tickets.answer")
    add("POST", "admin/freezes/{id}/{decision}", freeze_decide, "students.freeze")

