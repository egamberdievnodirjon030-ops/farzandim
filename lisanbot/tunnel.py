"""Kompyuterda ishlaganda telefon ilovasi (Mini App) uchun avtomatik HTTPS manzil.

Telegram Mini App'ni faqat ``https://`` manzil bilan ochadi. Serverda buni Caddy beradi. Kompyuterda
esa bot Cloudflare'ning bepul tunnelini (``cloudflared``) o'zi ishga tushiradi: domen, sertifikat va
akkaunt kerak emas — ``https://<tasodifiy>.trycloudflare.com`` manzil olinadi va «Ilova» tugmasi shu
manzilga sozlanadi.

Agar kompyuter (yoki provayder) DNS i ``api.trycloudflare.com`` / ``argotunnel.com`` / ``localhost.run`` nomlarini
bermasa, nomlar DNS-over-HTTPS (1.1.1.1, 8.8.8.8) orqali topiladi va dasturlarga to'g'ridan-to'g'ri IP beriladi
(``DnsBypass``): cloudflared ga ``--quick-service`` (mahalliy uzatgich) va ``--edge IP:7844``, ssh ga ``nokey@IP``.

Cheklovlar (Cloudflare "quick tunnel"):
* manzil har ishga tushganda o'zgaradi — bot menyu tugmasini o'zi yangilaydi;
* sinov/kichik yuklama uchun mo'ljallangan, kafolat yo'q;
* doimiy manzil kerak bo'lsa: Cloudflare akkaunti + ``CLOUDFLARE_TUNNEL_TOKEN`` va ``PUBLIC_BASE_URL``,
  yoki serverga o'rnatish (ISHGA_TUSHIRISH.md).
"""
from __future__ import annotations

import asyncio
import contextlib
import io
import logging
import os
import platform
import re
import shutil
import socket
import stat
import sys
import tarfile
from pathlib import Path
from typing import Awaitable, Callable

import aiohttp
from aiohttp import web
from aiohttp.abc import AbstractResolver
from yarl import URL

from .config import PROJECT_ROOT

log = logging.getLogger(__name__)

RELEASES = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
URL_RE = re.compile(r"https://[-a-z0-9]+\.trycloudflare\.com")
TOOLS_DIR = PROJECT_ROOT / "tools"


class TunnelError(RuntimeError):
    pass


# ------------------------------------------------------------------ dasturni topish / yuklab olish
def asset_name(system: str | None = None, machine: str | None = None) -> str:
    """Joriy OT va protsessor uchun cloudflared fayl nomi (GitHub releases)."""
    system = (system or sys.platform).lower()
    machine = (machine or platform.machine()).lower()
    arch = {"amd64": "amd64", "x86_64": "amd64", "x64": "amd64", "arm64": "arm64", "aarch64": "arm64",
            "x86": "386", "i386": "386", "i686": "386", "armv7l": "arm", "armv6l": "arm"}.get(machine, "amd64")
    if system.startswith("win"):
        return f"cloudflared-windows-{'386' if arch == '386' else 'amd64'}.exe"  # ARM Windows amd64 ni emulyatsiya qiladi
    if system == "darwin":
        return f"cloudflared-darwin-{'arm64' if arch == 'arm64' else 'amd64'}.tgz"
    return f"cloudflared-linux-{arch}"


def local_binary_path() -> Path:
    return TOOLS_DIR / ("cloudflared.exe" if sys.platform.startswith("win") else "cloudflared")


def find_binary() -> Path | None:
    env = os.environ.get("CLOUDFLARED_PATH")
    if env and Path(env).is_file():
        return Path(env)
    found = shutil.which("cloudflared")
    if found:
        return Path(found)
    local = local_binary_path()
    return local if local.is_file() else None


async def download_binary(dest: Path | None = None, url: str | None = None,
                          session: aiohttp.ClientSession | None = None) -> Path:
    """cloudflared ni rasmiy GitHub releases dan ``tools/`` papkasiga yuklab oladi (~20–40 MB, bir marta)."""
    dest = dest or local_binary_path()
    name = asset_name()
    url = url or RELEASES + name
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"⬇️  cloudflared yuklanmoqda (bir marta, ~30 MB): {url}", flush=True)
    own = session is None
    session = session or aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=600))
    try:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise TunnelError(f"cloudflared yuklab bo'lmadi: HTTP {resp.status}")
            data = await resp.read()
    except aiohttp.ClientError as e:
        raise TunnelError(f"cloudflared yuklab bo'lmadi: {e}") from e
    finally:
        if own:
            await session.close()
    if url.endswith(".tgz"):
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            member = next((m for m in tar.getmembers() if Path(m.name).name == "cloudflared" and m.isfile()), None)
            if member is None:
                raise TunnelError("Arxivda cloudflared topilmadi")
            data = tar.extractfile(member).read()
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    if not sys.platform.startswith("win"):
        dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return dest


async def ensure_binary() -> Path:
    return find_binary() or await download_binary()


# ------------------------------------------------------------------ tunnel provayderlari
OnUrl = Callable[[str], Awaitable[None]]
Say = Callable[[str], None]


def _say(msg: str) -> None:
    print(msg, flush=True)


# ------------------------------------------------------------------ DNS ni aylanib o'tish (DNS-over-HTTPS)
QUICK_API = "https://api.trycloudflare.com"
QUICK_HOST = "api.trycloudflare.com"
EDGE_SRV = "_v2-origintunneld._tcp.argotunnel.com"
EDGE_HOST = "region1.v2.argotunnel.com"
EDGE_PORT = 7844
# Cloudflare hujjatidagi tunnel serverlari (region1, region2) — DoH ham ishlamasa
EDGE_FALLBACK = ("198.41.192.7", "198.41.192.27", "198.41.192.47", "198.41.192.67", "198.41.192.107",
                 "198.41.200.13", "198.41.200.33", "198.41.200.53", "198.41.200.73", "198.41.200.113")
# IP manzil bilan — o'zi DNS talab qilmaydi
DOH_ENDPOINTS = ("https://1.1.1.1/dns-query", "https://8.8.8.8/resolve", "https://1.0.0.1/dns-query",
                 "https://8.8.4.4/resolve")
RTYPE = {"A": 1, "SRV": 33}


class StaticResolver(AbstractResolver):
    """aiohttp uchun: nom → oldindan topilgan IP lar (TLS sertifikati asl nom bo'yicha tekshiriladi)."""

    def __init__(self, table: dict[str, list[str]]):
        self.table = table

    async def resolve(self, host: str, port: int = 0, family: int = socket.AF_INET) -> list[dict]:
        ips = self.table.get(host) or ([host] if re.fullmatch(r"[\d.]+", host) else [])
        if not ips:
            raise OSError(f"{host}: IP topilmadi")
        return [{"hostname": host, "host": ip, "port": port, "family": socket.AF_INET, "proto": 0,
                 "flags": socket.AI_NUMERICHOST} for ip in ips]

    async def close(self) -> None:
        return None


class QuickServiceRelay:
    """cloudflared ning «quick tunnel» so'rovini (POST /tunnel) o'zimiz topgan IP orqali Cloudflare ga uzatadi.

    cloudflared ``--quick-service http://127.0.0.1:<port>`` bilan ishga tushiriladi — shunda u DNS so'ramaydi.
    """

    def __init__(self, ips: list[str], upstream: str = QUICK_API):
        self.ips, self.upstream = list(ips), upstream.rstrip("/")
        self.url: str | None = None
        self._runner: web.AppRunner | None = None
        self._http: aiohttp.ClientSession | None = None

    async def start(self) -> str:
        host = URL(self.upstream).host or QUICK_HOST
        self._http = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(resolver=StaticResolver({host: self.ips})),
            timeout=aiohttp.ClientTimeout(total=20), trust_env=False)
        app = web.Application()
        app.router.add_post("/tunnel", self._handle)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        self.url = f"http://127.0.0.1:{port}"
        return self.url

    async def _handle(self, request: web.Request) -> web.Response:
        assert self._http
        body = await request.read()
        headers = {k: v for k, v in request.headers.items() if k.lower() in ("content-type", "user-agent")}
        try:
            async with self._http.post(self.upstream + "/tunnel", data=body, headers=headers) as r:
                data = await r.read()
                return web.Response(status=r.status, body=data,
                                    content_type=(r.content_type or "application/json"))
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as e:
            log.warning("quick tunnel relay: %s", e)
            return web.Response(status=502, text=f"relay error: {e}")

    async def stop(self) -> None:
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
        if self._http:
            await self._http.close()
            self._http = None


class DnsBypass:
    """Tizim DNS i nomni topmasa — DNS-over-HTTPS orqali topadi va bir martagina xabar beradi."""

    def __init__(self, endpoints: tuple[str, ...] = DOH_ENDPOINTS, quick_upstream: str = QUICK_API,
                 timeout: float = 6, system_timeout: float = 5):
        self.endpoints, self.quick_upstream = endpoints, quick_upstream
        self.timeout, self.system_timeout = timeout, system_timeout
        self.relay: QuickServiceRelay | None = None
        self.used: set[str] = set()  # qaysi nomlar aylanib o'tildi
        self._announced: set[str] = set()

    async def system_ok(self, host: str) -> bool:
        loop = asyncio.get_running_loop()
        try:
            res = await asyncio.wait_for(loop.getaddrinfo(host, 443, type=socket.SOCK_STREAM), self.system_timeout)
            return bool(res)
        except (OSError, asyncio.TimeoutError, UnicodeError):
            return False

    async def query(self, name: str, rtype: str = "A") -> list[str]:
        """DoH (JSON) so'rov: javobdagi shu turdagi yozuvlar matni. Hech biri ishlamasa — bo'sh ro'yxat."""
        want = RTYPE[rtype]
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout), trust_env=False) as http:
            for ep in self.endpoints:
                try:
                    async with http.get(ep, params={"name": name, "type": rtype},
                                        headers={"accept": "application/dns-json"}) as r:
                        if r.status != 200:
                            continue
                        data = await r.json(content_type=None)
                except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError):
                    continue
                out = [str(a.get("data", "")).strip() for a in data.get("Answer") or [] if a.get("type") == want]
                if out:
                    return out
        return []

    async def resolve(self, host: str) -> list[str]:
        return [ip for ip in await self.query(host, "A") if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", ip)]

    async def edge_ips(self) -> list[str]:
        targets = []
        for rec in await self.query(EDGE_SRV, "SRV"):  # "1 1 7844 region1.v2.argotunnel.com."
            parts = rec.split()
            if len(parts) == 4:
                targets.append(parts[3].rstrip("."))
        ips: list[str] = []
        for t in targets or [EDGE_HOST, "region2.v2.argotunnel.com"]:
            for ip in await self.resolve(t):
                if ip not in ips:
                    ips.append(ip)
        return ips or list(EDGE_FALLBACK)

    async def quick_service(self) -> str | None:
        """api.trycloudflare.com tizim DNS ida topilmasa — mahalliy uzatgich manzili (aks holda None)."""
        if await self.system_ok(QUICK_HOST):
            return None
        ips = await self.resolve(QUICK_HOST)
        if not ips:
            return None
        if self.relay is None or set(self.relay.ips) != set(ips):
            if self.relay:
                await self.relay.stop()
            self.relay = QuickServiceRelay(ips, self.quick_upstream)
            await self.relay.start()
        self.used.add(QUICK_HOST)
        return self.relay.url

    def announce(self, key: str, text: str, say: Say) -> None:
        if key not in self._announced:
            self._announced.add(key)
            say(text)

    async def close(self) -> None:
        if self.relay:
            await self.relay.stop()
            self.relay = None


DNS_NOTE = ("🧭 Bu kompyuterning DNS i {what} ni topa olmayapti (provayder yoki kompyuter sozlamasi bloklagan). "
            "Bot nomni DNS-over-HTTPS (1.1.1.1 / 8.8.8.8) orqali topib, to'g'ridan-to'g'ri IP bilan ulanadi.")


class Provider:
    """Bitta tunnel usuli: qanday ishga tushiriladi, manzil qayerda, ulanganini qanday bilamiz."""

    name = "tunnel"
    url_re: re.Pattern[str] | None = None
    fixed_url = False  # doimiy (token) tunnelda manzil chiqmaydi

    def command(self, port: int) -> list[str]:
        raise NotImplementedError

    def ready(self, line: str, url: str | None) -> bool:
        """Tunnel haqiqatan ulandimi (manzil chiqishi hali ulangan degani emas)."""
        return url is not None

    async def prepare(self, say: Say) -> None:
        """Har urinishdan oldin (masalan, DNS ishlamasa — IP larni topib qo'yish)."""

    def failed(self, lines: list[str]) -> None:
        """Urinish muvaffaqiyatsiz tugadi — keyingisi uchun sozlamani o'zgartirish mumkin."""


class CloudflaredProvider(Provider):
    url_re = URL_RE

    def __init__(self, binary: Path | str, protocol: str = "http2", token: str | None = None,
                 dns: DnsBypass | None = None):
        self.binary, self.protocol, self.token = str(binary), protocol, token
        self.fixed_url = bool(token)
        self.name = f"Cloudflare ({protocol})"
        self.dns = dns
        self.extra: list[str] = []
        self.bypass_ok = True  # eski cloudflared yashirin flaglarni tanimasa — o'chiriladi

    async def prepare(self, say: Say) -> None:
        self.extra = []
        if self.dns is None or not self.bypass_ok:
            return
        if not self.token:
            relay = await self.dns.quick_service()
            if relay:
                self.extra += ["--quick-service", relay]
                self.dns.announce("quick", DNS_NOTE.format(what=QUICK_HOST), say)
        if not await self.dns.system_ok(EDGE_HOST):
            ips = await self.dns.edge_ips()
            for ip in ips[:8]:
                self.extra += ["--edge", f"{ip}:{EDGE_PORT}"]
            self.dns.used.add(EDGE_HOST)
            self.dns.announce("edge", DNS_NOTE.format(what="Cloudflare tunnel serverlari (argotunnel.com)"), say)

    def failed(self, lines: list[str]) -> None:
        if self.extra and any("flag provided but not defined" in ln for ln in lines):
            self.bypass_ok = False  # juda eski cloudflared — oddiy usulda uriniladi

    def command(self, port: int) -> list[str]:
        base = [self.binary, "tunnel", "--no-autoupdate", "--protocol", self.protocol, *self.extra]
        if self.token:
            return base + ["run", "--token", self.token]
        return base + ["--url", f"http://127.0.0.1:{port}"]

    def ready(self, line: str, url: str | None) -> bool:
        return "Registered tunnel connection" in line or "Connection registered" in line


class LocalhostRunProvider(Provider):
    """Zaxira: localhost.run — Windows 10/11 dagi o'rnatilgan ssh orqali, qo'shimcha dastur kerak emas."""

    name = "localhost.run (ssh)"
    url_re = re.compile(r"https://[-a-z0-9]+\.(?:lhr\.life|lhr\.pro|lhrtunnel\.link|localhost\.run)")

    HOST = "localhost.run"

    def __init__(self, ssh: Path | str, known_hosts: Path | None = None, dns: DnsBypass | None = None):
        self.ssh = str(ssh)
        self.known_hosts = known_hosts or (TOOLS_DIR / "known_hosts")
        self.dns = dns
        self.target = self.HOST

    async def prepare(self, say: Say) -> None:
        self.target = self.HOST
        if self.dns is None or await self.dns.system_ok(self.HOST):
            return
        ips = await self.dns.resolve(self.HOST)
        if ips:
            self.target = ips[0]
            self.dns.used.add(self.HOST)
            self.dns.announce("lhr", DNS_NOTE.format(what=self.HOST), say)

    def command(self, port: int) -> list[str]:
        self.known_hosts.parent.mkdir(parents=True, exist_ok=True)
        alias = ["-o", f"HostKeyAlias={self.HOST}"] if self.target != self.HOST else []
        return [self.ssh, "-T", "-o", "StrictHostKeyChecking=accept-new", "-o", f"UserKnownHostsFile={self.known_hosts}",
                *alias, "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3", "-o", "ExitOnForwardFailure=yes",
                "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-R", f"80:127.0.0.1:{port}", f"nokey@{self.target}"]


DIAGNOSES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"429|too many requests|rate limit", re.I),
     "Cloudflare juda ko'p urinish deb vaqtincha to'xtatdi — 10–15 daqiqa kuting."),
    (re.compile(r"x509|certificate|unknown authority", re.I),
     "Antivirus (Kaspersky/ESET/Avast) yoki proksi HTTPS ni tekshiryapti — antivirusda «HTTPS skanerlash» ni o'chiring."),
    (re.compile(r"getaddrinfo|no data of the requested type|no such host|could not resolve hostname|"
                r"name or service not known|temporary failure in name resolution|nodename nor servname|"
                r"lookup \S+(?: on \S+)?: |\bdns\b", re.I),
     "DNS bu nomni bermayapti (provayder yoki kompyuter DNS i bloklagan) — bot DNS-over-HTTPS (1.1.1.1) orqali "
     "aylanib o'tishga urinadi. Qo'lda: Windows'da DNS ni 1.1.1.1 va 8.8.8.8 ga o'zgartiring (ISHGA_TUSHIRISH.md, 9)."),
    (re.compile(r"port 22: (?:connection timed out|operation timed out|connection refused)", re.I),
     "Internet provayder ssh (22-port) ni yopgan — localhost.run ishlamaydi, Cloudflare bilan uriniladi."),
    (re.compile(r"quic.*(?:timeout|no recent network activity)|failed to dial to edge with quic", re.I),
     "Tarmoq UDP (QUIC) ni yopgan — http2 bilan qayta uriniladi."),
    (re.compile(r"7844|tls handshake|forcibly closed|wsarecv|connection reset|i/o timeout|dial tcp|"
                r"context deadline exceeded|edge", re.I),
     "Internet provayder Cloudflare serveriga (7844-port) ulanishni to'smoqda — boshqa tarmoq "
     "(telefon interneti) yoki VPN kerak."),
    (re.compile(r"permission denied|connection refused|connection closed by", re.I),
     "localhost.run ulanishni qabul qilmadi — birozdan keyin qayta uriniladi."),
]


def diagnose(lines: list[str]) -> tuple[str, list[str]]:
    """Oxirgi satrlardan xato satrlari va o'zbekcha tushuntirish."""
    errs = [ln for ln in lines if re.search(r"\b(?:ERR|error|failed|Fail)\b|could not|timed out|denied", ln, re.I)][-4:]
    errs = errs or [ln for ln in lines if ln.strip()][-3:]  # sabab noma'lum bo'lsa ham asl satrlar ko'rinsin
    text = "\n".join(errs)
    for rx, hint in DIAGNOSES:
        if rx.search(text):
            return hint, errs
    return "Sabab aniq emas — pastdagi satrlarni dasturchiga yuboring.", errs


# ------------------------------------------------------------------ tunnel boshqaruvchisi
class Tunnel:
    """Fonda ishlaydi: ulanadi, uzilsa kutish vaqtini oshirib qayta ulanadi, kerak bo'lsa boshqa usulga o'tadi.

    Har yangi manzilda ``on_url`` chaqiriladi (bot «Ilova» tugmasini yangilaydi).
    """

    BACKOFF = (5, 15, 30, 60, 120, 300)

    def __init__(self, port: int, providers: list[Provider], *, on_url: OnUrl | None = None,
                 connect_timeout: float = 45, stable_after: float = 300, backoff: tuple[float, ...] | None = None,
                 say: Say = _say):
        if not providers:
            raise TunnelError("Tunnel usuli yo'q")
        self.port, self.providers, self.on_url = port, providers, on_url
        self.connect_timeout, self.stable_after = connect_timeout, stable_after
        self.backoff = backoff or self.BACKOFF
        self.say = say
        self.url: str | None = None
        self.provider: Provider | None = None
        self.proc: asyncio.subprocess.Process | None = None
        self._first = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._stopping = False

    # ---- bitta urinish
    async def _attempt(self, prov: Provider) -> tuple[str | None, bool, list[str]]:
        """Qaytaradi (manzil, ulandimi, oxirgi satrlar). Ulansa — jarayon fonda ishlab turadi."""
        kw = {"creationflags": 0x08000000} if sys.platform.startswith("win") else {}  # CREATE_NO_WINDOW
        lines: list[str] = []
        self.lines = lines
        try:
            await prov.prepare(self.say)
        except Exception:  # noqa: BLE001 — tayyorlov xatosi urinishni to'xtatmasin
            log.exception("tunnel prepare")
        try:
            self.proc = await asyncio.create_subprocess_exec(
                *prov.command(self.port), stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT, **kw)
        except OSError as e:
            return None, False, [f"ERR ishga tushmadi: {e}"]
        url: str | None = None
        connected, ended = asyncio.Event(), asyncio.Event()

        async def pump() -> None:
            nonlocal url
            assert self.proc and self.proc.stdout
            async for raw in self.proc.stdout:
                line = raw.decode("utf-8", "replace").rstrip()
                lines.append(line)
                del lines[:-60]
                log.debug("%s: %s", prov.name, line)
                if prov.url_re and url is None:
                    m = prov.url_re.search(line)
                    if m:
                        url = m.group(0)
                if not connected.is_set() and prov.ready(line, url):
                    connected.set()
            ended.set()

        asyncio.create_task(pump())
        waiters = [asyncio.create_task(connected.wait()), asyncio.create_task(ended.wait())]
        done, pending = await asyncio.wait(waiters, timeout=self.connect_timeout, return_when=asyncio.FIRST_COMPLETED)
        for w in pending:
            w.cancel()
        if connected.is_set() and not ended.is_set() and (url or prov.fixed_url):
            return url, True, lines
        if not done:
            lines.append("ERR ulanish vaqti tugadi (timeout)")
        await self._kill()
        prov.failed(lines)
        return url, False, lines

    # ---- asosiy sikl
    async def _loop(self) -> None:
        failures = 0
        idx = 0
        reported: set[str] = set()
        while not self._stopping:
            prov = self.providers[idx % len(self.providers)]
            self.provider = prov
            url, ok, lines = await self._attempt(prov)
            if ok:
                started = asyncio.get_running_loop().time()
                if url and url != self.url:
                    self.url = url
                    if self.on_url:
                        try:
                            await self.on_url(url)
                        except Exception:  # noqa: BLE001
                            log.exception("tunnel on_url")
                self._first.set()
                self.say(f"✅ Tunnel ulandi ({prov.name})" + (f": {url}" if url else ""))
                assert self.proc
                await self.proc.wait()
                if self._stopping:
                    return
                lines = self.lines
                if asyncio.get_running_loop().time() - started > self.stable_after:
                    failures = 0
            if self._stopping:
                return
            hint, errs = diagnose(lines)
            failures += 1
            delay = self.backoff[min(failures - 1, len(self.backoff) - 1)]
            nxt = self.providers[(idx + 1) % len(self.providers)] if len(self.providers) > 1 else prov
            key = f"{prov.name}|{hint}"
            if key not in reported:  # bir xil xatoni qayta-qayta chiqarmaymiz
                reported.add(key)
                self.say(f"⚠️  Tunnel ({prov.name}) {'uzildi' if ok else 'ulanmadi'}: {hint}")
                for e in errs:
                    self.say(f"     {e[-220:]}")
            self.say(f"     ↻ {int(delay)} s dan keyin qayta urinish: {nxt.name}")
            log.debug("tunnel %s failed (%s); next=%s in %ss", prov.name, hint, nxt.name, delay)
            idx += 1
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                return

    async def start(self, wait: float = 70) -> str | None:
        """Fon siklini boshlaydi va birinchi ulanishni ``wait`` soniya kutadi (ulanmasa ham fonda urinadi)."""
        self._stopping = False
        self._task = asyncio.create_task(self._loop())
        try:
            await asyncio.wait_for(self._first.wait(), wait)
        except asyncio.TimeoutError:
            return None
        return self.url

    async def _kill(self) -> None:
        if self.proc and self.proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), 5)
            except asyncio.TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    self.proc.kill()

    async def stop(self) -> None:
        self._stopping = True
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._task
        await self._kill()
        for dns in {id(d): d for d in (getattr(p, "dns", None) for p in self.providers) if d}.values():
            await dns.close()

    @property
    def dns(self) -> DnsBypass | None:
        return next((p.dns for p in self.providers if getattr(p, "dns", None)), None)


def find_ssh() -> Path | None:
    found = shutil.which("ssh")
    if found:
        return Path(found)
    win = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "OpenSSH" / "ssh.exe"
    return win if win.is_file() else None


async def build_providers(mode: str = "auto", protocol: str = "auto", token: str | None = None,
                          bypass_dns: bool = True) -> list[Provider]:
    """TUNNEL / TUNNEL_PROTOCOL sozlamasi bo'yicha usullar ro'yxati (birinchisi — asosiy)."""
    mode = (mode or "auto").lower()
    out: list[Provider] = []
    dns = DnsBypass() if bypass_dns else None
    if mode in ("auto", "cloudflared", "cloudflare"):
        try:
            binary = await ensure_binary()
        except TunnelError as e:
            _say(f"⚠️  {e}")
            binary = None
        if binary:
            protos = [protocol] if protocol in ("http2", "quic") else ["http2", "quic"]
            out += [CloudflaredProvider(binary, p, token, dns=dns) for p in protos]
    if mode in ("auto", "localhostrun", "ssh") and not token:
        ssh = find_ssh()
        if ssh:
            out.append(LocalhostRunProvider(ssh, dns=dns))
    if not out:
        raise TunnelError("Tunnel uchun dastur topilmadi (cloudflared yuklanmadi, ssh yo'q).")
    return out


async def wait_reachable(url: str, timeout: float = 45, dns: DnsBypass | None = None) -> bool:
    """Yangi trycloudflare manzili DNS da paydo bo'lishi bir necha soniya oladi.

    ``dns`` berilsa va tizim DNS i bu nomni bermasa — tekshiruv DoH orqali topilgan IP bilan qilinadi.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    connector = None
    host = URL(url).host or ""
    if dns is not None and host and not await dns.system_ok(host):
        while loop.time() < deadline:  # yangi nom DoH da ham bir necha soniyada paydo bo'ladi
            ips = await dns.resolve(host)
            if ips:
                connector = aiohttp.TCPConnector(resolver=StaticResolver({host: ips}))
                break
            await asyncio.sleep(2)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8), connector=connector) as http:
        while loop.time() < deadline:
            try:
                async with http.get(url.rstrip("/") + "/health") as r:
                    if r.status == 200:
                        return True
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                pass
            await asyncio.sleep(2)
    return False
