"""RingCentral — IP telefoniya.

Ikki qism, ikkalasi ham o'z kaliti bilan (faqat serverdagi ``.env`` da):

1. **Server** (``RINGCENTRAL_CLIENT_ID``, ``RINGCENTRAL_CLIENT_SECRET``, ``RINGCENTRAL_JWT``). Har daqiqada kompaniya
   qo'ng'iroqlar jurnali o'qiladi (``/restapi/v1.0/account/~/call-log``) va ``PhoneCall`` jadvaliga tushadi: lid kartasi,
   CRM tarixi, «birinchi aloqa» va sotuv statistikasi shundan ishlaydi. Javobsiz kiruvchi qo'ng'iroq — 15 daqiqalik vazifa.
   Yozuv (recording) RingCentral'da turadi: tinglanganda server o'z tokeni bilan olib beradi.
2. **Panel va botdagi ilova** (``RINGCENTRAL_WIDGET_CLIENT_ID``). RingCentral'ning rasmiy telefon oynasi (Embeddable) ochiladi:
   xodim o'z RingCentral logini bilan kiradi, raqam bosilsa — qo'ng'iroq ketadi, kiruvchi qo'ng'iroq shu yerda jiringlaydi.

Token: ``POST /restapi/oauth/token`` (Basic: client id + secret), ``grant_type=…:jwt-bearer``, ``assertion=<JWT>``.
Birinchi ulanishda oxirgi 30 kun tarix sifatida olinadi — ular bo'yicha vazifa ham, yangi lid ham ochilmaydi.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote, unquote, urlencode, urlsplit

import aiohttp
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import UTC, utcnow
from ..models import PhoneCall, Role, User
from . import phones, quo
from .core import Ctx, audit, get_setting, notify_roles, put_setting, wake
from .perms import can, own_leads

log = logging.getLogger(__name__)

PREFIX = "rc:"  # PhoneCall.quo_id va PhoneCall.quo_user_id boshida — boshqa telefoniyadan ajratadi
STATE_KEY = "ringcentral_state"  # {"since", "ok_at", "error", "error_at", "warned", "users_at"}
USERS_KEY = quo.RC_USERS_KEY  # {"<extension id>": {"name", "ext", "staff_id"}}
GRANT = "urn:ietf:params:oauth:grant-type:jwt-bearer"
WIDGET = "https://apps.ringcentral.com/integration/ringcentral-embeddable/latest/app.html"
FIRST_DAYS = 30  # birinchi ulanishda shuncha kunlik tarix olinadi
OVERLAP = timedelta(hours=6)  # har safar shuncha orqadan: davom etgan qo'ng'iroq va kechikib tayyor bo'ladigan yozuv uchun
PER_PAGE, MAX_PAGES = 250, 20
EVERY = 60  # jurnal shuncha soniyada bir o'qiladi
SOON_EVERY, SOON_FOR = 20, 300  # suhbat hozirgina tugagan: yozuvi chiqquncha tez-tez (RingCentral chegarasidan ancha kam)
TASK_FRESH = timedelta(hours=12)  # server o'chiq turgan bo'lsa — eski javobsiz qo'ng'iroqlarga vazifa ochilmaydi
WARN_AFTER = timedelta(minutes=30)
TECH = (Role.OWNER, Role.FINANCE, Role.DEVELOPER)

ANSWERED = {"accepted", "call connected"}
SKIP = {"in progress", "stopped", "answered elsewhere", "blocked", "phone login", "received", "sent"}
OUT_STATUS = {"busy": "busy", "wrong number": "wrong-number", "no answer": "no-answer", "hang up": "no-answer",
              "voicemail": "voicemail", "rejected": "rejected", "declined": "rejected"}


class RcError(RuntimeError):
    """RingCentral javobi: matn panelda ko'rinadi. ``wait`` — shuncha soniya so'ralmaydi (limit yoki noto'g'ri kalit)."""

    def __init__(self, text: str, wait: int = 0) -> None:
        super().__init__(text)
        self.wait = wait


# ================================================================ API
def _mem(ctx: Ctx) -> dict:
    return ctx.extra.setdefault("ringcentral", {})


def _host_ok(ctx: Ctx, url: str) -> bool:
    """Token faqat RingCentral'ning o'ziga yuboriladi (yozuv manzili javobdan keladi — tekshirmasdan ishonilmaydi)."""
    u, own = urlsplit(url), urlsplit(ctx.config.ringcentral_server_url)
    if (u.scheme, u.netloc) == (own.scheme, own.netloc):
        return True
    host = (u.hostname or "").lower()
    return u.scheme == "https" and u.username is None and (host == "ringcentral.com" or host.endswith(".ringcentral.com"))


def _reason(status: int, body: Any) -> str:
    """RingCentral xatosi → nima qilish kerakligi (o'zbekcha)."""
    b = body if isinstance(body, dict) else {}
    code = str(b.get("error") or b.get("errorCode") or "")
    text = str(b.get("error_description") or b.get("message") or "")[:200]
    perm = re.search(r"\[(\w+)\]", text)
    if perm and "application" in text.lower():
        return f"RingCentral ilovasida «{perm[1]}» ruxsati yo'q — Developer Console → ilova → Settings → Security → qo'shing"
    if perm:
        return (f"JWT egasida «{perm[1]}» huquqi yo'q — JWT ni Super Admin (Administrator) foydalanuvchi yaratsin, "
                "aks holda faqat o'z qo'ng'iroqlari ko'rinadi")
    if code == "invalid_client":
        return "Client ID yoki Client Secret noto'g'ri (RINGCENTRAL_CLIENT_ID / RINGCENTRAL_CLIENT_SECRET)"
    if code == "unauthorized_client":
        return "Ilovada JWT yoqilmagan — Developer Console → ilova → Settings → Auth → «JWT auth flow» ni belgilang"
    if code in ("invalid_grant", "invalid_request"):
        return ("RINGCENTRAL_JWT qabul qilinmadi: eskirgan, o'chirilgan yoki boshqa ilova uchun yaratilgan. "
                "Developer Console → Credentials → yangi JWT oling" + (f" ({text})" if text else ""))
    return f"RingCentral javobi: HTTP {status}" + (f" — {text or code}" if text or code else "")


async def _json(r: aiohttp.ClientResponse) -> dict:
    try:
        d = await r.json(content_type=None)
    except ValueError:
        d = None
    return d if isinstance(d, dict) else {}


def _limited(r: aiohttp.ClientResponse) -> RcError:
    raw = r.headers.get("Retry-After", "")
    return RcError("RingCentral so'rovlar chegarasi — biroz kutib o'zi davom etadi", wait=int(raw) if raw.isdigit() else 60)


async def _token(ctx: Ctx, http: aiohttp.ClientSession, fresh: bool = False) -> str:
    cfg, mem = ctx.config, _mem(ctx)
    if not cfg.ringcentral_enabled:
        raise RcError("RingCentral kalitlari yozilmagan — serverdagi .env fayliga RINGCENTRAL_* ni qo'shing")
    if not fresh and mem.get("token") and mem["exp"] > time.monotonic():
        return mem["token"]
    auth = aiohttp.BasicAuth(cfg.ringcentral_client_id or "", cfg.ringcentral_client_secret or "")
    async with http.post(cfg.ringcentral_server_url + "/restapi/oauth/token", auth=auth,
                         data={"grant_type": GRANT, "assertion": cfg.ringcentral_jwt}) as r:
        if r.status == 429:
            raise _limited(r)
        body = await _json(r)
        if r.status >= 400 or not body.get("access_token"):
            mem.pop("token", None)
            raise RcError(_reason(r.status, body), wait=900 if r.status < 500 else 60)  # noto'g'ri kalit bilan urinavermaymiz
    ttl = int(body.get("expires_in") or 3600)
    mem.update(token=str(body["access_token"]), exp=time.monotonic() + max(60, ttl - 120))
    return mem["token"]


async def _get(ctx: Ctx, http: aiohttp.ClientSession, path: str, params: list[tuple[str, str]] | None = None) -> dict:
    url = ctx.config.ringcentral_server_url + "/restapi/v1.0/account/~" + path
    for attempt in (0, 1):
        tok = await _token(ctx, http, fresh=attempt > 0)
        async with http.get(url, params=params, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"}) as r:
            if r.status == 401 and not attempt:
                continue  # token muddatidan oldin bekor qilingan — bir marta yangisi olinadi
            if r.status == 429:
                raise _limited(r)
            body = await _json(r)
            if r.status >= 400:
                raise RcError(_reason(r.status, body), wait=300 if r.status < 500 else 0)
            return body
    raise RcError("RingCentral tokenni qabul qilmadi", wait=300)


def _http(total: int = 30) -> aiohttp.ClientSession:
    return aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=total))


# ================================================================ jurnal yozuvini o'qish
def _time(v: Any) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return d.astimezone(UTC).replace(tzinfo=None) if d.tzinfo else d


def _dict(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def _phone(party: Any) -> str | None:
    """RingCentral raqamni turlicha beradi: 18661234567, +18661234567, (866)123-4567 → +18661234567."""
    raw = str(_dict(party).get("phoneNumber") or "")
    d = phones.digits(raw)
    if len(d) == 10 and not raw.strip().startswith("+"):
        d = "1" + d  # AQSh raqami, mamlakat kodisiz
    return "+" + d if len(d) >= 7 else None


def _ids(rec: dict, incoming: bool) -> list[str]:
    """Qo'ng'iroqda gaplashgan RingCentral foydalanuvchisi (nomzodlar, eng ishonchlisi oldinda)."""
    side = "to" if incoming else "from"
    out: list[Any] = []
    if incoming:  # umumiy raqam yoki navbat orqali kelgan: kim ko'targani «leg» larda
        for leg in reversed([x for x in rec.get("legs") or [] if isinstance(x, dict)]):
            if str(leg.get("result") or "").lower() in ANSWERED:
                out += [_dict(leg.get("extension")).get("id"), _dict(leg.get("to")).get("extensionId")]
    out += [_dict(rec.get(side)).get("extensionId"), _dict(rec.get("extension")).get("id")]
    return list(dict.fromkeys(str(x) for x in out if x))


def parse(rec: Any) -> dict | None:
    """Jurnaldagi bitta yozuv → bizdagi qo'ng'iroq. Faks, ichki va hali tugamagan qo'ng'iroqlar — None."""
    if not isinstance(rec, dict) or rec.get("type") not in (None, "Voice") or rec.get("deleted"):
        return None
    result = str(rec.get("result") or "").strip().lower()
    if rec.get("finished") is False or result in SKIP:
        return None
    incoming = rec.get("direction") == "Inbound"
    client, ours = _phone(rec.get("from" if incoming else "to")), _phone(rec.get("to" if incoming else "from"))
    key = str(rec.get("telephonySessionId") or rec.get("sessionId") or rec.get("id") or "")
    at = _time(rec.get("startTime"))
    other = _dict(rec.get("from" if incoming else "to"))
    if not key or at is None or client is None or other.get("extensionId"):
        return None  # ichki raqam (hamkasblar o'zaro) yoki raqami yashirin
    answered = result in ANSWERED
    try:
        dur = max(0, int(float(rec.get("duration") or 0)))
    except (TypeError, ValueError):
        dur = 0
    status = "completed" if answered else ("voicemail" if "voicemail" in result else "missed") if incoming \
        else OUT_STATUS.get(result, "failed")
    return {"key": (PREFIX + key)[:64], "direction": "incoming" if incoming else "outgoing", "client": client, "ours": ours,
            "at": at, "end": at + timedelta(seconds=dur), "answered": answered, "status": status,
            "duration": dur if answered else 0, "users": _ids(rec, incoming),
            "recording": str(_dict(rec.get("recording")).get("contentUri") or "")[:1000] or None}


def merge(items: Iterable[dict]) -> list[dict]:
    """Bitta qo'ng'iroq bir nechta xodimda jiringlasa jurnalda bir nechta yozuv bo'ladi — bittaga yig'iladi."""
    best: dict[str, dict] = {}
    for x in items:
        cur = best.get(x["key"])
        if cur is None:
            best[x["key"]] = dict(x)
            continue
        a, b = (x, cur) if (x["answered"], x["duration"]) > (cur["answered"], cur["duration"]) else (cur, x)
        best[x["key"]] = {**a, "recording": a["recording"] or b["recording"],
                          "users": a["users"] if a["answered"] else list(dict.fromkeys(a["users"] + b["users"]))}
    return sorted(best.values(), key=lambda x: x["at"])


# ================================================================ xodimlar
async def _load_users(ctx: Ctx, http: aiohttp.ClientSession) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for page in range(1, 6):
        d = await _get(ctx, http, "/extension", [("type", "User"), ("type", "DigitalUser"), ("status", "Enabled"),
                                                  ("status", "NotActivated"), ("perPage", "200"), ("page", str(page))])
        for x in d.get("records") or []:
            if isinstance(x, dict) and x.get("id"):
                out[str(x["id"])] = {"name": str(x.get("name") or x.get("extensionNumber") or x["id"])[:120],
                                     "ext": str(x.get("extensionNumber") or "")[:20] or None}
        if page >= int(_dict(d.get("paging")).get("totalPages") or 1):
            break
    return out


async def _save_users(session: AsyncSession, found: dict[str, dict]) -> dict[str, dict]:
    """Ro'yxat yangilanadi, bog'lanish saqlanadi; ismi bir xil xodim o'zi bog'lanadi."""
    old = dict(await get_setting(session, USERS_KEY, {}) or {})
    staff = {u.full_name.strip().casefold(): u.id for u in await session.scalars(
        select(User).where(User.role.in_(Role.STAFF), User.is_active.is_(True)))}
    new = {}
    for k, v in found.items():
        prev = old.get(k)
        new[k] = {**v, "staff_id": prev.get("staff_id") if prev else staff.get(v["name"].strip().casefold())}
    if new != old:
        await put_setting(session, USERS_KEY, new)
    return new


async def map_user(session: AsyncSession, actor: User, ext_id: str, staff_id: int | None) -> None:
    users = dict(await get_setting(session, USERS_KEY, {}) or {})
    if ext_id not in users:
        raise ValueError("RingCentral foydalanuvchisi topilmadi — «Ulanishni tekshirish» ni bosing")
    if staff_id is not None:
        u = await session.get(User, staff_id)
        if u is None or u.role not in Role.STAFF:
            raise ValueError("Xodim topilmadi")
    users[ext_id] = {**users[ext_id], "staff_id": staff_id}
    await put_setting(session, USERS_KEY, users, actor)
    for c in await session.scalars(select(PhoneCall).where(PhoneCall.quo_user_id == PREFIX + ext_id)):
        c.staff_id = staff_id  # avvalgi qo'ng'iroqlar ham
    await audit(session, actor, "ringcentral.map_user", "user", staff_id, {"extension": ext_id})


# ================================================================ sinxronlash
async def _fetch_log(ctx: Ctx, http: aiohttp.ClientSession, since: datetime) -> list[dict]:
    out: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        d = await _get(ctx, http, "/call-log", [("view", "Detailed"), ("type", "Voice"), ("dateFrom", since.isoformat(timespec="seconds") + "Z"),
                                                 ("perPage", str(PER_PAGE)), ("page", str(page))])
        recs = d.get("records") or []
        out += [p for p in map(parse, recs) if p]
        pages = _dict(d.get("paging")).get("totalPages")
        if not recs or (page >= int(pages) if pages else len(recs) < PER_PAGE):
            break
    else:
        log.warning("ringcentral: %s sahifadan keyin to'xtatildi", MAX_PAGES)
    return merge(out)


async def _store(session: AsyncSession, ctx: Ctx, items: list[dict], users: dict[str, dict], history_before: datetime,
                 now: datetime) -> int:
    if not items:
        return 0
    have: dict[str, PhoneCall] = {}
    keys = [x["key"] for x in items]
    for i in range(0, len(keys), 400):
        have |= {c.quo_id: c for c in await session.scalars(select(PhoneCall).where(PhoneCall.quo_id.in_(keys[i:i + 400])))}
    index = await phones.student_index(session)
    n = 0
    for x in items:
        call = have.get(x["key"])
        created = call is None
        if call is None:
            call = PhoneCall(quo_id=x["key"], started_at=x["at"], duration_s=0)
            session.add(call)
            n += 1
        elif call.answered_at is not None and not x["answered"]:
            continue  # avval «javob berilgan» deb yozilgan — jiringlagan boshqa telefon yozuvi uni buzmasin
        call.direction, call.client_number, call.our_number = x["direction"], x["client"][:40], (x["ours"] or "")[:40] or None
        call.status, call.duration_s = x["status"], x["duration"]
        call.answered_at, call.completed_at = x["at"] if x["answered"] else None, x["end"]
        if x["recording"] and not call.recording_url:
            _mem(ctx)["fresh"] = True  # yangi yozuv: tahlil navbatini kutmaydi
        call.recording_url = x["recording"] or call.recording_url
        ext = next((u for u in x["users"] if u in users), None)
        if ext:
            call.quo_user_id = PREFIX + ext
            call.staff_id = users[ext].get("staff_id") or call.staff_id
        if call.student_id is None:
            call.student_id = index.get(phones.tail(x["client"]) or "")
        call.updated_at = now
        await session.flush()
        if created and x["at"] >= max(history_before, now - TASK_FRESH):
            student = await session.get(User, call.student_id) if call.student_id else None
            staff = await session.get(User, call.staff_id) if call.staff_id else None
            await quo.after_call(session, ctx, call, student, staff, now, via="RingCentral")
    return n


async def sync(ctx: Ctx, now: datetime | None = None, force: bool = False) -> dict:
    """Jurnalni o'qib bazaga yozadi. O'z sessiyasida va navbat bilan: panel tugmasi va fon ishi to'qnashmaydi."""
    if not ctx.config.ringcentral_enabled:
        return {"ok": False, "off": True}
    now = now or utcnow()
    mem = _mem(ctx)
    async with mem.setdefault("lock", asyncio.Lock()):
        if not force and mem.get("pause", 0) > time.monotonic():
            return {"ok": False, "paused": True}
        async with ctx.sessionmaker() as session:
            state = dict(await get_setting(session, STATE_KEY, {}) or {})
            users = dict(await get_setting(session, USERS_KEY, {}) or {})
        ok_at = _time(state["ok_at"]) if state.get("ok_at") else None
        first = _time(state["since"]) if state.get("since") else None
        since = min(ok_at, now) - OVERLAP if ok_at else now - timedelta(days=FIRST_DAYS)
        stale = not users or not state.get("users_at") or (now - (_time(state["users_at"]) or now)) > timedelta(hours=24)
        err: RcError | None = None
        found: dict[str, dict] | None = None
        items: list[dict] = []
        try:
            async with _http() as http:
                if stale:
                    found = await _load_users(ctx, http)
                items = await _fetch_log(ctx, http, since)
        except RcError as e:
            err = e
        except (aiohttp.ClientError, TimeoutError) as e:
            err = RcError(f"RingCentral bilan aloqa yo'q ({type(e).__name__})")
        async with ctx.sessionmaker() as session:
            if err is not None:
                mem["pause"] = time.monotonic() + err.wait
                bad = _time(state["error_at"]) if state.get("error_at") else None
                state |= {"error": str(err)[:300], "error_at": state.get("error_at") or _iso(now)}
                if bad and now - bad >= WARN_AFTER and not state.get("warned"):
                    state["warned"] = True
                    await notify_roles(session, TECH, "☎️ <b>RingCentral qo'ng'iroqlari o'qilmayapti</b>\n"
                                       f"{str(err)[:300].replace('<', '&lt;')}\nPanel → Sozlamalar → IP telefoniya",
                                       dedup=f"rc:err:{bad:%Y%m%d%H%M}")
                await put_setting(session, STATE_KEY, state)
                await session.commit()
                return {"ok": False, "error": str(err)}
            mem.pop("pause", None)
            if found is not None:
                users = await _save_users(session, found)
                state["users_at"] = _iso(now)
            n = await _store(session, ctx, items, users, first or now, now)
            state |= {"since": state.get("since") or _iso(now), "ok_at": _iso(now)}
            for k in ("error", "error_at", "warned"):
                state.pop(k, None)
            await put_setting(session, STATE_KEY, state)
            await session.commit()
        if mem.pop("fresh", False):
            wake(ctx, "callai").set()
    return {"ok": True, "new": n, "seen": len(items), "history": first is None}


async def job(session: AsyncSession, ctx: Ctx, now: datetime) -> None:
    await sync(ctx, now)


def call_ended(ctx: Ctx) -> None:
    """Panel yoki ilovadagi telefon oynasida suhbat tugadi: keyingi 5 daqiqa jurnal tez-tez o'qiladi."""
    mem, now = _mem(ctx), time.monotonic()
    soon = mem.get("soon", 0) > now
    mem["soon"] = now + SOON_FOR
    if not soon:
        wake(ctx, "ringcentral").set()


def every(ctx: Ctx) -> int:
    return SOON_EVERY if _mem(ctx).get("soon", 0) > time.monotonic() else EVERY


async def history_before(session: AsyncSession) -> datetime | None:
    """Shundan oldingi RingCentral qo'ng'iroqlari — ulanishdan avvalgi tarix (CRM'da yangi lid ochilmaydi)."""
    since = (await get_setting(session, STATE_KEY, {}) or {}).get("since")
    return _time(since) if since else None


# ================================================================ yozuvni tinglash
def is_recording(ctx: Ctx, url: str | None) -> bool:
    return bool(url) and "/restapi/" in urlsplit(url or "").path and _host_ok(ctx, url or "")


def _audio(r: aiohttp.ClientResponse) -> str:
    return "audio/wav" if "wav" in (r.content_type or "") else "audio/mpeg"


async def fetch_recording(ctx: Ctx, url: str) -> tuple[bytes, str] | None:
    if not ctx.config.ringcentral_enabled or not is_recording(ctx, url):
        return None
    try:
        async with _http(90) as http:
            for attempt in (0, 1):
                tok = await _token(ctx, http, fresh=attempt > 0)
                async with http.get(url, headers={"Authorization": f"Bearer {tok}"}, allow_redirects=False) as r:
                    if r.status == 401 and not attempt:
                        continue
                    to = r.headers.get("Location", "") if r.status in (301, 302, 303, 307, 308) else ""
                    if to.startswith("https://"):  # vaqtinchalik fayl manzili — tokensiz olinadi
                        async with http.get(to) as f:
                            return (await f.read(), _audio(f)) if f.status == 200 else None
                    if r.status != 200:
                        log.warning("ringcentral: yozuv olinmadi (%s)", r.status)
                        return None
                    return await r.read(), _audio(r)
    except (RcError, aiohttp.ClientError, TimeoutError) as e:
        log.warning("ringcentral: yozuv: %s", type(e).__name__)
    return None


# ================================================================ panel
def _iso(d: datetime | None) -> str | None:
    return d.isoformat(timespec="seconds") + "Z" if d else None


def widget_for(ctx: Ctx, user: User) -> dict | None:
    """Paneldagi telefon oynasi: raqamni ko'ra oladigan xodimlar uchun. Client ID — maxfiy emas (sirsiz, PKCE ilova)."""
    cid = ctx.config.ringcentral_widget_client_id
    if not cid or not can(user, "calls.use"):
        return None
    q = {"clientId": cid, "appServer": ctx.config.ringcentral_server_url, "defaultCallWith": "browser", "disableGlip": "true",
         "disableMeeting": "true"}
    out = {"provider": "ringcentral", "src": f"{WIDGET}?{urlencode(q, quote_via=quote)}", "origin": "https://apps.ringcentral.com",
           "app_src": None}
    if back := login_redirect(ctx):  # botdagi ilova: Telegram ichida yangi oyna ochilmaydi — kirish brauzerda bo'ladi
        q |= {"disableLoginPopup": "1", "redirectUri": back, "enableAudioInitPrompt": "1"}
        out["app_src"] = f"{WIDGET}?{urlencode(q, quote_via=quote)}"
    return out


# ================================================================ botdagi ilovada RingCentral'ga kirish
# Vidjet kirish manzilini beradi (PKCE) → ilova uni brauzerda ochadi → RingCentral shu serverga qaytaradi → ilova natijani olib,
# vidjetga uzatadi. Parol va token bizga kelmaydi: kod vidjetdagi maxfiy kalitsiz (code_verifier) hech narsaga yaramaydi.
LOGIN_PATH = "/app/rc/callback"
LOGIN_TTL = 600
_STATE_RE = re.compile(r"[A-Za-z0-9+/=_.~-]{16,1000}")


def login_redirect(ctx: Ctx) -> str | None:
    base = (ctx.config.public_base_url or "").rstrip("/")
    return base + LOGIN_PATH if base.startswith("https://") else None


def _state(raw: object) -> str:
    """Bir xil holatga keltiriladi: qiymat ichida %3D bor, brauzer va RingCentral uni turlicha kodlab qaytarishi mumkin."""
    s = unquote(str(raw or "")).replace(" ", "+")
    return s if _STATE_RE.fullmatch(s) else ""


def _logins(ctx: Ctx) -> dict[str, dict]:
    all_ = ctx.extra.setdefault("ringcentral_logins", {})
    now = time.monotonic()
    for k in [k for k, v in all_.items() if v["until"] < now]:
        del all_[k]
    return all_


def login_start(ctx: Ctx, user: User, state: object) -> None:
    s, all_ = _state(state), _logins(ctx)
    if not s or not login_redirect(ctx):
        raise ValueError("RingCentral'ga kirishni boshlab bo'lmadi — ilovani qayta oching")
    if s in all_ and all_[s]["user_id"] != user.id:
        raise PermissionError("Bu kirish boshqa xodim tomonidan boshlangan")
    for k in [k for k, v in all_.items() if v["user_id"] == user.id]:  # bir xodim — bitta kirish
        del all_[k]
    all_[s] = {"user_id": user.id, "name": user.full_name, "until": time.monotonic() + LOGIN_TTL, "back": None, "ok": False}


def login_back(ctx: Ctx, query: Mapping[str, str]) -> dict | None:
    """RingCentral brauzerda qaytardi. Natija xodim tugmani bosgandan keyingina ilovaga beriladi (login_confirm)."""
    s = _state(query.get("state"))
    row = _logins(ctx).get(s) if s else None
    if row is None or row["ok"]:
        return None
    keep = {k: str(query[k])[:2000] for k in ("code", "error", "error_description", "expires_in", "endpoint_id") if query.get(k)}
    for k in ("token_uri", "discovery_uri"):  # kod faqat RingCentral manziliga yuborilsin
        if query.get(k) and _host_ok(ctx, str(query[k])):
            keep[k] = str(query[k])[:500]
    if "code" not in keep and "error" not in keep:
        return None
    row["back"] = f"{login_redirect(ctx)}?{urlencode(keep, quote_via=quote)}"
    row["at"] = time.monotonic()
    return {"state": s, "name": row["name"], "error": keep.get("error")}


def login_confirm(ctx: Ctx, state: object) -> bool:
    row = _logins(ctx).get(_state(state))
    if row is None or not row["back"]:
        return False
    row["ok"] = True
    return True


def login_result(ctx: Ctx, user: User, state: object) -> dict:
    s, all_ = _state(state), _logins(ctx)
    row = all_.get(s)
    if row is None or row["user_id"] != user.id:
        return {"gone": True}
    if not row["ok"]:
        return {"wait": True}
    del all_[s]  # bir martalik
    return {"callback": row["back"], "age": int(time.monotonic() - row["at"])}


async def status(session: AsyncSession, ctx: Ctx) -> dict:
    cfg = ctx.config
    keys = {"RINGCENTRAL_CLIENT_ID": cfg.ringcentral_client_id, "RINGCENTRAL_CLIENT_SECRET": cfg.ringcentral_client_secret,
            "RINGCENTRAL_JWT": cfg.ringcentral_jwt}
    state = await get_setting(session, STATE_KEY, {}) or {}
    users = await get_setting(session, USERS_KEY, {}) or {}
    staff = list(await session.scalars(select(User).where(User.role.in_(Role.STAFF), User.is_active.is_(True))
                                       .order_by(User.full_name)))
    calls = int(await session.scalar(select(func.count(PhoneCall.id)).where(
        PhoneCall.quo_id.startswith(PREFIX), PhoneCall.started_at >= utcnow() - timedelta(days=30))) or 0)
    return {"enabled": cfg.ringcentral_enabled, "missing": [k for k, v in keys.items() if not v],
            "widget": bool(cfg.ringcentral_widget_client_id), "app_redirect": login_redirect(ctx), "sandbox": "devtest" in cfg.ringcentral_server_url,
            "ok_at": state.get("ok_at"), "error": state.get("error"), "calls_30d": calls,
            "users": sorted(({"id": k, "name": v.get("name"), "ext": v.get("ext"), "staff_id": v.get("staff_id")}
                             for k, v in users.items()), key=lambda x: str(x["name"]).casefold()),
            "staff": [{"id": u.id, "name": u.full_name} for u in staff]}


async def lookup(session: AsyncSession, ctx: Ctx, user: User, phone: str) -> dict:
    """Kiruvchi qo'ng'iroq: raqam kimniki. Boshqa menejerning lidi bo'lsa — faqat ismi va menejeri ko'rinadi."""
    from . import crm as C

    num = phones.clean(phone)
    out: dict[str, Any] = {"phone": num, "name": None, "lead_id": None, "student_id": None, "manager": None, "note": None}
    if not num:
        return out
    st = await phones.find_student(session, num)
    if st is not None:
        mine = not own_leads(user) or st.sales_id in (None, user.id)
        boss = await session.get(User, st.sales_id) if st.sales_id else None
        out |= {"name": st.full_name, "student_id": st.id if mine else None, "manager": boss.full_name if boss else None}
    contact = await C.find_contact(session, phone=num)
    lead = await C.open_lead_of(session, contact.id) if contact else None
    if contact is not None:
        out["name"] = out["name"] or contact.name or None
    if lead is not None:
        sc = await C.load_schema(session, ctx.tz)
        out["name"] = out["name"] or lead.name
        if C._visible(lead, sc, user, await C.own_only(session)):
            out["lead_id"] = lead.id
        else:
            out["note"] = "Boshqa menejerning lidi"
    return out


async def _probe(ctx: Ctx) -> dict[str, dict]:
    async with _http() as http:
        found = await _load_users(ctx, http)
        await _get(ctx, http, "/call-log", [("view", "Simple"), ("perPage", "1")])
    return found


async def probe(ctx: Ctx) -> int:
    """Diagnostika (``python -m lisanbot.doctor``): bazasiz tekshiruv."""
    return len(await _probe(ctx))


async def check(session: AsyncSession, ctx: Ctx) -> dict:
    """«Ulanishni tekshirish»: kalit, foydalanuvchilar ro'yxati va qo'ng'iroqlar jurnaliga ruxsat."""
    _mem(ctx).pop("token", None)
    try:
        found = await _probe(ctx)
    except (aiohttp.ClientError, TimeoutError) as e:
        raise RcError(f"RingCentral bilan aloqa yo'q ({type(e).__name__})") from e
    _mem(ctx).pop("pause", None)  # kalit tuzatildi — fon ishi kutib o'tirmasin
    users = await _save_users(session, found)
    return {"users": len(users), "mapped": sum(bool(v.get("staff_id")) for v in users.values())}
