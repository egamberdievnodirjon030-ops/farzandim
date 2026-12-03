"""Bot kompyuterda tunnel bilan ishlaganda: panel localhost da ham ochiladi (kompyuter interneti almashsa ham uzilmaydi).

Foydalanuvchi holati: start.bat telefon internetida ishga tushirildi, keyin kompyuterning o'z internetiga o'tildi —
u provayder *.trycloudflare.com ni DNS da bloklaydi, tunnel manzilidagi panel kompyuterda ochilmay qoldi."""
from __future__ import annotations

from dataclasses import replace
from urllib.parse import urlsplit

from lisanbot.webapp import panel_auth

from . import test_bot_e2e as e2e
from .test_bot_e2e import OWNER_TG, Harness
from .test_webapp import call, client  # noqa: F401 — fixture

h = e2e.h
OWNER, TEACHER, STUDENT = 1001, 2004, 7001


async def test_panel_moves_to_localhost_without_qr(client, ctx, team):  # noqa: F811
    status, d = await call(client, OWNER, "me")
    assert d["local_panel"] is None  # serverda (yoki tunnelsiz) — tugma yo'q
    status, _ = await call(client, OWNER, "panel/local", {})
    assert status == 404

    ctx.extra["local_panel"] = "http://localhost:8080"
    status, d = await call(client, OWNER, "me")
    assert d["local_panel"] == "http://localhost:8080"
    status, d = await call(client, OWNER, "panel/local", {})
    assert status == 200 and d["url"].startswith("http://localhost:8080/app/auth/link?c=")
    # havola shu bot serveriga tegishli — ochilganda shu foydalanuvchi bilan kirgan bo'ladi (cookie)
    parts = urlsplit(d["url"])
    r = await client.get(f"{parts.path}?{parts.query}", allow_redirects=False)
    assert r.status == 302 and r.headers["Location"] == "/panel/"
    assert "Secure" not in r.headers["Set-Cookie"]  # http://localhost — oddiy cookie
    r = await client.get("/app/api/me", headers={"X-Lisan-Panel": "1"})
    assert r.status == 200 and (await r.json())["user"]["id"] == team["owner"]
    r = await client.get(f"{parts.path}?{parts.query}", allow_redirects=False)
    assert r.status == 200 and "eskirgan" in await r.text()  # bir martalik

    status, d = await call(client, TEACHER, "panel/local", {})
    assert status == 200
    status, _ = await call(client, STUDENT, "panel/local", {})
    assert status == 403


async def test_panel_command_gives_local_link_too(h: Harness, ctx):
    ctx.config = replace(ctx.config, public_base_url="https://quiet-fox.trycloudflare.com")
    await h.send(OWNER_TG, "/start")
    await h.send(OWNER_TG, "/panel")
    assert "localhost" not in h.tg.texts(OWNER_TG)[-1]  # serverda — faqat https havola

    ctx.extra["local_panel"] = "http://localhost:8080"
    await h.send(OWNER_TG, "/panel")
    msg = h.tg.last(OWNER_TG)
    button = msg.reply_markup.inline_keyboard[0][0].url
    assert button.startswith("https://quiet-fox.trycloudflare.com/app/auth/link?c=")
    assert "Bot ishlayotgan kompyuterda" in msg.text
    code = button.split("c=")[1].split("&")[0]
    assert f"http://localhost:8080/app/auth/link?c={code}&amp;s=" in msg.text  # o'sha kod (HTML: &amp; → &)
    assert panel_auth.LINK_TTL_MIN == 10
