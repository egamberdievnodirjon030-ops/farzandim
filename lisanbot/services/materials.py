"""Dars materiallari: o'qituvchi yuklaydi (bot yoki ilova/panel), o'quvchi botda va ilovada oladi.

Fayl Telegram'da saqlanadi (file_id) — botdan yuklanganda diskka yozilmaydi. Ilova/panel orqali yuklanganda
fayl ``MATERIALS_DIR`` ga yoziladi va o'quvchiga yuborilgach Telegram file_id ham saqlanadi.
"""
from __future__ import annotations

import logging
import re
import secrets
from pathlib import Path

from aiogram.types import FSInputFile
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..i18n import t
from ..models import Enrollment, Exercise, Material, Role, User
from ..textutil import esc
from . import protect
from .core import Ctx, audit, get_policy
from .perms import can

log = logging.getLogger(__name__)
MAX_BYTES = 500 * 1024 * 1024  # standart chegara; haqiqiysi — max_bytes(ctx) (UPLOAD_MAX_MB)
BOT_SEND_LIMIT = 50 * 1024 * 1024  # bot Telegram'ga shundan katta faylni yubora olmaydi — ilova havolasi boradi
BOT_DOWNLOAD_LIMIT = 20 * 1024 * 1024  # botga yuborilgan faylni server shu hajmgacha yuklab ola oladi
CHUNK_MAX = 16 * 1024 * 1024  # bo'laklab yuklashda bitta bo'lak
GUARD_FROM = 20 * 1024 * 1024  # shundan katta fayl uchun diskdagi zaxira tekshiriladi


def max_bytes(ctx: Ctx) -> int:
    return max(1, int(ctx.config.upload_max_mb or 500)) * 1024 * 1024


def course_max_mb(ctx: Ctx) -> int:
    """Kurs kutubxonasi fayli (video dars) chegarasi. 2000 MB dan oshmaydi: hajm bazada 32 bitli son."""
    return min(2000, max(1, int(ctx.config.course_upload_max_mb or 2000)))


# ---- Bo'laklab yuklash. Bo'lak faqat to'liq kelgach yoziladi: telefon tarmog'i o'rtada uzilsa, yarim bo'lak faylga tushmaydi.
def part_state(part: Path) -> tuple[int, int]:
    """(qabul qilingan bo'laklar soni, ularning jami hajmi)."""
    marker = part.with_suffix(".seq")
    raw = marker.read_text().split() if marker.exists() else []
    if not raw:
        return 0, 0
    return int(raw[0]), int(raw[1]) if len(raw) > 1 else (part.stat().st_size if part.exists() else 0)


def append_part(part: Path, seq: int, data: bytes) -> int:
    """Navbatdagi bo'lakni qo'shadi; oldingi muvaffaqiyatsiz yozuvdan qolgan ortiqcha bayt kesib tashlanadi."""
    _, have = part_state(part)
    with part.open("ab") as fh:
        if fh.tell() > have:
            fh.truncate(have)
        fh.write(data)
    part.with_suffix(".seq").write_text(f"{seq} {have + len(data)}")
    return have + len(data)


def low_space(ctx: Ctx, incoming: int) -> str | None:
    """Katta fayl disk zaxirasini (DISK_MIN_FREE_GB) yeb qo'ysa — rad etiladi: aks holda joy bo'shatish uchun
    eng eski dars yozuvlari o'chib ketardi (storage.py)."""
    from .storage import GB, free_bytes

    if incoming <= GUARD_FROM:
        return None
    free = free_bytes(Path(ctx.config.materials_dir))
    if free - incoming >= ctx.config.disk_min_free_gb * GB:
        return None
    return (f"Serverda joy yetmaydi: {free / GB:.1f} GB bo'sh, {ctx.config.disk_min_free_gb} GB zaxira turishi kerak. "
            "Rahbarga ayting yoki videoni havola (YouTube) bilan qo'ying")
ACTIVE_ENR = ("active", "frozen", "pending_schedule", "suspended")
KINDS = ("document", "photo", "audio", "video", "voice", "link", "text")
ICON = {"document": "📄", "photo": "🖼", "audio": "🎧", "voice": "🎙", "video": "🎬", "link": "🔗", "text": "📝"}
# Ilovada qanday ko'rsatiladi: video/rasm — oldindan ko'rinish, PDF — ilova ichida, Word/Excel/PPT — o'z tugmasi
EXT_TYPE = {"pdf": "pdf", "doc": "doc", "docx": "doc", "odt": "doc", "rtf": "doc", "txt": "doc",
            "xls": "sheet", "xlsx": "sheet", "ods": "sheet", "csv": "sheet",
            "ppt": "slides", "pptx": "slides", "odp": "slides",
            "zip": "archive", "rar": "archive", "7z": "archive",
            "mp4": "video", "mov": "video", "webm": "video", "mkv": "video", "avi": "video", "m4v": "video",
            "mp3": "audio", "m4a": "audio", "ogg": "audio", "oga": "audio", "wav": "audio", "aac": "audio", "opus": "audio",
            "jpg": "image", "jpeg": "image", "png": "image", "gif": "image", "webp": "image", "heic": "image"}


async def teacher_students(session: AsyncSession, teacher_id: int) -> list[User]:
    rows = await session.scalars(select(Enrollment).where(Enrollment.teacher_id == teacher_id,
                                                          Enrollment.status.in_(ACTIVE_ENR)))
    seen: dict[int, User] = {}
    for e in rows:
        if e.student.is_active:
            seen.setdefault(e.student_id, e.student)
    return sorted(seen.values(), key=lambda u: u.full_name)


async def student_teacher_ids(session: AsyncSession, student_id: int) -> list[int]:
    return [x for x in await session.scalars(select(Enrollment.teacher_id).where(
        Enrollment.student_id == student_id, Enrollment.status.in_(ACTIVE_ENR), Enrollment.teacher_id.is_not(None)))]


def _exercise_materials(student_id: int, teachers: list[int]):
    """O'quvchiga berilgan mashqlarga biriktirilgan materiallar — u ularni ham ko'radi (mashqni bajarish uchun)."""
    return select(Exercise.material_id).where(
        Exercise.material_id.is_not(None), Exercise.deleted_at.is_(None), Exercise.status != "draft",
        or_(Exercise.student_id == student_id, (Exercise.student_id.is_(None)) & (Exercise.author_id.in_(teachers or [-1]))))


def sees_all(user: User) -> bool:
    """Hamma o'qituvchining materialini ko'radi (mashqlarni ko'radigan odam unga biriktirilgan materialni ham)."""
    return can(user, "materials.view") or can(user, "exercises.view")


async def visible_for(session: AsyncSession, user: User, limit: int = 200) -> list[Material]:
    # Ta'lim kutubxonasi fayllari (kurslar uchun) bu ro'yxatga kirmaydi — ular «Kutubxona» va darslarda
    q = select(Material).where(Material.deleted_at.is_(None), Material.library.is_not(True))
    if user.role == Role.STUDENT:
        teachers = await student_teacher_ids(session, user.id)
        q = q.where(or_(Material.student_id == user.id,
                        (Material.student_id.is_(None)) & (Material.author_id.in_(teachers or [-1])),
                        Material.id.in_(_exercise_materials(user.id, teachers))))
    elif not sees_all(user):
        if user.role != Role.TEACHER and not can(user, "materials.add"):
            return []
        q = q.where(Material.author_id == user.id)
    return list(await session.scalars(q.order_by(Material.id.desc()).limit(limit)))


async def can_see(session: AsyncSession, user: User, m: Material) -> bool:
    if m.deleted_at is not None:
        return False
    if m.library:  # kutubxona: xodimlar hammasini, o'quvchi — ochiq qilinganini (darsdagi fayllar — imzolangan havola)
        return user.role != Role.STUDENT or bool(m.public)
    if sees_all(user) or m.author_id == user.id:
        return True
    if user.role == Role.STUDENT:
        if m.student_id == user.id:
            return True
        teachers = await student_teacher_ids(session, user.id)
        if m.student_id is None and m.author_id in teachers:
            return True
        return m.id in set(await session.scalars(_exercise_materials(user.id, teachers)))
    return False


def can_delete(user: User, m: Material) -> bool:
    return m.author_id == user.id or can(user, "materials.manage")


def title_from(name: str | None, fallback: str) -> str:
    base = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", (name or "").strip())
    return (base or fallback)[:200]


async def create(session: AsyncSession, ctx: Ctx, author: User, student: User | None, *, title: str, kind: str,
                 tg_file_id: str | None = None, file_path: str | None = None, file_name: str | None = None,
                 mime: str | None = None, size: int | None = None, url: str | None = None,
                 text: str | None = None) -> Material:
    if not can(author, "materials.add"):
        raise ValueError("Materialni o'qituvchi yuklaydi")
    if kind not in KINDS:
        raise ValueError("Material turi noto'g'ri")
    if student is not None:
        if student.role != Role.STUDENT:
            raise ValueError("O'quvchi topilmadi")
        if author.role == Role.TEACHER and student.id not in {u.id for u in await teacher_students(session, author.id)}:
            raise ValueError("Bu o'quvchi sizga biriktirilmagan")
    elif author.role != Role.TEACHER:
        raise ValueError("Qaysi o'quvchi uchun ekanini tanlang")
    if kind == "link" and not re.match(r"^https?://\S+$", url or ""):
        raise ValueError("Havola http:// yoki https:// bilan boshlanishi kerak")
    m = Material(author_id=author.id, student_id=student.id if student else None, title=title.strip()[:200] or "Material",
                 kind=kind, tg_file_id=tg_file_id, file_path=file_path, file_name=(file_name or "")[:200] or None,
                 mime=(mime or "")[:100] or None, size=size, url=url, text=text)
    session.add(m)
    await session.flush()
    await audit(session, author, "material.add", "material", m.id, {"student": m.student_id, "kind": kind})
    return m


async def recipients(session: AsyncSession, m: Material) -> list[User]:
    if m.student_id:
        st = await session.get(User, m.student_id)
        return [st] if st else []
    return await teacher_students(session, m.author_id)


def disk_path(ctx: Ctx, m: Material) -> Path | None:
    if not m.file_path:
        return None
    p = Path(ctx.config.materials_dir) / m.file_path
    return p if p.is_file() else None


async def send_to(session: AsyncSession, ctx: Ctx, m: Material, chat_id: int, caption: str,
                  protected: bool = False) -> bool:
    """Bitta chatga materialni yuboradi. Birinchi yuborishda Telegram file_id saqlab qo'yiladi.

    ``protected`` — Telegram himoyalangan xabar: saqlab, uzatib (forward) bo'lmaydi."""
    bot = ctx.bot
    if bot is None:
        return False
    try:
        if m.kind in ("link", "text"):
            body = caption + "\n\n" + (esc(m.url) if m.kind == "link" else esc(m.text or ""))
            await bot.send_message(chat_id, body, disable_web_page_preview=False, protect_content=protected)
            return True
        src = m.tg_file_id
        if not src:
            path = disk_path(ctx, m)
            if path is None:
                return False
            if path.stat().st_size > BOT_SEND_LIMIT:
                # Telegram boti 50 MB dan katta faylni yubora olmaydi — ilovada ochiladi (u yerda to'liq hajmda)
                from ..bot.keyboards import app_kb

                size_mb = path.stat().st_size / 1048576
                await bot.send_message(chat_id, f"{caption}\n📦 {size_mb:.0f} MB — ilovada oching (Mashqlar → Materiallar).",
                                       reply_markup=app_kb("uz", "study", label_key="open_in_app"),
                                       protect_content=protected)
                return True
            src = FSInputFile(path, filename=m.file_name or path.name)
        method = {"photo": bot.send_photo, "audio": bot.send_audio, "video": bot.send_video,
                  "voice": bot.send_voice}.get(m.kind, bot.send_document)
        field = {"photo": "photo", "audio": "audio", "video": "video", "voice": "voice"}.get(m.kind, "document")
        msg = await method(chat_id, src, caption=caption, protect_content=protected)
        if not m.tg_file_id:
            got = getattr(msg, field, None)
            got = got[-1] if isinstance(got, list) and got else got
            m.tg_file_id = getattr(got, "file_id", None)
        return True
    except Exception as e:  # noqa: BLE001 — bitta o'quvchiga yetmasa, boshqalarga yuborishda davom etamiz
        log.warning("material %s -> %s yuborilmadi: %s", m.id, chat_id, e)
        return False


async def deliver(session: AsyncSession, ctx: Ctx, m: Material) -> tuple[int, int]:
    """Yangi materialni o'quvchi(lar)ga botda yuboradi. Qaytaradi (yetkazildi, jami)."""
    people = await recipients(session, m)
    guard = bool((await get_policy(session)).protect_materials)  # o'quvchida: saqlab/uzatib bo'lmaydi
    ok = 0
    for st in people:
        if not st.tg_id or not st.is_active:
            continue
        caption = t("material_new", st.lang, title=esc(m.title), teacher=esc(m.author.full_name))
        ok += await send_to(session, ctx, m, st.tg_id, caption, protected=guard)
    return ok, len(people)


async def remove(session: AsyncSession, ctx: Ctx, m: Material, actor: User) -> None:
    if not can_delete(actor, m):
        raise ValueError("Faqat muallif yoki administrator o'chira oladi")
    m.deleted_at = utcnow()
    path = disk_path(ctx, m)
    if path is not None:
        try:
            path.unlink()
        except OSError:
            pass
    await audit(session, actor, "material.delete", "material", m.id)


def new_disk_name(original: str | None) -> str:
    ext = Path(original or "").suffix.lower()
    ext = ext if re.fullmatch(r"\.[a-z0-9]{1,6}", ext or "") else ""
    return f"{utcnow():%Y%m}/{secrets.token_hex(8)}{ext}"


async def file_bytes(ctx: Ctx, m: Material) -> tuple[bytes, str] | None:
    """Faqat botga yuborilgan (diskda yo'q) kichik fayllar uchun: Telegram'dan olib berish (20 MB gacha)."""
    if disk_path(ctx, m) is None and m.tg_file_id and ctx.bot is not None and (m.size or 0) <= BOT_DOWNLOAD_LIMIT:
        buf = await ctx.bot.download(m.tg_file_id)
        return (buf.read() if buf else b""), m.file_name or f"material-{m.id}"
    return None


def file_link(ctx: Ctx, m: Material, ttl: int = 6 * 3600) -> str | None:
    """Diskdagi faylga imzolangan havola: brauzer o'zi yuklaydi/o'ynatadi (katta fayl xotiraga olinmaydi).

    Havola bir soat davomida o'zgarmaydi — brauzer rasm va video ko'rinishini keshdan oladi."""
    if disk_path(ctx, m) is None and not (m.tg_file_id and (m.size or 0) <= BOT_DOWNLOAD_LIMIT):
        return None
    view = protect.view_only(m)
    if view and file_type(m) not in protect.VIEW_TYPES:
        return None  # himoyada Word/Excel/arxiv brauzerga berilmaydi — botda himoyalangan xabar bo'lib keladi
    import time

    from ..webapp.room import sign

    hour = int(time.time()) // 3600 * 3600
    # «:v» — faqat ko'rish: server yuklab olishga (dl) va to'g'ridan-to'g'ri ochishga ruxsat bermaydi
    payload = f"{m.id}:v" if view else str(m.id)
    return f"/app/m/{m.id}?k=" + sign(ctx.config.bot_token, "mat", payload, ttl + 3600, now=hour)


def serve_mime(m: Material) -> str | None:
    """Brauzerga beriladigan tur. iPhone'ning .mov fayli tuzilishi MP4 bilan bir xil, lekin «video/quicktime» deb
    berilsa ayrim brauzerlar o'ynatmaydi."""
    ext = (m.file_name or "").rsplit(".", 1)[-1].lower()
    if (m.mime or "").lower() in ("video/quicktime", "video/x-m4v") or (not m.mime and ext in ("mov", "m4v")):
        return "video/mp4"
    return m.mime


def file_type(m: Material) -> str:
    """video | image | audio | pdf | doc | sheet | slides | archive | link | text | file"""
    if m.kind in ("link", "text"):
        return m.kind
    mime = (m.mime or "").lower()
    ext = (m.file_name or "").rsplit(".", 1)[-1].lower() if "." in (m.file_name or "") else ""
    if mime.startswith("video/") or m.kind == "video":
        return "video"
    if mime.startswith("image/") or m.kind == "photo":
        return "image"
    if mime.startswith("audio/") or m.kind in ("audio", "voice"):
        return "audio"
    if mime == "application/pdf":
        return "pdf"
    if ext in EXT_TYPE:
        return EXT_TYPE[ext]
    if "word" in mime or "opendocument.text" in mime:
        return "doc"
    if "sheet" in mime or "excel" in mime:
        return "sheet"
    if "presentation" in mime or "powerpoint" in mime:
        return "slides"
    return "file"


def describe(m: Material) -> dict:
    ext = (m.file_name or "").rsplit(".", 1)[-1].upper() if "." in (m.file_name or "") else ""
    return {"id": m.id, "title": m.title, "kind": m.kind, "icon": ICON.get(m.kind, "📄"),
            "type": file_type(m), "ext": ext[:5],
            "file_name": m.file_name, "size": m.size, "url": m.url, "text": m.text,
            "author": m.author.full_name, "author_id": m.author_id,
            "student": m.student.full_name if m.student else None, "student_id": m.student_id,
            "created_at": m.created_at.isoformat(timespec="seconds") + "Z", "has_file": bool(m.tg_file_id or m.file_path),
            "mime": m.mime, "bot_ok": bool(m.tg_file_id) or (m.size or 0) <= BOT_SEND_LIMIT,
            "view_only": protect.view_only(m)}

