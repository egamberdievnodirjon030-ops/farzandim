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

    async def twilio_hook(request: web.Request) -> web.Response:
        # Twilio (IP telefoniya): TwiML so'rovlari va qo'ng'iroq holati — imzo Auth Token bilan tekshiriladi
        from .services import twilio_voice as tw

        cfg = ctx.config
        if not cfg.twilio_enabled:
            return web.Response(status=404)
        form = await request.post()
        params = [(k, str(v)) for k, v in form.items()]
        proto = request.headers.get("X-Forwarded-Proto", request.scheme).split(",")[0].strip()
        host = request.headers.get("X-Forwarded-Host", request.host).split(",")[0].strip()
        candidates = [tw.base_url(ctx) + request.path_qs, f"{proto}://{host}{request.path_qs}"]
        if not tw.signature_ok(cfg.twilio_auth_token, candidates, params, request.headers.get("X-Twilio-Signature")):
            log.warning("twilio: imzo mos kelmadi (%s)", request.path)
            return web.Response(status=403)
        p = {k: v for k, v in params}
        kind = request.match_info["kind"]
        xml = {"voice": tw.on_voice, "incoming": tw.on_incoming}.get(kind)
        async with ctx.sessionmaker() as s:
            if xml is not None:
                out = await xml(s, ctx, p)
            elif kind == "dial":
                out = await tw.on_dial(s, ctx, p, step=int(request.query.get("step", "0") or 0))
            elif kind == "answered":
                await tw.on_answered(s, ctx, p)
                out = None
            elif kind == "recording":
                await tw.on_recording(s, ctx, p)
                out = None
            elif kind == "status":
                await tw.on_status(s, ctx, p)
                out = None
            elif kind == "notice":
                out = tw.twiml_notice()
            elif kind == "hangup":
                out = tw.hangup()
            else:
                return web.Response(status=404)
            await s.commit()
        if out is None:
            return web.Response(status=204)
        return web.Response(text=out, content_type="text/xml")

    async def crm_form(request: web.Request) -> web.Response:
        # Sayt formasi / Tilda / Make / Zapier → CRM lid (kalit panelda: CRM sozlamalari → Ulanishlar)
        from .services import crm_inbox

        async with ctx.sessionmaker() as s:
            if not crm_inbox.secret_ok(request.match_info.get("secret", ""), await crm_inbox.secret(s, crm_inbox.FORM_KEY)):
                return web.Response(status=404)
            if (request.content_type or "").endswith("json"):
                try:
                    data = await request.json()
                except ValueError:
                    return web.json_response({"ok": False, "error": "JSON noto'g'ri"}, status=400)
                if isinstance(data, list):
                    data = data[0] if data else {}
            else:
                data = {k: str(v) for k, v in (await request.post()).items()}
            if not isinstance(data, dict):
                return web.json_response({"ok": False}, status=400)
            res = await crm_inbox.handle_form(s, ctx, data)
            await s.commit()
        return web.json_response(res, status=200 if res.get("ok") else 422)

    async def meta_verify(request: web.Request) -> web.Response:
        # Meta webhook ulanishini tekshiradi: hub.verify_token panelda ko'rsatilgan so'z bilan bir xil bo'lsin
        from .services import crm_inbox

        q = request.query
        async with ctx.sessionmaker() as s:
            token = await crm_inbox.secret(s, crm_inbox.META_VERIFY_KEY)
            await s.commit()
        if q.get("hub.mode") == "subscribe" and crm_inbox.secret_ok(q.get("hub.verify_token", ""), token):
            return web.Response(text=q.get("hub.challenge", ""))
        return web.Response(status=403)

    async def meta_hook(request: web.Request) -> web.Response:
        # Instagram Direct, Messenger va Facebook/Instagram lid formalari
        from .services import crm_inbox, instagram

        body = await request.read()
        sign = request.headers.get("X-Hub-Signature-256")
        # Ilovada ikkita sir bor: Meta ilovasiniki va «Instagram app secret» — qaysi biri bilan imzolangani farqsiz
        if not any(crm_inbox.meta_signature_ok(body, sign, x) for x in
                   (ctx.config.meta_app_secret, ctx.config.instagram_app_secret)):
            if sign and instagram.on(ctx):
                log.warning("meta webhook: imzo mos kelmadi (INSTAGRAM_APP_SECRET / META_APP_SECRET ni tekshiring)")
                async with ctx.sessionmaker() as s:
                    if await instagram.hook_bad(s):
                        await s.commit()
            return web.Response(status=403)
        try:
            payload = json.loads(body or b"{}")
        except ValueError:
            return web.Response(status=400)
        async with ctx.meta_lock, ctx.sessionmaker() as s:  # bir odamning ikki xabari birga kelsa ikkita lid ochilmasin
            try:
                await crm_inbox.handle_meta(s, ctx, payload)
                await s.commit()
            except Exception:  # Meta qayta yuboradi — xatoni yozib qo'yamiz
                log.exception("meta webhook")
                return web.Response(status=500)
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

    async def privacy(request: web.Request) -> web.Response:
        # Meta ilovasini «Live» qilish uchun ochiq maxfiylik sahifasi va ma'lumotni o'chirish yo'li (#delete) kerak
        return web.Response(text=_privacy_page(ctx.bot_username or ""), content_type="text/html",
                            headers={"Cache-Control": "public, max-age=3600"})

    from .webapp.api import setup as setup_webapp

    setup_webapp(app, ctx)
    from .webapp.room import setup as setup_room

    setup_room(app, ctx)  # ilova ichidagi video dars
    app.router.add_get("/health", health)
    app.router.add_post("/webhooks/stripe", stripe_hook)
    app.router.add_post("/webhooks/zoom", zoom_hook)
    app.router.add_post("/webhooks/quo", quo_hook)
    app.router.add_post("/webhooks/twilio/{kind}", twilio_hook)
    app.router.add_post("/webhooks/crm/form/{secret}", crm_form)
    app.router.add_get("/webhooks/meta", meta_verify)
    app.router.add_post("/webhooks/meta", meta_hook)
    app.router.add_get("/go/{code}", go)
    app.router.add_get("/privacy", privacy)
    return app


def _privacy_page(bot: str) -> str:
    """Maxfiylik siyosati (inglizcha va o'zbekcha): Meta ilovasi tekshiruvchilari va mijozlar uchun."""
    from html import escape

    link = f'<a href="https://t.me/{escape(bot, quote=True)}">@{escape(bot)}</a>' if bot else "Telegram"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Lisan Academy — Privacy Policy</title>
<style>:root{{color-scheme:light dark;--bg:#fff;--ink:#14161a;--muted:#5d6470;--line:#e4e7ec;--acc:#2a6df4}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1115;--ink:#eef0f3;--muted:#9aa2ae;--line:#262b33;--acc:#7ba4ff}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
main{{max-width:680px;margin:0 auto;padding:40px 16px 72px}}h1{{font-size:28px;line-height:1.25;margin:0 0 8px}}
h2{{font-size:18px;margin:32px 0 8px}}p,li{{margin:0 0 8px}}ul{{padding-left:20px}}a{{color:var(--acc)}}
nav{{color:var(--muted);margin-bottom:8px}}article+article{{border-top:1px solid var(--line);margin-top:48px;padding-top:40px}}</style></head>
<body><main><nav><a href="#en">English</a> · <a href="#uz">O'zbekcha</a></nav>
<article id="en"><h1>Privacy Policy</h1><p>Lisan Academy is an online English school. This page explains what we store about
people who contact us or study with us.</p>
<h2>What we collect</h2><ul><li><b>When you message us on Instagram, Facebook Messenger or Telegram:</b> your name, username,
the account ID given to us by the platform, and the messages you exchange with us.</li>
<li><b>When you leave a request or sign up:</b> your name, phone number, email, state, English level and course.</li>
<li><b>When you call us or we call you:</b> the phone number, time and length of the call. Calls may be recorded, turned into text
and reviewed with automated (AI) tools so that we can improve how our staff help you. When our staff cannot pick up, an AI voice
assistant may answer: it says so at the start of the call. We do not keep a voiceprint of callers.</li>
<li><b>When you study with us:</b> your schedule, attendance, homework, lesson recordings and payment history.
Card details are processed by the payment provider; we do not store card numbers.</li></ul>
<h2>How we use it</h2><p>Only to answer you, book a trial lesson, run your lessons and keep payment records. We do not sell this
data and do not give it to advertisers. Instagram and Messenger messages are used only to reply to you.</p>
<h2>Who can see it</h2><p>Lisan Academy staff who need it for their work, and the technical services that run our platform
(hosting, messaging, telephony, speech-to-text, AI voice assistant and AI analysis, payments).</p>
<h2 id="delete">How to delete your data</h2><p>Send us the words <b>“Delete my data”</b> in the chat where you wrote to us, or in
Telegram: {link}. We delete your messages and contact details and confirm it in the same chat. Payment records may be kept when
the law requires it.</p><h2>Contact</h2><p>Telegram: {link}</p></article>
<article id="uz" lang="uz"><h1>Maxfiylik siyosati</h1><p>Lisan Academy — onlayn ingliz tili maktabi. Bu sahifada bizga yozgan
yoki bizda o'qiydigan odamlar haqida nima saqlashimiz yozilgan.</p>
<h2>Nimani olamiz</h2><ul><li><b>Instagram, Facebook Messenger yoki Telegram'da yozsangiz:</b> ismingiz, username, platforma bergan
akkaunt raqami va yozishmalar.</li><li><b>So'rov qoldirsangiz yoki ro'yxatdan o'tsangiz:</b> ism, telefon, email, shtat, ingliz tili
darajasi va kurs.</li><li><b>Telefonda gaplashsak:</b> telefon raqami, suhbat vaqti va davomiyligi. Suhbat yozib
olinishi, matnga aylantirilishi va xizmatimizni yaxshilash uchun avtomatik (AI) vositalar bilan tahlil qilinishi mumkin. Xodimlar javob
bera olmasa, sun'iy intellekt yordamchisi javob berishi mumkin: buni suhbat boshida o'zi aytadi. Mijozning ovoz izini saqlamaymiz.</li>
<li><b>Bizda o'qisangiz:</b> dars jadvali, davomat, vazifalar, dars yozuvlari va to'lovlar tarixi. Karta ma'lumotlarini to'lov
xizmati qabul qiladi, biz karta raqamini saqlamaymiz.</li></ul>
<h2>Nima uchun</h2><p>Faqat sizga javob berish, sinov darsini belgilash, darslarni olib borish va to'lov hisobini yuritish uchun.
Ma'lumotlarni sotmaymiz va reklama beruvchilarga bermaymiz.</p>
<h2>Kim ko'radi</h2><p>Ishi uchun kerak bo'lgan akademiya xodimlari va platformani ishlatadigan texnik xizmatlar (server, xabarlar,
telefoniya, nutqni matnga aylantirish, AI ovozli yordamchi va AI tahlil, to'lov).</p>
<h2>Ma'lumotni o'chirish</h2><p>Bizga yozgan chatingizda yoki Telegram'da ({link}) <b>«Ma'lumotlarimni o'chiring»</b> deb yozing.
Xabarlaringiz va kontaktingizni o'chirib, o'sha chatda tasdiqlaymiz. Qonun talab qilsa, to'lov yozuvlari saqlanishi mumkin.</p>
</article></main></body></html>"""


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
