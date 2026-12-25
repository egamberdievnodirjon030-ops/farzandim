"""«Bosh sahifa» — har bir xodim roli uchun bitta qarashda hammasi: asosiy ko'rsatkichlar (o'tgan davr bilan
solishtirib), haftalik/kunlik trendlar, diqqat talab qiladigan ishlar, bugungi darslar va vazifalar.

Pul ko'rsatkichlari faqat rahbar va moliyaga (bot va moliya bo'limidagidek). Sotuvchi — o'z lidlari bo'yicha.
Hammasi bitta so'rov: ekran tez ochiladi. Tushum, yangi sotuv, lid, konversiya, faol o'quvchi, davomat va qarzdorlar —
Sotuv, Marketing, Moliya va Ta'lim hisobotlaridagi bilan bitta hisob (``exec_dash``).
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import kpi as K
from ..domain.timeutil import local, local_to_utc, utcnow
from ..models import (
    CrmLead,
    CrmTask,
    Lesson,
    LmsAttempt,
    Payment,
    Role,
    StudentStatus,
    Ticket,
    User,
)
from . import crm, exec_finance, lessons
from . import exec_dash as X
from .core import Ctx
from .perms import can, granted, own_leads
from .reports import counted
from .tasks import open_tasks_for

WEEKS = 12
DAYS = 14
MISSED = ("no_show_student", "no_show_teacher")
WD = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
MON = ["yan", "fev", "mar", "apr", "may", "iyn", "iyl", "avg", "sen", "okt", "noy", "dek"]


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def _delta(cur: float, prev: float) -> float | None:
    """O'zgarish foizda; oldingi davr 0 bo'lsa — solishtirib bo'lmaydi."""
    if not prev:
        return None
    return round((cur - prev) * 100 / prev, 1)


class Clock:
    """Kompaniya vaqt zonasidagi kun/hafta/oy chegaralari (UTC naive)."""

    def __init__(self, tz: str, now: datetime | None = None):
        self.tz, self.now = tz, now or utcnow()
        self.today = local(self.now, tz).date()
        self.week0 = self.today - timedelta(days=self.today.weekday())  # shu hafta dushanbasi
        self.month0 = self.today.replace(day=1)
        pm_end = self.month0 - timedelta(days=1)
        self.prev_month0 = pm_end.replace(day=1)
        # o'tgan oyning shu kunigacha (adolatli solishtirish: 1–7 dekabr ↔ 1–7 noyabr)
        self.prev_mtd_end = self.prev_month0 + timedelta(days=min(self.today.day, pm_end.day))

    def utc(self, d: date) -> datetime:
        return local_to_utc(d, time(0, 0), self.tz)

    def day_of(self, dt: datetime) -> date:
        return local(dt, self.tz).date()

    def weeks(self, n: int = WEEKS) -> list[date]:
        return [self.week0 - timedelta(weeks=i) for i in range(n - 1, -1, -1)]

    def days(self, n: int = DAYS) -> list[date]:
        return [self.today - timedelta(days=i) for i in range(n - 1, -1, -1)]


def _week_label(d: date) -> str:
    return f"{d.day}-{MON[d.month - 1]}"


def _bucket_weeks(c: Clock, items: list[tuple[datetime, float]]) -> list[float]:
    weeks = c.weeks()
    out = [0.0] * len(weeks)
    for dt, v in items:
        d = c.day_of(dt)
        idx = (d - weeks[0]).days // 7
        if 0 <= idx < len(out):
            out[idx] += v
    return out


# ------------------------------------------------------------------ bo'laklar
async def _revenue(session: AsyncSession, c: Clock, f: X.Facts) -> dict:
    pays = [p for p in await session.scalars(select(Payment).where(
        Payment.status == "confirmed", Payment.confirmed_at >= c.utc(c.weeks()[0]))) if counted(p)]
    awaiting = await session.scalar(select(func.count(Payment.id)).where(Payment.status == "awaiting")) or 0
    return {"mtd": sum(p.amount_cents for p in f.pays), "prev": sum(p.amount_cents for p in f.prev), "count_month": len(f.pays),
            "new_month": len(f.buyers()), "weekly": _bucket_weeks(c, [(p.confirmed_at, p.amount_cents) for p in pays]),
            "first_weekly": _bucket_weeks(c, [(p.confirmed_at, 1) for p in pays if p.is_first]), "awaiting": awaiting}


async def _lessons(session: AsyncSession, c: Clock) -> dict:
    days = c.days()
    start = min(c.utc(days[0]), c.utc(c.prev_month0))
    rows = (await session.execute(select(Lesson.starts_at, Lesson.status).where(
        Lesson.starts_at >= start, Lesson.starts_at < c.utc(c.today + timedelta(days=1))))).all()
    done, missed = [0] * len(days), [0] * len(days)
    m_done = m_ns = w_done = pw_done = 0
    for when, st in rows:
        d = c.day_of(when)
        i = (d - days[0]).days
        if 0 <= i < len(days):
            if st == "done":
                done[i] += 1
            elif st in MISSED:
                missed[i] += 1
        if d >= c.month0:
            m_done += st == "done"
            m_ns += st == "no_show_student"
        if d >= c.week0 and st == "done":
            w_done += 1
        if c.week0 - timedelta(days=7) <= d < c.today - timedelta(days=7) + timedelta(days=1) and st == "done":
            pw_done += 1
    t0, t1 = c.utc(c.today), c.utc(c.today + timedelta(days=1))
    today = list(await session.scalars(select(Lesson).where(Lesson.starts_at >= t0, Lesson.starts_at < t1,
                                                            Lesson.status != "cancelled")
                                       .order_by(Lesson.starts_at)))
    return {"labels": [f"{d.day}" for d in days], "weekday": [WD[d.weekday()] for d in days],
            "dates": [d.isoformat() for d in days], "done": done, "missed": missed,
            "week_done": w_done, "prev_week_done": pw_done,
            "attendance": K.pct(m_done, m_done + m_ns),
            "today": today}


async def _students(session: AsyncSession, c: Clock) -> dict:
    counts = dict((await session.execute(select(User.status, func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True)).group_by(User.status))).all())
    risk = dict((await session.execute(select(User.risk_level, func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True),
        User.status.in_(StudentStatus.RETAINED + (StudentStatus.SUSPENDED,))).group_by(User.risk_level))).all())
    return {"active": counts.get("active", 0), "frozen": counts.get("frozen", 0),
            "suspended": counts.get("suspended", 0),
            "leads": sum(counts.get(x, 0) for x in StudentStatus.PIPELINE),
            "risk": {"high": risk.get("high", 0), "medium": risk.get("medium", 0), "low": risk.get("low", 0)},
            "debtors": len(await exec_finance.debts(session, c.now))}


async def _crm(session: AsyncSession, c: Clock, mine: User | None, sc: crm.Schema, f: X.Facts) -> dict:
    """Sotuv voronkasi: o'quvchilar va o'qituvchilar voronkasi bu songa kirmaydi (Sotuv hisobotidagidek)."""
    stage = lambda sid: s.kind if (s := sc.stages.get(sid)) else crm.OPEN
    leads = (CrmLead.deleted.is_(False), CrmLead.pipeline_id.in_([p.id for p in sc.sales()] or [-1]))
    q = select(CrmLead.created_at).where(*leads, CrmLead.created_at >= c.utc(c.weeks()[0]))
    oq = select(CrmLead.stage_id, func.count(CrmLead.id), func.coalesce(func.sum(CrmLead.unread), 0)).where(*leads).group_by(CrmLead.stage_id)
    tq = select(func.count(CrmTask.id)).where(CrmTask.done.is_(False), CrmTask.due_at < c.utc(c.today + timedelta(days=1)))
    if mine is not None:
        q = q.where(CrmLead.responsible_id == mine.id)
        oq = oq.where((CrmLead.responsible_id == mine.id) | CrmLead.responsible_id.is_(None))
        tq = tq.where(CrmTask.responsible_id == mine.id)
    by_stage = (await session.execute(oq)).all()
    n = {x["key"]: x["n"] for x in X.funnel_of(f.leads)}
    now_at = dict((await session.execute(select(CrmLead.id, CrmLead.stage_id).where(CrmLead.id.in_([x.id for x in f.leads] or [-1])))).all())
    return {"mtd": n["lead"], "prev": f.prev_leads, "weekly": _bucket_weeks(c, [(at, 1) for at in await session.scalars(q)]),
            "paid": n["sale"], "lost": sum(x.rank < 5 and stage(now_at.get(x.id)) == crm.LOST for x in f.leads), "conv": K.pct(n["sale"], n["lead"]),
            "open": sum(k for sid, k, _ in by_stage if stage(sid) == crm.OPEN),
            "unsorted": sum(k for sid, k, _ in by_stage if stage(sid) == crm.UNSORTED), "unread": int(sum(u for _, _, u in by_stage)),
            "tasks_due": await session.scalar(tq) or 0}


async def _lms(session: AsyncSession, c: Clock) -> dict:
    waiting, oldest = (await session.execute(select(func.count(LmsAttempt.id), func.min(LmsAttempt.submitted_at))
                                             .where(LmsAttempt.status == "review"))).one()
    active = await session.scalar(select(func.count(func.distinct(LmsAttempt.user_id))).where(
        LmsAttempt.started_at >= c.now - timedelta(days=7))) or 0
    return {"waiting": waiting or 0, "oldest_h": round((c.now - oldest).total_seconds() / 3600) if oldest else None,
            "active_7d": active}


def _lesson_row(x: Lesson, now: datetime) -> dict:
    live = x.status == "in_progress" or (x.status == "scheduled" and x.starts_at <= now < x.starts_at + timedelta(minutes=x.duration_min))
    return {"id": x.id, "starts_at": _iso(x.starts_at), "duration": x.duration_min, "status": x.status, "live": live,
            "kind": x.kind, "student": x.student.full_name if x.student else "—",
            "teacher": x.teacher.full_name if x.teacher else "—"}


def _kpi(kid: str, label: str, value, fmt: str = "int", *, delta=None, hint: str = "", spark=None, tab: str = "",
         good: str = "up") -> dict:
    return {"id": kid, "label": label, "value": value, "fmt": fmt, "delta": delta, "hint": hint,
            "spark": spark or [], "tab": tab, "good": good}


# ------------------------------------------------------------------ yig'ish
async def build(session: AsyncSession, ctx: Ctx, user: User) -> dict:
    c = Clock(ctx.tz)
    role = user.role
    # har bo'lak o'z ruxsatiga qarab chiqadi (rolda yo'q bo'lsa — rahbar qo'shib bergani hisobga olinadi)
    money = can(user, "finance.view")
    office = can(user, "dashboard.school")
    sales = role == Role.SALES
    funnel = money or sales or role == Role.DEVELOPER or granted(user, "crm.report")
    pays = can(user, "payments.confirm")
    week_labels = [_week_label(d) for d in c.weeks()]
    out: dict = {"role": role, "name": (user.full_name or "").split(" ")[0], "now": _iso(c.now),
                 "today": c.today.isoformat(), "month": f"{c.month0:%Y-%m}", "kpis": [], "charts": {},
                 "alerts": [], "agenda": None, "tasks": [], "students": None, "lms": None,
                 "weeks": week_labels, "week_dates": [d.isoformat() for d in c.weeks()]}

    m = X.window(None, ctx.tz, c.now)
    f = await X.facts(session, ctx, m) if (money or office or pays or (funnel and not own_leads(user))) else None
    rev = await _revenue(session, c, f) if (money or office or pays) else None
    les = await _lessons(session, c) if office else None
    st = await _students(session, c) if office else None
    leads = None
    if funnel:
        mine = user if own_leads(user) else None
        leads = await _crm(session, c, mine, await crm.load_schema(session, ctx.tz),
                           await X.facts(session, ctx, m, X.Only(seller=user.id)) if mine else f)
    lms = await _lms(session, c) if office else None

    k = out["kpis"]
    if money:
        k.append(_kpi("revenue", "Tushum (oy boshidan)", rev["mtd"], "money", delta=_delta(rev["mtd"], rev["prev"]),
                      hint=f"{rev['count_month']} to'lov", spark=rev["weekly"], tab="dash"))
    if office:
        # muzlatilgan o'quvchi ham faol sanaladi — Ta'lim hisobotidagi son bilan bir xil
        k.append(_kpi("students", "Faol o'quvchilar", st["active"] + st["frozen"], hint=f"+{rev['new_month']} yangi bu oy"
                      + (f" · {st['frozen']} tasi muzlatilgan" if st["frozen"] else ""),
                      spark=rev["first_weekly"], tab="students"))
        k.append(_kpi("lessons", "Darslar (shu hafta)", les["week_done"],
                      delta=_delta(les["week_done"], les["prev_week_done"]), hint="o'tgan haftaning shu kunigacha",
                      spark=les["done"], tab="today"))
        k.append(_kpi("attendance", "Davomat (oy)", les["attendance"], "pct",
                      hint="o'tgan darslar ÷ (o'tgan + o'quvchi kelmagan)", tab="today"))
    if leads is not None:
        k.append(_kpi("leads", "Mening lidlarim (oy)" if own_leads(user) else "Yangi lidlar (oy)", leads["mtd"],
                      delta=_delta(leads["mtd"], leads["prev"]), hint="o'tgan oyning shu kunigacha", spark=leads["weekly"],
                      tab="crm"))
        k.append(_kpi("conv", "Lid → to'lov", leads["conv"], "pct", hint=f"bu oy kelganlardan {leads['paid']} tasi to'ladi",
                      tab="crm_report"))
    if sales:
        k.append(_kpi("open", "Ochiq lidlar", leads["open"], hint=f"{leads['unsorted']} ta saralanmagan", tab="crm"))
        k.append(_kpi("crm_tasks", "Bugungi CRM vazifalar", leads["tasks_due"], hint="muddati bugun yoki o'tgan",
                      tab="tasks", good="down"))
    if role == Role.ADMIN:
        unverified = len(await lessons.unverified_lessons(session, 500))
        k.insert(0, _kpi("today", "Bugungi darslar", len(les["today"]),
                         hint=f"{sum(1 for x in les['today'] if x.status == 'done')} tasi o'tdi", tab="today"))
        k.append(_kpi("unverified", "Tekshirilmagan dars", unverified, hint="yozuvni tasdiqlash kerak", tab="verify",
                      good="down"))

    # grafiklar
    ch = out["charts"]
    if money:
        ch["revenue"] = {"labels": week_labels, "values": rev["weekly"]}
    if les is not None:
        ch["lessons"] = {"labels": les["labels"], "weekday": les["weekday"], "dates": les["dates"],
                         "done": les["done"], "missed": les["missed"]}
    if leads is not None:
        ch["leads"] = {"labels": week_labels, "values": leads["weekly"]}
        # shu oy kelgan lidlar qayerda: to'lovga o'tdi / rad etdi / hali jarayonda (kogorta — bitta asos, foizlar to'g'ri)
        rest = max(0, leads["mtd"] - leads["paid"] - leads["lost"])
        ch["funnel"] = [{"name": "Kelgan lidlar", "count": leads["mtd"]}, {"name": "Jarayonda", "count": rest},
                        {"name": "To'lov qildi", "count": leads["paid"]}, {"name": "Rad etildi", "count": leads["lost"]}]

    # diqqat talab qiladi
    tasks = await open_tasks_for(session, user, 300)
    overdue = [t for t in tasks if t.due_at and t.due_at < c.now]
    red = [t for t in tasks if t.severity == "red"]
    al = out["alerts"]

    def alert(aid: str, label: str, n: int, tone: str, tab: str, hint: str = "") -> None:
        if n:
            al.append({"id": aid, "label": label, "count": n, "tone": tone, "tab": tab, "hint": hint})

    alert("overdue", "Muddati o'tgan vazifalar", len(overdue), "bad", "tasks")
    alert("red", "Qizil xabarlar", len(red), "bad", "tasks", "shikoyat, qaytarish, xavf")
    if office:
        if can(user, "lessons.verify"):
            alert("unverified", "Tekshirilmagan darslar", len(await lessons.unverified_lessons(session, 500)), "warn", "verify")
        alert("debtors", "Qarzdorlar", st["debtors"], "warn", "students")
        alert("risk", "Xavfi yuqori o'quvchilar", st["risk"]["high"], "bad", "students")
        alert("tickets", "Ochiq murojaatlar", await session.scalar(
            select(func.count(Ticket.id)).where(Ticket.status == "open")) or 0, "warn",
            "complaints" if can(user, "complaints") else "tasks")
        alert("lms", "Amaliyot tekshiruvi kutmoqda", lms["waiting"], "bad" if (lms["oldest_h"] or 0) >= 24 else "info",
              "lms_review", f"eng eskisi {lms['oldest_h']} soat" if lms["oldest_h"] is not None else "")
    if rev is not None and pays:
        alert("payments", "Tasdiqlanmagan to'lovlar", rev["awaiting"], "warn", "payments")
    if leads is not None:
        alert("unsorted", "Saralanmagan murojaatlar", leads["unsorted"], "info", "crm")
        alert("unread", "O'qilmagan xabarlar (CRM)", leads["unread"], "info", "crm_chats")
    out["alerts"] = sorted(al, key=lambda a: {"bad": 0, "warn": 1, "info": 2}[a["tone"]])

    if les is not None:
        out["agenda"] = {"total": len(les["today"]), "items": [_lesson_row(x, c.now) for x in les["today"]
                                                               if x.starts_at + timedelta(minutes=x.duration_min) >= c.now
                                                               or x.status == "in_progress"][:8],
                         "done": sum(1 for x in les["today"] if x.status == "done")}
    mine = [t for t in tasks if t.assignee_id == user.id or t.assignee_role == role] or tasks
    out["tasks"] = [{"id": t.id, "title": t.title, "due_at": _iso(t.due_at), "overdue": bool(t.due_at and t.due_at < c.now),
                     "severity": t.severity} for t in mine[:6]]
    out["tasks_total"] = len(mine)
    if st is not None:
        out["students"] = st
    if lms is not None:
        out["lms"] = lms
    if money:
        out["money"] = {"mtd": rev["mtd"], "prev": rev["prev"]}
    return out

