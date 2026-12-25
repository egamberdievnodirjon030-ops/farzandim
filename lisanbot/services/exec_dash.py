"""Beshta ko'rsatkich — Sotuv, Marketing, KPI, Moliya, Ta'lim: butun platforma uchun BITTA hisob.

Rahbar bosh sahifasi ham, bo'limlarning o'zi (Sotuv hisoboti, Marketing hisoboti, Xodimlar KPI, Moliya, Ta'lim hisoboti) ham
shu yerdan oladi (``build(parts=...)``), shuning uchun raqamlar hamma joyda bir xil. Bo'limda davr (7/30/90 kun) va filtr
(``Only``) tanlansa ham formulalar o'zgarmaydi — faqat qaysi lid va to'lovlar olinishi o'zgaradi.

Mantiq rahbar bergan Excel fayllaridan:
* Sotuv — voronka (har bosqich foizi LID SONIDAN), sotuvchilar bo'yicha Reja / Fakt / Prognoz, sotuvchi × kanal jadvali;
* Marketing — kunlik jadval (byudjetning 4 qismi, lid, CPL, sotuv, CAC), haftalik ROI rejasi, kontent jadvali;
* KPI — oylik + 3 ta KPI (mukofot × indeks × koeffitsient) + shaxsiy savdo foizi (hisobi: domain/kpi.py);
* Moliya — rejadan og'ish va holat, foyda-zarar zanjiri, qarz yoshi, 3 ssenariy, choralar (services/exec_finance.py);
* Ta'lim — platformadagi hisob bilan bir xil manbadan.

Fakt qo'lda yozilmaydi: to'lov, lid, dars va reklama ma'lumotidan olinadi. Rahbar faqat rejani va KPI shartini kiritadi.
Tushum hamma joyda bir xil: Stripe — darhol, Zelle/so'm — tekshirilgach (``reports.counted``), shuning uchun
Sotuv jadvalining jami Moliyadagi tushumga teng.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import kpi as K
from ..domain import rules
from ..domain.timeutil import local, month_key, utcnow
from ..models import (
    AdSpend,
    CallReview,
    Complaint,
    ContactAttempt,
    Course,
    CrmLead,
    CrmMessage,
    CrmNote,
    Enrollment,
    Feedback,
    Lesson,
    LmsAnswer,
    LmsAttempt,
    LmsCourse,
    LmsProgress,
    MetaAdAccount,
    MetaAdDay,
    Payment,
    PhoneCall,
    Role,
    Setting,
    StudentStatus,
    Task,
    User,
)
from . import crm, exec_finance, reports
from .catalog import COURSES
from .core import Ctx, audit, get_policy, get_setting, put_setting

CHANNELS = [("lead", "Lid"), ("old", "Eski bazadan sotuv"), ("ref", "Tavsiya"), ("other", "Boshqa kanal")]
CH_KEYS = tuple(k for k, _ in CHANNELS)
PARTS = [("aware", "Tanilish uchun"), ("value", "Qiymat tanilishi uchun"), ("sales", "Sotuv uchun"), ("resale", "Qayta sotuv uchun")]
PART_KEYS = tuple(k for k, _ in PARTS)
WEEKS = 15  # Excel'dagi kabi 15 haftalik marketing rejasi
SLACK = timedelta(days=1)  # lid kartasi ro'yxatdan o'tishdan biroz keyin ochilishi mumkin

# Voronka bosqichi (kodi) → qayergacha yetgan: 1 aloqa, 2 sinov belgilandi, 3 uchrashuv (sinov) bo'ldi, 4 taklif
STAGE_RANK = {"informed": 1, "group_link": 1, "need_teacher": 1, "trial_set": 2, "trial_done": 3, "wait_pay": 4}
STATUS_RANK = {StudentStatus.TRIAL: 2, StudentStatus.TRIAL_DONE: 3, StudentStatus.AGREED: 4, StudentStatus.ACTIVE: 4,
               StudentStatus.FROZEN: 4, StudentStatus.SUSPENDED: 4, StudentStatus.ENDED: 4}
FUNNEL = [("lead", "Lid soni"), ("contact", "Aloqa"), ("meeting", "Uchrashuv (sinov darsi)"), ("offer", "Taklif (to'lov)"),
          ("sale", "SOTUV")]

# Meta kampaniya maqsadi → byudjet qismi (rahbar har kampaniya uchun o'zgartira oladi)
OBJECTIVE_PART = {"OUTCOME_AWARENESS": "aware", "BRAND_AWARENESS": "aware", "REACH": "aware",
                  "OUTCOME_ENGAGEMENT": "value", "OUTCOME_TRAFFIC": "value", "VIDEO_VIEWS": "value", "LINK_CLICKS": "value",
                  "POST_ENGAGEMENT": "value", "PAGE_LIKES": "value"}
RESALE_RE = re.compile(r"retarg|remarket|qayta|eski baza|ретарг|повтор", re.IGNORECASE)

# KPI ko'rsatkichlari: (nomi, birligi, kam bo'lgani yaxshimi, qaysi rollarga)
METRICS: dict[str, tuple[str, str, bool, tuple[str, ...]]] = {
    "conv": ("Sotuv konversiyasi (lid → to'lov)", "%", False, (Role.SALES,)),
    "avg_check": ("O'rtacha chek (yangi sotuv)", "$", False, (Role.SALES,)),
    "new_sales": ("Yangi sotuvlar soni", "ta", False, (Role.SALES,)),
    "call_score": ("Suhbat bahosi (qo'ng'iroq tahlili)", "ball", False, (Role.SALES,)),
    "lessons": ("O'tilgan darslar soni", "ta", False, (Role.TEACHER,)),
    "ontime_lessons": ("Darsni vaqtida boshlash", "%", False, (Role.TEACHER,)),
    "attendance": ("O'quvchilari davomati", "%", False, (Role.TEACHER,)),
    "rating": ("O'quvchilar bahosi (5 dan)", "ball", False, (Role.TEACHER,)),
    "reviews24": ("Amaliyotni 24 soatda tekshirish", "%", False, (Role.TEACHER, Role.EXPERT, Role.ADMIN)),
    "tasks": ("Vazifalarni muddatida bajarish", "%", False, ()),
    "retention": ("O'quvchilarni saqlab qolish", "%", False, ()),
    "sales_total": ("Umumiy sotuv", "$", False, (Role.SALES, Role.MARKETING, Role.FINANCE)),
    "leads": ("Lidlar soni", "ta", False, (Role.MARKETING,)),
    "cpl": ("Lid narxi (CPL)", "$", True, (Role.MARKETING,)),
    "cac": ("Mijoz narxi (CAC)", "$", True, (Role.MARKETING,)),
    "roi": ("Reklama ROI", "%", False, (Role.MARKETING,)),
    "manual": ("Qo'lda kiritiladi (masalan, 9:00 da ishga kelgan kunlar)", "", False, ()),
}


# ================================================================ davr
class Month:
    """Oy: chegaralari, o'tgan / qolgan / umumiy kun. Joriy oyda bugun ham o'tgan kunga kiradi."""

    monthly = True

    def __init__(self, key: str, tz: str, now: datetime | None = None):
        self.key, self.tz, self.now = key, tz, now or utcnow()
        self.start, self.end = reports.period_bounds(key, tz)
        y, mo = map(int, key.split("-"))
        self.first = date(y, mo, 1)
        self.last = local(self.end - timedelta(seconds=1), tz).date()
        self.today = local(self.now, tz).date()
        self.total = self.last.day
        self.passed = max(0, min(self.total, (self.today - self.first).days + 1))
        self.current = self.first <= self.today <= self.last
        # o'tgan oyning shu kunigacha bo'lgan qismi (adolatli solishtirish); yopilgan oyda — butun o'tgan oy
        pk = reports.prev_period(key)
        self.prev_start, p_end = reports.period_bounds(pk, tz)
        self.prev_end = min(p_end, self.prev_start + timedelta(days=self.passed)) if self.current else p_end

    def day(self, dt: datetime) -> str:
        return local(dt, self.tz).date().isoformat()

    def days(self) -> list[str]:
        """Oyning shu kungacha bo'lgan kunlari."""
        return [(self.first + timedelta(days=i)).isoformat() for i in range(self.passed)]

    def forecast(self, fact: float | None) -> int | None:
        v = K.forecast(fact, self.passed, self.total)
        return None if v is None else round(v)

    def json(self) -> dict:
        return {"key": self.key, "passed": self.passed, "left": self.total - self.passed, "total": self.total,
                "current": self.current, "first": self.first.isoformat(), "last": self.last.isoformat(),
                "today": self.today.isoformat(), "monthly": self.monthly}


SPANS = {"7d": 7, "30d": 30, "90d": 90}


class Span(Month):
    """Oxirgi 7/30/90 kun (bugun ham kiradi) — bo'limdagi tez ko'rish uchun. Hamma kuni o'tgan: prognoz — faktning o'zi, oylik reja yo'q."""

    monthly = False

    def __init__(self, key: str, tz: str, now: datetime | None = None):
        n = SPANS[key]
        self.key, self.tz, self.now = key, tz, now or utcnow()
        self.today = self.last = local(self.now, tz).date()
        self.first = self.last - timedelta(days=n - 1)
        self.start, self.end = _day_utc(self.first, tz), _day_utc(self.last + timedelta(days=1), tz)
        self.prev_start, self.prev_end = _day_utc(self.first - timedelta(days=n), tz), self.start
        self.total = self.passed = n
        self.current = False


def window(period: str | None, tz: str, now: datetime | None = None) -> Month:
    """'YYYY-MM' — oy, '7d' | '30d' | '90d' — oxirgi kunlar, bo'sh — joriy oy."""
    now = now or utcnow()
    if period in SPANS:
        return Span(period, tz, now)
    if period and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
        raise ValueError("Davr noto'g'ri")
    return Month(period or month_key(now, tz), tz, now)


def _delta(cur: float | None, prev: float | None) -> float | None:
    return round((cur - prev) * 100 / prev, 1) if cur is not None and prev else None


def _plan_row(m: Month, plan: int | None, fact: int, forecast: bool = True) -> dict:
    """Excel «Reja Fakt» qatori: reja, fakt, bajarilishi, prognoz, prognoz bo'yicha farq."""
    fc = m.forecast(fact) if forecast else None
    return {"plan": plan, "fact": fact, "pct": K.pct(fact, plan), "forecast": fc,
            "gap": fc - plan if fc is not None and plan else None}


# ================================================================ umumiy ma'lumot
NONE = "—"  # manbasi, kursi, kampaniyasi ko'rsatilmagan


@dataclass
class Lead:
    id: int
    created: datetime
    seller: int
    user_id: int | None
    utm: dict
    pipeline: int = 0
    source: str = NONE
    course: str = NONE
    channel: str = NONE
    rank: int = 0  # 0 lid, 1 aloqa, 2 sinov belgilandi, 3 uchrashuv, 4 taklif, 5 sotuv
    revenue: int = 0
    won: bool = False  # voronkada «To'lov qildi» bosqichida
    wait: float | None = None  # menejer necha daqiqada bog'langan

    def _ad(self, *keys: str) -> str:
        return next((str(self.utm[k]) for k in keys if self.utm.get(k)), "")

    campaign = property(lambda self: self._ad("campaign", "utm_campaign"))
    adset = property(lambda self: self._ad("adset", "utm_term"))
    ad = property(lambda self: self._ad("ad", "utm_content"))
    form = property(lambda self: self._ad("form", "formname"))


@dataclass(frozen=True)
class Only:
    """Bo'limdagi filtr: shunga to'g'ri kelgan lid va to'lovlar qoladi. Hisob formulasi filtrsizdagidek."""
    seller: int | None = None  # 0 — menejer biriktirilmagan
    source: str | None = None
    course: str | None = None
    channel: str | None = None
    campaign: str | None = None
    pipeline: int | None = None

    def __bool__(self) -> bool:
        return any(v is not None for v in vars(self).values())

    @property
    def deep(self) -> bool:
        """Menejerdan boshqa filtr: oylik reja bunday bo'linmagan, shuning uchun ko'rsatilmaydi."""
        return any(v is not None for k, v in vars(self).items() if k != "seller")

    @property
    def split(self) -> bool:
        """Reklama xarajati faqat manba va kampaniya bo'yicha ma'lum; menejer, kurs, kanal yoki voronkaga bo'linmaydi."""
        return any(v is not None for v in (self.seller, self.course, self.channel, self.pipeline))

    def fits(self, x: Lead) -> bool:
        return all(want is None or getattr(x, k) == want for k, want in vars(self).items())


@dataclass
class Facts:
    m: Month
    pays: list[Payment]
    prev: list[Payment]
    held: list[Payment]
    leads: list[Lead]
    prev_leads: int
    users: dict[int, User]
    chan: dict[int, str]  # o'quvchi → kanal (birinchi to'lovlar uchun)
    earlier: set[int] = field(default_factory=set)  # birinchi to'lovining oldingi qismi avvalgi oyda bo'lganlar
    lessons: list[Lesson] = field(default_factory=list)
    only: Only = field(default_factory=Only)
    payer: dict[int, Lead] = field(default_factory=dict)  # to'lagan o'quvchi → lidi (manbasi, kursi, kanali)
    all_leads: list[Lead] = field(default_factory=list)  # filtrsiz: filtr ro'yxatlari uchun

    def fresh(self) -> list[Payment]:
        """Yangi mijozlarning birinchi to'lovlari (bo'lib to'lansa — hamma qismi)."""
        return [p for p in self.pays if _is_new(p)]

    def buyers(self) -> set[int]:
        """Shu oydagi yangi mijozlar: bo'lib to'lasa ham — bitta sotuv, birinchi qismi tushgan oyda."""
        return {p.student_id for p in self.fresh()} - self.earlier

    def channel(self, p: Payment) -> str:
        """To'lov qaysi kanaldan: yangi mijoz — lid / tavsiya / boshqa; takroriy to'lov yoki ko'chirilgan baza — eski baza."""
        u = p.student
        if not p.is_first or u.source == "import":
            return "old"
        if u.referred_by_id or (u.source or "").strip().lower() == "tavsiya":
            return "ref"
        if (u.source or "").strip().lower() not in ("", "boshqa"):
            return "lead"
        return "lead" if self.chan.get(u.id) in ("bot", "sheet", "form", "tg", "ig", "fb", "call") else "other"


def _is_new(p: Payment) -> bool:
    return p.is_first and p.student.source != "import"


async def _bought_before(session: AsyncSession, ids: set[int], before: datetime) -> set[int]:
    """Shulardan kim ``before``gacha birinchi to'lovini boshlagan (ikkinchi qismi — yangi sotuv emas)."""
    return set(await session.scalars(select(Payment.student_id).where(
        Payment.student_id.in_(ids or {-1}), Payment.is_first.is_(True), Payment.status == "confirmed", Payment.confirmed_at < before)))


def tag(sc: crm.Schema, staff: dict[int, User], r: CrmLead, u: User | None) -> Lead:
    """Karta → lid belgilari bilan. Menejer: kartadagi mas'ul, bo'lmasa — o'quvchining sotuvchisi."""
    seller = r.responsible_id or (u.sales_id if u is not None else 0) or 0
    channel = "bot" if (r.utm or {}).get("form") == "Telegram bot" else r.channel
    name = crm.CHANNELS.get(channel or "", NONE)
    src = crm.text_of(sc, r, "source") or (u.source if u is not None and u.source != "import" else "") or name
    return Lead(id=r.id, created=r.created_at, seller=seller if seller in staff else 0, user_id=r.user_id, utm=r.utm or {},
                pipeline=r.pipeline_id, source=src, course=crm.text_of(sc, r, "course") or NONE, channel=name)


async def tags(session: AsyncSession, sc: crm.Schema, staff: dict[int, User], studs: dict[int, User]) -> dict[int, Lead]:
    """O'quvchilarning lid belgilari (eng oxirgi sotuv kartasidan; kartasi bo'lmasa — o'quvchi ma'lumotidan)."""
    out = {i: Lead(id=0, created=u.created_at, seller=0, user_id=i, utm={}, source=u.source if u.source and u.source != "import" else NONE)
           for i, u in studs.items()}
    for r in await session.scalars(select(CrmLead).where(
            CrmLead.deleted.is_(False), CrmLead.pipeline_id.in_([p.id for p in sc.sales()] or [-1]), CrmLead.user_id.in_(studs or {-1}))
            .order_by(CrmLead.id)):
        out[r.user_id] = tag(sc, staff, r, studs[r.user_id])
    return out


def course_name(sc: crm.Schema, name: str) -> str:
    """Platformadagi kurs nomi → lid kartasidagi variant nomi (filtr ro'yxatidagidek)."""
    cf = sc.f("course")
    options = list(cf.options or []) if cf else []
    oid = crm.enum_match(options, name)
    return next((o["value"] for o in options if o["id"] == oid), name)


def _pay_fits(f: Facts, sc: crm.Schema, p: Payment) -> bool:
    """To'lov filtrga mosmi: menejer — o'quvchining sotuvchisi (Sotuv jadvalidagidek), kurs — to'langan kursning o'zi."""
    x = f.payer[p.student_id]
    course = course_name(sc, p.enrollment.course.name) if p.enrollment else x.course
    sid = p.student.sales_id or 0
    return f.only.fits(replace(x, seller=sid if sid in f.users else 0, course=course))


async def _leads(session: AsyncSession, ctx: Ctx, m: Month, staff: dict[int, User]) -> list[Lead]:
    """Shu oyda kelgan lidlar va har biri voronkada qayergacha yetgani. Dalil: bosqichlar tarixi, aloqa urinishi,
    qo'ng'iroq, yozishma, sinov darsi va to'lov — kartani surish esdan chiqqan bo'lsa ham son to'g'ri chiqadi."""
    sc = await crm.load_schema(session, ctx.tz)
    pids = [p.id for p in sc.sales()]
    rows = list(await session.scalars(select(CrmLead).where(
        CrmLead.deleted.is_(False), CrmLead.pipeline_id.in_(pids or [-1]), CrmLead.created_at >= m.start,
        CrmLead.created_at < m.end).order_by(CrmLead.created_at.desc())))
    if not rows:
        return []
    rank_of: dict[int, int] = {}
    for pid in pids:
        cur = 0
        for s in sc.stages_of(pid):  # rahbar qo'shgan (kodsiz) bosqich — oldidagi bosqich darajasida
            cur = max(cur, STAGE_RANK.get(s.code or "", 0)) if s.kind == crm.OPEN else cur
            rank_of[s.id] = 4 if s.kind == crm.WON else (cur if s.kind == crm.OPEN else 0)
            if s.code in ("instagram", "telegram", "call", "new", "no_answer"):
                rank_of[s.id] = 0
    ids = [r.id for r in rows]
    uids = {r.user_id for r in rows if r.user_id}
    reached: dict[int, int] = defaultdict(int)
    for lid, meta in (await session.execute(select(CrmNote.lead_id, CrmNote.meta).where(
            CrmNote.lead_id.in_(ids), CrmNote.kind == "stage"))).all():
        reached[lid] = max(reached[lid], rank_of.get((meta or {}).get("to") or 0, 0))
    talked = set(await session.scalars(select(PhoneCall.lead_id).where(PhoneCall.lead_id.in_(ids), PhoneCall.duration_s >= 20)))
    ways: dict[int, set[str]] = defaultdict(set)
    for lid, d in (await session.execute(select(CrmMessage.lead_id, CrmMessage.direction).where(
            CrmMessage.lead_id.in_(ids), CrmMessage.status == "ok").distinct())).all():
        ways[lid].add(d)
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(uids or {-1})))}
    att: dict[int, list[datetime]] = defaultdict(list)
    for sid, at in (await session.execute(select(ContactAttempt.student_id, ContactAttempt.at).where(
            ContactAttempt.student_id.in_(uids or {-1}), ContactAttempt.outcome == "reached"))).all():
        att[sid].append(at)
    trials: dict[int, list[tuple[datetime, str]]] = defaultdict(list)
    for sid, at, st in (await session.execute(select(Lesson.student_id, Lesson.starts_at, Lesson.status).where(
            Lesson.kind == "trial", Lesson.student_id.in_(uids or {-1}), Lesson.status != "cancelled"))).all():
        trials[sid].append((at, st))
    pays: dict[int, list[Payment]] = defaultdict(list)
    for p in await session.scalars(select(Payment).where(Payment.student_id.in_(uids or {-1}))):
        pays[p.student_id].append(p)
    out, sold = [], set()
    for r in rows:
        since = r.created_at - SLACK
        u = users.get(r.user_id) if r.user_id else None
        x = tag(sc, staff, r, u)
        st = sc.stages.get(r.stage_id)
        x.won = bool(st and st.kind == crm.WON)
        x.rank = max(rank_of.get(r.stage_id, 0), reached[r.id], int(r.id in talked or ways[r.id] >= {"in", "out"}))
        if u is not None:
            if u.contacted_at and u.contacted_at >= u.created_at:
                x.wait = (u.contacted_at - u.created_at).total_seconds() / 60
            mine = [p for p in pays[u.id] if p.created_at >= since]
            old = any(p.status == "confirmed" and p.created_at < since for p in pays[u.id])  # avvaldan o'quvchi
            if not old:
                x.rank = max(x.rank, STATUS_RANK.get(u.status or "", 0))
            if (u.reached_at and u.reached_at >= since) or any(a >= since for a in att[u.id]):
                x.rank = max(x.rank, 1)
            for at, state in trials[u.id]:
                if at >= since:
                    x.rank = max(x.rank, 3 if state == "done" else 2)
            if mine:
                x.rank = max(x.rank, 4)
            paid = [p for p in mine if reports.counted(p)]
            if paid and u.id not in sold:  # bir odamning ikkita kartasi bo'lsa — sotuv faqat oxirgisida
                sold.add(u.id)
                x.rank, x.revenue = 5, sum(p.amount_cents for p in paid)
        out.append(x)
    return out[::-1]


async def _prev_leads(session: AsyncSession, sc: crm.Schema, m: Month, staff: dict[int, User], only: Only) -> int:
    where = (CrmLead.deleted.is_(False), CrmLead.pipeline_id.in_([p.id for p in sc.sales()] or [-1]),
             CrmLead.created_at >= m.prev_start, CrmLead.created_at < m.prev_end)
    if not only:
        return await session.scalar(select(func.count(CrmLead.id)).where(*where)) or 0
    rows = (await session.execute(select(CrmLead, User).outerjoin(User, User.id == CrmLead.user_id).where(*where))).all()
    return sum(only.fits(tag(sc, staff, r, u)) for r, u in rows)


async def facts(session: AsyncSession, ctx: Ctx, m: Month, only: Only | None = None) -> Facts:
    only = only or Only()
    pays = list(await session.scalars(select(Payment).where(
        Payment.status == "confirmed", Payment.confirmed_at >= m.prev_start, Payment.confirmed_at < m.end)))
    sc = await crm.load_schema(session, ctx.tz)
    users = {u.id: u for u in await session.scalars(select(User).where(User.role != Role.STUDENT))}
    leads = await _leads(session, ctx, m, users)
    first = {p.student_id for p in pays if p.is_first}
    chan = {uid: ch for uid, ch in (await session.execute(select(CrmLead.user_id, CrmLead.channel).where(
        CrmLead.user_id.in_(first or {-1})).order_by(CrmLead.id.desc()))).all()}
    lessons = list(await session.scalars(select(Lesson).where(Lesson.starts_at >= m.start, Lesson.starts_at < m.end)))
    f = Facts(m=m, pays=[], held=[], prev=[], leads=[x for x in leads if only.fits(x)], all_leads=leads, users=users, chan=chan,
              prev_leads=await _prev_leads(session, sc, m, users, only), lessons=lessons, only=only,
              payer=await tags(session, sc, users, {p.student_id: p.student for p in pays}))
    if only:
        pays = [p for p in pays if _pay_fits(f, sc, p)]
    cur = [p for p in pays if p.confirmed_at >= m.start]
    f.pays, f.held = [p for p in cur if reports.counted(p)], [p for p in cur if not reports.counted(p)]
    f.prev = [p for p in pays if m.prev_start <= p.confirmed_at < m.prev_end and reports.counted(p)]
    f.earlier = await _bought_before(session, {p.student_id for p in cur if p.is_first}, m.start)
    return f


async def _plan(session: AsyncSession, section: str, period: str) -> dict:
    return dict(await get_setting(session, f"exec:{section}:{period}", {}) or {})


# ================================================================ 1. SOTUV
def funnel_of(leads: list[Lead]) -> list[dict]:
    need = {"lead": 0, "contact": 1, "meeting": 3, "offer": 4, "sale": 5}
    n = {k: sum(x.rank >= r for x in leads) for k, r in need.items()}
    return [{"key": k, "name": name, "n": n[k], "pct": K.pct(n[k], n["lead"], 0)} for k, name in FUNNEL]


async def _sales(session: AsyncSession, f: Facts) -> dict:
    m = f.m
    planned = m.monthly and not f.only.deep  # reja oy va menejer bo'yicha qo'yiladi
    plans = await _plan(session, "sales", m.key) if planned else {}
    grid: dict[int, dict[str, int]] = defaultdict(lambda: dict.fromkeys(CH_KEYS, 0))
    daily: dict[str, dict[str, int]] = {d: {} for d in m.days()}
    new: dict[int, set[int]] = defaultdict(set)
    new_rev: dict[int, int] = defaultdict(int)
    for p in f.pays:
        ch, sid = f.channel(p), p.student.sales_id or 0
        sid = sid if sid in f.users else 0
        grid[sid][ch] += p.amount_cents
        v = daily.setdefault(m.day(p.confirmed_at), {})
        v[ch] = v.get(ch, 0) + p.amount_cents
        if _is_new(p):
            new_rev[sid] += p.amount_cents
            if p.student_id not in f.earlier:
                new[sid].add(p.student_id)
    by_seller: dict[int, list[Lead]] = defaultdict(list)
    for x in f.leads:
        by_seller[x.seller if x.seller in f.users else 0].append(x)
    ids = {u.id for u in f.users.values() if u.role == Role.SALES and u.is_active} | {k for k in grid if k} \
        | {k for k in by_seller if k} | {int(k) for k in plans if int(k) in f.users}
    if f.only.seller is not None:
        ids &= {f.only.seller}
    order = sorted(ids, key=lambda i: (-sum(grid[i].values()), f.users[i].full_name))
    rows = []
    for sid in [*order, *([0] if 0 in grid or by_seller.get(0) else [])]:
        pl = {k: int((plans.get(str(sid)) or {}).get(k) or 0) for k in CH_KEYS}
        plan, fact = sum(pl.values()) or None, sum(grid[sid].values())
        fn = {x["key"]: x["n"] for x in funnel_of(by_seller.get(sid, []))}
        cnt = len(new[sid])
        rows.append({"id": sid, "name": f.users[sid].full_name if sid else "Menejer biriktirilmagan",
                     "active": bool(sid and f.users[sid].is_active), **_plan_row(m, plan, fact),
                     "ch": {k: {"plan": pl[k] or None, "fact": grid[sid][k]} for k in CH_KEYS},
                     "funnel": fn, "conv": K.pct(fn["sale"], fn["lead"]), "new": cnt,
                     "avg": new_rev[sid] // cnt if cnt else None})
    plan = sum(r["plan"] or 0 for r in rows) or None
    fact = sum(r["fact"] for r in rows)
    buyers, new_revenue = f.buyers(), sum(p.amount_cents for p in f.fresh())
    cohort = {x.user_id for x in f.leads if x.rank == 5}
    prev = sum(p.amount_cents for p in f.prev)
    return {"plans": planned, "money": True, "total": {**_plan_row(m, plan, fact), "ch": {k: {"plan": sum(r["ch"][k]["plan"] or 0 for r in rows) or None,
                                                             "fact": sum(r["ch"][k]["fact"] for r in rows)} for k in CH_KEYS}},
            "funnel": funnel_of(f.leads), "booked": sum(x.rank >= 2 for x in f.leads),
            "sellers": rows, "daily": [{"day": d, "v": v} for d, v in sorted(daily.items())],
            "new": len(buyers), "new_revenue": new_revenue, "avg": new_revenue // len(buyers) if buyers else None,
            "late_sales": len(buyers - cohort), "won_unpaid": sum(x.won and x.rank < 5 for x in f.leads),
            "held": {"n": len(f.held), "sum": sum(p.amount_cents for p in f.held)},
            "prev": prev, "delta": _delta(fact, prev) if m.passed else None, "channels": [{"key": k, "name": n} for k, n in CHANNELS]}


def own_money(sales: dict, uid: int) -> dict:
    """Sotuv menejeri ko'radigan ko'rinish: lid va konversiya hammaniki, pul (reja, fakt, chek) — faqat o'z qatorida."""
    blank = {**dict.fromkeys(("plan", "fact", "pct", "forecast", "gap", "avg")), "ch": {k: {"plan": None, "fact": None} for k in CH_KEYS}}
    return {**sales, "money": False, "daily": [], "held": {"n": 0, "sum": 0}, **dict.fromkeys(("new_revenue", "avg", "prev", "delta")),
            "total": blank, "sellers": [r if r["id"] == uid else {**r, **blank} for r in sales["sellers"]]}


def no_revenue(v):
    """Tushum va ROI yashirilgan nusxa — reklama puliga ruxsati yo'q xodim uchun (lid, sotuv, CPL va CAC qoladi)."""
    if isinstance(v, list):
        return [no_revenue(x) for x in v]
    if isinstance(v, dict):
        return {k: None if k in ("revenue", "new_revenue", "roi", "weekly") else no_revenue(x) for k, x in v.items()}
    return v


# ================================================================ 2. MARKETING
def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def guess_part(objective: str | None, name: str | None) -> str:
    """Kampaniya byudjetning qaysi qismi: nomida «retarget/qayta» bo'lsa — qayta sotuv, aks holda Meta'dagi maqsadidan."""
    return "resale" if RESALE_RE.search(name or "") else OBJECTIVE_PART.get(objective or "", "sales")


@dataclass
class Spend:
    """Reklama xarajati USD sentda: Meta (kun va reklama bo'yicha) + qo'lda kiritilgan."""
    meta: list[tuple[MetaAdDay, int, str]]  # (qator, usd sent, qism)
    manual: list[AdSpend]
    unconverted: list[str]
    camps: list[dict]


def spend_source(r: MetaAdDay) -> str:
    from .meta_ads import PLATFORM_SOURCE

    return PLATFORM_SOURCE.get(r.platform or "", "Facebook")


async def _spend(session: AsyncSession, ctx: Ctx, d0: date, d1: date, only: Only | None = None) -> Spend:
    from .meta_ads import OBJECTIVES, to_usd_factor

    only = only or Only()
    if only.split:
        return Spend(meta=[], manual=[], unconverted=[], camps=[])
    over = dict(await get_setting(session, "exec:parts", {}) or {})
    accs = list(await session.scalars(select(MetaAdAccount).where(MetaAdAccount.account_id.in_(ctx.config.meta_ad_account_ids or ["-"]))))
    camps = {str(c.get("id")): c for a in accs for c in (a.campaigns or [])}
    factor = {a.account_id: await to_usd_factor(session, a.currency) for a in accs}
    part: dict[str, str] = {}
    meta, seen = [], {}
    for r in await session.scalars(select(MetaAdDay).where(
            MetaAdDay.account_id.in_(list(factor) or ["-"]), MetaAdDay.day >= d0.isoformat(), MetaAdDay.day <= d1.isoformat())):
        cid = r.campaign_id or ""
        if (only.source and spend_source(r) != only.source) or (only.campaign and _norm(r.campaign) != _norm(only.campaign)):
            continue
        if cid not in part:
            c = camps.get(cid) or {}
            auto = guess_part(c.get("objective"), r.campaign or c.get("name"))
            part[cid] = over.get(cid) if over.get(cid) in PART_KEYS else auto
            seen[cid] = {"id": cid, "name": r.campaign or c.get("name") or "—", "part": part[cid], "auto": auto,
                         "objective": OBJECTIVES.get(c.get("objective") or "", c.get("objective") or ""), "spend": 0}
        f = factor.get(r.account_id)
        usd = round((r.spend or 0) * f) if f is not None else 0
        seen[cid]["spend"] += usd
        meta.append((r, usd, part[cid]))
    months = sorted({f"{(d0 + timedelta(days=i)):%Y-%m}" for i in range((d1 - d0).days + 1)})
    manual = list(await session.scalars(select(AdSpend).where(AdSpend.period.in_(months), AdSpend.auto_key.is_(None))
                                        .order_by(AdSpend.id))) if not only.campaign else []
    if only.source:
        manual = [a for a in manual if a.source == only.source]
    return Spend(meta=meta, manual=manual, unconverted=[a.name or a.account_id for a in accs if factor[a.account_id] is None],
                 camps=sorted(seen.values(), key=lambda c: -c["spend"]))


def _mk_row(parts: dict[str, int], leads: int, sales: int, revenue: int = 0) -> dict:
    b = sum(parts.values())
    return {"parts": {k: parts.get(k, 0) for k in PART_KEYS}, "budget": b, "leads": leads,
            "cpl": b // leads if leads and b else None, "sales": sales, "cac": b // sales if sales and b else None,
            "revenue": revenue, "roi": K.pct(revenue - b, b, 0)}


def _week_plan(raw: dict | None, today: date) -> tuple[date, list[int], bool]:
    """Haftalik ROI rejasi: (birinchi dushanba, 15 ta summa, qo'yilganmi). Qo'yilmagan bo'lsa — oxirgi 15 hafta."""
    monday = today - timedelta(days=today.weekday())
    try:
        start = date.fromisoformat(str((raw or {}).get("start")))
        plan = [max(0, int(x or 0)) for x in (raw or {}).get("plan") or []]
    except (TypeError, ValueError):
        start, plan = monday, []
    if not any(plan):
        return monday - timedelta(weeks=WEEKS - 1), [0] * WEEKS, False
    return start - timedelta(days=start.weekday()), (plan + [0] * WEEKS)[:WEEKS], True


async def _marketing(session: AsyncSession, ctx: Ctx, f: Facts) -> dict:
    m = f.m
    sp = await _spend(session, ctx, m.first, m.last, f.only)
    days = {d: {"parts": defaultdict(int), "leads": 0, "sales": set(), "revenue": 0} for d in m.days()}
    undated: dict[str, int] = defaultdict(int)
    for r, usd, part in sp.meta:
        if r.day in days:
            days[r.day]["parts"][part] += usd
    left_out = 0  # oy bo'yicha kiritilgan (sanasiz) xarajat 7/30/90 kunga bo'linmaydi
    for a in sp.manual:
        part = a.part if a.part in PART_KEYS else "sales"
        if a.day in days or m.monthly:
            (days[a.day]["parts"] if a.day in days else undated)[part] += a.amount_cents
        elif not a.day:
            left_out += a.amount_cents
    for x in f.leads:
        days[m.day(x.created)]["leads"] += 1
    first_day: dict[int, str] = {}
    for p in sorted(f.fresh(), key=lambda p: p.confirmed_at):
        d = m.day(p.confirmed_at)
        days[d]["revenue"] += p.amount_cents
        if p.student_id not in f.earlier:
            days[first_day.setdefault(p.student_id, d)]["sales"].add(p.student_id)
    daily = [{"day": d, **_mk_row(v["parts"], v["leads"], len(v["sales"]), v["revenue"])} for d, v in days.items()]
    total_parts: dict[str, int] = defaultdict(int)
    for r in daily:
        for k in PART_KEYS:
            total_parts[k] += r["parts"][k]
    for k, v in undated.items():
        total_parts[k] += v
    total = _mk_row(total_parts, len(f.leads), len(f.buyers()), sum(p.amount_cents for p in f.fresh()))
    p0, p1 = local(m.prev_start, m.tz).date(), local(m.prev_end - timedelta(seconds=1), m.tz).date()
    psp = await _spend(session, ctx, p0, p1, f.only)
    prev_budget = sum(usd for _, usd, _ in psp.meta) + sum(
        a.amount_cents for a in psp.manual if (p0.isoformat() <= a.day <= p1.isoformat() if a.day else m.monthly))
    return {"total": total, "daily": daily, "undated": _mk_row(undated, 0, 0) if undated else None,
            "known": not f.only.split, "left_out": left_out, "sales_funnel": funnel_of(f.leads),
            "weekly": None if f.only else await _weekly(session, ctx, m), "content": _content(f, sp), "camps": sp.camps,
            "parts": [{"key": k, "name": n} for k, n in PARTS], "unconverted": sp.unconverted,
            "meta": bool(ctx.config.meta_ad_account_ids), "prev": {"budget": prev_budget, "leads": f.prev_leads},
            "delta_leads": _delta(len(f.leads), f.prev_leads) if m.passed else None, "delta_budget": _delta(total["budget"], prev_budget) if m.passed else None,
            "sources": (await get_policy(session)).lead_sources}


async def _weekly(session: AsyncSession, ctx: Ctx, m: Month) -> dict:
    """Excel «Page№5»: haftalik byudjet, sotuv, CAC, ROI (summa) = yangi sotuvlar tushumi, ROI %, reja va farq."""
    start, plan, planned = _week_plan(await get_setting(session, "exec:weeks"), m.today)
    end = start + timedelta(weeks=WEEKS) - timedelta(days=1)
    sp = await _spend(session, ctx, start, end)
    wk = lambda d: (d - start).days // 7
    budget = [0] * WEEKS
    undated = 0
    for r, usd, _ in sp.meta:
        budget[wk(date.fromisoformat(r.day))] += usd
    for a in sp.manual:
        d = date.fromisoformat(a.day) if a.day else None
        if d and start <= d <= end:
            budget[wk(d)] += a.amount_cents
        elif not d:
            undated += a.amount_cents
    revenue, buyers = [0] * WEEKS, [set() for _ in range(WEEKS)]
    lo, hi = _day_utc(start, m.tz), _day_utc(end + timedelta(days=1), m.tz)
    pays = [p for p in await session.scalars(select(Payment).where(
        Payment.status == "confirmed", Payment.is_first.is_(True), Payment.confirmed_at >= lo, Payment.confirmed_at < hi)
        .order_by(Payment.confirmed_at)) if reports.counted(p) and _is_new(p)]
    known = await _bought_before(session, {p.student_id for p in pays}, lo)
    for p in pays:
        i = wk(local(p.confirmed_at, m.tz).date())
        revenue[i] += p.amount_cents
        if p.student_id not in known:
            known.add(p.student_id)
            buyers[i].add(p.student_id)
    rows = []
    for i in range(WEEKS):
        a = start + timedelta(weeks=i)
        started = a <= m.today
        b, n, rev = budget[i], len(buyers[i]), revenue[i]
        rows.append({"n": i + 1, "from": a.isoformat(), "to": (a + timedelta(days=6)).isoformat(), "started": started,
                     "now": a <= m.today <= a + timedelta(days=6), "budget": b, "sales": n, "cac": b // n if n and b else None,
                     "revenue": rev, "roi": K.pct(rev - b, b, 0), "plan": plan[i] if planned else None,
                     "gap": rev - plan[i] if planned and started else None})
    b, n, rev = sum(budget), sum(map(len, buyers)), sum(revenue)
    due = sum(r["plan"] or 0 for r in rows if r["started"])
    return {"start": start.isoformat(), "planned": planned, "rows": rows, "undated": undated,
            "total": {"budget": b, "sales": n, "cac": b // n if n and b else None, "revenue": rev, "roi": K.pct(rev - b, b, 0),
                      "plan": sum(plan) if planned else None},
            "due": due if planned else None, "due_gap": rev - due if planned else None}


def _day_utc(d: date, tz: str) -> datetime:
    from datetime import time

    from ..domain.timeutil import local_to_utc

    return local_to_utc(d, time(0, 0), tz)


def _content(f: Facts, sp: Spend) -> list[dict]:
    """Excel «Page№6»: har bir reklama — ko'rish, byudjet, bosish, lid, sotuv, CAC, ROI va marketingning qaysi qismi.
    Lid va sotuv — bizdagi (CRM) lidlarning reklama nomi bo'yicha; shu oyda kelgan lidlar kesimida."""
    rows: dict[tuple[str, str], dict] = {}

    def row(camp: str, ad: str, part: str | None) -> dict:
        return rows.setdefault((_norm(camp), _norm(ad)), {"name": ad or camp or "—", "campaign": camp if ad else "", "part": part,
                                                          "views": 0, "budget": 0, "clicks": 0, "leads": 0, "sales": 0, "revenue": 0})

    for r, usd, part in sp.meta:
        x = row(r.campaign or "", r.ad or "", part)
        x["views"] += r.impressions or 0
        x["clicks"] += r.link_clicks or 0
        x["budget"] += usd
    by_ad: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for k in rows:
        by_ad[k[1]].append(k)
    for lead in f.leads:
        camp, ad = lead.campaign, lead.ad
        k = (_norm(camp), _norm(ad))
        if k not in rows and k[1] and len(by_ad.get(k[1], [])) == 1:
            k = by_ad[k[1]][0]
        x = rows[k] if k in rows and any(k) else (row(camp, ad, None) if any(k) else row("", "", None))
        x["leads"] += 1
        x["sales"] += lead.rank == 5
        x["revenue"] += lead.revenue
    names = dict(PARTS)
    out = []
    for k, x in rows.items():
        b = x["budget"]
        out.append({**x, "name": x["name"] if any(k) else "Reklamasi noma'lum (organik, qo'lda, qo'ng'iroq)", "unknown": not any(k),
                    "part_name": names.get(x["part"] or "", ""), "cac": b // x["sales"] if x["sales"] and b else None,
                    "roi": K.pct(x["revenue"] - b, b, 0)})
    return sorted(out, key=lambda x: (x["unknown"], -x["budget"], -x["leads"]))


# ================================================================ kesimlar: manba, kanal, kurs, kampaniya …
DIMS = ("source", "channel", "campaign", "adset", "ad", "form")


def cut(f: Facts, dim: str) -> list[dict]:
    """Shu davrdagi lidlar bitta belgi bo'yicha: qatorlar yig'indisi voronkadagi songa teng. ``buyers`` va ``new_revenue`` — shu davrda
    to'lagan yangi mijozlar («Yangi sotuv»), ``paid`` — shu davrda kelgan lidlardan to'laganlari."""
    g: dict[str, list[Lead]] = defaultdict(list)
    for x in f.leads:
        g[getattr(x, dim) or NONE].append(x)
    new: dict[str, set[int]] = defaultdict(set)
    rev: dict[str, int] = defaultdict(int)
    for p in f.fresh():
        k = getattr(f.payer[p.student_id], dim) or NONE
        rev[k] += p.amount_cents
        if p.student_id not in f.earlier:
            new[k].add(p.student_id)
    out = []
    for k in {*g, *rev}:
        n = {x["key"]: x["n"] for x in funnel_of(g[k])}
        out.append({"key": k, "leads": n["lead"], "contacted": n["contact"], "booked": sum(x.rank >= 2 for x in g[k]), "trial": n["meeting"],
                    "offer": n["offer"], "paid": n["sale"], "conv": K.pct(n["sale"], n["lead"]), "revenue": sum(x.revenue for x in g[k]),
                    "buyers": len(new[k]), "new_revenue": rev[k]})
    return sorted(out, key=lambda r: (-r["leads"], -r["new_revenue"], r["key"]))


async def by_source(session: AsyncSession, ctx: Ctx, period: str) -> dict:
    """«Xarajat va ROI»: manba bo'yicha byudjet, lid, yangi sotuv, CPL, CAC, ROI. Jami — Marketing hisobotidagi bilan bir xil."""
    m = window(period, ctx.tz)
    f = await facts(session, ctx, m)
    sp = await _spend(session, ctx, m.first, m.last)
    spend: dict[str, int] = defaultdict(int)
    for r, usd, _ in sp.meta:
        spend[spend_source(r)] += usd
    for a in sp.manual:
        spend[a.source] += a.amount_cents
    rows = {r["key"]: r for r in cut(f, "source")}
    blank = {"leads": 0, "booked": 0, "trial": 0, "paid": 0, "conv": None, "buyers": 0, "new_revenue": 0}
    out = []
    for src in {*spend, *rows}:
        r = rows.get(src, blank)
        x = _mk_row({"sales": spend.get(src, 0)}, r["leads"], r["buyers"], r["new_revenue"])
        out.append({"source": src, "spend": x["budget"], "trials": r["trial"], **{k: x[k] for k in ("leads", "cpl", "sales", "cac", "revenue", "roi")},
                    "conv": r["conv"]})
    tot = _mk_row({"sales": sum(spend.values())}, len(f.leads), len(f.buyers()), sum(p.amount_cents for p in f.fresh()))
    return {"rows": sorted(out, key=lambda r: (-r["spend"], -r["leads"], r["source"])),
            "total": {"spend": tot["budget"], **{k: tot[k] for k in ("leads", "cpl", "sales", "cac", "revenue", "roi")}}}


# ================================================================ 3. KPI
DEFAULT_RULES = {"cur": "uzs", "coefs": K.COEFS, "tiers": K.TIERS}


async def kpi_rules(session: AsyncSession) -> dict:
    return {**DEFAULT_RULES, **(await get_setting(session, "exec:kpi_rules", {}) or {})}


async def kpi_configs(session: AsyncSession, period: str) -> dict[str, dict]:
    """Har xodimning KPI sharti: shu oydagi yoki undan oldingi eng oxirgisi (o'tgan oylar hisobi o'zgarib ketmaydi)."""
    out: dict[str, dict] = {}
    for s in await session.scalars(select(Setting).where(Setting.key.like("exec:kpi:%")).order_by(Setting.key)):
        since = s.key.rsplit(":", 1)[1]
        if since <= period:
            for uid, cfg in (s.value or {}).items():
                out[uid] = {**cfg, "since": since} if cfg else {}
    return {k: v for k, v in out.items() if v}


async def _staff_metrics(session: AsyncSession, ctx: Ctx, f: Facts, sales: dict, mk: dict, study: dict) -> dict[str, dict[int, float | None]]:
    """Har bir ko'rsatkichning xodimlar bo'yicha haqiqiy qiymati ($ — dollarda, % — foizda)."""
    m = f.m
    out: dict[str, dict[int, float | None]] = defaultdict(dict)
    usd = lambda c: None if c is None else round(c / 100, 2)
    for r in sales["sellers"]:
        if r["id"]:
            out["conv"][r["id"]] = r["conv"]
            out["avg_check"][r["id"]] = usd(r["avg"])
            out["new_sales"][r["id"]] = r["new"]
    for r in study["teachers"]:
        out["lessons"][r["id"]] = r["done"]
        out["ontime_lessons"][r["id"]] = r["ontime"]
        out["attendance"][r["id"]] = r["attendance"]
        out["rating"][r["id"]] = r["rating"]
    scores: dict[int, list[float]] = defaultdict(list)
    for uid, ai, human in (await session.execute(select(PhoneCall.staff_id, CallReview.score, CallReview.human).join(
            PhoneCall, PhoneCall.id == CallReview.call_id).where(CallReview.status == "done", PhoneCall.started_at >= m.start,
                                                                 PhoneCall.started_at < m.end))).all():
        v = human if human is not None else ai
        if uid and v is not None:
            scores[uid].append(v)
    out["call_score"] = {k: round(sum(v) / len(v), 1) for k, v in scores.items()}
    rev: dict[int, list[bool]] = defaultdict(list)
    for uid, sub, chk in (await session.execute(select(LmsAnswer.reviewed_by_id, LmsAttempt.submitted_at, LmsAnswer.reviewed_at).join(
            LmsAttempt, LmsAttempt.id == LmsAnswer.attempt_id).where(LmsAnswer.reviewed_at >= m.start, LmsAnswer.reviewed_at < m.end))).all():
        if uid and sub:
            rev[uid].append(chk - sub <= timedelta(hours=24))
    out["reviews24"] = {k: round(100 * sum(v) / len(v), 1) for k, v in rev.items()}
    ok: dict[int, int] = defaultdict(int)
    n: dict[int, int] = defaultdict(int)
    for t in await session.scalars(select(Task).where(Task.created_at >= m.start, Task.created_at < m.end, Task.status != "cancelled")):
        if t.status == "done" and t.done_by_id:
            n[t.done_by_id] += 1
            ok[t.done_by_id] += t.due_at is None or t.done_at is None or t.done_at <= t.due_at
        elif t.status == "open" and t.assignee_id and t.due_at and t.due_at < m.now:
            n[t.assignee_id] += 1
    out["tasks"] = {k: round(100 * ok[k] / v, 1) for k, v in n.items()}
    tot = mk["total"]
    everyone = {"retention": study["retention"], "sales_total": usd(sales["total"]["fact"]), "leads": tot["leads"],
                "cpl": usd(tot["cpl"]), "cac": usd(tot["cac"]), "roi": tot["roi"]}
    for k, v in everyone.items():  # butun maktab ko'rsatkichi — kimga berilsa ham bir xil
        out[k] = defaultdict(lambda v=v: v)
    return out


def _score(pairs: list[tuple[float, float]]) -> float | None:
    """KPI balli: indekslarning ulush bo'yicha o'rtachasi (100 — reja to'liq bajarildi). Fakti yo'q ko'rsatkich qo'shilmaydi."""
    w = sum(s for _, s in pairs)
    return round(100 * sum(i * s for i, s in pairs) / w, 1) if w else None


async def _kpi(session: AsyncSession, ctx: Ctx, f: Facts, sales: dict, mk: dict, study: dict) -> dict:
    from .payments import fx_rate

    m = f.m
    rules, cfgs = await kpi_rules(session), await kpi_configs(session, m.key)
    hand = await _plan(session, "kpi_facts", m.key)
    facts = await _staff_metrics(session, ctx, f, sales, mk, study)
    rate = await fx_rate(session)
    uzs = rules["cur"] == "uzs"
    nd = 0 if uzs else 2
    seller = {r["id"]: r for r in sales["sellers"]}
    rows, idx_all = [], []
    for u in sorted(f.users.values(), key=lambda u: (u.role != Role.SALES, u.role, u.full_name)):
        cfg = cfgs.get(str(u.id))
        if not cfg or u.role == Role.OWNER:
            continue
        items: list[dict] = []
        pairs: list[tuple[float, float]] = []
        for i, it in enumerate(cfg.get("items") or []):
            metric = it.get("metric") if it.get("metric") in METRICS else "manual"
            name, unit, lower, _ = METRICS[metric]
            fact = (hand.get(str(u.id)) or {}).get(str(i)) if metric == "manual" else facts[metric].get(u.id) \
                if not isinstance(facts[metric], defaultdict) else facts[metric][u.id]
            idx = K.index(it.get("plan"), fact, lower)
            reward = float(cfg.get("reward") or 0) * float(it.get("share") or 0) / 100
            coef, bonus = K.kpi_bonus(reward, idx, rules["coefs"])
            if idx is not None and it.get("share"):
                pairs.append((idx, float(it["share"])))
            items.append({"name": it.get("name") or name, "metric": metric, "unit": unit or it.get("unit") or "", "lower": lower,
                          "plan": it.get("plan"), "fact": fact, "index": None if idx is None else round(idx * 100, 1), "coef": coef,
                          "share": it.get("share"), "reward": round(reward, nd), "bonus": round(bonus, nd), "manual": metric == "manual"})
        idx_all += pairs
        own = None
        if cfg.get("sales"):
            s = seller.get(u.id) or {"plan": None, "fact": 0}
            pct, bonus = K.sales_bonus(s["plan"], s["fact"], rules["tiers"])
            amount = bonus / 100 * (rate or 0) if uzs else bonus / 100
            own = {"plan": s["plan"], "fact": s["fact"], "done": K.pct(s["fact"], s["plan"]), "pct": pct,
                   "bonus": round(amount, nd), "no_rate": uzs and not rate and bonus > 0}
        fixed = float(cfg.get("fixed") or 0)
        kpi_sum = sum(x["bonus"] for x in items)
        rows.append({"id": u.id, "name": u.full_name, "role": u.role, "active": u.is_active, "photo": ((u.profile or {}).get("photo") or {}).get("file"),
                     "score": _score(pairs), "fixed": round(fixed, nd), "items": items,
                     "own": own, "kpi": round(kpi_sum, nd), "total": round(fixed + kpi_sum + (own["bonus"] if own else 0), nd),
                     "share_ok": round(sum(float(x["share"] or 0) for x in items), 2) == 100, "cfg": cfg})
    rows.sort(key=lambda r: -r["total"])
    have = {r["id"] for r in rows}
    return {"cur": rules["cur"], "rate": rate, "rules": rules, "rows": rows,
            "none": [{"id": u.id, "name": u.full_name, "role": u.role} for u in f.users.values()
                     if u.is_active and u.id not in have and u.role != Role.OWNER],
            "total": {"fixed": round(sum(r["fixed"] for r in rows), nd), "kpi": round(sum(r["kpi"] for r in rows), nd),
                      "own": round(sum(r["own"]["bonus"] for r in rows if r["own"]), nd), "all": round(sum(r["total"] for r in rows), nd)},
            "avg": _score(idx_all),
            "missing": sum(1 for r in rows for x in r["items"] if x["fact"] is None),
            "metrics": [{"key": k, "name": v[0], "unit": v[1], "lower": v[2], "roles": list(v[3])} for k, v in METRICS.items()]}


# ================================================================ 5. TA'LIM
STUDY_PLANS = ("students", "new", "lessons", "attendance", "retention", "practice")


async def _study(session: AsyncSession, ctx: Ctx, f: Facts) -> dict:
    m = f.m
    policy = await get_policy(session)
    plan = await _plan(session, "study", m.key)
    begin, end = await reports.kept_sets(session, m.start, m.end, m.now)
    counts = dict((await session.execute(select(User.status, func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True)).group_by(User.status))).all())
    live = len(end)
    retention = rules.retention_pct(begin, end) if m.passed else None

    by = lambda xs, st: sum(x.status == st for x in xs)
    ls = [x for x in f.lessons if x.status != "cancelled"]
    done, ns, nt = by(ls, "done"), by(ls, "no_show_student"), by(ls, "no_show_teacher")
    daily = {d: {} for d in m.days()}
    for x in ls:
        k = {"done": "done", "no_show_student": "ns", "no_show_teacher": "nt"}.get(x.status)
        d = m.day(x.starts_at)
        if k and d in daily:
            daily[d][k] = daily[d].get(k, 0) + 1

    fb: dict[int, list[int]] = defaultdict(list)
    for tid, sc in (await session.execute(select(Feedback.teacher_id, Feedback.score).where(
            Feedback.created_at >= m.start, Feedback.created_at < m.end))).all():
        fb[tid or 0].append(sc)
    enrs = list(await session.scalars(select(Enrollment).join(User, User.id == Enrollment.student_id).where(
        Enrollment.status == "active", User.is_active.is_(True))))
    pupils: dict[int, set[int]] = defaultdict(set)
    course_n: dict[int, set[int]] = defaultdict(set)
    for e in enrs:
        pupils[e.teacher_id or 0].add(e.student_id)
        course_n[e.course_id].add(e.student_id)
    per: dict[int, list[Lesson]] = defaultdict(list)
    course_ls: dict[int, list[Lesson]] = defaultdict(list)
    c_of = {e.id: e.course_id for e in await session.scalars(select(Enrollment).where(
        Enrollment.id.in_({x.enrollment_id for x in ls if x.enrollment_id} or {-1})))}
    for x in ls:
        per[x.teacher_id].append(x)
        course_ls[c_of.get(x.enrollment_id) or (x.student.course_id if x.student else 0) or 0].append(x)
    teachers = []
    ids = {u.id for u in f.users.values() if u.role == Role.TEACHER and u.is_active} | set(per)
    for tid in ids:
        u, xs = f.users.get(tid), per.get(tid, [])
        d_, s_, t_ = by(xs, "done"), by(xs, "no_show_student"), by(xs, "no_show_teacher")
        late = sum(x.status == "done" and (x.late_min or 0) > policy.late_grace_min for x in xs)
        rs = fb.get(tid, [])
        teachers.append({"id": tid, "name": u.full_name if u else "—", "students": len(pupils.get(tid, ())), "done": d_, "ns": s_, "nt": t_,
                         "late": late, "ontime": K.pct(d_ - late, d_ + t_), "attendance": K.pct(d_, d_ + s_),
                         "rating": round(sum(rs) / len(rs), 1) if rs else None, "rated": len(rs)})
    teachers.sort(key=lambda r: (-r["done"], r["name"]))

    att = (await session.execute(select(LmsAttempt.course_id, LmsAttempt.status, LmsAttempt.percent, LmsAttempt.submitted_at).where(
        LmsAttempt.submitted_at >= m.start, LmsAttempt.submitted_at < m.end))).all()
    prog = dict((await session.execute(select(LmsProgress.course_id, func.count(LmsProgress.id)).where(
        LmsProgress.completed_at >= m.start, LmsProgress.completed_at < m.end).group_by(LmsProgress.course_id))).all())
    waits = list(await session.scalars(select(LmsAttempt.submitted_at).where(LmsAttempt.status == "review")))
    books: dict[int, list[LmsCourse]] = defaultdict(list)
    for c in await session.scalars(select(LmsCourse).where(LmsCourse.status != "archived")):
        books[c.platform_course_id or 0].append(c)
    avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else None
    courses, order = [], {code: i for i, code in enumerate(COURSES)}
    for c in await session.scalars(select(Course).order_by(Course.id)):
        xs, lid = course_ls.get(c.id, []), {b.id for b in books.get(c.id, [])}
        row = {"id": c.id, "name": c.name, "students": len(course_n.get(c.id, ())), "done": by(xs, "done"),
               "attendance": K.pct(by(xs, "done"), by(xs, "done") + by(xs, "no_show_student")),
               "studied": sum(prog.get(i, 0) for i in lid), "works": sum(a[0] in lid for a in att),
               "avg": avg([a[2] for a in att if a[0] in lid and a[1] == "done"])}
        # botdagi 4 ta kurs doim, boshqasi — faqat o'quvchisi yoki darsi bo'lsa
        if (c.active and c.code in COURSES) or row["students"] or row["done"]:
            courses.append((order.get(c.code, len(order)), row))
    courses = [r for _, r in sorted(courses, key=lambda x: (x[0], x[1]["id"]))]
    score = avg([a[2] for a in att if a[1] == "done"])
    new = len(f.buyers())
    planned = len(ls) if m.current else done + ns + nt

    def line(key: str, name: str, fact, unit: str = "", auto: float | None = None, fc: bool = False) -> dict:
        p = plan.get(key) if plan.get(key) not in (None, "") else auto
        fo = m.forecast(fact) if fc and fact is not None else None
        return {"key": key, "name": name, "unit": unit, "plan": p, "auto": plan.get(key) in (None, "") and p is not None,
                "fact": fact, "pct": K.pct(fact, p), "forecast": fo}

    p_done = await session.scalar(select(func.count(Lesson.id)).where(
        Lesson.status == "done", Lesson.starts_at >= m.prev_start, Lesson.starts_at < m.prev_end)) or 0
    ratings = [s for xs in fb.values() for s in xs]
    risk = dict((await session.execute(select(User.risk_level, func.count(User.id)).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_((*StudentStatus.RETAINED, StudentStatus.SUSPENDED)))
        .group_by(User.risk_level))).all())
    return {"risk": {**{k: risk.get(k, 0) for k in ("high", "medium", "low")}, "none": sum(n for k, n in risk.items() if k not in ("high", "medium", "low"))}, "active": counts.get("active", 0), "frozen": counts.get("frozen", 0), "suspended": counts.get("suspended", 0), "live": live,
            "flow": {"begin": len(begin), "came": len(end - begin), "left": len(begin - end), "end": len(end)},
            "retention": retention, "retention_min": policy.retention_threshold_pct,
            "table": [line("students", "Faol o'quvchilar", live), line("new", "Yangi o'quvchilar", new, fc=True),
                      line("lessons", "O'tilgan darslar", done, auto=planned or None, fc=True),
                      line("attendance", "Davomat", K.pct(done, done + ns), "%"),
                      line("retention", "Saqlab qolish (retention)", retention, "%", auto=policy.retention_threshold_pct),
                      line("practice", "Amaliyot o'rtacha natijasi", score, "%")],
            "lessons": {"planned": planned, "done": done, "ns": ns, "nt": nt, "left": by(ls, "scheduled"),
                        "cancelled": len(f.lessons) - len(ls), "attendance": K.pct(done, done + ns), "delta": _delta(done, p_done) if m.passed else None},
            "daily": [{"day": d, "v": v} for d, v in daily.items()], "teachers": teachers, "courses": courses,
            "practice": {"works": len(att), "avg": score, "studied": sum(prog.values()), "waiting": len(waits),
                         "oldest_h": round(max(((m.now - w).total_seconds() / 3600 for w in waits if w), default=0))},
            "rating": avg(ratings), "rated": len(ratings),
            "complaints": await session.scalar(select(func.count(Complaint.id)).where(Complaint.status == "open")) or 0}


# ================================================================ yig'ish
PARTS_ALL = ("sales", "marketing", "kpi", "finance", "study")


async def build(session: AsyncSession, ctx: Ctx, period: str | None = None, now: datetime | None = None, *,
                parts: tuple[str, ...] = PARTS_ALL, only: Only | None = None) -> dict:
    """``parts`` — kerakli ko'rsatkichlar (bosh sahifa — hammasi, bo'lim — faqat o'ziniki). KPI, Moliya va Ta'lim — faqat oy bo'yicha."""
    m = window(period, ctx.tz, now)
    if not m.monthly and {"kpi", "finance", "study"} & set(parts):
        raise ValueError("Bu bo'lim oy bo'yicha hisoblanadi")
    f = await facts(session, ctx, m, only)
    return {"month": m.json(), **await blocks(session, ctx, f, parts)}


async def blocks(session: AsyncSession, ctx: Ctx, f: Facts, parts: tuple[str, ...]) -> dict:
    need = lambda *xs: any(x in parts for x in xs)
    sales = await _sales(session, f) if need("sales", "kpi", "finance") else {}
    mk = await _marketing(session, ctx, f) if need("marketing", "kpi", "finance") else {}
    study = await _study(session, ctx, f) if need("study", "kpi") else {}
    out = {"sales": sales, "marketing": mk, "study": study}
    if need("kpi"):
        out["kpi"] = await _kpi(session, ctx, f, sales, mk, study)
    if need("finance"):
        out["finance"] = await exec_finance.build(session, ctx, f, sales, mk)
    return {k: out[k] for k in PARTS_ALL if k in parts}


# ================================================================ reja va KPI shartini saqlash (rahbar)
def _num(v, name: str, lo: float = 0, hi: float = 1e13) -> float | None:
    s = str(v if v is not None else "").replace(" ", "").replace("\u00a0", "").replace(",", ".")
    if not s:
        return None
    try:
        x = float(s)
    except ValueError:
        raise ValueError(f"{name}: raqam yozing") from None
    if not lo <= x <= hi:  # nan ham shu yerda to'xtaydi
        raise ValueError(f"{name}: {lo:g} dan {hi:g} gacha bo'lsin")
    return x


def _cents(v, name: str) -> int:
    return round((_num(v, name, hi=1e7) or 0) * 100)


async def save_plan(session: AsyncSession, actor: User, section: str, period: str, body: dict) -> None:
    reports.period_bounds(period, "UTC")
    vals = body.get("values")
    if section not in ("sales", "finance", "study") or not isinstance(vals, dict):
        raise ValueError("Reja noto'g'ri")
    if section == "sales":
        staff = {str(i) for i in await session.scalars(select(User.id).where(User.role != Role.STUDENT))}
        out: dict = {}
        for uid, chs in vals.items():
            if uid not in staff:
                raise ValueError("Xodim topilmadi")
            if row := {k: c for k in CH_KEYS if (c := _cents(dict(chs or {}).get(k), dict(CHANNELS)[k]))}:
                out[uid] = row
    elif section == "finance":
        # bo'sh — belgilanmagan (o'zi hisoblanadi), 0 — rostdan nol
        out = {}
        for k, n, unit in exec_finance.PLANS:
            v = _num(vals.get(k), n, hi=100 if unit == "%" else 1e7)
            if v is not None:
                out[k] = round(v * 100) if unit == "$" else int(v) if unit == "ta" else v
    else:
        out = {k: v for k in STUDY_PLANS
               if (v := _num(vals.get(k), "Reja", hi=100 if k in ("attendance", "retention", "practice") else 1e6)) is not None}
    await put_setting(session, f"exec:{section}:{period}", out, actor)
    await audit(session, actor, "exec.plan", "settings", None, {"section": section, "period": period})


async def save_weeks(session: AsyncSession, actor: User, body: dict) -> None:
    try:
        start = date.fromisoformat(str(body.get("start") or ""))
    except ValueError:
        raise ValueError("Boshlanish sanasini tanlang") from None
    raw = body.get("plan")
    if not isinstance(raw, list) or len(raw) != WEEKS:
        raise ValueError(f"{WEEKS} haftalik reja kerak")
    plan = [_cents(x, f"{i + 1}-hafta") for i, x in enumerate(raw)]
    await put_setting(session, "exec:weeks", {"start": (start - timedelta(days=start.weekday())).isoformat(), "plan": plan}, actor)
    await audit(session, actor, "exec.weeks", "settings", None, {"sum": sum(plan)})


async def save_parts(session: AsyncSession, actor: User, body: dict) -> None:
    """Kampaniya → byudjet qismi. Bo'sh qiymat — yana o'zi aniqlaydi."""
    vals = body.get("values")
    if not isinstance(vals, dict) or len(vals) > 500:
        raise ValueError("Ma'lumot noto'g'ri")
    out = dict(await get_setting(session, "exec:parts", {}) or {})
    for cid, part in vals.items():
        if part in PART_KEYS:
            out[str(cid)[:32]] = part
        else:
            out.pop(str(cid), None)
    await put_setting(session, "exec:parts", out, actor)
    await audit(session, actor, "exec.parts", "settings", None, {"n": len(vals)})


async def save_kpi(session: AsyncSession, actor: User, period: str, body: dict) -> None:
    """Xodimning KPI sharti — shu oydan boshlab amal qiladi (oldingi oylar hisobi o'zgarmaydi)."""
    reports.period_bounds(period, "UTC")
    u = await session.get(User, int(body.get("user_id") or 0))
    if u is None or u.role in (Role.STUDENT, Role.OWNER):
        raise ValueError("Xodim topilmadi")
    if body.get("off"):
        cfg: dict = {}
    else:
        items = []
        for i, it in enumerate((body.get("items") or [])[:3]):
            metric = it.get("metric")
            if not metric:
                continue
            if metric not in METRICS:
                raise ValueError("Ko'rsatkich noto'g'ri")
            share, plan = _num(it.get("share"), f"KPI {i + 1} ulushi", hi=100) or 0, _num(it.get("plan"), f"KPI {i + 1} rejasi")
            if share and not plan:
                raise ValueError(f"KPI {i + 1}: rejani yozing")
            items.append({"metric": metric, "name": str(it.get("name") or "").strip()[:120], "plan": plan, "share": share})
        total = sum(x["share"] for x in items)
        if items and round(total, 2) != 100:
            raise ValueError(f"KPI ulushlari yig'indisi 100% bo'lishi kerak — hozir {total:g}%")
        cfg = {"fixed": _num(body.get("fixed"), "Oylik") or 0, "reward": _num(body.get("reward"), "KPI mukofoti") or 0, "items": items,
               "sales": bool(body.get("sales"))}
        if items and not cfg["reward"]:
            raise ValueError("Hamma KPI bajarilsa beriladigan summani yozing")
    key = f"exec:kpi:{period}"
    cur = dict(await get_setting(session, key, {}) or {})
    cur[str(u.id)] = cfg
    await put_setting(session, key, cur, actor)
    facts = body.get("facts")
    if isinstance(facts, dict):
        await _save_facts(session, actor, period, u, facts)
    await audit(session, actor, "exec.kpi", "user", u.id, {"period": period, "off": not cfg})


async def _save_facts(session: AsyncSession, actor: User, period: str, u: User, facts: dict) -> None:
    key = f"exec:kpi_facts:{period}"
    cur = dict(await get_setting(session, key, {}) or {})
    cur[str(u.id)] = {str(i): v for i in range(3) if (v := _num(facts.get(str(i)), f"KPI {i + 1} fakti")) is not None}
    await put_setting(session, key, cur, actor)


def _steps(raw, name: str, hi: float) -> list[list[float | None]]:
    """Pog'onali jadval: chegaralar o'sib borishi shart, oxirgisi cheksiz bo'lishi mumkin."""
    if not isinstance(raw, list) or not 2 <= len(raw) <= 12:
        raise ValueError(f"{name}: 2–12 qator bo'lsin")
    out: list[list[float | None]] = []
    for i, row in enumerate(raw):
        top, val = (row + [None, None])[:2] if isinstance(row, list) else (None, None)
        t = _num(top, name, hi=1e4)
        if t is None and i != len(raw) - 1:
            raise ValueError(f"{name}: chegarani yozing")
        if out and t is not None and out[-1][0] is not None and t <= out[-1][0]:
            raise ValueError(f"{name}: chegaralar o'sib borishi kerak")
        out.append([t, _num(val, name, hi=hi) or 0])
    return out


async def save_fin_rules(session: AsyncSession, actor: User, body: dict) -> None:
    """Moliya: holat chegaralari va choralarning ehtimoli (foizda)."""
    val: dict = {}
    for k, n in (("ok", "«Yaxshi» chegarasi"), ("warn", "«Ehtiyot» chegarasi"), ("low", "Past marja"), ("good", "Yaxshi marja")):
        if (v := _num(body.get(k), n, hi=100)) is None:
            raise ValueError(f"{n}: foiz yozing")
        val[k] = v
    if not val["ok"] < val["warn"] or not val["low"] < val["good"]:
        raise ValueError("Chegaralar o'sish tartibida bo'lsin")
    p = body["p"] if isinstance(body.get("p"), dict) else {}
    if not p:
        raise ValueError("Ehtimollarni yozing")
    val["p"] = {k: v for k, n in exec_finance.P_NAMES.items() if (v := _num(p.get(k), n, hi=100)) is not None}
    await put_setting(session, "exec:fin_rules", val, actor)
    await audit(session, actor, "exec.fin_rules", "settings", None, val)


async def save_rules(session: AsyncSession, actor: User, body: dict) -> None:
    if body.get("section") == "finance":
        return await save_fin_rules(session, actor, body)
    cur = body.get("cur")
    if cur not in ("uzs", "usd"):
        raise ValueError("Valyutani tanlang")
    val = {"cur": cur, "coefs": _steps(body.get("coefs"), "Koeffitsient", 10), "tiers": _steps(body.get("tiers"), "Shaxsiy savdo foizi", 100)}
    await put_setting(session, "exec:kpi_rules", val, actor)
    await audit(session, actor, "exec.rules", "settings", None, {"cur": cur})
