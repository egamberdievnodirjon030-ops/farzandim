"""Botda sinov darsiga o'zi yozilish («Sinov darsi uchun savolnoma»).

/start → til → raqam (lid «Yangi lid» bo'lib ochiladi) → kurs → daraja → shtat → bo'sh vaqtlar (shahar vaqti bilan)
→ tanlaydi → sinov darsi darhol band qilinadi (lid «Sinov darsi belgilandi» ga o'tadi) → «qaysi vaziyatda kerak».

Vaqt qoidalari (hammasi siyosatda): o'qituvchi shu yo'nalish va dars tilida dars beradi, profili to'liq, o'sha
vaqtda bo'sh (dars/sinov + 10 daqiqa tanaffus), kunlik sinov limiti to'lmagan; vaqt o'quvchi shahrida 07:00–22:00,
hozirdan ≥3 soat keyin va ≤3 kun ichida. Bir nechta o'qituvchi bo'sh bo'lsa — shu hafta sinovi eng kami.
Zonalar faqat IANA (America/New_York, …) orqali — qo'lda soat qo'shib-ayirish yo'q.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import local, utcnow
from ..i18n import t
from ..models import BotVisit, Course, Lesson, Role, StudentStatus, TrialForm, User
from ..textutil import esc
from . import profile as P
from .core import Ctx, audit, get_policy, notify, set_student_status, users_with_role

TZ = P.TZ  # o'qituvchilar ish vaqti — Toshkent
COURSES = ["general", "truck", "citizenship", "nursing"]  # botdagi tartib
COURSE_STAFF = {"general": "General English", "truck": "English for Truck Drivers",
                "citizenship": "English for U.S Citizenship", "nursing": "English for Nursing"}


async def course_choices(session: AsyncSession) -> list[tuple[str, str]]:
    """Botdagi kurslar — ilovadagi katalog bilan bir xil: o'sha nom (Course.name), o'sha tartib; nofaol yoki
    katalogda yashirilgan kurs botda ham chiqmaydi."""
    rows = {c.code: c for c in await session.scalars(select(Course).where(Course.code.in_(COURSES)))}
    out = []
    for code in COURSES:
        c = rows.get(code)
        if c is None:
            out.append((code, COURSE_STAFF[code]))
        elif c.active and not (c.info or {}).get("hidden"):
            out.append((code, c.name))
    return out


async def course_name(session: AsyncSession, code: str | None) -> str:
    if not code:
        return "—"
    c = await session.scalar(select(Course).where(Course.code == code))
    return c.name if c is not None else COURSE_STAFF.get(code, code)


LEVELS = ["none", "beginner", "intermediate", "good"]
LEVEL_STAFF = {"none": "Umuman bilmaydi", "beginner": "Boshlang'ich", "intermediate": "O'rta",
               "good": "Yaxshi, erkin gaplashadi"}
# Tugmalar: Eastern · Central · Mountain (Arizona alohida — yozgi vaqtga o'tmaydi) · Pacific
STATE_ROWS = [["NY", "PA", "OH", "FL"], ["IL", "TX", "TN"], ["CO", "UT"], ["AZ"], ["CA", "WA"]]
STATE_LABEL = {"NY": "New York", "PA": "Pennsylvania", "OH": "Ohio", "FL": "Florida", "IL": "Illinois", "TX": "Texas",
               "TN": "Tennessee", "CO": "Colorado", "UT": "Utah", "AZ": "Arizona", "CA": "California",
               "WA": "Washington"}
ZONE_NAME = {"America/New_York": "Eastern", "America/Chicago": "Central", "America/Denver": "Mountain",
             "America/Phoenix": "Arizona", "America/Los_Angeles": "Pacific"}
LANG_STAFF = {"uz": "O'zbekcha", "ru": "Ruscha", "en": "Inglizcha"}
OPEN_STEPS = ("lang", "contact", "course", "level", "state", "state_text", "slots")
STALL_AFTER = timedelta(minutes=30)

WD = {"uz": ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"],
      "ru": ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"],
      "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}
MON = {"uz": ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentyabr", "oktyabr", "noyabr",
              "dekabr"],
       "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
              "ноября", "декабря"],
       "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]}


# ================================================================ formatlash
def hm(dt: datetime, lang: str) -> str:
    if lang == "en":
        h = dt.hour % 12 or 12
        return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"
    return f"{dt.hour:02d}:{dt.minute:02d}"


def day_text(dt: datetime, lang: str) -> str:
    """«Payshanba, 18-dekabr» / «четверг, 18 декабря» / «Thursday, December 18»."""
    lang = lang if lang in WD else "uz"
    wd, m = WD[lang][dt.weekday()], MON[lang][dt.month - 1]
    if lang == "uz":
        return f"{wd}, {dt.day}-{m}"
    if lang == "ru":
        return f"{wd}, {dt.day} {m}"
    return f"{wd}, {m} {dt.day}"


def slot_label(dt: datetime, lang: str, today: date) -> str:
    """Tugma: «Ertaga, 18:00», «Payshanba, 10:00»."""
    lang = lang if lang in WD else "uz"
    d = (dt.date() - today).days
    head = t("bk_today", lang) if d == 0 else t("bk_tomorrow", lang) if d == 1 else WD[lang][dt.weekday()]
    return f"{head}, {hm(dt, lang)}"


def zone_short(tz: str | None) -> str:
    return ZONE_NAME.get(tz or "", (tz or "").split("/")[-1].replace("_", " "))


def state_name(code: str | None) -> str:
    return STATE_LABEL.get(code or "", code or "—")


# ================================================================ anketa
async def form_of(session: AsyncSession, tg_id: int) -> TrialForm | None:
    return await session.scalar(select(TrialForm).where(TrialForm.tg_id == tg_id).order_by(TrialForm.id.desc()).limit(1))


async def form_of_student(session: AsyncSession, student_id: int) -> TrialForm | None:
    return await session.scalar(select(TrialForm).where(TrialForm.user_id == student_id)
                                .order_by(TrialForm.id.desc()).limit(1))


async def enabled(session: AsyncSession) -> bool:
    return bool((await get_policy(session)).bot_self_booking)


async def new_form(session: AsyncSession, tg_id: int, *, user: User | None = None, visit_id: int | None = None,
                   now: datetime | None = None) -> TrialForm:
    now = now or utcnow()
    f = TrialForm(tg_id=tg_id, user_id=user.id if user else None, visit_id=visit_id, lang=(user.lang if user else "uz"),
                  step="lang", created_at=now, updated_at=now)
    session.add(f)
    await session.flush()
    return f


def touch(f: TrialForm, step: str | None = None, now: datetime | None = None) -> None:
    if step:
        f.step = step
    f.updated_at = now or utcnow()


async def wants_booking(session: AsyncSession, st: User) -> bool:
    """Anketa kimga: yangi lid (sinov darsi hali yo'q). Faol o'quvchi, rozi bo'lgan va h.k. — yo'q."""
    if st.role != Role.STUDENT or st.status not in (None, StudentStatus.LEAD):
        return False
    return not await session.scalar(select(Lesson.id).where(
        Lesson.student_id == st.id, Lesson.kind == "trial", Lesson.status.in_(("scheduled", "in_progress"))).limit(1))


async def apply_answers(session: AsyncSession, f: TrialForm, st: User) -> None:
    """Anketa javoblari o'quvchi kartasiga: kurs, daraja, shtat va zona, til."""
    if f.course:
        c = await session.scalar(select(Course).where(Course.code == f.course))
        if c is not None:
            st.course_id = c.id
    if f.level:
        st.level = LEVEL_STAFF.get(f.level, f.level)[:32]
    if f.state and len(f.state) == 2:
        st.state = f.state
    if f.tz:
        st.tz = f.tz
    st.lang = f.lang or st.lang
    if f.situation:
        st.goal = f.situation[:200]


def summary_lines(f: TrialForm, st: User | None) -> list[str]:
    return [x for x in (
        f"👤 {st.full_name}" if st else None,
        f"🎯 Yo'nalish: {COURSE_STAFF.get(f.course or '', '—')}",
        f"📊 Daraja: {LEVEL_STAFF.get(f.level or '', '—')}",
        f"🗣 Dars tili: {LANG_STAFF.get(f.lang, f.lang)}",
        f"📍 Shtat: {state_name(f.state)}" + (f" ({zone_short(f.tz)})" if f.tz else ""),
    ) if x]


# ================================================================ bo'sh vaqtlar
@dataclass
class Slot:
    start: datetime  # UTC (naive)
    teacher_id: int


async def eligible_teachers(session: AsyncSession, course: str | None, lang: str, relaxed: bool = False) -> list[User]:
    """Shu yo'nalish va dars tilida dars beradigan, faol, profili to'liq (siyosat yoqilgan bo'lsa) o'qituvchilar.

    ``relaxed`` — aniq mos o'qituvchi topilmasa: profilda yo'nalish yoki dars tili (ixtiyoriy maydonlar) hali
    belgilanmagan o'qituvchi «hammasiga» mos hisoblanadi. Belgilangan, lekin boshqa yo'nalish/til — chiqarilmaydi.
    Majburiy maydonlari to'ldirilmagan o'qituvchiga sinov biriktirilmaydi (siyosat yoqilgan bo'lsa)."""
    need_full = await P.required(session)
    rows = await session.scalars(select(User).where(User.role == Role.TEACHER, User.is_active.is_(True)))
    out = []
    for u in rows:
        d = P.data(u)
        dirs, langs = d.get("directions") or [], d.get("lesson_langs") or []
        if relaxed:
            if (dirs and course not in dirs) or (langs and lang not in langs):
                continue
        elif course not in dirs or lang not in langs:
            continue
        if need_full and not P.summary(u)["complete"]:
            continue
        out.append(u)
    return out


async def eligible_teachers_any(session: AsyncSession, course: str | None, lang: str) -> bool:
    """Yo'nalish/til bo'yicha mos o'qituvchi bormi (profil to'liqligidan qat'i nazar) — sababni aytish uchun."""
    rows = await session.scalars(select(User).where(User.role == Role.TEACHER, User.is_active.is_(True)))
    for u in rows:
        d = P.data(u)
        dirs, langs = d.get("directions") or [], d.get("lesson_langs") or []
        if not ((dirs and course not in dirs) or (langs and lang not in langs)):
            return True
    return False


def _week(d: date) -> date:
    return d - timedelta(days=d.weekday())


async def free_slots(session: AsyncSession, f: TrialForm, now: datetime | None = None,
                     exclude_lesson: int | None = None) -> list[Slot]:
    """Hamma mos boshlanish vaqtlari (har biri uchun eng mos o'qituvchi), vaqt bo'yicha tartibda.

    Navbat: aniq mos o'qituvchilar (``trial_max_days`` kun, keyin 7 kun) → profili to'ldirilmaganlar ham
    (``eligible_teachers(relaxed=True)``). O'quvchiga menejerni kutmasdan tanlash uchun imkon qoldiramiz."""
    now = now or utcnow()
    p = await get_policy(session)
    if not f.tz or not f.course:
        return []
    for relaxed in (False, True):
        teachers = await eligible_teachers(session, f.course, f.lang, relaxed=relaxed)
        if not teachers:
            continue
        for days in sorted({p.trial_max_days, max(p.trial_max_days, 7)}):
            found = await _slots(session, f, p, teachers, now, now + timedelta(days=days), exclude_lesson)
            if found:
                return found
    return []


async def _slots(session: AsyncSession, f: TrialForm, p, teachers: list[User], now: datetime, hi: datetime,
                 exclude_lesson: int | None) -> list[Slot]:
    mins, gap = p.trial_minutes, p.trial_gap_min
    lo = now + timedelta(hours=p.trial_min_lead_hours)
    ids = [u.id for u in teachers]
    rows = list(await session.scalars(select(Lesson).where(
        Lesson.teacher_id.in_(ids), Lesson.status.in_(("scheduled", "in_progress", "done")),
        Lesson.starts_at >= lo - timedelta(days=8), Lesson.starts_at <= hi + timedelta(days=1))))
    busy: dict[int, list[tuple[datetime, datetime]]] = {i: [] for i in ids}
    per_day: dict[tuple[int, date], int] = {}
    trials_day: dict[tuple[int, date], int] = {}
    trials_week: dict[tuple[int, date], int] = {}
    for les in rows:
        if les.id == exclude_lesson:
            continue
        d = local(les.starts_at, TZ).date()
        if les.status != "done":
            busy[les.teacher_id].append((les.starts_at, les.starts_at + timedelta(minutes=les.duration_min or 60)))
        per_day[(les.teacher_id, d)] = per_day.get((les.teacher_id, d), 0) + 1
        if les.kind == "trial":
            trials_day[(les.teacher_id, d)] = trials_day.get((les.teacher_id, d), 0) + 1
            trials_week[(les.teacher_id, _week(d))] = trials_week.get((les.teacher_id, _week(d)), 0) + 1
    win_lo, win_hi = p.trial_local_from * 60, p.trial_local_to * 60
    best: dict[datetime, User] = {}
    first_day, last_day = local(lo, TZ).date() - timedelta(days=1), local(hi, TZ).date()
    for u in teachers:
        limit_trials = int(P.value(u, "max_trials") or 3)
        limit_day = u.max_lessons_day or p.teacher_max_lessons_day
        d = first_day
        while d <= last_day:
            for ws, we in P.windows(u, d):
                s = max(ws, lo)
                s = s.replace(second=0, microsecond=0)
                if s.minute % 30:
                    s += timedelta(minutes=30 - s.minute % 30)
                while s + timedelta(minutes=mins) <= we and s <= hi:
                    e = s + timedelta(minutes=mins)
                    sl = local(s, f.tz)
                    m0 = sl.hour * 60 + sl.minute
                    td = local(s, TZ).date()
                    ok = (win_lo <= m0 and m0 + mins <= win_hi
                          and trials_day.get((u.id, td), 0) < limit_trials
                          and (not limit_day or per_day.get((u.id, td), 0) < limit_day)
                          and not any(bs - timedelta(minutes=gap) < e and s < be + timedelta(minutes=gap)
                                      for bs, be in busy[u.id]))
                    if ok:
                        cur = best.get(s)
                        wk = _week(td)
                        if cur is None or (trials_week.get((u.id, wk), 0), u.id) < (trials_week.get((cur.id, wk), 0), cur.id):
                            best[s] = u
                    s += timedelta(minutes=30)
            d += timedelta(days=1)
    return [Slot(s, best[s].id) for s in sorted(best)]


def pick_display(slots: list[Slot], tz: str, n: int = 6) -> list[Slot]:
    """3–6 ta tanlov: har kundan ko'pi bilan 2 ta (birinchisi va o'rtasidagisi), vaqt bo'yicha."""
    by_day: dict[date, list[Slot]] = {}
    for s in slots:
        by_day.setdefault(local(s.start, tz).date(), []).append(s)
    chosen: list[Slot] = []
    for day in sorted(by_day):
        lst = by_day[day]
        picks = [lst[0]]
        if len(lst) > 1:
            mid = lst[len(lst) // 2]
            if (mid.start - lst[0].start) < timedelta(hours=2):
                mid = lst[-1]
            if mid is not lst[0]:
                picks.append(mid)
        chosen += picks
    chosen = sorted(chosen, key=lambda s: s.start)[:n]
    if len(chosen) < 3:  # kam kun — qolganlaridan to'ldiramiz
        rest = [s for s in slots if s not in chosen]
        step = max(1, len(rest) // (3 - len(chosen) + 1))
        chosen = sorted(chosen + rest[step - 1::step][:3 - len(chosen)], key=lambda s: s.start)
    return chosen


# ================================================================ band qilish
async def _lock(session: AsyncSession, teacher_id: int) -> None:
    """Postgres: bir o'qituvchiga bir vaqtda faqat bitta band qilish (ikki o'quvchi bir vaqtni ololmaydi)."""
    if session.bind.dialect.name == "postgresql":
        await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": 7_300_000 + teacher_id})


async def book(session: AsyncSession, ctx: Ctx, f: TrialForm, start: datetime, now: datetime | None = None,
               ask_situation: bool = True) -> Lesson | None:
    """Tanlangan vaqtni band qiladi. None — vaqt band bo'lib qoldi (yangi ro'yxat ko'rsatiladi)."""
    from .lessons import conflicts

    now = now or utcnow()
    st = await session.get(User, f.user_id) if f.user_id else None
    if st is None:
        return None
    old = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    slot = next((s for s in await free_slots(session, f, now, exclude_lesson=old.id if old else None)
                 if s.start == start), None)
    if slot is None:
        return None
    teacher = await session.get(User, slot.teacher_id)
    await _lock(session, teacher.id)
    p = await get_policy(session)
    span = p.trial_minutes + 2 * p.trial_gap_min  # tanaffus bilan tekshiramiz
    clash = await conflicts(session, teacher.id, st.id, [start - timedelta(minutes=p.trial_gap_min)], span,
                            exclude_ids={old.id} if old else None)
    if clash:
        return None
    if old is not None and old.status == "scheduled":  # «Vaqtni o'zgartirish»: eski vaqt bo'shaydi
        await _cancel_old(session, old, st, now)
    les = Lesson(student_id=st.id, teacher_id=teacher.id, kind="trial", starts_at=start, duration_min=p.trial_minutes,
                 note="Bot orqali (o'quvchi o'zi tanladi)", created_at=now)
    session.add(les)
    await apply_answers(session, f, st)
    await set_student_status(session, st, StudentStatus.TRIAL)
    # «Bog'lanildi» va «Ma'lumot berildi» bosqichlari o'tgan hisoblanadi. ``claimed_at`` qo'yilmaydi: lidni hali hech bir
    # xodim olmagan — u CRM'da qabul qilinguncha «Saralanmagan»da turadi (crm_inbox.take_claimed)
    st.contacted_at = st.contacted_at or now
    st.reached_at = st.reached_at or now
    await session.flush()
    f.lesson_id, f.teacher_id, f.booked_at = les.id, teacher.id, now
    f.teacher_ack_at = f.teacher_no_at = f.teacher_nudged_at = None
    f.rem24_at = f.confirmed_at = f.rem24_task_at = f.rem1_at = None
    touch(f, "done" if f.situation or not ask_situation else "situation", now)
    await audit(session, st, "trial.self_book", "lesson", les.id, {"teacher": teacher.id, "form": f.id})
    await _close_lead_tasks(session, st)
    await _visit_done(session, f, st, now)
    await teacher_card(session, ctx, f, les, st, teacher)
    when = f"{local(start, TZ):%d.%m %H:%M} (Toshkent)"
    text_ = (f"🤖 <b>Bot orqali sinov darsi</b>: {esc(st.full_name)}"
             + (f" (@{esc(st.tg_username)})" if st.tg_username else "") + f"\n📞 {esc(st.phone or '—')}\n🕒 {when}\n"
             f"👩‍🏫 {esc(teacher.full_name)}\n" + esc("\n".join(summary_lines(f, None))))
    for u in await users_with_role(session, Role.SALES):
        await notify(session, u, text_, dedup=f"bkbook:{les.id}")
    return les


async def _cancel_old(session: AsyncSession, old: Lesson, st: User, now: datetime) -> None:
    old.status = "cancelled"
    old.note = ((old.note or "") + " · o'quvchi botda vaqtni o'zgartirdi").strip(" ·")[:500]
    tch = await session.get(User, old.teacher_id)
    await notify(session, tch, f"❌ <b>Sinov darsi bekor</b>: {esc(st.full_name)} — "
                               f"{local(old.starts_at, TZ):%d.%m %H:%M} (Toshkent). O'quvchi boshqa vaqt tanladi.",
                 dedup=f"bkcancel:{old.id}")
    await audit(session, st, "trial.self_cancel", "lesson", old.id, {})


async def release(session: AsyncSession, f: TrialForm, now: datetime | None = None) -> None:
    """«Vaqtni o'zgartirish» bosildi: eski dars darhol bekor (vaqt bo'shaydi), o'qituvchiga xabar."""
    now = now or utcnow()
    les = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    st = await session.get(User, f.user_id) if f.user_id else None
    if les is not None and st is not None and les.status == "scheduled":
        await _cancel_old(session, les, st, now)
        await set_student_status(session, st, StudentStatus.LEAD)
    f.lesson_id = f.teacher_id = f.booked_at = None
    touch(f, "slots", now)


async def _close_lead_tasks(session: AsyncSession, st: User) -> None:
    from .tasks import close_by_ref

    await close_by_ref(session, f"lead:{st.id}:new", None, "O'quvchi botda sinov darsiga o'zi yozildi")
    await close_by_ref(session, f"bk:{st.id}", None, "O'quvchi botda sinov darsiga o'zi yozildi")


async def _visit_done(session: AsyncSession, f: TrialForm, st: User | None, now: datetime) -> None:
    """Reklamadan kelgan bo'lsa — voronka statistikasi uchun tashrif «to'ldirdi» bo'ladi (anketa javoblari bilan)."""
    if not f.visit_id:
        return
    v = await session.get(BotVisit, f.visit_id)
    if v is None:
        return
    v.answers = {**(v.answers or {}), "Kurs": await course_name(session, f.course),
                 "Daraja": LEVEL_STAFF.get(f.level or "", "—"), "Shtat": state_name(f.state)}
    v.done_at = v.done_at or now
    if v.state == "contact":
        v.state = "done"
    v.notified_at = v.notified_at or now  # sotuvga xabarni bot oqimi o'zi yuboradi


async def to_manager(session: AsyncSession, ctx: Ctx, f: TrialForm, reason: str, now: datetime | None = None,
                     note: str | None = None) -> None:
    """Menejerga topshirish (boshqa vaqt kerak / mos vaqt yo'q / shtat noma'lum). Lid «Yangi lid» da qoladi."""
    from .tasks import create_task

    now = now or utcnow()
    st = await session.get(User, f.user_id) if f.user_id else None
    f.manager_reason = reason
    touch(f, "manager", now)
    if st is None:
        return
    await apply_answers(session, f, st)
    why = {"other_time": "Taklif qilingan vaqtlar to'g'ri kelmadi — qulay vaqtni kelishing",
           "no_slot": f"Botda mos bo'sh vaqt topilmadi: {await no_slot_reason(session, f)} — vaqtni kelishing",
           "other_state": f"Shtat aniqlanmadi («{note or ''}») — shtat va vaqtni aniqlang",
           "stalled": "Anketani oxirigacha to'ldirmadi — qo'ng'iroq qiling"}.get(reason, reason)
    body = "\n".join([f"Telefon: {st.phone or '—'}", *summary_lines(f, None), why])
    await create_task(session, ctx, title=f"Sinov vaqtini kelishish: {st.full_name}", body=body, group="B",
                      kind="trial_booking", assignee_role=Role.SALES, student_id=st.id, ref=f"bk:{st.id}",
                      dedup_key=f"bk:{f.id}:{reason}", now=now)
    await _visit_done(session, f, st, now)


async def no_slot_reason(session: AsyncSession, f: TrialForm) -> str:
    """Nega bo'sh vaqt chiqmadi — menejer va rahbar nimani to'g'rilashini bilsin."""
    course = await course_name(session, f.course)
    lang = LANG_STAFF.get(f.lang, f.lang)
    teachers = await eligible_teachers(session, f.course, f.lang, relaxed=True)
    if not teachers:
        if await P.required(session) and await eligible_teachers_any(session, f.course, f.lang):
            return ("mos o'qituvchilarning profilida majburiy ma'lumotlar to'ldirilmagan "
                    "(F.I.Sh, tug'ilgan sana, telefon, Telegram, sertifikat nusxasi, rasm)")
        return (f"«{course}» yo'nalishi va {lang.lower()} dars tili belgilangan o'qituvchi yo'q "
                f"(Xodimlar → o'qituvchi → Profil → «Kurslar» va «Dars tillari»)")
    today = local(utcnow(), TZ).date()
    if not any(P.windows(u, today + timedelta(days=i)) for u in teachers for i in range(7)):
        return "mos o'qituvchilarning ish vaqti kiritilmagan (Profil → «Ish smenasi»)"
    return "mos o'qituvchilarning ish vaqti band yoki o'quvchi shahri vaqtiga to'g'ri kelmaydi"


# ================================================================ o'qituvchi kartasi
def _link(les: Lesson, teacher: User, use_app: bool) -> str:
    return "ilovada (video dars)" if use_app else (teacher.zoom_link or "— (Zoom havolasi kiritilmagan)")


async def teacher_card(session: AsyncSession, ctx: Ctx, f: TrialForm, les: Lesson, st: User, teacher: User) -> None:
    from ..bot.keyboards import ikb

    use_app = (await get_policy(session)).video_platform != "zoom"
    lt, ls = local(les.starts_at, TZ), local(les.starts_at, f.tz or st.tz)
    lines = [
        "📚 <b>Yangi sinov darsi</b>",
        f"🕒 {lt:%d.%m}, {lt:%H:%M} Toshkent vaqti (o'quvchida: {ls:%H:%M}, {esc(zone_short(f.tz or st.tz))})",
        f"👤 {esc(st.full_name)}",
        f"🎯 Yo'nalish: {esc(await course_name(session, f.course))}",
        f"📊 Daraja: {esc(LEVEL_STAFF.get(f.level or '', '—'))}",
        f"🗣 Dars tili: {esc(LANG_STAFF.get(f.lang, f.lang))}",
        f"📍 Shtat: {esc(state_name(f.state))}",
        f"💬 Qaysi vaziyatda kerak: {esc(f.situation) if f.situation else 'yozmagan (hozircha)'}",
        f"🔗 {'Dars' if use_app else 'Zoom'}: {esc(_link(les, teacher, use_app))}",
    ]
    kb = ikb([[("✅ Qabul qildim", f"bkt:ok:{f.id}"), ("⛔️ Vaqt to'g'ri kelmaydi", f"bkt:no:{f.id}")]])
    await notify(session, teacher, "\n".join(lines), markup=kb, dedup=f"bkcard:{les.id}")


async def situation_to_teacher(session: AsyncSession, f: TrialForm, st: User) -> None:
    les = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    if les is None or not f.situation:
        return
    tch = await session.get(User, les.teacher_id)
    await notify(session, tch, f"💬 <b>{esc(st.full_name)}</b> (sinov {local(les.starts_at, TZ):%d.%m %H:%M}) — "
                               f"ingliz tili qaysi vaziyatda kerak:\n«{esc(f.situation)}»", dedup=f"bksit:{les.id}")


async def teacher_answer(session: AsyncSession, ctx: Ctx, f: TrialForm, teacher: User, ok: bool,
                         now: datetime | None = None) -> str:
    """O'qituvchi kartadagi tugmani bosdi. Qaytaradi: javob matni."""
    from .tasks import create_task

    now = now or utcnow()
    les = await session.get(Lesson, f.lesson_id) if f.lesson_id else None
    if les is None or les.teacher_id != teacher.id or les.status != "scheduled":
        return "Bu sinov darsi endi dolzarb emas"
    if ok:
        f.teacher_ack_at = f.teacher_ack_at or now
        return "✅ Qabul qilindi"
    f.teacher_no_at = now
    st = await session.get(User, les.student_id)
    lt = local(les.starts_at, TZ)
    await create_task(session, ctx, title=f"SHOSHILINCH: o'qituvchiga sinov vaqti to'g'ri kelmaydi — {st.full_name}",
                      body="\n".join([f"O'qituvchi: {teacher.full_name}", f"Vaqt: {lt:%d.%m %H:%M} (Toshkent)",
                                      f"Telefon: {st.phone or '—'}", *summary_lines(f, None),
                                      "Boshqa o'qituvchi toping yoki o'quvchi bilan yangi vaqt kelishing."]),
                      group="B", kind="trial_teacher", severity="critical", assignee_role=Role.SALES,
                      student_id=st.id, ref=f"lesson:{les.id}", dedup_key=f"bkno:{les.id}", sla_minutes=30, now=now)
    return "Menejerga shoshilinch vazifa yuborildi"


# ================================================================ eslatmalar (har daqiqada)
async def tick(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> dict:
    from ..bot.keyboards import app_kb, ikb
    from .tasks import create_task

    now = now or utcnow()
    p = await get_policy(session)
    use_app = p.video_platform != "zoom"
    out = {"rem24": 0, "rem1": 0, "nudge": 0, "call": 0, "stalled": 0}
    rows = list(await session.scalars(select(TrialForm).where(
        TrialForm.lesson_id.is_not(None), TrialForm.booked_at.is_not(None),
        TrialForm.updated_at >= now - timedelta(days=p.trial_max_days + 3))))
    for f in rows:
        les = await session.get(Lesson, f.lesson_id)
        if les is None or les.status != "scheduled" or les.starts_at <= now:
            continue
        st = await session.get(User, les.student_id)
        tch = await session.get(User, les.teacher_id)
        lang = f.lang or st.lang
        ls = local(les.starts_at, f.tz or st.tz)
        first = (st.full_name or "").split()[0] if st.full_name else ""
        left = les.starts_at - now
        # o'qituvchi 2 soatda «Qabul qildim» demadi — menejerga eslatma
        if not f.teacher_ack_at and not f.teacher_no_at and not f.teacher_nudged_at and \
                f.booked_at <= now - timedelta(hours=2):
            f.teacher_nudged_at = now
            out["nudge"] += 1
            await create_task(session, ctx, title=f"O'qituvchi sinovni tasdiqlamadi: {tch.full_name} → {st.full_name}",
                              body=f"Sinov: {local(les.starts_at, TZ):%d.%m %H:%M} (Toshkent). 2 soatdan beri "
                                   f"«Qabul qildim» bosilmadi — o'qituvchi bilan bog'laning.",
                              group="B", kind="trial_teacher", assignee_role=Role.SALES, student_id=st.id,
                              ref=f"lesson:{les.id}", dedup_key=f"bknudge:{les.id}", now=now)
        # 24 soat oldin (agar 24 soatdan oldin yozilgan bo'lsa): «Kelasizmi?»
        if not f.rem24_at and left <= timedelta(hours=24) and left > timedelta(hours=2) and \
                f.booked_at <= les.starts_at - timedelta(hours=24):
            f.rem24_at = now
            out["rem24"] += await notify(session, st, t("bk_rem24", lang, name=esc(first), time=hm(ls, lang)),
                                         markup=ikb([[(t("bk_yes_btn", lang), f"bk:y:{f.id}"),
                                                      (t("bk_change_btn", lang), f"bk:r:{f.id}")]]),
                                         dedup=f"bkrem24:{les.id}")
        # 3 soatda javob yo'q — menejerga qo'ng'iroq vazifasi
        if f.rem24_at and not f.confirmed_at and not f.rem24_task_at and now >= f.rem24_at + timedelta(hours=3):
            f.rem24_task_at = now
            out["call"] += 1
            await create_task(session, ctx, title=f"Sinovni tasdiqlamadi — qo'ng'iroq qiling: {st.full_name}",
                              body=f"Telefon: {st.phone or '—'}\nSinov: {ls:%d.%m %H:%M} ({zone_short(f.tz or st.tz)}). "
                                   f"24 soatlik eslatmaga 3 soatda javob bermadi.",
                              group="B", kind="lead_call", assignee_role=Role.SALES, student_id=st.id,
                              ref=f"lesson:{les.id}", dedup_key=f"bkcall:{les.id}", now=now)
        # 1 soat oldin: havola / ilovaga kirish tugmasi (umumiy eslatma bu darsni o'tkazib yuboradi)
        if not f.rem1_at and left <= timedelta(minutes=60):
            f.rem1_at = now
            if use_app:
                txt, kb = t("bk_rem1_app", lang, time=hm(ls, lang)), app_kb(lang, label_key="join_lesson_btn",
                                                                            lesson=les.id)
            else:
                txt, kb = t("bk_rem1_zoom", lang, time=hm(ls, lang), link=esc(tch.zoom_link or "—")), None
            out["rem1"] += await notify(session, st, txt, markup=kb, dedup=f"rem60:{les.id}")
    # anketani 30 daqiqada tugatmadi (raqam bergan) — sotuvga vazifa, lid «Yangi lid» da
    stalled = list(await session.scalars(select(TrialForm).where(
        TrialForm.step.in_(OPEN_STEPS), TrialForm.user_id.is_not(None), TrialForm.stalled_at.is_(None),
        TrialForm.updated_at <= now - STALL_AFTER, TrialForm.updated_at >= now - timedelta(days=3))))
    for f in stalled:
        f.stalled_at = now
        st = await session.get(User, f.user_id)
        if st is None or not await wants_booking(session, st):
            continue
        out["stalled"] += 1
        await apply_answers(session, f, st)
        await create_task(session, ctx, title=f"Anketani tugatmadi (bot): {st.full_name}",
                          body="\n".join([f"Telefon: {st.phone or '—'}", *summary_lines(f, None),
                                          f"To'xtagan joyi: {f.step}. Qo'ng'iroq qilib sinov vaqtini belgilang."]),
                          group="B", kind="new_lead", assignee_role=Role.SALES, student_id=st.id,
                          ref=f"lead:{st.id}:new", dedup_key=f"bkstall:{f.id}", now=now)
        await _visit_done(session, f, st, now)
    return out


# ================================================================ ilova (o'quvchi bosh sahifasi)
async def student_card(session: AsyncSession, st: User) -> dict | None:
    """Yangi o'quvchining ilovadagi bosh sahifasi uchun: anketa javoblari va band qilingan sinov darsi."""
    f = await form_of_student(session, st.id)
    les = await session.scalar(select(Lesson).where(
        Lesson.student_id == st.id, Lesson.kind == "trial", Lesson.status.in_(("scheduled", "in_progress", "done")))
        .order_by(Lesson.starts_at.desc()).limit(1))
    if f is None and les is None:
        return None
    lang = (f.lang if f else None) or st.lang
    tz = (f.tz if f and f.tz else None) or st.tz
    out: dict = {
        "course": await course_name(session, f.course) if f and f.course else (st.course.name if st.course else None),
        "course_code": f.course if f else None,
        "level": (t(f"bk_level_{f.level}_btn", lang) if f and f.level else st.level),
        "state": state_name(f.state) if f and f.state else st.state, "tz": tz, "zone": zone_short(tz),
        "situation": (f.situation if f else None) or st.goal, "lang": lang,
        "step": f.step if f else None, "manager": bool(f and f.step == "manager"),
        "can_change": bool(f and f.lesson_id), "trial": None,
    }
    if les is not None:
        tch = await session.get(User, les.teacher_id)
        out["trial"] = {"id": les.id, "starts_at": les.starts_at.isoformat(timespec="seconds") + "Z",
                        "minutes": les.duration_min, "status": les.status,
                        "teacher": tch.full_name if tch else None,
                        "local": f"{day_text(local(les.starts_at, tz), lang)}, {hm(local(les.starts_at, tz), lang)}",
                        "confirmed": bool(f and f.confirmed_at)}
    return out
