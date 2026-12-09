"""Veb-ilova (aiohttp): sahifa, kirish, API, imzolangan fayllar (video Range bilan), sertifikat sahifasi.

Kirish — telefon + parol, HttpOnly cookie. API so'rovlari ``X-Fz: 1`` sarlavhasini talab qiladi (CSRF himoyasi:
boshqa saytdan yuborilgan forma bu sarlavhani qo'ya olmaydi).
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import quote

from aiohttp import web
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..config import Config
from ..models import Role, User
from ..security import verify
from ..services import accounts as A
from ..services import lms as L
from ..services import media as MD
from ..services.errors import AppError

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"
API_HEADER = "X-Fz"
_RK = getattr(web, "RequestKey", None)  # aiohttp ≥ 3.12
WS = _RK("ws", object) if _RK else "ws"  # joriy sessiya (WebSession)
ACCOUNT = _RK("account", object) if _RK else "account"  # kirgan akkaunt (ota-ona yoki xodim)


@dataclass
class Ctx:
    config: Config
    sessionmaker: async_sessionmaker[AsyncSession]

    @property
    def tz(self) -> str:
        return self.config.tz


Handler = Callable[[AsyncSession, Ctx, User, web.Request, dict], Awaitable[Any]]


def _client(request: web.Request, trust_proxy: bool = False) -> tuple[str, str]:
    # X-Forwarded-For faqat ilova proksi (Caddy/nginx) ortida bo'lsa ishonchli — aks holda uni soxtalashtirib
    # kirish urinishlari chegarasini aylanib o'tish mumkin
    fwd = request.headers.get("X-Forwarded-For", "") if trust_proxy else ""
    ip = fwd.split(",")[0].strip() or request.remote or "?"
    return ip, request.headers.get("User-Agent", "")


def _secure(ctx: Ctx, request: web.Request) -> bool:
    return request.secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https" or ctx.config.secure_cookies


def set_cookie(ctx: Ctx, request: web.Request, resp: web.StreamResponse, value: str) -> None:
    resp.set_cookie(A.COOKIE, value, max_age=A.SESSION_DAYS * 86400, httponly=True, secure=_secure(ctx, request),
                    samesite="Lax", path="/")


async def read_json(request: web.Request) -> dict:
    if request.method != "POST" or not request.can_read_body:
        return {}
    if request.content_type not in ("application/json", "text/plain", ""):
        return {}
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        raise AppError("JSON noto'g'ri") from None
    return body if isinstance(body, dict) else {}


def endpoint(ctx: Ctx, fn: Handler, roles: tuple[str, ...] | None = None,
             account_roles: tuple[str, ...] | None = None, raw_body: bool = False):
    """``roles`` — hozir ishlayotgan odam (ota-ona farzandni tanlagan bo'lsa — farzand); ``account_roles`` — kirgan akkaunt."""
    async def handler(request: web.Request) -> web.StreamResponse:
        if request.headers.get(API_HEADER) != "1":
            return web.json_response({"error": "Kirish talab qilinadi", "code": "auth"}, status=401)
        try:
            body = {} if raw_body else await read_json(request)
        except AppError as e:
            return web.json_response({"error": str(e), "code": e.code}, status=e.status)
        async with ctx.sessionmaker() as session:
            got = await A.from_cookie(session, request.cookies.get(A.COOKIE))
            if got is None:
                await session.commit()
                return web.json_response({"error": "Iltimos, qaytadan kiring", "code": "auth"}, status=401)
            ws, account, child = got
            user = child or account
            if account_roles and account.role not in account_roles:
                await session.commit()
                return web.json_response({"error": "Ruxsat yo'q", "code": "forbidden"}, status=403)
            if roles and user.role not in roles:
                await session.commit()
                return web.json_response({"error": "Ruxsat yo'q", "code": "forbidden"}, status=403)
            request[WS], request[ACCOUNT] = ws, account
            try:
                result = await fn(session, ctx, user, request, body)
                await session.commit()
            except AppError as e:
                await session.rollback()
                return web.json_response({"error": str(e), "code": e.code}, status=e.status)
            except Exception:  # noqa: BLE001
                await session.rollback()
                log.exception("api error: %s %s", request.method, request.path)
                return web.json_response({"error": "Server xatosi, birozdan keyin urinib ko'ring", "code": "server"},
                                         status=500)
        if isinstance(result, web.StreamResponse):
            return result
        return web.json_response(result if result is not None else {"ok": True})
    return handler


class RateLimit:
    """Kirish urinishlari: bir IP dan 10 daqiqada 20 ta muvaffaqiyatsiz urinish."""

    def __init__(self, limit: int = 20, window: float = 600):
        self.limit, self.window, self.hits = limit, window, {}

    def blocked(self, key: str) -> bool:
        now = time.monotonic()
        hits = [t for t in self.hits.get(key, []) if now - t < self.window]
        self.hits[key] = hits
        return len(hits) >= self.limit

    def hit(self, key: str) -> None:
        self.hits.setdefault(key, []).append(time.monotonic())
        if len(self.hits) > 10000:
            self.hits.clear()


def build_app(ctx: Ctx) -> web.Application:
    app = web.Application(client_max_size=20 * 1024 * 1024)
    limiter = RateLimit()

    async def index(_: web.Request) -> web.Response:
        resp = web.FileResponse(STATIC_DIR / "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    async def health(_: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def auth_info(_: web.Request) -> web.Response:
        """Kirish sahifasi uchun: platforma nomi, aloqa, demo akkauntlar bormi."""
        from ..models import Setting
        from ..services import settings as SET

        async with ctx.sessionmaker() as session:
            demo = await session.get(Setting, "demo_seeded") is not None
            school = await SET.get(session, "school_name")
            support = await SET.get(session, "support_phone") or await SET.get(session, "support_telegram")
        return web.json_response({"school": school, "demo": demo, "support": support or ""})

    async def static_headers(request: web.Request, response: web.StreamResponse) -> None:
        # JS/CSS har safar tekshiriladi (304 bilan tez) — yangilanish darhol ko'rinadi
        if request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")

    app.on_response_prepare.append(static_headers)

    async def auth_register(request: web.Request) -> web.Response:
        ip, ua = _client(request, ctx.config.trust_proxy)
        if limiter.blocked(ip):
            return web.json_response({"error": "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring"}, status=429)
        try:
            body = await read_json(request)
            async with ctx.sessionmaker() as session:
                user = await A.register_parent(session, body.get("name", ""), body.get("phone", ""),
                                               body.get("password", ""))
                child = None
                if body.get("child_name"):
                    child = await A.add_child(session, user, body["child_name"], body.get("grade"),
                                              body.get("avatar", ""), body.get("target", ""))
                cookie = await A.create_session(session, user, ip, ua, child_id=None)
                await session.commit()
        except AppError as e:
            limiter.hit(ip)
            return web.json_response({"error": str(e), "code": e.code}, status=e.status)
        resp = web.json_response({"ok": True, "child_id": child.id if child else None})
        set_cookie(ctx, request, resp, cookie)
        return resp

    async def auth_login(request: web.Request) -> web.Response:
        ip, ua = _client(request, ctx.config.trust_proxy)
        if limiter.blocked(ip):
            return web.json_response({"error": "Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring"}, status=429)
        try:
            body = await read_json(request)
            async with ctx.sessionmaker() as session:
                user = await A.login(session, body.get("phone", ""), body.get("password", ""))
                kids = await A.children(session, user) if user.role == Role.PARENT else []
                cookie = await A.create_session(session, user, ip, ua)
                await session.commit()
        except AppError as e:
            limiter.hit(ip)
            return web.json_response({"error": str(e), "code": e.code}, status=e.status)
        resp = web.json_response({"ok": True, "role": user.role, "children": len(kids)})
        set_cookie(ctx, request, resp, cookie)
        return resp

    async def auth_logout(request: web.Request) -> web.Response:
        if request.headers.get(API_HEADER) != "1":
            return web.json_response({"ok": False}, status=400)
        async with ctx.sessionmaker() as session:
            await A.revoke(session, request.cookies.get(A.COOKIE))
            await session.commit()
        resp = web.json_response({"ok": True})
        resp.del_cookie(A.COOKIE, path="/")
        return resp

    async def media_file(request: web.Request) -> web.StreamResponse:
        """Imzolangan havola: video xotiraga olinmay, Range bilan bo'lib-bo'lib beriladi."""
        mid = request.match_info["id"]
        got = verify(ctx.config.secret_key, "media", request.query.get("k", ""))
        if not got or got[0] != mid:
            return web.Response(status=403, text="Havola eskirgan — sahifani yangilang")
        async with ctx.sessionmaker() as session:
            m = await MD.get_media(session, mid)
        if m is None:
            return web.Response(status=404, text="Fayl topilmadi")
        path = MD.disk_path(ctx.config, m)
        if path is None:
            return web.Response(status=404, text="Fayl serverda yo'q")
        inline = m.kind in ("video", "audio", "image", "pdf") and not request.query.get("dl")
        disp = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(m.file_name or f'fayl-{m.id}')}"
        resp = web.FileResponse(path, headers={"Cache-Control": "private, max-age=3600", "Content-Disposition": disp,
                                               "X-Content-Type-Options": "nosniff"})
        if m.mime:
            resp.content_type = m.mime
        if m.kind == "image" or "svg" in (m.mime or ""):
            # SVG ichidagi skript to'g'ridan-to'g'ri ochilganda ham ishlamasin
            resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
        return resp

    async def cert_page(request: web.Request) -> web.Response:
        async with ctx.sessionmaker() as session:
            info = await L.certificate_by_code(session, request.match_info["code"])
        if info is None:
            return web.Response(status=404, content_type="text/html", text=(
                "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                "<body style='font:18px system-ui;padding:40px;text-align:center'><h2>Sertifikat topilmadi</h2>"))
        issued = info["issued_at"].strftime("%d.%m.%Y")
        grade = f"{info['grade']}-sinf · " if info.get("grade") else ""
        return web.Response(content_type="text/html", text=CERT_HTML.format(
            color=escape(info["color"]), student=escape(info["student"]), course=escape(info["course"]),
            score=round(info["score"]), issued=issued, code=escape(info["code"]), grade=escape(grade)))

    r = app.router
    r.add_get("/", index)
    r.add_get("/health", health)
    r.add_static("/static/", STATIC_DIR, append_version=False)
    r.add_get("/auth/info", auth_info)
    r.add_post("/auth/register", auth_register)
    r.add_post("/auth/login", auth_login)
    r.add_post("/auth/logout", auth_logout)
    r.add_get("/m/{id}", media_file)
    r.add_get("/cert/{code}", cert_page)

    def add(method: str, path: str, fn: Handler, roles=None, account_roles=None, raw_body: bool = False) -> None:
        r.add_route(method, "/api/" + path, endpoint(ctx, fn, roles, account_roles, raw_body))

    from .api import register as register_api
    from .admin_api import register as register_admin

    register_api(add)
    register_admin(add)

    from .room import setup as setup_room

    setup_room(app, ctx)  # ilova ichidagi video dars: /room/

    async def spa_fallback(request: web.Request) -> web.StreamResponse:
        raise web.HTTPFound("/")

    r.add_get("/app", spa_fallback)
    return app


CERT_HTML = """<!doctype html><html lang="uz"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Sertifikat {code}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nunito:wght@600;800;900&display=swap">
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4f1ff;font-family:Nunito,system-ui,sans-serif;color:#1d1640}}
.c{{width:min(760px,94vw);background:#fff;border-radius:28px;padding:48px 40px;text-align:center;
border:10px solid {color};box-shadow:0 20px 60px rgba(60,40,140,.18);position:relative}}
.m{{font-size:64px}} h1{{margin:6px 0 2px;font-size:40px;letter-spacing:.04em;color:{color}}}
.s{{color:#6b6390;font-weight:700}} .n{{font-size:34px;font-weight:900;margin:22px 0 6px}}
.k{{font-size:20px;font-weight:800}} .f{{display:flex;justify-content:space-between;margin-top:34px;color:#6b6390;font-weight:700}}
@media print{{body{{background:#fff}} .c{{box-shadow:none}} button{{display:none}}}}
button{{margin-top:22px;border:0;background:{color};color:#fff;font:800 16px Nunito,system-ui;padding:12px 22px;border-radius:14px;cursor:pointer}}
</style></head><body><div class="c"><div class="m">🎓</div><h1>SERTIFIKAT</h1>
<div class="s">Farzandim — Prezident va ixtisoslashtirilgan maktablarga tayyorlov platformasi</div>
<div class="n">{student}</div><div class="s">quyidagi kursni muvaffaqiyatli tugatdi:</div>
<div class="k">{grade}{course}</div><div class="s" style="margin-top:8px">O'rtacha natija: {score}%</div>
<div class="f"><span>Sana: {issued}</span><span>Raqam: {code}</span></div>
<button onclick="print()">Chop etish</button></div></body></html>"""
