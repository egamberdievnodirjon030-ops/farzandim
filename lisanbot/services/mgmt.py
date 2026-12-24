"""Axmadali (strateg) va Umida (asosiy menejer) vazifalari.

- xabar matnlarini tahrirlash: Umida yozadi — Axmadali tasdiqlaydi; narx va chegirma matnlari — faqat Axmadali;
- shikoyatlar — faqat Axmadali va Umida ko'radi;
- LTV (tushum va foyda bo'yicha; kurs, manba, sotuv menejeri, o'qituvchi kesimida), reklama hisoboti (CAC, ROAS);
- barcha yozishmalar jurnali (ko'rish jurnalga yoziladi);
- yangi kurs qo'shish (yopiq ro'yxat — faqat Axmadali).
"""
from __future__ import annotations

import string
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import i18n
from ..domain import pricing
from ..domain.timeutil import fmt_local, utcnow
from ..models import (
    AdSpend, Complaint, Course, Enrollment, Lesson, Payment, Recording, RelayMessage, Role, RoomChat, Ticket, TextOverride,
    User,
)
from ..textutil import esc
from .core import Ctx, audit, get_policy, notify_roles
from .perms import can
from .reports import counted, period_bounds

PRICE_PREFIXES = ("pay_", "disc_")  # narx va chegirma matnlari — faqat Axmadali


# ================================================================ xabar matnlari
def is_price_key(key: str) -> bool:
    return key.startswith(PRICE_PREFIXES)


def _fields(text: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


async def load_overrides(session: AsyncSession) -> int:
    rows = await session.scalars(select(TextOverride).where(TextOverride.status == "active"))
    i18n.OVERRIDES.clear()
    for r in rows:
        i18n.OVERRIDES[(r.key, r.lang)] = r.text
    return len(i18n.OVERRIDES)


async def texts_list(session: AsyncSession, user: User) -> list[dict]:
    rows = list(await session.scalars(select(TextOverride).where(TextOverride.status.in_(("active", "pending")))))
    by = {(r.key, r.lang, r.status): r for r in rows}
    out = []
    for key, langs in i18n.T.items():
        for lang in ("uz", "ru", "en"):
            if lang not in langs:
                continue
            act, pend = by.get((key, lang, "active")), by.get((key, lang, "pending"))
            out.append({"key": key, "lang": lang, "default": langs[lang], "active": act.text if act else None,
                        "pending": pend.text if pend else None, "pending_id": pend.id if pend else None,
                        "price": is_price_key(key), "locked": i18n.is_locked(key),
                        "can_edit": not i18n.is_locked(key) and (can(user, "texts.approve") or
                                                                 (can(user, "texts.edit") and not is_price_key(key)))})
    return out


async def text_save(session: AsyncSession, ctx: Ctx, actor: User, key: str, lang: str, text: str | None) -> str:
    """Matnni o'zgartirish. Axmadali — darhol kuchga kiradi; Umida — Axmadali tasdiqlashini kutadi.
    ``text`` bo'sh — asl (standart) matnga qaytarish."""
    if key not in i18n.T or lang not in i18n.T[key]:
        raise ValueError("Matn topilmadi")
    if i18n.is_locked(key):
        raise ValueError("Tugma matnini o'zgartirib bo'lmaydi (bot tugmani shu matn bo'yicha taniydi)")
    if not can(actor, "texts.edit"):
        raise PermissionError("Ruxsat yo'q")
    direct = can(actor, "texts.approve")  # tasdiqlovchining o'zi yozsa — darhol kuchga kiradi
    if not direct and is_price_key(key):
        raise PermissionError("Narx va chegirma matnlarini faqat Axmadali o'zgartiradi")
    text = (text or "").strip()
    default = i18n.T[key][lang]
    if text:
        extra = _fields(text) - _fields(default)
        if extra:
            raise ValueError("Noma'lum o'rinbosar: " + ", ".join("{" + x + "}" for x in sorted(extra)))
        try:
            text.format(**{f: "x" for f in _fields(default)})
        except (KeyError, ValueError, IndexError):
            raise ValueError("Matnda {…} belgilarida xato bor") from None
        if len(text) > 4000:
            raise ValueError("Matn juda uzun")
    for old in await session.scalars(select(TextOverride).where(TextOverride.key == key, TextOverride.lang == lang,
                                                                TextOverride.status == "pending")):
        old.status = "old"
    if direct:
        for old in await session.scalars(select(TextOverride).where(TextOverride.key == key, TextOverride.lang == lang,
                                                                    TextOverride.status == "active")):
            old.status = "old"
        if text and text != default:
            session.add(TextOverride(key=key, lang=lang, text=text, status="active", edited_by_id=actor.id,
                                     approved_by_id=actor.id, updated_at=utcnow()))
        status = "active"
    else:
        if not text:
            text = default  # standart matnga qaytarishni ham Axmadali tasdiqlaydi
        session.add(TextOverride(key=key, lang=lang, text=text, status="pending", edited_by_id=actor.id,
                                 updated_at=utcnow()))
        await notify_roles(session, [Role.OWNER], f"📝 {esc(actor.full_name)} «{esc(key)}» ({lang}) matnini o'zgartirdi — ilovada "
                                                  f"«Matnlar» bo'limida tasdiqlang.", dedup=f"textpend:{key}:{lang}:{utcnow():%Y%m%d%H%M}")
        status = "pending"
    await session.flush()
    await audit(session, actor, "text.save", "text", None, {"key": key, "lang": lang, "status": status})
    if status == "active":
        await load_overrides(session)
    return status


async def text_decide(session: AsyncSession, actor: User, override_id: int, approve: bool) -> None:
    if not can(actor, "texts.approve"):
        raise PermissionError("Matnlarni Axmadali tasdiqlaydi")
    row = await session.get(TextOverride, override_id)
    if row is None or row.status != "pending":
        raise ValueError("Tasdiqlanadigan matn yo'q")
    if approve:
        for old in await session.scalars(select(TextOverride).where(TextOverride.key == row.key, TextOverride.lang == row.lang,
                                                                    TextOverride.status == "active")):
            old.status = "old"
        row.status = "active" if row.text != i18n.T[row.key][row.lang] else "old"
        row.approved_by_id = actor.id
    else:
        row.status = "rejected"
    row.updated_at = utcnow()
    await session.flush()
    await audit(session, actor, "text." + ("approve" if approve else "reject"), "text", row.id, {"key": row.key})
    await load_overrides(session)


# ================================================================ shikoyatlar
async def complaint_create(session: AsyncSession, ctx: Ctx, student: User, text: str) -> Complaint:
    text = (text or "").strip()
    if len(text) < 5:
        raise ValueError("Shikoyatni batafsilroq yozing")
    c = Complaint(student_id=student.id, text=text[:3000])
    session.add(c)
    await session.flush()
    # Faqat Axmadali va Umidaga — administrator va boshqalar ko'rmaydi
    await notify_roles(session, [Role.OWNER, Role.FINANCE],
                       f"🔴 <b>Shikoyat</b> #{c.id} — {esc(student.full_name)}\n{esc(text[:800])}\n\nIlovada: «Shikoyatlar».",
                       dedup=f"complaint:{c.id}")
    await audit(session, student, "complaint.create", "complaint", c.id)
    return c


async def complaints_list(session: AsyncSession, status: str | None = None) -> list[dict]:
    q = select(Complaint).order_by(Complaint.id.desc()).limit(200)
    if status:
        q = q.where(Complaint.status == status)
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.role.in_((Role.OWNER, Role.FINANCE))))}
    return [{"id": c.id, "student_id": c.student_id, "student": c.student.full_name, "text": c.text, "status": c.status,
             "note": c.note, "created_at": _iso(c.created_at), "resolved_at": _iso(c.resolved_at),
             "resolved_by": names.get(c.resolved_by_id)} for c in await session.scalars(q)]


async def complaint_resolve(session: AsyncSession, actor: User, cid: int, note: str) -> None:
    c = await session.get(Complaint, cid)
    if c is None:
        raise ValueError("Topilmadi")
    if not (note or "").strip():
        raise ValueError("Qanday hal qilinganini yozing")
    c.status, c.note, c.resolved_by_id, c.resolved_at = "resolved", note.strip()[:2000], actor.id, utcnow()
    await audit(session, actor, "complaint.resolve", "complaint", c.id)


# ================================================================ LTV va reklama hisoboti
def _iso(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


async def _payment_rows(session: AsyncSession, start: datetime | None = None, end: datetime | None = None):
    q = select(Payment).where(Payment.status == "confirmed")
    if start:
        q = q.where(Payment.confirmed_at >= start, Payment.confirmed_at < end)
    return [p for p in await session.scalars(q) if counted(p) and p.amount_cents > 0]


async def ltv(session: AsyncSession, ctx: Ctx) -> dict:
    """LTV — bitta o'quvchidan jami tushum va foyda (tasdiqlangan to'lovlar), kesimlar bo'yicha."""
    policy = await get_policy(session)
    pays = await _payment_rows(session)
    enrs = {e.id: e for e in await session.scalars(select(Enrollment))}
    users = {u.id: u for u in await session.scalars(select(User).where(User.role.in_((Role.STUDENT, Role.SALES, Role.TEACHER))))}
    per: dict[int, dict] = defaultdict(lambda: {"rev": 0, "profit": 0, "months": 0})
    for p in pays:
        enr = enrs.get(p.enrollment_id)
        teacher_cost = p.lessons * (enr.teacher_rate_cents if enr else policy.teacher_rate_cents)
        pk = pricing.payment_pockets(p.amount_cents, teacher_cost, p.method, policy)
        x = per[p.student_id]
        x["rev"] += p.amount_cents
        x["profit"] += pk.remainder
        x["months"] += p.months
        x["enr"] = enr
    groups: dict[str, dict[str, dict]] = {k: defaultdict(lambda: {"students": 0, "rev": 0, "profit": 0, "months": 0})
                                          for k in ("course", "source", "sales", "teacher")}
    for sid, x in per.items():
        st, enr = users.get(sid), x.get("enr")
        keys = {"course": enr.course.name if enr else "—", "source": (st.source if st else None) or "—",
                "sales": users[st.sales_id].full_name if st and st.sales_id in users else "—",
                "teacher": users[enr.teacher_id].full_name if enr and enr.teacher_id in users else "—"}
        for dim, key in keys.items():
            g = groups[dim][key]
            g["students"] += 1
            g["rev"] += x["rev"]
            g["profit"] += x["profit"]
            g["months"] += x["months"]

    def rows(d):
        return sorted(({"key": k, "students": v["students"], "revenue": v["rev"], "profit": v["profit"],
                        "ltv": v["rev"] // v["students"], "ltv_profit": v["profit"] // v["students"],
                        "months": round(v["months"] / v["students"], 1)} for k, v in d.items()),
                      key=lambda r: -r["ltv"])
    n = len(per)
    first = min((p.confirmed_at for p in pays), default=None)
    days = (utcnow() - first).days if first else 0
    return {"students": n, "revenue": sum(x["rev"] for x in per.values()), "ltv": (sum(x["rev"] for x in per.values()) // n) if n else 0,
            "ltv_profit": (sum(x["profit"] for x in per.values()) // n) if n else 0,
            "target": policy.ltv_target_cents, "observed_days": days, "suggest_target": days >= 60,
            "by": {k: rows(v) for k, v in groups.items()}}


async def ad_report(session: AsyncSession, ctx: Ctx, period: str) -> dict:
    """Reklama hisoboti (oy): manba bo'yicha xarajat, lidlar, birinchi to'lovlar, tushum, CPL, CAC, ROAS."""
    start, end = period_bounds(period, ctx.tz)
    spend: dict[str, int] = defaultdict(int)
    items = []
    for a in await session.scalars(select(AdSpend).where(AdSpend.period == period).order_by(AdSpend.id)):
        spend[a.source] += a.amount_cents
        items.append({"id": a.id, "source": a.source, "amount": a.amount_cents, "note": a.note, "auto": bool(a.auto_key),
                      "day": a.day, "part": a.part})
    leads: dict[str, int] = defaultdict(int)
    for u in await session.scalars(select(User).where(User.role == Role.STUDENT, User.is_active.is_(True), User.created_at >= start,
                                                      User.created_at < end)):
        if u.source != "import":
            leads[u.source or "—"] += 1
    trials: dict[str, int] = defaultdict(int)
    for les in await session.scalars(select(Lesson).where(Lesson.kind == "trial", Lesson.starts_at >= start,
                                                          Lesson.starts_at < end)):
        trials[les.student.source or "—"] += 1
    firsts: dict[str, int] = defaultdict(int)
    revenue: dict[str, int] = defaultdict(int)
    for p in await _payment_rows(session, start, end):
        src = p.student.source or "—"
        if src == "import":
            continue
        revenue[src] += p.amount_cents
        if p.is_first:
            firsts[src] += 1
    rows = []
    for src in sorted(set(spend) | set(leads) | set(firsts) | set(revenue)):
        s_, l_, f_, r_ = spend.get(src, 0), leads.get(src, 0), firsts.get(src, 0), revenue.get(src, 0)
        rows.append({"source": src, "spend": s_, "leads": l_, "trials": trials.get(src, 0), "paid": f_, "revenue": r_,
                     "cpl": s_ // l_ if l_ and s_ else None, "cac": s_ // f_ if f_ and s_ else None,
                     "roas": round(r_ / s_, 2) if s_ else None,
                     "conv": round(100 * f_ / l_) if l_ else None})
    total_s, total_r = sum(spend.values()), sum(revenue.values())
    return {"period": period, "rows": rows, "spend": items, "total_spend": total_s, "total_revenue": total_r,
            "roas": round(total_r / total_s, 2) if total_s else None,
            "sources": (await get_policy(session)).lead_sources}


async def ad_spend_add(session: AsyncSession, actor: User, period: str, source: str, amount_cents: int,
                       note: str | None, day: str | None = None, part: str | None = None) -> AdSpend:
    from .exec_dash import PART_KEYS

    if day:  # kunlik jadval uchun sana bilan — oyi ham o'sha sanadan
        try:
            period = f"{date.fromisoformat(day):%Y-%m}"
        except ValueError:
            raise ValueError("Sana noto'g'ri") from None
    if part and part not in PART_KEYS:
        raise ValueError("Byudjet qismi noto'g'ri")
    if not can(actor, "marketing.spend"):
        raise PermissionError("Ruxsat yo'q")
    period_bounds(period, "UTC")  # format tekshiruvi
    if not source.strip() or amount_cents <= 0:
        raise ValueError("Manba va summa kerak")
    a = AdSpend(period=period, source=source.strip()[:40], amount_cents=amount_cents, note=(note or "").strip()[:200] or None,
                created_by_id=actor.id, day=day or None, part=part or None)
    session.add(a)
    await session.flush()
    await audit(session, actor, "adspend.add", "adspend", a.id, {"period": period, "amount": amount_cents})
    return a


# ================================================================ yozishmalar jurnali
async def conversations(session: AsyncSession, q: str = "") -> list[dict]:
    last: dict[int, datetime] = {}
    count: dict[int, int] = defaultdict(int)
    for sid, n, at in (await session.execute(select(RelayMessage.sender_id, func.count(RelayMessage.id),
                                                    func.max(RelayMessage.created_at)).group_by(RelayMessage.sender_id))).all():
        count[sid] += n
        last[sid] = max(last.get(sid, at), at)
    for rid, n, at in (await session.execute(select(RelayMessage.recipient_id, func.count(RelayMessage.id),
                                                    func.max(RelayMessage.created_at)).where(RelayMessage.recipient_id.is_not(None))
                                             .group_by(RelayMessage.recipient_id))).all():
        count[rid] += n
        last[rid] = max(last.get(rid, at), at)
    for sid, n, at in (await session.execute(select(Lesson.student_id, func.count(RoomChat.id), func.max(RoomChat.created_at))
                                             .join(Lesson, Lesson.id == RoomChat.lesson_id).group_by(Lesson.student_id))).all():
        count[sid] += n
        last[sid] = max(last.get(sid, at), at)
    flagged = {sid for (sid,) in (await session.execute(select(RelayMessage.sender_id).where(
        (RelayMessage.masked.is_(True)) | (RelayMessage.flagged.is_(True))))).all()}
    flagged |= {sid for (sid,) in (await session.execute(select(Lesson.student_id).join(RoomChat, RoomChat.lesson_id == Lesson.id)
                                                         .where(RoomChat.masked.is_(True)))).all()}
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(list(count) or [-1]),
                                                                       User.role == Role.STUDENT))}
    out = [{"id": u.id, "name": u.full_name, "messages": count[u.id], "last_at": _iso(last.get(u.id)),
            "flagged": u.id in flagged} for u in users.values() if not q or q.lower() in u.full_name.lower()]
    return sorted(out, key=lambda r: r["last_at"] or "", reverse=True)[:150]


async def conversation(session: AsyncSession, ctx: Ctx, viewer: User, student: User) -> dict:
    """O'quvchining barcha yozishmalari: o'qituvchi bilan, administrator murojaatlari, video dars chati, yozuvlar."""
    from ..webapp.room import rec_link

    names = {u.id: (u.full_name, u.role) for u in await session.scalars(select(User))}
    items = []
    for m in await session.scalars(select(RelayMessage).where((RelayMessage.sender_id == student.id) |
                                                              (RelayMessage.recipient_id == student.id))
                                   .order_by(RelayMessage.id.desc()).limit(500)):
        items.append({"at": _iso(m.created_at), "channel": "teacher" if m.kind == "teacher" else "support",
                      "from": names.get(m.sender_id, ("?", ""))[0], "role": names.get(m.sender_id, ("?", ""))[1],
                      "text": m.text, "masked": m.masked, "flagged": m.flagged})
    lesson_ids = {les.id: les for les in await session.scalars(select(Lesson).where(Lesson.student_id == student.id))}
    if lesson_ids:
        for c in await session.scalars(select(RoomChat).where(RoomChat.lesson_id.in_(list(lesson_ids)))
                                       .order_by(RoomChat.id.desc()).limit(500)):
            items.append({"at": _iso(c.created_at), "channel": "room", "from": names.get(c.user_id, ("?", ""))[0],
                          "role": names.get(c.user_id, ("?", ""))[1], "text": c.text or (c.file or {}).get("name", ""),
                          "masked": c.masked, "flagged": False,
                          "lesson": fmt_local(lesson_ids[c.lesson_id].starts_at, ctx.tz)})
    items.sort(key=lambda x: x["at"] or "")
    recs = []
    if lesson_ids:
        for r in await session.scalars(select(Recording).where(Recording.lesson_id.in_(list(lesson_ids)),
                                                               Recording.done.is_(True), Recording.storage != "gone")
                                       .order_by(Recording.id.desc())):
            les = lesson_ids[r.lesson_id]
            recs.append({"id": r.id, "lesson": fmt_local(les.starts_at, ctx.tz), "kind": les.kind,
                         "duration": r.duration_s, "url": rec_link(ctx.config.bot_token, r.id)})
    tickets = [{"id": t.id, "status": t.status, "opened_at": _iso(t.opened_at)}
               for t in await session.scalars(select(Ticket).where(Ticket.student_id == student.id).order_by(Ticket.id.desc()))]
    # Ko'rish jurnalga yoziladi (kim, qachon, kimning yozishmasini ochdi)
    await audit(session, viewer, "conversation.view", "user", student.id, {"items": len(items)})
    return {"student": {"id": student.id, "name": student.full_name}, "items": items, "recordings": recs,
            "tickets": tickets}


# ================================================================ kurslar (yopiq ro'yxat)
async def course_add(session: AsyncSession, actor: User, code: str, name: str, price_cents: int) -> Course:
    if not can(actor, "settings.courses"):
        raise PermissionError("Yangi kursni faqat Axmadali qo'shadi")
    code = (code or "").strip().lower()
    if not code.isidentifier() or len(code) > 32:
        raise ValueError("Kod: lotin harflari (masalan ielts)")
    if not (name or "").strip():
        raise ValueError("Kurs nomi kerak")
    if price_cents <= 0:
        raise ValueError("Dars narxi kerak")
    if await session.scalar(select(Course.id).where(Course.code == code)):
        raise ValueError("Bunday kodli kurs bor")
    c = Course(code=code, name=name.strip()[:100], price_cents=price_cents, active=True)
    session.add(c)
    await session.flush()
    await audit(session, actor, "course.add", "course", c.id, {"code": code, "price": price_cents})
    return c
