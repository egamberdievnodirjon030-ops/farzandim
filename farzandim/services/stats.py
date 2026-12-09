"""Hisobotlar: ota-onaga — farzandining natijalari va zaif mavzulari; administratorga — umumiy ko'rsatkichlar va
eng qiyin savollar (Lisan Academy ``lms_stats.py`` g'oyasi asosida)."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Activity, Answer, Attempt, Course, Lesson, Payment, Progress, Role, Task, User, XpEntry
from ..timeutil import iso, local_day, utcnow
from . import gamify as GM
from . import lms as L

OK = case((Answer.is_correct.is_(True), 1), else_=0)


async def course_progress(session: AsyncSession, user: User, courses: list[Course]) -> list[dict]:
    out = []
    for c in courses:
        o = await L.outline(session, user, c)
        out.append({"id": c.id, "title": c.title, "subject": c.subject, "grade": c.grade, "color": c.color,
                    "total": o["total"], "completed": o["completed"], "percent": o["percent"],
                    "stars": o["stars"], "max_stars": o["max_stars"],
                    "current": {"id": o["current"].id, "title": o["current"].title} if o["current"] else None,
                    "avg": await L.course_score(session, user.id, c.id)})
    return out


async def weak_topics(session: AsyncSession, user_id: int, limit: int = 6) -> list[dict]:
    """Mavzular (topshiriq teglari, bo'lmasa — dars nomi) bo'yicha xato ulushi: eng ko'p xato qilingan birinchi."""
    rows = (await session.execute(
        select(Task.tags, Lesson.title, Answer.is_correct)
        .join(Attempt, Attempt.id == Answer.attempt_id).join(Task, Task.id == Answer.task_id)
        .join(Lesson, Lesson.id == Task.lesson_id)
        .where(Attempt.user_id == user_id, Answer.locked.is_(True), Attempt.status == "done")
        .order_by(Answer.id.desc()).limit(2000))).all()
    agg: dict[str, list[int]] = {}
    for tags, lesson_title, ok in rows:
        keys = [t.strip() for t in (tags or "").split(",") if t.strip()] or [lesson_title]
        for k in keys:
            a = agg.setdefault(k, [0, 0])
            a[0] += 1
            a[1] += int(not ok)
    items = [{"topic": k, "answers": n, "wrong": w, "rate": round(100 * w / n)} for k, (n, w) in agg.items() if n >= 2]
    items.sort(key=lambda r: (r["rate"], r["wrong"]), reverse=True)
    return [r for r in items if r["wrong"]][:limit]


async def recent_attempts(session: AsyncSession, user_id: int, limit: int = 10) -> list[dict]:
    rows = (await session.execute(
        select(Attempt, Lesson, Course).join(Lesson, Lesson.id == Attempt.lesson_id).join(Course, Course.id == Attempt.course_id)
        .where(Attempt.user_id == user_id, Attempt.status == "done", Attempt.ended != "abandoned")
        .order_by(Attempt.submitted_at.desc()).limit(limit))).all()
    return [{"id": a.id, "lesson": x.title, "lesson_id": x.id, "course": c.title, "subject": c.subject,
             "mode": a.mode, "percent": round(a.percent), "stars": a.stars, "correct": a.correct,
             "total": len(a.task_ids or []), "ended": a.ended, "xp": a.xp, "at": iso(a.submitted_at)}
            for a, x, c in rows]


async def child_report(session: AsyncSession, tz: str, child: User) -> dict:
    courses = await L.visible_courses(session, child, child.grade)
    week_start = utcnow() - timedelta(days=7)
    answered = (await session.execute(
        select(func.count(), func.coalesce(func.sum(OK), 0))
        .join(Attempt, Attempt.id == Answer.attempt_id)
        .where(Attempt.user_id == child.id, Answer.locked.is_(True), Answer.updated_at >= week_start))).one()
    return {
        "summary": await GM.summary(session, tz, child),
        "week": await GM.week_xp_by_day(session, tz, child.id),
        "week_xp": await GM.xp_since(session, child.id, week_start),
        "week_answers": int(answered[0] or 0), "week_correct": int(answered[1] or 0),
        "courses": await course_progress(session, child, courses),
        "weak": await weak_topics(session, child.id),
        "recent": await recent_attempts(session, child.id),
        "badges": await GM.badges(session, child.id),
        "last_active": iso(child.last_seen_at),
    }


async def hardest_tasks(session: AsyncSession, limit: int = 8) -> list[dict]:
    rows = (await session.execute(
        select(Task.id, Task.title, Lesson.id, Lesson.title, Course.title, func.count(),
               func.sum(OK))
        .join(Answer, Answer.task_id == Task.id).join(Lesson, Lesson.id == Task.lesson_id)
        .join(Course, Course.id == Lesson.course_id).where(Answer.locked.is_(True))
        .group_by(Task.id, Task.title, Lesson.id, Lesson.title, Course.title))).all()
    items = [{"id": tid, "title": t, "lesson_id": lid, "lesson": ln, "course": cn, "answers": n,
              "wrong_rate": round(100 * (n - (ok or 0)) / n)}
             for tid, t, lid, ln, cn, n, ok in rows if n >= 3]
    items.sort(key=lambda r: (r["wrong_rate"], r["answers"]), reverse=True)
    return items[:limit]


async def overview(session: AsyncSession, tz: str) -> dict:
    now = utcnow()
    today = local_day(tz)

    async def count(stmt) -> int:
        return int(await session.scalar(stmt) or 0)

    students = select(func.count()).select_from(User).where(User.role == Role.STUDENT, User.is_active.is_(True))
    by_grade = {g: n for g, n in (await session.execute(
        select(User.grade, func.count()).where(User.role == Role.STUDENT, User.is_active.is_(True))
        .group_by(User.grade))).all()}
    days = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        days.append({"day": d.isoformat(), "active": await count(select(func.count()).select_from(Activity)
                                                                 .where(Activity.day == d))})
    paid = select(Payment.child_id).where(Payment.status == "approved")
    return {
        "parents": await count(select(func.count()).select_from(User).where(User.role == Role.PARENT)),
        "students": await count(students),
        "paying": await count(students.where(User.access_until > now, User.id.in_(paid))),
        "trial": await count(students.where(User.access_until > now, User.id.not_in(paid))),
        "active_today": await count(select(func.count()).select_from(Activity).where(Activity.day == today)),
        "active_week": await count(select(func.count(func.distinct(Activity.user_id)))
                                   .where(Activity.day >= today - timedelta(days=6))),
        "lessons_done_week": await count(select(func.count()).select_from(Progress)
                                         .where(Progress.completed_at >= now - timedelta(days=7))),
        "games_week": await count(select(func.count()).select_from(Attempt)
                                  .where(Attempt.status == "done", Attempt.submitted_at >= now - timedelta(days=7))),
        "xp_week": await count(select(func.coalesce(func.sum(XpEntry.amount), 0))
                               .where(XpEntry.created_at >= now - timedelta(days=7))),
        "pending_payments": await count(select(func.count()).select_from(Payment).where(Payment.status == "pending")),
        "revenue_month": await count(select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == "approved", Payment.decided_at >= now - timedelta(days=30))),
        "by_grade": [{"grade": g, "count": by_grade.get(g, 0)} for g in (2, 3, 4, 5, 6)],
        "days": days,
        "hardest": await hardest_tasks(session),
        "courses": [{"id": r["course"].id, "title": r["course"].title, "grade": r["course"].grade,
                     "learners": r["learners"], "lessons": r["lessons"]} for r in await L.list_courses(session, False)],
    }
