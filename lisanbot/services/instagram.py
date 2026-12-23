"""Instagram Direct — bitta token bilan, Facebook sahifasisiz («Instagram API with Instagram Login»).

Meta ilovasida «Generate token» bosiladi → ``.env`` ga ``INSTAGRAM_TOKEN`` yoziladi → qolganini server o'zi qiladi:

* akkauntni taniydi va xabarlarga obuna bo'ladi;
* tokenni har haftada uzaytiradi (Meta uni 60 kunga beradi). Yangilangan nusxa bazada muhrlangan holda turadi —
  bazaning nusxasidan (backup) uni o'qib bo'lmaydi, kalit serverdagi ``.env`` da;
* xabarlar **ikki yo'l** bilan keladi: webhook (darhol; ``/webhooks/meta``) va server suhbatlar ro'yxatini o'zi
  tekshirib turishi (webhook sozlanmagan yoki Meta uni yubormagan bo'lsa ham mijoz yo'qolmaydi). Ikkalasi bir xabarni
  bir marta yozadi;
* ulanish uzilsa — rahbarga Telegram'da xabar, sababi CRM sozlamalarida ham ko'rinadi.

Token hech qayerda ko'rsatilmaydi va xato matnlariga ham tushmaydi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import time
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import UTC, utcnow
from ..models import Role, Setting
from ..textutil import esc
from .core import Ctx, get_setting, notify_developers, notify_roles, put_setting

log = logging.getLogger(__name__)

STATE_KEY = "crm_instagram"  # akkaunt, token muddati, oxirgi xato
POLL_KEY = "crm_instagram_poll"  # qaysi suhbat qachongi holatigacha o'qilgan
HOOK_KEY = "crm_instagram_hook"  # oxirgi webhook (yoki imzosi mos kelmagan so'rov)

TOKEN_DAYS = 60
FIRST_REFRESH = timedelta(hours=25)  # Meta: token kamida 24 soatlik bo'lsa uzaytiriladi
REFRESH_EVERY = timedelta(days=7)
RETRY_AFTER = timedelta(minutes=10)  # token/ruxsat xatosidan keyin Meta'ni bezovta qilmaslik
RECHECK = timedelta(hours=12)  # akkaunt va obuna qayta tekshiriladi
POLL_IDLE = timedelta(minutes=3)  # webhook ishlab turgan bo'lsa shu tezlikda, aks holda har aylanishda (~40 soniya)
HOOK_ALIVE = timedelta(hours=24)
WINDOW = timedelta(hours=24)  # Instagram: mijoz yozganidan keyin 24 soat ichida javob berish mumkin
MAX_BYTES = 1000  # Instagram bitta xabar chegarasi (UTF-8 bayt)
PAGE = 25
MAX_PAGES = 4
SEEN_MAX = 400
DENIED_RETRY = timedelta(minutes=30)


class IgError(Exception):
    """Instagram javobidagi xato. ``kind``: token | blocked | perm | window | user | rate | net | other."""

    def __init__(self, message: str, code: int | None = None, sub: int | None = None, kind: str | None = None):
        super().__init__(message)
        self.code, self.sub = code, sub
        self.kind = kind or _kind(message, code, sub)

    @property
    def text(self) -> str:
        return EXPLAIN.get(self.kind) or f"Instagram: {str(self)[:200]}"


EXPLAIN = {
    "token": "Instagram tokeni eskirgan yoki bekor qilingan — Meta ilovasida «Generate token» bilan yangisini oling va "
             ".env dagi INSTAGRAM_TOKEN ga yozing",
    "blocked": "Meta ilovani bloklagan (API access blocked) — developers.facebook.com → ilova → tepadagi ogohlantirishlar",
    "perm": "Xabarlarga ruxsat yo'q — token olishda «Xabarlarni boshqarish» ruxsati berilmagan yoki Instagram ilovasida "
            "«Разрешить доступ к сообщениям» o'chiq",
    "window": "Mijoz oxirgi marta 24 soatdan ko'proq oldin yozgan — Instagram bunda dasturdan javob yuborishga ruxsat "
              "bermaydi. Instagram ilovasining o'zidan yozing yoki qo'ng'iroq qiling",
    "user": "Bu odamga yozib bo'lmaydi — akkaunti o'chirilgan yoki akademiyani bloklagan",
    "net": "Instagram'ga ulanib bo'lmadi — birozdan keyin qayta urinib ko'ring",
    "rate": "Instagram vaqtincha cheklov qo'ydi — bir necha daqiqadan keyin qayta yuboring",
}


def _kind(message: str, code: int | None, sub: int | None) -> str:
    low = (message or "").casefold()
    if "access blocked" in low or sub == 5258005:
        return "blocked"
    if code in (1, 2):
        return "net"  # Meta: vaqtinchalik nosozlik
    if code == 190 or "access token" in low:
        return "token"
    if sub == 2534022 or "outside of allowed window" in low or "outside the allowed window" in low:
        return "window"
    if code == 551 or sub in (2534014, 1545041) or "cannot be found" in low:
        return "user"
    if code in (4, 17, 32, 613, 80002) or "too many" in low:
        return "rate"
    if code in (3, 10, 200) or "permission" in low:
        return "perm"
    return "other"


def on(ctx: Ctx) -> bool:
    return bool(ctx.config.instagram_token)


# ================================================================ token: muhrlab saqlash va uzaytirish
def _keys(ctx: Ctx) -> tuple[bytes, bytes]:
    root = hashlib.sha256(b"lisan-instagram:" + ctx.config.bot_token.encode()).digest()
    return hmac.new(root, b"enc", hashlib.sha256).digest(), hmac.new(root, b"mac", hashlib.sha256).digest()


def _stream(key: bytes, nonce: bytes, n: int) -> bytes:
    out = b""
    i = 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return out[:n]


def seal(ctx: Ctx, text: str) -> str:
    """Tokenni bazaga yozish uchun muhrlash (HMAC-SHA256 oqimi + imzo). Kalit bazada emas — serverdagi .env da."""
    enc, mac = _keys(ctx)
    raw, nonce = text.encode(), secrets.token_bytes(16)
    body = nonce + bytes(a ^ b for a, b in zip(raw, _stream(enc, nonce, len(raw)), strict=True))
    return base64.urlsafe_b64encode(body + hmac.new(mac, body, hashlib.sha256).digest()).decode()


def unseal(ctx: Ctx, sealed: str | None) -> str | None:
    try:
        raw = base64.urlsafe_b64decode(sealed or "")
    except ValueError:
        return None
    body, tag = raw[:-32], raw[-32:]
    enc, mac = _keys(ctx)
    if len(body) <= 16 or not hmac.compare_digest(hmac.new(mac, body, hashlib.sha256).digest(), tag):
        return None
    nonce, data = body[:16], body[16:]
    return bytes(a ^ b for a, b in zip(data, _stream(enc, nonce, len(data)), strict=True)).decode()


def _src(ctx: Ctx) -> str:
    """.env dagi token almashganini bilish uchun (tokenning o'zi emas, qisqa izi)."""
    return hashlib.sha256((ctx.config.instagram_token or "").encode()).hexdigest()[:16]


async def state(session: AsyncSession, ctx: Ctx) -> dict:
    """Saqlangan holat. ``.env`` ga yangi token yozilgan bo'lsa — eski uzaytirilgan nusxa va xato tashlab yuboriladi."""
    st = dict(await get_setting(session, STATE_KEY) or {})
    if st.get("src") != _src(ctx):
        st = {"src": _src(ctx), "first_at": _iso(utcnow()),
              **{k: st[k] for k in ("user_id", "id", "username") if st.get(k)}}
    return st


async def token(session: AsyncSession, ctx: Ctx, st: dict | None = None) -> str:
    st = st if st is not None else await state(session, ctx)
    return unseal(ctx, st.get("sealed")) or ctx.config.instagram_token or ""


async def _save(session: AsyncSession, key: str, value: Any) -> None:
    """Sozlamani yozish. Bot va tekshiruv (doctor) birinchi marta bir paytda yozsa ham xato chiqmaydi."""
    try:
        async with session.begin_nested():
            await put_setting(session, key, value)
    except IntegrityError:
        await session.get(Setting, key, populate_existing=True)
        await put_setting(session, key, value)


def _iso(d: datetime | None) -> str | None:
    return d.isoformat(timespec="seconds") if d else None


def _z(v: str | None) -> str | None:
    return f"{v}Z" if v else None  # brauzer uchun: UTC


def parse_time(v: Any) -> datetime | None:
    """ISO matn yoki Unix vaqt (soniya / millisoniya) → UTC (naive)."""
    if v in (None, ""):
        return None
    try:
        if isinstance(v, (int, float)) or str(v).isdigit():
            n = float(v)
            return datetime.fromtimestamp(n / 1000 if n > 1e11 else n, UTC).replace(tzinfo=None)
        d = datetime.fromisoformat(str(v))
        return d.astimezone(UTC).replace(tzinfo=None) if d.tzinfo else d
    except (ValueError, OverflowError, OSError):
        return None


# ================================================================ so'rovlar
async def call(ctx: Ctx, method: str, path: str, tok: str, *, params: dict | None = None, json: dict | None = None,
               versioned: bool = True) -> dict:
    """Instagram Graph so'rovi. Xato — ``IgError`` (matnida manzil va token bo'lmaydi)."""
    if not tok:
        raise IgError("INSTAGRAM_TOKEN sozlanmagan", kind="token")
    base = ctx.config.instagram_graph_url.rstrip("/")
    url = f"{base}/{ctx.config.meta_graph_version}/{path.lstrip('/')}" if versioned else f"{base}/{path.lstrip('/')}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s, \
                s.request(method, url, params={**(params or {}), "access_token": tok}, json=json) as r:
            status, data = r.status, await r.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as e:
        raise IgError(f"Instagram'ga ulanib bo'lmadi ({type(e).__name__})", kind="net") from None
    err = data.get("error") if isinstance(data, dict) else None
    if err or status >= 400:
        err = err if isinstance(err, dict) else {}
        kind = "net" if status >= 500 and not err else None
        raise IgError(str(err.get("message") or f"HTTP {status}"), err.get("code"), err.get("error_subcode"), kind)
    return data if isinstance(data, dict) else {}


async def _me(ctx: Ctx, tok: str) -> dict:
    d = await call(ctx, "GET", "me", tok, params={"fields": "user_id,username"})
    if isinstance(d.get("data"), list) and d["data"]:  # hujjatdagi shakl: {"data": [{…}]}
        d = d["data"][0]
    return {"user_id": str(d.get("user_id") or d.get("id") or ""), "id": str(d.get("id") or ""),
            "username": d.get("username") or ""}


async def _refresh(ctx: Ctx, st: dict, tok: str, now: datetime) -> str:
    """Tokenni 60 kunga uzaytiradi. Muvaffaqiyatsiz bo'lsa eski token ishlayveradi — keyinroq yana urinadi."""
    last = parse_time(st.get("refreshed_at"))
    due = last + REFRESH_EVERY if last else (parse_time(st.get("first_at")) or now) + FIRST_REFRESH
    tried = parse_time(st.get("refresh_try"))
    if now < due or (tried and now - tried < timedelta(hours=6)):
        return tok
    st["refresh_try"] = _iso(now)
    try:
        d = await call(ctx, "GET", "refresh_access_token", tok, params={"grant_type": "ig_refresh_token"}, versioned=False)
    except IgError as e:
        st["refresh_error"] = e.text
        log.warning("Instagram tokeni uzaytirilmadi: %s", e)
        return tok
    new = d.get("access_token")
    if not new:
        return tok
    st.update(sealed=seal(ctx, new), refreshed_at=_iso(now), refresh_error=None,
              expires_at=_iso(now + timedelta(seconds=int(d.get("expires_in") or TOKEN_DAYS * 86400))))
    return new


def expires(st: dict) -> datetime | None:
    """Token qachon tugaydi (uzaytirilmagan bo'lsa — .env ga yozilganidan 60 kun hisoblanadi)."""
    return parse_time(st.get("expires_at")) or ((parse_time(st.get("first_at")) or utcnow()) + timedelta(days=TOKEN_DAYS))


# ================================================================ ulash (o'zi va «Tekshirish» tugmasi)
async def connect(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> dict:
    """Akkaunt → xabarlarga obuna → suhbatlarni o'qish. Har qadam natijasi bilan; holat bazaga yoziladi."""
    now = now or utcnow()
    st = await state(session, ctx)
    tok = await token(session, ctx, st)
    steps: list[dict] = []

    def step(title: str, e: IgError | None = None) -> None:
        steps.append({"title": title, "ok": e is None, "error": e.text if e else None,
                      "raw": str(e)[:200] if e and e.kind != "net" else None})

    fail: IgError | None = None
    try:
        me = await _me(ctx, tok)
        if st.get("user_id") and me["user_id"] != st["user_id"]:
            await _save(session, POLL_KEY, None)  # boshqa akkaunt ulandi — eskisining belgilari kerak emas
        st.update(me)
        step(f"Akkaunt: @{me['username']}")
    except IgError as e:
        fail = e
        step("Akkaunt", e)
    if fail is None:
        try:
            await call(ctx, "POST", "me/subscribed_apps", tok, params={"subscribed_fields": "messages"})
            st["subscribed"] = True
            step("Xabarlarga obuna")
        except IgError as e:
            st["subscribed"] = False
            step("Xabarlarga obuna", e)
            fail = e if e.kind in ("token", "blocked") else None
    if fail is None:
        try:
            await call(ctx, "GET", "me/conversations", tok, params={"platform": "instagram", "limit": "1"})
            st["readable"] = True
            step("Suhbatlarni o'qish")
        except IgError as e:
            st["readable"] = False
            fail = e
            step("Suhbatlarni o'qish", e)
    st["checked_at"] = _iso(now)
    _note_error(st, fail, now)
    await _save(session, STATE_KEY, st)
    return {"ok": all(x["ok"] for x in steps), "username": st.get("username"), "steps": steps}


def _note_error(st: dict, e: IgError | None, now: datetime) -> None:
    if e is None:
        st["error"] = None
        return
    was = st.get("error") or {}
    st["error"] = {"kind": e.kind, "text": e.text, "raw": str(e)[:200], "at": _iso(now),
                   "since": was.get("since") if was.get("kind") == e.kind else _iso(now)}


async def _alert(session: AsyncSession, ctx: Ctx, st: dict, now: datetime) -> None:
    """Uzilish haqida kuniga bir marta: rahbariyat va dasturchi. Qisqa internet uzilishi xabar qilinmaydi."""
    err = st.get("error")
    left = (expires(st) or now) - now
    if err and (err["kind"] in ("token", "blocked", "perm") or now - (parse_time(err.get("since")) or now) > timedelta(hours=2)):
        text = (f"⚠️ <b>Instagram chati uzildi</b>\n{esc(err['text'])}\n"
                "Shu vaqtda yozganlar yo'qolmaydi: ulanish tiklansa server ularni o'zi o'qib oladi.")
        key = f"igdown:{err['kind']}"
    elif not err and st.get("refresh_error") and left < timedelta(days=14):
        text = (f"⚠️ <b>Instagram tokeni {max(left.days, 0)} kundan keyin tugaydi</b> va o'zi uzaymayapti.\n"
                f"{esc(st['refresh_error'])}")
        key = "igexp"
    else:
        return
    dedup = f"{key}:{now:%Y%m%d}"
    await notify_roles(session, [Role.OWNER, Role.FINANCE], text, dedup=dedup)
    await notify_developers(session, ctx, text, dedup=dedup)


# ================================================================ fon ishi
async def job(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> dict:
    """Har ~40 soniyada: birinchi marta — ulanadi; token muddati; webhook jim bo'lsa suhbatlarni o'zi o'qiydi."""
    if not on(ctx):
        return {}
    now = now or utcnow()
    st = await state(session, ctx)
    err = st.get("error")
    if err and err["kind"] != "net" and now - (parse_time(err.get("at")) or now) < RETRY_AFTER:
        return {"wait": err["kind"]}
    if not st.get("user_id") or not st.get("checked_at") or now - (parse_time(st["checked_at"]) or now) > RECHECK or err:
        await connect(session, ctx, now)
        await session.commit()
        st = await state(session, ctx)
        if st.get("error") or not st.get("user_id"):
            await _alert(session, ctx, st, now)
            return {"error": (st.get("error") or {}).get("kind") or "net"}
    tok = await _refresh(ctx, st, await token(session, ctx, st), now)
    res: dict[str, Any] = {"new": 0}
    try:
        res["new"] = await poll(session, ctx, st, tok, now)
        _note_error(st, None, now)
    except IgError as e:
        _note_error(st, e, now)
        res["error"] = e.kind
    await _save(session, STATE_KEY, st)
    await _alert(session, ctx, st, now)
    return res


# ================================================================ suhbatlarni o'zi o'qish
async def poll(session: AsyncSession, ctx: Ctx, st: dict, tok: str, now: datetime) -> int:
    """Yangilangan suhbatlardagi yangi xabarlar CRM'ga. Ulangan paytdan oldingi yozishmalar olib kelinmaydi."""
    ps = dict(await get_setting(session, POLL_KEY) or {})
    if ps.get("account") != st.get("user_id"):
        ps = {"account": st.get("user_id"), "since": _iso(now), "seen": {}}
    last, hook = parse_time(ps.get("at")), parse_time((await get_setting(session, HOOK_KEY) or {}).get("at"))
    if last and hook and now - hook < HOOK_ALIVE and now - last < POLL_IDLE:
        return 0
    since, seen, n = parse_time(ps["since"]) or now, dict(ps.get("seen") or {}), 0
    denied: dict[str, str] = dict(ps.get("denied") or {})  # Meta ko'rsatmagan suhbatlar: {id: oxirgi urinish}
    after: str | None = None
    for _ in range(MAX_PAGES):
        q = {"platform": "instagram", "fields": "id,updated_time", "limit": str(PAGE), **({"after": after} if after else {})}
        d = await call(ctx, "GET", "me/conversations", tok, params=q)
        rows = d.get("data") or []
        fresh = 0
        for c in rows:
            cid, upd = str(c.get("id") or ""), str(c.get("updated_time") or "")
            t = parse_time(upd)
            if not cid or (t and t < since) or (upd and seen.get(cid) == upd):
                continue
            fresh += 1
            if cid in denied and now - (parse_time(denied[cid]) or since) < DENIED_RETRY:
                continue
            try:
                msgs = await _messages(ctx, tok, cid, since)
            except IgError as e:
                if e.kind not in ("perm", "user", "other"):
                    raise
                log.warning("Instagram suhbati o'qilmadi: %s", e)  # bitta suhbat qolganlarini to'xtatmasin
                denied[cid] = _iso(now) or ""
                st["denied"] = {"at": _iso(now), "raw": str(e)[:200]}
                continue
            denied.pop(cid, None)
            async with ctx.meta_lock:
                for m in msgs:
                    n += await _take(session, ctx, st, tok, m)
                await session.commit()  # suhbat yozildi — keyingisida xato bo'lsa ham shu qoladi
            seen.pop(cid, None)
            if t is None or now - t > timedelta(seconds=5):  # shu soniyada yana xabar kelishi mumkin — qayta ko'riladi
                seen[cid] = upd
        after = ((d.get("paging") or {}).get("cursors") or {}).get("after")
        if fresh < len(rows) or not after or not rows:
            break
    if not denied:
        st.pop("denied", None)
    ps.update(at=_iso(now), seen=dict(list(seen.items())[-SEEN_MAX:]), denied=dict(list(denied.items())[-SEEN_MAX:]))
    await _save(session, POLL_KEY, ps)
    return n


async def _messages(ctx: Ctx, tok: str, cid: str, since: datetime) -> list[dict]:
    """Suhbatning oxirgi (20 tagacha) xabarlari, eskisidan yangisiga."""
    want = "id,created_time,from,to,message"
    try:
        d = await call(ctx, "GET", cid, tok, params={"fields": f"messages{{{want}}}"})
    except IgError as e:
        if e.kind != "other":
            raise
        d = await call(ctx, "GET", cid, tok, params={"fields": "messages"})
    out = []
    for m in (d.get("messages") or {}).get("data") or []:
        at = parse_time(m.get("created_time"))
        if at is None or at < since:
            continue
        if not m.get("from"):
            try:
                m = {**m, **await call(ctx, "GET", str(m["id"]), tok, params={"fields": want})}
            except IgError as e:
                if e.kind != "other":
                    raise
                continue  # Instagram bu xabarni ko'rsatmaydi (o'chirilgan yoki 20 tadan eski)
        out.append({**m, "at": at})
    return sorted(out, key=lambda m: m["at"])


async def _take(session: AsyncSession, ctx: Ctx, st: dict, tok: str, m: dict) -> int:
    from . import crm_inbox as I

    frm = m.get("from") or {}
    to = ((m.get("to") or {}).get("data") or [{}])[0]
    text = (m.get("message") or "").strip() or "📎 Fayl, ovozli xabar yoki post (Instagram'da oching)"
    mine = str(frm.get("id") or "") in own_ids(st) or (st.get("username") and frm.get("username") == st["username"])
    if mine:
        r = await I.outgoing_echo(session, ctx, channel="ig", chat_id=str(to.get("id") or ""), text=text,
                                  ext_id=m.get("id"), at=m["at"])
    else:
        uid = str(frm.get("id") or "")
        if not uid:
            return 0
        name, username = await person(session, ctx, uid, tok=tok, username=frm.get("username"))
        r = await I.incoming_message(session, ctx, channel="ig", chat_id=uid, text=text, ext_id=m.get("id"),
                                     name=name, instagram=username, at=m["at"])
    return int(r is not None)


def own_ids(st: dict) -> set[str]:
    return {str(x) for x in (st.get("user_id"), st.get("id")) if x}


async def person(session: AsyncSession, ctx: Ctx, uid: str, *, tok: str | None = None,
                 username: str | None = None) -> tuple[str | None, str | None]:
    """Yozgan odamning ismi va @username'i. Kontaktda bor bo'lsa — Instagram'dan qayta so'ralmaydi."""
    from . import crm as C

    c = await C.find_contact(session, ig_id=uid)
    if c is not None and c.name and c.instagram:
        return c.name, c.instagram
    try:
        d = await call(ctx, "GET", uid, tok or await token(session, ctx), params={"fields": "name,username"})
    except IgError:  # ismsiz ham murojaat yoziladi
        d = {}
    username = d.get("username") or username
    return d.get("name") or (f"@{username}" if username else None), username


# ================================================================ javob yuborish
def chunks(text: str, limit: int = MAX_BYTES) -> list[str]:
    """Uzun javob — bir nechta xabar (Instagram chegarasi baytda: kirill harfi 2 bayt). So'z o'rtasidan bo'linmaydi."""
    out: list[str] = []
    rest = text.strip()
    while len(rest.encode()) > limit:
        cut = len(rest.encode()[:limit].decode(errors="ignore"))
        at = max(rest.rfind("\n", 0, cut), rest.rfind(" ", 0, cut))
        at = at if at > cut // 2 else cut
        out.append(rest[:at].rstrip())
        rest = rest[at:].lstrip()
    return [*out, rest] if rest else out


async def send(ctx: Ctx, tok: str, recipient: str, text: str) -> str | None:
    d = await call(ctx, "POST", "me/messages", tok,
                   json={"recipient": {"id": recipient}, "message": {"text": text}})
    return d.get("message_id")


# ================================================================ webhook belgilari va sozlamalar kartasi
async def hook_seen(session: AsyncSession, *, test: bool = False) -> None:
    """Meta webhooki keldi. ``test`` — Meta sahifasidagi «Test» tugmasi (haqiqiy xabar emas)."""
    h = dict(await get_setting(session, HOOK_KEY) or {})
    h["test_at" if test else "at"] = _iso(utcnow())
    h["bad_at"] = None
    await _save(session, HOOK_KEY, h)


_bad_last = 0.0


async def hook_bad(session: AsyncSession) -> bool:
    """Imzosi mos kelmagan so'rov — sozlamalarda ko'rsatiladi (10 daqiqada bir martadan ko'p yozilmaydi)."""
    global _bad_last
    if _bad_last and time.monotonic() - _bad_last < 600:
        return False
    _bad_last = time.monotonic()
    h = dict(await get_setting(session, HOOK_KEY) or {})
    await _save(session, HOOK_KEY, {**h, "bad_at": _iso(utcnow())})
    return True


async def info(session: AsyncSession, ctx: Ctx) -> dict:
    """CRM sozlamalari → Instagram kartasi (token va sirlar bu yerga chiqmaydi)."""
    if not on(ctx):
        return {"on": False, "secret": bool(ctx.config.instagram_app_secret)}
    st = await state(session, ctx)
    ps, h = await get_setting(session, POLL_KEY) or {}, await get_setting(session, HOOK_KEY) or {}
    hook, err = parse_time(h.get("at")), st.get("error") or {}
    return {
        "on": True, "secret": bool(ctx.config.instagram_app_secret or ctx.config.meta_app_secret),
        "username": st.get("username"), "ok": bool(st.get("user_id")) and not st.get("error"),
        "error": err.get("text"), "raw": err.get("raw") if err.get("kind") != "net" else None,
        "expires": _z(_iso(expires(st))), "refreshed": _z(st.get("refreshed_at")), "refresh_error": st.get("refresh_error"),
        "subscribed": bool(st.get("subscribed")), "checked": _z(st.get("checked_at")), "polled": _z(ps.get("at")),
        "hook": _z(h.get("at")), "hook_test": _z(h.get("test_at")), "hook_bad": _z(h.get("bad_at")),
        "live": bool(hook and utcnow() - hook < HOOK_ALIVE), "denied": (st.get("denied") or {}).get("raw"),
    }
