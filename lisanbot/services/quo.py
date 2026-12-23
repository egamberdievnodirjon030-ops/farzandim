"""Quo (sobiq OpenPhone) — IP telefoniya.

Quo qo'ng'iroq tugagach (va yozuv, AI xulosa, matn tayyor bo'lganda) ``/webhooks/quo`` ga xabar yuboradi.
Bot qo'ng'iroqni raqam bo'yicha lid/o'quvchiga bog'laydi:
- lid kartasida qo'ng'iroqlar tarixi (davomiyligi, yozuv, Quo AI xulosasi);
- sotuvchi lidga qo'ng'iroq qilsa — «birinchi aloqa» vaqti avtomatik yoziladi (30 daqiqa muddati);
- javobsiz kiruvchi qo'ng'iroq — mas'ul sotuvchiga «qayta qo'ng'iroq qiling» vazifasi;
- panelda: menejerlar bo'yicha qo'ng'iroqlar soni, gaplashilgan vaqt, kunlik dinamika.

Imzo ikki ko'rinishda keladi (Quo yangi va eski webhooklari), ikkalasi ham tekshiriladi:
- ``openphone-signature: hmac;1;<vaqt>;<base64 HMAC-SHA256(kalit, "<vaqt>.<body>")>``
- ``webhook-id``, ``webhook-timestamp``, ``webhook-signature: v1,<base64 HMAC-SHA256(kalit, "<id>.<vaqt>.<body>")>``
Kalit — Quo'dagi «Signing secret» (base64; ``whsec_`` bilan boshlansa ham bo'ladi).
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import logging
import time
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import UTC, local, utcnow
from ..models import PhoneCall, Role, StudentStatus, User
from . import phones
from .core import Ctx, get_setting, put_setting

log = logging.getLogger(__name__)

SIG_TOLERANCE_S = 6 * 3600  # qayta yuborilgan xabar ham qabul qilinadi; takror ishlov — zararsiz (qo'ng'iroq ID si bo'yicha)
USERS_KEY = "quo_users"  # Quo foydalanuvchisi → xodim: {"US123": {"name": "Durdona", "staff_id": 5}}
LAST_KEY = "quo_last_event"
RC_USERS_KEY = "ringcentral_users"  # RingCentral foydalanuvchisi → xodim (services/ringcentral.py)
VIA = {"tw:": "twilio", "rc:": "ringcentral", "el:": "ai"}  # PhoneCall.quo_id boshidagi belgi — qaysi telefoniyadan
MISSED = {"missed", "no-answer", "no_answer", "unanswered", "busy", "canceled", "cancelled", "failed", "abandoned"}
TEXT_MAX = 20000


# ================================================================ imzo
def _keys(secret: str) -> list[bytes]:
    s = (secret or "").strip()
    raw = s.removeprefix("whsec_")
    out = []
    try:
        out.append(base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True))
    except (binascii.Error, ValueError):
        pass
    out.append(s.encode())
    return [k for k in out if k]


def _fresh(ts: str, now: float) -> bool:
    try:
        v = float(ts)
    except (TypeError, ValueError):
        return False
    if v > 1e12:  # millisekund
        v /= 1000
    return abs(now - v) <= SIG_TOLERANCE_S


def signature_ok(secret: str | None, headers: Any, body: bytes, now: float | None = None) -> bool:
    if not secret:
        return False
    now = time.time() if now is None else now
    h = {str(k).lower(): str(v) for k, v in headers.items()}
    legacy = h.get("openphone-signature") or h.get("quo-signature")
    if legacy:
        parts = legacy.strip().split(";")
        if len(parts) != 4 or parts[0] != "hmac" or not _fresh(parts[2], now):
            return False
        msg = parts[2].encode() + b"." + body
        for key in _keys(secret):
            mac = hmac.new(key, msg, hashlib.sha256).digest()
            if hmac.compare_digest(base64.b64encode(mac).decode(), parts[3]) or hmac.compare_digest(mac.hex(), parts[3]):
                return True
        return False
    wid, wts, wsig = h.get("webhook-id"), h.get("webhook-timestamp"), h.get("webhook-signature")
    if not (wid and wts and wsig) or not _fresh(wts, now):
        return False
    msg = f"{wid}.{wts}.".encode() + body
    for key in _keys(secret):
        expected = base64.b64encode(hmac.new(key, msg, hashlib.sha256).digest()).decode()
        for item in wsig.split():
            ver, _, sig = item.partition(",")
            if ver in ("v1", "v1a") and hmac.compare_digest(sig, expected):
                return True
    return False


# ================================================================ xabarni o'qish
def _time(v: Any) -> datetime | None:
    if not v:
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v / 1000 if v > 1e12 else v, UTC).replace(tzinfo=None)
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d.astimezone(UTC).replace(tzinfo=None) if d.tzinfo else d
    except (TypeError, ValueError, OverflowError):
        return None


def _one(v: Any) -> str | None:
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, dict):
        v = v.get("phoneNumber") or v.get("number") or v.get("phone")
    return str(v) if v else None


def parse_event(event: dict) -> tuple[str, dict]:
    """(hodisa turi, obyekt). Eski format: data.object; yangisi: resource / data."""
    kind = str(event.get("type") or event.get("event") or event.get("eventType") or "")
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    obj = data.get("object") if isinstance(data.get("object"), dict) else None
    if obj is None:
        obj = event.get("resource") if isinstance(event.get("resource"), dict) else data
    return kind, obj or {}


def _summary(obj: dict) -> str | None:
    s = obj.get("summary")
    lines = [str(x) for x in s] if isinstance(s, list) else ([str(s)] if s else [])
    steps = obj.get("nextSteps") or obj.get("next_steps")
    if isinstance(steps, list) and steps:
        lines.append("Keyingi qadamlar: " + "; ".join(map(str, steps)))
    return "\n".join(lines)[:TEXT_MAX] or None


def _transcript(obj: dict, client: str | None) -> str | None:
    dlg = obj.get("dialogue") or obj.get("transcript")
    if isinstance(dlg, str):
        return dlg[:TEXT_MAX]
    if not isinstance(dlg, list):
        return None
    ct = phones.tail(client)
    out = []
    for d in dlg:
        if not isinstance(d, dict) or not d.get("content"):
            continue
        who = "Mijoz" if ct and phones.tail(d.get("identifier")) == ct else "Xodim"
        out.append(f"{who}: {d['content']}")
    return "\n".join(out)[:TEXT_MAX] or None


def _media_url(obj: dict) -> str | None:
    for key in ("media", "recordings"):
        m = obj.get(key)
        if isinstance(m, list):
            for x in m:
                if isinstance(x, dict) and x.get("url"):
                    return str(x["url"])[:1000]
    for key in ("recordingUrl", "url"):
        if isinstance(obj.get(key), str) and obj[key].startswith("http"):
            return obj[key][:1000]
    vm = obj.get("voicemail")
    if isinstance(vm, dict) and vm.get("url"):
        return str(vm["url"])[:1000]
    return None


# ================================================================ Quo API
async def api_get(ctx: Ctx, path: str, params: dict | None = None) -> dict:
    """Quo API ga GET (kalit ``Authorization`` sarlavhasida, «Bearer» siz)."""
    key = ctx.config.quo_api_key
    if not key:
        raise RuntimeError("QUO_API_KEY yo'q")
    url = ctx.config.quo_api_url.rstrip("/") + path
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
        async with http.get(url, params=params, headers={"Authorization": key, "Accept": "application/json"}) as r:
            if r.status in (401, 403):
                raise RuntimeError("Quo kalitni qabul qilmadi (QUO_API_KEY noto'g'ri yoki o'chirilgan)")
            if r.status >= 400:
                raise RuntimeError(f"Quo javobi: HTTP {r.status}")
            return await r.json(content_type=None)


async def _fetch_call(ctx: Ctx, quo_id: str) -> dict:
    """Yangi formatdagi qisqa xabar (faqat ID) kelsa — qo'ng'iroq tafsilotlari API dan olinadi."""
    if not ctx.config.quo_api_key or not quo_id:
        return {}
    try:
        res = await api_get(ctx, f"/v1/calls/{quo_id}")
        data = res.get("data") if isinstance(res, dict) else None
        return data if isinstance(data, dict) else {}
    except Exception as e:  # noqa: BLE001 — tarmoq xatosi qo'ng'iroqni yozishga xalaqit bermasin
        log.warning("quo call %s: %s", quo_id, e)
        return {}


# ================================================================ ishlov
async def _staff_for(session: AsyncSession, quo_user_id: str | None) -> User | None:
    if not quo_user_id:
        return None
    users = dict(await get_setting(session, USERS_KEY, {}) or {})
    rec = users.get(quo_user_id)
    if rec is None:  # yangi Quo foydalanuvchisi — sozlamalarda xodimga bog'lash uchun ro'yxatga
        users[quo_user_id] = {"name": None, "staff_id": None}
        await put_setting(session, USERS_KEY, users)
        return None
    return await session.get(User, rec["staff_id"]) if rec.get("staff_id") else None


async def handle_event(session: AsyncSession, ctx: Ctx, event: dict, now: datetime | None = None) -> str:
    now = now or utcnow()
    kind, obj = parse_event(event)
    await put_setting(session, LAST_KEY, {"at": now.isoformat(timespec="seconds") + "Z", "type": kind})
    if not kind.startswith("call."):
        return "ignored"
    quo_id = str(obj.get("callId") or obj.get("call_id") or obj.get("id") or "")[:64]
    if not quo_id:
        return "no_id"
    call = await session.scalar(select(PhoneCall).where(PhoneCall.quo_id == quo_id))
    if kind == "call.summary.completed":
        if call is None:
            return "no_call"
        call.summary = _summary(obj) or call.summary
        call.updated_at = now
        return "summary"
    if kind == "call.transcript.completed":
        if call is None:
            return "no_call"
        call.transcript = _transcript(obj, call.client_number) or call.transcript
        call.updated_at = now
        return "transcript"

    if not (obj.get("direction") and (obj.get("from") or obj.get("participants"))):
        obj = {**(await _fetch_call(ctx, quo_id)), **{k: v for k, v in obj.items() if v not in (None, "", [])}}
    direction = "incoming" if str(obj.get("direction", "")).startswith("in") else "outgoing"
    frm, to = _one(obj.get("from")), _one(obj.get("to"))
    client = (frm if direction == "incoming" else to) or _one(obj.get("participants"))
    ours = to if direction == "incoming" else frm
    created = call is None
    if call is None:
        call = PhoneCall(quo_id=quo_id, started_at=_time(obj.get("createdAt")) or now)
        session.add(call)
    call.direction = direction
    call.client_number = (phones.clean(client) or client or call.client_number)
    call.client_number = call.client_number[:40] if call.client_number else None
    call.our_number = (ours or call.our_number or "")[:40] or None
    call.status = str(obj.get("status") or call.status or "completed")[:20]
    call.answered_at = _time(obj.get("answeredAt")) or call.answered_at
    call.completed_at = _time(obj.get("completedAt")) or call.completed_at
    dur = obj.get("duration")
    if isinstance(dur, (int, float)) and dur >= 0:
        call.duration_s = int(dur)
    elif call.answered_at and call.completed_at:
        call.duration_s = max(0, int((call.completed_at - call.answered_at).total_seconds()))
    call.recording_url = _media_url(obj) or call.recording_url
    if obj.get("summary"):
        call.summary = _summary(obj)
    call.quo_user_id = str(obj.get("userId") or call.quo_user_id or "")[:64] or None
    call.updated_at = now
    staff = await _staff_for(session, call.quo_user_id)
    if staff is not None:
        call.staff_id = staff.id
    student = await phones.find_student(session, call.client_number) if call.student_id is None else \
        await session.get(User, call.student_id)
    if student is not None:
        call.student_id = student.id
    await session.flush()
    if kind == "call.completed":
        await after_call(session, ctx, call, student, staff, now)
    return "created" if created else "updated"


def is_missed(call: PhoneCall) -> bool:
    return call.direction == "incoming" and (call.status in MISSED or (call.answered_at is None and not call.duration_s))


async def after_call(session: AsyncSession, ctx: Ctx, call: PhoneCall, student: User | None, staff: User | None,
                     now: datetime, via: str = "Quo") -> None:
    """Qo'ng'iroq tugadi (Quo, RingCentral): «birinchi aloqa» yoziladi, javobsiz bo'lsa — qayta qo'ng'iroq vazifasi."""
    from .tasks import close_by_ref, create_task

    if student is not None and call.direction == "outgoing" and student.status in StudentStatus.PIPELINE:
        # sotuvchi lidga qo'ng'iroq qildi — bu «olish» va «birinchi aloqa» hisoblanadi (muddatlar nazorati uchun)
        if student.sales_id is None and staff is not None and staff.role == Role.SALES:
            student.sales_id = staff.id
        if student.claimed_at is None:
            student.claimed_at = call.started_at
            await close_by_ref(session, f"lead:{student.id}:new", staff, f"{via}: qo'ng'iroq qilindi")
        if student.contacted_at is None or call.started_at < student.contacted_at:
            student.contacted_at = call.started_at
    if not is_missed(call):
        return
    from .voiceagent import answered

    if await answered(session, call):
        return  # ovozli yordamchi javob bergan — uning vazifasi bor
    who = await session.get(User, student.sales_id) if student is not None and student.sales_id else None
    if student is not None:
        title = f"Javobsiz qo'ng'iroq: {student.full_name}"
        body = f"{call.client_number} qo'ng'iroq qildi, javob berilmadi. Qayta qo'ng'iroq qiling."
    else:
        title = f"Noma'lum raqamdan javobsiz qo'ng'iroq: {call.client_number or '—'}"
        body = "Bazada bu raqam yo'q — ehtimol yangi mijoz. Qayta qo'ng'iroq qiling va kerak bo'lsa lid qilib qo'shing."
    role = Role.SALES if student is None or student.status in StudentStatus.PIPELINE + (StudentStatus.LOST,) else Role.ADMIN
    await create_task(session, ctx, title=title, body=body, group="B", kind="missed_call", severity="warn",
                      assignee=who, assignee_role=None if who else role, student_id=student.id if student else None,
                      ref=f"lead:{student.id}:call" if student else None, dedup_key=f"quo:missed:{call.quo_id}",
                      due_at=now + timedelta(minutes=15), now=now)


# ================================================================ panel
def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def call_json(c: PhoneCall, names: dict[int, str], quo_names: dict[str, str],
              link: Callable[[PhoneCall], str | None] | None = None) -> dict:
    return {"id": c.id, "direction": c.direction, "status": c.status, "missed": is_missed(c),
            "number": c.client_number, "at": _iso(c.started_at), "duration": c.duration_s,
            "staff": "AI yordamchi" if c.quo_id.startswith("el:") else names.get(c.staff_id) or quo_names.get(c.quo_user_id or "") or None,
            "recording": link(c) if link else c.recording_url, "summary": c.summary, "transcript": c.transcript,
            "student_id": c.student_id, "via": VIA.get(c.quo_id[:3], "quo")}


async def quo_names(session: AsyncSession) -> dict[str, str]:
    """Telefoniya foydalanuvchisi (Quo ID si yoki ``rc:<ID>``) → ismi: xodimga bog'lanmagan bo'lsa shu ko'rinadi."""
    out = {k: v.get("name") for k, v in (await get_setting(session, USERS_KEY, {}) or {}).items() if v.get("name")}
    rc = await get_setting(session, RC_USERS_KEY, {}) or {}
    return out | {f"rc:{k}": v.get("name") for k, v in rc.items() if v.get("name")}


async def student_calls(session: AsyncSession, student_id: int, limit: int = 30,
                        link: Callable[[PhoneCall], str | None] | None = None) -> list[dict]:
    rows = list(await session.scalars(select(PhoneCall).where(PhoneCall.student_id == student_id)
                                      .order_by(PhoneCall.started_at.desc()).limit(limit)))
    ids = {c.staff_id for c in rows if c.staff_id}
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.id.in_(ids or {-1})))}
    qn = await quo_names(session)
    return [call_json(c, names, qn, link) for c in rows]


async def call_stats(session: AsyncSession, start: datetime, end: datetime, tz: str) -> dict:
    """Davr bo'yicha: kunlik chiquvchi/kiruvchi/javobsiz, xodimlar kesimida soni va gaplashilgan vaqt."""
    from .voiceagent import collapse

    rows = collapse(await session.scalars(select(PhoneCall).where(PhoneCall.started_at >= start, PhoneCall.started_at < end)))
    days: dict[str, dict] = defaultdict(lambda: {"out": 0, "in": 0, "missed": 0})
    per: dict[str, dict] = defaultdict(lambda: {"calls": 0, "out": 0, "answered": 0, "talk_s": 0, "missed": 0})
    names = {u.id: u.full_name for u in await session.scalars(select(User).where(User.role != Role.STUDENT))}
    qn = await quo_names(session)
    for c in rows:
        d = local(c.started_at, tz).date().isoformat()
        missed = is_missed(c)
        days[d]["missed" if missed else ("in" if c.direction == "incoming" else "out")] += 1
        who = "AI yordamchi" if c.quo_id.startswith("el:") else names.get(c.staff_id) or qn.get(c.quo_user_id or "") or ("Javobsiz" if missed else "Xodimga bog'lanmagan")
        p = per[who]
        p["calls"] += 1
        p["out"] += c.direction == "outgoing"
        p["answered"] += bool(c.duration_s)
        p["talk_s"] += c.duration_s or 0
        p["missed"] += missed
    return {"total": len(rows), "out": sum(c.direction == "outgoing" for c in rows),
            "in": sum(c.direction == "incoming" and not is_missed(c) for c in rows),
            "missed": sum(is_missed(c) for c in rows), "talk_s": sum(c.duration_s or 0 for c in rows),
            "days": dict(days), "by_staff": sorted(({"name": k, **v} for k, v in per.items()), key=lambda r: -r["calls"])}


async def status(session: AsyncSession, ctx: Ctx) -> dict:
    cfg = ctx.config
    base = (cfg.public_base_url or "").rstrip("/")
    users = await get_setting(session, USERS_KEY, {}) or {}
    staff = list(await session.scalars(select(User).where(User.role.in_(Role.STAFF), User.is_active.is_(True))
                                       .order_by(User.full_name)))
    month = utcnow() - timedelta(days=30)
    return {"api_key": bool(cfg.quo_api_key), "webhook_secret": bool(cfg.quo_webhook_secret),
            "webhook_url": f"{base}/webhooks/quo" if base.startswith("https://") else None,
            "last_event": await get_setting(session, LAST_KEY),
            "calls_30d": int(await session.scalar(select(func.count(PhoneCall.id)).where(PhoneCall.started_at >= month)) or 0),
            "users": [{"id": k, "name": v.get("name"), "staff_id": v.get("staff_id")} for k, v in users.items()],
            "staff": [{"id": u.id, "name": u.full_name} for u in staff]}


async def check(session: AsyncSession, ctx: Ctx) -> dict:
    """«Ulanishni tekshirish»: Quo raqamlari va foydalanuvchilarini o'qiydi, foydalanuvchilar ro'yxatini yangilaydi."""
    res = await api_get(ctx, "/v1/phone-numbers")
    nums = res.get("data") if isinstance(res, dict) else None
    users = dict(await get_setting(session, USERS_KEY, {}) or {})
    staff = {u.full_name.lower(): u.id for u in await session.scalars(select(User).where(User.role.in_(Role.STAFF)))}
    out = []
    for n in nums if isinstance(nums, list) else []:
        if not isinstance(n, dict):
            continue
        out.append({"number": n.get("number") or n.get("formattedNumber"), "name": n.get("name")})
        for u in n.get("users") or []:
            if not isinstance(u, dict) or not u.get("id"):
                continue
            name = " ".join(x for x in (u.get("firstName"), u.get("lastName")) if x) or u.get("email") or u["id"]
            rec = users.setdefault(str(u["id"]), {"name": None, "staff_id": None})
            rec["name"] = name
            if rec.get("staff_id") is None:  # ism bir xil bo'lsa — o'zi bog'lanadi
                rec["staff_id"] = staff.get(name.lower())
    await put_setting(session, USERS_KEY, users)
    return {"numbers": out, "users": len(users)}


async def map_user(session: AsyncSession, actor: User, quo_user_id: str, staff_id: int | None) -> None:
    from .core import audit

    users = dict(await get_setting(session, USERS_KEY, {}) or {})
    if quo_user_id not in users:
        raise ValueError("Quo foydalanuvchisi topilmadi")
    if staff_id is not None:
        u = await session.get(User, staff_id)
        if u is None or u.role not in Role.STAFF:
            raise ValueError("Xodim topilmadi")
    users[quo_user_id] = {**users[quo_user_id], "staff_id": staff_id}
    await put_setting(session, USERS_KEY, users, actor)
    if staff_id is not None:  # avvalgi qo'ng'iroqlar ham shu xodimga
        for c in await session.scalars(select(PhoneCall).where(PhoneCall.quo_user_id == quo_user_id)):
            c.staff_id = staff_id
    await audit(session, actor, "quo.map_user", "user", staff_id, {"quo_user": quo_user_id})

