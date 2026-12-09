"""O'yin va imtihon: urinish (Attempt) boshlanishi, har bir javobni darhol tekshirish, yuraklar, combo, XP, yakun.

Lisan Academy'dagi amaliyot (o'rganish / imtihon rejimlari, vaqt chegarasi, urinishlar soni) asosida:

* **O'yin** (``game``): savollar birma-bir; javob darhol tekshiriladi va qulflanadi; to'g'ri javob — +10 XP,
  ketma-ket 3 tadan boshlab combo — yana +5 XP; xato — bitta yurak kamayadi, yuraklar tugasa o'yin tugaydi.
  Dars allaqachon tugatilgan bo'lsa (takrorlash), XP yarmi beriladi.
* **Imtihon** (``exam``): vaqt chegarasi, javoblar oxirida tekshiriladi, natija va to'g'ri javoblar yakunda ochiladi.

Yakunda: foiz → 0–3 yulduz, 100% — +15 XP bonus, dars tugashi (o'tish foizi) — +20 XP, yangi yutuqlar va daraja.
Bolaga to'g'ri javob hech qachon oldindan berilmaydi (``grading.public_task``).
"""
from __future__ import annotations

import json
import random
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Answer, Attempt, Certificate, Course, Lesson, Media, Progress, Role, Task, User, XpEntry
from ..timeutil import iso, utcnow
from . import gamify as GM
from . import grading as G
from . import lms as L
from . import media as MD
from .errors import AppError

XP_CORRECT = 10  # qiyinlik ko'rsatilmagan savol; oson 10 · o'rtacha 15 · qiyin 20 (``G.LEVEL_XP``)
XP_COMBO = 5
XP_PERFECT = 15
GRACE_SECONDS = 20


def xp_for(task: Task, hinted: bool = False) -> int:
    """To'g'ri javob uchun XP: qiyinlikka qarab; yordam olingan bo'lsa — yarmi."""
    xp = G.LEVEL_XP.get(task.level or 0, XP_CORRECT)
    return xp // 2 if hinted else xp


async def _done_attempts(session: AsyncSession, user_id: int, lid: int) -> int:
    return await session.scalar(select(func.count()).select_from(Attempt).where(
        Attempt.user_id == user_id, Attempt.lesson_id == lid, Attempt.status == "done")) or 0


async def _lesson_done(session: AsyncSession, user_id: int, lid: int) -> bool:
    """Dars allaqachon tugatilgan — takrorlash (XP yarmi)."""
    return bool(await session.scalar(select(Progress.id).where(Progress.user_id == user_id, Progress.lesson_id == lid,
                                                               Progress.completed_at.is_not(None))))


async def practice_state(session: AsyncSession, user: User, x: Lesson) -> dict:
    total = await session.scalar(select(func.count()).select_from(Task).where(Task.lesson_id == x.id)) or 0
    history = list(await session.scalars(select(Attempt).where(Attempt.user_id == user.id, Attempt.lesson_id == x.id)
                                         .order_by(Attempt.id.desc()).limit(20)))
    for a in history:
        await expire_if_needed(session, a)
    active = next((a for a in history if a.status == "in_progress"), None)
    finished = [a for a in history if a.status == "done"]
    best = max(finished, key=lambda a: (a.percent, a.id), default=None)
    can_start, reason = True, ""
    if not x.p_enabled or not total:
        can_start, reason = False, "Bu darsda o'yin yo'q"
    elif x.p_mode == "exam" and x.p_attempts and await _done_attempts(session, user.id, x.id) >= x.p_attempts:
        can_start, reason = False, "Urinishlar soni tugadi"
    return {"tasks_total": total, "history": history, "active": active, "best": best, "can_start": can_start,
            "reason": reason, "attempts_left": (x.p_attempts - len(finished)) if x.p_mode == "exam" and x.p_attempts else None}


async def start(session: AsyncSession, tz: str, user: User, x: Lesson, c: Course, restart: bool = False) -> Attempt:
    if user.role != Role.STUDENT:
        raise AppError("O'yinni o'quvchi o'ynaydi (siz darsni ko'rib chiqyapsiz)", 403)
    st = await practice_state(session, user, x)
    if st["active"] is not None:
        if not restart or x.p_mode == "exam":
            return st["active"]
        await finish(session, tz, user, st["active"], ended="abandoned")
    if not st["can_start"]:
        raise AppError(st["reason"] or "O'yinni boshlab bo'lmaydi")
    tasks = await L.lesson_tasks(session, x.id)
    ids = [t.id for t in tasks]
    if x.p_shuffle_tasks:
        random.shuffle(ids)
    now = utcnow()
    await L.open_lesson(session, tz, user, x)
    game = x.p_mode == "game"
    a = Attempt(lesson_id=x.id, course_id=x.course_id, user_id=user.id, mode=x.p_mode, status="in_progress",
                task_ids=ids, started_at=now,
                deadline_at=now + timedelta(minutes=x.p_time_min) if (x.p_time_min and not game) else None,
                hearts_left=(x.p_hearts or None) if game else None,
                max_score=sum(float(t.points) for t in tasks))
    session.add(a)
    await session.flush()
    return a


async def own_attempt(session: AsyncSession, user: User, aid) -> Attempt:
    a = await session.get(Attempt, G.clamp_int(aid, 1, None, 0) or 0)
    if a is None:
        raise AppError("Urinish topilmadi", 404)
    if a.user_id == user.id or user.role in Role.STAFF:
        return a
    owner = await session.get(User, a.user_id)
    if user.role == Role.PARENT and owner is not None and owner.parent_id == user.id:
        return a
    raise AppError("Urinish topilmadi", 404)


async def expire_if_needed(session: AsyncSession, a: Attempt, tz: str = "Asia/Tashkent") -> bool:
    """Imtihon vaqti tugagan bo'lsa — avtomatik topshiriladi."""
    if a.status != "in_progress" or not a.deadline_at:
        return False
    if utcnow() > a.deadline_at + timedelta(seconds=GRACE_SECONDS):
        student = await session.get(User, a.user_id)
        await finish(session, tz, student, a, ended="timeout")
        return True
    return False


async def _answers(session: AsyncSession, aid: int) -> dict[int, Answer]:
    return {x.task_id: x for x in await session.scalars(select(Answer).where(Answer.attempt_id == aid))}


async def _task_map(session: AsyncSession, a: Attempt) -> dict[int, Task]:
    return {t.id: t for t in await session.scalars(select(Task).where(Task.id.in_(list(a.task_ids or []) or [-1])))}


def attempt_json(a: Attempt) -> dict:
    return {"id": a.id, "status": a.status, "mode": a.mode, "ended": a.ended, "started_at": iso(a.started_at),
            "deadline_at": iso(a.deadline_at), "submitted_at": iso(a.submitted_at),
            "score": round(a.score or 0, 2), "max_score": round(a.max_score or 0, 2), "percent": round(a.percent or 0),
            "correct": a.correct, "total": len(a.task_ids or []), "passed": a.passed, "hearts_left": a.hearts_left,
            "combo": a.combo, "best_combo": a.best_combo, "xp": a.xp, "stars": a.stars,
            "lesson_id": a.lesson_id, "course_id": a.course_id}


def _result(task: Task, ans: Answer) -> dict:
    td = L.task_dict(task)
    return {"correct": bool(ans.is_correct), "score": ans.score, "max": float(task.points),
            "solution": G.solution(td), "detail": G.grade(td, ans.answer)["detail"]}


async def payload(session: AsyncSession, cfg, user: User, a: Attempt, tz: str = "Asia/Tashkent") -> dict:
    await expire_if_needed(session, a, tz)
    x = await L.get_lesson(session, a.lesson_id)
    c = await L.get_course(session, a.course_id)
    answers = await _answers(session, a.id)
    tasks = await _task_map(session, a)
    finished = a.status != "in_progress"
    items = []
    for tid in a.task_ids or []:
        task = tasks.get(tid)
        if task is None:
            continue  # o'qituvchi topshiriqni o'chirgan
        td = L.task_dict(task)
        td["media"] = MD.describe(cfg, await session.get(Media, task.media_id)) if task.media_id else None
        pub = G.public_task(td, random.Random(f"{a.id}:{tid}"), bool(x.p_shuffle_options))
        ans = answers.get(tid)
        pub["answer"] = (ans.answer or None) if ans else None
        pub["locked"] = bool(ans and ans.locked) or finished
        if ans is not None and ans.hinted:
            pub["hint"] = task.hint or ""
        if ans is not None and (ans.locked and a.mode == "game" or finished):
            pub["result"] = _result(task, ans)
        elif finished:
            pub["result"] = {"correct": False, "score": 0, "max": float(task.points), "solution": G.solution(td),
                             "detail": {}}
        items.append(pub)
    return {"attempt": attempt_json(a), "lesson": {"id": x.id, "title": x.title, "course_id": x.course_id},
            "course": {"id": c.id, "title": c.title, "subject": c.subject, "color": c.color},
            "practice": {"mode": x.p_mode, "pass": x.p_pass, "hearts": x.p_hearts, "time_min": x.p_time_min,
                         "description": x.p_description or ""},
            "tasks": items, "server_time": iso(utcnow())}


async def _editable(session: AsyncSession, user: User, aid, tid) -> tuple[Attempt, Task, Answer | None]:
    a = await session.get(Attempt, G.clamp_int(aid, 1, None, 0) or 0)
    if a is None or a.user_id != user.id:
        raise AppError("Urinish topilmadi", 404)
    if await expire_if_needed(session, a) or a.status != "in_progress":
        raise AppError("O'yin yakunlangan", 409, "finished")
    tid = G.clamp_int(tid, 1, None, 0)
    if tid not in (a.task_ids or []):
        raise AppError("Topshiriq bu o'yinda yo'q", 404)
    task = await L.get_task(session, tid)
    ans = await session.scalar(select(Answer).where(Answer.attempt_id == a.id, Answer.task_id == tid))
    if ans is not None and ans.locked:
        raise AppError("Bu savolga javob berilgan", 409, "locked")
    return a, task, ans


def _clean_answer(answer) -> dict:
    if not isinstance(answer, dict):
        raise AppError("Javob formati noto'g'ri")
    if len(json.dumps(answer, ensure_ascii=False)) > 20000:
        raise AppError("Javob juda uzun")
    return answer


async def save_answer(session: AsyncSession, user: User, aid, tid, answer) -> Answer:
    """Imtihon rejimi: javob saqlanadi (o'zgartirish mumkin), tekshiruv — yakunda."""
    a, task, ans = await _editable(session, user, aid, tid)
    answer = _clean_answer(answer)
    if ans is None:
        ans = Answer(attempt_id=a.id, task_id=task.id)
        session.add(ans)
    ans.answer, ans.updated_at = answer, utcnow()
    await session.flush()
    return ans


async def check(session: AsyncSession, cfg, tz: str, user: User, aid, tid, answer) -> dict:
    """O'yin rejimi: bitta savolni darhol tekshirish → natija, yuraklar, combo, XP; oxirgisi bo'lsa — yakun."""
    a, task, ans = await _editable(session, user, aid, tid)
    if a.mode != "game":
        raise AppError("Darhol tekshirish faqat o'yinda")
    answer = _clean_answer(answer)
    td = L.task_dict(task)
    if not G.is_answered(td, answer):
        raise AppError("Avval javob bering")
    g = G.grade(td, answer)
    if ans is None:
        ans = Answer(attempt_id=a.id, task_id=task.id)
        session.add(ans)
    ans.answer, ans.locked, ans.score, ans.is_correct, ans.updated_at = answer, True, g["score"], g["correct"], utcnow()
    gain = 0
    if g["correct"]:
        a.combo = (a.combo or 0) + 1
        a.best_combo = max(a.best_combo or 0, a.combo)
        a.correct = (a.correct or 0) + 1
        gain = xp_for(task, bool(ans.hinted)) + (XP_COMBO if a.combo >= 3 else 0)
        if await _lesson_done(session, user.id, a.lesson_id):
            gain = max(1, gain // 2)  # takrorlash — yarim XP
        a.xp = (a.xp or 0) + gain
    else:
        a.combo = 0
        if a.hearts_left is not None:
            a.hearts_left = max(0, a.hearts_left - 1)
    await session.flush()
    await L.mark_activity(session, tz, user.id)
    locked = set(await session.scalars(select(Answer.task_id).where(Answer.attempt_id == a.id, Answer.locked.is_(True))))
    out = {"result": {"correct": bool(g["correct"]), "score": g["score"], "max": g["max"], "detail": g["detail"],
                      "solution": G.solution(td)},
           "hearts_left": a.hearts_left, "combo": a.combo, "xp_gain": gain, "xp": a.xp, "correct": a.correct,
           "answered": len(locked), "total": len(a.task_ids or []), "finished": False}
    if a.hearts_left == 0:
        out.update(finished=True, summary=await finish(session, tz, user, a, ended="no_hearts"))
    elif all(t in locked for t in a.task_ids or []):
        out.update(finished=True, summary=await finish(session, tz, user, a, ended="finished"))
    return out


async def hint(session: AsyncSession, user: User, aid, tid) -> dict:
    """«💡 Yordam»: faqat o'yinda, javob berilmagan savolga; shu savol uchun XP yarmi beriladi."""
    a, task, ans = await _editable(session, user, aid, tid)
    if a.mode != "game":
        raise AppError("Imtihonda yordam yo'q")
    if not task.hint:
        raise AppError("Bu savolga yordam yo'q", 404)
    if ans is None:
        ans = Answer(attempt_id=a.id, task_id=task.id, answer={})
        session.add(ans)
    ans.hinted, ans.updated_at = True, utcnow()
    await session.flush()
    return {"hint": task.hint, "xp": xp_for(task, True)}


async def submit(session: AsyncSession, tz: str, user: User, aid) -> dict:
    a = await session.get(Attempt, G.clamp_int(aid, 1, None, 0) or 0)
    if a is None or a.user_id != user.id:
        raise AppError("Urinish topilmadi", 404)
    if a.status == "done":
        return summary_of(a, await L.get_lesson(session, a.lesson_id))
    return await finish(session, tz, user, a, ended="finished")


def summary_of(a: Attempt, x: Lesson) -> dict:
    return {"attempt": attempt_json(a), "percent": round(a.percent or 0), "stars": a.stars, "xp": a.xp,
            "correct": a.correct, "total": len(a.task_ids or []), "passed": a.passed, "ended": a.ended,
            "pass": x.p_pass, "new_badges": [], "level_up": None, "completed": None, "certificate": None}


async def finish(session: AsyncSession, tz: str, user: User, a: Attempt, ended: str = "finished") -> dict:
    """Urinishni yakunlash: hamma javob tekshiriladi, foiz, yulduzlar, XP, dars tugashi, yutuqlar."""
    x = await L.get_lesson(session, a.lesson_id)
    if a.status == "done":
        return summary_of(a, x)
    c = await session.get(Course, a.course_id)
    before_badges = GM.earned_badges(await GM.badge_stats(session, a.user_id))
    before_level = GM.level_for(await GM.total_xp(session, a.user_id))["level"]
    had_cert = await session.scalar(select(Certificate.id).where(Certificate.user_id == a.user_id,
                                                                 Certificate.course_id == a.course_id))
    replay = await _lesson_done(session, a.user_id, a.lesson_id)

    answers = await _answers(session, a.id)
    tasks = await _task_map(session, a)
    now = utcnow()
    score = max_score = 0.0
    correct = 0
    for tid in a.task_ids or []:
        task = tasks.get(tid)
        if task is None:
            continue
        max_score += float(task.points)
        ans = answers.get(tid)
        if ans is None:
            ans = Answer(attempt_id=a.id, task_id=tid, answer={})
            session.add(ans)
        if not ans.locked:
            g = G.grade(L.task_dict(task), ans.answer)
            ans.score, ans.is_correct = g["score"], g["correct"]
            ans.locked, ans.updated_at = True, now
        score += float(ans.score or 0)
        correct += int(bool(ans.is_correct))
    a.score, a.max_score = round(score, 2), round(max_score, 2)
    a.percent = round(100 * score / max_score, 1) if max_score else 0.0
    a.correct = correct
    a.status, a.ended, a.submitted_at = "done", ended, now
    a.passed = ended not in ("no_hearts", "abandoned") and a.percent >= (x.p_pass or 0)
    a.stars = GM.stars_for(a.percent) if ended not in ("no_hearts", "abandoned") else 0
    if a.mode == "exam":
        a.xp = sum(xp_for(tasks[t]) for t in a.task_ids or [] if t in tasks and answers.get(t) is not None
                   and answers[t].is_correct) // (2 if replay else 1)
    bonus = XP_PERFECT if a.percent >= 100 and ended == "finished" and not replay else 0
    await session.flush()

    total_gain = (a.xp or 0) + bonus
    if total_gain > 0:
        session.add(XpEntry(user_id=a.user_id, course_id=a.course_id, amount=total_gain, reason=a.mode, ref_id=a.id))
    a.xp = total_gain

    completed = None
    student = user if user is not None and user.id == a.user_id else await session.get(User, a.user_id)
    if ended != "abandoned" and student is not None:
        p = await session.scalar(select(Progress).where(Progress.user_id == a.user_id, Progress.lesson_id == x.id))
        if p is None:
            p = Progress(user_id=a.user_id, lesson_id=x.id, course_id=x.course_id, opened_at=now)
            session.add(p)
        if ended != "no_hearts":  # yuraklar tugasa — natija hisoblanmaydi (dars ham tugamaydi)
            p.best_percent = max(p.best_percent or 0.0, a.percent)
            p.stars = max(p.stars or 0, a.stars)
        await session.flush()
        was_done = bool(p.completed_at)
        done, lesson_xp = await L.try_complete(session, student, x, c)
        completed = {"now": done and not was_done, "done": done}
        a.xp += lesson_xp
        await L.mark_activity(session, tz, a.user_id)
    await session.flush()

    after_badges = GM.earned_badges(await GM.badge_stats(session, a.user_id))
    after = GM.level_for(await GM.total_xp(session, a.user_id))
    cert = None
    if not had_cert:
        row = await session.scalar(select(Certificate).where(Certificate.user_id == a.user_id,
                                                             Certificate.course_id == a.course_id))
        cert = row.code if row else None
    nxt = None
    if student is not None:
        _, nl = await L.neighbours(session, student, x)
        nxt = {"id": nl.id, "title": nl.title} if nl else None
    out = summary_of(a, x)
    out.update(new_badges=GM.badge_info(after_badges - before_badges),
               level_up=after if after["level"] > before_level else None, level=after,
               completed=completed, certificate=cert, next=nxt)
    return out

