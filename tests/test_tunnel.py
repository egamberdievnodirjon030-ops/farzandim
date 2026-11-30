"""Avtomatik https tunnel: soxta cloudflared bilan (haqiqiy Cloudflare'ga ulanmaydi)."""
from __future__ import annotations

import asyncio
import io
import stat
import sys
import tarfile
import textwrap

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from lisanbot import tunnel as tn
from lisanbot.config import Config


def fake_cloudflared(tmp_path, *, urls=("https://alpha-one.trycloudflare.com",), exit_after: float | None = None,
                     silent: bool = False):
    """Har ishga tushishda keyingi URL ni chiqaradigan soxta dastur (counter faylda)."""
    script = tmp_path / "fake_cf.py"
    counter = tmp_path / "count"
    script.write_text(textwrap.dedent(f"""
        import sys, time, pathlib
        c = pathlib.Path({str(counter)!r})
        n = int(c.read_text()) if c.exists() else 0
        c.write_text(str(n + 1))
        urls = {list(urls)!r}
        print("INF Thank you for trying Cloudflare Tunnel", file=sys.stderr, flush=True)
        if not {silent!r}:
            print("INF |  " + urls[min(n, len(urls) - 1)] + "  |", file=sys.stderr, flush=True)
        time.sleep({exit_after if exit_after is not None else 30})
    """))
    wrapper = tmp_path / "cloudflared"
    wrapper.write_text(f"#!/bin/sh\nexec {sys.executable} {script} \"$@\"\n")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    return wrapper, counter


pytestmark = pytest.mark.skipif(sys.platform.startswith("win"), reason="soxta dastur sh orqali")


async def test_quick_tunnel_url_and_command(tmp_path):
    binary, _ = fake_cloudflared(tmp_path)
    t = tn.Tunnel(8080, binary, url_timeout=10)
    assert t.command()[-2:] == ["--url", "http://127.0.0.1:8080"]
    try:
        assert await t.start() == "https://alpha-one.trycloudflare.com"
    finally:
        await t.stop()
    assert t.proc.returncode is not None  # jarayon yopildi
    t2 = tn.Tunnel(8080, binary, token="TOKEN", protocol="http2")
    assert t2.command()[1:] == ["tunnel", "--no-autoupdate", "--protocol", "http2", "run", "--token", "TOKEN"]


async def test_restart_gives_new_url(tmp_path):
    binary, _ = fake_cloudflared(tmp_path, urls=("https://first-a.trycloudflare.com", "https://second-b.trycloudflare.com"),
                                 exit_after=0.5)
    seen: list[str] = []
    got = asyncio.Event()

    async def on_url(url: str) -> None:
        seen.append(url)
        got.set()

    t = tn.Tunnel(8080, binary, on_url=on_url, url_timeout=10, restart_delay=0.1)
    try:
        assert await t.start() == "https://first-a.trycloudflare.com"
        await asyncio.wait_for(got.wait(), 15)
        assert seen == ["https://second-b.trycloudflare.com"] and t.url == seen[0]
    finally:
        await t.stop()


async def test_no_url_gives_clear_error(tmp_path):
    binary, _ = fake_cloudflared(tmp_path, silent=True, exit_after=0.3)
    t = tn.Tunnel(8080, binary, url_timeout=5)
    with pytest.raises(tn.TunnelError, match="7844"):
        await t.start()


def test_asset_names():
    assert tn.asset_name("win32", "AMD64") == "cloudflared-windows-amd64.exe"
    assert tn.asset_name("win32", "ARM64") == "cloudflared-windows-amd64.exe"
    assert tn.asset_name("win32", "x86") == "cloudflared-windows-386.exe"
    assert tn.asset_name("linux", "aarch64") == "cloudflared-linux-arm64"
    assert tn.asset_name("darwin", "arm64") == "cloudflared-darwin-arm64.tgz"


async def test_download_plain_and_tgz(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("cloudflared")
        payload = b"#!/bin/sh\necho mac\n"
        info.size = len(payload)
        tar.addfile(info, io.BytesIO(payload))

    async def plain(_):
        return web.Response(body=b"BINARY")

    async def tgz(_):
        return web.Response(body=buf.getvalue())

    app = web.Application()
    app.router.add_get("/cloudflared-linux-amd64", plain)
    app.router.add_get("/cloudflared-darwin-arm64.tgz", tgz)
    server = TestServer(app)
    await server.start_server()
    try:
        base = str(server.make_url("/"))
        dest = await tn.download_binary(tmp_path / "a" / "cloudflared", url=base + "cloudflared-linux-amd64")
        assert dest.read_bytes() == b"BINARY" and dest.stat().st_mode & stat.S_IXUSR
        dest2 = await tn.download_binary(tmp_path / "b" / "cloudflared", url=base + "cloudflared-darwin-arm64.tgz")
        assert dest2.read_bytes() == payload
        with pytest.raises(tn.TunnelError):
            await tn.download_binary(tmp_path / "c" / "cloudflared", url=base + "missing")
    finally:
        await server.close()


def test_tunnel_wanted():
    assert Config(bot_token="1:x").tunnel_wanted  # lokal — tunnel kerak
    assert not Config(bot_token="1:x", public_base_url="https://bot.example.com").tunnel_wanted  # server
    assert not Config(bot_token="1:x", tunnel="off").tunnel_wanted
    assert Config(bot_token="1:x", public_base_url="https://lisan.uz", cloudflare_tunnel_token="T").tunnel_wanted


async def test_startup_sets_menu_button_to_tunnel_url(tmp_path, ctx, monkeypatch):
    """main.start_tunnel + apply_public_url: «Ilova» tugmasi tunnel manziliga o'rnatiladi."""
    from lisanbot import main
    from lisanbot.bot import keyboards

    binary, _ = fake_cloudflared(tmp_path, urls=("https://gamma-c.trycloudflare.com",))
    monkeypatch.setenv("CLOUDFLARED_PATH", str(binary))

    async def reachable(url, timeout=45):
        return True

    monkeypatch.setattr(tn, "wait_reachable", reachable)

    class FakeBot:
        def __init__(self):
            self.menu = None

        async def set_chat_menu_button(self, menu_button):
            self.menu = menu_button

    bot = FakeBot()
    old = keyboards.WEBAPP_URL
    try:
        t = await main.start_tunnel(ctx, bot)
        assert t is not None and ctx.config.public_base_url == "https://gamma-c.trycloudflare.com"
        await main.apply_public_url(ctx, bot)
        assert bot.menu.web_app.url == "https://gamma-c.trycloudflare.com/app/"
        assert keyboards.webapp_kb("uz").inline_keyboard[0][0].web_app.url == "https://gamma-c.trycloudflare.com/app/"
        await t.stop()
    finally:
        keyboards.WEBAPP_URL = old


async def test_startup_continues_when_tunnel_fails(tmp_path, ctx, monkeypatch, capsys):
    from lisanbot import main

    binary, _ = fake_cloudflared(tmp_path, silent=True, exit_after=0.2)
    monkeypatch.setenv("CLOUDFLARED_PATH", str(binary))
    assert await main.start_tunnel(ctx, object()) is None
    assert "Bot ishlayveradi" in capsys.readouterr().out
    assert ctx.config.public_base_url is None
