"""Kurslar katalogi (o'quvchi ilovasida): har bir kursning kartochkasi va to'liq sahifasi.

Matn: ``Course.info[lang]`` (panelda o'zgartirilgan) → bo'lmasa ``catalog_texts.TEXTS[code][lang]`` → o'zbekcha.
Dastur: kursga ulangan e'lon qilingan darslik (LMS) bo'lsa — uning modullari, bo'lmasa matndagi ro'yxat.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import catalog_texts as CT
from ..models import Course, LmsCourse, LmsLesson, LmsModule, Role, User
from . import profile as P
from .booking import COURSES
from .core import audit, get_policy

FIELDS = ("tagline", "about", "for_whom", "outcomes", "program")
LISTS = ("for_whom", "outcomes", "program")
LANGS = ("uz", "ru", "en")


def theme(c: Course) -> dict:
    base = dict(CT.THEMES.get(c.code, CT.DEFAULT_THEME))
    info = c.info or {}
    for k in ("c1", "c2", "icon"):
        if info.get(k):
            base[k] = info[k]
    return base


def texts(c: Course, lang: str) -> dict:
    lang = lang if lang in LANGS else "uz"
    std = CT.TEXTS.get(c.code, CT.GENERIC)
    out = dict(std.get(lang) or std.get("uz") or CT.GENERIC["uz"])
    mine = (c.info or {}).get(lang) or {}
    for k in FIELDS:
        v = mine.get(k)
        if v:  # bo'sh qoldirilgan maydon — standart matn
            out[k] = v
    if not out.get("tagline") and lang != "uz":  # tarjima yo'q — o'zbekchasi
        uz = texts(c, "uz")
        out = {k: out.get(k) or uz.get(k) for k in FIELDS}
    return out


async def _lms(session: AsyncSession, course_id: int) -> LmsCourse | None:
    return await session.scalar(select(LmsCourse).where(
        LmsCourse.platform_course_id == course_id, LmsCourse.status == "published").order_by(LmsCourse.position, LmsCourse.id))


async def _lms_counts(session: AsyncSession, lc: LmsCourse) -> tuple[int, int]:
    m = await session.scalar(select(func.count(LmsModule.id)).where(LmsModule.course_id == lc.id,
                                                                    LmsModule.status == "published")) or 0
    n = await session.scalar(select(func.count(LmsLesson.id)).where(LmsLesson.course_id == lc.id,
                                                                    LmsLesson.status == "published")) or 0
    return int(m), int(n)


async def _teachers(session: AsyncSession, code: str) -> int:
    rows = await session.scalars(select(User).where(User.role == Role.TEACHER, User.is_active.is_(True)))
    return sum(1 for u in rows if code in (P.data(u).get("directions") or []))


def _card(c: Course, lang: str, mine_id: int | None) -> dict:
    tx = texts(c, lang)
    return {"id": c.id, "code": c.code, "name": c.name, "tagline": tx.get("tagline") or "", "theme": theme(c),
            "price": c.price_cents, "mine": c.id == mine_id}


async def cards(session: AsyncSession, lang: str, mine_id: int | None = None) -> list[dict]:
    rows = await session.scalars(select(Course).where(Course.active.is_(True)).order_by(Course.id))
    out = [_card(c, lang, mine_id) for c in rows if not (c.info or {}).get("hidden")]
    order = {code: i for i, code in enumerate(COURSES)}  # botdagi tartib, keyin qolganlari
    out.sort(key=lambda x: (not x["mine"], order.get(x["code"], len(order)), x["id"]))  # o'z kursi birinchi
    return out


async def page(session: AsyncSession, c: Course, lang: str, mine_id: int | None = None) -> dict:
    p = await get_policy(session)
    lang = lang if lang in LANGS else "uz"
    tx = texts(c, lang)
    fm = CT.FORMAT[lang]
    lc = await _lms(session, c.id)
    program = [{"title": x} for x in tx.get("program") or []]
    fmt = [{"icon": "user", "text": fm["one2one"]}, {"icon": "clock", "text": fm["minutes"].format(n=p.lesson_minutes)},
           {"icon": "video", "text": fm["video_zoom"] if p.video_platform == "zoom" else fm["video_app"]},
           {"icon": "msg", "text": fm["langs"]}]
    if p.student_self_schedule:
        fmt.append({"icon": "calendar", "text": fm["self"]})
    lms = None
    if lc is not None:
        m, n = await _lms_counts(session, lc)
        lms = {"id": lc.id, "title": lc.title, "modules": m, "lessons": n}
        mods = list(await session.scalars(select(LmsModule).where(
            LmsModule.course_id == lc.id, LmsModule.status == "published").order_by(LmsModule.position, LmsModule.id)))
        if mods:  # haqiqiy darslik bo'lsa — dastur shu modullardan
            counts = dict((await session.execute(select(LmsLesson.module_id, func.count(LmsLesson.id)).where(
                LmsLesson.course_id == lc.id, LmsLesson.status == "published").group_by(LmsLesson.module_id))).all())
            program = [{"title": x.title, "lessons": int(counts.get(x.id, 0))} for x in mods]
        if n:
            fmt.append({"icon": "book", "text": fm["lms"].format(m=m, l=n)})
    return {**_card(c, lang, mine_id), "about": tx.get("about") or "", "for_whom": tx.get("for_whom") or [],
            "outcomes": tx.get("outcomes") or [], "program": program, "format": fmt, "lms": lms,
            "teachers": await _teachers(session, c.code)}


# ================================================================ panel: tahrirlash
def editor(c: Course) -> dict:
    """Panel uchun: har til bo'yicha joriy matn (o'zgartirilgan yoki standart) va qaysi maydon o'zgartirilgani."""
    info = c.info or {}
    out = {"id": c.id, "code": c.code, "name": c.name, "theme": theme(c), "hidden": bool(info.get("hidden")),
           "icons": list(CT.ICONS), "langs": {}}
    for lang in LANGS:
        std = (CT.TEXTS.get(c.code, CT.GENERIC).get(lang) or {})
        mine = info.get(lang) or {}
        out["langs"][lang] = {k: (mine.get(k) or std.get(k) or ([] if k in LISTS else "")) for k in FIELDS}
        out["langs"][lang]["changed"] = [k for k in FIELDS if mine.get(k)]
    return out


def _clean_color(v: object) -> str | None:
    s = str(v or "").strip()
    return s if len(s) == 7 and s.startswith("#") and all(ch in "0123456789abcdefABCDEF" for ch in s[1:]) else None


async def save(session: AsyncSession, c: Course, body: dict, actor: User) -> None:
    """Bir til matni + ko'rinish. Standartdan farq qilmaydigan maydon saqlanmaydi (standart yangilansa — o'zi yangilanadi)."""
    info = dict(c.info or {})
    lang = body.get("lang")
    if lang in LANGS:
        std = (CT.TEXTS.get(c.code, CT.GENERIC).get(lang) or {})
        mine = dict(info.get(lang) or {})
        for k in FIELDS:
            if k not in body:
                continue
            v = body[k]
            if k in LISTS:
                v = [str(x).strip()[:200] for x in (v if isinstance(v, list) else str(v or "").split("\n")) if str(x).strip()][:12]
            else:
                v = str(v or "").strip()[:200 if k == "tagline" else 2000]
            if not v or v == std.get(k):
                mine.pop(k, None)
            else:
                mine[k] = v
        info[lang] = mine
    name = str(body.get("name") or "").strip()[:100]
    if name and name != c.name:  # nom — bot, ilova va panelda bir xil (Course.name)
        info["old_name"] = c.name
        c.name = name
    if "icon" in body and body["icon"] in CT.ICONS:
        info["icon"] = body["icon"]
    for k in ("c1", "c2"):
        if k in body and _clean_color(body[k]):
            info[k] = _clean_color(body[k])
    if "hidden" in body:
        info["hidden"] = bool(body["hidden"])
    c.info = info
    await audit(session, actor, "course.catalog", "course", c.id, {"lang": lang})
