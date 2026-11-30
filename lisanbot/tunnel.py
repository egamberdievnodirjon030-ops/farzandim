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


# ------------------------------------------------------------------ tunnel jarayoni
OnUrl = Callable[[str], Awaitable[None]]


class Tunnel:
    """cloudflared jarayoni: ishga tushiradi, manzilni oladi, uzilsa qayta ochadi (yangi manzil bilan)."""

    def __init__(self, port: int, binary: Path | str, *, token: str | None = None, on_url: OnUrl | None = None,
                 url_timeout: float = 60, restart_delay: float = 5, protocol: str = "auto"):
        self.port, self.binary, self.token, self.protocol = port, str(binary), token, protocol
        self.on_url = on_url
        self.url_timeout, self.restart_delay = url_timeout, restart_delay
        self.url: str | None = None
        self.proc: asyncio.subprocess.Process | None = None
        self._stopping = False
        self._watch: asyncio.Task | None = None

    def command(self) -> list[str]:
        base = [self.binary, "tunnel", "--no-autoupdate"]
        if self.protocol in ("http2", "quic"):  # cheklangan Wi-Fi da UDP yopiq bo'lsa: http2
            base += ["--protocol", self.protocol]
        if self.token:  # doimiy (nomli) tunnel: manzil Cloudflare panelida sozlangan
            return base + ["run", "--token", self.token]
        return base + ["--url", f"http://127.0.0.1:{self.port}"]

    async def _spawn(self) -> str | None:
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW — alohida qora oyna ochilmasin
        self.proc = await asyncio.create_subprocess_exec(
            *self.command(), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, **kw)
        found: asyncio.Future[str] = asyncio.get_running_loop().create_future()

        async def pump() -> None:
            assert self.proc and self.proc.stdout
            async for raw in self.proc.stdout:
                line = raw.decode("utf-8", "replace").rstrip()
                m = URL_RE.search(line)
                if m and not found.done():
                    found.set_result(m.group(0))
                if self.token and "Registered tunnel connection" in line and not found.done():
                    found.set_result("")
                log.debug("cloudflared: %s", line)
            if not found.done():
                found.set_exception(TunnelError("cloudflared to'xtadi va manzil bermadi"))

        asyncio.create_task(pump())
        try:
            url = await asyncio.wait_for(found, self.url_timeout)
        except (asyncio.TimeoutError, TunnelError) as e:
            await self._kill()
            raise TunnelError(
                f"Tunnel ochilmadi ({e or 'vaqt tugadi'}). Tarmoq Cloudflare'ga 7844-port orqali chiqishga "
                "ruxsat bermayapti bo'lishi mumkin (ofis/o'quv markazi Wi-Fi). Telefon internetiga (hotspot) ulanib "
                "ko'ring yoki .env ga TUNNEL_PROTOCOL=http2 yozing; antivirus cloudflared ni to'sib qo'ymaganini tekshiring.") from e
        return url or None

    async def start(self) -> str | None:
        self._stopping = False
        self.url = await self._spawn()
        self._watch = asyncio.create_task(self._watchdog())
        return self.url

    async def _watchdog(self) -> None:
        while not self._stopping:
            assert self.proc
            await self.proc.wait()
            if self._stopping:
                return
            log.warning("cloudflared to'xtadi (kod %s) — %ss dan keyin qayta ochiladi", self.proc.returncode,
                        self.restart_delay)
            while not self._stopping:
                await asyncio.sleep(self.restart_delay)
                try:
                    url = await self._spawn()
                except TunnelError as e:
                    log.warning("%s", e)
                    continue
                if url and url != self.url:
                    self.url = url
                    if self.on_url:
                        try:
                            await self.on_url(url)
                        except Exception:  # noqa: BLE001
                            log.exception("tunnel on_url")
                break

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
        if self._watch:
            self._watch.cancel()
        await self._kill()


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
