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
import aiohttp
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
        import json, pathlib, sys, threading, time
        from http.server import BaseHTTPRequestHandler, HTTPServer
        c = pathlib.Path({str(counter)!r}); n = int(c.read_text()) if c.exists() else 0; c.write_text(str(n + 1))
        with open({str(argv_log)!r}, "a") as f: f.write(json.dumps(sys.argv[1:]) + "\\n")
        runs = json.loads(pathlib.Path({str(plan)!r}).read_text())
        r = runs[min(n, len(runs) - 1)]
        t0 = time.time()
        if "--metrics" in sys.argv and "ready" in r:  # [[soniya, status], ...] — /ready shu jadval bo'yicha
            class H(BaseHTTPRequestHandler):
                def do_GET(self):
                    code = [st for at, st in r["ready"] if time.time() - t0 >= at][-1]
                    self.send_response(code); self.end_headers(); self.wfile.write(b"{{}}")
                def log_message(self, *a): pass
            host, port = sys.argv[sys.argv.index("--metrics") + 1].split(":")
            srv = HTTPServer((host, int(port)), H)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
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
        run = argv_runs(argv)[0]
        assert run[:5] == ["tunnel", "--no-autoupdate", "--protocol", "http2", "--metrics"]
        assert run[5].startswith("127.0.0.1:") and run[6:] == ["--url", "http://127.0.0.1:8080"]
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

    async def reachable(url, timeout=45, dns=None):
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


# ------------------------------------------------------------------ DNS bloklangan (foydalanuvchi holati, Windows)
USER_DNS_ERR = ('failed to request quick Tunnel: Post "https://api.trycloudflare.com/tunnel": dial tcp: lookup '
                'api.trycloudflare.com: getaddrinfow: The requested name is valid, but no data of the requested type '
                'was found.')


def test_diagnose_dns_not_port():
    hint, errs = tn.diagnose(["INF Requesting new quick Tunnel on trycloudflare.com...", USER_DNS_ERR])
    assert "DNS" in hint and "7844" not in hint and errs == [USER_DNS_ERR]
    hint, errs = tn.diagnose(["ssh: Could not resolve hostname localhost.run: No such host is known."])
    assert "DNS" in hint and errs
    # sabab noma'lum bo'lsa ham asl satrlar ko'rsatiladi (oldin bo'sh qolardi)
    hint, errs = tn.diagnose(["", "Welcome!", "something odd"])
    assert "dasturchiga" in hint and errs == ["Welcome!", "something odd"]
    assert "22-port" in tn.diagnose(["ssh: connect to host localhost.run port 22: Connection timed out"])[0]


class FakeDns(tn.DnsBypass):
    """Tizim DNS i hech narsani bermaydi, DoH esa beradi."""

    def __init__(self, table: dict[str, list[str]], edges=("198.41.192.7", "198.41.200.13")):
        super().__init__(endpoints=())
        self.table, self.edges = table, list(edges)

    async def system_ok(self, host):
        return host in tn.CONTROL_HOSTS  # internet bor, lekin tunnel nomlari bloklangan

    async def resolve(self, host):
        return self.table.get(host, [])

    async def edge_ips(self):
        return self.edges


async def test_doh_query_follows_endpoints_and_srv():
    answers = {
        ("api.trycloudflare.com", "A"): [{"type": 5, "data": "x.cdn.cloudflare.net."}, {"type": 1, "data": "104.16.1.1"}],
        ("_v2-origintunneld._tcp.argotunnel.com", "SRV"): [{"type": 33, "data": "1 1 7844 region1.v2.argotunnel.com."}],
        ("region1.v2.argotunnel.com", "A"): [{"type": 1, "data": "198.41.192.7"}, {"type": 1, "data": "198.41.192.27"}],
    }

    async def doh(request):
        assert request.headers["accept"] == "application/dns-json"
        key = (request.query["name"], request.query["type"])
        return web.json_response({"Status": 0, "Answer": answers.get(key, [])}, content_type="application/dns-json")

    app = web.Application()
    app.router.add_get("/dns-query", doh)
    async with TestServer(app) as srv:
        dead = "http://127.0.0.1:9/dns-query"  # birinchisi ishlamaydi — keyingisiga o'tadi
        dns = tn.DnsBypass(endpoints=(dead, str(srv.make_url("/dns-query"))), timeout=3)
        assert await dns.resolve("api.trycloudflare.com") == ["104.16.1.1"]
        assert await dns.edge_ips() == ["198.41.192.7", "198.41.192.27"]
        assert await dns.resolve("nothing.example") == []
    # DoH ham ishlamasa — Cloudflare hujjatidagi zaxira IP lar
    assert await tn.DnsBypass(endpoints=("http://127.0.0.1:9/x",), timeout=1).edge_ips() == list(tn.EDGE_FALLBACK)


async def test_relay_forwards_quick_tunnel_request():
    seen = {}

    async def api(request):
        seen.update(ua=request.headers.get("User-Agent"), ct=request.headers.get("Content-Type"), host=request.host)
        return web.json_response({"success": True, "result": {"id": "11111111-2222-3333-4444-555555555555",
                                                              "hostname": "delta-d.trycloudflare.com",
                                                              "account_tag": "acc", "secret": "c2VjcmV0"}})

    app = web.Application()
    app.router.add_post("/tunnel", api)
    async with TestServer(app) as srv:
        relay = tn.QuickServiceRelay(["127.0.0.1"], upstream=f"http://api.fake:{srv.port}")
        url = await relay.start()
        try:
            async with aiohttp.ClientSession() as http:
                async with http.post(url + "/tunnel", headers={"User-Agent": "cloudflared/2026.1",
                                                               "Content-Type": "application/json"}) as r:
                    data = await r.json()
            assert r.status == 200 and data["result"]["hostname"] == "delta-d.trycloudflare.com"
            assert seen["ua"] == "cloudflared/2026.1" and seen["host"].startswith("api.fake")  # asl nom saqlanadi
        finally:
            await relay.stop()


async def test_cloudflared_bypasses_blocked_dns(tmp_path):
    cf, argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["INF |  https://eps-e.trycloudflare.com  |", REG], "sleep": 30}])
    dns = FakeDns({"api.trycloudflare.com": ["104.16.1.1"]})
    c = Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2", dns=dns), tn.CloudflaredProvider(cf, "quic", dns=dns)],
                  on_url=c.on_url, say=c.say, connect_timeout=10)
    try:
        assert await t.start(wait=10) == "https://eps-e.trycloudflare.com"
        run = argv_runs(argv)[0]
        qs = run[run.index("--quick-service") + 1]
        assert qs.startswith("http://127.0.0.1:") and dns.relay and dns.relay.url == qs
        assert run.count("--edge") == 2 and "198.41.192.7:7844" in run
        assert run[-2:] == ["--url", "http://127.0.0.1:8080"]
        assert sum("DNS-over-HTTPS" in m for m in c.msgs) == 2  # api va edge — har biri bir marta
        assert t.dns is dns and {"api.trycloudflare.com", "region1.v2.argotunnel.com"} <= dns.used
    finally:
        await t.stop()
    assert dns.relay is None  # uzatgich to'xtatildi


async def test_old_cloudflared_without_hidden_flags_runs_plain(tmp_path):
    cf, argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["Incorrect Usage: flag provided but not defined: -quick-service"], "sleep": 0.1, "exit": 1},
        {"out": ["INF |  https://zeta-z.trycloudflare.com  |", REG], "sleep": 30}])
    dns = FakeDns({"api.trycloudflare.com": ["104.16.1.1"]})
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2", dns=dns)], say=Collector().say, connect_timeout=5,
                  backoff=(0.05,))
    try:
        assert await t.start(wait=10) == "https://zeta-z.trycloudflare.com"
        runs = argv_runs(argv)
        assert "--quick-service" in runs[0] and "--quick-service" not in runs[1] and "--edge" not in runs[1]
    finally:
        await t.stop()


async def test_localhost_run_connects_by_ip_when_dns_blocked(tmp_path):
    ssh, argv = fake_program(tmp_path, "ssh", [
        {"out": ["abcd1234.lhr.life tunneled with tls termination, https://abcd1234.lhr.life"], "sleep": 30}])
    c = Collector()
    prov = tn.LocalhostRunProvider(ssh, known_hosts=tmp_path / "kh", dns=FakeDns({"localhost.run": ["35.1.2.3"]}))
    t = tn.Tunnel(8080, [prov], on_url=c.on_url, say=c.say, connect_timeout=10)
    try:
        assert await t.start(wait=10) == "https://abcd1234.lhr.life"
        run = argv_runs(argv)[0]
        assert run[-1] == "nokey@35.1.2.3" and "HostKeyAlias=localhost.run" in run
        assert any("localhost.run" in m and "DNS-over-HTTPS" in m for m in c.msgs)
    finally:
        await t.stop()


async def test_startup_warns_when_tunnel_domain_blocked(tmp_path, ctx, monkeypatch, capsys):
    from lisanbot import main
    from lisanbot.bot import keyboards

    cf, _ = fake_program(tmp_path, "cloudflared", [{"out": ["INF |  https://eta-h.trycloudflare.com  |", REG]}])
    dns = FakeDns({"api.trycloudflare.com": ["104.16.1.1"]})

    async def providers(*a, **kw):
        return [tn.CloudflaredProvider(cf, "http2", dns=dns)]

    got = {}

    async def reachable(url, timeout=45, dns=None):
        got["dns"] = dns
        return True

    monkeypatch.setattr(tn, "build_providers", providers)
    monkeypatch.setattr(tn, "wait_reachable", reachable)
    old = keyboards.WEBAPP_URL
    try:
        t = await main.start_tunnel(ctx, FakeBot())
        out = ""
        for _ in range(50):
            out += capsys.readouterr().out
            if "bloklangan" in out:
                break
            await asyncio.sleep(0.1)
        assert got["dns"] is dns and "bloklangan" in out and "dns.google" in out
        assert f"http://localhost:{ctx.config.web_port}/panel/" in out  # shu kompyuterda — internetsiz manzil
        assert ctx.config.public_base_url == "https://eta-h.trycloudflare.com"
        assert ctx.extra["local_panel"] == f"http://localhost:{ctx.config.web_port}"
        await t.stop()
    finally:
        keyboards.WEBAPP_URL = old


# ------------------------------------------------------------------ foydalanuvchi holati: telefon internetida ochib,
# keyin kompyuterning o'z internetiga o'tdi
async def test_network_switch_reconnect_is_shown_and_url_kept(tmp_path):
    cf, argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["INF |  https://same-url.trycloudflare.com  |", REG], "sleep": 30,
         "ready": [[0, 200], [0.6, 503], [1.6, 200]]}])
    c = Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], on_url=c.on_url, say=c.say, connect_timeout=10,
                  check_every=0.2, stuck_after=30, dns_every=999)
    try:
        assert await t.start(wait=10) == "https://same-url.trycloudflare.com"
        for _ in range(60):
            if any("qayta ulandi" in m for m in c.msgs):
                break
            await asyncio.sleep(0.1)
        text = "\n".join(c.msgs)
        assert "aloqani yo'qotdi" in text and "qayta ulandi — manzil o'sha: https://same-url" in text
        assert len(argv_runs(argv)) == 1 and c.urls == ["https://same-url.trycloudflare.com"]  # qayta ochilmadi
    finally:
        await t.stop()


async def test_stuck_tunnel_is_restarted(tmp_path):
    cf, argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["INF |  https://old-one.trycloudflare.com  |", REG], "sleep": 30, "ready": [[0, 200], [0.4, 503]]},
        {"out": ["INF |  https://new-two.trycloudflare.com  |", REG], "sleep": 30, "ready": [[0, 200]]}])
    c = Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], on_url=c.on_url, say=c.say, connect_timeout=10,
                  check_every=0.2, stuck_after=1, dns_every=999, backoff=(0.05,))
    try:
        await t.start(wait=10)
        for _ in range(100):
            if len(c.urls) == 2:
                break
            await asyncio.sleep(0.1)
        assert c.urls == ["https://old-one.trycloudflare.com", "https://new-two.trycloudflare.com"]
        assert any("eski aloqani tiklay olmadi" in m for m in c.msgs)
        assert len(argv_runs(argv)) == 2
    finally:
        await t.stop()


async def test_no_restart_when_metrics_unavailable(tmp_path):
    """Kuzatish manzili javob bermasa (eski cloudflared) — tunnelga tegmaymiz."""
    cf, argv = fake_program(tmp_path, "cloudflared", [{"out": ["INF |  https://quiet-q.trycloudflare.com  |", REG],
                                                         "sleep": 30}])
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], say=Collector().say, connect_timeout=10,
                  check_every=0.1, stuck_after=0.3, dns_every=999)
    try:
        await t.start(wait=10)
        await asyncio.sleep(1)
        assert len(argv_runs(argv)) == 1 and t.proc.returncode is None
    finally:
        await t.stop()


async def test_cloudflared_without_metrics_flag_runs_without_it(tmp_path):
    cf, argv = fake_program(tmp_path, "cloudflared", [
        {"out": ["Incorrect Usage: flag provided but not defined: -metrics"], "sleep": 0.1, "exit": 1},
        {"out": ["INF |  https://theta-t.trycloudflare.com  |", REG], "sleep": 30}])
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2")], say=Collector().say, connect_timeout=5,
                  backoff=(0.05,))
    try:
        assert await t.start(wait=10) == "https://theta-t.trycloudflare.com"
        runs = argv_runs(argv)
        assert "--metrics" in runs[0] and "--metrics" not in runs[1]
    finally:
        await t.stop()


class SwitchingDns(tn.DnsBypass):
    """Kompyuter interneti almashadi: avval tunnel nomi ochiladi, keyin provayder DNS i bloklaydi."""

    def __init__(self):
        super().__init__(endpoints=())
        self.state: bool | None = False

    async def blocked(self, host):
        return self.state


async def test_dns_block_after_network_switch_points_to_localhost(tmp_path):
    cf, _ = fake_program(tmp_path, "cloudflared", [{"out": ["INF |  https://iota-i.trycloudflare.com  |", REG],
                                                      "sleep": 30}])
    dns, c = SwitchingDns(), Collector()
    t = tn.Tunnel(8080, [tn.CloudflaredProvider(cf, "http2", dns=dns)], say=c.say, connect_timeout=10,
                  check_every=0.1, dns_every=0.2)
    try:
        await t.start(wait=10)
        await asyncio.sleep(0.5)
        assert not any("bloklangan" in m for m in c.msgs)  # telefon internetida — hammasi joyida
        dns.state = None  # almashish payti, internet yo'q — hech narsa demaymiz
        await asyncio.sleep(0.5)
        assert not any("bloklangan" in m for m in c.msgs)
        dns.state = True  # kompyuterning o'z interneti
        for _ in range(30):
            if any("bloklangan" in m for m in c.msgs):
                break
            await asyncio.sleep(0.1)
        note = next(m for m in c.msgs if "bloklangan" in m)
        assert "iota-i.trycloudflare.com" in note and "http://localhost:8080/panel/" in note
        await asyncio.sleep(0.5)
        assert sum("bloklangan" in m for m in c.msgs) == 1  # bir marta
        dns.state = False
        for _ in range(30):
            if any("ochadi" in m for m in c.msgs):
                break
            await asyncio.sleep(0.1)
        assert any("ochadi" in m for m in c.msgs)
    finally:
        await t.stop()


async def test_blocked_check_needs_working_internet():
    class Sys(tn.DnsBypass):
        def __init__(self, ok):
            super().__init__(endpoints=())
            self.ok = ok

        async def system_ok(self, host):
            return host in self.ok

    assert await Sys({"x.trycloudflare.com"}).blocked("x.trycloudflare.com") is False
    assert await Sys({"telegram.org"}).blocked("x.trycloudflare.com") is True
    assert await Sys(set()).blocked("x.trycloudflare.com") is None
