"""Mashqlar: o'qituvchi yaratadi (test, qisqa javob, yozma, ovozli, fayl/rasm), o'quvchi ilovada bajaradi.

Test (choice) va qisqa javob (short) avtomatik tekshiriladi; yozma (text), ovozli (audio) va fayl (file)
savollarni o'qituvchi baholaydi. Hamma ballar bitta joyda hisoblanadi — bot va ilova bir xil qoidada.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import fmt_local, utcnow
from ..i18n import t
from ..models import Exercise, Material, Role, Submission, User
from ..textutil import esc
from . import materials
from .core import Ctx, audit, notify

AUTO = ("choice", "short")
MANUAL = ("text", "audio", "file")
TYPES = AUTO + MANUAL
TYPE_UZ = {"choice": "Test", "short": "Qisqa javob", "text": "Yozma", "audio": "Ovozli javob", "file": "Fayl / rasm"}
STAFF_VIEW = (Role.OWNER, Role.ADMIN, Role.FINANCE, Role.DEVELOPER)


# ================================================================ savollar
def normalize(s: str) -> str:
    """Qisqa javobni solishtirish: katta-kichik harf, bo'shliq, apostrof turlari va oxirgi tinish belgisi farq qilmaydi."""
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    s = re.sub(r"[‘’ʻʼ`´]", "'", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.rstrip(".!?;,")


def clean_questions(raw: list) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("Kamida bitta savol qo'shing")
    if len(raw) > 60:
        raise ValueError("Bitta mashqda 60 tadan ko'p savol bo'lmaydi")
    out = []
    for i, q in enumerate(raw, 1):
        if not isinstance(q, dict):
            raise ValueError(f"{i}-savol noto'g'ri")
        kind = q.get("type")
        if kind not in TYPES:
            raise ValueError(f"{i}-savol turi noto'g'ri")
        prompt = str(q.get("prompt") or "").strip()[:2000]
        if not prompt:
            raise ValueError(f"{i}-savol matnini yozing")
        try:
            points = int(q.get("points") or (1 if kind in AUTO else 5))
        except (TypeError, ValueError):
            raise ValueError(f"{i}-savol bali noto'g'ri") from None
        if not 1 <= points <= 100:
            raise ValueError(f"{i}-savol bali 1–100 bo'lsin")
        item = {"id": f"q{i}", "type": kind, "prompt": prompt, "points": points}
        if kind == "choice":
            options = [str(o).strip()[:300] for o in (q.get("options") or []) if str(o).strip()]
            if len(options) < 2:
                raise ValueError(f"{i}-savolda kamida 2 ta variant bo'lsin")
            try:
                answer = int(q.get("answer"))
            except (TypeError, ValueError):
                raise ValueError(f"{i}-savolda to'g'ri variantni belgilang") from None
            if not 0 <= answer < len(options):
                raise ValueError(f"{i}-savolda to'g'ri variantni belgilang")
            item.update(options=options, answer=answer)
        elif kind == "short":
            raw_acc = q.get("accept")
            acc = raw_acc if isinstance(raw_acc, list) else re.split(r"[|\n;]", str(raw_acc or ""))
            accept = [str(a).strip()[:200] for a in acc if str(a).strip()]
            if not accept:
                raise ValueError(f"{i}-savolga to'g'ri javob(lar)ni yozing")
            item["accept"] = accept
        out.append(item)
    return out


def public_questions(ex: Exercise, reveal: bool) -> list[dict]:
    """O'quvchiga: to'g'ri javoblar faqat baholangandan keyin ko'rsatiladi."""
    out = []
    for q in ex.questions:
        item = {k: v for k, v in q.items() if k not in ("answer", "accept")}
        if reveal:
            if "answer" in q:
                item["answer"] = q["answer"]
            if "accept" in q:
                item["accept"] = q["accept"]
        out.append(item)
    return out


def auto_score(ex: Exercise, answers: dict) -> tuple[int, dict[str, bool]]:
    total, marks = 0, {}
    for q in ex.questions:
        if q["type"] == "choice":
            try:
                ok = int(answers.get(q["id"])) == q["answer"]
            except (TypeError, ValueError):
                ok = False
        elif q["type"] == "short":
            ok = normalize(answers.get(q["id"], "")) in {normalize(a) for a in q["accept"]}
        else:
            continue
        marks[q["id"]] = ok
        total += q["points"] if ok else 0
    return total, marks


def has_manual(ex: Exercise) -> bool:
    return any(q["type"] in MANUAL for q in ex.questions)


# ================================================================ kim ko'radi
async def visible_for(session: AsyncSession, user: User, limit: int = 200, material_id: int | None = None) -> list[Exercise]:
    q = select(Exercise).where(Exercise.deleted_at.is_(None))
    if material_id is not None:
        q = q.where(Exercise.material_id == material_id)
    if user.role == Role.STUDENT:
        teachers = await materials.student_teacher_ids(session, user.id)
        q = q.where(Exercise.status != "draft", or_(
            Exercise.student_id == user.id, (Exercise.student_id.is_(None)) & (Exercise.author_id.in_(teachers or [-1]))))
    elif user.role == Role.TEACHER:
        q = q.where(Exercise.author_id == user.id)
    elif user.role not in STAFF_VIEW:
        return []
    return list(await session.scalars(q.order_by(Exercise.id.desc()).limit(limit)))


async def can_see(session: AsyncSession, user: User, ex: Exercise) -> bool:
    if ex.deleted_at is not None:
        return False
    if user.role in STAFF_VIEW or ex.author_id == user.id:
        return True
    if user.role == Role.STUDENT and ex.status != "draft":
        return ex.student_id == user.id or (ex.student_id is None and
                                            ex.author_id in await materials.student_teacher_ids(session, user.id))
    return False


def can_edit(user: User, ex: Exercise) -> bool:
    return ex.author_id == user.id or user.role in (Role.OWNER, Role.ADMIN)


# ================================================================ yaratish va e'lon qilish
async def save(session: AsyncSession, ctx: Ctx, author: User, data: dict, ex: Exercise | None = None) -> Exercise:
    if author.role not in (Role.TEACHER, Role.ADMIN, Role.OWNER):
        raise PermissionError("Mashqni o'qituvchi yaratadi")
    title = str(data.get("title") or "").strip()[:200]
    if not title:
        raise ValueError("Mashq nomini yozing")
    questions = clean_questions(data.get("questions"))
    student = None
    if data.get("student_id"):
        student = await session.get(User, int(data["student_id"]))
        if student is None or student.role != Role.STUDENT:
            raise ValueError("O'quvchi topilmadi")
        if author.role == Role.TEACHER and student.id not in {u.id for u in await materials.teacher_students(session, author.id)}:
            raise ValueError("Bu o'quvchi sizga biriktirilmagan")
    elif author.role != Role.TEACHER:
        raise ValueError("Qaysi o'quvchi uchun ekanini tanlang")
    material = None
    if data.get("material_id"):
        material = await session.get(Material, int(data["material_id"]))
        if material is None or material.deleted_at or not await materials.can_see(session, author, material):
            raise ValueError("Material topilmadi")
    due = data.get("due_at")
    due_at = None
    if due:
        try:
            due_at = datetime.fromisoformat(str(due).replace("Z", "")).replace(tzinfo=None)
        except ValueError:
            raise ValueError("Muddat noto'g'ri") from None
    if ex is None:
        ex = Exercise(author_id=author.id)
        session.add(ex)
    elif not can_edit(author, ex):
        raise PermissionError("Faqat muallif o'zgartiradi")
    elif ex.status != "draft" and await session.scalar(select(func.count(Submission.id)).where(
            Submission.exercise_id == ex.id)):
        raise ValueError("Topshirilgan mashqning savollarini o'zgartirib bo'lmaydi — yangisini yarating")
    ex.title, ex.instructions = title, str(data.get("instructions") or "").strip()[:4000] or None
    ex.questions, ex.max_score = questions, sum(q["points"] for q in questions)
    ex.student_id, ex.material_id, ex.due_at = (student.id if student else None), (material.id if material else None), due_at
    await session.flush()
    await audit(session, author, "exercise.save", "exercise", ex.id, {"questions": len(questions)})
    return ex


async def recipients(session: AsyncSession, ex: Exercise) -> list[User]:
    if ex.student_id:
        st = await session.get(User, ex.student_id)
        return [st] if st else []
    return await materials.teacher_students(session, ex.author_id)


async def publish(session: AsyncSession, ctx: Ctx, actor: User, ex: Exercise) -> int:
    from ..bot.keyboards import app_kb

    if not can_edit(actor, ex):
        raise PermissionError("Faqat muallif e'lon qiladi")
    if ex.status == "published":
        return 0
    ex.status, ex.published_at = "published", utcnow()
    await audit(session, actor, "exercise.publish", "exercise", ex.id)
    n = 0
    for st in await recipients(session, ex):
        due = t("exercise_due", st.lang, when=fmt_local(ex.due_at, st.tz)) if ex.due_at else ""
        n += await notify(session, st, t("exercise_new", st.lang, title=esc(ex.title), teacher=esc(ex.author.full_name),
                                         due=due), markup=app_kb(st.lang, "study"), dedup=f"expub:{ex.id}")
    return n


# ================================================================ topshirish va baholash
async def submit(session: AsyncSession, ctx: Ctx, student: User, ex: Exercise, answers: dict,
                 files: dict[str, dict] | None = None) -> Submission:
    if student.role != Role.STUDENT:
        raise PermissionError("Mashqni o'quvchi topshiradi")
    if ex.status != "published" or not await can_see(session, student, ex):
        raise ValueError("Mashq yopiq")
    sub = await session.scalar(select(Submission).where(Submission.exercise_id == ex.id,
                                                        Submission.student_id == student.id))
    if sub is not None and sub.status != "returned":
        raise ValueError("Bu mashq allaqachon topshirilgan")
    clean: dict = {}
    for q in ex.questions:
        qid = q["id"]
        if q["type"] in ("audio", "file"):
            if files and qid in files:
                clean[qid] = files[qid]
            elif sub is not None and isinstance(sub.answers.get(qid), dict):
                clean[qid] = sub.answers[qid]  # qayta topshirishda eski fayl qoladi
        elif qid in answers and answers[qid] not in (None, ""):
            val = answers[qid]
            clean[qid] = int(val) if q["type"] == "choice" and str(val).lstrip("-").isdigit() else str(val)[:5000]
    missing = [i for i, q in enumerate(ex.questions, 1) if q["id"] not in clean]
    if missing:
        raise ValueError("Javob berilmagan savollar: " + ", ".join(map(str, missing)))
    score, _ = auto_score(ex, clean)
    if sub is None:
        sub = Submission(exercise_id=ex.id, student_id=student.id)
        session.add(sub)
    else:
        sub.attempts += 1
    sub.answers, sub.auto_score, sub.max_score, sub.submitted_at = clean, score, ex.max_score, utcnow()
    sub.manual, sub.comment, sub.graded_at, sub.graded_by_id = {}, None, None, None
    if has_manual(ex):
        sub.status, sub.score = "submitted", None
        from ..bot.keyboards import app_kb

        await notify(session, ex.author, f"📝 <b>{esc(student.full_name)}</b> «{esc(ex.title)}» mashqini topshirdi — "
                                         f"tekshirib baholang (test qismi: {score} ball).",
                     markup=app_kb("uz", "study"), dedup=f"exsub:{ex.id}:{student.id}:{sub.attempts}")
    else:
        sub.status, sub.score, sub.graded_at = "graded", score, utcnow()
    await session.flush()
    await audit(session, student, "exercise.submit", "submission", sub.id, {"auto": score})
    return sub


async def grade(session: AsyncSession, ctx: Ctx, actor: User, sub: Submission, points: dict,
                comment: str | None, returned: bool = False) -> Submission:
    from ..bot.keyboards import app_kb

    ex = sub.exercise
    if not can_edit(actor, ex):
        raise PermissionError("Faqat mashq muallifi baholaydi")
    manual = {}
    for q in ex.questions:
        if q["type"] not in MANUAL:
            continue
        try:
            v = int(points.get(q["id"], 0) or 0)
        except (TypeError, ValueError):
            raise ValueError("Ball noto'g'ri") from None
        if not 0 <= v <= q["points"]:
            raise ValueError(f"«{q['prompt'][:30]}» uchun ball 0–{q['points']}")
        manual[q["id"]] = v
    sub.manual, sub.comment = manual, (comment or "").strip()[:2000] or None
    sub.graded_at, sub.graded_by_id = utcnow(), actor.id
    st = sub.student
    note = f"\n💬 {esc(sub.comment)}" if sub.comment else ""
    if returned:
        sub.status, sub.score = "returned", None
        await notify(session, st, t("exercise_returned", st.lang, title=esc(ex.title), comment=note),
                     markup=app_kb(st.lang, "study"), dedup=f"exret:{sub.id}:{sub.attempts}")
    else:
        sub.status, sub.score = "graded", sub.auto_score + sum(manual.values())
        await notify(session, st, t("exercise_graded", st.lang, title=esc(ex.title), score=sub.score,
                                    max=sub.max_score, comment=note),
                     markup=app_kb(st.lang, "study"), dedup=f"exgr:{sub.id}:{sub.attempts}")
    await audit(session, actor, "exercise.grade", "submission", sub.id, {"score": sub.score, "returned": returned})
    return sub


async def stats(session: AsyncSession, ex: Exercise) -> dict:
    rows = list(await session.scalars(select(Submission).where(Submission.exercise_id == ex.id)))
    total = len(await recipients(session, ex))
    graded = [r for r in rows if r.status == "graded"]
    return {"assigned": total, "submitted": len(rows), "to_grade": sum(r.status == "submitted" for r in rows),
            "avg": round(sum(r.score or 0 for r in graded) / len(graded), 1) if graded else None}
