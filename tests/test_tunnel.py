"""Avtomatik https tunnel: soxta cloudflared / ssh bilan (haqiqiy tarmoqqa ulanmaydi)."""
from __future__ import annotations

import asyncio
import io
import json
import stat
import sys
import tarfile
import textwrap

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from lisanbot import tunnel as tn
from lisanbot.config import Config

pytestmark = pytest.mark.skipif(sys.platform.startswith("win"), reason="soxta dastur sh orqali")

REG = "INF Registered tunnel connection connIndex=0 location=fra08 protocol=http2"
EDGE_ERR = ('ERR Unable to establish connection with Cloudflare edge error="DialContext error: '
            'dial tcp 198.41.192.7:7844: i/o timeout" connIndex=0')


def fake_program(tmp_path, name: str, runs: list[dict]):
    """Har ishga tushishda ``runs[n]`` ni bajaradigan soxta dastur: satrlar chiqaradi, kutadi, kod bilan chiqadi."""
    plan = tmp_path / f"{name}.json"
    plan.write_text(json.dumps(runs))
    counter, argv_log = tmp_path / f"{name}.count", tmp_path / f"{name}.argv"
    script = tmp_path / f"{name}.py"
    script.write_text(textwrap.dedent(f"""
        import json, pathlib, sys, time
        c = pathlib.Path({str(counter)!r}); n = int(c.read_text()) if c.exists() else 0; c.write_text(str(n + 1))
        with open({str(argv_log)!r}, "a") as f: f.write(json.dumps(sys.argv[1:]) + "\\n")
        runs = json.loads(pathlib.Path({str(plan)!r}).read_text())
        r = runs[min(n, len(runs) - 1)]
        for line in r.get("out", []):
            print(line, file=sys.stderr, flush=True)
            time.sleep(0.02)
        time.sleep(r.get("sleep", 30))
        sys.exit(r.get("exit", 0))
    """))
    wrapper = tmp_path / name
    wrapper.write_text(f"#!/bin/sh\nexec {sys.executable} {script} \"$@\"\n")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    return wrapper, argv_log


def argv_runs(path) -> list[list[str]]:
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


class Collector:
    def __init__(self):
        self.msgs: list[str] = []
        self.urls: list[str] = []
        self.got = asyncio.Event()

    def say(self, m: str) -> None:
        self.msgs.append(m)

    async def on_url(self, url: str) -> None:
        self.urls.append(url)
        self.got.set()


# ------------------------------------------------------------------ Cloudflare: muvaffaqiyat faqat ro'yxatdan o'tgach
async def test_cloudflared_ready_only_after_registration(tmp_path):
    cf, argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["INF Requesting new quick Tunnel on trycloudflare.com...",
                 "INF |  https://alpha-one.trycloudflare.com  |", REG], "sleep": 30}])
    c = Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], on_url=c.on_url, say=c.say, connect_timeout=10)
    try:
        assert await t.start(wait=10) == "https://alpha-one.trycloudflare.com"
        assert c.urls == ["https://alpha-one.trycloudflare.com"]
        assert argv_runs(argv)[0][:5] == ["tunnel", "--no-autoupdate", "--protocol", "http2", "--url"]
    finally:
        await t.stop()
    assert t.proc.returncode is not None


# ------------------------------------------------------------------ foydalanuvchi holati: manzil chiqadi, lekin 7844 yopiq
async def test_edge_blocked_is_explained_and_falls_back_to_ssh(tmp_path):
    cf, cf_argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["INF |  https://dead-url.trycloudflare.com  |", EDGE_ERR, "ERR Serve tunnel error"], "sleep": 0.2,
         "exit": 1}])
    ssh, ssh_argv = fake_program(tmp_path, "ssh", [
        {"out": ["Welcome to localhost.run!", "abcd1234.lhr.life tunneled with tls termination, https://abcd1234.lhr.life"],
         "sleep": 30}])
    c = Collector()
    providers = [tn.CloudflaredProvider(cf, "http2"), tn.CloudflaredProvider(cf, "quic"),
                 tn.LocalhostRunProvider(ssh, known_hosts=tmp_path / "kh")]
    t = tn.Tunnel(8080, providers, on_url=c.on_url, say=c.say, connect_timeout=5, backoff=(0.05,))
    try:
        assert await t.start(wait=20) == "https://abcd1234.lhr.life"
    finally:
        await t.stop()
    # o'lik trycloudflare manzil «Ilova» tugmasiga qo'yilmadi
    assert c.urls == ["https://abcd1234.lhr.life"]
    text = "\n".join(c.msgs)
    assert "7844" in text and "i/o timeout" in text  # sabab va asl xato satri oynada
    assert text.count("Cloudflare (http2)") >= 1 and "Cloudflare (quic)" in text
    assert [r[3] for r in argv_runs(cf_argv)] == ["http2", "quic"]
    assert "nokey@localhost.run" in argv_runs(ssh_argv)[0] and "80:127.0.0.1:8080" in argv_runs(ssh_argv)[0]


async def test_disconnect_reconnects_with_new_url(tmp_path):
    cf, _ = fake_program(tmp_path, "cloudflared", [
        {"out": ["INF |  https://first-a.trycloudflare.com  |", REG], "sleep": 0.4, "exit": 1},
        {"out": ["INF |  https://second-b.trycloudflare.com  |", REG], "sleep": 30}])
    c = Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], on_url=c.on_url, say=c.say, connect_timeout=5,
                  backoff=(0.05,))
    try:
        await t.start(wait=10)
        for _ in range(100):
            if len(c.urls) == 2:
                break
            await asyncio.sleep(0.1)
        assert c.urls == ["https://first-a.trycloudflare.com", "https://second-b.trycloudflare.com"]
        assert any("uzildi" in m for m in c.msgs)
    finally:
        await t.stop()


async def test_keeps_trying_in_background(tmp_path):
    cf, _ = fake_program(tmp_path, "cloudflared", [
        {"out": [EDGE_ERR], "sleep": 0.1, "exit": 1},
        {"out": [EDGE_ERR], "sleep": 0.1, "exit": 1},
        {"out": ["INF |  https://late-c.trycloudflare.com  |", REG], "sleep": 30}])
    c = Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], on_url=c.on_url, say=c.say, connect_timeout=5,
                  backoff=(0.3,))
    try:
        assert await t.start(wait=0.2) is None  # bot kutmaydi, ishlayveradi
        await asyncio.wait_for(c.got.wait(), 15)
        assert c.urls == ["https://late-c.trycloudflare.com"]
        # bir xil xato oynada bir marta to'liq chiqadi
        assert sum(m.startswith("⚠️") and "7844" in m for m in c.msgs) == 1
    finally:
        await t.stop()


def test_diagnose_messages():
    assert "7844" in tn.diagnose([EDGE_ERR])[0]
    assert "UDP" in tn.diagnose(['ERR Failed to dial a quic connection error="failed to dial to edge with quic: '
                                 'timeout: no recent network activity"'])[0]
    assert "10–15" in tn.diagnose(['ERR failed to request quick Tunnel: 429 Too Many Requests'])[0]
    assert "Antivirus" in tn.diagnose(["ERR x509: certificate signed by unknown authority"])[0]
    hint, errs = tn.diagnose(["INF something", "ERR weird thing happened"])
    assert "dasturchiga" in hint and errs == ["ERR weird thing happened"]


# ------------------------------------------------------------------ yuklab olish va sozlamalar
def test_asset_names():
    assert tn.asset_name("win32", "AMD64") == "cloudflared-windows-amd64.exe"
    assert tn.asset_name("win32", "ARM64") == "cloudflared-windows-amd64.exe"
    assert tn.asset_name("win32", "x86") == "cloudflared-windows-386.exe"
    assert tn.asset_name("linux", "aarch64") == "cloudflared-linux-arm64"
    assert tn.asset_name("darwin", "arm64") == "cloudflared-darwin-arm64.tgz"


async def test_download_plain_and_tgz(tmp_path):
    buf = io.BytesIO()
    payload = b"#!/bin/sh\necho mac\n"
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("cloudflared")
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


async def test_build_providers_order(tmp_path, monkeypatch):
    cf, _ = fake_program(tmp_path, "cloudflared", [{"sleep": 0}])
    ssh, _ = fake_program(tmp_path, "ssh", [{"sleep": 0}])
    monkeypatch.setenv("CLOUDFLARED_PATH", str(cf))
    monkeypatch.setattr(tn, "find_ssh", lambda: ssh)
    names = [p.name for p in await tn.build_providers("auto", "auto")]
    assert names == ["Cloudflare (http2)", "Cloudflare (quic)", "localhost.run (ssh)"]
    assert [p.name for p in await tn.build_providers("auto", "quic")][0] == "Cloudflare (quic)"
    assert [p.name for p in await tn.build_providers("ssh")] == ["localhost.run (ssh)"]
    assert [p.name for p in await tn.build_providers("auto", token="T")] == ["Cloudflare (http2)", "Cloudflare (quic)"]


def test_tunnel_wanted():
    assert Config(bot_token="1:x").tunnel_wanted  # kompyuter — tunnel kerak
    assert not Config(bot_token="1:x", public_base_url="https://bot.example.com").tunnel_wanted  # server
    assert not Config(bot_token="1:x", tunnel="off").tunnel_wanted
    assert Config(bot_token="1:x", public_base_url="https://lisan.uz", cloudflare_tunnel_token="T").tunnel_wanted


# ------------------------------------------------------------------ bot ishga tushishi bilan birga
class FakeBot:
    def __init__(self):
        self.menu = None

    async def set_chat_menu_button(self, menu_button):
        self.menu = menu_button


async def test_startup_sets_menu_button_to_tunnel_url(tmp_path, ctx, monkeypatch):
    from lisanbot import main
    from lisanbot.bot import keyboards

    cf, _ = fake_program(tmp_path, "cloudflared", [{"out": ["INF |  https://gamma-c.trycloudflare.com  |", REG]}])

    async def providers(*a, **kw):
        return [tn.CloudflaredProvider(cf, "http2")]

    async def reachable(url, timeout=45):
        return True

    monkeypatch.setattr(tn, "build_providers", providers)
    monkeypatch.setattr(tn, "wait_reachable", reachable)
    bot, old = FakeBot(), keyboards.WEBAPP_URL
    try:
        t = await main.start_tunnel(ctx, bot)
        assert ctx.config.public_base_url == "https://gamma-c.trycloudflare.com"
        assert bot.menu.web_app.url == "https://gamma-c.trycloudflare.com/app/"
        assert keyboards.webapp_kb("uz").inline_keyboard[0][0].web_app.url == "https://gamma-c.trycloudflare.com/app/"
        await t.stop()
    finally:
        keyboards.WEBAPP_URL = old


async def test_startup_continues_when_tunnel_cannot_connect(tmp_path, ctx, monkeypatch, capsys):
    from lisanbot import main

    cf, _ = fake_program(tmp_path, "cloudflared", [{"out": [EDGE_ERR], "sleep": 0.1, "exit": 1}])

    async def providers(*a, **kw):
        return [tn.CloudflaredProvider(cf, "http2")]

    monkeypatch.setattr(tn, "build_providers", providers)
    orig = tn.Tunnel.start

    async def quick_start(self, wait=70):
        return await orig(self, wait=0.5)

    monkeypatch.setattr(tn.Tunnel, "start", quick_start)
    t = await main.start_tunnel(ctx, FakeBot())
    out = capsys.readouterr().out
    assert t is not None and "fonda urinishda davom etadi" in out
    assert ctx.config.public_base_url is None
    await t.stop()
