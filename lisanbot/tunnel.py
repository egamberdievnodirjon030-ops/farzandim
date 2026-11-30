"""Kompyuterda ishlaganda telefon ilovasi (Mini App) uchun avtomatik HTTPS manzil.

Telegram Mini App'ni faqat ``https://`` manzil bilan ochadi. Serverda buni Caddy beradi. Kompyuterda
esa bot Cloudflare'ning bepul tunnelini (``cloudflared``) o'zi ishga tushiradi: domen, sertifikat va
akkaunt kerak emas — ``https://<tasodifiy>.trycloudflare.com`` manzil olinadi va «Ilova» tugmasi shu
manzilga sozlanadi.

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
import stat
import sys
import tarfile
from pathlib import Path
from typing import Awaitable, Callable

import aiohttp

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


class CloudflaredProvider(Provider):
    url_re = URL_RE

    def __init__(self, binary: Path | str, protocol: str = "http2", token: str | None = None):
        self.binary, self.protocol, self.token = str(binary), protocol, token
        self.fixed_url = bool(token)
        self.name = f"Cloudflare ({protocol})"

    def command(self, port: int) -> list[str]:
        base = [self.binary, "tunnel", "--no-autoupdate", "--protocol", self.protocol]
        if self.token:
            return base + ["run", "--token", self.token]
        return base + ["--url", f"http://127.0.0.1:{port}"]

    def ready(self, line: str, url: str | None) -> bool:
        return "Registered tunnel connection" in line or "Connection registered" in line


class LocalhostRunProvider(Provider):
    """Zaxira: localhost.run — Windows 10/11 dagi o'rnatilgan ssh orqali, qo'shimcha dastur kerak emas."""

    name = "localhost.run (ssh)"
    url_re = re.compile(r"https://[-a-z0-9]+\.(?:lhr\.life|lhr\.pro|lhrtunnel\.link|localhost\.run)")

    def __init__(self, ssh: Path | str, known_hosts: Path | None = None):
        self.ssh = str(ssh)
        self.known_hosts = known_hosts or (TOOLS_DIR / "known_hosts")

    def command(self, port: int) -> list[str]:
        self.known_hosts.parent.mkdir(parents=True, exist_ok=True)
        return [self.ssh, "-T", "-o", "StrictHostKeyChecking=accept-new", "-o", f"UserKnownHostsFile={self.known_hosts}",
                "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3", "-o", "ExitOnForwardFailure=yes",
                "-o", "BatchMode=yes", "-R", f"80:127.0.0.1:{port}", "nokey@localhost.run"]


DIAGNOSES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"429|too many requests|rate limit", re.I),
     "Cloudflare juda ko'p urinish deb vaqtincha to'xtatdi — 10–15 daqiqa kuting."),
    (re.compile(r"x509|certificate|unknown authority", re.I),
     "Antivirus (Kaspersky/ESET/Avast) yoki proksi HTTPS ni tekshiryapti — antivirusda «HTTPS skanerlash» ni o'chiring."),
    (re.compile(r"no such host|lookup .* (?:failed|timeout)|dns", re.I),
     "DNS ishlamayapti — internetni tekshiring yoki DNS ni 1.1.1.1 ga o'zgartiring."),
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
    errs = [ln for ln in lines if re.search(r"\b(?:ERR|error|failed|Fail)\b", ln, re.I)][-4:]
    text = "\n".join(errs or lines[-4:])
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


def find_ssh() -> Path | None:
    found = shutil.which("ssh")
    if found:
        return Path(found)
    win = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "OpenSSH" / "ssh.exe"
    return win if win.is_file() else None


async def build_providers(mode: str = "auto", protocol: str = "auto", token: str | None = None) -> list[Provider]:
    """TUNNEL / TUNNEL_PROTOCOL sozlamasi bo'yicha usullar ro'yxati (birinchisi — asosiy)."""
    mode = (mode or "auto").lower()
    out: list[Provider] = []
    if mode in ("auto", "cloudflared", "cloudflare"):
        try:
            binary = await ensure_binary()
        except TunnelError as e:
            _say(f"⚠️  {e}")
            binary = None
        if binary:
            protos = [protocol] if protocol in ("http2", "quic") else ["http2", "quic"]
            out += [CloudflaredProvider(binary, p, token) for p in protos]
    if mode in ("auto", "localhostrun", "ssh") and not token:
        ssh = find_ssh()
        if ssh:
            out.append(LocalhostRunProvider(ssh))
    if not out:
        raise TunnelError("Tunnel uchun dastur topilmadi (cloudflared yuklanmadi, ssh yo'q).")
    return out


async def wait_reachable(url: str, timeout: float = 45) -> bool:
    """Yangi trycloudflare manzili DNS da paydo bo'lishi bir necha soniya oladi."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as http:
        while loop.time() < deadline:
            try:
                async with http.get(url.rstrip("/") + "/health") as r:
                    if r.status == 200:
                        return True
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                pass
            await asyncio.sleep(2)
    return False
