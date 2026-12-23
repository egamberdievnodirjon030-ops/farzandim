"""Lidlar jadvali: targetolog bergan Google Sheets (yoki CSV) havolasidan Instagram/Facebook anketalarini olish.

- Havola: Google Sheets («Havolaga ega har kim ko'ra oladi») yoki istalgan CSV manzil. Google Docs (matn) emas.
- Google Sheets havolasida varaq (gid) ko'rsatilmagan bo'lsa — jadvalning **hamma varaqlari** o'qiladi (Meta lid
  formalari, sayt «Landing» formasi …). Keyin qo'shilgan yangi varaq ham o'zi topiladi: undagi oxirgi
  ``NEW_TAB_DAYS`` kunlik anketalar lid bo'ladi, eskilari faqat statistikaga.
- Varaq sarlavhasida vaqt zonasi bo'lsa («Time (CT)») — vaqt o'sha zonada o'qiladi. «Course» ustuni (yoki sahifa
  havolasidagi ``?course=``, anketa javoblari) bo'yicha lidga kurs biriktiriladi.
- Ustunlar o'zi aniqlanadi (ism, telefon, sana, kampaniya, reklama to'plami, reklama, forma, platforma);
  noto'g'ri topilsa panelda qo'lda tanlanadi.
- Har 5 daqiqada yangi qatorlar o'qiladi: yangi raqam → yangi lid (sotuv menejerlariga vazifa va xabar),
  bazada bor raqam → «takroriy» (yangi lid yaratilmaydi), telefonsiz qator → lid yaratilmaydi, statistikada ko'rinadi.
- Birinchi ulashda jadvaldagi eski qatorlar faqat statistikaga yoziladi (sotuvchilarga yuzlab eski lid tushmasin),
  «eski qatorlarni ham lid qilish» belgilansa — ular ham lid bo'ladi.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import ipaddress
import logging
import re
import socket
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import aiohttp
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import UTC, local, tz_for_state, utcnow
from ..models import (
    AdSpend,
    AuditLog,
    ContactAttempt,
    Course,
    LeadFeed,
    LeadRow,
    Lesson,
    Payment,
    Role,
    StudentStatus,
    User,
)
from ..textutil import esc
from . import phones
from .core import Ctx, audit, notify, users_with_role

log = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
MAX_XLSX = 15 * 1024 * 1024  # butun jadval (hamma varaqlar) bitta faylda
NEW_TAB_DAYS = 14  # keyin qo'shilgan varaqdagi shuncha kunlik anketalar lid bo'ladi
FIELDS = ("name", "phone", "date", "campaign", "adset", "ad", "form", "platform", "state", "email", "course", "id")
LABELS = {"name": "Ism", "phone": "Telefon", "date": "Sana", "campaign": "Kampaniya", "adset": "Reklama to'plami",
          "ad": "Reklama", "form": "Forma", "platform": "Platforma", "state": "Shtat", "email": "Email", "course": "Kurs",
          "id": "Lid ID"}
# ustun nomlari (kichik harf, faqat harf va raqam) — Meta eksporti, Google Forms, Zapier/Make va o'zbekcha/ruscha
SYNONYMS = {
    "name": {"fullname", "name", "ism", "ismi", "ismfamiliya", "ismingiz", "fio", "fish", "toliqism", "fullnamefield",
             "фио", "имя", "имяифамилия", "полноеимя", "клиент"},
    "phone": {"phonenumber", "phone", "telefon", "telefonraqam", "telefonraqami", "telefonraqamingiz", "raqam", "tel",
              "mobile", "mobilephone", "whatsapp", "contactnumber", "номертелефона", "телефон", "номер"},
    "date": {"createdtime", "createdat", "created", "date", "sana", "timestamp", "vaqt", "time", "submittedat",
             "submitted", "submissiondate", "отметкавремени", "дата", "датасоздания"},
    "campaign": {"campaignname", "campaign", "kampaniya", "кампания", "названиекампании", "utmcampaign"},
    "adset": {"adsetname", "adset", "adsetid0", "groupname", "reklamatoplami", "группаобъявлений"},
    "ad": {"adname", "ad", "creative", "reklama", "объявление", "utmcontent"},
    "form": {"formname", "form", "forma", "anketa", "форма", "названиеформы"},
    "platform": {"platform", "platforma", "платформа", "source", "utmsource", "manba"},
    "state": {"state", "shtat", "штат", "yourstate", "qaysishtat"},
    "email": {"email", "emailaddress", "pochta", "почта", "электроннаяпочта"},
    "course": {"course", "coursename", "kurs", "kursnomi", "qaysikurs", "курс", "program", "programma"},
    "id": {"id", "leadid", "lead", "eventid", "submissionid", "заявка"},
}
# javoblar ro'yxatiga qo'shilmaydigan texnik ustunlar
TECH = re.compile(r"(^|_)(ad|adset|campaign|form|page)_?id$|^is_?organic$|^lead_?status$|^inbox_?url$"
                  r"|^(page|landing|page_?url|landing_?url|url|referr?er|fbclid|gclid|medium|utm_?medium)$", re.IGNORECASE)
PLATFORMS = {"ig": "Instagram", "instagram": "Instagram", "fb": "Facebook", "facebook": "Facebook",
             "msg": "Messenger", "messenger": "Messenger", "wa": "WhatsApp", "an": "Audience Network", "meta": "Meta"}
# sarlavhadagi vaqt zonasi: «Time (CT)», «Sana (Toshkent)»
TZ_HINTS = {"ct": "America/Chicago", "cst": "America/Chicago", "cdt": "America/Chicago",
            "et": "America/New_York", "est": "America/New_York", "edt": "America/New_York",
            "mt": "America/Denver", "mst": "America/Denver", "mdt": "America/Denver",
            "pt": "America/Los_Angeles", "pst": "America/Los_Angeles", "pdt": "America/Los_Angeles",
            "utc": "UTC", "gmt": "UTC", "uzt": "Asia/Tashkent", "toshkent": "Asia/Tashkent", "tashkent": "Asia/Tashkent"}
# matndagi so'z → kurs kodi (Course.code)
COURSE_KEYS = (("truck", "truck"), ("citizen", "citizenship"), ("nurs", "nursing"), ("sprint", "speaking"),
               ("speaking", "speaking"), ("general", "general"))


# ================================================================ havola
def csv_url(url: str) -> str:
    """Foydalanuvchi bergan havola → to'g'ridan-to'g'ri CSV manzil. Noto'g'ri bo'lsa ValueError (tushunarli matn bilan)."""
    url = (url or "").strip()
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        raise ValueError("Havola https:// bilan boshlanishi kerak")
    host = u.netloc.lower()
    if host.endswith("docs.google.com"):
        if "/document/" in u.path:
            raise ValueError("Bu Google Docs (matn hujjati). Lidlar uchun Google Sheets (jadval) havolasini bering — "
                             "targetolog Instagram anketalarini Sheets'ga yozadi.")
        if "/spreadsheets/" not in u.path:
            raise ValueError("Google Sheets havolasi emas")
        gid = (parse_qs(u.query).get("gid") or parse_qs(u.fragment).get("gid") or [None])[0]
        m = re.search(r"/spreadsheets/d/e/([\w-]+)", u.path)
        if m:  # «Internetda chop etish» havolasi
            return f"https://docs.google.com/spreadsheets/d/e/{m.group(1)}/pub?output=csv" + (f"&gid={gid}" if gid else "")
        m = re.search(r"/spreadsheets/d/([\w-]+)", u.path)
        if not m:
            raise ValueError("Google Sheets havolasidan jadval ID si topilmadi")
        return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv" + (f"&gid={gid}" if gid else "")
    if host.endswith("drive.google.com"):
        m = re.search(r"/file/d/([\w-]+)", u.path) or re.search(r"[?&]id=([\w-]+)", "?" + u.query)
        if m:
            return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    return url


async def _public_host(host: str) -> None:
    """Server ichki manzillariga (localhost, 10.x, 192.168.x ...) so'rov yuborilmasin."""
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise ValueError(f"Manzil topilmadi: {host}") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("Bu manzilga ruxsat yo'q (ichki tarmoq)")


def xlsx_url(url: str) -> str | None:
    """Google Sheets havolasida varaq (gid) tanlanmagan bo'lsa — butun jadval (hamma varaqlar) XLSX sifatida.

    Varaq ko'rsatilgan (``#gid=…``) yoki Google bo'lmagan havola — None (o'sha bitta varaq CSV sifatida o'qiladi)."""
    target = csv_url(url)
    u = urlparse(target)
    if not (u.netloc or "").lower().endswith("docs.google.com") or "gid=" in u.query:
        return None
    if target.endswith("/pub?output=csv"):
        return target[: -len("csv")] + "xlsx"
    if target.endswith("/export?format=csv"):
        return target[: -len("csv")] + "xlsx"
    return None


async def _download(target: str, limit: int) -> bytes:
    await _public_host(urlparse(target).hostname or "")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45)) as http:
        async with http.get(target, headers={"User-Agent": "LisanBot/1.0 (lead sheet sync)"}) as r:
            await _public_host(r.url.host or "")
            if r.status in (401, 403, 404):
                raise ValueError(_closed_msg(target) if r.status != 404 else "Jadval topilmadi (havola eskirgan yoki o'chirilgan)")
            if r.status >= 400:
                raise ValueError(f"Jadval ochilmadi: HTTP {r.status}")
            buf = bytearray()  # content.read(n) faqat kelgan bo'lakni qaytaradi — oxirigacha o'qiymiz
            async for chunk in r.content.iter_chunked(256 * 1024):
                buf += chunk
                if len(buf) > limit:
                    raise ValueError(f"Jadval juda katta ({limit // 1024 // 1024} MB dan ortiq)")
    data = bytes(buf)
    head = data[:600].lstrip().lower()
    if head.startswith((b"<!doctype html", b"<html")):
        raise ValueError(_closed_msg(target))
    return data


async def fetch(url: str) -> bytes:
    """CSV ni yuklab oladi (5 MB gacha). Jadval yopiq bo'lsa (Google kirish sahifasi) — tushunarli xato."""
    return await _download(csv_url(url), MAX_BYTES)


async def fetch_book(url: str) -> bytes:
    """Jadval: imkon bo'lsa butun kitob (XLSX, hamma varaqlar), bo'lmasa — bitta varaq (CSV)."""
    x = xlsx_url(url)
    if x:
        try:
            data = await _download(x, MAX_XLSX)
            if data[:4] == b"PK\x03\x04" and zipfile.is_zipfile(io.BytesIO(data)):  # to'liq fayl
                return data
            log.info("lead sheet xlsx export is not a complete file (%s bytes), falling back to csv", len(data))
        except (ValueError, aiohttp.ClientError, TimeoutError) as e:
            log.info("lead sheet xlsx export failed, falling back to csv: %s", e)
    return await fetch(url)


def _closed_msg(url: str) -> str:
    if "google.com" in url:
        return ("Jadval yopiq. Google Sheets'da: «Ulashish» → «Havolaga ega har kim» → «Ko'ruvchi» qiling "
                "(yoki «Fayl → Ulashish → Internetda chop etish → CSV»).")
    return "Jadvalga kirib bo'lmadi (ruxsat yo'q)"


# ================================================================ CSV o'qish
def decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):  # Meta «Leads Center» eksporti — UTF-16, tab bilan
        return data.decode("utf-16")
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def parse_csv(data: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text = decode(data)
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    return _table(list(reader))


def _cell(v) -> str:
    """XLSX katakchasi → CSV dagidek matn. Sana-vaqt — ISO (zona sarlavhadan yoki kompaniya zonasidan olinadi)."""
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if hasattr(v, "isoformat") and not isinstance(v, str):  # date / time
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v).strip()


def _table(rows: list[list[str]]) -> tuple[list[str], list[dict[str, str]]]:
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return [], []
    headers, seen = [], defaultdict(int)
    for i, h in enumerate(rows[0]):
        h = h.strip() or f"Ustun {i + 1}"
        seen[h] += 1
        headers.append(h if seen[h] == 1 else f"{h} ({seen[h]})")
    while headers and headers[-1].startswith("Ustun ") and not any(len(r) >= len(headers) and r[len(headers) - 1].strip()
                                                                   for r in rows[1:]):
        headers.pop()  # o'ngdagi bo'sh ustunlar
    out = [{h: (r[i].strip() if i < len(r) else "") for i, h in enumerate(headers)} for r in rows[1:]]
    return headers, out


def parse_xlsx(data: bytes) -> list[tuple[str, list[str], list[dict[str, str]]]]:
    """Butun jadval: har varaq uchun (nomi, ustunlar, qatorlar). Bo'sh varaqlar tashlab ketiladi."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out = []
    try:
        for ws in wb.worksheets:
            if getattr(ws, "sheet_state", "visible") != "visible":
                continue
            raw = [[_cell(v) for v in row] for row in ws.iter_rows(values_only=True)]
            headers, rows = _table(raw)
            if headers:
                out.append((ws.title, headers, rows))
    finally:
        wb.close()
    return out


def parse_book(data: bytes) -> list[tuple[str | None, list[str], list[dict[str, str]]]]:
    """XLSX (hamma varaqlar) yoki CSV (bitta varaq, nomi None)."""
    if data[:4] == b"PK\x03\x04":
        try:
            return parse_xlsx(data)
        except Exception as e:  # buzilgan fayl: tushunarli xato
            raise ValueError("Jadval faylini o'qib bo'lmadi (XLSX)") from e
    headers, rows = parse_csv(data)
    return [(None, headers, rows)] if headers else []


def header_tz(header: str | None, default: str) -> str:
    """«Time (CT)» → America/Chicago. Zona yozilmagan bo'lsa — kompaniya zonasi."""
    for m in re.finditer(r"\(([^)]{2,12})\)|\b(UTC|GMT|CT|ET|PT|MT|CST|EST|PST|MST)\b", header or ""):
        key = (m.group(1) or m.group(2) or "").strip().lower()
        if key in TZ_HINTS:
            return TZ_HINTS[key]
    return default


def course_code(text: str | None, courses: list[Course]) -> str | None:
    """Matndan kurs kodi: aniq nomi/kodi yoki kalit so'z (truck, citizenship, nursing …). Bir nechta bo'lsa — None."""
    t = (text or "").strip().casefold()
    if not t:
        return None
    for c in courses:
        if t in (c.code.casefold(), c.name.casefold()):
            return c.code
    found = {code for key, code in COURSE_KEYS if key in t}
    if len(found) > 1 and "general" in found:
        found.discard("general")
    return found.pop() if len(found) == 1 else None


def _url_params(row: dict[str, str]) -> dict[str, str]:
    """Sahifa havolasidagi utm_* va course= (sayt formasi «Page» ustuni)."""
    for v in row.values():
        if v.startswith(("http://", "https://")) and ("utm_" in v or "course=" in v):
            q = parse_qs(urlparse(v).query)
            return {k: vs[0] for k, vs in q.items() if vs and vs[0]}
    return {}


def guess_course(row: dict[str, str], m: dict[str, str], answers: dict[str, str], form: str | None,
                 extra: tuple[str | None, ...], courses: list[Course], params: dict[str, str]) -> str | None:
    """Kurs: «Course» ustuni → havoladagi ?course= → anketa javoblari → forma/varaq nomi → reklama nomlari."""
    tries: list[list[str | None]] = [[row.get(m["course"], "")] if "course" in m else [], [params.get("course")],
                                     list(answers.values()), [form], list(extra)]
    for group in tries:
        codes = {c for c in (course_code(x, courses) for x in group) if c}
        if len(codes) == 1:
            return codes.pop()
    return None


def _norm(h: str) -> str:
    return re.sub(r"[^\w]", "", h.lower().replace("ʻ", "").replace("'", "").replace("’", "")).replace("_", "")


def detect(headers: list[str]) -> dict[str, str]:
    """Ustunlarni o'zi aniqlaydi: avval aniq nomlar, keyin nom ichida kalit so'z (ad_name ↛ ism)."""
    found: dict[str, str] = {}
    used: set[str] = set()
    for f in FIELDS:
        for h in headers:
            if h not in used and _norm(h) in SYNONYMS[f]:
                found[f], _ = h, used.add(h)
                break
    fuzzy = [("phone", ("phone", "telefon", "телефон", "номер", "raqam")),
             ("name", ("name", "ism", "имя", "фио")),
             ("date", ("time", "date", "sana", "vaqt", "дата", "время")),
             ("campaign", ("campaign", "kampan", "кампан")), ("form", ("form", "anketa", "форм"))]
    for f, keys in fuzzy:
        if f in found:
            continue
        for h in headers:
            n = _norm(h)
            if h in used or (f == "name" and any(x in n for x in ("campaign", "adset", "adname", "formname", "user", "page"))):
                continue
            if any(k in n for k in keys):
                found[f], _ = h, used.add(h)
                break
    return found


def effective_mapping(feed: LeadFeed, headers: list[str]) -> dict[str, str]:
    m = detect(headers)
    for f, h in (feed.mapping or {}).items():
        if f in FIELDS:
            if h and h in headers:
                m[f] = h
            elif not h:
                m.pop(f, None)  # qo'lda «yo'q» tanlangan
    return m


def parse_date(raw: str, tz: str) -> datetime | None:
    s = (raw or "").strip()
    if not s:
        return None
    iso = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", s.replace("Z", "+00:00"))
    try:
        d = datetime.fromisoformat(iso)
        return d.astimezone(UTC).replace(tzinfo=None) if d.tzinfo else _from_local(d, tz)
    except ValueError:
        pass
    m = re.match(r"^(\d{1,2})[./](\d{1,2})[./](\d{4})(?:[ ,T]+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp]\.?[Mm]\.?)?)?", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        day, mon = (a, b) if ("." in s[:6] or a > 12) else (b, a)  # 01.12.2026 — kun.oy; 12/1/2026 — oy/kun (AQSh)
        hh = int(m.group(4) or 0)
        ampm = (m.group(7) or "").lower()[:1]
        if ampm == "p" and hh < 12:  # 4:55:55 PM → 16:55
            hh += 12
        elif ampm == "a" and hh == 12:  # 12:39 AM → 00:39
            hh = 0
        try:
            d = datetime(y, mon, day, hh, int(m.group(5) or 0), int(m.group(6) or 0))
        except ValueError:
            return None
        return _from_local(d, tz)
    return None


def _from_local(d: datetime, tz: str) -> datetime:
    from zoneinfo import ZoneInfo

    return d.replace(tzinfo=ZoneInfo(tz)).astimezone(UTC).replace(tzinfo=None)


def row_key(row: dict[str, str], m: dict[str, str]) -> str:
    """Qator kaliti: Meta lid ID si bo'lsa — u; bo'lmasa telefon + sana (ism tuzatilsa ham qator takrorlanmaydi)."""
    if m.get("id") and row.get(m["id"]):
        base = "id:" + row[m["id"]].strip()
    else:
        ph = phones.digits(row.get(m.get("phone", ""), ""))
        dt = row.get(m.get("date", ""), "").strip()
        base = f"p:{ph}|d:{dt}" if ph or dt else "r:" + "|".join(f"{k}={v}" for k, v in sorted(row.items()))
    return hashlib.sha1(base.encode()).hexdigest()


def _cut(v: str | None, n: int) -> str | None:
    v = (v or "").strip()
    return v[:n] or None


# ================================================================ sinxronlash
async def sync(session: AsyncSession, ctx: Ctx, feed: LeadFeed, now: datetime | None = None,
               data: bytes | None = None) -> dict:
    """Jadvalni (hamma varaqlarini) o'qib, yangi qatorlarni yozadi. ``data`` — sinov uchun (tarmoqsiz): CSV yoki XLSX."""
    now = now or utcnow()
    feed.last_sync_at = now
    try:
        raw = data if data is not None else await fetch_book(feed.url)
        book = parse_book(raw)
    except (TimeoutError, ValueError, aiohttp.ClientError, UnicodeError) as e:
        msg = str(e) or e.__class__.__name__
        if isinstance(e, (aiohttp.ClientError, asyncio.TimeoutError)):
            msg = "Jadvalga ulanib bo'lmadi (internet yoki havola)"
        first_fail = feed.last_error is None
        feed.last_error = msg[:300]
        if first_fail and feed.last_ok_at is not None:  # ishlab turgan jadval to'xtadi — bir marta xabar
            for u in await users_with_role(session, Role.OWNER, Role.FINANCE, Role.MARKETING):
                await notify(session, u, f"Lidlar jadvali o'qilmayapti: <b>{esc(feed.title)}</b>\n{esc(msg)}",
                             dedup=f"feedfail:{feed.id}:{now:%Y%m%d}")
        return {"ok": False, "error": feed.last_error}
    usable = [(t, h, r, effective_mapping(feed, h)) for t, h, r in book]
    usable = [x for x in usable if "phone" in x[3] or "name" in x[3]]
    if not usable:
        feed.columns = list(dict.fromkeys(h for _, hs, _ in book for h in hs))
        feed.last_error = "Jadvalda ism yoki telefon ustuni topilmadi — ustunlarni qo'lda tanlang"
        return {"ok": False, "error": feed.last_error}
    known = {t.get("title"): t for t in (feed.tabs or []) if isinstance(t, dict)}
    first_feed = feed.last_ok_at is None
    history_all = first_feed and not feed.import_existing
    cutoff = now - timedelta(days=NEW_TAB_DAYS)
    seen = set(await session.scalars(select(LeadRow.key).where(LeadRow.feed_id == feed.id)))
    index = await phones.student_index(session)
    courses = list(await session.scalars(select(Course)))
    by_code = {c.code: c for c in courses}
    stats = {"new": 0, "duplicate": 0, "history": 0, "no_phone": 0}
    created: list[User] = []
    lost_back: list[User] = []
    tabs_info: list[dict] = []
    total = 0
    for title, headers, rows, m in usable:
        total += len(rows)
        # keyin qo'shilgan varaq: eski anketalari faqat statistikaga (sotuvchilarga yuzlab eski lid tushmasin)
        new_tab = title is not None and not first_feed and title not in known
        tz = header_tz(m.get("date"), ctx.tz)
        made = 0
        for row in rows:
            key = row_key(row, m)
            if key in seen:
                continue
            seen.add(key)

            def get(f: str, row: dict[str, str] = row, m: dict[str, str] = m) -> str:
                return row.get(m[f], "") if f in m else ""

            name = _cut(get("name"), 200)
            phone = phones.clean(get("phone"))
            if not name and not phone:
                continue  # bo'sh qator
            params = _url_params(row)
            platform_raw = get("platform").strip().lower()
            answers = {h: v for h, v in row.items() if v and h not in m.values() and not TECH.search(h)
                       and not v.startswith(("http://", "https://"))}
            form = _cut(get("form"), 200) or _cut(title, 200)
            campaign = _cut(get("campaign") or params.get("utm_campaign"), 200)
            adset = _cut(get("adset") or params.get("utm_term"), 200)
            ad = _cut(get("ad") or params.get("utm_content"), 200)
            lr = LeadRow(feed_id=feed.id, key=key, name=name, phone=phone, submitted_at=parse_date(get("date"), tz),
                         campaign=campaign, adset=adset, ad=ad, form=form,
                         platform=_cut(PLATFORMS.get(platform_raw, get("platform")), 20),
                         answers=answers or None, created_at=now)
            code = guess_course(row, m, answers, form, (adset, ad, campaign), courses, params)
            course = by_code.get(code) if code else None
            t = phones.tail(phone)
            match = index.get(t) if t else None
            if history_all or (new_tab and (lr.submitted_at is None or lr.submitted_at < cutoff)):
                lr.state, lr.student_id = "history", match
            elif not phone:
                lr.state = "no_phone"
            elif match:
                lr.state, lr.student_id = "duplicate", match
                st = await session.get(User, match)
                if st is not None and course is not None and st.course_id is None \
                        and st.status in StudentStatus.PIPELINE + (StudentStatus.LOST,):
                    st.course_id = course.id
                if st is not None and st.status == StudentStatus.LOST:
                    lost_back.append(st)
            else:
                state_code = get("state").strip().upper()
                st = User(role=Role.STUDENT, full_name=name or "Anketa", phone=phone, status=StudentStatus.LEAD,
                          source=feed.source[:40], created_at=now, course_id=course.id if course else None,
                          state=state_code if len(state_code) == 2 else None,
                          tz=tz_for_state(state_code) if len(state_code) == 2 else ctx.tz)
                session.add(st)
                await session.flush()
                index[t] = st.id
                lr.state, lr.student_id = "new", st.id
                created.append(st)
                made += 1
            stats[lr.state] += 1
            session.add(lr)
        if title is not None:
            first = (known.get(title) or {}).get("first_seen") or _iso(now)
            tabs_info.append({"title": title, "rows": len(rows), "first_seen": first, "ok": True,
                              "columns": headers[:60], "new": made})
    for title, headers, rows in book:  # ism/telefon ustuni yo'q varaq (masalan, hisobot) — ro'yxatda ko'rinsin
        if title is not None and not any(title == x[0] for x in usable):
            tabs_info.append({"title": title, "rows": len(rows), "first_seen": (known.get(title) or {}).get("first_seen")
                              or _iso(now), "ok": False, "columns": headers[:60], "new": 0})
    feed.tabs = tabs_info or None
    feed.columns = list(dict.fromkeys(h for _, hs, _, _ in usable for h in hs))
    feed.rows_total = total
    feed.last_ok_at, feed.last_error = now, None
    await session.flush()
    await _announce(session, ctx, feed, created, lost_back, now)
    return {"ok": True, **stats, "rows": total, "tabs": len(usable)}


async def _announce(session: AsyncSession, ctx: Ctx, feed: LeadFeed, created: list[User], lost_back: list[User],
                    now: datetime) -> None:
    from .tasks import create_task

    for st in created:
        await create_task(session, ctx, title=f"Yangi lid ({feed.source}): {st.full_name}", body=f"Telefon: {st.phone}",
                          group="B", kind="new_lead", assignee_role=Role.SALES, student_id=st.id,
                          ref=f"lead:{st.id}:new", dedup_key=f"feedlead:{st.id}", notify_now=False, now=now)
    for st in lost_back:
        who = await session.get(User, st.sales_id) if st.sales_id else None
        await create_task(session, ctx, title=f"Yana anketa to'ldirdi: {st.full_name}",
                          body=f"Avval «yo'qotilgan» deb yopilgan edi ({feed.source}). Qayta gaplashing.",
                          group="B", kind="lead_back", assignee=who, assignee_role=None if who else Role.SALES,
                          student_id=st.id, dedup_key=f"leadback:{st.id}:{now:%Y%m%d}", now=now)
    if created:
        names = ", ".join(esc(s.full_name) for s in created[:5]) + (f" va yana {len(created) - 5} ta" if len(created) > 5 else "")
        text = (f"<b>{len(created)} ta yangi lid</b> — {esc(feed.source)} ({esc(feed.title)})\n{names}\n"
                f"Ilova → Lidlar: «Olish» bosing va 30 daqiqada qo'ng'iroq qiling.")
        for u in await users_with_role(session, Role.SALES):
            await notify(session, u, text, dedup=f"feednew:{feed.id}:{now:%Y%m%d%H%M}")
    await audit(session, None, "leadfeed.sync", "lead_feed", feed.id, {"new": len(created)})


async def sync_all(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> int:
    n = 0
    for feed in list(await session.scalars(select(LeadFeed).where(LeadFeed.enabled.is_(True)))):
        res = await sync(session, ctx, feed, now)
        n += res.get("new", 0)
    return n


# ================================================================ panel: manbalar
def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


async def feed_json(session: AsyncSession, f: LeadFeed) -> dict:
    counts = dict((await session.execute(select(LeadRow.state, func.count(LeadRow.id))
                                         .where(LeadRow.feed_id == f.id).group_by(LeadRow.state))).all())
    last = await session.scalar(select(func.max(LeadRow.created_at)).where(LeadRow.feed_id == f.id,
                                                                           LeadRow.state == "new"))
    headers = f.columns or []
    tabs = [{k: t.get(k) for k in ("title", "rows", "first_seen", "ok", "new")} for t in (f.tabs or [])
            if isinstance(t, dict)]
    return {"id": f.id, "title": f.title, "url": f.url, "source": f.source, "enabled": f.enabled,
            "import_existing": f.import_existing, "columns": headers, "mapping": _book_mapping(f, f.tabs, headers),
            "manual": f.mapping or {}, "rows": f.rows_total, "counts": counts, "last_new_at": _iso(last),
            "last_sync_at": _iso(f.last_sync_at), "last_ok_at": _iso(f.last_ok_at), "error": f.last_error,
            "tabs": tabs, "all_tabs": bool(xlsx_url(f.url))}


def _book_mapping(feed: LeadFeed | None, tabs: list | None, headers: list[str]) -> dict[str, str]:
    """Panel uchun bitta moslashuv: har maydon uchun birinchi topilgan varaqdagi ustun."""
    out: dict[str, str] = {}
    for t in tabs or []:
        cols = t.get("columns") if isinstance(t, dict) else None
        if cols and t.get("ok", True):
            for k, v in (effective_mapping(feed, cols) if feed else detect(cols)).items():
                out.setdefault(k, v)
    if not out:
        out = effective_mapping(feed, headers) if feed else detect(headers)
    return out


async def preview(url: str, data: bytes | None = None) -> dict:
    """Ulashdan oldin: havola ochiladimi, qaysi varaq va ustunlar topildi, oxirgi anketalar."""
    raw = data if data is not None else await fetch_book(url)
    book = parse_book(raw)
    if not book:
        raise ValueError("Jadval bo'sh")
    tabs, columns, sample, total = [], [], [], 0
    for title, headers, rows in book:
        m = detect(headers)
        ok = "phone" in m or "name" in m
        tabs.append({"title": title, "rows": len(rows), "ok": ok, "columns": headers,
                     "missing": [f for f in ("name", "phone", "date") if f not in m]})
        if ok:
            total += len(rows)
            columns += [h for h in headers if h not in columns]
            sample += [{**{f: r.get(h, "") for f, h in m.items()}, "tab": title or ""} for r in rows[-3:]][::-1]
    mapping = _book_mapping(None, [t for t in tabs if t["ok"]], columns)
    return {"csv_url": csv_url(url), "columns": columns, "mapping": mapping, "rows": total, "sample": sample[:8],
            "labels": LABELS, "missing": [f for f in ("name", "phone", "date") if f not in mapping],
            "tabs": [{k: t[k] for k in ("title", "rows", "ok", "missing")} for t in tabs if t["title"] is not None]}


async def feed_save(session: AsyncSession, ctx: Ctx, actor: User, body: dict, feed: LeadFeed | None = None) -> LeadFeed:
    title = str(body.get("title") or "").strip()[:120]
    source = str(body.get("source") or "Instagram").strip()[:40] or "Instagram"
    url = str(body.get("url") or (feed.url if feed else "")).strip()[:1000]
    csv_url(url)  # tekshiruv
    if feed is None:
        feed = LeadFeed(title=title or f"{source} anketalari", url=url, source=source, created_by_id=actor.id,
                        import_existing=bool(body.get("import_existing")))
        session.add(feed)
    else:
        if url != feed.url:
            feed.url, feed.last_error = url, None
        feed.title, feed.source = title or feed.title, source
    if "enabled" in body:
        feed.enabled = bool(body["enabled"])
    if isinstance(body.get("mapping"), dict):
        feed.mapping = {f: (str(h)[:200] if h else "") for f, h in body["mapping"].items() if f in FIELDS}
    await session.flush()
    await audit(session, actor, "leadfeed.save", "lead_feed", feed.id, {"title": feed.title})
    return feed


async def feed_delete(session: AsyncSession, actor: User, feed: LeadFeed) -> None:
    """Havola o'chiriladi; yaratilgan lidlar qoladi, statistika qatorlari ham (manba nomi bilan)."""
    feed.enabled = False
    feed.title = feed.title if feed.title.startswith("[o'chirilgan] ") else "[o'chirilgan] " + feed.title[:100]
    await audit(session, actor, "leadfeed.delete", "lead_feed", feed.id, {})


async def lead_origin(session: AsyncSession, student_id: int) -> list[dict]:
    """Lid kartasi uchun: qaysi anketadan, qaysi reklamadan kelgan va anketadagi javoblar."""
    from . import adbot

    rows = await session.execute(select(LeadRow, LeadFeed.source).join(LeadFeed, LeadFeed.id == LeadRow.feed_id)
                                 .where(LeadRow.student_id == student_id).order_by(LeadRow.id.desc()).limit(10))
    out = [{"source": src, "campaign": r.campaign, "adset": r.adset, "ad": r.ad, "form": r.form, "platform": r.platform,
            "at": _iso(r.submitted_at or r.created_at), "state": r.state, "answers": r.answers or {}}
           for r, src in rows]
    out += await adbot.origin(session, student_id)  # reklama → Telegram bot anketasi
    return sorted(out, key=lambda x: x["at"] or "", reverse=True)


# ================================================================ statistika
PERIODS = {"7d": 7, "30d": 30, "90d": 90}


def period_range(period: str, tz: str, now: datetime | None = None) -> tuple[datetime, datetime, str]:
    """'7d' | '30d' | '90d' | 'YYYY-MM' → (boshi, oxiri UTC, nomi)."""
    from .reports import period_bounds

    now = now or utcnow()
    if period in PERIODS:
        today = local(now, tz).date()
        start_local = datetime.combine(today - timedelta(days=PERIODS[period] - 1), datetime.min.time())
        return _from_local(start_local, tz), now + timedelta(seconds=1), f"oxirgi {PERIODS[period]} kun"
    if re.fullmatch(r"\d{4}-\d{2}", period or ""):
        start, end = period_bounds(period, tz)
        return start, end, period
    raise ValueError("Davr noto'g'ri")


VIA_BOT, VIA_SELF, VIA_MANUAL = "Telegram bot (reklama havolasi)", "Botga o'zi yozildi", "Qo'lda qo'shilgan"


def _feed_name(f: LeadFeed | None) -> str:
    """Kanal nomi: «Jadval: <nomi>» (o'chirilgan jadval ham o'z nomi bilan)."""
    return "Jadval: " + (f.title.removeprefix("[o'chirilgan] ") if f else "o'chirilgan")


def _sheet_id(url: str) -> str:
    """Bitta jadvalning turli havolalari (…/edit, …/edit#gid=0) bir xil bo'lsin."""
    try:
        return csv_url(url).removesuffix("&gid=0")
    except ValueError:
        return url


def one_per_person(evs: list[dict]) -> list[dict]:
    """Bir odam — bitta lid. Bir davrda bir kishidan bir nechta yozuv kelsa (anketani qayta to'ldirgan, menejer qo'lda
    qo'shgan va u jadvalda ham bor, bitta jadval ikki marta ulangan...) — bitta lid sanaladi, qolganlari «takror» (rep).
    Lidning kanali, manbasi va kampaniyasi — reklamadan kelgan yozuvdan (jadval yoki bot), bo'lmasa eng birinchisidan."""
    out: list[dict] = []
    by_who: dict[object, list[dict]] = defaultdict(list)
    for e in evs:
        who = e["sid"] or e.get("tel")
        if who:
            by_who[who].append(e)
        else:
            out.append({**e, "rep": 0})
    for g in by_who.values():
        best = min(g, key=lambda e: (e["bad"], not e.get("attr"), e["at"]))
        out.append({**best, "rep": len(g) - 1, "dup": all(x["dup"] for x in g)})
    return sorted(out, key=lambda e: e["at"])


def _median(xs: list[float]) -> float | None:
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


async def stats(session: AsyncSession, ctx: Ctx, period: str = "30d", source: str | None = None,
                now: datetime | None = None, *, campaign: str | None = None, via: str | None = None,
                manager: int | None = None) -> dict:
    """Marketing paneli: lidlar dinamikasi, manba/kampaniya kesimi, voronka, javob tezligi, menejerlar."""
    from . import quo

    now = now or utcnow()
    tz = ctx.tz
    start, end, label = period_range(period, tz, now)
    span = end - start
    p_start = start - span

    # ---- lid hodisalari: jadval qatorlari (anketa vaqti bilan) + boshqa yo'l bilan kelgan lidlar (bot, qo'lda)
    feeds = {f.id: f for f in await session.scalars(select(LeadFeed))}
    rows = list(await session.scalars(select(LeadRow).where(
        func.coalesce(LeadRow.submitted_at, LeadRow.created_at) >= p_start,
        func.coalesce(LeadRow.submitted_at, LeadRow.created_at) < end)))
    rows = [r for r in rows if not (r.state == "history" and r.submitted_at is None)]
    from_rows = set(await session.scalars(select(LeadRow.student_id).where(LeadRow.state == "new",
                                                                           LeadRow.student_id.is_not(None))))
    users = list(await session.scalars(select(User).where(
        User.role == Role.STUDENT, User.created_at >= p_start, User.created_at < end)))
    # reklama → Telegram bot: raqam bergan har bir odam (manbasi va kampaniyasi bilan)
    from ..models import BotVisit
    from . import adbot

    visits = await adbot.visits_between(session, p_start, end)
    from_rows |= set(await session.scalars(select(BotVisit.student_id).where(
        BotVisit.state.in_(("contact", "done")), BotVisit.student_id.is_not(None))))
    events = [{**e, "via": VIA_BOT, "attr": True} for e in adbot.lead_events(visits, p_start, end)]
    seen_rows: set[tuple[str, str]] = set()
    for r in rows:
        f = feeds.get(r.feed_id)
        if r.student_id is None:  # bazaga tushmagan qator: bitta jadval ikki marta ulangan bo'lsa ham bir marta
            k = (_sheet_id(f.url) if f else str(r.feed_id), r.key)
            if k in seen_rows:
                continue
            seen_rows.add(k)
        t = phones.tail(r.phone) if r.phone else None
        events.append({"at": r.submitted_at or r.created_at, "source": f.source if f else "—",
                       "campaign": r.campaign, "adset": r.adset, "ad": r.ad, "form": r.form, "sid": r.student_id,
                       "tel": f"tel:{t}" if t else None, "dup": r.state == "duplicate", "bad": r.state == "no_phone",
                       "via": _feed_name(f), "attr": True})
    others = [u for u in users if u.id not in from_rows and u.source != "import"]
    self_reg = set(await session.scalars(select(AuditLog.entity_id).where(
        AuditLog.action == "user.self_register", AuditLog.entity_id.in_([u.id for u in others] or [-1]))))
    for u in others:
        events.append({"at": u.created_at, "source": u.source or ("Bot" if u.tg_id and not u.sales_id else "—"),
                       "campaign": None, "adset": None, "ad": None, "form": None, "sid": u.id, "dup": False, "bad": False,
                       "via": VIA_SELF if u.id in self_reg else VIA_MANUAL, "attr": False})
    sources = sorted({e["source"] for e in events})
    if source:
        events = [e for e in events if e["source"] == source]
    # filtr ro'yxatlari — shu davrdagi (va tanlangan manbadagi) lidlardan
    owners = dict((await session.execute(select(User.id, User.sales_id).where(
        User.id.in_({e["sid"] for e in events if e["sid"]} or {-1})))).all())
    now_ev = [e for e in events if e["at"] >= start]
    opt_ids = {owners.get(e["sid"]) for e in now_ev if e["sid"]}
    opt_names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.id.in_({i for i in opt_ids if i} or {-1})))}
    opts = {"campaigns": sorted({e["campaign"] for e in now_ev if e["campaign"]}), "vias": sorted({e["via"] for e in now_ev}),
            "managers": sorted(({"id": i, "name": n} for i, n in opt_names.items()), key=lambda r: r["name"])
            + ([{"id": 0, "name": "Olinmagan"}] if None in opt_ids else [])}
    if campaign:
        events = [e for e in events if e["campaign"] == campaign]
    if via:
        events = [e for e in events if e["via"] == via]
    if manager is not None:  # 0 — hali hech kim olmagan lidlar
        events = [e for e in events if e["sid"] and (owners.get(e["sid"]) or 0) == manager]
    narrowed = bool(campaign or via or manager is not None)
    cur = one_per_person([e for e in events if e["at"] >= start])
    prev = one_per_person([e for e in events if e["at"] < start])

    # ---- har bir lidning keyingi qadamlari
    sids = {e["sid"] for e in cur if e["sid"]}
    studs = {u.id: u for u in await session.scalars(select(User).where(User.id.in_(sids or {-1})))}
    trial_ids = set(await session.scalars(select(Lesson.student_id).where(Lesson.kind == "trial",
                                                                          Lesson.student_id.in_(sids or {-1}))))
    paid_ids = set(await session.scalars(select(Payment.student_id).where(Payment.status == "confirmed",
                                                                          Payment.student_id.in_(sids or {-1}))))
    reached_ids = set(await session.scalars(select(ContactAttempt.student_id).where(
        ContactAttempt.outcome == "reached", ContactAttempt.student_id.in_(sids or {-1}))))
    after_trial = (StudentStatus.TRIAL_DONE, StudentStatus.AGREED, StudentStatus.ACTIVE, StudentStatus.FROZEN,
                   StudentStatus.SUSPENDED, StudentStatus.ENDED)

    def flags(sid: int | None) -> dict:
        u = studs.get(sid) if sid else None
        if u is None:
            return {"contacted": False, "reached": False, "trial": False, "paid": False}
        paid = sid in paid_ids or u.status in (StudentStatus.ACTIVE, StudentStatus.FROZEN)
        trial = paid or sid in trial_ids or u.status in after_trial or u.status == StudentStatus.TRIAL
        reached = trial or bool(u.reached_at) or sid in reached_ids
        return {"contacted": reached or bool(u.contacted_at), "reached": reached, "trial": trial, "paid": paid}

    fl = {sid: flags(sid) for sid in sids}

    def summarize(evs: list[dict]) -> dict:
        uniq = {e["sid"] for e in evs if e["sid"]}
        f = [fl.get(s) or flags(None) for s in uniq]
        n = len(evs)
        rep = sum(e["rep"] for e in evs)
        return {"leads": n, "unique": len(uniq), "forms": n + rep, "dup": rep, "old": sum(e["dup"] for e in evs),
                "bad": sum(e["bad"] for e in evs),
                "contacted": sum(x["contacted"] for x in f), "reached": sum(x["reached"] for x in f),
                "trial": sum(x["trial"] for x in f), "paid": sum(x["paid"] for x in f)}

    total = summarize(cur)

    # ---- kunlik dinamika (eng ko'p lid bergan 5 ta manba alohida, qolganlari bitta ustunda)
    day0 = local(start, tz).date()
    last = min(local(end - timedelta(seconds=1), tz).date(), local(now, tz).date())
    day_list = [(day0 + timedelta(days=i)).isoformat() for i in range(max(1, min(120, (last - day0).days + 1)))]
    by_day: dict[str, dict[str, int]] = {d: defaultdict(int) for d in day_list}
    paid_day: dict[str, int] = defaultdict(int)
    per_source: dict[str, int] = defaultdict(int)
    for e in cur:
        d = local(e["at"], tz).date().isoformat()
        if d in by_day:
            by_day[d][e["source"]] += 1
            per_source[e["source"]] += 1
            if e["sid"] and fl.get(e["sid"], {}).get("paid"):
                paid_day[d] += 1
    top = [s_ for s_, _ in sorted(per_source.items(), key=lambda kv: -kv[1])][:5]
    rest = "Qolgan manbalar"  # «Boshqa» degan haqiqiy manba bilan adashmasin
    keys = top + ([rest] if len(per_source) > len(top) else [])

    def split(day: dict[str, int]) -> dict[str, int]:
        out = {s_: day.get(s_, 0) for s_ in top}
        if rest in keys:
            out[rest] = sum(v for s_, v in day.items() if s_ not in top)
        return out

    series = [{"day": d, "total": sum(by_day[d].values()), "paid": paid_day.get(d, 0), "by": split(by_day[d])}
              for d in day_list]

    # ---- kesimlar
    def group(dim: str) -> list[dict]:
        g: dict[str, list[dict]] = defaultdict(list)
        for e in cur:
            g[e[dim] or "—"].append(e)
        out = []
        for k, evs in g.items():
            s = summarize(evs)
            out.append({"key": k, **s, "conv": round(100 * s["paid"] / s["unique"]) if s["unique"] else None})
        return sorted(out, key=lambda r: -r["leads"])

    # ---- javob tezligi va menejerlar
    resp: list[float] = []
    per: dict[int | None, dict] = defaultdict(lambda: {"leads": 0, "contacted": 0, "fast": 0, "reached": 0, "trial": 0,
                                                       "paid": 0, "resp": []})
    p = await _policy(session)
    for sid in sids:
        u = studs[sid]
        x = per[u.sales_id]
        f = fl[sid]
        x["leads"] += 1
        for k in ("contacted", "reached", "trial", "paid"):
            x[k] += f[k]
        if u.contacted_at and u.contacted_at >= u.created_at:
            mins = (u.contacted_at - u.created_at).total_seconds() / 60
            resp.append(mins)
            x["resp"].append(mins)
            x["fast"] += mins <= p.sla_lead_take_min + p.sla_contact_min
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.id.in_([k for k in per if k] or [-1])))}
    managers = sorted(({"name": names.get(k, "Olinmagan") if k else "Olinmagan", "leads": v["leads"],
                        "contacted": v["contacted"], "fast": v["fast"], "reached": v["reached"], "trial": v["trial"],
                        "paid": v["paid"], "median_min": _median(v["resp"]),
                        "conv": round(100 * v["paid"] / v["leads"]) if v["leads"] else None}
                       for k, v in per.items()), key=lambda r: -r["leads"])

    # ---- reklama xarajati: Meta kabineti ulangan bo'lsa — kunlar bo'yicha aniq (istalgan davr uchun);
    # qo'lda kiritilgani (boshqa manbalar) — faqat oy tanlansa, chunki u oy bo'yicha kiritiladi
    from . import meta_ads

    spend = await meta_ads.spend_usd(session, ctx, day_list[0], day_list[-1], source)
    spend_auto = spend is not None
    if re.fullmatch(r"\d{4}-\d{2}", period):
        q = select(func.coalesce(func.sum(AdSpend.amount_cents), 0)).where(AdSpend.period == period)
        if spend is not None:
            q = q.where(AdSpend.auto_key.is_(None))  # Meta qatorlari yuqorida kunlar bo'yicha hisoblandi
        if source:
            q = q.where(AdSpend.source == source)
        spend = (spend or 0) + int(await session.scalar(q) or 0)
    if narrowed:
        spend = None  # xarajat faqat manba bo'yicha ma'lum: kampaniya/menejerga bo'lib, lid narxini noto'g'ri ko'rsatmaymiz

    calls = await quo.call_stats(session, start, end, tz) \
        if (ctx.config.quo_enabled or ctx.config.ringcentral_enabled or await _has_calls(session)) else None
    feed_list = [await feed_json(session, f) for f in feeds.values() if not f.title.startswith("[o'chirilgan] ")]
    return {"period": period, "label": label, "start": _iso(start), "end": _iso(end), "source": source,
            "sources": sources, "campaign": campaign, "via": via, "manager": manager, "opts": opts, "narrowed": narrowed,
            "total": total, "prev": {"leads": len(prev)},
            "median_response_min": _median(resp), "series": series, "series_keys": keys,
            "by": {"source": group("source"), "via": group("via"), "campaign": group("campaign"), "adset": group("adset"),
                   "ad": group("ad"), "form": group("form")},
            "managers": managers, "spend": spend, "spend_auto": spend_auto,
            "cpl": spend // total["leads"] if spend and total["leads"] else None,
            "cac": spend // total["paid"] if spend and total["paid"] else None,
            "calls": calls, "quo": {"enabled": ctx.config.quo_enabled}, "feeds": feed_list,
            "bot": None if via or manager is not None else await adbot.funnel(
                session, start, end, source, [v for v in visits if (not source or v.source == source)
                                              and (not campaign or v.campaign == campaign)]),
            "sla_min": p.sla_lead_take_min + p.sla_contact_min, "source_order": list(p.lead_sources or [])}


async def _policy(session: AsyncSession):
    from .core import get_policy

    return await get_policy(session)


async def _has_calls(session: AsyncSession) -> bool:
    from ..models import PhoneCall

    return bool(await session.scalar(select(PhoneCall.id).limit(1)))


# ================================================================ targetolog uchun qisqa hisobot (bot)
_MONTHS = ("yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr")


def _mins(m: float) -> str:
    return f"{round(m)} daq" if m < 60 else f"{m / 60:.1f} soat".replace(".0 ", " ")


async def digest(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> str:
    """Kecha va oxirgi 7 kun: lidlar, manbalar, voronka, javob tezligi, kampaniyalar, jadval xatolari."""
    now = now or utcnow()
    s = await stats(session, ctx, "7d", now=now)
    today = local(now, ctx.tz).date().isoformat()
    past = [d for d in s["series"] if d["day"] < today]
    lines = ["📈 <b>Marketing</b>"]
    if past:
        y = past[-1]
        _, mm, dd = y["day"].split("-")
        by = ", ".join(f"{esc(k)} {v}" for k, v in sorted(y["by"].items(), key=lambda kv: -kv[1]) if v)
        lines.append(f"Kecha ({int(dd)}-{_MONTHS[int(mm) - 1]}): <b>{y['total']}</b> ta lid" + (f" — {by}" if by else ""))
    t = s["total"]
    u = t["unique"] or 0

    def pct(a: int) -> str:
        return f"{round(100 * a / u)}%" if u else "—"

    lines.append(f"Oxirgi 7 kun: <b>{t['leads']}</b> lid · bog'lanildi {pct(t['contacted'])} · "
                 f"sinov {t['trial']} · to'lov {t['paid']}")
    if s["prev"]["leads"]:
        d = round(100 * (t["leads"] - s["prev"]["leads"]) / s["prev"]["leads"])
        lines.append(f"Oldingi 7 kunga nisbatan: {'+' if d >= 0 else ''}{d}%")
    if s["median_response_min"] is not None:
        lines.append(f"Menejerlar birinchi javobi (median): {_mins(s['median_response_min'])}")
    camps = [r for r in s["by"]["campaign"] if r["key"] != "—"][:3]
    if camps:
        lines.append("Kampaniyalar: " + "; ".join(
            f"{esc(r['key'])} — {r['leads']} lid, sinov {r['trial']}, to'lov {r['paid']}" for r in camps))
    b = s["bot"]["total"]
    if b["clicks"] or b["started"]:
        lines.append(f"Reklama → bot: {b['clicks']} bosish → {b['started']} botga kirdi → {b['contact']} raqam berdi "
                     f"→ {b['done']} anketa to'ldirdi")
    if t["dup"] or t["bad"]:
        lines.append(f"Takroriy anketa (bitta lid sanaldi): {t['dup']} · raqamsiz: {t['bad']}")
    for f in s["feeds"]:
        if f["enabled"] and f["error"]:
            lines.append(f"⚠️ Jadval o'qilmayapti: {esc(f['title'])} — {esc(f['error'])}")
    if not s["feeds"] and not s["bot"]["links"]:
        lines.append("Lid manbasi hali ulanmagan: ilova → Lid manbalari → «Reklama havolasi» yoki «Jadval ulash»")
    lines.append("To'liq statistika: ilova → Marketing")
    return "\n".join(lines)
