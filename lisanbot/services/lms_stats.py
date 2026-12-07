"""Ta'lim statistikasi: umumiy ko'rsatkichlar, kurs voronkasi (o'quvchilar qayerda to'xtaydi), amaliyot tahlili
(eng qiyin topshiriqlar, eng ko'p uchraydigan xato javoblar), kurs o'quvchilari jadvali."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import (
    LmsActivity,
    LmsAnswer,
    LmsAttempt,
    LmsCertificate,
    LmsCourse,
    LmsGroup,
    LmsLesson,
    LmsMember,
    LmsProgress,
    LmsStar,
    LmsTask,
    Role,
    User,
)
from . import lms as L
from . import lms_grading as G


def _hours(a, b) -> float:
    return max(0.0, (b - a).total_seconds() / 3600) if a and b else 0.0


async def overview(session: AsyncSession, tz: str, days: int = 30, student_ids: set[int] | None = None) -> dict:
    """student_ids — o'qituvchi uchun faqat o'z o'quvchilari."""
    now = utcnow()
    since, prev = now - timedelta(days=days), now - timedelta(days=2 * days)

    def scope(stmt, col):
        return stmt.where(col.in_(student_ids or {-1})) if student_ids is not None else stmt

    async def count(stmt) -> int:
        return int(await session.scalar(stmt) or 0)

    learners = await count(scope(select(func.count(func.distinct(LmsProgress.user_id))), LmsProgress.user_id))
    active = await count(scope(select(func.count(func.distinct(LmsActivity.user_id)))
                               .where(LmsActivity.day >= L.local_day(tz) - timedelta(days=6)), LmsActivity.user_id))
    done_now = await count(scope(select(func.count()).select_from(LmsProgress).where(LmsProgress.completed_at >= since),
                                 LmsProgress.user_id))
    done_prev = await count(scope(select(func.count()).select_from(LmsProgress).where(
        LmsProgress.completed_at >= prev, LmsProgress.completed_at < since), LmsProgress.user_id))
    sub_now = await count(scope(select(func.count()).select_from(LmsAttempt).where(LmsAttempt.submitted_at >= since),
                                LmsAttempt.user_id))
    sub_prev = await count(scope(select(func.count()).select_from(LmsAttempt).where(
        LmsAttempt.submitted_at >= prev, LmsAttempt.submitted_at < since), LmsAttempt.user_id))
    avg = await session.scalar(scope(select(func.avg(LmsAttempt.percent)).where(
        LmsAttempt.status == "done", LmsAttempt.submitted_at >= since), LmsAttempt.user_id))
    waiting = list(await session.scalars(scope(select(LmsAttempt.submitted_at).where(LmsAttempt.status == "review"),
                                               LmsAttempt.user_id)))
    checked = (await session.execute(scope(
        select(LmsAttempt.submitted_at, LmsAttempt.checked_at).where(
            LmsAttempt.status == "done", LmsAttempt.checked_at >= since,
            LmsAttempt.id.in_(select(LmsAnswer.attempt_id).where(LmsAnswer.reviewed_at.is_not(None)))),
        LmsAttempt.user_id))).all()
    hours = sorted(_hours(a, b) for a, b in checked)

    def delta(cur, old):
        return round(100 * (cur - old) / old) if old else None

    series = []
    lessons_by_day: dict[str, int] = {}
    for (ts,) in (await session.execute(scope(select(LmsProgress.completed_at).where(LmsProgress.completed_at >= since),
                                              LmsProgress.user_id))).all():
        k = L.local_day(tz, ts).isoformat()
        lessons_by_day[k] = lessons_by_day.get(k, 0) + 1
    subs_by_day: dict[str, int] = {}
    for (ts,) in (await session.execute(scope(select(LmsAttempt.submitted_at).where(LmsAttempt.submitted_at >= since),
                                              LmsAttempt.user_id))).all():
        k = L.local_day(tz, ts).isoformat()
        subs_by_day[k] = subs_by_day.get(k, 0) + 1
    today = L.local_day(tz)
    for i in range(days - 1, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        series.append({"day": d, "lessons": lessons_by_day.get(d, 0), "practices": subs_by_day.get(d, 0)})

    reviewers = (await session.execute(
        select(User.full_name, func.count(func.distinct(LmsAnswer.attempt_id)), func.count())
        .join(User, User.id == LmsAnswer.reviewed_by_id).where(LmsAnswer.reviewed_at >= since)
        .group_by(User.full_name).order_by(func.count(func.distinct(LmsAnswer.attempt_id)).desc()))).all()
    return {
        "days": days,
        "kpi": {"learners": learners, "active_7d": active, "lessons_done": done_now, "lessons_delta": delta(done_now, done_prev),
                "submitted": sub_now, "submitted_delta": delta(sub_now, sub_prev), "avg_percent": round(float(avg or 0), 1),
                "waiting": len(waiting), "oldest_wait_h": round(max((_hours(w, now) for w in waiting), default=0), 1),
                "review_avg_h": round(sum(hours) / len(hours), 1) if hours else 0,
                "review_24h_pct": round(100 * sum(h <= 24 for h in hours) / len(hours)) if hours else None,
                "reviewed": len(hours)},
        "series": series,
        "reviewers": [{"name": n, "works": w, "answers": a} for n, w, a in reviewers],
    }


async def course(session: AsyncSession, c: LmsCourse, student_ids: set[int] | None = None) -> dict:
    lessons = await L.ordered_lessons(session, c.id)
    lids = [x.id for x in lessons] or [-1]

    def scope(stmt, col):
        return stmt.where(col.in_(student_ids or {-1})) if student_ids is not None else stmt

    learners = set(await session.scalars(scope(select(LmsProgress.user_id).where(LmsProgress.course_id == c.id),
                                               LmsProgress.user_id)))
    opened = {k: v for k, v in (await session.execute(scope(
        select(LmsProgress.lesson_id, func.count()).where(LmsProgress.course_id == c.id), LmsProgress.user_id)
        .group_by(LmsProgress.lesson_id))).all()}
    done = {k: v for k, v in (await session.execute(scope(
        select(LmsProgress.lesson_id, func.count()).where(LmsProgress.course_id == c.id,
                                                          LmsProgress.completed_at.is_not(None)), LmsProgress.user_id)
        .group_by(LmsProgress.lesson_id))).all()}
    fb = {}
    for lid, val in (await session.execute(scope(select(LmsProgress.lesson_id, LmsProgress.feedback).where(
            LmsProgress.course_id == c.id, LmsProgress.feedback.is_not(None)), LmsProgress.user_id))).all():
        f = fb.setdefault(lid, [0, 0])
        f[0 if val > 0 else 1] += 1
    prac = {}
    for lid, n, avg, wait in (await session.execute(scope(
            select(LmsAttempt.lesson_id, func.count(), func.avg(LmsAttempt.percent),
                   func.sum(case((LmsAttempt.status == "review", 1), else_=0)))
            .where(LmsAttempt.course_id == c.id, LmsAttempt.status != "in_progress"), LmsAttempt.user_id)
            .group_by(LmsAttempt.lesson_id))).all():
        prac[lid] = (n, avg, wait)
    total = len(lessons)
    n_learners = len(learners)
    funnel = []
    mods = {}
    for m in await L.tree(session, c.id, published_only=True):
        mods.update({i["lesson"].id: m["module"].title for i in m["lessons"]})
    for x in lessons:
        n, avg, wait = prac.get(x.id, (0, None, 0))
        f = fb.get(x.id, [0, 0])
        funnel.append({"id": x.id, "title": x.title, "module": mods.get(x.id, ""), "opened": opened.get(x.id, 0),
                       "done": done.get(x.id, 0),
                       "done_pct": round(100 * done.get(x.id, 0) / n_learners) if n_learners else 0,
                       "attempts": n, "avg_percent": round(float(avg), 1) if avg is not None else None,
                       "waiting": int(wait or 0), "likes": f[0], "dislikes": f[1]})
    finished = 0
    if total:
        per_user: dict[int, int] = {}
        for (uid,) in (await session.execute(scope(select(LmsProgress.user_id).where(
                LmsProgress.course_id == c.id, LmsProgress.completed_at.is_not(None), LmsProgress.lesson_id.in_(lids)),
                LmsProgress.user_id))).all():
            per_user[uid] = per_user.get(uid, 0) + 1
        finished = sum(1 for v in per_user.values() if v >= total)
    all_done = sum(done.get(x.id, 0) for x in lessons)
    avg = await session.scalar(scope(select(func.avg(LmsAttempt.percent)).where(
        LmsAttempt.course_id == c.id, LmsAttempt.status == "done"), LmsAttempt.user_id))
    return {"learners": n_learners, "lessons": total, "finished": finished,
            "avg_progress": round(100 * all_done / (n_learners * total)) if n_learners and total else 0,
            "avg_percent": round(float(avg or 0), 1),
            "certificates": int(await session.scalar(scope(select(func.count()).select_from(LmsCertificate)
                                                           .where(LmsCertificate.course_id == c.id),
                                                           LmsCertificate.user_id)) or 0),
            "funnel": funnel, "hardest": await hardest_tasks(session, cid=c.id, student_ids=student_ids)}


async def hardest_tasks(session: AsyncSession, cid: int | None = None, lid: int | None = None, limit: int = 6,
                        student_ids: set[int] | None = None) -> list[dict]:
    stmt = (select(LmsTask, LmsLesson.title, func.count(), func.avg(func.coalesce(LmsAnswer.manual_score, LmsAnswer.auto_score, 0)))
            .join(LmsAnswer, LmsAnswer.task_id == LmsTask.id).join(LmsAttempt, LmsAttempt.id == LmsAnswer.attempt_id)
            .join(LmsLesson, LmsLesson.id == LmsAttempt.lesson_id).where(LmsAttempt.status == "done"))
    if cid:
        stmt = stmt.where(LmsAttempt.course_id == cid)
    if lid:
        stmt = stmt.where(LmsAttempt.lesson_id == lid)
    if student_ids is not None:
        stmt = stmt.where(LmsAttempt.user_id.in_(student_ids or {-1}))
    rows = (await session.execute(stmt.group_by(LmsTask.id, LmsLesson.title))).all()
    out = [{"id": t.id, "title": t.title, "type": t.type, "label": G.TASK_TYPES.get(t.type, {}).get("label", t.type),
            "lesson": title, "lesson_id": t.lesson_id, "answers": n,
            "avg_pct": round(100 * float(avg or 0) / float(t.points or 1), 1)} for t, title, n, avg in rows]
    out.sort(key=lambda r: r["avg_pct"])
    return out[:limit]


async def practice(session: AsyncSession, lesson: LmsLesson, student_ids: set[int] | None = None) -> dict:
    tasks = await L.lesson_tasks(session, lesson.id)
    stmt = select(LmsAttempt).where(LmsAttempt.lesson_id == lesson.id, LmsAttempt.status != "in_progress")
    if student_ids is not None:
        stmt = stmt.where(LmsAttempt.user_id.in_(student_ids or {-1}))
    attempts = list(await session.scalars(stmt))
    done = [a for a in attempts if a.status == "done"]
    buckets = [0] * 5
    for a in done:
        buckets[min(4, int(a.percent // 20))] += 1
    aids = [a.id for a in attempts] or [-1]
    per: dict[int, list] = {}
    mistakes: dict[tuple[int, str], int] = {}
    by_id = {t.id: t for t in tasks}
    done_ids = {a.id for a in done}
    for ans in await session.scalars(select(LmsAnswer).where(LmsAnswer.attempt_id.in_(aids))):
        t = by_id.get(ans.task_id)
        if t is None:
            continue
        r = per.setdefault(t.id, [0, 0.0, 0])
        r[0] += 1
        r[1] += float(ans.manual_score if ans.manual_score is not None else (ans.auto_score or 0))
        r[2] += int(ans.is_correct is True)
        if ans.attempt_id in done_ids and ans.is_correct is False and t.type not in G.MANUAL_TYPES:
            text = G.describe_answer(L.task_dict(t), ans.answer)
            if text and text != "—":
                mistakes[(t.id, text)] = mistakes.get((t.id, text), 0) + 1
    out_tasks = []
    for t in tasks:
        n, total, correct = per.get(t.id, [0, 0.0, 0])
        out_tasks.append({"id": t.id, "title": t.title, "label": G.TASK_TYPES.get(t.type, {}).get("label", t.type),
                          "variant": t.variant, "answers": n,
                          "correct_pct": round(100 * correct / n) if n else None,
                          "avg_pct": round(100 * total / (n * float(t.points or 1)), 1) if n else None})
    grouped: dict[int, list] = {}
    for (tid, text), n in sorted(mistakes.items(), key=lambda kv: -kv[1]):
        lst = grouped.setdefault(tid, [])
        if len(lst) < 3:
            lst.append({"text": text, "count": n})
    return {"attempts": len(attempts), "students": len({a.user_id for a in attempts}),
            "avg_percent": round(sum(a.percent for a in done) / len(done), 1) if done else 0,
            "waiting": sum(1 for a in attempts if a.status == "review"), "buckets": buckets, "tasks": out_tasks,
            "mistakes": [{"task_id": tid, "title": by_id[tid].title, "items": items} for tid, items in grouped.items()][:8]}


async def students(session: AsyncSession, c: LmsCourse, group_id: int | None = None, q: str = "",
                   student_ids: set[int] | None = None) -> list[dict]:
    """Kurs o'quvchilari: qo'lda qo'shilganlar + yo'nalish bo'yicha avtomatik ko'radiganlar."""
    lessons = await L.ordered_lessons(session, c.id)
    members = {m.user_id: m for m in await session.scalars(select(LmsMember).where(LmsMember.course_id == c.id))}
    ids = set(members)
    if c.auto_access:
        auto = select(User.id).where(User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_(L.STUDENT_OK))
        if c.platform_course_id:
            auto = auto.where(User.course_id == c.platform_course_id)
        ids |= set(await session.scalars(auto))
    if group_id:
        ids = {i for i in ids if members.get(i) and members[i].group_id == group_id}
    if student_ids is not None:
        ids &= student_ids
    stmt = select(User).where(User.id.in_(ids or {-1}))
    if q:
        stmt = stmt.where(User.full_name.ilike(f"%{q[:80]}%"))
    users = list(await session.scalars(stmt.order_by(User.full_name).limit(1000)))
    uids = [u.id for u in users] or [-1]
    groups = {g.id: g for g in await session.scalars(select(LmsGroup).where(LmsGroup.course_id == c.id))}
    done: dict[int, set] = {}
    last: dict[int, object] = {}
    for p in await session.scalars(select(LmsProgress).where(LmsProgress.course_id == c.id, LmsProgress.user_id.in_(uids))):
        if p.completed_at:
            done.setdefault(p.user_id, set()).add(p.lesson_id)
        if p.opened_at and (p.user_id not in last or p.opened_at > last[p.user_id]):
            last[p.user_id] = p.opened_at
    star = {k: int(v or 0) for k, v in (await session.execute(
        select(LmsStar.user_id, func.sum(LmsStar.amount)).where(LmsStar.course_id == c.id, LmsStar.user_id.in_(uids))
        .group_by(LmsStar.user_id))).all()}
    best: dict[tuple[int, int], float] = {}
    for uid, lid, pct in (await session.execute(select(LmsAttempt.user_id, LmsAttempt.lesson_id, LmsAttempt.percent).where(
            LmsAttempt.course_id == c.id, LmsAttempt.status == "done", LmsAttempt.user_id.in_(uids)))).all():
        best[(uid, lid)] = max(best.get((uid, lid), 0.0), pct)
    lesson_ids = [x.id for x in lessons]
    out = []
    for u in users:
        mine = done.get(u.id, set()) & set(lesson_ids)
        nxt = next((x for x in lessons if x.id not in mine), None)
        scores = [v for (uid, _), v in best.items() if uid == u.id]
        m = members.get(u.id)
        g = groups.get(m.group_id) if m and m.group_id else None
        out.append({"id": u.id, "name": u.full_name, "completed": len(mine),
                    "percent": round(100 * len(mine) / len(lessons)) if lessons else 0,
                    "current": nxt.title if nxt else ("Kurs tugatilgan" if lessons else "—"),
                    "stars": star.get(u.id, 0), "avg_score": round(sum(scores) / len(scores), 1) if scores else None,
                    "last": L.iso(last.get(u.id)), "member": bool(m and m.source == "admin"),
                    "group_id": g.id if g else None, "group": g.title if g else None,
                    "access_until": L.iso(m.access_until) if m else None})
    return out
