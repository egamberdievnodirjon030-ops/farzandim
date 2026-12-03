"""HTTP server: Stripe, Zoom va Quo webhooklari, /health (tashqi monitoring uchun)."""
from __future__ import annotations

import json
import logging

from aiohttp import web
from sqlalchemy import func, select, text

from .domain.timeutil import utcnow
from .models import Outbox
from .services import integrations, payments, quo
from .services.core import Ctx

log = logging.getLogger(__name__)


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

    from .webapp.api import setup as setup_webapp

    setup_webapp(app, ctx)
    from .webapp.room import setup as setup_room

    setup_room(app, ctx)  # ilova ichidagi video dars
    app.router.add_get("/health", health)
    app.router.add_post("/webhooks/stripe", stripe_hook)
    app.router.add_post("/webhooks/zoom", zoom_hook)
    app.router.add_post("/webhooks/quo", quo_hook)
    return app
