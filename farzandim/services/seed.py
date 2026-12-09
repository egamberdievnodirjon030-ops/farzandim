"""Namuna ma'lumotlar: kurslar (``seed_content.COURSES``), demo akkauntlar, jonli darslar va o'yinlar tarixi.

    python -m farzandim demo     # yoki .env da SEED_DEMO=1

Demo akkauntlar: administrator 900000001 / admin123, o'qituvchi 900000003 / teacher123,
ota-ona 900000002 / demo123 (farzandlari: Aziza — 4-sinf, Bobur — 2-sinf).
"""
from __future__ import annotations

import logging
import os
import random
import shutil
import subprocess
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Activity, Attempt, Course, LiveLesson, Module, Payment, Progress, Role, Setting, User, XpEntry
from ..timeutil import from_local, local_day, utcnow
from . import accounts as A
from . import game as GAME
from . import grading as G
from . import lms as L
from . import media as MEDIA
from .olympiad import seed_olympiad
from .seed_content import COURSES, LIVE

log = logging.getLogger(__name__)
MARK = "demo_seeded"
TZ = "Asia/Tashkent"

ADMIN = ("900000001", "admin123", "Administrator")
TEACHER = ("900000003", "teacher123", "Dilshod Karimov")
PARENT = ("900000002", "demo123", "Nodira Karimova")
CLASSMATES = [("Jasur Toshmatov", "tiger", 410), ("Madina Rahimova", "unicorn", 365), ("Sardor Aliyev", "fox", 240),
              ("Dilnoza Qodirova", "owl", 180), ("Temur Nazarov", "panda", 95)]


# ------------------------------------------------------------------ yordamchilar
def correct_answer(td: dict) -> dict:
    """Topshiriqning to'g'ri javobi — o'yin API'siga yuboriladigan shaklda."""
    t, d = td["type"], td["data"]
    if t == "single":
        return {"choice": d["correct"]}
    if t == "multiple":
        return {"choices": list(d["correct"])}
    if t == "true_false":
        return {"value": bool(d["correct"])}
    if t == "short":
        return {"text": d["accepted"][0]}
    if t == "fill_gaps":
        return {"gaps": [s["alts"][0] for s in G.gap_segments(d["text"]) if "gap" in s]}
    if t == "matching":
        return {"pairs": {p["id"]: p["id"] for p in d["pairs"]}}
    if t == "word_order":
        return {"tokens": [tk["id"] for tk in G.word_tokens(d) if tk["id"].startswith("w")]}
    raise ValueError(t)


def wrong_answer(td: dict) -> dict:
    t, d = td["type"], td["data"]
    if t == "single":
        return {"choice": next(o["id"] for o in d["options"] if o["id"] != d["correct"])}
    if t == "multiple":
        return {"choices": [next(o["id"] for o in d["options"] if o["id"] not in d["correct"])]}
    if t == "true_false":
        return {"value": not d["correct"]}
    if t == "short":
        return {"text": "0" if d["accepted"][0] != "0" else "1"}
    if t == "fill_gaps":
        return {"gaps": ["?" for s in G.gap_segments(d["text"]) if "gap" in s]}
    if t == "matching":
        ids = [p["id"] for p in d["pairs"]]
        return {"pairs": {a: b for a, b in zip(ids, ids[1:] + ids[:1])}}
    if t == "word_order":
        return {"tokens": list(reversed([tk["id"] for tk in G.word_tokens(d) if tk["id"].startswith("w")]))}
    raise ValueError(t)


def demo_video(cfg) -> tuple[str, int] | None:
    """Namuna video (ffmpeg bo'lsa): «bu yerga o'qituvchi videosi yuklanadi» yozuvi bilan 12 soniyalik rolik."""
    if cfg is None or not shutil.which("ffmpeg"):
        return None
    rel = "demo/namuna-video.mp4"
    out = MEDIA.root(cfg) / rel
    if out.is_file() and out.stat().st_size > 0:
        return rel, out.stat().st_size
    out.parent.mkdir(parents=True, exist_ok=True)
    font = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if os.path.exists(f)), None)
    ff = f":fontfile={font}" if font else ""
    draw = ",".join([
        f"drawtext=text='Farzandim'{ff}:fontsize=72:fontcolor=white:x=(w-tw)/2:y=h/2-110",
        f"drawtext=text='Namuna video'{ff}:fontsize=40:fontcolor=0xFFE58A:x=(w-tw)/2:y=h/2-10",
        f"drawtext=text='Bu yerga o‘qituvchi videosi yuklanadi'{ff}:fontsize=30:fontcolor=white:"
        "x=(w-tw)/2:y=h/2+50",
        f"drawtext=text='%{{eif\\:12-t\\:d}}'{ff}:fontsize=36:fontcolor=white@0.8:x=w-tw-30:y=h-th-24",
    ])
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "lavfi", "-i", "color=c=0x6C4CF1:s=960x540:d=12:r=25",
           "-f", "lavfi", "-i", "sine=frequency=523:duration=12:sample_rate=44100",
           "-filter_complex", f"[0:v]{draw}[v];[1:a]volume=0.04[a]",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", "-shortest", str(out)]
    try:
        subprocess.run(cmd, check=True, timeout=120, capture_output=True)
    except (subprocess.SubprocessError, OSError) as e:
        log.warning("Namuna video yaratilmadi: %s", e)
        out.unlink(missing_ok=True)
        return None
    return rel, out.stat().st_size


async def _user(session: AsyncSession, role: str, phone: str, password: str, name: str) -> User:
    u = await A.by_phone(session, phone)
    if u is None:
        u = (await A.create_staff(session, role, name, phone, password) if role in Role.STAFF
             else await A.register_parent(session, name, phone, password))
    return u


async def _build_courses(session: AsyncSession, author: User, video_id: int | None) -> dict[str, Course]:
    made: dict[str, Course] = {}
    for spec in COURSES:
        c = await L.create_course(session, author, spec["title"], {
            "subject": spec["subject"], "grade": spec["grade"], "short": spec.get("short", ""),
            "description": G.text_to_html(spec.get("description", "")) if spec.get("description") else None,
            "status": "published", "free_lessons": spec.get("free_lessons", 2)})
        first_module = True
        for mspec in spec["modules"]:
            if first_module:
                m = await session.scalar(select(Module).where(Module.course_id == c.id))
                m.title = mspec["title"]
                first_module = False
            else:
                m = await L.create_module(session, author, c, mspec["title"])
            for xs in mspec["lessons"]:
                x = await L.create_lesson(session, author, m, xs["title"])
                await L.create_block(session, author, x, "video", data={
                    "title": xs.get("video", ""), "media_id": video_id,
                    "caption": "Namuna video. O'qituvchi o'z videosini admin paneldan yuklaydi."})
                await L.create_block(session, author, x, "text", data={"html": G.text_to_html(xs["text"])})
                if xs.get("tip"):
                    await L.create_block(session, author, x, "message", data={
                        "author": "Maslahat", "html": G.text_to_html(xs["tip"]), "tone": "tip"})
                fields = {"status": "published", "p_enabled": bool(xs.get("tasks"))}
                if xs.get("mode") == "exam":
                    fields.update(p_mode="exam", p_time_min=xs.get("time", 20), p_attempts=xs.get("attempts"),
                                  p_pass=xs.get("pass", 60), p_hearts=0, p_shuffle_tasks=False)
                if xs.get("description"):
                    fields["p_description"] = xs["description"]
                await L.update_lesson(session, author, x, fields)
                if xs.get("tasks"):
                    res = await L.import_tasks(session, author, x, xs["tasks"])
                    if res["errors"]:
                        raise RuntimeError(f"{spec['title']} / {xs['title']}: {res['errors']}")
        made[spec["title"]] = c
    return made


async def play(session: AsyncSession, student: User, x, c: Course, mistakes: int = 0, days_ago: int = 0,
               rng: random.Random | None = None) -> dict:
    """O'quvchi nomidan darsni o'ynash (haqiqiy o'yin mantig'i orqali) — demo tarix uchun."""
    rng = rng or random.Random(student.id * 1000 + x.id)
    await L.mark_read(session, TZ, student, x, c)
    a = await GAME.start(session, TZ, student, x, c)
    wrong = set(rng.sample(range(len(a.task_ids)), min(mistakes, len(a.task_ids))))
    result = None
    for i, tid in enumerate(list(a.task_ids)):
        td = L.task_dict(await L.get_task(session, tid))
        ans = wrong_answer(td) if i in wrong else correct_answer(td)
        if a.mode == "game":
            out = await GAME.check(session, None, TZ, student, a.id, tid, ans)
            if out["finished"]:
                result = out["summary"]
                break
        else:
            await GAME.save_answer(session, student, a.id, tid, ans)
    if result is None:
        result = await GAME.submit(session, TZ, student, a.id)
    if days_ago:
        await _backdate(session, student, a, days_ago)
    return result


async def _backdate(session: AsyncSession, student: User, a: Attempt, days: int) -> None:
    """Demo tarix: o'yinni o'tgan kunlarga ko'chirish (seriya va haftalik grafik uchun)."""
    shift = timedelta(days=days)
    a.started_at -= shift
    a.submitted_at = (a.submitted_at or utcnow()) - shift
    await session.flush()
    for e in await session.scalars(select(XpEntry).where(XpEntry.user_id == student.id,
                                                          XpEntry.created_at > utcnow() - timedelta(minutes=5))):
        e.created_at -= shift  # (SQLite'da sana arifmetikasi yo'q — Python'da)
    p = await session.scalar(select(Progress).where(Progress.user_id == student.id, Progress.lesson_id == a.lesson_id))
    if p is not None:
        for k in ("opened_at", "read_at", "completed_at"):
            if getattr(p, k):
                setattr(p, k, getattr(p, k) - shift)
    # bugungi faollik o'chiriladi — demo bola bugungi maqsadni o'zi bajarsin
    await session.execute(delete(Activity).where(Activity.user_id == student.id, Activity.day == local_day(TZ)))
    await _activity(session, student.id, days)


async def _activity(session: AsyncSession, user_id: int, days_ago: int) -> None:
    day = local_day(TZ) - timedelta(days=days_ago)
    if await session.scalar(select(Activity.id).where(Activity.user_id == user_id, Activity.day == day)) is None:
        session.add(Activity(user_id=user_id, day=day))
        await session.flush()


# ------------------------------------------------------------------ asosiy
async def seed_demo(session: AsyncSession, force: bool = False, cfg=None) -> bool:
    """Namuna ma'lumotlarni bir marta qo'shadi. ``force`` — bazada boshqa kurslar bo'lsa ham qo'shish."""
    if await session.scalar(select(Setting.key).where(Setting.key == MARK)):
        return False
    if not force and await session.scalar(select(func.count()).select_from(Course)):
        return False

    admin = await _user(session, Role.ADMIN, *ADMIN)
    teacher = await _user(session, Role.TEACHER, *TEACHER)
    parent = await _user(session, Role.PARENT, *PARENT)

    video_id = None
    if (made := demo_video(cfg)) is not None:
        rel, size = made
        video_id = (await MEDIA.register(session, teacher, rel, "namuna-video.mp4", "video/mp4", size,
                                         title="Namuna video")).id
    courses = await _build_courses(session, teacher, video_id)
    await seed_olympiad(session, cfg, teacher, video_id)  # olimpiada darajasidagi rasmli masalalar (2–6-sinf)

    # --- farzandlar
    kids = {k.full_name: k for k in await A.children(session, parent)}
    aziza = kids.get("Aziza Karimova") or await A.add_child(session, parent, "Aziza Karimova", 4, "fox", "prezident")
    bobur = kids.get("Bobur Karimov") or await A.add_child(session, parent, "Bobur Karimov", 2, "lion", "ixtisos")
    aziza.access_until = utcnow() + timedelta(days=24)  # obuna faol
    aziza.last_seen_at = utcnow() - timedelta(hours=20)
    bobur.last_seen_at = utcnow() - timedelta(days=1, hours=3)
    session.add(Payment(parent_id=parent.id, child_id=aziza.id, plan="m1", months=1, amount=149000,
                        status="approved", note="Demo to'lov", created_at=utcnow() - timedelta(days=6),
                        decided_at=utcnow() - timedelta(days=6), decided_by=admin.id))

    # --- Aziza: 5 kunlik seriya, bir nechta dars tugagan
    math4 = courses["Matematika · 4-sinf"]
    logic4 = courses["Mantiqiy fikrlash · 4-sinf"]
    tili4 = courses["Ona tili · 4-sinf"]
    m4 = await L.ordered_lessons(session, math4.id)
    l4 = await L.ordered_lessons(session, logic4.id)
    t4 = await L.ordered_lessons(session, tili4.id)
    plan = [(m4[0], math4, 0, 4), (l4[0], logic4, 1, 3), (m4[1], math4, 1, 2), (t4[0], tili4, 0, 1)]
    for x, c, mistakes, days in plan:
        await play(session, aziza, x, c, mistakes=mistakes, days_ago=days)
    for d in (5, 6, 8):
        await _activity(session, aziza.id, d)
        session.add(XpEntry(user_id=aziza.id, course_id=math4.id, amount=30, reason="bonus",
                            created_at=utcnow() - timedelta(days=d)))

    # --- Bobur: bitta dars
    math2 = courses["Matematika · 2-sinf"]
    await play(session, bobur, (await L.ordered_lessons(session, math2.id))[0], math2, mistakes=1, days_ago=1)

    # --- reyting uchun sinfdoshlar (alohida demo oila)
    other = await _user(session, Role.PARENT, "900000009", "demo123", "Namuna oila")
    have = {k.full_name for k in await A.children(session, other)}
    for i, (name, avatar, xp) in enumerate(CLASSMATES):
        if name in have:
            continue
        kid = await A.add_child(session, other, name, 4, avatar, "prezident")
        for d, part in enumerate((0.4, 0.35, 0.25)):
            session.add(XpEntry(user_id=kid.id, course_id=math4.id, amount=int(xp * part), reason="bonus",
                                created_at=utcnow() - timedelta(days=d + i % 2)))
            await _activity(session, kid.id, d + i % 2)
    session.add(Payment(parent_id=other.id, child_id=(await A.children(session, other))[0].id, plan="m3", months=3,
                        amount=399000, status="pending", note="Demo: chek tekshirilishini kutmoqda"))

    # --- jonli darslar
    for lv in LIVE:
        if "in_min" in lv:
            starts = (utcnow() + timedelta(minutes=lv["in_min"])).replace(second=0, microsecond=0)
        else:
            day = local_day(TZ) + timedelta(days=lv["days"])
            starts = from_local(datetime(day.year, day.month, day.day, lv["hour"], lv["minute"]), TZ)
        session.add(LiveLesson(title=lv["title"], description=lv["description"], grade=lv["grade"],
                               subject=lv["subject"], teacher=lv["teacher"], starts_at=starts,
                               duration_min=lv["duration"], is_free=lv["free"], created_by=teacher.id))

    session.add(Setting(key=MARK, value=True))
    await session.flush()
    return True
