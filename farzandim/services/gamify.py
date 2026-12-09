"""O'yin elementlari: XP va daraja, kunlik olov (streak), kunlik maqsad, yutuqlar (nishonlar), haftalik reyting.

Lisan Academy'dagi yulduz/streak/reyting g'oyasi asosida, bolalar uchun kengaytirilgan.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Activity, Attempt, Progress, Role, User, XpEntry
from ..timeutil import local, local_day

LEVEL_NAMES = ["Boshlovchi", "Izlanuvchi", "Qiziquvchan", "Bilimdon", "Zukko", "Topqir", "Iqtidorli",
               "Ustoz", "Daho", "Afsona"]


def level_for(xp: int) -> dict:
    """Daraja L uchun jami XP: 50·L·(L−1) → 1: 0, 2: 100, 3: 300, 4: 600, 5: 1000 …"""
    xp = max(0, int(xp or 0))
    lvl = 1
    while 50 * (lvl + 1) * lvl <= xp:
        lvl += 1
    start, nxt = 50 * lvl * (lvl - 1), 50 * (lvl + 1) * lvl
    return {"level": lvl, "name": LEVEL_NAMES[min(lvl - 1, len(LEVEL_NAMES) - 1)], "xp": xp,
            "from": start, "to": nxt, "progress": round(100 * (xp - start) / (nxt - start)) if nxt > start else 100}


def stars_for(percent: float) -> int:
    if percent >= 90:
        return 3
    if percent >= 70:
        return 2
    if percent >= 50:
        return 1
    return 0


async def total_xp(session: AsyncSession, user_id: int) -> int:
    return int(await session.scalar(select(func.coalesce(func.sum(XpEntry.amount), 0))
                                    .where(XpEntry.user_id == user_id)) or 0)


def _day_bounds_utc(tz: str, days_back: int = 0):
    """Toshkent kunining boshlanishi (UTC naive) — ``days_back`` kun oldin."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    d = local_day(tz) - timedelta(days=days_back)
    start = datetime(d.year, d.month, d.day, tzinfo=ZoneInfo(tz)).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    return start


async def xp_since(session: AsyncSession, user_id: int, since) -> int:
    return int(await session.scalar(select(func.coalesce(func.sum(XpEntry.amount), 0))
                                    .where(XpEntry.user_id == user_id, XpEntry.created_at >= since)) or 0)


async def today_xp(session: AsyncSession, tz: str, user_id: int) -> int:
    return await xp_since(session, user_id, _day_bounds_utc(tz))


async def week_xp_by_day(session: AsyncSession, tz: str, user_id: int) -> list[dict]:
    start = _day_bounds_utc(tz, 6)
    rows = await session.execute(select(XpEntry.amount, XpEntry.created_at).where(
        XpEntry.user_id == user_id, XpEntry.created_at >= start))
    by_day: dict = {}
    for amount, at in rows.all():
        d = local(at, tz).date()
        by_day[d] = by_day.get(d, 0) + amount
    active = set(await session.scalars(select(Activity.day).where(Activity.user_id == user_id,
                                                                  Activity.day >= local_day(tz) - timedelta(days=6))))
    names = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
    today = local_day(tz)
    return [{"day": d.isoformat(), "label": names[d.weekday()], "xp": by_day.get(d, 0), "active": d in active,
             "today": d == today} for d in (today - timedelta(days=i) for i in range(6, -1, -1))]


async def streak(session: AsyncSession, tz: str, user_id: int) -> int:
    days = set(await session.scalars(select(Activity.day).where(Activity.user_id == user_id)
                                     .order_by(Activity.day.desc()).limit(400)))
    today = local_day(tz)
    cur = today if today in days else today - timedelta(days=1)
    n = 0
    while cur in days:
        n += 1
        cur -= timedelta(days=1)
    return n


async def best_streak(session: AsyncSession, user_id: int) -> int:
    days = sorted(set(await session.scalars(select(Activity.day).where(Activity.user_id == user_id))))
    best = run = 0
    prev = None
    for d in days:
        run = run + 1 if prev is not None and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d
    return best


# ---------------------------------------------------------------- yutuqlar (nishonlar)
BADGES = [
    # (kalit, nomi, tavsif, emoji)
    ("first_lesson", "Birinchi qadam", "Birinchi darsni tugatding", "🎈"),
    ("lessons_10", "O'nta dars", "10 ta darsni tugatding", "📚"),
    ("lessons_30", "Kitobxon", "30 ta darsni tugatding", "🏅"),
    ("perfect", "Mukammal", "O'yinni 100% natija bilan tugatding", "💯"),
    ("stars_30", "Yulduzlar kolleksiyasi", "30 ta yulduz to'plading", "🌟"),
    ("combo_10", "Combo ustasi", "Ketma-ket 10 ta to'g'ri javob", "⚡"),
    ("streak_3", "Uch kunlik olov", "3 kun ketma-ket o'qiding", "🔥"),
    ("streak_7", "Haftalik olov", "7 kun ketma-ket o'qiding", "🚀"),
    ("streak_30", "Temir iroda", "30 kun ketma-ket o'qiding", "🏆"),
    ("xp_500", "500 XP", "500 tajriba bali to'plading", "💎"),
    ("xp_2000", "2000 XP", "2000 tajriba bali to'plading", "👑"),
    ("exam_90", "Imtihon qahramoni", "Sinov imtihonida 90% dan yuqori natija", "🎓"),
]


async def badge_stats(session: AsyncSession, user_id: int) -> dict:
    completed = await session.scalar(select(func.count()).select_from(Progress).where(
        Progress.user_id == user_id, Progress.completed_at.is_not(None))) or 0
    stars = await session.scalar(select(func.coalesce(func.sum(Progress.stars), 0)).where(Progress.user_id == user_id)) or 0
    agg = (await session.execute(select(func.max(Attempt.percent), func.max(Attempt.best_combo)).where(
        Attempt.user_id == user_id, Attempt.status == "done"))).one()
    exam = await session.scalar(select(func.max(Attempt.percent)).where(
        Attempt.user_id == user_id, Attempt.status == "done", Attempt.mode == "exam")) or 0
    return {"completed": int(completed), "stars": int(stars), "best_percent": float(agg[0] or 0),
            "best_combo": int(agg[1] or 0), "exam": float(exam), "xp": await total_xp(session, user_id),
            "best_streak": await best_streak(session, user_id)}


def earned_badges(st: dict) -> set[str]:
    rules = {
        "first_lesson": st["completed"] >= 1, "lessons_10": st["completed"] >= 10, "lessons_30": st["completed"] >= 30,
        "perfect": st["best_percent"] >= 100, "stars_30": st["stars"] >= 30, "combo_10": st["best_combo"] >= 10,
        "streak_3": st["best_streak"] >= 3, "streak_7": st["best_streak"] >= 7, "streak_30": st["best_streak"] >= 30,
        "xp_500": st["xp"] >= 500, "xp_2000": st["xp"] >= 2000, "exam_90": st["exam"] >= 90,
    }
    return {k for k, ok in rules.items() if ok}


async def badges(session: AsyncSession, user_id: int) -> list[dict]:
    got = earned_badges(await badge_stats(session, user_id))
    return [{"key": k, "title": t, "desc": d, "emoji": e, "earned": k in got} for k, t, d, e in BADGES]


def badge_info(keys) -> list[dict]:
    keys = set(keys)
    return [{"key": k, "title": t, "desc": d, "emoji": e} for k, t, d, e in BADGES if k in keys]


# ---------------------------------------------------------------- reyting
async def leaderboard(session: AsyncSession, tz: str, grade: int | None = None, period: str = "week",
                      limit: int = 30, me: User | None = None) -> dict:
    q = (select(XpEntry.user_id, func.sum(XpEntry.amount).label("s")).join(User, User.id == XpEntry.user_id)
         .where(User.is_active.is_(True), User.role == Role.STUDENT))
    if period == "week":
        q = q.where(XpEntry.created_at >= _day_bounds_utc(tz, 6))
    if grade:
        q = q.where(User.grade == grade)
    rows = (await session.execute(q.group_by(XpEntry.user_id).order_by(func.sum(XpEntry.amount).desc()))).all()
    ids = [r[0] for r in rows[:limit]]
    if me is not None and me.id not in ids:
        ids.append(me.id)
    users = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(ids or [-1])))}
    out, mine = [], None
    for i, (uid, s) in enumerate(rows, start=1):
        if i <= limit or (me is not None and uid == me.id):
            u = users.get(uid)
            item = {"place": i, "user_id": uid, "name": short_name(u.full_name) if u else "—",
                    "avatar": u.avatar if u else "lion", "grade": u.grade if u else None, "xp": int(s or 0),
                    "me": me is not None and uid == me.id}
            if item["me"]:
                mine = item
            if i <= limit:
                out.append(item)
    return {"rows": out, "me": mine, "period": period, "grade": grade}


def short_name(full: str) -> str:
    """Reytingda boshqa bolalarning to'liq ismi ko'rinmaydi: «Aziza K.»"""
    parts = (full or "").split()
    if len(parts) >= 2:
        return f"{parts[0]} {parts[1][0]}."
    return parts[0] if parts else "—"


async def summary(session: AsyncSession, tz: str, user: User) -> dict:
    xp = await total_xp(session, user.id)
    today = await today_xp(session, tz, user.id)
    return {"xp": xp, "level": level_for(xp), "streak": await streak(session, tz, user.id),
            "today_xp": today, "daily_goal": user.daily_goal or 50,
            "goal_done": today >= (user.daily_goal or 50),
            "stars": int(await session.scalar(select(func.coalesce(func.sum(Progress.stars), 0))
                                              .where(Progress.user_id == user.id)) or 0)}

