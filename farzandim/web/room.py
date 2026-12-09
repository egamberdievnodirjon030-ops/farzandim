"""Ilova ichidagi video dars (Zoom o'rniga) — Lisan Academy ``webapp/room.py`` asosida, guruh darsiga moslangan.

Media (video/ovoz) to'g'ridan-to'g'ri brauzerlar o'rtasida yuradi (WebRTC, peer-to-peer); server faqat
«kim kim bilan ulanadi» xabarlarini (SDP/ICE), chat, qo'l ko'tarish, reaksiya, doska, viktorina va o'qituvchi
buyruqlarini uzatadi. Guruh darsi uchun ulanishlar:

* o'qituvchi ↔ har bir o'quvchi — video + ovoz (o'qituvchi hammani ko'radi, o'quvchilar o'qituvchini);
* o'quvchi ↔ o'quvchi — faqat ovoz (sinfdoshlar bir-birini eshitadi, internet tejaladi).

Qattiq NAT (mobil internet) uchun TURN: o'z coturn (docker-compose, ``--profile turn``) yoki boshqa TURN xizmati.
Xonaga kirish — imzolangan token (``/room/?t=...``), uni ``POST /api/live/{id}/room`` beradi.

Bolalar xavfsizligi: o'quvchilar bir-birining to'liq ismini ko'rmaydi («Aziza K.»), shaxsiy xabar yo'q, chat jurnalga
yoziladi, o'qituvchi chatni va mikrofonlarni yopa oladi, darsdan chiqaradi; kutish zali (ixtiyoriy).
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
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from aiohttp import WSMsgType, web
from sqlalchemy import select

from ..models import Course, Lesson, LiveChat, LiveLesson, Media, Task, User, XpEntry
from ..security import sign, verify
from ..services import grading as G
from ..services import live as LV
from ..services import media as MD
from ..services.errors import AppError
from ..services.gamify import short_name
from ..timeutil import iso, utcnow

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"
TOKEN_TTL = 6 * 3600
HOST = "teacher"
REACTIONS = {"👍", "👏", "❤️", "😂", "😮", "🎉", "🙌", "🤔", "✅", "❓", "⭐", "🔥"}
STATE_KEYS = {"mic", "cam", "screen", "hand"}
MAX_CHUNK = 8 * 1024 * 1024
MAX_RECORDING = 3 * 1024 * 1024 * 1024
CHAT_FILE_MAX = 20 * 1024 * 1024  # Caddy 25 MB dan katta so'rovni o'tkazmaydi
CHAT_GAP = 0.7  # bir o'quvchidan chat xabarlari orasidagi eng kam vaqt (soniya) — «spam» yo'q
QUIZ_XP, QUIZ_FAST_XP = 10, 5  # to'g'ri javob uchun XP, eng tez 3 kishiga qo'shimcha

ROOMS_KEY = web.AppKey("fz_rooms", dict) if hasattr(web, "AppKey") else "fz_rooms"


# ================================================================ token
def room_token(secret: str, live_id: int, user_id: int, ttl: int = TOKEN_TTL) -> str:
    return sign(secret, "room", f"{live_id}.{user_id}", ttl)


def read_room_token(secret: str, token: str) -> tuple[int, int] | None:
    got = verify(secret, "room", token)
    if not got or len(got) != 2:
        return None
    try:
        return int(got[0]), int(got[1])
    except ValueError:
        return None


# ================================================================ TURN / ICE
def ice_servers(cfg, user_id: int) -> list[dict]:
    servers: list[dict] = [{"urls": ["stun:stun.l.google.com:19302", "stun:stun.cloudflare.com:3478"]}]
    urls = list(cfg.turn_urls) or _default_turn_urls(cfg)
    if cfg.turn_secret and urls:  # coturn REST API: 12 soatlik vaqtinchalik login
        username = f"{int(time.time()) + 12 * 3600}:{user_id}"
        cred = base64.b64encode(hmac.new(cfg.turn_secret.encode(), username.encode(), hashlib.sha1).digest()).decode()
        servers.append({"urls": urls, "username": username, "credential": cred})
    elif cfg.turn_urls and cfg.turn_username:
        servers.append({"urls": list(cfg.turn_urls), "username": cfg.turn_username,
                        "credential": cfg.turn_password or ""})
    return servers


def _default_turn_urls(cfg) -> list[str]:
    host = re.sub(r"^https?://", "", (cfg.public_base_url or "")).split("/")[0].split(":")[0]
    return [f"turn:{host}:3478?transport=udp", f"turn:{host}:3478?transport=tcp"] if host else []


# ================================================================ xona holati (xotirada)
@dataclass
class Peer:
    pid: str
    ws: web.WebSocketResponse
    user_id: int
    name: str  # o'qituvchiga ko'rinadigan to'liq ism
    short: str  # sinfdoshlarga: «Aziza K.»
    role: str
    admitted: bool
    state: dict = field(default_factory=lambda: {"mic": False, "cam": True, "screen": False, "hand": False})
    can_speak: bool = False  # mikrofonlar yopiq bo'lsa ham o'qituvchi so'z bergan
    last_chat: float = 0.0

    def public(self, for_host: bool) -> dict:
        return {"pid": self.pid, "name": self.name if (for_host or self.role == HOST) else self.short,
                "role": self.role, "state": self.state, "can_speak": self.can_speak}


@dataclass
class Quiz:
    qid: int
    text: str
    options: list[str]
    correct: int
    image: str | None
    seconds: int
    started: float = field(default_factory=time.monotonic)
    answers: dict[int, tuple[int, int, str]] = field(default_factory=dict)  # user_id -> (variant, ms, ism)
    revealed: bool = False
    timer: asyncio.Task | None = None

    def public(self, host: bool) -> dict:
        left = max(0, self.seconds - int(time.monotonic() - self.started))
        d = {"id": self.qid, "text": self.text, "options": self.options, "image": self.image,
             "seconds": self.seconds, "left": left, "answered": len(self.answers)}
        if host:
            d["correct"] = self.correct
        return d


@dataclass
class Room:
    live_id: int
    lobby_on: bool = False
    peers: dict[str, Peer] = field(default_factory=dict)
    chat: list[dict] = field(default_factory=list)
    wb: list[dict] = field(default_factory=list)
    wb_all: bool = False  # o'quvchilar ham doskada chiza oladi
    wb_open: bool = False
    rec: bool = False
    mic_lock: bool = False  # o'quvchilar mikrofonni faqat o'qituvchi so'z berganda yoqadi
    chat_lock: bool = False
    quiz: Quiz | None = None
    quiz_n: int = 0
    scores: dict[int, dict] = field(default_factory=dict)  # dars reytingi: user_id -> {"name", "points", "right"}

    def admitted(self) -> list[Peer]:
        return [p for p in self.peers.values() if p.admitted]

    def students(self) -> list[Peer]:
        return [p for p in self.admitted() if p.role != HOST]

    def flags(self) -> dict:
        return {"lobby_on": self.lobby_on, "wb_all": self.wb_all, "wb_open": self.wb_open, "rec": self.rec,
                "mic_lock": self.mic_lock, "chat_lock": self.chat_lock}

    async def send(self, peer: Peer, msg: dict) -> None:
        if not peer.ws.closed:
            try:
                await peer.ws.send_json(msg)
            except (ConnectionResetError, RuntimeError):
                pass

    async def broadcast(self, msg: dict, skip: str | None = None, hosts_only: bool = False) -> None:
        for p in list(self.peers.values()):
            if p.pid != skip and p.admitted and (not hosts_only or p.role == HOST):
                await self.send(p, msg)

    async def broadcast_peer(self, kind: str, peer: Peer, **extra) -> None:
        """Ishtirokchi haqidagi xabar: o'qituvchiga to'liq ism, o'quvchilarga qisqa ism."""
        for p in list(self.peers.values()):
            if p.pid != peer.pid and p.admitted:
                await self.send(p, {"t": kind, "peer": peer.public(p.role == HOST), **extra})

    def top(self, n: int = 5) -> list[dict]:
        rows = sorted(self.scores.values(), key=lambda r: (-r["points"], r["name"]))
        return [{"name": r["name"], "points": r["points"], "right": r["right"]} for r in rows[:n]]


def _plain(text: str, limit: int) -> str:
    """Savol matni (bazadagi topshiriq sarlavhasi oddiy HTML bo'lishi mumkin) → oddiy matn."""
    s = re.sub(r"<br\s*/?>|</p>", "\n", str(text or ""), flags=re.I)
    s = unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"[ \t]+", " ", s).strip()[:limit]


def setup(app: web.Application, ctx) -> None:
    rooms: dict[int, Room] = {}
    app[ROOMS_KEY] = rooms  # testlar va kuzatuv uchun
    cfg = ctx.config
    secret = cfg.secret_key

    def _q(request: web.Request) -> tuple[int, int] | None:
        return read_room_token(secret, request.query.get("t", ""))

    async def _load(live_id: int, user_id: int) -> tuple[LiveLesson, User, str]:
        async with ctx.sessionmaker() as s:
            x, user = await s.get(LiveLesson, live_id), await s.get(User, user_id)
            if x is None or user is None or not user.is_active:
                raise AppError("Dars topilmadi", 404)
            role = LV.room_role(user, x)
            return x, user, role

    def _live_info(x: LiveLesson) -> dict:
        return {"id": x.id, "title": x.title, "teacher": x.teacher or "", "grade": x.grade,
                "starts_at": iso(x.starts_at), "duration": x.duration_min, "started_at": iso(x.started_at),
                "status": "live" if x.started_at else "waiting"}

    # ------------------------------------------------------------ sahifa va ma'lumot
    async def page(_: web.Request) -> web.Response:
        resp = web.FileResponse(STATIC_DIR / "room.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    async def room_redirect(request: web.Request) -> web.Response:
        raise web.HTTPFound("/room/" + (f"?{request.query_string}" if request.query_string else ""))

    async def info(request: web.Request) -> web.Response:
        got = _q(request)
        if not got:
            return web.json_response({"error": "Havola eskirgan — «Jonli darslar» sahifasidan qayta kiring",
                                      "code": "token"}, status=403)
        try:
            x, user, role = await _load(*got)
        except AppError as e:
            return web.json_response({"error": str(e), "code": e.code}, status=403)
        return web.json_response({
            "live": _live_info(x),
            "me": {"id": user.id, "name": user.full_name, "role": role, "avatar": user.avatar},
            "ice": ice_servers(cfg, user.id),
            "return": "/#/admin/live" if role == HOST else "/#/live",
        })

    # ------------------------------------------------------------ signal serveri
    async def ws_handler(request: web.Request) -> web.StreamResponse:
        origin = request.headers.get("Origin")
        if origin and urlparse(origin).netloc != request.host:  # boshqa saytdan ochilgan WebSocket
            return web.json_response({"error": "origin"}, status=403)
        got = _q(request)
        if not got:
            return web.json_response({"error": "token"}, status=403)
        try:
            x, user, role = await _load(*got)
        except AppError as e:
            return web.json_response({"error": str(e)}, status=403)
        room = rooms.get(x.id)
        if role != HOST and room is not None:
            others = [p for p in room.peers.values() if p.role != HOST and p.user_id != user.id]
            if len(others) >= cfg.room_max:
                return web.json_response({"error": "Xona to'la"}, status=403)
        ws = web.WebSocketResponse(heartbeat=25, max_msg_size=256 * 1024)
        await ws.prepare(request)
        room = rooms.get(x.id)
        if room is None:
            room = rooms[x.id] = Room(x.id)
        for old in [p for p in room.peers.values() if p.user_id == user.id]:  # qayta ulanish — eski seans yopiladi
            room.peers.pop(old.pid, None)
            await room.broadcast({"t": "leave", "pid": old.pid})
            await old.ws.close(code=4000, message=b"replaced")
        peer = Peer(secrets.token_hex(4), ws, user.id, user.full_name, short_name(user.full_name), role,
                    admitted=not (room.lobby_on and role != HOST))
        if role == HOST:
            peer.state["mic"] = True
        room.peers[peer.pid] = peer
        try:
            if peer.admitted:
                await _welcome(room, peer)
            else:
                await room.send(peer, {"t": "lobby", "pid": peer.pid})
                await room.broadcast({"t": "knock", "pid": peer.pid, "name": peer.name}, hosts_only=True)
            if role == HOST:
                await _start(room, force=False)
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
                    except Exception:  # noqa: BLE001 — bitta xato xabar xonani buzmasin
                        log.exception("room message %s", data.get("t"))
        finally:
            if room.peers.get(peer.pid) is peer:
                room.peers.pop(peer.pid, None)
                await room.broadcast({"t": "leave", "pid": peer.pid})
                await room.broadcast({"t": "lobby-left", "pid": peer.pid}, hosts_only=True)
            if not room.peers:
                if room.quiz and room.quiz.timer:
                    room.quiz.timer.cancel()
                rooms.pop(x.id, None)
        return ws

    async def _welcome(room: Room, peer: Peer) -> None:
        async with ctx.sessionmaker() as s:
            x = await s.get(LiveLesson, room.live_id)
            live = _live_info(x)
        host = peer.role == HOST
        await room.send(peer, {
            "t": "welcome", "pid": peer.pid, "role": peer.role, "live": live, **room.flags(),
            "peers": [p.public(host) for p in room.admitted() if p.pid != peer.pid],
            "chat": room.chat[-100:], "wb": room.wb[-4000:], "can_speak": peer.can_speak,
            "quiz": room.quiz.public(host) if room.quiz and not room.quiz.revealed else None,
            "my_answer": room.quiz.answers.get(peer.user_id, (None,))[0] if room.quiz else None,
            "top": room.top(),
            "lobby": [{"pid": p.pid, "name": p.name} for p in room.peers.values() if not p.admitted] if host else [],
        })
        await room.broadcast_peer("join", peer)

    async def _handle(room: Room, peer: Peer, d: dict) -> None:
        t = d.get("t")
        if t == "ping":
            return await room.send(peer, {"t": "pong"})
        if not peer.admitted:
            return
        host = peer.role == HOST
        if t == "signal":
            target = room.peers.get(str(d.get("to")))
            if target and target.admitted and target.pid != peer.pid:
                await room.send(target, {"t": "signal", "from": peer.pid, "data": d.get("data")})
        elif t == "state":
            st = d.get("state") or {}
            clean = {k: bool(v) for k, v in st.items() if k in STATE_KEYS and isinstance(v, (bool, int))}
            if not host:
                clean.pop("screen", None)  # ekranni faqat o'qituvchi ulashadi
                if room.mic_lock and not peer.can_speak:
                    clean["mic"] = False
            peer.state.update(clean)
            await room.broadcast({"t": "state", "pid": peer.pid, "state": peer.state}, skip=peer.pid)
        elif t == "chat":
            await _chat(room, peer, d)
        elif t == "react" and d.get("emoji") in REACTIONS:
            await room.broadcast({"t": "react", "pid": peer.pid, "emoji": d["emoji"]})
        elif t == "wb":
            op = d.get("op")
            if not isinstance(op, dict) or len(json.dumps(op)) > 20000:
                return
            if not host and not room.wb_all:
                return
            if op.get("k") == "clear":
                if not host:
                    return
                room.wb.clear()
            else:
                room.wb.append(op)
                del room.wb[:-6000]
            await room.broadcast({"t": "wb", "op": op}, skip=peer.pid)
        elif host and t == "wb-open":
            room.wb_open = bool(d.get("open"))
            await room.broadcast({"t": "wb-open", "open": room.wb_open, "by": peer.name}, skip=peer.pid)
        elif host and t in ("wb-all", "mic-lock", "chat-lock", "lobby"):
            key = {"wb-all": "wb_all", "mic-lock": "mic_lock", "chat-lock": "chat_lock", "lobby": "lobby_on"}[t]
            setattr(room, key, bool(d.get("on")))
            if t == "mic-lock" and room.mic_lock:
                for p in room.students():
                    p.can_speak = False
                    if p.state.get("mic"):
                        await room.send(p, {"t": "mute", "by": peer.name})
            await room.broadcast({"t": "flags", **room.flags()})
        elif host and t == "speak":
            p = room.peers.get(str(d.get("pid")))
            if p and p.role != HOST:
                p.can_speak = bool(d.get("on"))
                if p.can_speak:
                    p.state["hand"] = False
                await room.send(p, {"t": "speak", "on": p.can_speak, "by": peer.name})
                if not p.can_speak and room.mic_lock:
                    await room.send(p, {"t": "mute", "by": peer.name})
                await room.broadcast({"t": "state", "pid": p.pid, "state": p.state, "can_speak": p.can_speak})
        elif host and t == "admit":
            for p in list(room.peers.values()):
                if not p.admitted and (d.get("pid") in (p.pid, "all")):
                    p.admitted = True
                    await _welcome(room, p)
        elif host and t == "deny":
            p = room.peers.get(str(d.get("pid")))
            if p and not p.admitted:
                await room.send(p, {"t": "denied"})
                await p.ws.close()
        elif host and t == "mute":
            for p in room.admitted():
                if p.pid != peer.pid and p.role != HOST and d.get("pid") in (p.pid, "all"):
                    await room.send(p, {"t": "mute", "by": peer.name})
        elif host and t == "kick":
            p = room.peers.get(str(d.get("pid")))
            if p and p.role != HOST:
                await room.send(p, {"t": "kicked"})
                await p.ws.close()
        elif host and t == "rec":
            room.rec = bool(d.get("on"))
            await room.broadcast({"t": "flags", **room.flags()})
        elif host and t == "start":
            await _start(room, force=True)
        elif host and t == "end":
            await _end(room, peer)
        elif host and t == "quiz":
            await _quiz_start(room, d.get("q") or {})
        elif host and t == "quiz-reveal":
            await _quiz_reveal(room)
        elif host and t == "quiz-close":
            if room.quiz and room.quiz.timer:
                room.quiz.timer.cancel()
            room.quiz = None
            await room.broadcast({"t": "quiz-close"})
        elif t == "quiz-answer" and not host:
            await _quiz_answer(room, peer, d)

    async def _chat(room: Room, peer: Peer, d: dict) -> None:
        host = peer.role == HOST
        if room.chat_lock and not host:
            return await room.send(peer, {"t": "notice", "text": "O'qituvchi chatni vaqtincha yopdi"})
        now = time.monotonic()
        if not host and now - peer.last_chat < CHAT_GAP:
            return
        peer.last_chat = now
        text = str(d.get("text") or "")[:500 if not host else 2000].strip()
        f = d.get("file") if host and isinstance(d.get("file"), dict) else None
        fobj = {k: str(f.get(k))[:400] for k in ("url", "name", "size")} if f else None
        if fobj and not fobj["url"].startswith("/m/"):
            fobj = None
        if not text and not fobj:
            return
        name = peer.name if host else peer.short
        try:
            async with ctx.sessionmaker() as s:
                s.add(LiveChat(live_id=room.live_id, user_id=peer.user_id, name=peer.name[:120],
                               text=(text + (f"\n📎 {fobj['name']}" if fobj else ""))[:2500]))
                await s.commit()
        except Exception:  # noqa: BLE001 — chat ishlashda davom etadi
            log.exception("room chat save")
        item = {"t": "chat", "pid": peer.pid, "name": name, "role": peer.role, "text": text, "file": fobj,
                "at": iso(utcnow())}
        room.chat.append(item)
        del room.chat[:-300]
        await room.broadcast(item)

    async def _start(room: Room, force: bool) -> None:
        async with ctx.sessionmaker() as s:
            x = await s.get(LiveLesson, room.live_id)
            if x.started_at is not None or x.ended_at is not None:
                return
            if not force and utcnow() < x.starts_at - timedelta(minutes=5):
                return
            x.started_at = utcnow()
            await s.commit()
            live = _live_info(x)
        await room.broadcast({"t": "lesson", "live": live})

    async def _end(room: Room, by: Peer) -> None:
        async with ctx.sessionmaker() as s:
            x = await s.get(LiveLesson, room.live_id)
            now = utcnow()
            x.started_at = x.started_at or now
            x.ended_at = now
            await s.commit()
        if room.quiz and room.quiz.timer:
            room.quiz.timer.cancel()
        peers = list(room.peers.values())
        for p in peers:  # avval hammaga xabar, keyin yopish (o'qituvchining o'zi yozuvni yakunlab chiqadi)
            await room.send(p, {"t": "ended", "by": by.name})
        for p in peers:
            if p.pid != by.pid:
                await p.ws.close()

    # ------------------------------------------------------------ jonli viktorina (o'yin)
    async def _quiz_start(room: Room, q: dict) -> None:
        text = _plain(q.get("text"), 600)
        options = [_plain(o, 160) for o in (q.get("options") or []) if _plain(o, 160)][:6]
        try:
            correct = int(q.get("correct"))
        except (TypeError, ValueError):
            correct = -1
        if not text or len(options) < 2 or not 0 <= correct < len(options):
            return
        image = str(q.get("image") or "")[:600] or None
        if image and not image.startswith("/m/"):
            image = None
        seconds = max(10, min(int(q.get("seconds") or 30), 180))
        if room.quiz and room.quiz.timer:
            room.quiz.timer.cancel()
        room.quiz_n += 1
        quiz = room.quiz = Quiz(room.quiz_n, text, options, correct, image, seconds)

        async def auto_reveal():
            await asyncio.sleep(seconds + 1)
            if room.quiz is quiz and not quiz.revealed:
                await _quiz_reveal(room)

        quiz.timer = asyncio.create_task(auto_reveal())
        for p in room.admitted():
            await room.send(p, {"t": "quiz", "q": quiz.public(p.role == HOST)})

    async def _quiz_answer(room: Room, peer: Peer, d: dict) -> None:
        quiz = room.quiz
        if quiz is None or quiz.revealed or d.get("id") != quiz.qid or peer.user_id in quiz.answers:
            return
        ms = int((time.monotonic() - quiz.started) * 1000)
        if ms > (quiz.seconds + 2) * 1000:
            return
        try:
            choice = int(d.get("i"))
        except (TypeError, ValueError):
            return
        if not 0 <= choice < len(quiz.options):
            return
        quiz.answers[peer.user_id] = (choice, ms, peer.short)
        await room.send(peer, {"t": "quiz-ok", "id": quiz.qid, "i": choice})
        await room.broadcast({"t": "quiz-progress", "id": quiz.qid, "answered": len(quiz.answers),
                              "total": len(room.students())}, hosts_only=True)
        if len(quiz.answers) >= len(room.students()) > 0:
            await _quiz_reveal(room)  # hamma javob berdi — kutish shart emas

    async def _quiz_reveal(room: Room) -> None:
        quiz = room.quiz
        if quiz is None or quiz.revealed:
            return
        quiz.revealed = True
        if quiz.timer and quiz.timer is not asyncio.current_task():
            quiz.timer.cancel()
        counts = [0] * len(quiz.options)
        for choice, _, _ in quiz.answers.values():
            counts[choice] += 1
        right = sorted(((ms, uid, name) for uid, (c, ms, name) in quiz.answers.items() if c == quiz.correct))
        gains: dict[int, int] = {}
        for n, (ms, uid, name) in enumerate(right):
            gains[uid] = QUIZ_XP + (QUIZ_FAST_XP if n < 3 else 0)
            row = room.scores.setdefault(uid, {"name": name, "points": 0, "right": 0})
            row["points"] += gains[uid]
            row["right"] += 1
        if gains:
            try:
                async with ctx.sessionmaker() as s:
                    for uid, amount in gains.items():
                        s.add(XpEntry(user_id=uid, course_id=None, amount=amount, reason="live", ref_id=room.live_id))
                    await s.commit()
            except Exception:  # noqa: BLE001
                log.exception("quiz xp")
        base = {"t": "quiz-result", "id": quiz.qid, "correct": quiz.correct, "counts": counts,
                "answered": len(quiz.answers), "total": len(room.students()),
                "fast": [{"name": name, "ms": ms} for ms, _, name in right[:3]], "top": room.top()}
        for p in room.admitted():
            mine = quiz.answers.get(p.user_id)
            await room.send(p, {**base, "mine": None if mine is None else mine[0], "xp": gains.get(p.user_id, 0)})

    # ------------------------------------------------------------ savollar banki (o'qituvchi viktorina uchun tanlaydi)
    async def bank(request: web.Request) -> web.Response:
        got = _q(request)
        if not got:
            return web.json_response({"error": "token"}, status=403)
        try:
            x, _user, role = await _load(*got)
        except AppError as e:
            return web.json_response({"error": str(e)}, status=403)
        if role != HOST:
            return web.json_response({"error": "Faqat o'qituvchi"}, status=403)
        q = (select(Task, Lesson.title, Course.title).join(Lesson, Task.lesson_id == Lesson.id)
             .join(Course, Lesson.course_id == Course.id)
             .where(Task.type.in_(("single", "true_false")), Course.status != "archived"))
        if x.grade:
            q = q.where(Course.grade == x.grade)
        if x.subject:
            q = q.where(Course.subject == x.subject)
        out: list[dict] = []
        async with ctx.sessionmaker() as s:
            rows = list(await s.execute(q.order_by(Course.id, Lesson.position, Task.position).limit(400)))
            for task, lesson_title, course_title in rows:
                d = task.data or {}
                if task.type == "single":
                    opts = d.get("options") or []
                    ids = [o.get("id") for o in opts]
                    options = [_plain(o.get("text"), 160) for o in opts]
                    correct = ids.index(d.get("correct")) if d.get("correct") in ids else 0
                else:
                    options, correct = ["To'g'ri", "Noto'g'ri"], 0 if d.get("correct", True) else 1
                if len([o for o in options if o]) < 2:
                    continue
                image = None
                if task.media_id:
                    m = await s.get(Media, task.media_id)
                    if m is not None and m.kind == "image" and not m.deleted_at:
                        image = MD.link(cfg, m)
                out.append({"id": task.id, "text": _plain(task.title, 600), "options": options, "correct": correct,
                            "image": image, "lesson": lesson_title, "course": course_title,
                            "level": G.LEVELS.get(task.level or 0, "")})
        return web.json_response({"items": out})

    # ------------------------------------------------------------ yozuv (o'qituvchi brauzeri yozib yuklaydi)
    async def _host_of(request: web.Request) -> tuple[LiveLesson, User] | None:
        got = _q(request)
        if not got:
            return None
        async with ctx.sessionmaker() as s:  # dars tugagach ham oxirgi bo'laklar qabul qilinadi (token 6 soat)
            x, user = await s.get(LiveLesson, got[0]), await s.get(User, got[1])
        if x is None or user is None or not user.is_staff or not user.is_active:
            return None
        return x, user

    def _rec_paths(live_id: int, rid: str) -> tuple[str, Path]:
        rel_base = f"rec/{live_id}/{rid}"
        return rel_base, MD.root(cfg) / rel_base

    async def rec_chunk(request: web.Request) -> web.Response:
        rid = request.query.get("rid", "")
        got = await _host_of(request)
        if got is None or not re.fullmatch(r"[a-f0-9]{16,32}", rid):
            return web.json_response({"error": "Yozuvni o'qituvchi yuklaydi"}, status=403)
        x, user = got
        seq = int(request.query.get("seq", "0") or 0)
        ext = "mp4" if "mp4" in (request.content_type or "") else "webm"
        _, base = _rec_paths(x.id, rid)
        meta_p = base.with_suffix(".json")
        base.parent.mkdir(parents=True, exist_ok=True)
        meta = json.loads(meta_p.read_text()) if meta_p.exists() else {"seq": 0, "uid": user.id, "ext": ext, "size": 0}
        if meta.get("uid") != user.id or meta.get("done"):
            return web.json_response({"error": "yozuv yopilgan"}, status=409)
        if seq <= meta["seq"]:
            return web.json_response({"ok": True, "dup": True})
        if seq != meta["seq"] + 1:
            return web.json_response({"error": "tartib", "expect": meta["seq"] + 1}, status=409)
        dest = base.with_suffix("." + meta["ext"])
        size = 0
        with dest.open("ab") as fh:
            async for chunk in request.content.iter_chunked(64 * 1024):
                size += len(chunk)
                if size > MAX_CHUNK or meta["size"] + size > MAX_RECORDING:
                    fh.truncate(meta["size"])
                    return web.json_response({"error": "juda katta"}, status=413)
                fh.write(chunk)
        meta.update(seq=seq, size=meta["size"] + size)
        meta_p.write_text(json.dumps(meta))
        return web.json_response({"ok": True, "size": meta["size"]})

    async def rec_done(request: web.Request) -> web.Response:
        rid = request.query.get("rid", "")
        got = await _host_of(request)
        if got is None or not re.fullmatch(r"[a-f0-9]{16,32}", rid):
            return web.json_response({"error": "token"}, status=403)
        x, user = got
        rel_base, base = _rec_paths(x.id, rid)
        meta_p = base.with_suffix(".json")
        if not meta_p.exists():
            return web.json_response({"error": "topilmadi"}, status=404)
        meta = json.loads(meta_p.read_text())
        if meta.get("uid") != user.id:
            return web.json_response({"error": "topilmadi"}, status=404)
        if meta.get("done"):
            return web.json_response({"ok": True, "id": meta.get("media_id")})
        dur = max(0, min(int(float(request.query.get("dur", "0") or 0)), 6 * 3600))
        async with ctx.sessionmaker() as s:
            live = await s.get(LiveLesson, x.id)
            stamp = (live.started_at or live.starts_at).strftime("%d.%m.%Y")
            m = await MD.register(s, user, f"{rel_base}.{meta['ext']}", f"dars-{x.id}-{rid[:6]}.{meta['ext']}",
                                  f"video/{meta['ext']}", meta["size"], title=f"Yozuv: {live.title} ({stamp})")
            if dur >= 60 or live.recording_media_id is None:  # bir necha qisqa yozuv bo'lsa — eng so'nggi uzuni
                live.recording_media_id = m.id
            await s.commit()
            meta.update(done=True, media_id=m.id, dur=dur)
        meta_p.write_text(json.dumps(meta))
        return web.json_response({"ok": True, "id": meta["media_id"]})

    # ------------------------------------------------------------ chatga fayl (o'qituvchi: ish varag'i, rasm)
    async def chat_file(request: web.Request) -> web.Response:
        got = await _host_of(request)
        if got is None:
            return web.json_response({"error": "Faylni o'qituvchi yuboradi"}, status=403)
        _, user = got
        reader = await request.multipart()
        part = await reader.next()
        if part is None or not getattr(part, "filename", None):
            return web.json_response({"error": "Fayl yo'q"}, status=400)
        rel = MD.new_disk_name(part.filename)
        dest = MD.root(cfg) / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        with dest.open("wb") as fh:
            while chunk := await part.read_chunk(256 * 1024):
                size += len(chunk)
                if size > CHAT_FILE_MAX:
                    fh.close()
                    dest.unlink(missing_ok=True)
                    return web.json_response({"error": "Fayl 20 MB dan katta"}, status=413)
                fh.write(chunk)
        async with ctx.sessionmaker() as s:
            m = await MD.register(s, user, rel, part.filename[:200], part.headers.get("Content-Type", ""), size)
            await s.commit()
            out = MD.describe(cfg, m)
        return web.json_response({"url": out["url"], "name": out["name"], "size": size})

    r = app.router
    r.add_get("/room", room_redirect)
    r.add_get("/room/", page)
    r.add_get("/room/info", info)
    r.add_get("/room/ws", ws_handler)
    r.add_get("/room/bank", bank)
    r.add_post("/room/rec", rec_chunk)
    r.add_post("/room/rec/done", rec_done)
    r.add_post("/room/file", chat_file)


def stats(app: web.Application) -> list[dict[str, Any]]:
    """Hozir ochiq xonalar (administrator paneli uchun)."""
    rooms: dict[int, Room] = app.get(ROOMS_KEY, {})
    return [{"live_id": k, "students": len(v.students()), "teacher": any(p.role == HOST for p in v.admitted())}
            for k, v in rooms.items()]
