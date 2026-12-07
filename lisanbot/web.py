"""HTTP server: Stripe, Zoom va Quo webhooklari, /health (tashqi monitoring uchun)."""
from __future__ import annotations

import asyncio
import json
import logging

from aiohttp import web
from sqlalchemy import func, select, text

from .domain.timeutil import utcnow
from .models import Outbox
from .services import integrations, payments, quo
from .services.core import Ctx

log = logging.getLogger(__name__)
_bg: set[asyncio.Task] = set()  # fondagi webhook ishlari (yig'ib olinmasin)


def build_app(ctx: Ctx) -> web.Application:
    app = web.Application(client_max_size=2 * 1024 * 1024)

    async def health(_: web.Request) -> web.Response:
        try:
            async with ctx.sessionmaker() as s:
                await s.execute(text("SELECT 1"))
                backlog = await s.scalar(select(func.count(Outbox.id)).where(
                    Outbox.sent_at.is_(None), Outbox.send_after <= utcnow()))
        except Exception as e:  # noqa: BLE001
            return web.json_response({"ok": False, "error": str(e)[:200]}, status=503)
        status = 200 if (backlog or 0) < 500 else 503
        return web.json_response({"ok": status == 200, "outbox_backlog": backlog}, status=status)

    async def stripe_hook(request: web.Request) -> web.Response:
        if not ctx.config.stripe_webhook_secret:
            return web.Response(status=404)
        payload = await request.read()
        import stripe

        try:
            stripe.Webhook.construct_event(payload, request.headers.get("Stripe-Signature"),
                                           ctx.config.stripe_webhook_secret)
        except (ValueError, stripe.SignatureVerificationError):
            return web.Response(status=400, text="bad signature")
        event = json.loads(payload)
        async with ctx.sessionmaker() as s:
            res = await payments.handle_stripe_event(s, ctx, event)
            await s.commit()
        log.info("stripe %s -> %s", event.get("type"), res)
        return web.json_response({"ok": True, "result": res})

    async def zoom_hook(request: web.Request) -> web.Response:
        secret = ctx.config.zoom_webhook_secret
        if not secret:
            return web.Response(status=404)
        body = await request.read()
        if not integrations.zoom_signature_ok(secret, request.headers.get("x-zm-request-timestamp"), body,
                                              request.headers.get("x-zm-signature")):
            return web.Response(status=401)
        event = json.loads(body)
        if event.get("event") == "endpoint.url_validation":
            return web.json_response(integrations.zoom_url_validation(secret, event["payload"]["plainToken"]))
        async with ctx.sessionmaker() as s:
            res = await integrations.handle_zoom_event(s, ctx, event)
            await s.commit()
        log.info("zoom %s -> %s", event.get("event"), res)
        return web.json_response({"ok": True, "result": res})

    async def quo_hook(request: web.Request) -> web.Response:
        # Quo (IP telefoniya): qo'ng'iroq tugadi / yozuv, xulosa, matn tayyor
        secret = ctx.config.quo_webhook_secret
        if not secret:
            return web.Response(status=404)
        body = await request.read()
        if not quo.signature_ok(secret, request.headers, body):
            log.warning("quo: imzo mos kelmadi")
            return web.Response(status=401)
        try:
            event = json.loads(body)
        except ValueError:
            return web.Response(status=400)
        if not isinstance(event, dict):
            return web.Response(status=400)
        async with ctx.sessionmaker() as s:
            res = await quo.handle_event(s, ctx, event)
            await s.commit()
        log.info("quo %s -> %s", event.get("type"), res)
        return web.json_response({"ok": True, "result": res})

    async def amocrm_hook(request: web.Request) -> web.Response:
        # amoCRM → lid/kontakt o'zgardi: panelda darhol yangilanadi (aks holda har daqiqalik sinxronda)
        import secrets as _secrets

        from .services import crm

        secret = ctx.config.crm_webhook_secret
        given = request.match_info.get("secret", "")
        if not secret or not _secrets.compare_digest(given.encode(), secret.encode()):
            return web.Response(status=404)
        c = crm.get(ctx)
        if c is None:
            return web.Response(status=404)
        form = {k: str(v) for k, v in (await request.post()).items()}

        async def apply() -> None:
            try:
                await crm.call(c.engine.handle_webhook, form)
            except Exception:  # keyingi sinxron baribir yangilaydi
                log.exception("amoCRM webhook")

        task = asyncio.create_task(apply())  # amoCRM javobni 2 soniyada kutadi — ishni fonda qilamiz
        _bg.add(task)
        task.add_done_callback(_bg.discard)
        return web.Response(text="ok")

    async def go(request: web.Request) -> web.Response:
        # Reklama tugmasi → shu sahifa: bosish yoziladi (Meta kampaniya/reklama nomlari bilan) va Telegram bot ochiladi
        from .services import adbot

        code = request.match_info["code"][:24]
        bot = ctx.bot_username or ""
        async with ctx.sessionmaker() as s:
            if adbot.is_crawler(request.headers.get("User-Agent")):
                from sqlalchemy import select

                from .models import AdLink

                ok, token = bool(await s.scalar(select(AdLink.id).where(AdLink.code == code))), None
            else:
                v = await adbot.click(s, code, dict(request.query))
                await s.commit()
                ok, token = v is not None, (v.token if v else None)
        url = f"https://t.me/{bot}" + (f"?start=g_{token}" if token else "")
        return web.Response(text=_go_page(url, ok), content_type="text/html", status=200 if ok else 404,
                            headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})

    from .webapp.api import setup as setup_webapp

    setup_webapp(app, ctx)
    from .webapp.room import setup as setup_room

    setup_room(app, ctx)  # ilova ichidagi video dars
    app.router.add_get("/health", health)
    app.router.add_post("/webhooks/stripe", stripe_hook)
    app.router.add_post("/webhooks/zoom", zoom_hook)
    app.router.add_post("/webhooks/quo", quo_hook)
    app.router.add_post("/webhooks/amocrm/{secret}", amocrm_hook)
    app.router.add_get("/go/{code}", go)
    return app


def _go_page(url: str, ok: bool) -> str:
    """Reklamadan keyingi oraliq sahifa: darhol Telegram'ni ochadi; ochilmasa — katta tugma."""
    from html import escape

    u = escape(url, quote=True)
    head = (f'<meta http-equiv="refresh" content="0;url={u}">' if ok else "")
    title = "Telegram ochilmoqda…" if ok else "Havola eskirgan"
    sub = ("Agar Telegram o'zi ochilmasa — pastdagi tugmani bosing." if ok else
           "Bu reklama havolasi endi ishlamaydi. Botimizga to'g'ridan-to'g'ri kiring:")
    return f"""<!doctype html><html lang="uz"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Lisan Academy</title>{head}
<style>:root{{color-scheme:light dark;--bg:#f5f6f8;--card:#fff;--ink:#14161a;--muted:#5d6470;--acc:#2a6df4}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1115;--card:#171a20;--ink:#eef0f3;--muted:#9aa2ae;--acc:#5b8dff}}}}
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);
font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;padding:16px;box-sizing:border-box}}
.c{{background:var(--card);border-radius:16px;padding:28px 24px;max-width:380px;width:100%;text-align:center;
box-shadow:0 1px 2px rgba(0,0,0,.06),0 8px 24px rgba(0,0,0,.06)}}
.l{{width:44px;height:44px;border-radius:12px;background:var(--ink);color:var(--bg);display:grid;place-items:center;
font-weight:700;margin:0 auto 14px}}h1{{font-size:20px;margin:0 0 6px}}p{{color:var(--muted);margin:0 0 20px;font-size:15px}}
a.b{{display:block;background:var(--acc);color:#fff;text-decoration:none;font-weight:600;padding:14px;border-radius:12px}}
small{{display:block;margin-top:14px;color:var(--muted);font-size:13px}}</style></head>
<body><main class="c"><div class="l">L</div><h1>{title}</h1><p>{sub}</p>
<a class="b" href="{u}">Telegram'da ochish</a><small>Lisan Academy · bepul sinov darsi</small></main>
{"<script>setTimeout(function(){location.replace(" + repr(url) + ")},50)</script>" if ok else ""}</body></html>"""
