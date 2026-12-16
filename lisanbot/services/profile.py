"""Xodim profili: majburiy va ixtiyoriy ma'lumotlar (o'qituvchi uchun 4 guruh, boshqa xodimlar uchun 2 guruh).

Majburiy (``REQUIRED``): F.I.Sh, tug'ilgan sana, telefon, Telegram, sertifikat nusxasi (faqat o'qituvchi),
profil rasmi. Ular to'ldirilmasa profil saqlanmaydi (``required_missing``) va o'qituvchiga o'quvchi yoki sinov
darsi biriktirilmaydi. Qolgan hamma maydon — ixtiyoriy (keyinroq to'ldiriladi).

A. Shaxsiy ma'lumot va aloqa — hamma xodim.
B. Malaka — faqat o'qituvchi.
C. Dars sozlamalari (yo'nalishlar, dars tillari, haftalik ish vaqti) — faqat o'qituvchi; bot sinov darsi
   vaqtlarini shular bo'yicha hisoblaydi. Bo'sh soatlar avtomatik hisoblanadi, qo'lda kiritilmaydi.
D. Hujjatlar va to'lov — hamma xodim; faqat egasi va rahbariyat (rahbar, administrator, moliya) ko'radi.

Profil to'liq bo'lmaguncha o'qituvchiga yangi o'quvchi va sinov darsi biriktirilmaydi
(siyosatdagi ``teacher_profile_required``). Qiymatlar ``User.profile`` (JSON) da, F.I.Sh va telefon —
``User`` ning o'z ustunlarida. Fayllar ``materials_dir/profile/<id>/`` da.
"""
from __future__ import annotations

import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import local, local_to_utc, utcnow
from ..models import Lesson, Role, User

TZ = "Asia/Tashkent"
WD = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]

# O'qituvchi yo'nalishlari (kod — Course.code bilan bir xil)
DIRECTIONS: list[tuple[str, str]] = [
    ("general", "General English"), ("truck", "English for Truck Drivers"),
    ("citizenship", "English for U.S Citizenship"), ("speaking", "Sprint Speaking"),
    ("nursing", "English for Nursing"),
]
LESSON_LANGS = [("uz", "O'zbekcha"), ("ru", "Ruscha")]
GROUPS = {"A": "Shaxsiy ma'lumot va aloqa", "B": "Malaka", "C": "Dars sozlamalari",
          "D": "Hujjatlar va to'lov (faqat rahbariyat ko'radi)"}
DOC_VIEWERS = (Role.OWNER, Role.ADMIN, Role.FINANCE)
EDITORS = (Role.OWNER, Role.ADMIN)
FILE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "application/pdf": "pdf"}
MAX_FILE = 10 * 1024 * 1024

# key, guruh, nom, tur, qo'shimcha (variantlar / izoh)
FIELDS: list[dict] = [
    {"key": "full_name", "g": "A", "label": "F.I.Sh. (pasportdagi lotin yozuvida)", "type": "text"},
    {"key": "birth_date", "g": "A", "label": "Tug'ilgan sana", "type": "date"},
    {"key": "phone", "g": "A", "label": "Telefon (+998…)", "type": "phone"},
    {"key": "telegram", "g": "A", "label": "Telegram", "type": "telegram",
     "hint": "Botga kirgan bo'lsa — o'zi yoziladi; bo'lmasa @username"},
    {"key": "photo", "g": "A", "label": "Profil rasmi (yuz aniq ko'rinsin)", "type": "file", "accept": "image"},
    {"key": "lang_level", "g": "B", "label": "Til bilish darajasi", "type": "select", "options": ["C1", "C2"]},
    {"key": "cert_type", "g": "B", "label": "Sertifikat turi", "type": "select", "options": ["IELTS", "CEFR", "Boshqa"]},
    {"key": "cert_score", "g": "B", "label": "Sertifikat bali", "type": "text", "hint": "Masalan: 7.5"},
    {"key": "cert_date", "g": "B", "label": "Sertifikat olingan sana", "type": "date"},
    {"key": "cert_file", "g": "B", "label": "Sertifikat nusxasi (PDF yoki rasm)", "type": "file"},
    {"key": "education", "g": "B", "label": "Ta'lim (OTM, fakultet, kurs yoki bitirgan yil)", "type": "text"},
    {"key": "exp_years", "g": "B", "label": "Ish tajribasi (yil)", "type": "int"},
    {"key": "exp_text", "g": "B", "label": "Ish tajribasi: qayerda, kimlarga dars bergan", "type": "textarea"},
    {"key": "results", "g": "B", "label": "O'quvchilarining natijalari", "type": "textarea",
     "hint": "Masalan: 15 o'quvchi CEFR B2 oldi"},
    {"key": "directions", "g": "C", "label": "Kurslar (yo'nalishlar)", "type": "multi",
     "options": [n for _, n in DIRECTIONS], "codes": [c for c, _ in DIRECTIONS]},
    {"key": "lesson_langs", "g": "C", "label": "Dars tillari", "type": "multi",
     "options": [n for _, n in LESSON_LANGS], "codes": [c for c, _ in LESSON_LANGS]},
    {"key": "hours", "g": "C", "label": "Ish smenasi (Toshkent vaqti, har kun uchun)", "type": "hours"},
    {"key": "max_trials", "g": "C", "label": "Kuniga eng ko'p sinov darsi", "type": "int", "default": 3},
    {"key": "passport", "g": "D", "label": "Pasport (ID-karta) seriyasi va raqami", "type": "text", "hint": "AA1234567"},
    {"key": "passport_by", "g": "D", "label": "Kim tomonidan berilgan", "type": "text"},
    {"key": "passport_date", "g": "D", "label": "Qachon berilgan", "type": "date"},
    {"key": "jshshir", "g": "D", "label": "JShShIR (14 ta raqam)", "type": "text"},
    {"key": "address", "g": "D", "label": "Doimiy yashash manzili", "type": "text"},
    {"key": "selfemp_no", "g": "D", "label": "O'zini o'zi band qilgan shaxs: ma'lumotnoma raqami", "type": "text"},
    {"key": "selfemp_date", "g": "D", "label": "Ma'lumotnoma sanasi", "type": "date"},
    {"key": "selfemp_file", "g": "D", "label": "Ma'lumotnoma fayli", "type": "file"},
    {"key": "payout", "g": "D", "label": "To'lov uchun karta yoki hisob raqami va bank", "type": "text"},
    {"key": "offer_file", "g": "D", "label": "Imzolangan oferta tasdiqnomasi (skan)", "type": "file"},
    {"key": "offer_date", "g": "D", "label": "Oferta imzolangan sana", "type": "date"},
    {"key": "start_date", "g": "D", "label": "Xizmat boshlangan sana", "type": "date"},
]
BY_KEY = {f["key"]: f for f in FIELDS}
# Majburiy maydonlar (shu tartibda ko'rsatiladi); qolganlari ixtiyoriy
REQUIRED = ("full_name", "birth_date", "phone", "telegram", "cert_file", "photo")
_TG_USER = re.compile(r"^(?:https?://)?(?:t\.me/|telegram\.me/)?@?([A-Za-z][A-Za-z0-9_]{3,31})$")
TEACHER_ONLY = ("B", "C")


def groups_for(u: User) -> tuple[str, ...]:
    return ("A", "B", "C", "D") if u.role == Role.TEACHER else ("A", "D")


def fields_for(u: User) -> list[dict]:
    g = groups_for(u)
    return [f for f in FIELDS if f["g"] in g]


def data(u: User) -> dict:
    return dict(u.profile or {})


def value(u: User, key: str):
    if key == "full_name":
        return u.full_name
    if key == "phone":
        return u.phone
    if key == "telegram":
        if u.tg_id:
            return f"@{u.tg_username}" if u.tg_username else "ulangan"
        return data(u).get("telegram")
    v = data(u).get(key)
    if key == "max_trials" and v in (None, ""):
        return BY_KEY[key]["default"]
    return v


def _filled(u: User, f: dict) -> bool:
    v = value(u, f["key"])
    if f["type"] == "hours":
        return bool(v) and any(v.get(str(d)) for d in range(7))
    if f["type"] == "multi":
        return any(c in f["codes"] for c in (v or []))
    if f["type"] == "file":
        return bool(v and v.get("file"))
    if f["key"] == "telegram":
        return bool(u.tg_id or data(u).get("telegram"))
    return v not in (None, "", [])


def required_fields(u: User) -> list[dict]:
    keys = {f["key"] for f in fields_for(u)}
    return [BY_KEY[k] for k in REQUIRED if k in keys]


def missing(u: User) -> list[dict]:
    """To'ldirilmagan MAJBURIY maydonlar (ixtiyoriylar hisobga olinmaydi)."""
    return [f for f in required_fields(u) if not _filled(u, f)]


def required_missing(u: User) -> str | None:
    """Saqlashdan oldin: majburiy maydon bo'sh bo'lsa — xato matni (saqlanmaydi)."""
    miss = missing(u)
    if not miss:
        return None
    return "Majburiy maydonlar to'ldirilmagan: " + ", ".join(f["label"].split(" (")[0] for f in miss)


def summary(u: User) -> dict:
    req = required_fields(u)
    miss = missing(u)
    opt = [f for f in fields_for(u) if f["key"] not in REQUIRED]
    return {"total": len(req), "filled": len(req) - len(miss), "complete": not miss,
            "missing": [f["label"] for f in miss],
            "optional_total": len(opt), "optional_filled": sum(1 for f in opt if _filled(u, f))}


async def required(session: AsyncSession) -> bool:
    from .core import get_policy

    return bool((await get_policy(session)).teacher_profile_required)


async def assign_error(session: AsyncSession, teacher: User) -> str | None:
    """O'quvchi yoki sinov darsi biriktirishdan oldin: profil to'liq bo'lmasa — xato matni."""
    if teacher.role != Role.TEACHER or not await required(session):
        return None
    miss = missing(teacher)
    if not miss:
        return None
    names = ", ".join(f["label"].split(" (")[0] for f in miss[:4]) + (f" va yana {len(miss) - 4} ta" if len(miss) > 4 else "")
    total = len(required_fields(teacher))
    return (f"{teacher.full_name}: profil to'liq emas — majburiy {total - len(miss)}/{total}. "
            f"Avval to'ldirilsin: {names}. Xodimlar → o'qituvchi → «Profil».")


# ================================================================ ish vaqti
_HM = re.compile(r"^\s*(\d{1,2})[:.](\d{2})\s*[-–—]\s*(\d{1,2})[:.](\d{2})\s*$")


def parse_ranges(text: str) -> list[str]:
    """«16:00-24:00, 04:00-10:00» → ["16:00-24:00", "04:00-10:00"]. Xato bo'lsa — ValueError."""
    out = []
    for part in re.split(r"[,;]+", text or ""):
        if not part.strip():
            continue
        m = _HM.match(part)
        if not m:
            raise ValueError(f"Vaqt noto'g'ri: «{part.strip()}» — masalan 16:00-24:00")
        h1, m1, h2, m2 = map(int, m.groups())
        if h1 > 23 or h2 > 24 or m1 > 59 or m2 > 59 or (h2 == 24 and m2):
            raise ValueError(f"Vaqt noto'g'ri: «{part.strip()}»")
        if (h1, m1) == (h2, m2):
            raise ValueError(f"Boshlanish va tugash bir xil: «{part.strip()}»")
        out.append(f"{h1:02d}:{m1:02d}-{h2:02d}:{m2:02d}")
    return out


def clean_hours(raw) -> dict:
    """{"0": "16:00-24:00, 04:00-10:00", …} yoki ro'yxatlar → {"0": ["16:00-24:00", …]} (0 — dushanba)."""
    if not isinstance(raw, dict):
        raise ValueError("Ish vaqti noto'g'ri")  # noqa: TRY004 — API 400 qaytaradi
    out = {}
    for d in range(7):
        v = raw.get(str(d), raw.get(d))
        rows = parse_ranges(", ".join(v) if isinstance(v, list) else str(v or ""))
        if rows:
            out[str(d)] = rows
    return out


def _mins(hm: str) -> int:
    h, m = hm.split(":")
    return int(h) * 60 + int(m)


def windows(u: User, day: date) -> list[tuple[datetime, datetime]]:
    """Shu kun (Toshkent) uchun ish oraliqlari, UTC. Yarim tundan o'tadigani (22:00-02:00) ertasiga davom etadi."""
    hours = (data(u).get("hours") or {}) or _legacy_hours(u)
    out = []
    for rng in hours.get(str(day.weekday()), []):
        a, b = rng.split("-")
        s, e = _mins(a), _mins(b)
        if e <= s:
            e += 24 * 60
        base = local_to_utc(day, datetime.min.time(), TZ)
        out.append((base + timedelta(minutes=s), base + timedelta(minutes=e)))
    return out


def _legacy_hours(u: User) -> dict:
    """Eski «smena» (16:00-23:00) — yangi jadval to'ldirilmaguncha Du–Sha uchun shu."""
    try:
        rows = parse_ranges(u.shift or "")
    except ValueError:
        return {}
    return {str(d): rows for d in range(6)} if rows else {}


def hours_text(hours: dict) -> str:
    """Ixcham: «Du–Sha 16:00–24:00, 04:00–10:00 · Ya dam»."""
    if not hours:
        return ""
    parts, d = [], 0
    while d < 7:
        cur = hours.get(str(d))
        e = d
        while e + 1 < 7 and hours.get(str(e + 1)) == cur:
            e += 1
        if cur:
            span = WD[d] if d == e else f"{WD[d]}–{WD[e]}"
            parts.append(f"{span} {', '.join(r.replace('-', '–') for r in cur)}")
        d = e + 1
    return " · ".join(parts)


def shift_text(hours: dict) -> str | None:
    """Eski «smena» ustuni uchun (SLA, navbatchilik shu formatni o'qiydi): kunlardagi oraliqlar birlashmasi,
    «16:00-00:00,04:00-10:00» (24:00 → 00:00, yarim tundan o'tishi mumkin)."""
    seen: list[str] = []
    for d in range(7):
        for r in hours.get(str(d), []):
            r = r.replace("-24:00", "-00:00")
            if r not in seen:
                seen.append(r)
    out = ""
    for r in seen:
        if len(out) + len(r) + 1 > 64:
            break
        out = f"{out},{r}" if out else r
    return out or None


async def free_hours(session: AsyncSession, u: User, days: int = 7, now: datetime | None = None) -> float:
    """Kelgusi kunlardagi bo'sh soatlar: ish vaqti minus darslar (sinovlar ham)."""
    now = now or utcnow()
    start = local(now, TZ).date()
    total = 0
    spans = []
    for i in range(days + 1):
        spans += windows(u, start + timedelta(days=i))
    spans = [(max(a, now), min(b, now + timedelta(days=days))) for a, b in spans]
    spans = [(a, b) for a, b in spans if b > a]
    if not spans:
        return 0.0
    rows = list(await session.scalars(select(Lesson).where(
        Lesson.teacher_id == u.id, Lesson.status.in_(("scheduled", "in_progress")),
        Lesson.starts_at >= now - timedelta(hours=3), Lesson.starts_at <= now + timedelta(days=days))))
    for a, b in spans:
        busy = 0
        for les in rows:
            ls, le = les.starts_at, les.starts_at + timedelta(minutes=les.duration_min or 60)
            busy += max(0, (min(b, le) - max(a, ls)).total_seconds())
        total += max(0, (b - a).total_seconds() - busy)
    return round(total / 3600, 1)


# ================================================================ saqlash
def _date(v) -> str | None:
    if v in (None, ""):
        return None
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except ValueError:
        raise ValueError("Sana noto'g'ri (YYYY-MM-DD)") from None


def _set(u: User, key: str, v) -> None:
    p = data(u)
    if v in (None, "", []):
        p.pop(key, None)
    else:
        p[key] = v
    u.profile = p


def apply(u: User, body: dict, *, can_docs: bool) -> list[str]:
    """Matnli maydonlarni saqlaydi (fayllar alohida). Qaytaradi: o'zgargan kalitlar."""
    from . import phones

    changed = []
    allowed = {f["key"]: f for f in fields_for(u)}
    for key, raw in body.items():
        f = allowed.get(key)
        if f is None or f["type"] in ("file", "auto") or (f["g"] == "D" and not can_docs):
            continue
        if f["type"] == "telegram":
            if u.tg_id:  # botga ulangan — o'zgartirilmaydi
                continue
            text = str(raw or "").strip()
            m = _TG_USER.match(text) if text else None
            if text and not m:
                raise ValueError("Telegram: @username ko'rinishida yozing (masalan @malika_teacher)")
            _set(u, key, f"@{m.group(1)}" if m else None)
            changed.append(key)
            continue
        if key == "full_name":
            name = re.sub(r"\s+", " ", str(raw or "")).strip()
            if len(name) < 3:
                raise ValueError("F.I.Sh. kamida 3 harf")
            u.full_name = name[:200]
        elif key == "phone":
            ph = phones.clean(str(raw or "")) if raw else None
            if raw and (not ph or len(phones.digits(ph)) < 9):
                raise ValueError("Telefon noto'g'ri")
            u.phone = ph
        elif f["type"] == "date":
            _set(u, key, _date(raw))
        elif f["type"] == "int":
            if raw in (None, ""):
                _set(u, key, None)
            else:
                try:
                    n = int(str(raw).strip())
                except ValueError:
                    raise ValueError(f"{f['label']}: raqam kiriting") from None
                if not 0 <= n <= 60:
                    raise ValueError(f"{f['label']}: 0–60")
                _set(u, key, n)
        elif f["type"] == "select":
            if raw not in (None, "") and raw not in f["options"]:
                raise ValueError(f"{f['label']}: variantdan tanlang")
            _set(u, key, raw or None)
        elif f["type"] == "multi":
            vals = [c for c in (raw or []) if c in f["codes"]]
            _set(u, key, vals)
        elif f["type"] == "hours":
            hours = clean_hours(raw or {})
            _set(u, key, hours)
            u.shift = shift_text(hours)
        else:
            text = str(raw or "").strip()
            if key == "jshshir" and text and not re.fullmatch(r"\d{14}", text):
                raise ValueError("JShShIR 14 ta raqamdan iborat bo'lishi kerak")
            if key == "passport" and text:
                text = re.sub(r"\s+", "", text).upper()
            _set(u, key, text[:2000] if f["type"] == "textarea" else text[:300])
        changed.append(key)
    return changed


def file_dir(materials_dir: str, u: User) -> Path:
    return Path(materials_dir) / "profile" / str(u.id)


def save_file(materials_dir: str, u: User, key: str, data_: bytes, name: str, mime: str) -> None:
    f = BY_KEY.get(key)
    if f is None or f["type"] != "file":
        raise ValueError("Maydon noto'g'ri")
    ext = FILE_TYPES.get(mime)
    if ext is None or (f.get("accept") == "image" and not mime.startswith("image/")):
        raise ValueError("Faqat rasm (JPG/PNG)" + ("" if f.get("accept") == "image" else " yoki PDF"))
    if not data_ or len(data_) > MAX_FILE:
        raise ValueError("Fayl 10 MB gacha bo'lsin")
    d = file_dir(materials_dir, u)
    d.mkdir(parents=True, exist_ok=True)
    old = data(u).get(key)
    fname = f"{key}-{secrets.token_hex(6)}.{ext}"
    (d / fname).write_bytes(data_)
    if old and old.get("file"):
        (d / Path(old["file"]).name).unlink(missing_ok=True)
    _set(u, key, {"file": fname, "name": (name or fname)[:120], "mime": mime, "at": utcnow().isoformat(timespec="seconds")})


def file_path(materials_dir: str, u: User, key: str) -> Path | None:
    v = data(u).get(key)
    if not v or not v.get("file"):
        return None
    p = file_dir(materials_dir, u) / Path(v["file"]).name
    return p if p.is_file() else None


def to_json(u: User, *, can_docs: bool) -> dict:
    out = []
    for f in fields_for(u):
        if f["g"] == "D" and not can_docs:
            continue
        v = value(u, f["key"])
        if f["type"] == "file":
            v = {"name": v.get("name"), "mime": v.get("mime")} if v else None
        out.append({**{k: f[k] for k in ("key", "label", "type") if k in f}, "group": f["g"],
                    "options": f.get("options"), "codes": f.get("codes"), "hint": f.get("hint"),
                    "value": v, "filled": _filled(u, f), "req": f["key"] in REQUIRED,
                    "linked": bool(u.tg_id) if f["key"] == "telegram" else None})
    return {"fields": out, "required_keys": [f["key"] for f in required_fields(u)],
            "groups": {g: GROUPS[g] for g in groups_for(u) if g != "D" or can_docs},
            **summary(u), "hours_text": hours_text(data(u).get("hours") or {})}
