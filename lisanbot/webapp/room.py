"""Ilova ichidagi video dars (Zoom o'rniga): WebRTC peer-to-peer, signal serveri shu yerda.

Media (video/ovoz) to'g'ridan-to'g'ri o'qituvchi va o'quvchi o'rtasida yuradi; server faqat «kim kim bilan
ulanadi» xabarlarini (SDP/ICE), chat, qo'l ko'tarish, reaksiya, doska va boshqaruv buyruqlarini uzatadi.
Qattiq NAT (mobil internet) uchun TURN: o'z coturn (docker-compose), Cloudflare TURN yoki doimiy login/parol.

Xonaga kirish — imzolangan token (``/room/?t=...``): Telegram ichida ham, oddiy brauzerda ham ishlaydi.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from aiohttp import WSMsgType, web
from sqlalchemy import select

from ..domain.policy import Policy
from ..domain.timeutil import utcnow
from ..models import Lesson, Recording, Role, RoomEvent, User
from ..services import lessons, storage
from ..services.core import Ctx, audit, get_policy
from ..services.perms import can, own_leads

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"
TOKEN_TTL = 6 * 3600
HOSTS = ("teacher", "observer")  # xonani boshqaradiganlar (o'qituvchi, administrator/rahbar)
REACTIONS = {"👍", "👏", "❤️", "😂", "😮", "🎉", "🙌", "🤔", "✅", "❓"}
STATE_KEYS = {"mic", "cam", "screen", "hand", "quality", "blur"}
DIAG = {"media_ok", "media_fail", "no_relay"}  # video ulandi / ulanmadi / TURN server javob bermadi
MAX_CHUNK = 8 * 1024 * 1024
MAX_RECORDING = 2 * 1024 * 1024 * 1024
MIN_CONFIRM_SECONDS = 300  # 5 daqiqadan qisqa yozuv darsni avtomatik tasdiqlamaydi


ROOMS_KEY = web.AppKey("lisan_rooms", dict) if hasattr(web, "AppKey") else "lisan_rooms"


# ================================================================ token
def _key(bot_token: str, purpose: str) -> bytes:
    return hashlib.sha256(f"lisan-{purpose}:{bot_token}".encode()).digest()


def sign(bot_token: str, purpose: str, payload: str, ttl: int = TOKEN_TTL, now: float | None = None) -> str:
    exp = int((now if now is not None else time.time()) + ttl)
    msg = f"{payload}.{exp}"
    sig = hmac.new(_key(bot_token, purpose), msg.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{msg}.{sig}"


def verify(bot_token: str, purpose: str, token: str, now: float | None = None) -> list[str] | None:
    parts = (token or "").split(".")
    if len(parts) < 3:
        return None
    msg, sig = ".".join(parts[:-1]), parts[-1]
    good = hmac.new(_key(bot_token, purpose), msg.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(good, sig):
        return None
    try:
        if int(parts[-2]) < (now if now is not None else time.time()):
            return None
    except ValueError:
        return None
    return parts[:-2]


def room_token(bot_token: str, lesson_id: int, user_id: int, ttl: int = TOKEN_TTL) -> str:
    return sign(bot_token, "room", f"{lesson_id}.{user_id}", ttl)


def read_room_token(bot_token: str, token: str) -> tuple[int, int] | None:
    got = verify(bot_token, "room", token)
    if not got or len(got) != 2:
        return None
    try:
        return int(got[0]), int(got[1])
    except ValueError:
        return None


# ================================================================ kim, qachon kira oladi
SALES_TALK_MIN = 60  # sinovdan keyin sotuv menejeri o'quvchi bilan shu xonada gaplashishi mumkin bo'lgan vaqt


def access(user: User, les: Lesson, policy: Policy, now: datetime) -> str:
    """Xonadagi rol: teacher | student | sales | observer. Mumkin bo'lmasa — PermissionError/ValueError.

    Sinov darsiga lidning sotuv menejeri ham kiradi (o'qituvchi chiqqach o'quvchi bilan suhbatni davom ettiradi).
    """
    if user.id == les.teacher_id:
        role, early = "teacher", 60
    elif user.id == les.student_id:
        role, early = "student", policy.video_join_before_min
    elif user.role == Role.SALES and les.kind == "trial":
        if own_leads(user) and les.student.sales_id not in (None, user.id):
            raise PermissionError("Bu lid boshqa menejerda")
        role, early = "sales", 60
    elif can(user, "lessons.join"):
        role, early = "observer", 60
    else:
        raise PermissionError("Bu dars sizniki emas")
    if les.status not in ("scheduled", "in_progress"):
        talk = (les.kind == "trial" and les.status == "done" and role in ("sales", "student") and les.ended_at
                and now <= les.ended_at + timedelta(minutes=SALES_TALK_MIN))
        if not talk:
            raise ValueError("Dars yakunlangan yoki bekor qilingan")
        return role
    if les.status == "scheduled":
        if now < les.starts_at - timedelta(minutes=early):
            raise ValueError(f"Darsga boshlanishidan {early} daqiqa oldin kirish mumkin")
        if now > les.starts_at + timedelta(minutes=les.duration_min + 60):
            raise ValueError("Dars vaqti o'tib ketgan")
    return role


def closeness(les: Lesson, now: datetime) -> tuple:
    """Dars vaqti hozirga qanchalik yaqin (kichigi — yaqinroq). Ilovadagi `lessonNow` ham aynan shu qoidada tanlaydi:
    o'qituvchi va o'quvchi har xil darsni tanlasa, ikkalasi ikki xonada bir-birini kutib qoladi."""
    start, end = les.starts_at, les.starts_at + timedelta(minutes=les.duration_min)
    away = max((start - now).total_seconds(), (now - end).total_seconds(), 0)
    return away, les.status != "in_progress", abs((now - start).total_seconds())


# ================================================================ TURN / ICE
_cf_cache: dict[str, Any] = {}


async def ice_servers(ctx: Ctx, user_id: int) -> list[dict]:
    cfg = ctx.config
    servers: list[dict] = [{"urls": ["stun:stun.l.google.com:19302", "stun:stun.cloudflare.com:3478"]}]
    if cfg.turn_secret:  # coturn REST API: vaqtinchalik login
        username = f"{int(time.time()) + 12 * 3600}:{user_id}"
        cred = base64.b64encode(hmac.new(cfg.turn_secret.encode(), username.encode(), hashlib.sha1).digest()).decode()
        urls = cfg.turn_urls or _default_turn_urls(cfg)
        if urls:
            servers.append({"urls": urls, "username": username, "credential": cred})
    elif cfg.turn_urls and cfg.turn_username:
        servers.append({"urls": cfg.turn_urls, "username": cfg.turn_username, "credential": cfg.turn_password or ""})
    if cfg.cloudflare_turn_key_id and cfg.cloudflare_turn_api_token:
        servers += await _cloudflare(cfg.cloudflare_turn_key_id, cfg.cloudflare_turn_api_token)
    return servers


def _default_turn_urls(cfg) -> list[str]:
    host = re.sub(r"^https?://", "", (cfg.public_base_url or "")).split("/")[0].split(":")[0]
    return [f"turn:{host}:3478?transport=udp", f"turn:{host}:3478?transport=tcp"] if host else []


async def _cloudflare(key_id: str, api_token: str) -> list[dict]:
    hit = _cf_cache.get(key_id)
    if hit and hit[0] > time.time():
        return hit[1]
    import aiohttp

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as http:
            async with http.post(f"https://rtc.live.cloudflare.com/v1/turn/keys/{key_id}/credentials/generate",
                                 headers={"Authorization": f"Bearer {api_token}"}, json={"ttl": 86400}) as r:
                data = await r.json(content_type=None)
        got = data.get("iceServers")
        servers = got if isinstance(got, list) else [got] if isinstance(got, dict) else []
        _cf_cache[key_id] = (time.time() + 12 * 3600, servers)
        return servers
    except Exception as e:  # noqa: BLE001 — TURN bo'lmasa ham STUN bilan urinib ko'riladi
        log.warning("Cloudflare TURN olinmadi: %s", e)
        return []


# ================================================================ xona holati (xotirada)
@dataclass
class Peer:
    pid: str
    ws: web.WebSocketResponse
    user_id: int
    name: str
    role: str
    admitted: bool
    ready: bool = False  # «welcome» yuborildi — shundan keyin boshqalarga ko'rinadi (taklifni faqat keyin kirgan yuboradi)
    diag: set = field(default_factory=set)  # jurnalga yozilgan aloqa natijalari (har biri bir marta)
    state: dict = field(default_factory=lambda: {"mic": True, "cam": True})

    def public(self) -> dict:
        return {"pid": self.pid, "name": self.name, "role": self.role, "state": self.state}


@dataclass
class Room:
    lesson_id: int
    lobby_on: bool = False
    student_id: int = 0
    teacher_id: int = 0
    student: str = ""
    starts_at: datetime | None = None
    peers: dict[str, Peer] = field(default_factory=dict)
    chat: list[dict] = field(default_factory=list)
    wb: list[dict] = field(default_factory=list)
    rec: bool = False
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)  # darsni boshlash — bir vaqtda bitta

    def has(self, user_id: int) -> bool:
        return any(p.user_id == user_id for p in self.peers.values())

    def admitted(self) -> list[Peer]:
        return [p for p in self.peers.values() if p.admitted]

    async def send(self, peer: Peer, msg: dict) -> None:
        if not peer.ws.closed:
            try:
                async with asyncio.timeout(5):  # muzlab qolgan telefon boshqalarni to'xtatib turmasin
                    await peer.ws.send_json(msg)
            except (ConnectionResetError, RuntimeError, TimeoutError):
                pass

    async def broadcast(self, msg: dict, skip: str | None = None, hosts_only: bool = False) -> None:
        for p in list(self.peers.values()):
            if p.pid != skip and p.ready and (not hosts_only or p.role in HOSTS):
                await self.send(p, msg)


def setup(app: web.Application, ctx: Ctx) -> None:
    rooms: dict[int, Room] = {}
    app[ROOMS_KEY] = rooms  # testlar va kuzatuv uchun
    bot_token = ctx.config.bot_token
    background: set[asyncio.Task] = set()

    def _later(coro) -> None:
        task = asyncio.create_task(coro)
        background.add(task)
        task.add_done_callback(background.discard)

    def _close(peer: Peer, code: int = 1000, message: bytes = b"") -> None:
        """Ulanishni fonda yopadi: muzlab qolgan telefon javob bermasa, boshqalar uni kutib turmasin."""
        _later(peer.ws.close(code=code, message=message))

    def _q(request: web.Request) -> tuple[int, int] | None:
        return read_room_token(bot_token, request.query.get("t", ""))

    async def _load(lesson_id: int, user_id: int):
        async with ctx.sessionmaker() as s:
            les, user = await s.get(Lesson, lesson_id), await s.get(User, user_id)
            policy = await get_policy(s)
            if les is None or user is None or not user.is_active:
                raise PermissionError("Topilmadi")
            role = access(user, les, policy, utcnow())
            return les, user, policy, role

    # ------------------------------------------------------------ sahifa va ma'lumot
    async def page(_: web.Request) -> web.Response:
        resp = web.FileResponse(STATIC_DIR / "room.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    async def info(request: web.Request) -> web.Response:
        got = _q(request)
        if not got:
            return web.json_response({"error": "Havola eskirgan — ilovadan qayta kiring", "code": "token"}, status=403)
        try:
            les, user, policy, role = await _load(*got)
        except (PermissionError, ValueError) as e:
            return web.json_response({"error": str(e), "code": "access"}, status=403)
        teacher = les.teacher
        return web.json_response({
            "lesson": {"id": les.id, "status": les.status, "kind": les.kind, "starts_at": _iso(les.starts_at),
                       "duration": les.duration_min, "started_at": _iso(les.started_at),
                       "student": les.student.full_name, "teacher": teacher.full_name},
            "me": {"id": user.id, "name": user.full_name, "role": role, "lang": user.lang if role == "student" else "uz"},
            "ice": await ice_servers(ctx, user.id),
            "policy": {"auto_record": policy.video_auto_record, "waiting_room": policy.video_waiting_room},
            "return": "/app/?tab=" + {"student": "home", "sales": "leads"}.get(role, "today"),
        })

    # ------------------------------------------------------------ signal serveri
    async def ws_handler(request: web.Request) -> web.StreamResponse:
        got = _q(request)
        if not got:
            return web.json_response({"error": "token"}, status=403)
        try:
            les, user, policy, role = await _load(*got)
        except (PermissionError, ValueError) as e:
            return web.json_response({"error": str(e)}, status=403)
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=256 * 1024)
        await ws.prepare(request)
        # Xonani topish va unga yozilish — orasida `await` yo'q: bitta dars uchun doim bitta xona bo'ladi
        room = rooms.get(les.id)
        if room is None:
            room = rooms[les.id] = Room(les.id, lobby_on=policy.video_waiting_room, student_id=les.student_id,
                                        teacher_id=les.teacher_id, student=les.student.full_name, starts_at=les.starts_at)
        olds = [p for p in room.peers.values() if p.user_id == user.id]  # qayta ulanish — eski seans yopiladi
        for old in olds:
            room.peers.pop(old.pid, None)
        peer = Peer(secrets.token_hex(4), ws, user.id, user.full_name, role,
                    admitted=not (room.lobby_on and role == "student"))
        if role == "observer":
            peer.state = {"mic": False, "cam": False}
        room.peers[peer.pid] = peer
        try:
            for old in olds:
                await room.broadcast({"t": "leave", "pid": old.pid}, skip=peer.pid)
                await room.broadcast({"t": "lobby-left", "pid": old.pid}, skip=peer.pid, hosts_only=True)
                _close(old, 4000, b"replaced")
            await _event(les.id, user.id, "join", teacher=role == "teacher")
            if peer.admitted:
                await _welcome(room, peer)
            else:
                await room.send(peer, {"t": "lobby", "pid": peer.pid})
                await room.broadcast({"t": "knock", "pid": peer.pid, "name": peer.name}, hosts_only=True)
            await _meet(room, peer)
            await _maybe_autostart(room)
            await _tell_teacher(room.teacher_id)
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    continue
                if isinstance(data, dict):
                    try:
                        await _handle(room, peer, data)
                    except Exception:  # bitta xabardagi xato darsni uzmasin
                        log.exception("video dars %s: «%s» xabari", les.id, str(data.get("t"))[:20])
        finally:
            was_here = room.peers.get(peer.pid) is peer
            if was_here:
                room.peers.pop(peer.pid, None)
            if not room.peers and rooms.get(les.id) is room:
                rooms.pop(les.id, None)
            _later(_left(room, peer, was_here))  # alohida: ulanish uzilganda bu ish ham bekor bo'lib qolmasin
        return ws

    async def _left(room: Room, peer: Peer, was_here: bool) -> None:
        if was_here:
            await room.broadcast({"t": "leave", "pid": peer.pid})
            await room.broadcast({"t": "lobby-left", "pid": peer.pid}, hosts_only=True)
        await _tell_teacher(room.teacher_id)
        await _event(room.lesson_id, peer.user_id, "leave")

    async def _welcome(room: Room, peer: Peer) -> None:
        from ..services.ops import trial_steps

        lesson, steps = {"status": "scheduled", "started_at": None, "kind": None}, None
        try:
            async with ctx.sessionmaker() as s:
                les = await s.get(Lesson, room.lesson_id)
                lesson = {"status": les.status, "started_at": _iso(les.started_at), "kind": les.kind}
                # sinov darsi 8 qadamli shablon — o'qituvchi belgilaydi, sotuv va administrator ko'radi
                steps = await trial_steps(s, les) if les.kind == "trial" and peer.role != "student" else None
        except Exception:  # ma'lumot o'qilmasa ham suhbat ulanadi
            log.exception("video dars %s: ma'lumot", room.lesson_id)
        # Bir paytda kirishsa ham taklifni faqat bittasi yuboradi: kim keyin «ready» bo'lsa — o'sha
        others = [p for p in room.admitted() if p.ready and p.pid != peer.pid]
        peer.ready = True
        for p in others:
            await room.send(p, {"t": "join", "peer": peer.public()})
        await room.send(peer, {
            "t": "welcome", "pid": peer.pid, "role": peer.role, "lesson": lesson, "rec": room.rec, "steps": steps,
            "peers": [p.public() for p in others],
            "chat": room.chat[-100:], "wb": room.wb[-4000:], "lobby_on": room.lobby_on,
            "lobby": [{"pid": p.pid, "name": p.name} for p in room.peers.values() if not p.admitted]
            if peer.role in HOSTS else [],
        })

    async def _meet(room: Room, peer: Peer) -> None:
        """O'qituvchi va o'quvchi ikki xil darsga kirib qolsa (masalan, oldingi dars yakunlanmay ochiq qolgan) — ikkalasi
        ham vaqti hozirga yaqin bo'lgan darsga o'tkaziladi. Oldin ular ikki xonada bir-birini kutib turaverardi."""
        if peer.role not in ("teacher", "student"):
            return
        partner = room.student_id if peer.role == "teacher" else room.teacher_id
        if room.has(partner):
            return
        other = next((r for r in rooms.values() if r is not room and r.student_id == room.student_id
                      and r.teacher_id == room.teacher_id and r.has(partner) and not r.has(peer.user_id)), None)
        if other is None:
            return
        try:
            now = utcnow()
            async with ctx.sessionmaker() as s:
                here, there = await s.get(Lesson, room.lesson_id), await s.get(Lesson, other.lesson_id)
                me, he, policy = await s.get(User, peer.user_id), await s.get(User, partner), await get_policy(s)
                options = [(here, he, other), (there, me, room)]  # (qaysi darsga, kim o'tadi, hozir qayerda)
                for les, who, src in sorted(options, key=lambda x: closeness(x[0], now)):
                    try:
                        access(who, les, policy, now)
                    except (PermissionError, ValueError):
                        continue
                    msg = {"t": "move", "token": room_token(bot_token, les.id, who.id)}
                    for p in [p for p in src.peers.values() if p.user_id == who.id]:
                        await src.send(p, msg)
                    log.info("video dars: %s-dars xonasidan %s-darsga o'tkazildi", src.lesson_id, les.id)
                    return
        except Exception:
            log.exception("video dars %s: uchrashtirish", room.lesson_id)

    async def _tell_teacher(teacher_id: int) -> None:
        """O'qituvchiga: qaysi o'quvchi uni boshqa darsda kutyapti (bo'sh xonada kutib o'tirmasin)."""
        waiting = [r for r in rooms.values() if r.teacher_id == teacher_id and r.has(r.student_id) and not r.has(teacher_id)]
        items = [{"name": r.student, "at": _iso(r.starts_at), "token": room_token(bot_token, r.lesson_id, teacher_id)}
                 for r in waiting]
        for r in list(rooms.values()):
            for p in [p for p in r.peers.values() if p.role == "teacher" and p.user_id == teacher_id]:
                await r.send(p, {"t": "waiting", "items": items})

    async def _handle(room: Room, peer: Peer, d: dict) -> None:
        t = d.get("t")
        if t == "ping":
            return await room.send(peer, {"t": "pong"})
        if not peer.admitted:
            return
        host = peer.role in HOSTS
        if t == "signal":
            target = room.peers.get(str(d.get("to")))
            if target and target.admitted:
                await room.send(target, {"t": "signal", "from": peer.pid, "data": d.get("data")})
        elif t == "state":
            st = d.get("state") or {}
            peer.state.update({k: v for k, v in st.items() if k in STATE_KEYS and isinstance(v, (bool, int, str))})
            await room.broadcast({"t": "state", "pid": peer.pid, "state": peer.state}, skip=peer.pid)
        elif t == "chat":
            text = str(d.get("text") or "")[:2000].strip()
            f = d.get("file") if isinstance(d.get("file"), dict) else None
            if not text and not f:
                return
            fobj = {k: str(f.get(k))[:300] for k in ("url", "name", "mime", "size")} if f else None
            text, masked = await _save_chat(room, peer, text, fobj)
            if masked:
                await room.send(peer, {"t": "masked"})
            item = {"t": "chat", "pid": peer.pid, "name": peer.name, "role": peer.role, "text": text,
                    "file": fobj, "at": _iso(utcnow())}
            room.chat.append(item)
            del room.chat[:-300]
            await room.broadcast(item)
        elif t == "diag" and d.get("k") in DIAG and d["k"] not in peer.diag:  # aloqa natijasi — `doctor` shundan xulosa qiladi
            peer.diag.add(d["k"])
            log.log(logging.INFO if d["k"] == "media_ok" else logging.WARNING, "video dars %s: %s — %s (%s)",
                    room.lesson_id, peer.role, d["k"], str(d.get("via") or "")[:40])
            await _event(room.lesson_id, peer.user_id, d["k"])
        elif t == "react" and d.get("emoji") in REACTIONS:
            await room.broadcast({"t": "react", "pid": peer.pid, "emoji": d["emoji"]})
        elif t == "wb":
            op = d.get("op")
            if not isinstance(op, dict) or len(json.dumps(op)) > 20000:
                return
            if op.get("k") == "clear":
                if not host:
                    return
                room.wb.clear()
            else:
                room.wb.append(op)
                del room.wb[:-6000]
            await room.broadcast({"t": "wb", "op": op}, skip=peer.pid)
        elif t == "wb-open":
            await room.broadcast({"t": "wb-open", "open": bool(d.get("open")), "by": peer.name}, skip=peer.pid)
        elif host and t == "admit":
            for p in list(room.peers.values()):
                if not p.admitted and (d.get("pid") in (p.pid, "all")):
                    p.admitted = True
                    await _welcome(room, p)
            await _maybe_autostart(room)
        elif host and t == "deny":
            p = room.peers.get(str(d.get("pid")))
            if p and not p.admitted:
                await room.send(p, {"t": "denied"})
                _close(p)
        elif host and t == "lobby":
            room.lobby_on = bool(d.get("on"))
            await room.broadcast({"t": "lobby-mode", "on": room.lobby_on}, hosts_only=True)
        elif host and t == "mute":
            for p in room.admitted():
                if p.pid != peer.pid and d.get("pid") in (p.pid, "all"):
                    await room.send(p, {"t": "mute", "by": peer.name})
        elif host and t == "kick":
            p = room.peers.get(str(d.get("pid")))
            if p and p.role != "teacher":
                await room.send(p, {"t": "kicked"})
                _close(p)
        elif host and t == "rec":
            room.rec = bool(d.get("on"))
            await room.broadcast({"t": "rec", "on": room.rec, "by": peer.name})
        elif host and t == "start":
            await _start(room, force=True)
        elif host and t == "end":
            await _end(room, peer)
        elif t == "step" and peer.role == "teacher":
            from ..services.ops import mark_step

            async with ctx.sessionmaker() as s:
                les, user = await s.get(Lesson, room.lesson_id), await s.get(User, peer.user_id)
                try:
                    steps = await mark_step(s, user, les, int(d.get("n") or 0), bool(d.get("done")))
                except (ValueError, PermissionError, TypeError):
                    return
                await s.commit()
            for p in room.admitted():
                if p.role != "student":
                    await room.send(p, {"t": "steps", "steps": steps, "by": peer.name})

    async def _save_chat(room: Room, peer: Peer, text: str, fobj: dict | None) -> tuple[str, bool]:
        """Chat xabari jurnalga yoziladi; telefon/Telegram almashish — yashiriladi va qizil xabar (vazifa)."""
        from ..models import RoomChat
        from ..services.student_ops import inspect_text

        masked = False
        try:
            async with ctx.sessionmaker() as s:
                user = await s.get(User, peer.user_id)
                if text and user is not None and user.role in (Role.STUDENT, Role.TEACHER):
                    text, masked = await inspect_text(s, ctx, user, text, "video dars chati")
                s.add(RoomChat(lesson_id=room.lesson_id, user_id=peer.user_id, text=text, file=fobj, masked=masked))
                await s.commit()
        except Exception:  # noqa: BLE001 — chat ishlashda davom etadi
            log.exception("room chat save")
        return text, masked

    async def _maybe_autostart(room: Room) -> None:
        roles = {p.role for p in room.admitted()}
        if "teacher" in roles and "student" in roles:
            try:
                await _start(room, force=False)
            except Exception:  # hisob-kitobdagi xato suhbatni uzmasin («Boshlash» tugmasi qoladi)
                log.exception("video dars %s: o'zi boshlanmadi", room.lesson_id)

    async def _start(room: Room, force: bool) -> None:
        async with room.lock, ctx.sessionmaker() as s:
            les = await s.get(Lesson, room.lesson_id)
            if les.status != "scheduled":
                return
            if not force and utcnow() < les.starts_at - timedelta(minutes=5):
                return
            res = await lessons.start_lesson(s, ctx, les)
            await s.commit()
            lesson = {"status": les.status, "started_at": _iso(les.started_at), "result": res}
        await room.broadcast({"t": "lesson", **lesson})

    async def _end(room: Room, by: Peer) -> None:
        async with ctx.sessionmaker() as s:
            les = await s.get(Lesson, room.lesson_id)
            if les.status == "in_progress":
                await lessons.finish_lesson(s, ctx, les)
            await audit(s, await s.get(User, by.user_id), "room.end", "lesson", les.id, {"status": les.status})
            await s.commit()
            status, trial = les.status, les.kind == "trial"
            lesson = {"status": les.status, "started_at": _iso(les.started_at)}
        stay = trial and status == "done" and any(p.role == "sales" for p in room.peers.values())
        out = [p for p in room.peers.values() if not (stay and p.role in ("sales", "student"))]
        for p in list(room.peers.values()):  # avval hammaga xabar, keyin yopish
            if p in out:
                await room.send(p, {"t": "ended", "status": status, "by": by.name})
            else:  # sinov tugadi — sotuv menejeri o'quvchi bilan qoladi
                await room.send(p, {"t": "lesson", **lesson})
                await room.send(p, {"t": "sales-talk", "by": by.name})
        for p in out:
            _close(p)

    async def _event(lesson_id: int, user_id: int, kind: str, teacher: bool = False) -> None:
        try:
            async with ctx.sessionmaker() as s:
                s.add(RoomEvent(lesson_id=lesson_id, user_id=user_id, kind=kind))
                if teacher:
                    les = await s.get(Lesson, lesson_id)
                    if les.teacher_joined_at is None and les.status in ("scheduled", "in_progress"):
                        les.teacher_joined_at = utcnow()  # kechikish hisobi uchun (Zoom webhook o'rniga)
                await s.commit()
        except Exception:  # noqa: BLE001
            log.exception("room event")

    # ------------------------------------------------------------ yozuv (o'qituvchi brauzeri yozadi)
    rec_root = Path(ctx.config.recordings_dir)

    async def rec_chunk(request: web.Request) -> web.Response:
        got = _q(request)
        rid = request.query.get("rid", "")
        if not got or not re.fullmatch(r"[a-f0-9]{8,32}", rid):
            return web.json_response({"error": "token"}, status=403)
        async with ctx.sessionmaker() as s:  # dars tugagach ham oxirgi bo'laklar qabul qilinadi (token 6 soat)
            les, user = await s.get(Lesson, got[0]), await s.get(User, got[1])
        role = "teacher" if les and user and les.teacher_id == user.id else \
            "observer" if user and can(user, "lessons.manage") else "student"
        if les is None or role not in HOSTS:
            return web.json_response({"error": "Yozuvni o'qituvchi yuklaydi"}, status=403)
        seq = int(request.query.get("seq", "0") or 0)
        async with ctx.sessionmaker() as s:
            rec = await s.scalar(select(Recording).where(Recording.rid == rid))
            if rec is None:
                rec = Recording(lesson_id=les.id, uploader_id=user.id, rid=rid, path=f"{les.id}/{rid}.webm",
                                mime=(request.content_type or "video/webm")[:60])
                if "mp4" in (rec.mime or ""):
                    rec.path = f"{les.id}/{rid}.mp4"
                s.add(rec)
                await s.flush()
            if rec.lesson_id != les.id or rec.done or rec.storage != "local":
                return web.json_response({"error": "yozuv yopilgan"}, status=409)
            dest = rec_root / rec.path
            dest.parent.mkdir(parents=True, exist_ok=True)
            marker = dest.with_suffix(dest.suffix + ".seq")
            parts = int(marker.read_text() or 0) if marker.exists() else 0
            if seq <= parts:
                await s.commit()
                return web.json_response({"ok": True, "dup": True})
            if seq != parts + 1:
                await s.commit()
                return web.json_response({"error": "tartib", "expect": parts + 1}, status=409)
            size = 0
            with dest.open("ab") as fh:
                if fh.tell() > (rec.size or 0):  # o'rtada uzilgan bo'lakning qoldig'i videoni buzmasin
                    fh.truncate(rec.size or 0)
                async for chunk in request.content.iter_chunked(64 * 1024):
                    size += len(chunk)
                    if size > MAX_CHUNK or rec.size + size > MAX_RECORDING:
                        return web.json_response({"error": "juda katta"}, status=413)
                    fh.write(chunk)
            marker.write_text(str(seq))
            rec.size += size
            await s.commit()
        return web.json_response({"ok": True, "size": rec.size})

    async def rec_done(request: web.Request) -> web.Response:
        got = _q(request)
        rid = request.query.get("rid", "")
        if not got:
            return web.json_response({"error": "token"}, status=403)
        async with ctx.sessionmaker() as s:
            rec = await s.scalar(select(Recording).where(Recording.rid == rid))
            if rec is None or rec.lesson_id != got[0] or rec.uploader_id != got[1]:
                return web.json_response({"error": "topilmadi"}, status=404)
            rec.done = True
            rec.duration_s = max(0, min(int(float(request.query.get("dur", "0") or 0)), 6 * 3600))
            les = await s.get(Lesson, rec.lesson_id)
            les.recording_url = f"rec:{rec.id}"
            if les.status == "done" and les.recording in ("pending", "missing", "none") \
                    and rec.duration_s >= MIN_CONFIRM_SECONDS:
                await lessons.recording_confirmed(s, ctx, les, les.recording_url, None)
            await s.commit()
            return web.json_response({"ok": True, "id": rec.id})

    async def rec_file(request: web.Request) -> web.StreamResponse:
        got = verify(bot_token, "rec", request.query.get("k", ""))
        rid = request.match_info["id"]
        if not got or got[0] != rid:
            return web.Response(status=403, text="Havola eskirgan")
        async with ctx.sessionmaker() as s:
            rec = await s.get(Recording, int(rid))
        if rec is not None and rec.storage == "gone":
            return web.Response(status=410, text="Yozuv saqlash muddati tugagani uchun o'chirilgan")
        path = storage.rec_file(ctx.config, rec) if rec is not None else None
        if path is None:
            return web.Response(status=404, text="Yozuv topilmadi")
        resp = web.FileResponse(path)
        resp.content_type = rec.mime or "video/webm"
        return resp

    # ------------------------------------------------------------ chatdagi fayllar
    files_root = Path(ctx.config.materials_dir) / "room"

    async def chat_file(request: web.Request) -> web.Response:
        from ..services.materials import max_bytes, new_disk_name

        got = _q(request)
        if not got:
            return web.json_response({"error": "token"}, status=403)
        reader = await request.multipart()
        part = await reader.next()
        if part is None or not getattr(part, "filename", None):
            return web.json_response({"error": "fayl yo'q"}, status=400)
        rel = f"{got[0]}/" + new_disk_name(part.filename).split("/", 1)[1]
        dest = files_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        with dest.open("wb") as fh:
            while chunk := await part.read_chunk(256 * 1024):
                size += len(chunk)
                if size > max_bytes(ctx):
                    fh.close()
                    dest.unlink(missing_ok=True)
                    return web.json_response({"error": f"Fayl {ctx.config.upload_max_mb} MB dan katta"}, status=413)
                fh.write(chunk)
        return web.json_response({"url": f"/app/room/f?p={rel}", "name": part.filename[:200], "size": size,
                                  "mime": part.headers.get("Content-Type", "")[:100]})

    async def chat_file_get(request: web.Request) -> web.StreamResponse:
        got = _q(request)
        rel = request.query.get("p", "")
        if not got or not re.fullmatch(rf"{got[0]}/[a-f0-9]{{16}}(\.[a-z0-9]{{1,6}})?", rel):
            return web.Response(status=403)
        path = files_root / rel
        if not path.is_file():
            return web.Response(status=404)
        return web.FileResponse(path)

    r = app.router
    async def room_redirect(request: web.Request) -> web.Response:
        raise web.HTTPFound("/room/" + (f"?{request.query_string}" if request.query_string else ""))

    r.add_get("/room", room_redirect)
    r.add_get("/room/", page)
    r.add_get("/app/room/info", info)
    r.add_get("/app/room/ws", ws_handler)
    r.add_post("/app/room/rec", rec_chunk)
    r.add_post("/app/room/rec/done", rec_done)
    r.add_get("/app/rec/{id}", rec_file)
    r.add_post("/app/room/file", chat_file)
    r.add_get("/app/room/f", chat_file_get)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def rec_link(bot_token: str, rec_id: int, ttl: int = 3 * 3600) -> str:
    return f"/app/rec/{rec_id}?k=" + sign(bot_token, "rec", str(rec_id), ttl)

