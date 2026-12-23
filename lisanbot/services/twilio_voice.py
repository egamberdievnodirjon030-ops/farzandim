"""Twilio — IP telefoniya: panel ichidan brauzer orqali qo'ng'iroq (Twilio Voice JS SDK).

Oqim:
- menejer panelda raqamni bosadi → brauzer Twilio'ga ulanadi → Twilio ``/webhooks/twilio/voice`` ni so'raydi →
  bot TwiML bilan javob beradi: ``<Dial callerId="+1…"><Number>+1…</Number></Dial>`` (yozuv bilan);
- kimdir Twilio raqamiga qo'ng'iroq qilsa → ``/webhooks/twilio/incoming``: avval lidning mas'ul menejeri, u
  olmasa — qolgan sotuv/administratorlar panelida jiringlaydi; hech kim olmasa — ovozli xabar va 15 daqiqalik vazifa;
- ``/webhooks/twilio/dial`` (``<Dial action>``) qo'ng'iroq natijasini, ``/recording`` yozuvni, ``/status`` qo'ng'iroq
  tugaganini yozadi. Hammasi Quo bilan bir xil ``PhoneCall`` jadvaliga tushadi — lid kartasi, CRM chat tarixi,
  «birinchi aloqa» va sotuv statistikasi o'zgarishsiz ishlaydi.

Twilio so'rovlari ``X-Twilio-Signature`` bilan imzolanadi: HMAC-SHA1(Auth Token, URL + saralangan POST maydonlari).
Kalitlar faqat serverdagi ``.env`` da: ``TWILIO_ACCOUNT_SID``, ``TWILIO_AUTH_TOKEN``, ``TWILIO_API_KEY``,
``TWILIO_API_SECRET``, ``TWILIO_NUMBER``. TwiML App panel «Avtomatik sozlash» tugmasi bilan yaratiladi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import time
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

import aiohttp
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import PhoneCall, Role, StudentStatus, User
from . import phones, quo
from .core import Ctx, get_setting, put_setting
from .perms import can

log = logging.getLogger(__name__)

PREFIX = "tw:"  # PhoneCall.quo_id: "tw:CA…" — Twilio qo'ng'iroqlari Quo'nikidan ajraladi
APP_KEY = "twilio_app_sid"  # «Avtomatik sozlash» yaratgan TwiML App
LAST_KEY = "twilio_last_event"
RECEIVER_ROLES = (Role.SALES, Role.ADMIN)  # kiruvchi qo'ng'iroq shularning panelida jiringlaydi
TOKEN_TTL = 3600
E164 = re.compile(r"^\+[1-9]\d{7,14}$")
IDENT = re.compile(r"^client:staff_(\d+)$")
NOTICE = "This call may be recorded for quality purposes."
VOICEMAIL = "Sorry, we can't answer right now. Please leave a message after the tone, and we will call you back."
FIRST_RING_S, ALL_RING_S, VOICEMAIL_S = 20, 25, 120
REC_TTL = 3600


# ================================================================ sozlama
def app_sid_env(ctx: Ctx) -> str | None:
    return ctx.config.twilio_twiml_app_sid


async def app_sid(session: AsyncSession, ctx: Ctx) -> str | None:
    return app_sid_env(ctx) or (await get_setting(session, APP_KEY, None) or None)


def identity(user: User) -> str:
    return f"staff_{user.id}"


def staff_id_of(frm: str | None) -> int | None:
    m = IDENT.match(str(frm or ""))
    return int(m.group(1)) if m else None


def e164(raw: str | None) -> str | None:
    """Twilio uchun raqam: +19175550101. 10 xonali AQSh raqami (+ siz) — +1 qo'shiladi."""
    s = phones.clean(raw)
    if not s:
        return None
    if not s.startswith("+"):
        d = phones.digits(s)
        s = "+1" + d if len(d) == 10 else "+" + d
    return s if E164.match(s) else None


# ================================================================ kirish tokeni (JWT, HS256)
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def access_token(account_sid: str, key_sid: str, key_secret: str, app: str, ident: str,
                 ttl: int = TOKEN_TTL, now: float | None = None) -> str:
    """Twilio Voice SDK uchun kirish tokeni: chiquvchi (TwiML App orqali) va kiruvchi qo'ng'iroqlarga ruxsat."""
    iat = int(now if now is not None else time.time())
    header = {"alg": "HS256", "typ": "JWT", "cty": "twilio-fpa;v=1"}
    payload = {"jti": f"{key_sid}-{iat}", "iss": key_sid, "sub": account_sid, "iat": iat, "exp": iat + ttl,
               "grants": {"identity": ident, "voice": {"incoming": {"allow": True},
                                                       "outgoing": {"application_sid": app}}}}
    seg = [_b64(json.dumps(x, separators=(",", ":")).encode()) for x in (header, payload)]
    msg = ".".join(seg).encode()
    return ".".join([*seg, _b64(hmac.new(key_secret.encode(), msg, hashlib.sha256).digest())])


# ================================================================ imzo
def expected_signature(auth_token: str, url: str, params: Iterable[tuple[str, str]]) -> str:
    by: dict[str, list[str]] = {}
    for k, v in params:
        by.setdefault(k, []).append(v)
    s = url + "".join(k + v for k in sorted(by) for v in sorted(by[k]))
    return base64.b64encode(hmac.new(auth_token.encode(), s.encode(), hashlib.sha1).digest()).decode()


def _variants(url: str) -> list[str]:
    """Twilio URL'ni portli yoki portsiz imzolagan bo'lishi mumkin — ikkalasi ham tekshiriladi."""
    out = [url]
    m = re.match(r"^(https?)://([^/:]+)(:\d+)?(/.*)?$", url)
    if m:
        scheme, host, port, rest = m.group(1), m.group(2), m.group(3), m.group(4) or ""
        default = ":443" if scheme == "https" else ":80"
        out.append(f"{scheme}://{host}{rest}" if port else f"{scheme}://{host}{default}{rest}")
    return out


def signature_ok(auth_token: str | None, urls: Iterable[str], params: list[tuple[str, str]], sig: str | None) -> bool:
    if not auth_token or not sig:
        return False
    for u in urls:
        for v in _variants(u):
            if hmac.compare_digest(expected_signature(auth_token, v, params), sig):
                return True
    return False


# ================================================================ TwiML
def _xml(body: str) -> str:
    return f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>'


def hangup() -> str:
    return _xml("")


def reject(text: str | None = None) -> str:
    return _xml(f"<Say>{escape(text)}</Say>" if text else '<Reject reason="rejected"/>')


def _rec_attrs(base: str, record: bool) -> str:
    if not record:
        return ""
    return (' record="record-from-answer-dual" recordingStatusCallbackEvent="completed"'
            f" recordingStatusCallback={quoteattr(base + '/webhooks/twilio/recording')}")


def twiml_outgoing(base: str, caller: str, to: str, record: bool) -> str:
    notice = f" url={quoteattr(base + '/webhooks/twilio/notice')}" if record else ""
    return _xml(f"<Dial callerId={quoteattr(caller)} answerOnBridge=\"true\" timeout=\"40\""
                f" action={quoteattr(base + '/webhooks/twilio/dial')}{_rec_attrs(base, record)}>"
                f"<Number{notice}>{escape(to)}</Number></Dial>")


def twiml_ring(base: str, idents: list[str], step: int, record: bool, notice: bool) -> str:
    clients = "".join(
        f"<Client statusCallbackEvent=\"answered\" statusCallback={quoteattr(base + '/webhooks/twilio/answered')}>"
        f"<Identity>{escape(i)}</Identity></Client>" for i in idents)
    say = f"<Say>{escape(NOTICE)}</Say>" if notice and record else ""
    timeout = FIRST_RING_S if step == 1 else ALL_RING_S
    return _xml(f"{say}<Dial timeout=\"{timeout}\" action={quoteattr(f'{base}/webhooks/twilio/dial?step={step}')}"
                f"{_rec_attrs(base, record)}>{clients}</Dial>")


def twiml_voicemail(base: str) -> str:
    cb = quoteattr(base + "/webhooks/twilio/recording")
    return _xml(f"<Say>{escape(VOICEMAIL)}</Say><Record maxLength=\"{VOICEMAIL_S}\" playBeep=\"true\""
                f" recordingStatusCallbackEvent=\"completed\" recordingStatusCallback={cb}"
                f" action={quoteattr(base + '/webhooks/twilio/hangup')}/>")


def twiml_notice() -> str:
    return _xml(f"<Say>{escape(NOTICE)}</Say>")


# ================================================================ webhooklar
def base_url(ctx: Ctx) -> str:
    return (ctx.config.public_base_url or "").rstrip("/")


async def _mark(session: AsyncSession, kind: str, now: datetime) -> None:
    await put_setting(session, LAST_KEY, {"at": now.isoformat(timespec="seconds") + "Z", "type": kind})


async def _call(session: AsyncSession, sid: str | None) -> PhoneCall | None:
    if not sid:
        return None
    return await session.scalar(select(PhoneCall).where(PhoneCall.quo_id == PREFIX + sid[:60]))


async def _receivers(session: AsyncSession) -> list[User]:
    staff = list(await session.scalars(select(User).where(User.role.in_(RECEIVER_ROLES), User.is_active.is_(True))
                                       .order_by(User.id)))
    if not staff:  # sotuvchi ham, administrator ham yo'q — rahbarlar oladi
        staff = list(await session.scalars(select(User).where(User.role.in_((Role.OWNER, Role.FINANCE)),
                                                              User.is_active.is_(True)).order_by(User.id)))
    return staff


async def on_voice(session: AsyncSession, ctx: Ctx, p: dict[str, str], now: datetime | None = None) -> str:
    """TwiML App: panel (brauzer) chiquvchi qo'ng'iroq boshladi."""
    now = now or utcnow()
    await _mark(session, "voice", now)
    cfg = ctx.config
    sid = staff_id_of(p.get("From"))
    staff = await session.get(User, sid) if sid else None
    if staff is None or not staff.is_active or not can(staff, "calls.use"):
        return reject("This user is not allowed to make calls.")
    to = e164(p.get("To"))
    if to is None:
        return reject("The number is not valid.")
    student = None
    if str(p.get("student") or "").isdigit():
        student = await session.get(User, int(p["student"]))
        if student is not None and student.role != Role.STUDENT:
            student = None
    student = student or await phones.find_student(session, to)
    call = await _call(session, p.get("CallSid"))
    if call is None:
        call = PhoneCall(quo_id=PREFIX + str(p.get("CallSid") or "")[:60], started_at=now)
        session.add(call)
    call.direction, call.status = "outgoing", "ringing"
    call.our_number, call.client_number = cfg.twilio_number, to
    call.staff_id, call.quo_user_id = staff.id, identity(staff)
    call.student_id = student.id if student else None
    call.updated_at = now
    return twiml_outgoing(base_url(ctx), cfg.twilio_number or "", to, cfg.twilio_record)


async def on_incoming(session: AsyncSession, ctx: Ctx, p: dict[str, str], now: datetime | None = None) -> str:
    """Twilio raqamiga kiruvchi qo'ng'iroq: mas'ul menejer → hammasi → ovozli xabar."""
    now = now or utcnow()
    await _mark(session, "incoming", now)
    call = await _call(session, p.get("CallSid"))
    if call is None:
        call = PhoneCall(quo_id=PREFIX + str(p.get("CallSid") or "")[:60], started_at=now)
        session.add(call)
    client = e164(p.get("From")) or phones.clean(p.get("From")) or str(p.get("From") or "")[:40] or None
    student = await phones.find_student(session, client)
    call.direction, call.status = "incoming", "ringing"
    call.our_number, call.client_number = (p.get("To") or ctx.config.twilio_number or "")[:40] or None, client
    call.student_id = student.id if student else None
    call.updated_at = now
    await session.flush()
    first = await _first_receiver(session, student)
    base, record = base_url(ctx), ctx.config.twilio_record
    if first is not None:
        return twiml_ring(base, [identity(first)], 1, record, notice=True)
    staff = await _receivers(session)
    if staff:
        return twiml_ring(base, [identity(u) for u in staff], 2, record, notice=True)
    await _finish(session, ctx, call, "no-answer", 0, now)
    return twiml_voicemail(base)


async def _first_receiver(session: AsyncSession, student: User | None) -> User | None:
    if student is None or student.status not in StudentStatus.PIPELINE or not student.sales_id:
        return None
    u = await session.get(User, student.sales_id)
    return u if u is not None and u.is_active and can(u, "calls.use") else None


async def on_dial(session: AsyncSession, ctx: Ctx, p: dict[str, str], step: int = 0,
                  now: datetime | None = None) -> str:
    """``<Dial action>``: qo'ng'iroq natijasi. Kiruvchi javobsiz qolsa — keyingi bosqich yoki ovozli xabar."""
    now = now or utcnow()
    await _mark(session, "dial", now)
    call = await _call(session, p.get("CallSid"))
    if call is None:
        return hangup()
    status = str(p.get("DialCallStatus") or "completed")[:20]
    dur = _int(p.get("DialCallDuration"))
    base = base_url(ctx)
    if status == "completed" and dur > 0:
        await _finish(session, ctx, call, "completed", dur, now)
        return hangup()
    if call.direction == "outgoing":
        await _finish(session, ctx, call, status, 0, now)
        return hangup()
    if step == 1:  # mas'ul menejer olmadi — qolgan sotuv/administratorlar
        student = await session.get(User, call.student_id) if call.student_id else None
        got = await _first_receiver(session, student)
        others = [u for u in await _receivers(session) if got is None or u.id != got.id]
        if others:
            return twiml_ring(base, [identity(u) for u in others], 2, ctx.config.twilio_record, notice=False)
    await _finish(session, ctx, call, "no-answer", 0, now)
    return twiml_voicemail(base)


async def on_answered(session: AsyncSession, ctx: Ctx, p: dict[str, str], now: datetime | None = None) -> str:
    """``<Client statusCallback>``: kiruvchi qo'ng'iroqni kim oldi."""
    now = now or utcnow()
    call = await _call(session, p.get("ParentCallSid"))
    sid = staff_id_of(p.get("To"))
    if call is not None and sid is not None:
        staff = await session.get(User, sid)
        if staff is not None:
            call.staff_id, call.quo_user_id = staff.id, identity(staff)
            call.answered_at = call.answered_at or now
            call.status = "in-progress"
            call.updated_at = now
    return "ok"


async def on_recording(session: AsyncSession, ctx: Ctx, p: dict[str, str], now: datetime | None = None) -> str:
    now = now or utcnow()
    await _mark(session, "recording", now)
    call = await _call(session, p.get("CallSid"))
    url = str(p.get("RecordingUrl") or "")
    if call is None or not url.startswith(ctx.config.twilio_api_url + "/"):
        return "ignored"
    call.recording_url = url[:1000]
    if quo.is_missed(call):
        secs = _int(p.get("RecordingDuration"))
        call.summary = f"Ovozli xabar qoldirdi ({secs} soniya)" if secs else call.summary
    call.updated_at = now
    return "recording"


async def on_status(session: AsyncSession, ctx: Ctx, p: dict[str, str], now: datetime | None = None) -> str:
    """Qo'ng'iroq butunlay tugadi (raqam / TwiML App «Status callback»): yakunlanmagan bo'lsa — yakunlaymiz."""
    now = now or utcnow()
    await _mark(session, "status", now)
    call = await _call(session, p.get("CallSid"))
    if call is None or call.completed_at is not None:
        return "ok"
    st = str(p.get("CallStatus") or "completed")
    if call.status == "in-progress":
        dur = max(0, int((now - (call.answered_at or now)).total_seconds()))
        await _finish(session, ctx, call, "completed", dur, now)
    else:  # jiringlayotganda qo'ng'iroq qiluvchi qo'yib qo'ydi
        await _finish(session, ctx, call, "no-answer" if call.direction == "incoming" else
                      ("canceled" if st == "completed" else st), 0, now)
    return "finished"


async def _finish(session: AsyncSession, ctx: Ctx, call: PhoneCall, status: str, duration: int,
                  now: datetime) -> None:
    first = call.completed_at is None
    call.status = status[:20]
    call.duration_s = max(int(duration or 0), int(call.duration_s or 0))
    if call.duration_s and call.answered_at is None:
        call.answered_at = now - timedelta(seconds=call.duration_s)
    call.completed_at = call.completed_at or now
    call.updated_at = now
    if call.student_id is None and call.client_number:
        st = await phones.find_student(session, call.client_number)
        call.student_id = st.id if st else None
    await session.flush()
    if first:
        student = await session.get(User, call.student_id) if call.student_id else None
        staff = await session.get(User, call.staff_id) if call.staff_id else None
        await quo.after_call(session, ctx, call, student, staff, now, via="Twilio")


def _int(v: Any) -> int:
    try:
        return max(0, int(float(v)))
    except (TypeError, ValueError):
        return 0


# ================================================================ yozuvni tinglash (imzoli havola)
def recording_link(ctx: Ctx, call_id: int) -> str:
    from ..webapp.room import sign

    return f"/app/callrec/{call_id}?k=" + quote(sign(ctx.config.bot_token, "callrec", str(call_id), ttl=REC_TTL))


def link_for(ctx: Ctx, call: PhoneCall) -> str | None:
    from . import ringcentral as rc
    from . import voiceagent

    url = call.recording_url or ""
    if voiceagent.is_recording(ctx, url):  # ovozli yordamchi suhbati (ElevenLabs)
        return recording_link(ctx, call.id) if ctx.config.elevenlabs_api_key else None
    if rc.is_recording(ctx, url):  # RingCentral yozuvi ham token bilan olinadi — xuddi shu imzoli havola orqali
        return recording_link(ctx, call.id) if ctx.config.ringcentral_enabled else None
    if url.startswith(ctx.config.twilio_api_url + "/"):
        return recording_link(ctx, call.id) if ctx.config.twilio_enabled else None
    return url or None


async def fetch_recording(ctx: Ctx, url: str) -> bytes | None:
    cfg = ctx.config
    auth = aiohttp.BasicAuth(cfg.twilio_account_sid or "", cfg.twilio_auth_token or "")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as http, \
            http.get(url + ".mp3", auth=auth) as r:
        if r.status != 200:
            log.warning("twilio: yozuv olinmadi (%s)", r.status)
            return None
        return await r.read()


# ================================================================ Twilio REST (sozlash va tekshirish)
class TwilioError(Exception):
    pass


async def _api(ctx: Ctx, method: str, path: str, data: dict | None = None, params: dict | None = None) -> dict:
    cfg = ctx.config
    url = f"{cfg.twilio_api_url}/2010-04-01/Accounts/{cfg.twilio_account_sid}{path}"
    auth = aiohttp.BasicAuth(cfg.twilio_account_sid or "", cfg.twilio_auth_token or "")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http, \
            http.request(method, url, auth=auth, data=data, params=params) as r:
        try:
            body = await r.json(content_type=None)
        except ValueError:
            body = {}
        if r.status == 401:
            raise TwilioError("Twilio kalitlari noto'g'ri (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN)")
        if r.status >= 400:
            raise TwilioError(f"Twilio xatosi {r.status}: {(body or {}).get('message') or ''}".strip())
        return body if isinstance(body, dict) else {}


def urls(ctx: Ctx) -> dict[str, str]:
    b = base_url(ctx)
    return {"voice": f"{b}/webhooks/twilio/voice", "incoming": f"{b}/webhooks/twilio/incoming",
            "status": f"{b}/webhooks/twilio/status"}


async def _number(ctx: Ctx) -> dict | None:
    res = await _api(ctx, "GET", "/IncomingPhoneNumbers.json", params={"PhoneNumber": ctx.config.twilio_number})
    nums = res.get("incoming_phone_numbers") or []
    return nums[0] if nums else None


async def setup(session: AsyncSession, ctx: Ctx) -> dict:
    """«Avtomatik sozlash»: TwiML App yaratadi/yangilaydi va raqamning kiruvchi qo'ng'iroq manzilini qo'yadi."""
    if not ctx.config.twilio_enabled:
        raise TwilioError("Avval .env ga TWILIO_* kalitlarini yozing")
    if not base_url(ctx).startswith("https://"):
        raise TwilioError("PUBLIC_BASE_URL https:// bilan bo'lishi kerak (domen ulangan bo'lsin)")
    u = urls(ctx)
    app_data = {"FriendlyName": "Lisan Academy panel", "VoiceUrl": u["voice"], "VoiceMethod": "POST",
                "StatusCallback": u["status"], "StatusCallbackMethod": "POST"}
    sid = await app_sid(session, ctx)
    if sid:
        await _api(ctx, "POST", f"/Applications/{sid}.json", data=app_data)
    else:
        sid = (await _api(ctx, "POST", "/Applications.json", data=app_data)).get("sid")
        if not sid:
            raise TwilioError("TwiML App yaratilmadi")
        await put_setting(session, APP_KEY, sid)
    num = await _number(ctx)
    if num is None:
        raise TwilioError(f"{ctx.config.twilio_number} raqami bu Twilio hisobida topilmadi (TWILIO_NUMBER)")
    await _api(ctx, "POST", f"/IncomingPhoneNumbers/{num['sid']}.json", data={
        "VoiceUrl": u["incoming"], "VoiceMethod": "POST", "StatusCallback": u["status"],
        "StatusCallbackMethod": "POST", "VoiceApplicationSid": ""})
    return {"app_sid": sid, "number": num.get("phone_number")}


async def check(session: AsyncSession, ctx: Ctx) -> dict:
    """Hisob, raqam va TwiML App holati; noto'g'ri sozlamalar ro'yxati."""
    acc = await _api(ctx, "GET", ".json")
    problems: list[str] = []
    if acc.get("status") != "active":
        problems.append(f"Twilio hisobi faol emas: {acc.get('status')}")
    if acc.get("type") == "Trial":
        problems.append("Hisob sinov rejimida: faqat tasdiqlangan raqamlarga qo'ng'iroq qilinadi — Upgrade qiling")
    u = urls(ctx)
    num = await _number(ctx)
    if num is None:
        problems.append(f"{ctx.config.twilio_number} raqami bu hisobda yo'q")
    else:
        if not (num.get("capabilities") or {}).get("voice", True):
            problems.append("Raqam ovozli qo'ng'iroqni qo'llamaydi")
        if num.get("voice_application_sid") or num.get("voice_url") != u["incoming"]:
            problems.append("Raqamning kiruvchi qo'ng'iroq manzili sozlanmagan — «Avtomatik sozlash» ni bosing")
    sid = await app_sid(session, ctx)
    if not sid:
        problems.append("TwiML App yo'q — «Avtomatik sozlash» ni bosing")
    else:
        app = await _api(ctx, "GET", f"/Applications/{sid}.json")
        if app.get("voice_url") != u["voice"]:
            problems.append("TwiML App manzili mos emas — «Avtomatik sozlash» ni bosing")
    return {"account": acc.get("friendly_name"), "type": acc.get("type"), "problems": problems,
            "number": (num or {}).get("phone_number")}


async def status(session: AsyncSession, ctx: Ctx) -> dict:
    cfg = ctx.config
    keys = {"TWILIO_ACCOUNT_SID": cfg.twilio_account_sid, "TWILIO_AUTH_TOKEN": cfg.twilio_auth_token,
            "TWILIO_API_KEY": cfg.twilio_api_key, "TWILIO_API_SECRET": cfg.twilio_api_secret,
            "TWILIO_NUMBER": cfg.twilio_number}
    return {"enabled": cfg.twilio_enabled, "missing": [k for k, v in keys.items() if not v],
            "number": cfg.twilio_number, "record": cfg.twilio_record, "app_sid": bool(await app_sid(session, ctx)),
            "https": base_url(ctx).startswith("https://"), "urls": urls(ctx) if base_url(ctx) else None,
            "last": await get_setting(session, LAST_KEY, None)}


async def token_for(session: AsyncSession, ctx: Ctx, user: User) -> dict:
    cfg = ctx.config
    if not cfg.twilio_enabled or not can(user, "calls.use"):
        return {"enabled": False}
    app = await app_sid(session, ctx)
    if not app:
        return {"enabled": True, "ready": False, "error": "Twilio hali sozlanmagan: Sozlamalar → «Avtomatik sozlash»"}
    ident = identity(user)
    return {"enabled": True, "ready": True, "identity": ident, "ttl": TOKEN_TTL, "number": cfg.twilio_number,
            "token": access_token(cfg.twilio_account_sid or "", cfg.twilio_api_key or "", cfg.twilio_api_secret or "",
                                  app, ident)}
